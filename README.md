# COCOeval regression tests

COCOeval measures how well predicted bounding boxes match labelled objects. We use Claude Code to generate regression tests and evaluate their effectiveness through mutation testing. This involves introducing small faults into a copy of `cocoeval.py` and measuring how many of them the tests detect.

- **M1** — Test bounding-box overlap (IoU), threshold boundaries and greedy matching (R2, R3 and R5). Detect at least one relevant mutation.
- **Final goal** — Cover all 15 rules and achieve a mutation score of at least 90%.

[Project specification](SPEC.md)
[Evaluation rules](specs/cocoeval-spec.md)
[Worked examples](specs/cocoeval-examples.md)
[M1 report](M1.md)

## From clean clone to first agent run

### 1. Requirements

Python 3.11, Git, Make and a C compiler. On macOS, install the Xcode Command Line Tools. On Windows, use WSL.

Claude Code is only required to generate new tests. All existing tests and verification commands can be run without it.

### 2. Run the tests

If using the submitted ZIP, extract it using `unzip` and skip the clone command. The Git history is included for source integrity checks.

Alternatively, clone the repository.

```bash
git clone https://github.com/prajwal-s12/pycocotools-tests.git
```

Run the following commands in order.

```bash
cd pycocotools-tests
git rev-parse HEAD
make setup
make m1
make mutation
```

`make setup` creates a virtual environment, installs the dependencies and builds the C extension. The tests use synthetic data and run offline.

### 3. Expected results

| Check | Expected result |
|---|---|
| Tooling tests | 54 passed |
| Project tests | 25 passed (4 upstream and 21 new) |
| Rule references | R2, R3 and R5 |
| Lint and formatting | Passed |
| Changes to `PythonAPI/`, `common/` and `results/` | 0 |
| Mutation score | 64.24% (600/934) |

The upstream mask test may produce a NumPy deprecation warning.

The mutation report is available in `reports/mutation/tests.json`. A killed mutant indicates that the tests detected the fault. A surviving mutant indicates that the fault went undetected.

For example, `evaluateImg__mutmut_104` changes the matching condition from `<` to `<=`, incorrectly rejecting detections whose IoU equals the threshold. The R3 test detects this change.

### 4. Run the agent (optional)

To generate additional tests, install Claude Code, sign in and start a new session from the project directory.

```bash
claude --permission-mode plan --strict-mcp-config
```

Example prompt:

> Read the specification and worked examples in `specs/`. Review the existing tests for R2, R3 and R5 and propose tests for any missing cases. Show how you calculated the expected results and wait for approval.

Review the proposed plan and calculations. Once approved, leave plan mode and ask Claude to save the plan in `PLAN.md` before implementing the tests.

Run `make m1` and `make mutation` to verify the changes.

## Additional commands

| Command | Purpose |
|---|---|
| `make test` | Run the regression tests |
| `make lint` | Check code quality and formatting |
| `make baseline` | Measure the mutation score of the upstream tests |
| `make check-kit` | Verify the tooling and run the separate smoke tests |
| `make integrity` | Compare the original source files against upstream commit `2971b04` |
| `make spec-refs` | Check that tests reference valid specification rules |
| `make spec-all` | Check that all 15 rules are referenced |
| `make done` | Run the final project acceptance checks |

`make spec-all` and `make done` are expected to fail at M1 since the remaining development slices are planned for M2.

## Agent permissions

Claude can edit tests and planning notes. Hooks restrict changes to protected files, check edited tests and run verification checks before the agent stops. Commits and pushes are handled manually.

[Agent rules](AGENTS.md)
[Workflow](CLAUDE.md)
[Permission policy](docs/permission-policy.md)
[Hooks](.claude/settings.json)

## Development environment

- **System** — macOS 27.2.1 (Apple Silicon)
- **Tools** — Git 2.54.0, GNU Make 3.81, Apple Clang 21.0.0
- **Python** — 3.11.18, pip 26.3.1 (development) and 26.2.2 (reproduction)
- **Agent** — Claude Code 2.1.331 (planning) and 2.1.346 (implementation)
- **Dependencies** — NumPy 2.4.6, Cython 3.3.2, setuptools 84.2.1, pytest 9.2.0, mutmut 3.10.0 and Ruff 0.17.6
- **MCP** — No MCP servers were required or used. The Easel plugin was available during S1, but its version was not recorded.

[Pinned dependencies](requirements-dev.txt)

Based on [ppwwyyxx/cocoapi](https://github.com/ppwwyyxx/cocoapi/tree/2971b0430e0990f119c60c8708ca66d4a5fed5d0) at commit `2971b04`. See [license](license.txt).