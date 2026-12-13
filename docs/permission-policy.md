# Agent permissions and security assessment

The agent writes regression tests for COCOeval. The implementation,
specification and scoring rules must remain independent of the tests
it generates.

## Permission plan

| Action | Decision | Reason |
|---|---|---|
| Read project source and specifications | Allow | Required to understand the behaviour |
| Write tests, fixtures, plans and notes | Allow | Required for implementation |
| Run approved tests, lint and mutation checks | Allow | Provides verification feedback |
| Inspect Git status, history and differences | Allow | Supports review |
| Fetch selected documentation sites | Allow | Provides API references |
| Other web requests and searches | Ask | External content may contain misleading instructions |
| Install dependencies | Ask | Introduces external code |
| Stage, commit, push or switch branches | Ask | Humans control repository history |
| Edit production code or existing upstream tests | Deny | Preserves the implementation being evaluated |
| Edit specifications and scoring infrastructure | Deny | Preserves independent acceptance criteria |
| Edit hooks and agent configuration | Deny | Prevents changes to the agent's own restrictions |
| Read project .env files through the Read tool | Deny | Reduces exposure of credentials |
| Run curl, wget or mutmut apply directly | Deny | Restricts downloads and protects source files |
| Skip tests or weaken assertions using known patterns | Deny | Prevents misleading test results |

These decisions are implemented through `.claude/settings.json`
and `tools/agent_hooks/hooks.py`. See `AGENTS.md` for editable paths.

## Threat model

**Access.** The agent can inspect project files, write permitted
tests and notes, execute approved commands and request web content.
Generated tests execute as Python code with the permissions of
the local process.

**Untrusted input.** Source comments, documentation, test fixtures,
command output and external web pages can contain incorrect or
malicious instructions. Their contents are treated as data.
Project instructions and human approval determine the task.

**Worst case.** The agent could produce misleading verification
results, damage accessible files or expose sensitive information.
For example, excluding valid surviving mutants could inflate the
mutation score without improving the test suite.

## Safeguards

| Hook | Purpose |
|---|---|
| PreToolUse | Reject protected edits, selected shell operations and known weak test patterns |
| PostToolUse | Format and check edited tests |
| Stop | Check tests, rule references, lint and changes outside permitted paths |

The stop hook can block completion up to three times.
Humans review generated tests, expected values, mutation reports
and equivalent-mutant exclusions before committing.

## Security improvement

The original stop hook ignored the entire `reports/mutation/`
directory. This prevented it from detecting changes to baseline
measurements and equivalent-mutant exclusions.

We restricted the exception to the generated `tests.json` report
and temporary mutation workspaces. Nine regression tests simulate
permitted and protected file changes.

Run `make check-tools` to verify the hook and mutation infrastructure.

## Remaining risks

Hooks inspect selected commands and file changes. They cannot
guarantee that arbitrary Python code is safe or that every
external request is prevented.

The agent runs without verified operating-system isolation.
Generated tests require human review. Mutation scores are
reproduced independently before accepting experimental results.
