<!-- concordia: kind=charter schema=1 -->
<!--
WHO FILLS THIS: the analyst at inception (from 10-frame-inception.md, promoted at the baseline gate) or at
discovery (from README, docs and the frame, with gaps as questions). WHO READS IT: every agent, every item — the
analyst scopes against the horizon and non-goals; the architect designs within the constraints; the verifier and
release-manager read Environments and ownership; the retro-analyst measures against Success metrics.

THE ONE RULE: the charter says what the product must do and must not do in terms a user would recognise, with a
number wherever a number exists. Anything about HOW is architecture; anything about quality thresholds is the
quality bar. Changed only by a proposal approved at the baseline gate.

CHECKS: all ## headings; Users, Horizon and Environments tables non-empty; no placeholders after the gate.
-->
# Charter

<!-- Canonical. Changed only through a proposal approved at the baseline gate. -->

**Approved:** {{date}} · **Baseline gate event:** {{ledger ref}}

## Vision
<!--
Two sentences: who, what, and the outcome that would make the project unnecessary to explain. No adjectives
that a competitor could also claim.
GOOD: "Small clinics book and reschedule appointments from one screen, and patients confirm by SMS without an
account. Success looks like a receptionist never phoning a patient to confirm."
BAD:  "A modern, scalable platform for seamless appointment management."
-->

## Users
<!-- One row per distinct job, not per persona label. "Today's alternative" is what they do now (a spreadsheet, a competitor, nothing) — it sets the bar every feature has to beat. -->
| User | Job to be done | Frequency | Today's alternative |
| --- | --- | --- | --- |

## Horizon
<!-- Per release: the Must list is the shortest list that makes the release worth shipping; the Must-not list is what a reasonable person would otherwise assume is included. The first release after inception is the walking skeleton plus one real job. -->
| Release | Must | Must not |
| --- | --- | --- |

## Non-goals
<!-- Things the project will not do even if asked, with the reason, so the analyst can decline a frame without re-arguing it. -->
- 

## Constraints
<!--
Kind: legal / regulatory / technical / organisational / budget / time. Source: the document, person or contract
that imposes it — a constraint without a source is a preference and belongs in conventions or an ADR.
GOOD: regulatory | Patient data stays in EU-resident storage | GDPR art. 44; DPA with clinic group, §3
-->
| Kind | Constraint | Source |
| --- | --- | --- |

## Success metrics
<!-- Measurable from the running system, with the current value (or "unmeasured" and the item that will measure it). Retros report against these. -->
| Metric | Baseline | Target | By when |
| --- | --- | --- | --- |

## Environments and ownership
<!-- Real names and URLs. The gate approver list is also `docs/concordia/baseline/approvers`; the production reviewer is the GitHub environment reviewer; On call is the name the release packet prints. -->
| Role | Person or system |
| --- | --- |
| Gate approver(s) | |
| Production deploy reviewer | |
| On call | |
| Staging | url |
| Production | url |

## Change log
<!-- One row per approved proposal that changed this file; the Proposal column is its P-id and item. -->
| Date | Proposal | Change |
| --- | --- | --- |
