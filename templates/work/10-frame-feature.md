<!-- concordia: kind=frame-feature schema=1 -->
<!--
WHO FILLS THIS: analyst, in the frame stage. WHO READS IT: the owner at the frame gate (minutes, not an hour);
the architect (to design against); the planner (to derive tasks); the test-engineer (every AC becomes a test);
the verifier (every AC becomes a check, cold, without your context).

THE ONE RULE: say what, never how. A library, component or data-model word here is a defect unless the ask fixed it.

CHECKS THAT RUN ON THIS FILE (artifact-guard, then the rubric):
- every ## heading below is present, in any order; sections with a table keep the table
- at least one AC; every AC has Given, When and Then filled; ids never renumbered
- no {{placeholder}} left; rubric: Then observable from outside; limits state the one-past case;
  NFRs carry a number and a method; no solution vocabulary; every open question has a recommendation
-->
# {{ID}} · Brief

## Problem
<!--
Two to four sentences in the user's situation: who, when, what it costs them today, how you know.
GOOD: "Members returning after weeks have forgotten their password; 31% of reset emails are never completed
(support dashboard, Oct), and support spends ~1 h/day on manual resets."
BAD: "We need magic links." (a solution, and no cost)
-->

## Users and situations
<!--
One row per user × situation the ACs will serve. "Today they…" anchors the baseline; "Success looks like" is
observable, not a feeling. If you cannot fill "Today they…", you do not yet understand the problem.
-->
| User | Situation | Today they… | Success looks like |
| --- | --- | --- | --- |
| | | | |

## Scope
<!-- Out is as explicit as In: everything a reasonable engineer might include that you exclude, with one reason each. -->
### In
- 
### Out
- 

## Acceptance criteria
<!--
One row per observable outcome. Given = state, When = one action, Then = what is observable from outside
(response, stored record, message, event, log line) including the side effects that must NOT happen.
Priority: must = defines done; should = may slip to a follow-up with the owner's note at the gate.
GOOD: AC-3 | a link issued 16 minutes ago | the user opens it | 410 with message key link.expired; no session
       created; one auth.link_expired event with the link id | must
BAD:  AC-3 | — | expired links | are handled gracefully | must   (no boundary, nothing observable)
Test yourself: for each row, name the input that would make its test FAIL. If you cannot, rewrite the row.
Cover: the happy path, each failure path, the empty case, the repeated action, the second user, the permission edge.
-->
| Id | Given | When | Then | Priority |
| --- | --- | --- | --- | --- |
| AC-1 | | | | must |

## Non-functional requirements
<!--
A number and how it is measured, or it is not a requirement. Pull defaults from quality-bar.md and say so.
GOOD: NFR-1 | redeem latency | p95 ≤ 300 ms at 50 rps | staging smoke, k6 script in tests/perf
BAD:  NFR-1 | fast | — | —
-->
| Id | Requirement | Target (number) | Measured how |
| --- | --- | --- | --- |
| NFR-1 | | | |

## Constraints and dependencies
<!-- Charter constraints that bite here (compliance, platforms, data residency), external systems, deadlines, feature flags. -->
- 

## Size inputs
<!--
Facts for the planner's size rule and the profile's conditions. Use the module map in capabilities.yaml.
"Flagged" is yes if any touched module is marked flagged (auth, PII, payments, network, secrets) — this decides
whether the security-architect runs. Answer yes/no honestly; "probably not" is yes.
-->
| Input | Value |
| --- | --- |
| Modules likely touched (from module map) | |
| Flagged modules touched (auth, PII, payments, network, secrets) | yes / no |
| Data or schema change expected | yes / no |
| External contract change expected | yes / no |

## Open questions
<!--
Only questions whose answer changes a criterion or the scope. Each with YOUR recommended answer in bold, so that
silence is a decision: an unanswered question is taken as the recommendation and marked "assumed".
Questions answered by the charter, the baseline or memory are not open questions.
-->
| Id | Question | Recommended answer | Status |
| --- | --- | --- | --- |
| OQ-1 | | **…** | open / assumed / answered |

## Since the last gate
<!--
First attempt: write "First request." Re-run after a rejection: quote the owner's note verbatim, then one line per
clause of the note saying what changed and where (section and id). A clause you did not address is listed as such.
-->
