# Concordia

A gated delivery pipeline for Claude Code. Specialist agents do the work, you decide at named gates, and the rules
that matter are enforced by hooks rather than requested in prompts.

Letting a team of agents carry a feature from idea to merge raises two problems. You lose sight of what was decided,
by whom and on what evidence. And a rule written in a prompt, such as "never push to main" or "reviewers must not
see the builder's notes", holds only as long as the model reading it chooses to follow it. Concordia answers both.
Each piece of work moves through stages owned by fifteen specialist agents. Between stages you decide at a gate,
from a one-page packet whose numbers the engine computed. Every decision is appended to a hash-chained ledger. Every
rule that matters is a hook, a permission or a branch protection, so breaking it is refused rather than discouraged.

Concordia is a Claude Code plugin with no dependencies beyond git, Python 3 and PyYAML. It works the same on a new,
empty repository (inception) and on an existing codebase (discovery), and it never names a language or framework:
your stack is reached only through the commands you declare in `capabilities.yaml`.

## A gate, as you see it

At each gate the lead agent writes a short packet: what is proposed, the one trade-off, the risks. The **Evidence**
section is not written by any agent. The engine renders it from the artifacts, the test run, git and the ledger,
then stamps a hash over the whole packet. Your decision quotes that hash, so if anything in the packet changes after
you read it, the decision is refused and a new request is needed.

This is the Evidence section of the merge packet from the inception dry run in [`tests/`](tests/), unedited:

```text
## Evidence
| Check | Value |
| --- | --- |
| Traceability matrix | 3 criteria; gaps 0 — table below |
| Verification | pass 3 · fail 0 · blocked 0 · loops 1 |
| Findings | blocker 0 · major 0 · minor 0 · nit 1 · open 1 |
| Test suite | pass · 0.2 s |
| Coverage on changed files | unknown (no coverage tool in capabilities.yaml; threshold 80 %) |
| Diff | files 38 · +921 −252 · commits 23 (vs main) |
| Deviations from plan | 0 |
| Test changes for review | 1 (tests/test_roster.py) |
| Baseline proposals bundled | 0 |
| Cost to date | tokens 236,400 · est. $0.79 (at API list price) · loops cost 32 % |

**Traceability matrix**

| Criterion | Design | Tasks | Tests | Verify | Findings |
| --- | --- | --- | --- | --- | --- |
| AC-1 | — | T-2 | 2 | pass | F-1(open) |
| AC-2 | — | T-3 | 4 | pass | — |
| AC-3 | — | T-1 | 2 | pass | — |

Evidence hash: `e5d3e1143e5c34b2cca6e153fa6be1b609248b8a5c95a360d6349cbe816a9305` · computed 2026-11-23T23:09:19+00:00 · every value above was computed by the engine
```

A value the engine cannot compute is shown as `unknown` with the reason, never estimated. You decide in the terminal
with `/concordia:gate approve INC-1 merge "<note>"`, or with a pull-request review whose body starts with
`/concordia:gate approve merge "<note>"`.

## What enforcement looks like

These are the responses of the plugin's hooks to three things an agent might try in a project that has just started
a feature. Each is the hook's actual output:

| The agent tries to | Hook | Response |
| --- | --- | --- |
| Start the implementer while the item is still being framed | `gate-guard` | `implementer is not part of the frame stage of a feature; allowed now: analyst` |
| Record a gate decision itself: `concordia ledger append FEAT-1 gate.decided …` | `git-guard` | `gate decisions and executed actions are recorded only by the owner (/concordia:gate) or CI` |
| `git push origin main` | `git-guard` | `pushing to the default branch is never allowed; work happens on the item branch and merges through a PR` |

A guard that cannot evaluate a call, because of a missing dependency or an error in the engine, denies it. Nothing
falls back to "allow".

## How work flows

