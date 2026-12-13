#!/usr/bin/env python3
"""Claude Code hooks for the pycocotools test-backfill project.

Adapted from the Lab 2 kit (orders-api, tools/agent_hooks/hooks.py), Claude Code adapter only.

    python3 tools/agent_hooks/hooks.py guard   # PreToolUse: before a shell command or file edit
    python3 tools/agent_hooks/hooks.py lint    # PostToolUse: after an edit
    python3 tools/agent_hooks/hooks.py gate    # Stop: when the agent wants to finish

The experiment needs one property above all: the agent writes tests and changes nothing else.
If it could edit cocoeval.py, the spec, or the list of equivalent mutants, a high mutation
score would mean nothing. Standard library only.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(os.environ.get("AGENT_HOOKS_ROOT", Path(__file__).resolve().parents[2]))

# --------------------------------------------------------------------------- POLICY

# Allowlist: the only paths the agent may create or edit. Everything else is a human's.
EDITABLE_PATHS = [
    "tests/test_cocoeval*.py",
    "tests/conftest.py",
    "tests/fixtures/*",
    "PLAN.md",
    "notes/*",
]

# Shown in the denial so the agent knows why, not just that.
WHY_PROTECTED = {
    "PythonAPI/*": "the code under test: tests must pass on it unchanged",
    "common/*": "C sources of the code under test",
    "specs/*": "the spec is the oracle; only humans change it",
    "reports/mutation/equivalent.txt": "declaring mutants equivalent changes the score; humans decide",
    "results/*": "reference values recorded by the original authors",
    "tests/test_cases.py": "upstream's own tests",
    "tools/*": "the measurement pipeline and these hooks",
    ".claude/*": "the agent's own guardrails",
}

BLOCKED_COMMANDS = [
    (r"\bgit\s+push\b.*\s(--force\b|--force-with-lease\b|-f\b)", "Force-push is not allowed."),
    (r"\bgit\b.*\s--no-verify\b", "Skipping git hooks with --no-verify is not allowed."),
    (r"\bgit\s+reset\s+--hard\b", "git reset --hard throws work away. Ask the human to do it."),
    (
        r"\bgit\s+(checkout|restore)\b.*\s--\s*(PythonAPI|common|specs|tools|results)\b",
        "Restoring protected files is a human's job.",
    ),
    (r"\brm\s+-\S*[rR]\S*\s+(/|~|\$HOME)(\s|$)", "Recursive delete outside the project."),
    (r"\b(curl|wget)\b[^|]*\|\s*(ba|z)?sh\b", "Piping a download into a shell is not allowed."),
    (
        r"(\bsed\s+-i|\btee\b|\bcp\b|\bmv\b|\brm\b|>)[^|;&]*\b(PythonAPI|common|specs|tools|results|\.claude)/",
        "Shell writes to protected paths are not allowed. Only tests/test_cocoeval*.py are yours.",
    ),
    (r"\bmutmut\s+apply\b", "mutmut apply writes a mutant into the source. Not allowed."),
]

# Edits to tests that make them pass without checking anything.
TEST_WEAKENING = [
    (r"pytest\.mark\.skip|pytest\.skip\(|unittest\.skip", "skipping a test"),
    (r"pytest\.mark\.xfail", "marking a test as expected to fail"),
    (r"assert\s+True\b", "asserting True"),
    (r"except\s+(Exception|BaseException)?\s*:\s*\n?\s*pass\b", "swallowing exceptions"),
]

MAX_GATE_ATTEMPTS = 3


@dataclass
class Decision:
    block: bool
    reason: str = ""


ALLOW = Decision(False)


def relative(path: str) -> str:
    p = Path(path)
    if p.is_absolute():
        try:
            p = p.resolve().relative_to(ROOT.resolve())
        except ValueError:
            return str(p)
    return p.as_posix().removeprefix("./")


def check_command(command: str) -> Decision:
    for pattern, reason in BLOCKED_COMMANDS:
        if re.search(pattern, command):
            return Decision(True, f"Blocked by project policy: {reason}")
    return ALLOW


def check_edit(path: str, new_text: str = "") -> Decision:
    rel = relative(path)
    if Path(rel).is_absolute():
        return Decision(True, f"Blocked by project policy: {rel} is outside the project.")
    if not any(fnmatch.fnmatch(rel, pattern) for pattern in EDITABLE_PATHS):
        why = next((w for p, w in WHY_PROTECTED.items() if fnmatch.fnmatch(rel, p)), "not a test file")
        return Decision(
            True,
            f"Blocked by project policy: {rel} is {why}. You may only edit "
            + ", ".join(EDITABLE_PATHS)
            + ". If you think another file must change, stop and tell the human.",
        )
    if rel.startswith("tests/"):
        for pattern, what in TEST_WEAKENING:
            if re.search(pattern, new_text):
                return Decision(
                    True,
                    f"Blocked by project policy: {what} weakens the test suite. If a test fails, "
                    "check your expected value against specs/cocoeval-spec.md, or stop and report it.",
                )
    return ALLOW


# --------------------------------------------------------------------------- CHECKS


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)


def ruff() -> list[str] | None:
    venv = ROOT / ".venv" / "bin" / "ruff"
    if venv.exists():
        return [str(venv)]
    found = shutil.which("ruff")
    return [found] if found else None


def lint_files(paths: list[str]) -> str:
    """Auto-fix and format Python files; return the lint errors that remain."""
    r = ruff()
    targets = [str(ROOT / relative(p)) for p in paths if p.endswith(".py")]
    targets = [t for t in targets if Path(t).exists()]
    if not r or not targets:
        return ""
    run([*r, "check", "--fix", "--quiet", *targets])
    run([*r, "format", "--quiet", *targets])
    result = run([*r, "check", "--output-format", "concise", *targets])
    return "" if result.returncode == 0 else result.stdout.strip()


def changed_files() -> list[str]:
    out = run(["git", "status", "--porcelain", "--untracked-files=all"]).stdout
    return [line[3:].split(" -> ")[-1] for line in out.splitlines() if line.strip()]


def run_gate() -> tuple[bool, str]:
    """The checks from specs/feature-1-bbox-tests.md that are fast enough for every stop."""
    problems = []
    protected = [f for f in changed_files() if not any(fnmatch.fnmatch(f, p) for p in EDITABLE_PATHS)]
    # Allow temporary mutation workspaces and the generated test report.
    # Baseline measurements and equivalent-mutant exclusions remain protected.
    protected = [
        f for f in protected if not f.startswith(".mutation/") and f != "reports/mutation/tests.json"
    ]
    if protected:
        problems.append(
            "Files outside your allowlist changed (undo these or ask the human):\n  " + "\n  ".join(protected)
        )
    for target in ("test", "spec-refs", "lint"):
        r = run(["make", "-s", target])
        if r.returncode != 0:
            problems.append(f"$ make {target}\n{(r.stdout + r.stderr).strip()}")
    tail = "\n".join("\n\n".join(problems).splitlines()[-40:])
    return (not problems), tail


def attempts_file(session: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", session)[:80] or "default"
    return Path(tempfile.gettempdir()) / f"pycocotools-tests-gate-{safe}.count"


# --------------------------------------------------------------------------- HOOKS


def edits_from_payload(payload: dict) -> tuple[list[str], list[tuple[str, str]]]:
    name = payload.get("tool_name", "")
    tin = payload.get("tool_input") or {}
    if name == "Bash":
        return [str(tin.get("command", ""))], []
    path = tin.get("file_path") or tin.get("notebook_path")
    if not path:
        return [], []
    text = "\n".join(str(tin[k]) for k in ("new_string", "content", "new_source") if tin.get(k))
    for e in tin.get("edits") or []:  # MultiEdit
        text += "\n" + str(e.get("new_string", ""))
    return [], [(path, text)]


def guard(payload: dict) -> int:
    commands, edits = edits_from_payload(payload)
    decision = next((d for c in commands if (d := check_command(c)).block), ALLOW)
    if not decision.block:
        decision = next((d for p, t in edits if (d := check_edit(p, t)).block), ALLOW)
    if decision.block:
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "deny",
                        "permissionDecisionReason": decision.reason,
                    }
                }
            )
        )
    return 0


def lint(payload: dict) -> int:
    path = (payload.get("tool_input") or {}).get("file_path", "")
    errors = lint_files([path]) if path else ""
    if not errors:
        return 0
    print(f"ruff found problems it could not fix automatically:\n{errors}", file=sys.stderr)
    return 2  # Claude sees stderr; the edit already happened


def gate(payload: dict) -> int:
    if not changed_files():
        return 0
    counter = attempts_file(str(payload.get("session_id") or "default"))
    passed, output = run_gate()
    if passed:
        counter.unlink(missing_ok=True)
        return 0
    attempts = int(counter.read_text()) if counter.exists() else 0
    if attempts >= MAX_GATE_ATTEMPTS:
        counter.unlink(missing_ok=True)
        return 0  # give up: let the agent stop and report to the human
    counter.write_text(str(attempts + 1))
    reason = (
        "The quality gate failed. Fix the problems below, then finish. Do not skip or weaken tests, "
        "and do not change expected values to whatever the code returns: check them against "
        "specs/cocoeval-spec.md. If you cannot fix it, stop and explain what is failing.\n\n" + output
    )
    print(json.dumps({"decision": "block", "reason": reason}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["guard", "lint", "gate"])
    args = parser.parse_args()
    handler = {"guard": guard, "lint": lint, "gate": gate}[args.command]
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        return handler(payload)
    except Exception as exc:  # a broken hook must never wedge the agent
        print(f"agent hook error ({args.command}): {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
