# COCOeval regression tests

COCOeval measures how well predicted bounding boxes match labelled objects.
Claude Code writes regression tests. We introduce small faults into a copy of
`cocoeval.py` and measure how many the tests catch (mutation testing).

- **M1** — Test box overlap (IoU), exact match thresholds and greedy matching (R2, R3, R5). Catch at least one fault in these rules.
- **Final goal** — Test all 15 rules and achieve a mutation score of at least 90%.

[Project spec](SPEC.md)
[15 rules](specs/cocoeval-spec.md)
[Worked examples](specs/cocoeval-examples.md)

## From clean clone to first agent run

Requires Python 3.11, Git, Make and a C compiler. On macOS, the Xcode Command Line Tools provide the build tools.
Claude Code is only needed to generate tests.

### 1. Install and run the tests

Use a full clone so Git can compare protected files against upstream commit `2971b04`.
On Windows, use a Linux environment such as WSL with the project in its Linux filesystem.

```bash
git clone https://github.com/prajwal-s12/pycocotools-tests.git
cd pycocotools-tests
git rev-parse --short HEAD
make setup
make m1
```

Setup installs the dependencies in `.venv` and builds the C extension. Tests run offline.
For this S1 snapshot, expect 54 tooling checks and 25 project tests to pass, with zero
protected files changed. The original mask test may emit a NumPy deprecation warning.

For a reproducibility check, share the commit ID, OS, Python version and final output.
If setup fails, include the first error. No Claude account is needed for these steps.

### 2. Reproduce the mutation score

```bash
make mutation
```

`make m1` runs the setup checks again and verifies that tests reference R2, R3 and R5.
It fails if those references are missing.

`make mutation` prints the score and writes details to `reports/mutation/tests.json`.
The report marks faults as `killed` when a test catches them and `survived` when the tests miss them.
For M1, search the report for `evaluateImg__mutmut_104`. Its status should be `killed`. The R3 test checks that IoU equal to 0.50 qualifies at 0.50.

### 3. Run Claude Code (optional)

To generate tests, install Claude Code, sign in and start a fresh session from the project root.
No MCP server is required. The S1 session exposed the Easel plugin, but the transcript records no calls to it. Its version was not recorded.

```bash
claude --permission-mode plan --strict-mcp-config
```

Paste this prompt into Claude Code.

> Read the rules and examples in `specs/`. Review existing tests for R2, R3 and R5.
> Plan tests for any missing cases. Show the inputs and calculate each expected result.
> Wait for approval before editing files.

Review the calculations and requested permissions. If you approve, leave plan mode and ask Claude to save the plan in `PLAN.md` before writing tests. Run `make m1` and repeat step 2 after any changes.

## Other checks

| Command | Purpose |
|---|---|
| `make baseline` | Measure the original upstream tests alone |
| `make check-kit` | Check the tooling and run a separate mutation experiment with sample tests |
| `make spec-refs` | Validate test references to the rules |
| `make spec-all` | Check that tests reference all 15 rules |
| `make done` | Check tests, source integrity, all rule references and the 90% target |

The reference report records the starting commit `280f5f6`. The generated tests were committed afterwards in `66b1aa5`. The reference run killed 600 of 934 in-scope mutants (64.24%). Running mutation testing regenerates `reports/mutation/tests.json`. Timing and commit metadata can differ. Keep local reruns out of commits unless updating the reference measurements.

## Agent permissions

Claude may edit tests and planning notes. Humans commit changes.
[Hooks](.claude/settings.json) guard protected files, format edited tests and run checks before Claude stops.
They do not isolate Claude from the operating system.

[Agent rules](AGENTS.md)
[Workflow](CLAUDE.md)
[Permission policy](docs/permission-policy.md)

## Development environment

- macOS 27.2.1 (Apple Silicon), Git 2.54.0, GNU Make 3.81, Apple Clang 21.0.0
- Claude Code 2.1.331 at planning start and 2.1.346 during implementation, Python 3.11.18, pip 26.3.1 in development and 26.2.2 in the reproduction environment
- [Direct dependencies](requirements-dev.txt) — NumPy 2.4.6, Cython 3.3.2, setuptools 84.2.1, pytest 9.2.0, mutmut 3.10.0, Ruff 0.17.6

Based on [ppwwyyxx/cocoapi](https://github.com/ppwwyyxx/cocoapi/tree/2971b0430e0990f119c60c8708ca66d4a5fed5d0) at `2971b04`. See [license](license.txt).
