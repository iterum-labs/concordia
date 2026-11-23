---
name: gate-packets
description: How the lead writes a gate packet a owner can decide on in minutes: the seven fixed blocks, writing a TL;DR for someone who has not read the artifacts, the delta since the last gate, surfacing risks and questions with recommendations, and the evidence rules. Injected into lead.
when_to_use: writing a gate packet, requesting a gate, TL;DR for an approver, since the last gate, packet hash
user-invocable: false
---
# Gate packets

A packet exists so that the owner spends minutes, not an hour, and still decides well. Every sentence either helps the decision or is cut.

## The seven blocks, always in this order
1. **Decision needed** — one line: *approve the design in `20-design.md` for FEAT-12*. Never two decisions in one packet.
2. **TL;DR** — at most five lines, for a reader who has not opened any artifact and will not. Line 1: what is proposed, in the user's terms. Line 2: the one choice inside it that matters most (the decision that is hardest to reverse). Line 3: the main risk and its mitigation. Line 4: what changed since the last gate, in one clause, or "first request". Line 5: your recommendation and why, in ten words.
3. **Since the last gate** — the previous decision and the owner's note verbatim, then what changed because of it, point by point. On a first request: "First request."
4. **Evidence** — the computed block for this gate, untouched. You may add one line of annotation beneath a table; you may not change a number, omit a row or reorder.
5. **Risks you should weigh** — three at most, each with its consequence and what the design or plan does about it. A risk without a mitigation is an escalation, not a bullet.
6. **Open questions** — each with the agent's recommended answer in bold and what happens if the owner says nothing (the recommendation is taken and recorded as `assumed`).
7. **How to decide** — the three exact commands with the item id and gate name filled in, the PR review alternative, and the packet hash on the last line.

## Writing the TL;DR
- Write it last, after the evidence is in front of you (`packet evidence <ID> --gate <gate>` prints it).
- No ids, no file names, no agent names in it; those belong below.
- Name trade-offs as trade-offs: *"stores hashes, so support can't look up a link by value; a link id is added for that"*.
- If you cannot write line 2 (the choice that matters), the stage has not finished deciding; send the artifact back before requesting the gate.
- Read it as the owner: can they approve from these five lines alone? If not, rewrite; do not add a sixth.

## Since the last gate
Quote the note exactly, even if it was terse. For each clause of the note, one line: what was changed, where. If a clause was not addressed, say so and why; never let the owner discover it in the artifact.

## Evidence rules
- A gate whose profile entry lists `requires` is refused by `ledger request` until every named fact holds. `doctor_green` and `harness_green` mean: run `/concordia:doctor` on the current tree first and commit `readiness.*`; `review_clean` and `verify_pass` mean the artifacts say so. Do not argue with a refusal; fix the cause.
- The block is rendered by the engine, never assembled by hand: `bin/concordia packet evidence <ID> --gate <gate> --write` puts it under `## Evidence` in the packet, and `ledger request` renders it again at the moment of the request, so the numbers the owner sees are the state at that moment and the packet hash covers them. Preview with `packet evidence <ID> --gate <gate>` (no `--write`) while you draft; the merge block runs `test` and the coverage tool, cached per working-tree state, so a preview and the request do not run the suite twice.
- Every row is computed; a value the engine could not compute reads `unknown (<reason>)`. Leave it: the reason is the evidence. Hiding the gap is the only failure.
- Annotations are lines beginning with `Note:` beneath the block; they survive a re-render. An annotation explains a number; it does not argue with it. Any other edit inside the section is discarded on request.
- The block ends with `Evidence hash:`; `gate.requested` carries that hash beside the packet hash.

## Risks and questions
- A risk is something that could still go wrong after approval; a defect that should be fixed before approval is not a risk, it is a reason not to request the gate yet.
- A question is something only the owner can answer (scope, priority, acceptance of a risk); a question the agents could have answered by reading the baseline is a defect in the stage.
- Every question carries a recommendation so that silence is a decision, not a stall.

## Re-requests
A second packet for the same gate is a **diff against the owner's feedback**, not a fresh document: TL;DR line 4 and *Since the last gate* carry the weight; the rest is regenerated.

## Headless surface
The same packet is posted as the PR comment, word for word, with the label `gate:<name>`. Do not write a shorter version for GitHub.

## Worked TL;DR (design gate)
> Passwordless sign-in by emailed link, valid 15 minutes, single use.
> Key choice: we store only a hash of the link token, so a database leak cannot be used to log in.
> Main risk: a redeem storm could slow all logins; mitigated by a rate limit per email and per IP (D-6), load-tested in T-9.
> Since G-frame: SSO removed from scope as you asked; two criteria dropped, one added for expiry.
> Recommend approve; the two ADRs match the charter's data-leak constraint.

## Anti-patterns
- A TL;DR that summarises the artifact instead of framing the decision.
- Typing a number into Evidence.
- Risks with no mitigation; questions with no recommendation.
- Asking the owner to read the artifact "for details" in the TL;DR.
- Requesting a gate with a known defect and a note that says "will fix after".
