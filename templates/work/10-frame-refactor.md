<!-- concordia: kind=frame-refactor schema=1 -->
<!--
WHO FILLS THIS: analyst. WHO READS IT: the owner at the frame gate; the architect (target structure); the
test-engineer (every INV becomes a characterization test, written and green BEFORE any move); the verifier
(equivalence: suite, API diff, performance parity).

THE ONE RULE: a refactor changes structure and preserves behaviour. If you cannot list invariants, this is a
feature in disguise — say so and stop. If the public contract must change, that is a feature with a migration.

CHECKS: all ## headings; at least one invariant; success metric has a before number and a target; public
contracts table says whether each may change; size inputs filled.
-->
# {{ID}} · Refactor frame

## Motivation
<!--
The cost the current structure imposes, with a dated example from recent work: "FEAT-9 needed edits in four
modules to add one field (commits a1b2…, c3d4…); BUG-4 and BUG-7 were both caused by duplicated validation."
"It is ugly" is not a motivation; "it costs us X per change" is.
-->

## Boundary
<!-- Inside = may change shape. Outside = must not change, including callers, schemas, CLIs, events, timings. -->
### Inside (will change)
- 
### Outside (must not change)
- 

## Invariants to preserve
<!--
Behaviour that must be identical before and after, observable from outside the boundary, including behaviour
that looks wrong (log it as an observation; a refactor does not fix bugs). Each is pinned by a named test that
exists or that test-engineer will write first.
GOOD: INV-2 | totals round half-up to the cent (current behaviour, see O-1) | tests/billing/test_char_total_rounding.py
BAD:  INV-2 | billing keeps working | the suite
-->
| Id | Invariant | Pinned by (existing test or new characterization test) |
| --- | --- | --- |
| INV-1 | | |

## Public contracts
<!-- Every API, schema, CLI, event or file format crossing the boundary. "no" in the second column is the default. -->
| Contract (API, schema, CLI, event) | Allowed to change? | If yes, how announced |
| --- | --- | --- |
| | no | |

## Success metric
<!--
A number today and a target, measured by a command the verifier can run: cyclomatic complexity, duplication %,
p95 latency, build time, module count, lines per change. One or two metrics; "cleaner" is not one.
-->
| Metric | Before | Target | Measured how |
| --- | --- | --- | --- |
| | | | |

## Performance budget
<!-- From quality-bar.md; the verifier checks parity within it, e.g. "p95 of /invoice within ±5% of baseline (k6 script)". -->

## Rollout
<!-- Behind a flag when callers are numerous or external; in slices when the planner can cut tracks along them. -->
- Behind a flag: yes / no
- Can ship in slices: yes / no (if yes, the planner cuts tracks along them)

## Size inputs
| Input | Value |
| --- | --- |
| Modules touched | |
| Flagged modules touched | yes / no |
| Public contract change | yes / no |

## Open questions
| Id | Question | Recommended answer | Status |
| --- | --- | --- | --- |

## Since the last gate
<!-- "First request." or the owner's note verbatim with a line per clause on what changed. -->
