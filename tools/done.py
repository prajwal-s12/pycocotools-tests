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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="master", help="branch the source must not differ from")
    args = ap.parse_args()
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

    committed = sh(["git", "diff", "--name-only", args.base, "--", *PROTECTED]).stdout.split()
    local = sh(["git", "status", "--porcelain", "--", *PROTECTED]).stdout.splitlines()
    changed = sorted(set(committed) | {line[3:] for line in local})
    rows.append(("count", "0 files changed in " + ", ".join(PROTECTED), not changed, [str(len(changed))]))

    r = sh([PY, "tools/spec_refs.py"])
    rows.append(
        ("count", "0 tests without a spec rule", r.returncode == 0, r.stdout.strip().splitlines()[-1:])
    )

    for kind, what, ok, detail in rows:
        print(f"{'PASS' if ok else 'FAIL'}  {kind:6} {what:38} {' '.join(detail)}")
    return 0 if all(ok for *_, ok, _ in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
