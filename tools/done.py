#!/usr/bin/env python3
"""The "Done when" of specs/feature-1-bbox-tests.md as one command: `make done`.

status  all tests pass on the unmodified package           make test -> exit 0
value   in-scope mutation score of cocoeval.py >= TARGET   tools/mutation/run.py
count   files changed under PythonAPI/, common/, results/  git diff BASE -> 0
count   tests that name no existing spec rule              tools/spec_refs.py -> 0
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = str(ROOT / ".venv" / "bin" / "python")
TARGET = 0.90  # keep in step with specs/feature-1-bbox-tests.md
PROTECTED = ["PythonAPI", "common", "results"]


def sh(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)


def check_integrity(base: str) -> tuple[bool, list[str]]:
    """Check that the original implementation is unchanged."""

    reference = sh(
        [
            "git",
            "rev-parse",
            "--verify",
            f"{base}^{{commit}}",
        ]
    )

    if reference.returncode != 0:
        return False, [f"Invalid Git reference: {base}"]

    commit = reference.stdout.strip()

    diff = sh(
        [
            "git",
            "diff",
            "--name-only",
            commit,
            "--",
            *PROTECTED,
        ]
    )

    if diff.returncode != 0:
        return False, [diff.stderr.strip() or "Git diff failed"]

    status = sh(
        [
            "git",
            "status",
            "--porcelain",
            "--untracked-files=all",
            "--",
            *PROTECTED,
        ]
    )

    if status.returncode != 0:
        return False, [status.stderr.strip() or "Git status failed"]

    changed = set(diff.stdout.splitlines())

    changed.update(line[3:] for line in status.stdout.splitlines() if line.strip())

    if changed:
        return False, sorted(changed)

    return True, ["0 files changed"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--base",
        default="2971b0430e0990f119c60c8708ca66d4a5fed5d0",
        help="Original upstream commit or comparison reference",
    )
    ap.add_argument(
        "--integrity-only",
        action="store_true",
        help="Check original source integrity without running mutation testing",
    )
    args = ap.parse_args()
    if args.integrity_only:
        passed, details = check_integrity(args.base)

        for detail in details:
            print(f"{'PASS' if passed else 'FAIL'}: {detail}")

        return 0 if passed else 1
    rows = []

    r = sh([PY, "-m", "pytest", "-q"])
    rows.append(("status", "make test exits 0", r.returncode == 0, r.stdout.strip().splitlines()[-1:]))

    r = sh([PY, "tools/mutation/run.py", "--label", "tests"])
    score = None
    report = ROOT / "reports" / "mutation" / "tests.json"
    if r.returncode == 0 and report.exists():
        score = json.loads(report.read_text())["in_scope"]["score"]
    rows.append(
        (
            "value",
            f"mutation score >= {TARGET:.0%}",
            score is not None and score >= TARGET,
            [f"{score:.1%}" if score is not None else "no report"],
        )
    )

    integrity_ok, integrity_details = check_integrity(args.base)

    rows.append(
        (
            "count",
            "Original implementation unchanged",
            integrity_ok,
            integrity_details,
        )
    )

    r = sh([PY, "tools/spec_refs.py", "--scope", "all"])
    rows.append(
        (
            "count",
            "Valid references and all rules covered",
            r.returncode == 0,
            r.stdout.strip().splitlines()[-1:],
        )
    )

    for kind, what, ok, detail in rows:
        print(f"{'PASS' if ok else 'FAIL'}  {kind:6} {what:38} {' '.join(detail)}")
    return 0 if all(ok for *_, ok, _ in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
