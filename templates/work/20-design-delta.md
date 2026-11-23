<!-- concordia: kind=design-delta schema=1 -->
<!--
WHO FILLS THIS: architect (delta mode); security-architect appends the threat model when a flagged module is
touched. WHO READS IT: the owner at the design gate; the planner (every D becomes tasks); the implementer (builds
exactly this); the code-reviewer (judges conformance to it, not to taste); the release-manager (data changes →
migration and rollback).

THE ONE RULE: every criterion maps to an element, every decision has a rejected alternative and a cost. A design
that leaves a criterion uncovered or a decision unrecorded will loop at review or be relitigated at the gate.

CHECKS: all ## headings; Design elements and Coverage check tables present; every AC/INV referenced exists in the
frame; every ADR listed has a file under adr/; no placeholders.
-->
# {{ID}} · Design

## Approach
<!--
Five lines at most: the shape of the change, the shape you rejected and why in one clause, and the one choice
that is hardest to reverse. If this takes more than five lines, the shape is not yet clear to you.
GOOD: "Links are single-use rows keyed by sha256(token) in the auth store (ADR-014); redeem is one transaction
that marks the row consumed and creates the session; HTTP maps Expired/Consumed to 410 through the existing
ErrorMapper. Rejected: stateless signed links — no revocation, fails C-3 of the charter."
-->

## Design elements
<!--
One row per thing to build or change, at the granularity the planner can turn into one to three tasks. Each names
the criteria it satisfies and its module from the module map. "Kind" tells the reviewer where to look for risk.
GOOD: D-2 | LinkService.redeem: lookup by hash, reject expired/consumed, mark consumed + create session in one transaction | AC-2, AC-4, AC-9 | auth | new
BAD:  D-2 | handle expired links properly | AC-2 | auth | changed   (the criterion restated; no mechanism)
-->
| Id | Element | Satisfies | Module(s) | Kind (new / changed / removed) |
| --- | --- | --- | --- | --- |
| D-1 | | AC-1 | | |

## Coverage check
<!-- Every AC/INV from the frame, with the D(s) that cover it. A gap is fixed by adding an element, never by dropping a criterion. `concordia trace matrix` regenerates this; keep it consistent. -->
| Criterion | Covered by |
| --- | --- |
| AC-1 | D-1 |

## Contracts
<!--
Every API, event, CLI or schema the change creates or alters, before → after, with what a client on the old
version experiences during rollout and how the change is announced (changelog, version, deprecation header).
"None" is an acceptable row; a missing table is not.
-->
| Contract | Change | Compatibility | Announced how |
| --- | --- | --- | --- |
| | | | |

## Data changes
<!--
Each store touched: the change, the migration (expand → deploy → migrate → contract when the running version
must keep working), the rollback, and volume/duration at the charter's scale. Partial-failure behaviour belongs
in the element that writes.
-->
| Store | Change | Migration | Rollback | Volume / duration |
| --- | --- | --- | --- | --- |
| | | | | |

## Decisions
<!-- One ADR file per row under adr/ (templates/baseline/adr.md): context, decision, ≥1 rejected alternative, ≥1 harder consequence, compliance check. Supersede; never edit an accepted ADR. -->
| ADR | Decision | Supersedes |
| --- | --- | --- |
| ADR-{{nnn}} | | |

## Modules touched
<!-- From the module map in capabilities.yaml; keep the map updated in the same change if a module is added or moves. The Flagged column decides whether security-architect runs. -->
| Module | Flagged | Owner | Why touched |
| --- | --- | --- | --- |
| | yes / no | | |

**Touches a flagged area:** yes / no → security-architect required: yes / no

## Risks
<!-- Things that can still go wrong after approval, each with a mitigation that is an element or a future task. A risk with no mitigation is a reason not to request the gate yet. -->
| Risk | Likelihood | Impact | Mitigation (D-n or T-n) |
| --- | --- | --- | --- |
| | | | |

## Test strategy
<!-- Per criterion: the lowest level that can observe the outcome (unit / integration / e2e) and where the test lives; test-engineer follows this. -->
| Criterion | Level (unit / integration / e2e) | Where | Notes |
| --- | --- | --- | --- |
| AC-1 | | | |

## Threat model
<!-- Appended by security-architect when a flagged module is touched (see the threat-model skill for the table). Otherwise write exactly: "Not required: no flagged module touched." -->

## Since the last gate
<!-- "First request." or the owner's note verbatim with a line per clause on what changed (superseding ADRs listed). -->
