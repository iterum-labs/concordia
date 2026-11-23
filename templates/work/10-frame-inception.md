<!-- concordia: kind=frame-inception schema=1 -->
<!--
WHO FILLS THIS: analyst, from one interview with the owner. WHO READS IT: the owner at the frame gate; the
architect (authors the architecture and stack ADRs from it); the planner (v0.1 horizon becomes the backlog); the
engine, which promotes this file to baseline/charter.md at the baseline gate.

THE ONE RULE: v0.1 must be a walking skeleton that can exist within the horizon — one thin vertical slice,
tested at every level, built in CI, deployed to staging. Push back on a v0.1 that is really v1.

CHECKS: all ## headings; Horizon has a v0.1 row; a gate approver is named; constraints carry a source.
-->
# {{ID}} · Inception frame

## Vision
<!-- One paragraph: what exists when this is done and who is better off, in their terms. No technology. -->

## Users
<!-- Real users with a job to be done and what they do today; the first row is the one the walking skeleton serves. -->
| User | Job to be done | Frequency | Today's alternative |
| --- | --- | --- | --- |
| | | | |

## Horizon
<!--
v0.1 = the walking skeleton plus the first real slice. v1 = what makes the product usable by the first user.
"Must not" is as important as "Must": it is what keeps v0.1 small.
-->
| Release | Must | Must not |
| --- | --- | --- |
| v0.1 (walking skeleton + first slice) | | |
| v1 | | |

## Non-goals
<!-- Things the product will not do, so nobody designs for them. One reason each. -->
- 

## Constraints
<!-- Each with its source (regulation, contract, platform policy, budget line, a person). A constraint without a source is a preference. -->
| Kind | Constraint | Source |
| --- | --- | --- |
| Compliance / data residency | | |
| Platforms | | |
| Budget (tokens per item, infra) | | |
| Team and skills | | |
| Deadlines | | |

## Success metrics
<!-- A baseline today (or "none yet, measured from launch"), a target, a date. The retro reads these every item. -->
| Metric | Baseline | Target | By when |
| --- | --- | --- | --- |
| | | | |

## Acceptance criteria (walking skeleton)
<!--
The first vertical slice as testable criteria: one entry point, one domain operation, one store, a health check,
CI green, staging reachable. These AC-n are what the plan's skeleton tasks satisfy, what the verifier checks
against the running skeleton and what the trace matrix follows; the charter itself carries none of them.
GOOD: AC-2 | the skeleton is deployed to staging | GET /healthz is requested | 200 with the build sha within 500 ms | must
BAD:  AC-2 | the app exists | it runs | it works | must
-->
| Id | Given | When | Then | Priority |
| --- | --- | --- | --- | --- |
| AC-1 | | | | must |

## Deploy target and environments
<!-- Where staging and production will live, what "deployed" means (URL + health endpoint), who can approve a production deploy. -->

## On call and ownership
<!-- Names, not roles. The gate approver is the person who runs /concordia:gate; the deploy reviewer is the GitHub environment reviewer. -->
| Role | Person |
| --- | --- |
| Approver of gates | |
| Production deploy reviewer | |
| On call | |

## Open questions
| Id | Question | Recommended answer | Status |
| --- | --- | --- | --- |

## Since the last gate
<!-- "First request." or the owner's note verbatim with a line per clause on what changed. -->
