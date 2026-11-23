<!-- concordia: kind=proposal schema=1 -->
<!--
WHO FILLS THIS: any agent that finds the baseline wrong or incomplete while working an item (usually the
architect, a reviewer or the retro-analyst), one file per proposal under the item's proposals/. WHO READS IT:
the owner at the baseline gate (approves or rejects each; the change is applied only after approval, by a chore
or as part of the item's merge); the retro-analyst (unapplied proposals that recur are a signal).

THE ONE RULE: a proposal is the change itself, ready to apply, plus the evidence that motivates it. An agent
never edits a baseline file directly; the path-guard blocks it and the baseline gate is where the owner decides.

CHECKS: all ## headings; Class is one of the listed values; Evidence links an artifact and an id; status is
updated by the gate decision, never by the proposer.
-->
# P-{{n}} · {{title}}

**From item:** {{ID}} · **Stage:** {{stage}} · **Class:** baseline (charter / architecture / ADR / conventions / quality bar / module map) · **Status:** proposed / approved / rejected

## Change
<!--
The exact text or unified diff against the baseline file, so approval means "apply this" and nothing is
reinterpreted.
GOOD: conventions.md, ## Errors and logging — add row: "Never log a raw token or link; log sha256[:8] | lint rule `no-raw-token-log` (CHORE-9)"
BAD:  "We should be stricter about logging secrets."
-->

## Evidence
<!-- The finding, loop, decision or question in this item that motivates it, with the artifact and id (60-review.md F-9; 80-learn.md loop 1). One proposal per cause; if two items produced the same evidence, cite both. -->

## Consequence if not applied
<!-- What recurs, in one or two sentences: the class of defect that reviewers will keep finding by hand, the loop that will keep happening. -->

## Decision
<!-- Filled from the ledger's gate.decided event for the baseline gate; the note is the owner's, verbatim. -->
| Date | Gate event | Decision | Note |
| --- | --- | --- | --- |
