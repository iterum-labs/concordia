# Concordia

## 🚀 What is this?

A full stack specialist agent team that runs any kind of software work (feature, bugfix, refactor, spike, hotfix, chore) for an empty repository(inception) or an existing one(discovery).
- 👾 A SDLC engine for Claude Code
- 🔌 Installed once as a plugin 
- 🚥 Gated and owner-in-loop at each gate to decide

Concordia runs that work through specialist agents, with the owner deciding at named gates recorded in an
append-only ledger, and with every rule that matters enforced by a hook rather than a prompt. The design document,
[`docs/design.md`](docs/design.md), is the authority; this README is the map of the implementation, and
[`CLAUDE.md`](CLAUDE.md) holds the invariants every change to the engine is reviewed against.

## ⚡️ Quick Start (Install)

```
git clone <this repo> ~/concordia-engine
python3 -m pip install pyyaml                    # the only dependency
claude plugin install ~/concordia-engine         # or: claude --plugin-dir
~/concordia-engine for a trial session
ln -s ~/concordia-engine/bin/concordia ~/.local/bin/concordia
```

Then, in a project in the below order:

1. `claude --agent concordia:lead`,
2. `/concordia:init`, 
3. `/concordia:doctor`, 
4. `/concordia:start inception INC-1 "…"` or `/concordia:start discovery DISC-1 "…"`.

## 🧪 Run the tests

    python3 -m unittest discover -s tests -v          # 58 tests, about 25 s (the three dry runs are ~8 s each)
    CONCORDIA_TEST_AGENT_MEMORY=agent-memory python3 -m unittest discover -s tests   # also against a real memory server
    python3 tests/dryrun.py inception -v              # one dry run, step by step
    python3 tests/dryrun.py discovery --keep /tmp/d   # leave the finished repository behind to inspect

A dry run: 
- copies a fixture into a temporary git repository
- drives the lead's protocol through the real engine.

Engine:
- `init`, `doctor`, `start`, every spawn through gate-guard and budget-guard, 
- every write through path-guard, 
- every stop through the artifact and test checks, 
- every stage exit through `stage_exit_check`, 
- every gate through `ledger request` (evidence rendered, `requires` enforced, hashes bound) and a scripted owner decision. 
- The specialists are stubs (`tests/dryrun_stubs.py`) that write what a good agent would; the capability commands run for real. 
- The inception run scripts one design rejection and one verify→build loop; the discovery run's architect infers the module map from the fixture's imports. Both end with a green `doctor`, an approved baseline ledger and a verified item ledger.

