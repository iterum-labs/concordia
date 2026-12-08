---
name: resume
description: Resume a work item in this or a fresh session. Sets the active item, rebuilds state from the ledger, reconciles pending gates and CI actions, and continues from the recorded stage. The only correct way to continue an item after a break, a crash or a headless run. owner-invoked only.
argument-hint: "<ID>"
arguments: [id]
disable-model-invocation: true
allowed-tools: Bash(concordia ledger *), Bash(concordia profile *), Bash(concordia doctor *), Bash(concordia complete *), Read, Write
---
# /concordia:resume

Item `$id`.

## Rebuild, never remember
1. Write `$id` to `docs/concordia/.current`.
2. `concordia ledger derive $id` → stage, gates, loops, pending actions, cost. Trust this over anything in your context, memory or a stale `state.json`.
3. `concordia profile get <kind>` for the item's kind and size.
4. `concordia doctor --quick` → if red for a build stage you are about to enter, report and stop.

## Reconcile before continuing
| Last ledger event | What you do |
| --- | --- |
| `gate.requested` without `gate.decided` | Re-print the packet's TL;DR and the commands; end the turn. Do not rebuild the packet unless the artifact's hash changed since the request (then rebuild and re-request, saying why). |
| `gate.decided` not yet acted on | Apply it: approve → next stage; approve-with-changes → next stage with the note in the brief; reject → re-run the stage with the note as the first paragraph. |
| `action.requested` without `action.executed` | Say which action is pending in CI and end the turn; never perform it yourself. |
| `action.executed` with `result: failed` | Escalate with the run id; do not retry. |
| `escalation.raised` unresolved | Show `ESCALATION.md` and the options, and the two answers: `/concordia:gate approve <ID> escalation "<choice>"` or `reject` to stop the item. End the turn; no agent starts until it is answered. |
| `gate.decided` on `escalation` | approve or approve-with-changes → carry out the choice in the note; reject → the item is stopped: say so and end. |
| `stage.entered` without `stage.exited` | The stage was interrupted. Check whether the artifact exists and passes `artifact check`; if yes, treat as exited; if no, re-spawn the stage agent with any partial artifact path noted as *partial, overwrite*. |
| `stage.exited` | Enter the next stage per the profile; after the last stage, `concordia complete <ID>`. |

## In-flight worktrees
Implementers work in worktrees of their own under `.claude/worktrees/`, on branches Claude Code names (`worktree-agent-<id>`). Their branches may hold commits not yet merged into the item branch. List `git worktree list`, and for each builder branch `git log <item-branch>..<branch>`; merge completed work (`git merge --no-edit <branch>`) before re-entering build; never discard a builder's branch.

## Say what you found
One short message before continuing: stage, loop count, what was pending, what you reconciled, what happens next. The owner may have been away for a day; this is their orientation.

## Never
Infer the stage from file names or your memory; re-run a completed stage "to be safe"; act on a decision that is not in the ledger.
