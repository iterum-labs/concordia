---
name: doctor
description: Run the readiness check and explain it. Verifies engine lock, settings rules, baseline and its gate, every required capability by executing it, protected paths, branch protection, staging health, optional memory server; writes readiness.md and says which kinds may start. Never fixes anything. owner-invoked only.
argument-hint: "[--fix-suggestions]"
disable-model-invocation: true
allowed-tools: Bash(concordia doctor *), Read
---
# /concordia:doctor

Run `concordia doctor $ARGUMENTS` and read `docs/concordia/baseline/readiness.md`.

## Report, in this order
1. **Verdict and allowed kinds** in the first line: *"Red — allowed kinds: discovery"* or *"Green — all kinds"*.
2. **The first red line**, with: what the check means, the evidence doctor recorded, and the single action that resolves it. One red line at a time; the owner fixes in order, because later checks often depend on earlier ones (capabilities before CI, CI before branch protection).
3. The remaining red lines as a short list, each with its resolving action, so the owner can plan.
4. Anything **yellow** (optional checks: memory server absent, staging not configured) as information, not as work.

## How to explain a red line
- *Engine lock mismatch* → "`/concordia:upgrade` migrates the repo to the installed version; until then no item may start, so an item in flight is never moved between gate sets."
- *Settings fragment drifted* → show the exact diff of `deny`/`ask` rules; the owner decides whether to restore it (`/concordia:init --force-settings`) or keep their change and accept that `doctor` stays red.
- *Capability failing* → the command, its exit code and the last lines of output; "make it real in the build stage of inception/discovery, or edit `capabilities.yaml` if the command is wrong".
- *Baseline missing or ungated* → "run the entry kind; the baseline gate turns this green".
- *Branch protection* → the exact settings expected (required check name, one review, no self-approval) and that only a repo admin can set them. If the owner works alone (they cannot approve their own pull requests) or the plan offers no protection for this private repository, the alternative is solo mode: the owner sets `github.protection: solo` in `docs/concordia/project.yaml` by hand. Explain what it gives up (GitHub no longer backs merges; every packet will say so). Never edit the file yourself.
- *Project settings* → the exact value that is wrong and the two it may take (`required`, `solo`).
- *Staging health* → the URL tried and the response.

## Never
Modify a file, run a capability for any purpose but the check, or tell the owner the pipeline can proceed when the verdict is red. If `--fix-suggestions` is given, add the commands the owner would run; still run none of them.
