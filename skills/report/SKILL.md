---
name: report
description: The story of one work item from its ledger: timeline per stage with duration and cost, loops and gate decisions with notes, actions, and the trace matrix. Read-only; the owner view of what the retro-analyst also reads. owner-invoked only.
argument-hint: "<ID> [--cost | --timeline | --matrix | --lessons]"
arguments: [id]
disable-model-invocation: true
allowed-tools: Bash(concordia report *), Bash(concordia trace *), Bash(concordia cost *), Read
---
# /concordia:report

Run `concordia report $id $ARGUMENTS`. Present, in this order unless a flag narrows it:

1. **Header**: id, kind, size, current stage, verdict so far (in progress / merged / deployed / stopped), PR.
2. **Timeline**: one row per stage attempt: stage · attempt · started · duration · agent(s) · tokens · est. $ · exit (gate requested / looped / escalated). Loops appear as additional attempts, so the cost of a loop is visible as a row, not a footnote.
3. **Gates**: one row per `gate.requested`/`gate.decided` pair: gate · requested · decided · decision · note (verbatim) · surface. A requested gate with no decision shows as pending with its age.
4. **Cost**: by stage, by loop, by tier; total against the budget; the single most expensive attempt named.
5. **Trace matrix** (`--matrix` or when the item is at or past review): AC → tasks → tests → verify verdict → findings → resolution. Gaps are shown as empty cells, never hidden.
6. **Actions**: push, merge, deploys with run ids and results.

With `--lessons`, also show the `80-learn.md` proposals and their fate (filed / approved / rejected) if the item has reached learn, and the attribution table.

Money is shown as *est. at API list price* with the price table's date; tokens are the primary figure. Never estimate a missing number; show it as missing with the reason the report gives.
