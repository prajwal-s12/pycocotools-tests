"""Regression tests for the mutation testing infrastructure."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from tools.mutation import run

NO_COVERAGE = "could not find any test case for any mutant"
KP = "pycocotools.cocoeval.xǁCOCOevalǁcomputeOks__mutmut_1"


class TestRunner(TestCase):
    def test_workspace(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            work = root / ".mutation" / "smoke"

            with patch.object(run, "ROOT", root):
                self.assertEqual(
                    run.validate_workspace(work),
                    work,
                )

                for bad in (
                    root / "other",
                    work / "nested",
                    work.with_name("bad.label"),
                ):
                    with self.assertRaises(ValueError):
                        run.validate_workspace(bad)

    def test_archive(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            work = root / ".mutation" / "smoke"

            work.mkdir(parents=True)

            log = work / "mutmut-run.log"
            log.write_text("original")

            with patch.object(run, "ROOT", root):
                archive = run.archive_workspace(work)

            with ZipFile(archive) as z:
                self.assertEqual(
                    z.read(log.relative_to(root).as_posix()),
                    b"original",
                )

            self.assertTrue(log.exists())

    def test_valid_runs(self):
        validate = run.validate_mutation_result

        self.assertTrue(validate("baseline", 1, {"m": None}, NO_COVERAGE))

        self.assertFalse(
            validate(
                "smoke",
                0,
                {"a": 0, "b": 1, "c": 33},
                "",
            )
        )

    def test_invalid_runs(self):
        for codes in (
            {},
            {"a": None},
            {"a": 999},
            {"a": 33},
            {"a": "invalid"},
        ):
            with self.assertRaises(ValueError):
                run.validate_mutation_result("tests", 0, codes, "")

        with self.assertRaises(ValueError):
            run.validate_mutation_result("tests", 1, {"a": None}, NO_COVERAGE)

        with self.assertRaises(ValueError):
            run.validate_mutation_result("baseline", 1, {"a": None}, "")

    def test_exclusion_file(self):
        with patch.object(run, "EQUIVALENT_FILE") as file:
            file.read_text.return_value = "# comment\nm1 # reason"

            self.assertEqual(
                run.read_equivalent(),
                {"m1": "reason"},
            )

            for text in (
                "m1",
                "m1 #  ",
                "m1 # one\nm1 # two",
            ):
                file.read_text.return_value = text

                with self.assertRaises(ValueError):
                    run.read_equivalent()

    def test_scoring(self):
        codes = {
            "a": 0,
            "b": 1,
            "c": 36,
            "d": 33,
            KP: 0,
        }

        raw = run.summarize(codes, {})

        self.assertEqual(
            raw["in_scope"]["score"],
            0.25,
        )

        self.assertEqual(
            raw["individual_mutants"]["a"]["status"],
            "survived",
        )

        self.assertFalse(raw["individual_mutants"][KP]["in_scope"])

        adjusted = run.summarize(
            codes,
            {"a": "synthetic example"},
        )

        self.assertEqual(
            adjusted["in_scope"]["score"],
            0.3333,
        )

        for name in ("unknown", "b", "c", "d", KP):
            with self.assertRaises(ValueError):
                run.summarize(codes, {name: "reason"})

        with self.assertRaises(ValueError):
            run.summarize(codes, {"a": " "})

    def test_baseline_selects_only_upstream_tests(self):
        upstream = (run.ROOT / "tests" / "test_cases.py").resolve()

        arguments = [
            "run.py",
            "--label",
            "baseline",
        ]

        with (
            patch.object(sys, "argv", arguments),
            patch.object(
                run,
                "build_workspace",
                side_effect=RuntimeError("Selection verified"),
            ) as build,
            self.assertRaisesRegex(
                RuntimeError,
                "Selection verified",
            ),
        ):
            run.main()

        build.assert_called_once_with(
            run.ROOT / ".mutation" / "baseline",
            [upstream],
        )

    def test_baseline_rejects_other_test_sources(self):
        arguments = [
            "run.py",
            "--label",
            "baseline",
            "--tests",
            "tools/mutation/smoke",
        ]

        with (
            patch.object(sys, "argv", arguments),
            patch.object(run, "build_workspace") as build,
            self.assertRaises(SystemExit) as error,
        ):
            run.main()

        self.assertEqual(error.exception.code, 2)
        build.assert_not_called()
