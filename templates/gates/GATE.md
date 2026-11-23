<!-- concordia: kind=gate schema=1 gate={{gate}} -->
<!--
WHO FILLS THIS: the lead, via the gate-packets skill; the Evidence block is rendered by the engine, and
`concordia ledger request` then stamps the packet hash and appends gate.requested. WHO READS IT: the owner — in the terminal (`/concordia:gate`), or as the opening comment on the
PR (same text, same hash). This is the only document the approver is expected to read; everything else is a link.

THE ONE RULE: the approver must be able to decide in two minutes from the TL;DR and the Evidence alone, and the
decision must be about a specific artifact at a specific path. Numbers come from the engine; the lead's words
go only in TL;DR, Risks and Open questions.

CHECKS: the gate.decided event must quote the packet hash printed at the bottom; a packet edited after request
no longer matches and the decision is refused; every ## heading is required; evidence block hash must verify.
-->
# GATE-{{gate}} · {{ID}} · {{gate title}}

**Decision needed:** {{one line: approve the <artifact> at <path>}}
**Item:** {{ID}} ({{kind}}, size {{size}}) · **Attempt:** {{n}} · **Requested:** {{timestamp}}

## TL;DR
<!--
Three to five numbered lines. Line 1: what is proposed, in the user's terms. Line 2: the one trade-off or the one
irreversible choice. Line 3: what the approver is NOT being asked (scope out, later gates). Lines 4–5 only if
the evidence contains a number that needs a sentence of context.
GOOD: 1. Approve the design for single-use magic links (ADR-014): hashed tokens, 15-minute expiry, 410 on reuse.
      2. Trade-off: a store lookup per redeem (vs stateless signed links) buys revocation, which the charter requires (C-3).
      3. Not asked today: the rate-limit policy — it is OQ-2 with a recommended default, decided at plan.
BAD:  1. The design is complete and covers all criteria.  (the evidence says that; this line says nothing)
-->
1. 
2. 
3. 

## Since the last gate
<!-- Attempt 1: "First request." Otherwise the previous decision and the note verbatim, then one line per clause of the note saying what changed and where (artifact and section). The approver checks that their last note was honoured before reading anything else. -->

## Evidence
<!-- Rendered by `concordia packet evidence <ID> --gate <gate> --write` per templates/gates/evidence-blocks.md, and rendered again by `ledger request` at the moment of the request. Agents may add annotation lines beginning "Note:" beneath the block; they survive a re-render. Anything else written here is discarded; a number is never typed. The block ends with its own hash, quoted in gate.requested. -->
{{evidence}}

## Risks you should weigh
<!--
Only risks the evidence cannot show: things that are true but not measurable yet (a dependency's roadmap, an
assumption about traffic, an unverified claim in an inferred baseline). Each with the mitigation already in the
artifact or an honest "none yet". Not a repeat of the design's Risks table; the two or three that matter to THIS
decision.
-->
- 

## Open questions
<!-- Each a decision the approver can make with one word, with the agent's recommended answer in bold and what the recommendation assumes. An approve-with-changes note usually answers these. -->
| Id | Question | Recommended answer |
| --- | --- | --- |
| | | **…** |

## How to decide
Terminal:

    /concordia:gate approve {{ID}} {{gate}} "<note>"
    /concordia:gate approve-with-changes {{ID}} {{gate}} "<what to change>"
    /concordia:gate reject {{ID}} {{gate}} "<reason>"

GitHub: submit a review on PR {{pr}} whose body begins with `/concordia:gate <decision> {{gate}} "<note>"`.

<!-- approve continues. approve-with-changes continues and the next agent's brief opens with your note under "The owner said". reject re-runs the stage this gate judged with your note as the first paragraph of the brief, counts toward the profile's gate_reject loop budget, and requests the gate again; that packet's "Since the last gate" quotes your note and answers it clause by clause. A note is required for both approve-with-changes and reject. -->

**Packet hash:** `{{sha256}}` <!-- the gate.decided event must quote this -->
