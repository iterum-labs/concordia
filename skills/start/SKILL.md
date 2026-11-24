---
name: start
description: Start a work item. Validates kind against readiness and the id against existing items, creates the item folder and ledger, saves the ask verbatim, creates the branch and the draft PR (or requests them in headless mode), sets the active item, and hands over to the lead's frame stage. owner-invoked only.
argument-hint: "<kind> <ID> \"<ask>\" [--size S|M|L] [--parent <ID>]"
arguments: [kind, id, ask]
disable-model-invocation: true
allowed-tools: Bash(concordia start *), Bash(concordia ledger *), Bash(concordia doctor *), Bash(git checkout -b *), Bash(git switch -c *), Bash(git ls-remote *), Bash(git add *), Bash(git commit *), Bash(gh pr create *), Read, Write
---
# /concordia:start

Kind `$kind`, id `$id`, ask: `$ask`. Remaining arguments: `$ARGUMENTS`.

## Validate before creating anything
1. **Kind** is one of `feature bugfix refactor spike hotfix inception discovery` and is in `readiness.md`'s allowed kinds. If not, say which kinds are allowed and why (the first red line), and stop.
2. **Id** matches `<PREFIX>-<n>` with the prefix for the kind (`FEAT BUG REF SPK HOT INC DISC`), and `docs/concordia/work/$id/` does not exist. A reused id is refused; suggest the next free number from the backlog.
3. **Ask** is non-empty. If it is one word, ask the owner for a paragraph before continuing; a one-word ask produces a frame nobody can approve.
4. **No other item is mid-stage in this worktree** unless `--parent` names it (a hotfix's post-hoc bugfix, a spike spawned from a design). If `.current` points elsewhere, say so and ask whether to switch.
5. **In a terminal session, the default branch exists on GitHub** (`git ls-remote --heads origin`), because it is the draft PR's base. If it does not, stop and ask the owner to push it once with `! git push -u origin main`; you never push the default branch.

## Create
`concordia start $kind $id --ask "<the ask, verbatim>" --size <S|M|L|auto> [--parent <ID>]`. The ask goes in `--ask`, not on stdin. The CLI:
- creates `docs/concordia/work/$id/` from the kind's templates, writes `00-ask.md` with the ask **verbatim**, and `ledger.jsonl` with `item.created` (kind, size, ask hash, engine version);
- writes `$id` to `docs/concordia/.current`.

It does nothing with git. Then you:
- in a terminal session: create branch `<kind>/$id` from the default branch, commit the folder as `chore($id): open item`, push the branch (`git push -u origin <kind>/$id`; the owner confirms the prompt), and open a **draft PR** titled `$id: <first line of ask>` with the body "Concordia item; packets will be posted as comments". The PR is the GitHub surface for gates from day one;
- in headless mode: append `action.requested: push` and `action.requested: open-pr` instead.

## Hand over
Say in one line what was created (folder, branch, PR URL), then continue as the lead: enter the `frame` stage per the profile and brief the analyst. If the profile's first step is a question batch, the owner will see it immediately; warn them so they do not walk away.

## Hotfix
For `hotfix`, additionally say that the profile is compressed (build → verify → merge gate → deploy gate) and that a full `BUG` item will be created automatically on completion for design and review.

## Never
Overwrite an existing item; paraphrase the ask; start a kind the readiness check forbids; push without the ask prompt.
