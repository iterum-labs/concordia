<!-- concordia: kind=backlog schema=1 -->
<!--
WHO FILLS THIS: the planner at inception (features after the walking skeleton) and discovery (remediation
chores ordered by the first red doctor line); the analyst adds rows from "Scope out" and the retro-analyst from
observations outside the criteria; the owner reorders at will. WHO READS IT: the owner (what to `/concordia:start`
next); the analyst (an ask that matches a reserved id reuses it).

THE ONE RULE: ordered, with a reason for the order. "Why now" is one clause that would change if the row moved.
A row with no reason is parked.

CHECKS: all ## headings; the main table non-empty after inception or discovery; reserved ids are not reused.
-->
# Backlog

<!-- Ordered. The first item after inception is the walking skeleton; after discovery, the remediation chores doctor needs first. -->

<!--
GOOD (inception): 1 | FEAT-1 | feature | Walking skeleton: book one appointment end to end | proves every pipe end to end | — | M | ready
GOOD (discovery): 1 | CHORE-1 | chore | Make `test` run in CI (currently local-only) | first red line in readiness.md; nothing can merge before it | — | S | ready
BAD:  3 | FEAT-7 | feature | Improve dashboard | users asked | — | M | ready
-->
| Order | Id (reserved) | Kind | Title | Why now | Depends on | Size (guess) | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | FEAT-1 | feature | Walking skeleton: … | proves every pipe end to end | — | M | ready |

## Parked
<!-- Not forgotten, not scheduled; "Revisit when" is an event (a metric crossing, a dependency shipping, a customer asking twice), so the row can come back on its own. -->
| Id | Title | Why parked | Revisit when |
| --- | --- | --- | --- |
