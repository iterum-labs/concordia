<!-- concordia: kind=frame-spike schema=1 -->
<!--
WHO FILLS THIS: analyst. WHO READS IT: the owner at the frame gate; the implementer (experiments, on a branch
that is never merged); the verifier (evidence per criterion); the design-reviewer (challenges the recommendation);
the owner again at the decision gate, where the output is an ADR.

THE ONE RULE: criteria must be able to make an option LOSE. A spike whose criteria can only be satisfied is a
demo, and its "decision" was made before it started.

CHECKS: all ## headings; every decision criterion has a disqualifying result; timebox present; options ≥ 2.
-->
# {{ID}} · Spike frame

## Decision to make
<!-- One sentence: "Choose <X> for <Y> by <date>." Then who owns the decision and what happens if it is not made. -->

## Questions
<!-- The uncertainties that block the decision. Each must be answerable by an experiment or a measurement, not by opinion. -->
| Id | Question | Why it matters |
| --- | --- | --- |
| Q-1 | | |

## Options
<!-- At least two, including "do nothing / keep the current approach" when it is viable. Known for/against are the prior; the spike tests them. -->
| Option | One-line description | Known for | Known against |
| --- | --- | --- | --- |
| A | | | |
| B | | | |

## Decision criteria
<!--
Each row: how it is measured (a command, a benchmark, a checklist), and the result that DISQUALIFIES an option
regardless of its other merits. Weights are for ranking the survivors, not for rescuing a disqualified option.
GOOD: C-2 | p95 redeem latency under 50 rps | k6 script, 3 runs, staging-like container | > 500 ms | 3
BAD:  C-2 | performance | judgement | — | 3
-->
| Id | Criterion | Measured by | Disqualifying result | Weight |
| --- | --- | --- | --- | --- |
| C-1 | | | | |

## Timebox
<!-- The budget-guard caps the item at these tokens; the default option applies when the timebox expires without a clear winner. -->
**Budget:** {{hours}} hours of agent time, {{tokens}} tokens · **Ends:** {{date}} · **If unresolved:** default option = 

## Out of scope
<!-- What the spike will not evaluate even though it is tempting (e.g. "pricing of vendor B", "migration of existing data"). -->
- 

## Open questions
| Id | Question | Recommended answer | Status |
| --- | --- | --- | --- |

## Since the last gate
<!-- "First request." or the owner's note verbatim with a line per clause on what changed. -->
