# Spec: feature 1, tests for COCOeval's box evaluation

**Goal:** the pycocotools maintainer and anyone who reports COCO AP get tests for COCOeval's box
evaluation, so that a change that alters the computed mAP fails a test when the suite runs.

**Behaviour the tests must pin** (rules in [cocoeval-spec.md](cocoeval-spec.md)):
- At least one test per rule R1-R15. Each rule's corner cases appear in
  [cocoeval-examples.md](cocoeval-examples.md) (E1-E14).
- Use small in-memory inputs. Parameter checks need no images. The R5 stability case uses 20 boxes.
  Tests check `stats` (R13), and where a rule is about matching, `evalImgs` or `eval["precision"]`.
- Expected values come from the spec, worked out by hand. **Never** take an expected value from
  running the code and pasting its output.

**Constraints**
- Edit only `tests/test_cocoeval*.py`, `tests/conftest.py` and `tests/fixtures/`. The code under test
  (`PythonAPI/`, `common/`) must not change.
- pytest, no new dependencies, no network, no COCO dataset download. The whole suite must run in under 10 s.
- Every test function has a docstring with a line `Spec: R<n>[, R<m>]` naming the rule(s) it checks
  (checked by `make spec-refs`).
- Compare floats with `pytest.approx`: a perfect precision can round to 1 or slightly below it (R10).
- No skip, xfail or `assert True`; no swallowed exceptions (blocked by the guard hook).

**Done when** (`make done` checks all four):

| | check | command | target |
|---|---|---|---|
| status | all tests pass on the unmodified package | `make test` | exit 0 |
| value | in-scope mutation score of `cocoeval.py` | `make mutation` | ≥ 90 % (baseline 0 %) |
| count | files changed in `PythonAPI/`, `common/`, `results/` vs `2971b04` | `make integrity` | 0 |
| count | missing or invalid references and unreferenced rules | `make spec-all` | 0 |

**How the mutation score is measured**
- Tool: mutmut 3.10, run by `tools/mutation/run.py` on a copy of the package. Only `cocoeval.py` is mutated.
- Not mutated: lines that only print, time or format the summary text (`OUTPUT_ONLY_PATTERNS`).
- In scope: all functions except the keypoint-only ones (`computeOks`, `setKpParams`). On 10.12.2026
  that was 934 of 1178 mutants.
- Score = killed / (in-scope mutants − equivalent mutants). The report also lists the raw numbers,
  so nothing is hidden.
- **Equivalent mutants:** a surviving mutant counts as equivalent only if no input can tell it apart
  from the original, or if it changes a value by less than any tolerance a test could sensibly assert
  (e.g. `np.spacing(1)` → `np.spacing(2)`). Each one goes into `reports/mutation/equivalent.txt`
  with a one-line reason. One of us proposes it, the other agrees. The agent cannot edit that file.
- **Every other survivor is a finding:** either a missing test, or a behaviour the spec does not
  cover yet. The surviving-fault analysis (M2) lists them all.
- **Why 90 %:** two smoke tests (`tools/mutation/smoke/`) already reach 58.5 %. We review the target
  after the first agent run and record any change here, with the reason.

**M1 measurements** (`reports/mutation/`)

| test set | tests | in-scope score |
|---|---|---|
| upstream `tests/test_cases.py` (baseline) | 4 | 0 % (no test imports `cocoeval.py`) |
| smoke tests (pipeline check, not part of the suite) | 2 | 58.5 % (546 / 934) |
| S1 plus upstream | 25 | 64.24 % (600 / 934) |

**Out of scope:** segmentation, keypoints, `coco.py`, the printed summary text, speed, and fixing any
quirk. Quirks are tested as they behave today and reported to the maintainer.

**Start from:** `PythonAPI/pycocotools/cocoeval.py`, `specs/cocoeval-spec.md`, `specs/cocoeval-examples.md`,
`tools/mutation/smoke/test_smoke.py` (how to build a dataset in code).
