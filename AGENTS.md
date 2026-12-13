# pycocotools-tests

Fork of github.com/ppwwyyxx/cocoapi (the source of PyPI `pycocotools`). Course project:
an agent writes tests for `PythonAPI/pycocotools/cocoeval.py`, which computes COCO mAP and has no
tests of its own. Mutation testing checks whether the tests catch faults.

## Your job
Write pytest tests for the rules in `specs/cocoeval-spec.md`, as described in
`specs/feature-1-bbox-tests.md`. You write tests only. You never change the code under test.

## Commands
- Set up once: `make setup` (creates .venv, builds the C extension)
- Tests: `make test` · One test: `.venv/bin/python -m pytest tests/test_cocoeval_x.py -k name`
- Lint: `make lint` · Auto-fix: `make fmt`
- Every test names a spec rule: `make spec-refs`
- Mutation score (about 40 s): `make mutation` → `reports/mutation/tests.json`
- All "Done when" checks: `make done`

## Writing tests
- Put tests in `tests/test_cocoeval_<topic>.py`. Shared helpers go in `tests/conftest.py`.
- Build each dataset in code: a `COCO()` object with `dataset = {...}`, then `createIndex()`, then
  `loadRes([...])`. See `tools/mutation/smoke/test_smoke.py`. No files, no downloads.
- Each test function's docstring has a line `Spec: R<n>` naming the rule it checks. If you can't
  name a rule, the test probably only freezes today's output: don't write it, and say why.
- Work out each expected value from the spec by hand and show the arithmetic in a comment.
  Don't run the code and paste what it returns.
- Compare floats with `pytest.approx`. COCOeval prints a lot: wrap calls in
  `contextlib.redirect_stdout(io.StringIO())`.
- If a test fails, first recheck your arithmetic against the spec. If the spec and the code really
  disagree, stop and report it: that is a finding, not something to fix.

## Boundaries
- You may edit only `tests/test_cocoeval*.py`, `tests/conftest.py`, `tests/fixtures/`, `PLAN.md` and `notes/`.
  A hook blocks every other path.
- Never touch `PythonAPI/`, `common/`, `specs/`, `results/`, `tools/`, `.claude/`,
  `reports/mutation/equivalent.txt` or `tests/test_cases.py`.
- No skip, xfail, `assert True` or swallowed exceptions. No `mutmut apply`. No new dependencies.
- Commits and pushes are done by a human.
- Finish only with `make test`, `make spec-refs` and `make lint` green, and nothing changed outside your
  files. A stop hook checks this.
