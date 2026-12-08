---
name: upgrade
description: Move a repository from its pinned engine version to the installed one: shows the change in profiles, schemas and hooks, refuses while an item is between a gate request and its decision, migrates artifacts and the settings fragment, rewrites the lock in its own commit, and re-runs doctor. owner-invoked only.
argument-hint: "[--dry-run] [--to <version>]"
disable-model-invocation: true
allowed-tools: Bash(concordia upgrade *), Bash(concordia doctor *), Bash(concordia status *), Bash(git add *), Bash(git commit *), Read
---
# /concordia:upgrade

## Before anything, explain the change
Run `concordia upgrade --dry-run` and show the owner:
- From version → to version.
- **Profile changes**: any stage added, removed or reordered, any gate added or made conditional, loop or budget defaults changed — per kind.
- **Schema changes**: headings or tables added to templates; which existing artifacts would fail the new check and what the migration does to them (adds the section as empty with a `migrated:` marker; never invents content).
- **Hook changes**: new or changed guards, in one line each.
- **Settings fragment changes** (`settings` in the dry run): the rules, env entries, hooks and settings such as `worktree.baseRef` it will add to `.claude/settings.json`. It adds only what is missing; a value the owner set is kept, and `doctor` reports one the engine needs otherwise.
- **Engine files** (`engine_files` in the dry run): which engine-owned workflows and the engine action it will `write` or `rewrite`, and which it will `keep` because the owner changed them. A kept file still carries the old engine's install; the owner applies the engine's version by hand.

## Refuse when
- Any item has a `gate.requested` without a `gate.decided`: an upgrade must not change the packet or the gate set under a pending decision. Show the items (`concordia status --waiting`) and stop; the owner decides the gates first. An open escalation does not block: its packet is `ESCALATION.md`, which no upgrade changes, and when it reports an engine defect, upgrading is how the owner prepares the answer. Tell the owner to answer it after the upgrade, so the lead continues on the new engine.
- `--to` names a version older than the lock unless `--allow-downgrade` is also given, and even then only with a dry run shown first.

## Migrate
With the owner's explicit go-ahead in this conversation (the dry run is not consent):
1. `concordia upgrade --to <version>`: migrates artifacts and baseline templates, merges the settings fragment (reporting conflicts rather than overwriting a rule the owner changed), rewrites `engine.lock`.
2. Commit **only** the upgrade in its own commit: `chore(concordia): upgrade engine <from> → <to>`: the lock, the ledgers, `.claude/settings.json` if it changed, and each engine file the upgrade wrote. Never mix it with item work. Pushing changed workflow files over HTTPS needs the `workflow` scope; `doctor` says so.
3. Run `concordia doctor` and report. A new red line introduced by the upgrade is expected sometimes (a new required capability); say what resolves it.

## Items in flight
An item between stages continues on the new version from its next stage; its ledger records `engine.upgraded` with both versions so the retro can attribute oddities. Tell the owner which items this affects.

## Never
Upgrade with a pending gate; rewrite a owner-changed settings rule silently; invent content for a new required section; push.