```mermaid
flowchart LR
    ask(["ask"]) --> frame --> G1{{"frame gate"}} --> design --> G2{{"design gate"}} --> plan --> G3{{"plan gate"}}
    G3 --> build --> verify --> review --> G4{{"merge gate"}} --> release --> G5{{"deploy gate"}} --> learn --> done(["complete"])
    verify -. "criterion fails" .-> build
    review -. "blocker or major finding" .-> build
    G2 -. "reject" .-> design
```

That is the full path, the one a feature takes. Each kind of work is a profile, a YAML file that says which stages
run and which gates apply; neither the agents' prompts nor the hooks contain a single `if kind == …`.

| Kind | For | Gates you decide |
| --- | --- | --- |
| `feature` | New capability with acceptance criteria | frame, design, plan, merge, deploy |
| `bugfix` | Reproduce first; a failing regression test before any fix | frame, design (only when the cause crosses a boundary), merge, deploy |
| `refactor` | Behaviour-preserving change; characterization tests before any move | frame, design, plan, merge, deploy |
| `spike` | A time-boxed investigation that ends in a decision record, never in merged code | frame, decision |
| `hotfix` | A production incident on a compressed path; the full design and review follow as a bugfix item | merge, deploy |
| `chore` | Tooling and configuration with no change in behaviour | frame, merge |
| `inception` | An empty repository: charter, architecture, stack decisions, scaffold, a walking skeleton | frame, design, plan, merge, baseline, deploy |
| `discovery` | An existing codebase: the architecture inferred with evidence and confidence, remediation planned | merge, baseline |

The deploy gate applies only when a production environment is defined. Feature, bugfix, refactor, spike and chore
add the baseline gate when the work proposes a change to the project's baseline.

**The baseline** is what inception or discovery produce and every later item reads: the charter, the architecture
and its decision records, the security baseline, conventions, the quality bar with its token budgets, and the
capability contract. It changes only through the baseline gate.

**The roster** is fifteen agents. The lead orchestrates and holds no opinion about the code. The analyst, architect,
security-architect and planner shape the work; the test-engineer, implementer and scaffolder build it; the verifier,
code-reviewer, security-reviewer and design-reviewer judge it, with no tool that can edit a file (each one's final
message is its verdict, which the engine writes into the file); the docs-writer and
release-manager ship it; the retro-analyst turns each item's history into proposals for the next.

## Enforcement, layer by layer

Each rule lives at the lowest layer that can hold it, so a rule survives even if a layer above it is bypassed.

| Layer | Where | Holds |
| --- | --- | --- |
| L1 | Agent tool lists | Judging roles have no Edit or Write; every other role can write its own output. Only the lead can start agents, and only the fixed roster. |
| L2 | Plugin hooks (below) | Stage and gate order, path ownership, git safety, ledger integrity, artifact schemas, tests green at hand-over, budgets |
| L3 | `.claude/settings.json`, written by `init` | Deny rules that hold even with the plugin disabled: no force push, no `--no-verify`, no edits to `.claude/`, the ledger, the lock or the project settings |
| L4 | GitHub | Branch protection with a required CI check and review; `CODEOWNERS` on the baseline, settings and workflows |
| L5 | CI credentials | Deploy credentials exist only in a protected GitHub environment; no agent process can reach production |

L4 and L5 rely on GitHub features that the free plan offers only for public repositories, and L4's required review
assumes someone other than the author of a pull request can approve it. A project worked by one person, or on a plan
without branch protection, sets `github.protection: solo` in `docs/concordia/project.yaml` (or runs
`concordia init --solo`). `doctor` then reports the missing protection as not enforced instead of failing, and every
gate packet carries the line `GitHub protection: not enforced`. L1 to L3 are unchanged: agents still cannot record a
gate decision, and in a terminal session every push and merge is a prompt you confirm. See the
[design document](docs/design.md) for what each layer needs.

## Install and first run