## 🧱 Layout

    .claude-plugin/plugin.json   plugin manifest (name "concordia", hooks path)
    engine.yaml                  tier→model map, price table, budget defaults, headless and memory settings
    agents/                      15 roles, addressed as concordia:<role>
    skills/                      operator skills (/concordia:init … upgrade) and role skills injected into agents
    profiles/                    one YAML per kind; README.md is the schema and the validator's rules
    templates/                   work-item artifacts, gate packet + evidence blocks, baseline documents
    hooks/hooks.json             guards: event → matcher → script; two prompt-type rubrics inline
    hooks/*.py                   thin wrappers; all logic is in the engine module; PreToolUse guards deny on any error
    hooks/rubric/                editable sources of the rubric prompts
    bin/concordia                CLI launcher
    bin/concordia_engine.py      the engine: ledger, derive, gates, conditions, trace matrix, cost, doctor, guards
    repo-template/               what /concordia:init writes into a project
    tests/                       unittest suite; builds real repositories in temp dirs
    tests/fixtures/              empty/ and brownfield/ (a small `billing` package with deliberate flaws) for the dry runs
    tests/dryrun.py              scripted end-to-end runs of inception and discovery against the real engine

## The engine CLI

| Command                                                                          | Purpose                                                                                                                                                                                                   |                                                                                     |
| -------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| `concordia init`                                                                 | Write the repo template, merge the settings fragment, pin `engine.lock`                                                                                                                                   |                                                                                     |
| `concordia doctor [--quick]`                                                     | Readiness: lock, settings rules, baseline + gate, capabilities executed, audit, CODEOWNERS, branch protection, staging health, memory server, clean tree → `readiness.md`, allowed kinds, exit 1 when red |                                                                                     |
| `concordia start <kind> <ID> --ask "…" [--size]`                                 | Create the item folder, `00-ask.md`, `item.created`, set `.current`                                                                                                                                       |                                                                                     |
| `concordia complete [<ID>] [--dry-run] [--json]` | After the last stage: run the profile's `on_complete` actions (charter promotion, role notes, follow-up items, a spike's approved ADR, branch actions as `action.requested`), then `item.completed`; refuses while a gate, action or escalation is open; only the lead may run it |
| `concordia ledger append <ID> <event> --data JSON`                               | Append an agent event (hash-chained); privileged events refused                                                                                                                                           |                                                                                     |
| `concordia packet evidence <ID> --gate <g> [--write] [--json] [--no-run]`        | Render the gate's evidence block (every value computed; `unknown (reason)` where it cannot be); `--write` puts it under `## Evidence` in the packet, keeping `Note:` annotations                          |                                                                                     |
| `concordia ledger request <ID> --gate <g> [--no-render] [--no-run]`              | Re-render the evidence block into `gates/GATE-<g>.md`, stamp the packet hash, append `gate.requested` with both hashes                                                                                    |                                                                                     |
| `concordia ledger gate --item <ID> --gate <g> --decision … --note … --surface …` | The owner's decision; verifies the pending gate and the packet hash                                                                                                                                       |                                                                                     |
| `concordia ledger derive / read / verify <ID>`                                   | Replay state; dump; check the hash chain                                                                                                                                                                  |                                                                                     |
| `concordia profile get / check / eval / next [<kind>                             | <ID>]`                                                                                                                                                                                                    | Read, validate, evaluate conditions, compute the next stage with its gate and model |
| `concordia artifact check <path> [--item]`                                       | Headings/tables from the template are the schema; upstream ids must resolve; kind-specific rules                                                                                                          |                                                                                     |
| `concordia trace matrix <ID>`                                                    | AC → design → tasks → tests (found in `paths.tests`) → verify verdict → findings, with gaps                                                                                                               |                                                                                     |
| `concordia cost [<ID>]`                                                          | Tokens by stage, loop and tier; USD at the dated price table                                                                                                                                              |                                                                                     |
| `concordia cap run <name> [--env K=V] [-- args]`                                 | Run a capability; `ci_only` refused unless `CONCORDIA_CI=1`                                                                                                                                               |                                                                                     |
| `concordia status`, `concordia report <ID>`                                      | The owner views                                                                                                                                                                                           |                                                                                     |
| `concordia upgrade [--dry-run]`                                                  | Refuses with pending gates; rewrites the lock; records `engine.upgraded` per item                                                                                                                         |                                                                                     |
| `concordia hook <name>`                                                          | What the wrappers call; reads hook JSON on stdin                                                                                                                                                          |                                                                                     |

## Guards

| Hook | Event | Holds |
| --- | --- | --- |
| gate-guard | PreToolUse Agent | the role belongs to the current/next/loop-target stage; the gate before it is approved with a matching packet hash; build stages need green readiness; loop and gate-reject budgets; conditional agents; size overrides (merged gates, added reviewers) |
| budget-guard | PreToolUse Agent | spend + expected stage cost ≤ item budget (quality bar, else engine defaults; expected = repo median after 3 samples) |
| git-guard | PreToolUse Bash | no push to the default branch, no force, no `--no-verify`, no `reset --hard`, no recursive delete of the repo/home; ledger and state.json append-only; no `ledger gate`/privileged events; `ci_only` capabilities refused; raw stack commands redirected to `concordia cap run` |
| path-guard | PreToolUse Edit/Write/Read | protected paths; secrets unreadable; baseline writable only by inception/discovery; `00-ask.md` immutable; only the current stage's outputs (plus gates/, evidence/, adr/, ESCALATION.md) writable in the item folder; track file sets enforced from the worktree's branch |
| artifact-guard | SubagentStop (stage roles) | the outputs the agent wrote pass `artifact check` (in a stage with several agents, an output still unwritten is left to its author); trace coverage when the stage lists it |
| stage exit | `ledger append … stage.exited` (CLI) | every output of the stage exists, is not the unfilled template, and passes `artifact check`; the lead cannot close a stage otherwise |
| gate requires | `ledger request` (CLI) | every fact in the gate's `requires` holds (`verify_pass`, `review_clean`, `doctor_green`, `harness_green`, `staging_smoke_pass`); the evidence block is re-rendered before the hash is stamped |
| test-guard | SubagentStop (builders) | `test-changed` (or `test`) then `lint` green in the agent's cwd, else exit 2 with the tail; releases after 3 consecutive blocks so a stuck agent returns to the lead |
| task-guard | TaskCompleted | the task's declared test (`test-one` with `$TEST`, else `test-changed`) passes |
| cost-meter | SubagentStop (all), Stop | sums usage from the subagent transcript (whole) or the lead transcript (incrementally, by line offset) into `stage.cost`; records `tokens: unknown` with a reason when it cannot parse |
| rubric | SubagentStop analyst, planner | prompt-type semantic check of frames and plans; advisory |
| memory adapter | every `stage.entered` / `stage.exited` (inside `ledger append`) | optional, on when `doctor` finds the `agent-memory` server (0.3.0+) and never in CI: checkpoints `<ID>:<stage>:enter` and `:exit`; failing criteria and open blocker/major findings stored as item feedback, resolved when they pass or close; a stage re-run after a gate rejection or a budget cut rolls memory back to its entry. Calls `agent-memory apply`; never writes a ledger event, never fails the append |

## Things to verify on your Claude Code version before relying on them

These are the assumptions the implementation makes about the host; each is a five-minute check.
1. Plugin skills are invoked as `/concordia:<name>`; named skill arguments (`$decision`, `$id`) are substituted before the `` !`…` `` line in `skills/gate/SKILL.md` runs. If not, switch the skill to `$ARGUMENTS` and let the CLI parse.
2. `SubagentStop` input carries `agent_type`, `agent_id` and `agent_transcript_path`; PreToolUse input carries `cwd` (used for the worktree track boundary).
3. `claude -p … --plugin-dir <dir>` loads the engine headlessly in `concordia-resume.yml`; the JSON result carries `usage`, `duration_ms`, `total_cost_usd`.
4. Plugin agents ignore frontmatter `hooks`/`permissionMode`/`mcpServers` (the design relies on plugin hooks instead; nothing to change if this holds).
5. Transcript JSONL lines carry `message.usage` and `message.model` (cost-meter degrades to `tokens: unknown` if not).
6. With the memory server installed: an agent's `tools` list may name `mcp__memory__*` tools (lead, retro-analyst) and the agent still loads when the server is absent; the `env` block of the project's `.claude/settings.json` reaches the user-scope `agent-memory hook` processes, so `AGENT_MEMORY_BRIEFING_SKIP` keeps the judging roles cold.

## Decisions taken in the implementation

- **Python 3 + PyYAML**, one module, no other dependency; hooks are wrappers so every rule is a unit-testable function.
- **The ledger is hash-chained** (`prev`, `hash` per line); `ledger verify` and the CI job detect tampering.
- **Privileged events** (`gate.decided`, `action.executed`) need `--privileged` *and* `CONCORDIA_CI=1`, or the `gate` skill's shell expansion; git-guard also blocks the command text from agents. Branch protection remains the backstop.
- **Conditions are data** (`any`/`all`/`not` over named booleans computed from the artifacts); no expression language.
- **Schemas are the templates**: required headings and tables come from the template with the same marker kind; no separate schema files to drift. Templates carry their guidance and worked examples in HTML comments (who fills it, the one rule, the checks, GOOD/BAD rows per section); every parser strips comments first, so an agent may keep the guidance in the artifact and is never graded on an example.
- **The baseline is six files** — `charter`, `architecture`, `security`, `conventions`, `quality-bar`, `capabilities.yaml` — plus `adr/`, `backlog` and the generated `readiness`; `doctor` is red while any of the six is missing.
- **Scratch state** (stop counters, transcript offsets) lives in the OS temp dir keyed by repo path, never in the worktree.

## Not implemented in this version

`upgrade` migrates nothing but the lock (it refuses under pending gates and records the version change); the OpenTelemetry comparison is specified in the design and reserved for the next version; the memory adapter does not reach CI (headless runs have no memory). `CODEOWNERS` and the `approvers` file name the owner's GitHub login (`iterum-labs`); the GitHub workflows still reference `OWNER/concordia-engine` and `vars.CONCORDIA_ENGINE_REPO`, to be set before the GitHub surface is used.
