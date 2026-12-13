#!/usr/bin/env python3
"""Mutation-test pycocotools/cocoeval.py with mutmut and report the score.

mutmut 3 imports mutated code only from ./, src/ or source/, but this package lives in
PythonAPI/pycocotools. So we build a throwaway workspace with the layout mutmut expects:

    .mutation/<label>/pycocotools/   copy of PythonAPI/pycocotools (with the built _mask extension)
    .mutation/<label>/tests/         the test files to measure
    .mutation/<label>/pyproject.toml mutmut config (scope rules below)

and run mutmut there. The repository itself is never changed.

    python tools/mutation/run.py                     # measure tests/ -> reports/mutation/tests.json
    python tools/mutation/run.py --label baseline    # upstream tests/test_cases.py only
    python tools/mutation/run.py --tests tools/mutation/smoke --label smoke

Scope rules (fixed before any test is written, see specs/feature-1-bbox-tests.md):
- Only cocoeval.py is mutated.
- Lines that only print or time things are not mutated (OUTPUT_ONLY_PATTERNS).
- Keypoint-only code is out of scope for the box feature: computeOks, setKpParams and the
  keypoint summary lines. Their mutants are counted, but reported apart from the score.
- Mutants listed in reports/mutation/equivalent.txt (one name per line, '# reason' after it)
  are left out of the score. Only humans edit that file; the agent hooks block it.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / "PythonAPI" / "pycocotools"
VENV_BIN = ROOT / ".venv" / "bin"
EQUIVALENT_FILE = ROOT / "reports" / "mutation" / "equivalent.txt"

OUTPUT_ONLY_PATTERNS = [
    r"print\(",  # progress and summary printing
    r"\btic\b",  # timing
    r"\btoc\b",
    r"Str = ",  # iStr, titleStr, typeStr, iouStr: text of the printed summary
    r"'date':",  # timestamp in self.eval
    r"maxDets=20",  # keypoint summary (_summarizeKps)
]
OUT_OF_SCOPE_FUNCTIONS = {"COCOeval.computeOks", "Params.setKpParams"}

# mutmut exit codes -> status (see mutmut/stats.py)
STATUS = {
    0: "survived",
    1: "killed",
    3: "killed",
    33: "no_tests",
    34: "skipped",
    36: "timeout",
    -24: "timeout",
    24: "timeout",
    152: "timeout",
    255: "timeout",
    -11: "segfault",
    -9: "segfault",
}


def mutmut_config(test_selection: str) -> str:
    patterns = ", ".join(json.dumps(p) for p in OUTPUT_ONLY_PATTERNS)
    return (
        "[tool.mutmut]\n"
        'source_paths = ["pycocotools/"]\n'
        'only_mutate = ["pycocotools/cocoeval.py"]\n'
        f"do_not_mutate_patterns = [{patterns}]\n"
        f'pytest_add_cli_args_test_selection = ["{test_selection}"]\n'
        "use_git_change_detection = false\n"
    )


def validate_workspace(work: Path) -> Path:
    """Restrict cleanup to named directories inside .mutation."""
    mutation_root = ROOT / ".mutation"

    if mutation_root.is_symlink():
        raise ValueError("The mutation root must not be a symlink.")

    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", work.name):
        raise ValueError(f"Invalid experiment label: {work.name!r}")

    if work.parent != mutation_root:
        raise ValueError("Workspace must be directly inside .mutation/.")

    if work.is_symlink():
        raise ValueError("The mutation workspace must not be a symlink.")

    resolved = work.resolve()

    if resolved.parent != mutation_root.resolve():
        raise ValueError("Workspace resolves outside .mutation/.")

    return resolved


def archive_workspace(work: Path) -> Path | None:
    """Preserve previous mutation evidence before rebuilding a workspace."""
    work = validate_workspace(work)

    if not work.exists():
        return None

    history = ROOT / ".mutation" / ".history"

    if history.is_symlink():
        raise ValueError("The mutation history directory must not be a symlink.")

    history.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    archive = history / f"{work.name}_{timestamp}.zip"

    report = ROOT / "reports" / "mutation" / f"{work.name}.json"
    mutated = work / "mutants" / "pycocotools"

    files = [
        report,
        work / "mutmut-run.log",
        work / "pyproject.toml",
        work / "pytest.ini",
        mutated / "cocoeval.py",
        mutated / "cocoeval.py.meta",
        mutated / "cocoeval.py.spans",
    ]

    files.extend((work / "tests").rglob("*.py"))

    with ZipFile(archive, "x", ZIP_DEFLATED) as z:
        for file in files:
            if file.is_file() and not file.is_symlink():
                if not file.resolve().is_relative_to(ROOT.resolve()):
                    raise ValueError("Archive source is outside the project.")
                z.write(file, file.relative_to(ROOT))

    with ZipFile(archive) as z:
        if z.testzip() is not None:
            raise OSError("Mutation archive verification failed.")

    return archive


def build_workspace(work: Path, test_dirs: list[Path]) -> None:
    work = validate_workspace(work)
    if not any(PKG.glob("_mask*.so")) and not any(PKG.glob("_mask*.pyd")):
        sys.exit("The C extension is not built. Run `make build` first.")
    if work.exists():
        archive = archive_workspace(work)
        print(f"Previous experiment archived: {archive}")
        shutil.rmtree(work)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "build")
    shutil.copytree(PKG, work / "pycocotools", ignore=ignore)
    for source in test_dirs:
        destination = work / "tests"

        if source.is_file():
            destination.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination / source.name)

        elif source.is_dir():
            shutil.copytree(
                source,
                destination,
                ignore=ignore,
                dirs_exist_ok=True,
            )

        else:
            raise FileNotFoundError(f"Test source does not exist: {source}")
    (work / "pyproject.toml").write_text(mutmut_config("tests/"))
    # Stop pytest from walking up to the repo's pytest.ini: its `pythonpath = PythonAPI` would
    # import the original package instead of the mutated copy.
    (work / "pytest.ini").write_text("[pytest]\n")


def function_of(mutant: str) -> str:
    # pycocotools.cocoeval.xǁCOCOevalǁevaluateImg__mutmut_12 -> COCOeval.evaluateImg
    name = re.sub(r"__mutmut_\d+$", "", mutant.split(".")[-1])
    if name.startswith("xǁ"):
        return ".".join(name[2:].split("ǁ"))
    return name.removeprefix("x_")


def read_equivalent() -> dict[str, str]:
    """Read human-reviewed equivalent mutants and their reasons."""

    if not EQUIVALENT_FILE.exists():
        return {}

    out = {}

    for number, line in enumerate(EQUIVALENT_FILE.read_text().splitlines(), 1):
        name, _, reason = line.partition("#")

        name = name.strip()
        reason = reason.strip()

        if not name:
            continue

        if not reason:
            raise ValueError(f"equivalent.txt line {number}: missing justification")

        if name in out:
            raise ValueError(f"equivalent.txt line {number}: duplicate mutant {name}")

        out[name] = reason

    return out


def summarize(codes: dict[str, int | None], equivalent: dict[str, str]) -> dict:
    for name, reason in equivalent.items():
        if not reason.strip():
            raise ValueError(f"Missing justification for mutant: {name}")

        if name not in codes:
            raise ValueError(f"Unknown equivalent mutant: {name}")

        if function_of(name) in OUT_OF_SCOPE_FUNCTIONS:
            raise ValueError(f"Cannot exclude an out-of-scope mutant: {name}")

        if codes[name] != 0:
            raise ValueError(f"Only surviving mutants can be excluded: {name}")
    per_function: dict[str, Counter] = defaultdict(Counter)
    in_scope, out_of_scope, total = Counter(), Counter(), Counter()
    individual: dict[str, dict] = {}
    for mutant, code in codes.items():
        status = "not_run" if code is None else STATUS.get(code, f"exit_{code}")
        if mutant in equivalent:
            status = "equivalent"
        fn = function_of(mutant)
        individual[mutant] = {
            "function": fn,
            "exit_code": code,
            "status": status,
            "in_scope": fn not in OUT_OF_SCOPE_FUNCTIONS,
            "equivalent_reason": equivalent.get(mutant),
        }
        per_function[fn][status] += 1
        total[status] += 1
        (out_of_scope if fn in OUT_OF_SCOPE_FUNCTIONS else in_scope)[status] += 1

    def score(c: Counter) -> float:
        counted = sum(c.values()) - c["equivalent"]
        return round(c["killed"] / counted, 4) if counted else 0.0

    return {
        "mutants": sum(total.values()),
        "totals": dict(total),
        "in_scope": {"mutants": sum(in_scope.values()), **dict(in_scope), "score": score(in_scope)},
        "out_of_scope": {"functions": sorted(OUT_OF_SCOPE_FUNCTIONS), "mutants": sum(out_of_scope.values())},
        "score_all_mutants": score(total),
        "individual_mutants": individual,
        "per_function": {fn: dict(c) for fn, c in sorted(per_function.items())},
    }


def validate_mutation_result(
    label: str,
    returncode: int,
    codes: dict[str, int | None],
    output: str,
) -> bool:
    """Validate experiment completion and identify a zero-coverage baseline."""

    if not isinstance(codes, dict) or not codes:
        raise ValueError("No mutation results were recorded.")

    if not all(
        isinstance(name, str) and name and (code is None or type(code) is int) for name, code in codes.items()
    ):
        raise ValueError("Invalid mutation result format.")

    no_coverage_message = "could not find any test case for any mutant"

    expected_baseline = (
        label == "baseline"
        and returncode == 1
        and no_coverage_message in output
        and all(code is None for code in codes.values())
    )

    if expected_baseline:
        return True

    if returncode != 0:
        raise ValueError(f"Unexpected mutmut failure with exit code {returncode}.")

    if any(code is None for code in codes.values()):
        raise ValueError("Incomplete mutation experiment.")

    unknown_codes = {code for code in codes.values() if code not in STATUS}

    if unknown_codes:
        raise ValueError(f"Unknown mutation exit codes: {unknown_codes}")

    if not any(STATUS.get(code) in {"killed", "survived"} for code in codes.values()):
        raise ValueError("No mutants were evaluated successfully.")

    return False


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--tests", action="append", type=Path, help="test file or directory (repeatable; default: tests)"
    )
    ap.add_argument("--label", default=None, help="report name (default: name of the first test dir)")
    ap.add_argument("--max-children", type=int, default=None)
    args = ap.parse_args()
    test_dirs = [(ROOT / t).resolve() for t in (args.tests or [Path("tests")])]
    label = args.label or test_dirs[0].name
    if label == "baseline":
        upstream_test = ROOT / "tests" / "test_cases.py"

        if not upstream_test.is_file():
            ap.error("Original upstream test file is missing.")

        if args.tests and test_dirs != [upstream_test.resolve()]:
            ap.error("Baseline must use only tests/test_cases.py.")

        test_dirs = [upstream_test.resolve()]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", label):
        ap.error("Experiment labels must contain only letters, digits, underscores or hyphens.")

    work = ROOT / ".mutation" / label

    build_workspace(work, test_dirs)
    cmd = [str(VENV_BIN / "mutmut"), "run"]
    if args.max_children:
        cmd += ["--max-children", str(args.max_children)]
    started = datetime.datetime.now()
    proc = subprocess.run(cmd, cwd=work, capture_output=True, text=True)
    seconds = round((datetime.datetime.now() - started).total_seconds(), 1)
    (work / "mutmut-run.log").write_text(proc.stdout + proc.stderr)

    meta = work / "mutants" / "pycocotools" / "cocoeval.py.meta"
    if not meta.exists():
        print((proc.stdout + proc.stderr)[-2000:], file=sys.stderr)
        sys.exit(f"mutmut produced no results (exit {proc.returncode}); log: {work / 'mutmut-run.log'}")
    try:
        metadata = json.loads(meta.read_text())

        if not isinstance(metadata, dict):
            raise ValueError("Invalid mutation metadata.")

        codes = metadata.get("exit_code_by_key", {})

        no_test_reached = validate_mutation_result(
            label=label,
            returncode=proc.returncode,
            codes=codes,
            output=proc.stdout + proc.stderr,
        )
        exclusions = {} if label in {"baseline", "smoke"} else read_equivalent()

        summary = summarize(codes, exclusions)
    except (ValueError, OSError) as exc:
        print(
            f"Mutation experiment failed: {exc}",
            file=sys.stderr,
        )
        print(
            f"See log: {work / 'mutmut-run.log'}",
            file=sys.stderr,
        )
        return 1
    report = {
        "label": label,
        "date": started.isoformat(timespec="seconds"),
        "git_commit": subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True
        ).stdout.strip(),
        "test_dirs": [str(d.relative_to(ROOT)) for d in test_dirs],
        "seconds": seconds,
        "mutmut_exit": proc.returncode,
        "note": "No test reached cocoeval.py, so mutmut stopped before running mutants."
        if no_test_reached
        else "",
        **summary,
    }
    out = ROOT / "reports" / "mutation" / f"{label}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n")

    print(f"{'function':28} " + " ".join(f"{s:>9}" for s in ("mutants", "killed", "survived", "no_tests")))
    for fn, c in report["per_function"].items():
        print(
            f"{fn:28} {sum(c.values()):9} {c.get('killed', 0):9} {c.get('survived', 0):9} "
            f"{c.get('no_tests', 0) + c.get('not_run', 0):9}"
        )
    s = report["in_scope"]
    print(
        f"\nmutation score (in scope): {s['score']:.1%}  = {s.get('killed', 0)} killed / "
        f"({s['mutants']} in scope - {s.get('equivalent', 0)} equivalent)"
    )
    print(f"report: {out.relative_to(ROOT)}  ({seconds}s)")
    if report["note"]:
        print(report["note"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