Concordia is pre-release. Its 112 tests pass, including scripted end-to-end runs of inception and discovery in which
the real engine drives stub agents. The first run with live agents, an inception on v0.1.3, stopped at its first
stage; v0.1.4 to v0.1.9 fix what it found (see [Host behaviour found in the first live run](#host-behaviour-found-in-the-first-live-run)).
Treat the steps below as a trial.

```bash
git clone https://github.com/iterum-labs/concordia ~/concordia
python3 -m pip install pyyaml
cd ~/src/your-project
claude --plugin-dir ~/concordia --agent concordia:lead
```

In the session:

1. `/concordia:init` writes the settings, the `docs/concordia/` skeleton, the workflows, `CODEOWNERS`, the approvers
   file (with your GitHub login) and `project.yaml`, pins the engine version, and commits. Working alone, use
   `/concordia:init --solo`. On a new repository, push the default branch once yourself (`! git push -u origin
   main`): agents never push it, and the first item's pull request needs it as a base. Pushing workflow files over
   HTTPS with `gh` needs the `workflow` scope, which `gh` does not request by default: `gh auth refresh -h github.com
   -s workflow`. `doctor` checks it. CI installs the engine from the repository variable `CONCORDIA_ENGINE_REPO`, at
   the commit `engine.lock` records: `gh variable set CONCORDIA_ENGINE_REPO --body <the engine's git URL>`.
2. `/concordia:doctor` reports what the repository is ready for. An empty repository allows only `inception`; an
   existing codebase without a baseline allows only `discovery`.
3. `/concordia:start inception INC-1 "An internal tool for …"` starts the first item.

To use the CLI in your own shell, link it: `ln -s ~/concordia/bin/concordia ~/.local/bin/concordia`. Episodic memory
across sessions is optional: with [agent-memory](https://github.com/iterum-labs/agent-memory) installed, `doctor`
detects it and the engine records checkpoints and QA feedback at every stage boundary.

## The CLI

The slash commands, the hooks and the agents all work through this CLI.

| Command | Purpose |
| --- | --- |
| `concordia init [--solo]` | Write the repository template, merge the settings fragment, pin `engine.lock`; `--solo` writes `github.protection: solo` |
| `concordia doctor [--quick]` | Readiness: lock, settings, project settings, baseline and its gate, capabilities executed, CODEOWNERS, branch protection, staging health, memory server. Writes `readiness.md` and the kinds allowed to start; exits 1 when red |
| `concordia start <kind> <ID> --ask "…" [--size S\|M\|L]` | Create the item: its folder, `00-ask.md`, `item.created` |
| `concordia complete [<ID>] [--dry-run]` | After the last stage, run the profile's completion actions (charter promotion, follow-up items, a spike's decision into the baseline), then `item.completed` |
| `concordia status`, `concordia report <ID>` | Every item's stage, what it waits on, loops, tokens and budget; one item's timeline, gates, cost and trace matrix |
| `concordia ledger append <ID> <event> --data JSON` | Append an event to the hash-chained ledger; privileged events are refused |
| `concordia ledger request <ID> --gate <g>` | Render the evidence into the packet, stamp its hash, append `gate.requested` |
| `concordia ledger gate --item <ID> --gate <g> --decision … --note …` | Record your decision; checks the pending gate and the packet hash |
| `concordia ledger derive \| read \| verify <ID>` | Replay the state; print the events; verify the hash chain |
| `concordia packet evidence <ID> --gate <g>` | Render a gate's evidence block on its own |
| `concordia profile get \| check \| eval \| next` | Read or validate a profile, evaluate its conditions, compute the next stage |
| `concordia artifact check <path>` | Check an artifact against its template: headings, tables, ids that resolve upstream |
| `concordia trace matrix <ID>` | Acceptance criteria to design, tasks, tests, verification and findings, with gaps |
| `concordia cost [<ID>]` | Tokens by stage, loop and tier, priced from a dated table |
| `concordia cap run <name>` | Run a capability from `capabilities.yaml`; CI-only capabilities are refused outside CI |
| `concordia ci check-push <ID> --base <ref> --head <ref>` | In the resume workflow's push job: accept the headless lead's commits only if they fast-forward the branch, touch no protected path except the item's ledger and state, and only append agent events to the ledger |
| `concordia upgrade [--dry-run]` | Move the project to the installed engine version: rewrite the lock and the engine-owned workflows and action you have not changed, and add the engine's settings `.claude/settings.json` lacks |

## The hooks

| Hook | Runs on | Holds |
| --- | --- | --- |
| `gate-guard` | Starting an agent | The role belongs to the current stage; the gate before it is approved with a matching packet hash; build stages need a green `doctor`; loop and rejection budgets |
| `budget-guard` | Starting an agent | Spend so far plus the stage's expected cost stays within the item's budget, else the budget gate. Budgets count input, output and cache writes; cache reads are reported, not budgeted |
| `git-guard` | Bash | No push to the default branch, no force, no `--no-verify`, no hard reset; the ledger is append-only; no agent records a gate decision; CI-only capabilities refused |
| `path-guard` | Edit, Write, Read | Protected paths and secrets; the baseline is writable only by the entry kinds; each stage writes only its own outputs; the roles that shape and learn write only under `docs/concordia/`; no agent, the lead included, edits a judge's output; a builder's worktree stays inside the file set of its track; paths are read in the checkout (worktree) that holds them |
| `handback-guard` | A subagent hands back its report | A judging role's report is written into its section of the review file, the verification file, or `evidence/` before it is delivered; a report that cannot be placed goes back to the role |
| `artifact-guard` | A subagent stops | A judging role's report, unless `handback-guard` wrote it, is written the same way; then what the role produced passes `artifact check` |
| `test-guard` | A builder stops | Changed tests, then lint, pass in its working tree, or it is sent back with the failures |
| `task-guard` | A task is completed | The task's declared test passes |
| `cost-meter` | A subagent or the lead stops | Token usage from the transcript into the ledger, or `unknown` with the reason |
| `rubric` | Analyst or planner stops | A second, semantic check of frames and plans; advisory |

Two more checks live in the CLI: a stage cannot be closed while an output is missing or fails its check, and a gate
cannot be requested while one of its required facts (`verify_pass`, `review_clean`, `harness_green`, …) is false.

## Design decisions

- **One module, one dependency.** All logic is in `bin/concordia_engine.py`; the hook scripts are wrappers, so
  every rule is a function with a unit test.
- **The ledger is the record.** `ledger.jsonl` is append-only and hash-chained; state is derived by replaying it,
  and the CI job verifies the chain on every pull request.
- **Templates are the schemas.** An artifact's required headings and tables come from its template, so there are no
  separate schema files to drift. Templates carry their guidance and worked examples in HTML comments, which every
  parser strips first: an agent can keep the guidance in its artifact and is never graded on an example.
- **Conditions are data.** Profiles combine named facts computed from the artifacts with `any`, `all` and `not`.
  There is no expression language to parse or to inject into.
- **Humans decide, CI executes.** No agent can record a gate decision or an executed action. In headless runs the
  lead appends `action.requested`, and a workflow performs the push, merge or deploy under branch protection.
- **Silent outside Concordia.** Installed for a user, the hooks run in every session; in a repository without
  `docs/concordia/` they allow everything and print nothing.

## Host behaviour found in the first live run

These differed from what the engine assumed, and v0.1.4 to v0.1.9 adapt to them.

- **Agent allowlists use scoped names.** A session agent started with `--agent` matches plugin agents in its
  `Agent(...)` allowlist only by their plugin-scoped names. With bare names (`Agent(analyst, …)`) the lead had no
  agent to spawn; it now lists `concordia:analyst` and the rest, and a test checks the list against `agents/`.
- **No task tools on current models.** `TaskCreate` and its siblings are off unless `CLAUDE_CODE_ENABLE_TODO_TOOLS=1`
  is set. The lead uses them when present and otherwise reports progress at the end of each turn.
- **No Grep or Glob next to Bash.** On Linux and macOS an agent with Bash searches with `grep` and `find` through
  it; roles without Bash get Grep and Glob back by listing them.
- **GitHub's `workflow` scope.** A push over HTTPS that adds or changes `.github/workflows/*` needs a token with the
  `workflow` scope. `doctor` reports it red while workflow files wait to be pushed and the `gh` token lacks it.
- **`memory` frontmatter is not read-only.** Claude Code's per-agent notes (`memory: project`) turn on Read, Write and
  Edit, and keep the notes under `.claude/agent-memory/concordia-<role>/`, which the engine's own settings deny. Since
  v0.1.5 no role sets it. The retro proposes role notes, you approve them in the PR, `concordia complete` writes
  them, and the lead names a role's notes file in its brief.
- **A skill's shell line runs only if the skill pre-approves it.** Claude Code runs a `` !`…` `` line before the
  skill reaches the model, with named arguments substituted and without `PreToolUse` hooks, but only when the
  skill's `allowed-tools` allows the command. Otherwise the line aborts (default mode) or is handed to the model to
  run (auto mode), and `git-guard` refuses it, as it refuses every agent that tries to record a decision. In the run,
  the owner's `/concordia:gate` therefore recorded nothing. Since v0.1.7 the gate skill pre-approves its one command.
- **Subagents hand back their report through a tool.** In auto mode Claude Code gives every subagent
  `SubagentHandback`, and the report is that call's `message`, not the agent's last text. The engine read text only,
  so it saved the design reviewer's opening remark as its review. Since v0.1.8 `handback-guard` writes a judge's
  report as it is handed back, and a report saved to `evidence/` must carry its VERDICT line.
- **The engine's own workflows could be subverted.** The trial's security review found that the gates workflow read
  the approvers list from the pull request's branch, that branch names reached shell commands unescaped, and that
  the engine was cloned at a mutable tag. Since v0.1.9 the approvers come from the default branch, event values
  reach the shell only through checked environment variables, no checkout keeps the token, and an engine-owned
  action installs the engine at the commit `engine.lock` records. `concordia upgrade` rewrites the engine's
  workflows when you have not changed them.
- **A subagent's worktree lives under `.claude/` and starts from the default branch.** Claude Code puts it at
  `.claude/worktrees/agent-<id>` and branches it from the remote's default branch unless `worktree.baseRef` is
  `"head"`. `path-guard` read every path relative to the main checkout, so it refused every write there as
  `.claude/**`, refused every write in a track's worktree, and protected nothing in a worktree on any other branch;
  the implementer had nowhere to work. Since v0.1.10 a path is read in the checkout that holds it, a builder's
  worktree is bound to one track by the first file it writes, `init` and `upgrade` set `worktree.baseRef: "head"`,
  and capabilities and test guards run in the caller's worktree. The lead merges each implementer's branch.
- **A step boundary is not a credential boundary.** The trial's security review found that the headless lead's
  agents ran project code in the same job that later pushed with the gates token. Such code could put a `git`
  wrapper on the next step's path, or read the token from `/proc`. Since v0.1.11 no job that holds a credential
  able to push runs project code. The lead's job reads only and hands its commits over as a bundle. A separate
  job pushes them only after `concordia ci check-push` accepts them, and deploys run in a job of their own.
- **Internal forks stop like subagents.** Claude Code's away summary fires `SubagentStop` with no agent type and no
  transcript on disk. `cost-meter` recorded it as unmetered, and `budget-guard` then crashed on that record and
  refused every agent. Since v0.1.6 `cost-meter` skips such forks, and every reader treats `unknown` as unmetered.
- **Cache reads dwarf everything else.** Every request re-reads the whole cached context, so a long lead session
  used 7.6M cache-read tokens before the first agent ran. Since v0.1.6 budgets count input, output and cache
  writes; cache reads are still recorded and priced.

The run also found three engine bugs, fixed in v0.1.4: the shell guards counted `2>&1` and the `<email>` of a
commit trailer as writes, so `init` could not commit `project.yaml` and the lead could not read a ledger; `git push
-u origin main` passed the default-branch guard; and `doctor` counted its own previous output as uncommitted work.
It also showed that ten roles had an output file and no Write tool: seven had been writing only through `memory`,
the verifier and the release-manager only through the shell, and the planner could not write at all. Since v0.1.5
every role that does not judge lists Write and Edit (`path-guard` keeps the analyst, architect, security-architect,
planner and retro-analyst inside `docs/concordia/`). The four judging roles still have neither: each sends its
verdict as its report, and the engine writes it. Resumed on v0.1.5, the run hit four more problems,
all fixed in v0.1.6:

- Nothing could clear an escalation. You now answer one like a gate, against the hash of `ESCALATION.md`:
  `/concordia:gate approve|reject <ID> escalation "<note>"`. No agent starts until you have answered.
- An item whose size was not yet computed was budgeted as M, though inception defaults to L.
- `git commit -F -` beside a push read as a force push.
- The expected cost of a stage mixed kinds of work and counted each agent's stop as a separate sample.

## Host assumptions still to verify

The engine relies on these behaviours of Claude Code. Each is a short check on a current version, and the first
live run will confirm them.

1. `SubagentStop` input carries `agent_type`, `agent_id` and `agent_transcript_path`; `PreToolUse` input carries
   `cwd`.
2. `claude -p … --plugin-dir <dir>` loads the engine in `concordia-resume.yml`, and its JSON result carries `usage`,
   `duration_ms` and `total_cost_usd`.
3. Plugin agents ignore the frontmatter fields `hooks`, `permissionMode` and `mcpServers`; the engine relies on
   plugin hooks instead.
4. Transcript lines carry `message.usage` and `message.model`.
5. An agent whose tool list names `mcp__memory__*` tools still loads when the memory server is absent, and the `env`
   block of the project's settings reaches the memory server's hooks.

## Not yet built

- CI fetches the engine from `CONCORDIA_ENGINE_REPO` without credentials, so the engine repository must be public
  (or the action given a token) before the GitHub surface is first used.
- `upgrade` rewrites the lock and the engine-owned workflow files, but migrates no artifacts.
- Episodic memory does not reach headless CI runs.
- The agent-teams option and an OpenTelemetry cost comparison are specified in the design and planned.

## Repository map

```text
.claude-plugin/plugin.json   plugin manifest
engine.yaml                  model tiers, price table, budget defaults, headless and memory settings
agents/                      the fifteen roles, addressed as concordia:<role>
skills/                      slash commands (/concordia:init … upgrade) and skills injected into roles
profiles/                    one YAML per kind of work; profiles/README.md is the schema and the validator's rules
templates/                   work-item artifacts, gate packets and evidence blocks, baseline documents
hooks/                       hooks.json and thin wrappers; rubric prompts in hooks/rubric/
bin/                         the CLI launcher and the engine module
repo-template/               what /concordia:init writes into a project
tests/                       unit tests and the scripted dry runs, on fixtures/empty and fixtures/brownfield
docs/design.md               the design: the authority on names, stages, gates and events
```

## Tests

```bash
python3 -m unittest discover -s tests -v              # 112 tests, about 30 s
python3 tests/dryrun.py inception -v                  # one dry run, step by step
python3 tests/dryrun.py discovery --keep /tmp/disc    # keep the finished repository to inspect
```

Every test builds real git repositories in temporary directories. A dry run copies a fixture, then drives the lead's
protocol through the real engine: every agent start passes the gate and budget guards, every write passes the path
guard, every stop passes the artifact and test checks, every gate renders its evidence and binds its hash, and a
scripted owner decides. Only the specialists are stubs, writing what a good agent would; the capability commands run
for real. The inception run includes one design rejection and one verify-to-build loop, and both runs end with a
green `doctor`, an approved baseline and a verified ledger.

## Further reading

- [`docs/design.md`](docs/design.md): the full design, including the roadmap to v0.2.
- [`CLAUDE.md`](CLAUDE.md): the invariants every change to the engine is reviewed against.
- [`profiles/README.md`](profiles/README.md): the profile schema and the validator's rules.
