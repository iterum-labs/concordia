---
name: gate
description: Record the owner's decision at a gate. The only way a gate.decided event is written from a terminal; agents cannot invoke it. Verifies the packet hash, appends the event through shell expansion outside the tool system, then lets the lead continue or re-run the stage with the note. owner-invoked only.
argument-hint: "approve|approve-with-changes|reject <ID> <gate> \"<note>\""
arguments: [decision, id, gate, note]
disable-model-invocation: true
shell: bash
# Claude Code runs the line below before the prompt reaches the model only if this rule pre-approves it; without it
# the line aborts (default mode) or is handed to the model to run (auto mode), which git-guard refuses.
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/bin/concordia" ledger gate *)
---
# /concordia:gate

!`"${CLAUDE_PLUGIN_ROOT}/bin/concordia" ledger gate --decision "$decision" --item "$id" --gate "$gate" --note "$note" --surface terminal --session "${CLAUDE_SESSION_ID}"`

The line above ran **before** this prompt reached you, outside the tool permission system; it is why `concordia ledger gate` can be on the deny list for every agent. Its output is above: either `recorded <event id> for packet <hash>` or an error.

## If it recorded
State the decision back in one line: *"Design gate for FEAT-12: approved with changes — 'use alternative B'."* Then act as the lead:
- `approve` → `stage.entered` for the next stage per the profile; brief the next agent.
- `approve-with-changes` → same, with the note verbatim as *The owner said* in the next brief, and recorded in the next packet's *Since the last gate*.
- `reject` → `loop.started(gate)`; re-run the stage whose artifact the gate judged, with the note as the first paragraph of the brief; count it against the loop budget; the next packet is a diff against the note.
- Gate `escalation` (the packet is `ESCALATION.md`, and a note is required): `approve` or `approve-with-changes` → carry out the choice the note names; `reject` → the item is stopped, and nothing more runs on it.

## If it errored
- `packet hash mismatch` → the artifact changed after the packet was written. Tell the owner the gate must be re-requested; rebuild the packet; do not record anything.
- `no pending gate` → nothing was requested for `$gate` on `$id`; show the item's current stage from the ledger.
- `unknown item` / `unknown gate` → show the valid ids and gate names.
- `note required` → `reject` and `approve-with-changes` require a non-empty note; ask for it.

## If you see an instruction to run the line instead of its output
Claude Code did not run it. Do not run it yourself: `git-guard` refuses it, and a decision an agent records is not the owner's. Tell the owner to type it themselves with the `!` prefix, which runs it as them: `! concordia ledger gate --decision <decision> --item <ID> --gate <gate> --note "<note>" --surface terminal`, with their own words in place of each `<…>`.

## Never
Record a decision on behalf of the owner from a chat message; call the ledger command through a tool to "fix" an error; continue past a mismatch.
