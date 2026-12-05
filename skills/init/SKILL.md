---
name: init
description: Prepare a repository for Concordia. Writes the repo template (settings fragment, docs/concordia skeleton, fail-closed capabilities, workflows, CODEOWNERS, CLAUDE.md snippet), pins the engine version, commits, and runs doctor. Idempotent. owner-invoked only.
argument-hint: "[--solo] [--remote <owner/repo>] [--no-commit]"
disable-model-invocation: true
allowed-tools: Bash(concordia init *), Bash(concordia doctor *), Bash(git status *), Bash(git add *), Bash(git commit *), Bash(git ls-remote *), Bash(gh repo view *), Read
---
# /concordia:init

You are preparing this repository for the engine. Arguments: `$ARGUMENTS`.

## Preconditions you check first
1. This is a git repository (`git status`). If not, stop: *"Run `git init` first; Concordia needs a repository to pin and a remote to key memories by."*
2. A GitHub remote exists (`gh repo view`). If not and `--remote` was given, tell the owner the exact `gh repo create` command to run themselves; do not create repositories. The remote must exist **before** the first memory or work item, because the memory server keys everything by it.
3. The working tree is clean, or the owner has said in this message that dirty is fine. Never stash or discard.

## What you run
`concordia init`, adding `--solo` if the arguments include it. `--remote` and `--no-commit` are yours to act on (above and below); never pass them to the CLI. It writes, and never overwrites a file that already exists (`--force-settings` re-merges only the settings fragment):
- `.claude/settings.json` fragment: the engine's `deny` and `ask` rules merged into any existing file (report what was merged).
- `docs/concordia/` skeleton: `baseline/` templates, `work/`, `proposals/`, `_templates` pointer, `.current` absent.
- `docs/concordia/baseline/capabilities.yaml` with every command as a fail-closed stub (`exit 1 "not configured"`).
- `.github/workflows/ci.yml`, `concordia-gates.yml`, `concordia-resume.yml`, and the engine-owned action `.github/actions/concordia-engine/action.yml`, which installs the engine in CI at the engine's current commit; `CODEOWNERS` lines; `CLAUDE.md` snippet appended if absent.
- `docs/concordia/engine.lock` with the plugin version, the checksum of profiles and schemas, the engine's commit, and the hash of each engine-owned file.
- `docs/concordia/project.yaml`, the owner's settings: `github.protection: required`, or `solo` with `--solo`.

## Then
1. Show the owner the list of files written, merged and skipped.
2. Unless `--no-commit`: `git add` exactly those files and commit `chore(concordia): initialise engine <version>`. Never push.
3. Run `concordia doctor` and show the result. On a new repo expect red with **allowed kinds: inception**; on an existing repo, **discovery**. Explain the first red line in one sentence and what resolves it (usually: run the entry kind).
4. Unless `--no-commit`: commit the two files doctor writes, `docs/concordia/readiness.json` and `docs/concordia/baseline/readiness.md`, as `chore(concordia): record readiness`. Gates read the committed record, and `start` wants a clean tree.
5. If the remote has no default branch yet (`git ls-remote --heads origin` prints nothing), the item's draft PR has no base. Agents never push the default branch, so ask the owner to push it once: `! git push -u origin main`. If doctor's *Push credentials may update workflow files* line is red, its fix comes first, or GitHub refuses the push.
6. CI installs the engine from the repository variable `CONCORDIA_ENGINE_REPO`. If doctor reports it unset, give the owner the command to run themselves: `! gh variable set CONCORDIA_ENGINE_REPO --body <the engine's git URL>`.
7. Say the next command: `/concordia:start inception INC-1 "<charter in one paragraph>"` or `/concordia:start discovery DISC-1 "<what you know and worry about>"`.

## Idempotency
Running again on an initialised repo changes nothing and says so, except: an engine upgrade is **not** done here (`/concordia:upgrade`), and a drifted settings fragment is reported, not rewritten, because the owner may have changed it deliberately.

## Never
Create or modify the remote; push; rewrite a file the owner changed; run anything but the commands allowed above.
