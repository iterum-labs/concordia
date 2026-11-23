<!-- concordia: kind=adr schema=1 -->
<!--
WHO FILLS THIS: the architect (one file per decision, via the adr skill); the retro-analyst for baseline
proposals; discovery writes them with status "inferred". WHO READS IT: the owner at the design or baseline
gate (the Decision and Harder consequences are what they approve); every later architect (an accepted ADR is
not reopened — it is superseded by a new one); the code-reviewer (Compliance is a review item).

THE ONE RULE: a decision with no rejected alternative and no cost is not a decision, it is a description.
Write it so that someone who disagrees in a year can see which force they would have weighed differently.

CHECKS: all ## headings; Alternatives table has ≥ 1 row; Harder has ≥ 1 bullet; status is one of the listed
values; an accepted ADR is never edited — supersede it.
-->
# ADR-{{nnn}} · {{title}}

**Status:** proposed / accepted / inferred / superseded by ADR-nnn / deprecated
**Date:** {{date}} · **Item:** {{ID}} · **Deciders:** {{owner}} (gate) · **Confidence (inferred only):** high / medium / low

## Context
<!--
The forces, three to six sentences: the requirement or constraint that makes a choice necessary, what hurts
today, and anything that rules options out before they are considered (charter constraints, existing ADRs).
GOOD: "Magic links must be revocable (charter C-3) and must survive a restart of the api container. Today the
prototype signs a JWT with no server state, so a leaked link stays valid until expiry. The auth store already
holds sessions in Postgres (ADR-007)."
-->

## Decision
<!-- One sentence, active voice, present tense: "We will store one row per link keyed by sha256(token) in the auth store and mark it consumed on redeem." -->

## Alternatives considered
<!--
At least one. "Why not" is argued in terms of the forces in Context, not of taste.
GOOD: Stateless signed links (JWT) | No revocation — fails C-3; a leaked link cannot be invalidated before expiry.
BAD:  Stateless signed links | Less secure.
-->
| Alternative | Why not |
| --- | --- |

## Consequences
### Easier
- 
### Harder
<!-- At least one. The thing a future maintainer will curse: an extra lookup per request, a migration on every token format change, a dependency to keep patched. -->
- 

## Evidence (inferred ADRs)
<!-- Discovery only: the files, configs or commit history that embody the decision, so the owner can confirm it at the baseline gate. Empty for authored ADRs. -->
- 

## Compliance
<!-- How we know the decision is still being followed: a lint rule, a test, an import contract, or a review item phrased as a check ("no module other than auth reads links table"). "Review" alone is acceptable only with the exact check written out. -->
