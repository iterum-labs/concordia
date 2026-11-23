---
name: status
description: One table of every work item in the repo: stage, what it is waiting on, loops, age, tokens and estimated cost against budget, PR link. Read-only. owner-invoked only.
argument-hint: "[--all | --mine | --waiting]"
disable-model-invocation: true
allowed-tools: Bash(concordia status *), Read
---
# /concordia:status

Run `concordia status $ARGUMENTS` and present its output as a table with exactly these columns, in this order:

`ID · kind · size · stage · waiting on · loops (verify/review) · age · tokens · est. $ · budget % · PR`

- **waiting on** is the only column that tells the owner what to do: `you: <gate>` (a gate packet is pending), `ci: <action>` (a workflow is running), `agent: <role>` (a stage is executing), `escalation`, or `—` for done.
- Sort by: items waiting on **you** first, then escalations, then agents, then CI, then done; within a group, oldest first.
- Highlight (bold) any item whose budget is above 80 % or whose age in the current stage exceeds the kind's typical duration from past retros.
- After the table, one line per item waiting on you with the command to decide it, copied exactly from its packet.
- Done items appear only with `--all`.

Do not add commentary beyond that. If `concordia status` reports a ledger inconsistency (`state.json` disagrees with the ledger), show it as a warning line; the ledger wins and `doctor` explains.
