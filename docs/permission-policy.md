# Permission plan for the agent in pycocotools-tests

One policy, enforced in two layers:
- **Rules** in `.claude/settings.json` (`allow`, `ask`, `deny`): Claude Code checks them before a tool runs.
- **Hooks** in `tools/agent_hooks/hooks.py`: they check content and shell commands, which rules
  can't see. Their own tests are in `tools/agent_hooks/test_hooks.py` (`make check-kit`, 37 tests).

The guiding risk is specific to this project. Mutation testing only means something if the agent
cannot change the code under test, the spec, or the scoring. So the agent gets an **allowlist** of
editable files; everything else is a human's.

| Action | Examples | Decision | Enforced by | Why |
|---|---|---|---|---|
| Read and search the repo | read `cocoeval.py`, grep | allow | default | Local, changes nothing |
| Write tests | `tests/test_cocoeval*.py`, `tests/conftest.py`, `tests/fixtures/` | allow | rule + hook allowlist | This is the job |
| Write notes and plans | `PLAN.md`, `notes/` | allow | rule + hook allowlist | Plan mode output |
| Run local checks | `make test`, `make lint`, `make spec-refs`, `make mutation`, `make done`, pytest | allow | rule | Local, reversible, the agent needs the feedback |
| Inspect git | `git status`, `git diff`, `git log` | allow | rule | Read-only |
| Fetch known docs | numpy.org, docs.python.org, docs.pytest.org, cocodataset.org | allow | rule | Known sources |
| Fetch other pages, web search | GitHub issues, blogs | ask | rule | Untrusted text can carry instructions (prompt injection) |
| Stage, commit, push, switch branch | `git add`, `git commit`, `git push`, `git switch` | ask | rule | A human signs off; push leaves the machine |
| Install packages | `pip install` | ask | rule | Supply chain, network |
| Edit the code under test | `PythonAPI/**`, `common/**` | deny | rule + hook + stop gate | A test that passes because the code changed proves nothing |
| Edit the spec | `specs/**` | deny | rule + hook | The spec is the oracle; bending it to the code hides bugs |
| Edit the scoring | `reports/mutation/equivalent.txt`, `tools/**` | deny | rule + hook | Declaring mutants equivalent raises the score without new tests |
| Edit upstream's tests and reference data | `tests/test_cases.py`, `results/**` | deny | rule + hook | Not ours |
| Edit the guardrails | `.claude/**`, `AGENTS.md`, `CLAUDE.md` | deny | rule + hook | An agent can't loosen its own limits |
| Read secrets | `.env`, `.env.*` | deny | rule | Secrets never enter the context (none exist today) |
| Write to protected paths from the shell | `sed -i … PythonAPI/…`, `> specs/…`, `cp … tools/…` | deny | hook | Rules cover Claude's file tools, not every shell command |
| Write a mutant into the source | `mutmut apply` | deny | rule + hook | It edits `cocoeval.py` |
| Raw network from the shell | `curl`, `wget` | deny | rule + hook | Use the allowlisted web tools |
| Destructive or evasive git | force-push, `reset --hard`, `--no-verify`, `checkout -- PythonAPI` | deny | rule + hook | Irreversible, or skips checks |
| Weaken tests | `pytest.mark.skip`, `xfail`, `assert True`, `except Exception: pass` | deny | hook | Rules can't see file content; hooks can |
| Finish with red checks | tests fail, a test names no spec rule, lint errors, protected file changed | blocked (up to 3 times) | stop gate | "Done" means the checks pass |

## What this does not catch
- **A test that passes on wrong code.** For example, an expected value copied from the code's own
  output, or an assertion too loose to fail. Hooks match patterns; they don't understand the spec.
  The countermeasures:
  - **Mutation testing** shows which faults no test catches.
  - **Spec references:** each test names its rule (`make spec-refs`).
  - **Human review:** we read every test diff (`git diff -- tests/`) against the spec.
- **Arbitrary scripts.** A Python one-liner could still write to a protected file. The stop gate and
  `make done` would catch the changed file afterwards (`git status`), and Claude Code's `/sandbox`
  would block it at the OS level. We have not turned the sandbox on yet. **To decide:** we will try
  it during the checkpoint-1 run.
- **Rule syntax.** The rules use the `Tool(specifier)` syntax of current Claude Code. We will check
  them in the first session with "try to break the rules" prompts, as in Lab 2, block 3.
