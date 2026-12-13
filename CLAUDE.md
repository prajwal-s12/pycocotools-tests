@AGENTS.md

# Claude Code workflow

## 1. Planning

- Start in plan mode.
- Read the relevant specification and existing implementation.
- Identify the specification rules covered by the requested slice.
- Present the proposed plan in the conversation.
- For each proposed test, describe the input, expected behaviour
  and how the expected result will be derived.
- Identify any ambiguities or conflicts in the specification.
- Do not modify project files during this phase.
- Wait for explicit human approval before implementation.

## 2. Implementation

- After human approval and leaving plan mode, save the approved
  plan in PLAN.md.
- Implement only the approved scope.
- Work on one specification rule at a time.
- Derive expected results from the specification and document
  the arithmetic in test comments.
- Run the relevant tests after each logical change.
- Follow all editing boundaries defined in AGENTS.md.
- If the specification and implementation disagree, report
  the discrepancy for human review.

## 3. Verification

- Run make test.
- Run make spec-refs.
- Run make lint.
- Run the acceptance checks defined for the assigned slice.
- Run mutation testing only when explicitly included in
  the approved experiment.
- Report the full-project acceptance status separately
  from the assigned slice's acceptance status.
- Never weaken acceptance criteria to obtain a passing result.

## 4. Completion report

Report the following:

- Files created or modified.
- Tests added and their corresponding specification rules.
- Expected numerical results and their derivations.
- Verification commands and actual outcomes.
- Mutation results, if measured.
- Remaining failures, limitations or ambiguities.
- Any human intervention required.

## 5. Boundaries

- Do not modify the original implementation.
- Do not modify the specification or verification infrastructure.
- Do not change the equivalent-mutant exclusions.
- Do not install dependencies without human approval.
- Do not commit or push changes.
- Do not bypass project permissions or hooks.