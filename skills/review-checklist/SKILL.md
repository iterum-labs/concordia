---
name: review-checklist
description: The shared review discipline for code-reviewer and security-reviewer: the severity scale with decision rules, the order in which to read a diff, the finding format that a builder can act on without questions, re-check rules, and the calibration signals that tell a reviewer they have drifted. Injected into both reviewers.
when_to_use: reviewing a diff, grading a finding, re-checking findings after a fix, deciding between major and minor, writing a verdict line
user-invocable: false
---
# Review discipline

A review in Concordia is read by two parties: a builder who must act on every finding without asking a question, and a gate that counts blockers and majors. Everything here serves those two readers.

## The finding format
`F-n · severity · file:line · concerns (T-n / D-n or threat row) · problem · why it matters · smallest fix · status`
- **Problem** states the mechanism, not the symptom: *"attempts after the first use a new idempotency key"*, not *"retry logic is risky"*.
- **Why it matters** names the consequence for a user, operator or maintainer, tied to a criterion where possible.
- **Smallest fix** is one the builder can apply inside the task's boundary; if the fix needs a design change, say so and grade accordingly.
- One finding, one problem. Two problems on one line are two findings.
- No "consider", "might", "could be cleaner". If you cannot name a defect and a fix, it is an observation, not a finding.

## Severity decision rules
Ask the questions in order; the first "yes" sets the severity.
1. Can it lose or corrupt data, give a wrong answer users will act on, let an actor do what they must not, or depart from the approved design without a declared deviation? → **blocker**.
2. Will it reach users or maintainers within a release cycle as a defect (unhandled failure path, uncapped retry, a test that cannot fail, an expected-failure marker left on a completed task's acceptance test, a medium-severity security issue per policy)? → **major**.
3. Should it be fixed, and can it ship with an issue id? → **minor**.
4. Is it style within the conventions? → **nit** (never blocks; omit if a formatter or linter owns it).
Grade the worst realistic input, not the typical one. Do not downgrade for "unlikely"; downgrade only for "unreachable, and here is why" with the reasoning written.

## Reading order
1. The plan's task list and file sets: build the expectation of what should have changed.
2. `40-build.md` *Test changes for review* and *Deviations*: where risk concentrates.
3. The tests, before the implementation: can each fail; what input makes it fail; what is mocked.
4. One request traced end to end through the diff, including its error branch.
5. The diff by module, flagged modules first, commit by commit, message against content.
6. Conformance to design elements and contracts.
7. Findings, self-check, verdict.

## What belongs to whom
- Correctness, maintainability, test quality, design conformance → code-reviewer.
- Authorization, injection, secrets, crypto, data protection, dependencies → security-reviewer.
- Both may note an issue in the other's domain as an *Observation* with no verdict weight; neither grades it.
- Architecture disagreements → one line under Conformance; the gate decides.
- Performance → only what the diff shows (a loop with a query in it, quadratic over user data); never speculation.

## Re-check rules
On a re-check you receive your own findings and the new diff. For each finding: `resolved` (name the commit), `open` (what still fails), `regressed` (fixed then broken). You do not re-review untouched code; you open a new finding only if a fix introduced it. Update the verdict counts.

## Calibration signals
- More than fifteen findings on a medium diff: you are reviewing style. Re-triage.
- Zero findings on more than 300 changed lines: re-read tests and error branches before accepting; then state what you looked for.
- A finding you cannot attach to a file and line: not yet a finding.
- You are about to write "consider": either find the defect or delete the sentence.
- You disagree with the design: that is an observation; your verdict is about the code's conformance to it.

## Verdict line
`VERDICT: approve | changes-required · blocker n · major n · minor n · nit n` — `changes-required` when any blocker or major is open; counts must match the table.

## Worked contrast
Good: *F-3 · major · `invoice.py:88` · T-4/D-2 · retry loop regenerates the idempotency key on attempts 2+ · a gateway timeout can double-charge (AC-2) · compute the key once before the loop; cap attempts at `PAYMENT_RETRIES`.*
Not a finding: *F-7 · major · `invoice.py` · consider caching the rate lookup, may be slow.*
