"""Validate specification references and required rule coverage."""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "specs" / "cocoeval-spec.md"

RULE_HEADING = re.compile(r"^###\s+(R\d+)\b", re.M)
SPEC_LINE = re.compile(r"^\s*Spec:\s*(.+)$", re.M)

S1_RULES = {"R2", "R3", "R5"}


def defined_rules() -> set[str]:
    return set(RULE_HEADING.findall(SPEC.read_text()))


def check(
    paths: list[Path],
    rules: set[str],
) -> tuple[list[str], set[str], int]:

    problems = []
    covered = set()
    test_count = 0

    for path in paths:
        tree = ast.parse(
            path.read_text(),
            filename=str(path),
        )

        for node in ast.walk(tree):
            if not isinstance(
                node,
                (ast.FunctionDef, ast.AsyncFunctionDef),
            ):
                continue

            if not node.name.startswith("test_"):
                continue

            test_count += 1

            where = f"{path.relative_to(ROOT)}::{node.name}"

            docstring = ast.get_docstring(node) or ""

            match = SPEC_LINE.search(docstring)

            if not match:
                problems.append(f"{where}: missing specification reference")
                continue

            ids = re.findall(
                r"\bR\d+\b",
                match.group(1),
            )

            if not ids:
                problems.append(f"{where}: no rule identifier found")

            for rule in ids:
                if rule not in rules:
                    problems.append(f"{where}: unknown rule {rule}")
                else:
                    covered.add(rule)

    return problems, covered, test_count


def main() -> int:

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--scope",
        choices=["references", "s1", "all"],
        default="references",
    )

    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
    )

    args = parser.parse_args()

    paths = [path.resolve() for path in args.paths] or sorted((ROOT / "tests").glob("test_cocoeval*.py"))

    rules = defined_rules()

    if not rules:
        print("FAIL: no specification rules found")
        return 1

    problems, covered, test_count = check(paths, rules)

    required = set()

    if args.scope == "s1":
        required = S1_RULES

    elif args.scope == "all":
        required = rules

    missing = required - covered

    if args.scope != "references" and test_count == 0:
        problems.append("No generated test functions found")

    if missing:
        missing_text = ", ".join(sorted(missing, key=lambda rule: int(rule[1:])))

        problems.append(f"Missing required rules: {missing_text}")

    print(f"Scope: {args.scope}")
    print(f"Test files: {len(paths)}")
    print(f"Test functions: {test_count}")
    print(f"Rules referenced: {len(covered)}/{len(rules)}")

    if covered:
        covered_text = ", ".join(sorted(covered, key=lambda rule: int(rule[1:])))

        print(f"Referenced rules: {covered_text}")

    for problem in problems:
        print(f"FAIL: {problem}")

    if problems:
        return 1

    print("PASS: specification checks completed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
