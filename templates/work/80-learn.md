<!-- concordia: kind=learn schema=1 -->
<!--
WHO FILLS THIS: retro-analyst, from `concordia report`, the ledger, all artifacts and the git log. WHO READS IT:
the owner (proposals to accept or reject; questions); the lead (loop statistics feed its memory); the engine
maintainers (engine-class proposals become issues).

THE ONE RULE: attribute every loop and rejection to the earliest stage where a CHEAP check would have caught it,
and name that check precisely. "Be more careful" is not a check. Proposals are the exact text to apply, with
the event that justifies them.

CHECKS: all ## headings; every loop in the ledger has a row in Loops and rejections; proposals have a class,
evidence id and target file.
-->
# {{ID}} · Retro

## Timeline
<!-- From `concordia report`; one row per stage, loops as extra attempts. Numbers come from the ledger, never estimated. -->
| Stage | Started | Duration | Loops | Tokens | Est. cost (at API list) |
| --- | --- | --- | --- | --- | --- |
| frame | | | | | |
| design | | | | | |
| plan | | | | | |
| build | | | | | |
| verify | | | | | |
| review | | | | | |
| release | | | | | |
| **Total** | | | | | vs budget: n % |

## Loops and rejections
<!--
One row per loop.started, gate reject and escalation. "Should have been caught at" is the earliest cheap stage.
GOOD: verify loop 1 (AC-3 fail: expired link → 500) | the frame's AC-3 stated no boundary and no failure response;
      the rubric accepted "handled gracefully" | frame | rubric line: "every criterion with a limit states the
      limit and the behaviour one unit past it"
BAD:  verify loop 1 | implementer missed the expiry case | build | be more careful
-->
| Event | What happened | Stage that should have caught it | Missing check |
| --- | --- | --- | --- |
| | | | |

## Cost
<!-- By loop (the cost of each re-run), by tier, cost of gate rejections. A tier downgrade is proposed only for a stage whose review produced no blocker or major; cite the findings. -->
- By loop: 
- By tier: judgment n % · execution n % · cheap n %
- Cost of gate rejections (re-runs they caused): 
- Tier downgrade candidates (only stages with no blocker findings): 

## Proposals
<!--
Class: baseline (ADR, convention line, module map, quality bar — written as the change itself, ready for the
baseline gate) · engine (an issue for concordia-engine naming the hook, profile, template or rubric line) ·
conventions (CLAUDE.md or conventions.md text) · role-notes (a line for a role's MEMORY.md).
GOOD: P-2 | engine | add to rubric frame.md: "every criterion with a time or size limit states the limit and the behaviour one unit past it" | 10-frame.md AC-3 attempt 1; 50-verify.md loop 1; 60-review.md F-2 | concordia-engine/hooks/rubric/frame.md
-->
| Id | Class | Proposal (exact text or diff) | Evidence from this item | Target file |
| --- | --- | --- | --- | --- |
| P-1 | baseline / engine / conventions / role-notes | | | |

## Memory promotions
<!-- Episodic notes and the roles' *Notes for the retro* worth keeping become role notes (`concordia complete` appends them; no agent writes a notes file); a role note that recurred across items becomes a baseline proposal; stale role notes are listed for trimming. -->
| From | To | Note |
| --- | --- | --- |
| episodic, or a role's *Notes for the retro* | role notes (`<role>/MEMORY.md`) | |
| episodic decision without an ADR | baseline proposal (the ADR) | |
| global preference not in conventions | conventions proposal | |
| role notes | baseline proposal | |

## Open questions for the owner
<!-- Decisions only the owner can make: accept a proposal class, change a budget, retire a convention. -->
- 
