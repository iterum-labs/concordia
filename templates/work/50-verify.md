<!-- concordia: kind=verify schema=1 -->
<!--
WHO FILLS THIS: verifier, cold — from the frame and the plan, never from the build log. WHO READS IT: the lead
(fail → loop to build with only the failing ids); the reviewers (to concentrate on what was NOT exercised); the
owner at the merge gate (the Criteria table is the Evidence block); docs-writer (examples come from here).

THE ONE RULE: a verdict is only as good as its reproduction. Steps, inputs, observed result, evidence file —
or it is not a verification. Never explain causes; that is the builder's job and your guess would bias them.

CHECKS: all ## headings; every criterion row has a verdict pass/fail/blocked; a VERDICT line; failures have detail.
-->
# {{ID}} · Verification

**Loop:** {{n}} · **Environment(s):** local / worktree / staging · **Build:** `<sha>`

## Criteria
<!--
One row per AC/INV/C. Steps are literal (commands, requests, clicks); Observed is what happened, not whether it
was right; Evidence is a file under evidence/ (response, log, screenshot).
GOOD: AC-3 | fail | clock=T; POST /auth/link {email}; clock=T+16m; GET /auth/link/<token> | 500, HTML stack trace; sessions=0; no auth.link_expired event | worktree | evidence/ac-3.http, evidence/ac-3.log
BAD:  AC-3 | pass | expired links rejected | ok | local | —
blocked = could not exercise (missing credential, fixture, environment); say what was missing. Never pass by default.
-->
| Id | Verdict | Steps and inputs | Observed | Environment | Evidence |
| --- | --- | --- | --- | --- | --- |
| AC-1 | pass / fail / blocked | | | | `evidence/ac-1.txt` |

## Failures in detail
<!-- One block per fail: what the criterion says, what was observed, three lines to reproduce. No causes, no suggestions. -->
### AC-n
- **Criterion says:** 
- **Observed:** 
- **Reproduce:** 

## Suite and quality checks
<!-- Real command output paths. Refactor rows: API diff must be empty or exactly the declared changes; performance within the budget in quality-bar.md. -->
| Check | Result | Detail |
| --- | --- | --- |
| `concordia cap run test` | | |
| `e2e` | | |
| Public API diff (refactor) | | |
| Performance vs budget (refactor) | | |
| Coverage on changed files | | threshold from quality-bar.md |

## Observations outside the criteria
<!-- Probes (boundary, repetition, empty, second user) that found something odd but no criterion covers it. No verdict weight; candidates for new items. -->
- 

## Summary
<!-- Counts must match the table; the lead and the gate read the VERDICT line by regex. -->
Pass: n · Fail: n · Blocked: n

VERDICT: pass | fail (n criteria)
