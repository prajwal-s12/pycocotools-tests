#!/usr/bin/env python3
"""Check that every new test names the spec rule it checks.

Each test function in tests/test_cocoeval*.py needs a docstring with a line like

    Spec: R5, R9 (example E5)

and every rule id must be defined in specs/cocoeval-spec.md as a heading "### R5 ...".
A test that cannot name a rule usually just freezes today's output (M0, biggest risk).
Exit 0 if all tests pass the check, 1 otherwise.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "specs" / "cocoeval-spec.md"
RULE_HEADING = re.compile(r"^###\s+(R\d+)\b", re.M)
SPEC_LINE = re.compile(r"^\s*Spec:\s*(.+)$", re.M)


def defined_rules() -> set[str]:
    return set(RULE_HEADING.findall(SPEC.read_text()))


def check(paths: list[Path], rules: set[str]) -> list[str]:
    problems = []
    for path in paths:
        tree = ast.parse(path.read_text(), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or not node.name.startswith(
                "test"
            ):
                continue
            where = f"{path.relative_to(ROOT)}::{node.name}"
            m = SPEC_LINE.search(ast.get_docstring(node) or "")
            if not m:
                problems.append(f"{where}: docstring has no 'Spec: R<n>' line")
                continue
            ids = re.findall(r"\bR\d+\b", m.group(1))
            if not ids:
                problems.append(f"{where}: 'Spec:' line names no rule id")
            for rid in ids:
                if rid not in rules:
                    problems.append(f"{where}: {rid} is not a rule in specs/cocoeval-spec.md")
    return problems


def main() -> int:
    paths = [Path(p).resolve() for p in sys.argv[1:]] or sorted((ROOT / "tests").glob("test_cocoeval*.py"))
    problems = check(paths, defined_rules())
    for p in problems:
        print(p)
    print(f"spec refs: {len(problems)} problem(s) in {len(paths)} file(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
