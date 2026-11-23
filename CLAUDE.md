# Concordia engine: rules for changing it

This repository is the Concordia engine, a Claude Code plugin. `docs/design.md` is the authority; `README.md` maps
the implementation. `CLAUDE-snippet.md` is the text `/concordia:init` puts into *project* repositories; this file is
for work on the engine itself. Review every change against the invariants below. A change that weakens one needs the
owner's decision first, recorded as an ADR-style note in the PR and in `docs/design.md`.

## Invariants (design: Enforcement and Design principles)

1. **Humans decide, CI executes.** No agent records `gate.decided` or `action.executed`, pushes to a protected
   branch, merges, or deploys. Gate decisions come only from the owner (`/concordia:gate`, or a PR review the gates
   workflow verifies); executed actions only from CI (`--privileged` with `CONCORDIA_CI=1`).
2. **An approval answers one packet.** `gate.decided` quotes the hash of the packet it answers; a changed packet
   needs a new request. Never relax the hash check.
3. **The ledger is the record.** `ledger.jsonl` is append-only and hash-chained, written only through
   `concordia ledger append`; `state.json` and `readiness.json` are derived, never edited.
4. **Numbers are computed, not claimed.** Evidence in packets comes from `bin/concordia` (artifacts, command output,
   git), never from text an agent typed. Agents may annotate, not edit, the evidence block.
5. **Fail closed, degrade loudly.** A PreToolUse guard that cannot evaluate denies, for any error, including a
   missing PyYAML or a crash inside the engine (`hooks/*.py`). Stop and TaskCompleted hooks fail open but exit
   non-zero with the reason. Nothing falls back to "proceed anyway".
6. **Rules live at the lowest layer that holds them.** L1 tool allowlists (judging roles have no Edit/Write; only
   the lead has Agent, and only with the fixed roster), L2 plugin hooks, L3 repo permission rules written by `init`,
   L4 GitHub protection, L5 credentials. Prompts carry intent only; a rule that matters is a hook or a permission.
7. **Cold reviewers stay cold.** Verifier and reviewers get the specification and the diff, never a builder's
   transcript; builder roles never judge their own artifact in the same stage.
8. **Profiles are data.** Behaviour that varies by kind of work lives in `profiles/*.yaml`, read by both the lead and
   the hooks. No `if kind == …` in a prompt or a guard.
9. **Portable by construction.** Nothing in the engine names a language, framework, directory layout or stack
   command outside `docs/concordia/` and `.claude/`; stacks are reached only through `capabilities.yaml` and
   `concordia cap run`. The engine needs git, GitHub, Python 3 and PyYAML, nothing else.
10. **The pipeline changes itself only through its gates.** Retro output is proposals; baseline changes pass the
    baseline gate; engine changes are releases of this plugin. No agent writes to `.claude/` or the engine at runtime.
11. **Silent outside Concordia.** Installed at user scope, the hooks run in every session; outside a repo with
    `docs/concordia/` they must allow everything and print nothing.

## How to change the engine

- Stage, gate, event and field names in `docs/design.md` are the API: do not rename them.
- Test first. Every guard rule, CLI command and template change gets a test; guards are tested by piping hook JSON
  into the wrappers (`tests/test_engine.py`), and both dry runs (`tests/dryrun.py`) must stay green. Run
  `python3 -m unittest discover -s tests -v` before every commit.
- All logic lives in `bin/concordia_engine.py`; the files in `hooks/` stay thin wrappers.
- Where the design and the current Claude Code reference disagree on a field, event or JSON shape, the reference
  wins; record the difference in the PR and in `docs/design.md`.
- Bump `ENGINE_VERSION`, `engine.yaml` and `.claude-plugin/plugin.json` together, and tag the release `v<version>`
  (`engine.lock` and the workflows pin the engine by that tag).
- Keep `docs/design.md` true to what is built: counts, file lists and the status table change with the code.
