# Concordia — One Pipeline for New and Existing Repositories

Nov 16, 2026 · @Novus

## What changed from v1, and why

v1 was a feature pipeline that assumed a repo already had conventions, a Makefile, an architecture to read and a `.claude/` folder to run from. v2 separates **what a repository is** from **what changes in it**, so an empty directory and a ten-year-old monolith enter through different doors but run the same pipeline afterwards. Six structural moves follow from that:

1. **The engine leaves the repo.** Agents, skills, hooks, stage profiles, templates (which double as schemas) become one versioned plugin installed once at user (later team) scope. A repo holds only its baseline, its work items and a pinned engine version. `/concordia:init` therefore works on an empty folder.
2. **A Project Baseline becomes a first-class, user-approved artifact set.** Charter, architecture and ADR log, security baseline, conventions, quality bar, capability contract, backlog. Greenfield *authors* it (Inception); an existing repo *infers* it with evidence (Discovery). Both end at the same baseline gate. Every later stage reads the baseline instead of guessing.
3. **Stages are a vocabulary, not a fixed list.** Eight stage names (`frame, design, plan, build, verify, review, release, learn`) mean something specific per work kind, and a **profile** per kind says which stages and gates are mandatory. Feature, bugfix, refactor, spike, hotfix, chore, inception and discovery are profiles, not special cases in a prompt.
4. **Gates are named and dual-surface.** `frame, design, plan, merge, deploy, baseline, decision` replace G1–G5. Each decision is an append-only ledger event that can be written from the terminal (`/concordia:gate`) or from a GitHub PR review; the engine does not care which. One draft PR per work item carries the packets from day one.
5. **Readiness is checked, not assumed.** `/concordia:doctor` runs the capability contract for real and refuses to start work the repo cannot support. On an empty repo only `inception` is allowed; on a repo without an approved baseline only `discovery`. Fail closed, by construction.
6. **Production is shipped by CI on a gate event, never by an agent.** The deploy gate's ledger event triggers the deploy workflow; no agent, local or hosted, holds production credentials. The same rule covers `git push` to protected branches in headless mode: the agent emits a request, the workflow executes it under branch protection.

What v1 got right stays: specialists with tool allowlists, cold-start verification, artifacts in the repo, enforcement by hooks rather than prompts, a retro that edits the pipeline.

## Architecture at a glance

&#91;embedded content: architecture · engine, baseline, work items, gates, backstop\]

The engine runs both the entry paths and the work-item pipeline; the baseline is what the two entry paths produce and what every later stage reads. Your decisions sit between the pipeline and the backstop: a gate event lets the pipeline continue, and GitHub's protections make sure nothing reaches `main` or production without one.

## Design principles

1. **Baseline before change.** No work item starts until the repo has a user-approved baseline and a green readiness check. The pipeline's first job on any repo, new or old, is to establish the ground it will stand on.
2. **Same pipeline, different doors.** Greenfield and brownfield differ only in how the baseline comes to exist. After the baseline gate, the engine cannot tell them apart and must not try to.
3. **Profiles, not branches in prompts.** Behaviour that varies by kind of work is data (a profile file), read by both the lead and the enforcing hooks. The lead's prompt never contains an `if kind == bugfix`.
4. **Agents do not ship.** users decide; CI executes. Merge to a protected branch and production deployment are performed by workflows reacting to ledger events, not by any agent process.
5. **Evidence over assertion.** A gate packet's numbers (criteria covered, tests passing, coverage delta, findings open) are computed by the engine from artifacts and command output, never typed by the agent that did the work.
6. **One source of truth per concern.** Stack commands live only in `capabilities.yaml`; architecture only in the baseline; progress only in the ledger. Everything else is derived and regenerable.
7. **Fail closed, degrade loudly.** A missing baseline, a failing capability, a mismatched engine version or an unparseable artifact stops the pipeline with a reason. Nothing falls back to "proceed anyway".
8. **Cold starts are a feature.** Verifier and reviewers receive the specification and the diff, never the builder's transcript. Context isolation is what makes their judgement independent.
9. **The pipeline edits itself only through its own gates.** Retro output is proposals; baseline changes pass the baseline gate; engine changes are releases of the plugin. No agent writes to `.claude/` or the engine at runtime.
10. **Portable by construction.** The engine may assume git, GitHub, Python 3 with PyYAML, and a capability contract. It may not assume a language, a framework, a directory layout or a Makefile.

## Layer 1 — the Engine

The engine is a Claude Code plugin named `concordia`, installed once at user scope (later published to a team marketplace and pinned by managed settings). Everything in it is generic; nothing in it names a language, a framework or a path outside `docs/concordia/`.

| Component | Contents | Notes |
| --- | --- | --- |
| `agents/` | 15 role definitions, addressed as `concordia:<role>` | Tool allowlists and models live here. Plugin agents ignore frontmatter `hooks`, `permissionMode` and `mcpServers`, so per-agent enforcement moves to plugin hooks matched on agent type |
| `skills/` | `/concordia:init`, `/concordia:doctor`, `/concordia:start <kind> <id> "<ask>"`, `/concordia:resume <id>`, `/concordia:gate <decision> <id> <gate> "<note>"`, `/concordia:status`, `/concordia:report <id>`, `/concordia:upgrade`; plus role skills injected into agents (`tdd`, `adr`, `review-checklist`, `threat-model`, `characterization-tests`, `definition-of-done`, `gate-packets`) | Operator skills are `disable-model-invocation: true`; `/concordia:gate` additionally has no tool access and writes through shell expansion only |
| `hooks/hooks.json` + scripts | gate-guard, path-guard, git-guard (which also carries the ledger-guard rules), handback-guard, artifact-guard, test-guard, task-guard, budget-guard, cost-meter, prompt-rubric | All read the profile and `capabilities.yaml`; none contains a stack command |
| `profiles/*.yaml` | One per kind: `feature, bugfix, refactor, spike, hotfix, chore, inception, discovery` | Stage list, gates, conditions, loop budgets, model tiers, packet merging rules by size |
| `templates/` | One Markdown template per artifact, packet and baseline document (26 in all, plus the `capabilities.yaml` stub). The template is the schema: required headings and tables come from it. Its guidance — who fills it, who reads it, the one rule, the checks that run, GOOD/BAD example rows per section — travels in HTML comments | `artifact-guard` validates an artifact against the template with the same marker kind. Every parser strips comments first, so an agent may keep the guidance in its artifact and is never graded on an example. No separate schema files to drift |
| `bin/concordia` | One CLI used by hooks, skills and CI: `init`, `doctor`, `start`, `status`, `report`, `ledger append \| derive \| verify \| request \| gate`, `cap run <command>`, `profile get \| check \| eval \| next`, `artifact check`, packet evidence, `trace matrix`, `cost`, `upgrade`, and `hook <guard>` (the eight guards are subcommands; the files in `hooks/` are thin wrappers) | Python 3 with PyYAML as the only dependency; one module (`bin/concordia_engine.py`) so every guard is a unit-testable function; the only code in the engine |
| `repo-template/` | What `/concordia:init` writes into a repo: `.claude/settings.json` fragment, `docs/concordia/` skeleton, `CLAUDE.md` stub, `capabilities.yaml` with fail-closed stubs, the ci, gates and resume workflows, the approvers file, `project.yaml` (owner settings), `CODEOWNERS` lines | Idempotent; `doctor` later diffs the repo against it |

The engine as delivered in v0.1.11 (121 files):

```text
concordia/                                  # the plugin; nothing in it names a stack
├── .claude-plugin/plugin.json
├── CLAUDE.md                               # the invariants every change to the engine is reviewed against
├── docs/design.md                          # this document
├── engine.yaml                             # tiers → models, dated price table, budget defaults, loop ceilings
├── agents/            15 roles             # lead · analyst · architect · security-architect · planner · test-engineer
│                                           # implementer · scaffolder · verifier · code-reviewer · security-reviewer
│                                           # design-reviewer · docs-writer · release-manager · retro-analyst
├── skills/            15 skills            # 8 operator: init doctor start resume gate status report upgrade
│                                           # 7 role: tdd characterization-tests adr review-checklist threat-model
│                                           #         definition-of-done gate-packets
├── hooks/             hooks.json + 9 wrappers + rubric/   # gate budget git path handback artifact test task cost-meter
├── profiles/          8 kinds + README     # feature bugfix refactor spike hotfix chore inception discovery
├── templates/         work/ gates/ baseline/              # 26 templates + capabilities.yaml stub; the template is the schema
├── bin/               concordia, concordia_engine.py      # Python 3 + PyYAML, one module
├── repo-template/                          # what /concordia:init writes into a repo (Layer 2)
└── tests/             test_engine.py, test_dryrun.py, fixtures/   # 85 tests that build real git repos in temp dirs
```

**Versioning and pinning.** The plugin carries a semantic version. `/concordia:init` writes `docs/concordia/engine.lock` with the version, a checksum of the profiles and templates, the engine's git commit, and the hash of each engine-owned file it wrote. CI installs the engine at that commit through the engine-owned action `.github/actions/concordia-engine`. `doctor` fails on a mismatch, and `/concordia:upgrade` migrates artifacts, rewrites every engine-owned file you have not changed (an edited one is kept and reported), and rewrites the lock in a commit of its own, so a work item in flight is never silently moved to a different set of gates.

**Model routing.** Profiles name a *tier* per stage (`judgment`, `execution`, `cheap`), and `engine.yaml` maps tiers to models (`opus` / `sonnet` / `haiku`, or `fable` where available). The lead passes the resolved model when it spawns an agent, so changing the cost profile of the whole pipeline is a one-line edit, and the planner can mark a single task `tier: judgment` without touching any agent file.

**What the engine assumes about a repo:** git, a GitHub remote, `gh` authenticated, Python 3 with PyYAML, and a readable `docs/concordia/baseline/capabilities.yaml`. Nothing else.

## Layer 2 — the Project Baseline

The baseline is the repo's self-description, approved by you, read by every agent, and changed only through the baseline gate. It lives in `docs/concordia/baseline/` and is the reason the rest of the pipeline can be generic.

What a repository holds after `/concordia:init`, before any item has run:

```text
<repo>/
├── .claude/settings.json                   # the deny / ask / allow rules the engine requires; doctor audits them
├── .github/CODEOWNERS                      # .claude/**, docs/concordia/baseline/**, workflows, actions → your review
├── .github/actions/concordia-engine/       # engine-owned: installs the engine at its pinned commit
├── .github/workflows/ci.yml                # test, lint, audit through concordia cap run; ledger verify (yours after init)
├── .github/workflows/concordia-gates.yml   # PR review → gate.decided (surface: github) → dispatch resume
├── .github/workflows/concordia-resume.yml  # lead without push credential → checked push → actions under gates; deploys apart
├── CLAUDE.md                               # the engine's snippet: the rules every edit follows
└── docs/concordia/
    ├── README.md
    ├── engine.lock                         # pinned version, commit, checksum, hashes of engine-owned files
    ├── project.yaml                        # owner settings: github.protection required | solo; agents cannot write it
    ├── readiness.json · readiness.md       # written by doctor; never by hand
    ├── baseline/                           # charter · architecture · security · conventions · quality-bar
    │   ├── capabilities.yaml               #   (empty templates until Inception or Discovery fills them)
    │   ├── approvers                       # who may decide a gate on the GitHub surface
    │   ├── adr/  backlog.md
    ├── proposals/                          # baseline changes awaiting the baseline gate
    └── work/<ID>/                          # one folder per item (Layer 3)
```

| Artifact | Holds | Authored by Inception | Inferred by Discovery |
| --- | --- | --- | --- |
| `charter.md` | Vision, users, scope of the current horizon, non-goals, success metrics, constraints (compliance, platforms, budgets) | From your answers | From README, docs, issues; gaps flagged as questions |
| `architecture.md` | Context, containers, **module map** (name → paths → owner), boundaries, data ownership, integration points, cross-cutting concerns | Designed from the charter | Reverse-engineered from imports, build graph, deploy config; every claim links to evidence and carries a confidence |
| `adr/` | One ADR per significant decision: context, decision, alternatives rejected, consequences, status | Stack and shape decisions | *Retrospective ADRs* for decisions already embodied in code, marked `inferred` until you confirm |
| `security.md` | Assets and their classification, trust boundaries, attackers in scope, controls (each naming its threat and how it is verified), secrets handling, supply-chain rules; every item's threat model is a delta to it | Written by the security-architect from the architecture | Inferred from config and code with evidence and confidence; threats with no control listed as gaps with a remediation item |
| `conventions.md` | Layering rules, naming, error handling, logging, test strategy (what is unit/integration/e2e), branching, commit format, versioning | Chosen explicitly | Detected from the code; conflicts listed where the codebase disagrees with itself |
| `quality-bar.md` | Definition of Done, coverage policy, security policy, performance budgets, review severity scale, loop budgets | Set from defaults you adjust | Current state measured, target proposed; the gap becomes remediation work |
| `capabilities.yaml` | The capability contract (below) | Written with fail-closed stubs, made real in the build stage | Detected from package files and CI, then executed to confirm |
| `backlog.md` | Ordered work items with kind, size, dependency | Walking skeleton first, then features | Remediation chores first, then whatever you add |
| `readiness.md` | Last `doctor` run: checks, results, which kinds are currently allowed | Generated | Generated |

### The capability contract

`capabilities.yaml` is the only file in the repo that names the stack. Hooks, agents and CI all call commands through `concordia cap run <name>`, never directly.

```yaml
version: 1
commands:            # each: cmd, cwd (optional), timeout_s, required (true unless stated)
  test:              { cmd: "...", timeout_s: 900 }
  test-changed:      { cmd: "...", required: false }   # fast path for build loops
  lint:              { cmd: "..." }
  fmt:               { cmd: "... $FILE" }
  typecheck:         { cmd: "...", required: false }
  audit:             { cmd: "..." }                    # dependency / secret scan
  build:             { cmd: "..." }
  run:               { cmd: "...", required: false }   # local app for the verifier
  e2e:               { cmd: "...", required: false }
  migrate:           { cmd: "...", required: false }
  smoke:             { cmd: "... $BASE_URL" }          # used against staging and prod
  deploy-staging:    { cmd: "...", ci_only: true }
  deploy-prod:       { cmd: "...", ci_only: true }
  rollback:          { cmd: "...", ci_only: true }
paths:
  source: [...]      tests: [...]      docs: [...]      generated: [...]
  protected: [".claude/**", "docs/concordia/**/ledger.jsonl", ".github/workflows/**", ".env*"]
modules:             # mirrors architecture.md; used by path-guard and the bugfix design rule
  - { name: auth, paths: ["src/auth/**"], owner: "@you", flagged: [auth, secrets] }
environments:
  staging:    { url: "...", health: "/healthz" }
  production: { url: "...", health: "/healthz" }
coverage: { tool: "...", min_changed_files_pct: 80 }
packages: []         # monorepo: per-package overrides of commands and paths
```

`ci_only: true` commands are refused by `git-guard` in any agent session; they exist in the contract so CI and the agent share one definition. A fresh repo ships every command as `exit 1 "not configured"` so that `doctor` is red until Inception's build stage makes them real.

### Readiness (`/concordia:doctor`)

`doctor` is the pipeline's pre-flight check and the mechanism that makes greenfield and brownfield one design. It verifies, in order: engine lock matches the installed plugin; `.claude/settings.json` contains the engine's deny and ask rules unchanged, and starts builders' worktrees from the item branch (`worktree.baseRef: "head"`); baseline files exist and the baseline gate is recorded in the baseline ledger; every `required` capability runs and exits 0 (an empty test suite must pass); protected paths are not tracked as writable by CODEOWNERS; `project.yaml` is valid; branch protection on the default branch requires the CI check and one review (in solo mode a missing protection is yellow, not red: see Solo mode below); over an HTTPS remote with `gh` as credential helper, the token has GitHub's `workflow` scope (red while workflow files wait to be pushed without it); audit is not a no-op; the staging health endpoint answers; the memory server is detected (optional), and when it is configured the repository settings keep the judging roles cold (red otherwise); worktree clean, not counting `doctor`'s own two output files, which every run rewrites. It writes `readiness.md` and a line in the ledger, and its result decides which kinds may start:

| Repo state | Allowed kinds |
| --- | --- |
| No `docs/concordia/` at all | none, run `/concordia:init` |
| Initialised, no baseline, no code | `inception` only |
| Initialised, no approved baseline, code present | `discovery` only |
| Baseline approved, some required capability red | `discovery` remediation: chore and spike only (no feature, bugfix or refactor build stages) |
| All green | every kind |

`gate-guard` re-checks readiness (cached by git tree hash) before any build-stage agent is spawned, so a repo cannot drift into an unsupported state mid-flight without the pipeline noticing.

### Changing the baseline

Any stage may emit a **baseline proposal** (a new ADR, a convention change, a module-map edit) into `docs/concordia/proposals/`. Proposals never apply themselves. They are approved at a baseline gate: either their own small packet, or bundled into the `merge` packet of the work item that produced them, marked clearly as baseline changes. Discovery's inferred ADRs are proposals until you confirm them.

## Layer 3 — Work items

A work item is one bounded change with its own id, kind, branch, draft PR, folder and ledger. Ids are `<KIND>-<n>` (`FEAT-12`, `BUG-7`, `REF-3`, `SPK-2`, `HOT-1`); the two system kinds use `INC-1` and `DISC-1`. Everything about the item lives in `docs/concordia/work/<ID>/` on the item's branch, so the PR diff shows the thinking next to the code.

```text
docs/concordia/work/FEAT-12/
├── 00-ask.md              # your words, verbatim, never edited
├── 10-frame.md            # brief / repro / invariants / question, by kind
├── 20-design.md  adr/     # delta to architecture; proposals/ for baseline changes
├── 30-plan.md             # tasks T-n with files, test, tier, track, depends-on
├── 40-build.md            # per task: commits, deviations, test edits flagged
├── 50-verify.md           # per AC: pass/fail, repro, environment
├── 60-review.md           # findings F-n with severity, resolution, re-check
├── 70-release.md          # version, changelog, staging smoke, prod plan + rollback
├── 80-learn.md            # loops, corrections, proposals (baseline / engine / conventions)
├── gates/GATE-<name>.md   # one packet per gate, regenerated on each request
├── evidence/              # the verifier's files per criterion: responses, logs, screenshots
├── ledger.jsonl           # append-only event log; the truth
└── state.json             # derived cache: concordia ledger derive; never hand-edited
```

### The ledger

One JSON object per line, append-only and hash-chained (each line carries prev and hash), written only through `concordia ledger append`. Event types and who may write them:

| Event | Written by | Carries |
| --- | --- | --- |
| `item.created` | `/concordia:start` | kind, size, ask hash, engine version |
| `stage.entered` / `stage.exited` | lead | stage, agent, artifact path + hash, duration |
| `gate.requested` | lead | gate, packet path + hash, evidence summary |
| `gate.decided` | **user only** | gate, decision (`approve` / `approve-with-changes` / `reject`), note, `surface: terminal\|github`, `ref` (session id or PR review id), packet hash it answers |
| `loop.started` | lead | stage looped to, reason, count |
| `escalation.raised` | lead or hook | why the pipeline stopped; the path and hash of `ESCALATION.md`, computed by the engine |
| `action.requested` | lead (headless only) | `push` / `merge` / `deploy-staging` / `deploy-prod`, for the workflow to execute |
| `action.executed` | CI | the action, run id, result |
| `baseline.proposed` | any stage agent via lead | proposal path |
| stage.cost | cost-meter hook; CI for headless runs | stage, loop, agent, model, tokens by type, wall time, tool calls, surface |

Three rules make the ledger trustworthy. Each line carries the hash of the line before it, so an edited or removed event breaks ledger verify, which runs locally and in the CI check. `ledger-guard` denies any agent command that appends `gate.decided` or `action.executed`; those come only from the `/concordia:gate` skill's shell expansion or from CI. And a `gate.decided` event must reference the hash of the packet it answers, so an approval cannot be reused against a packet that changed afterwards. `state.json` is derived by replaying the ledger; if the two disagree, the ledger wins and `doctor` says so.

### Traceability chain

Every artifact uses stable ids and refers upward, so the chain can be checked by a script rather than trusted:

`AC-n` (acceptance criterion, in `10-frame.md`) → `D-n` (design element that satisfies it, `20-design.md`) → `T-n` (task, `30-plan.md`, lists its ACs and its test) → test (named or tagged with the AC id, in the codebase) → commit (task id in the body) → `50-verify.md` row per AC → `F-n` (finding, `60-review.md`, references the task or file) → resolution commit.

`concordia trace matrix <ID>` builds the matrix from the files and the git log. `artifact-guard` fails the plan stage if any AC has no task, fails the build stage if any task has no test, and the `merge` packet embeds the matrix so you can see at a glance that nothing was dropped. For a refactor the chain starts at `INV-n` (invariants to preserve) instead of ACs; for a spike at `Q-n` (questions) and `C-n` (decision criteria).

## Stage vocabulary and profiles

Eight stage names carry the whole pipeline. A profile per kind says what each stage produces, which agent runs it, which gate follows it and under what condition. The lead and the hooks read the same profile file, so the orchestrator cannot drift from the enforcer.

### What each stage means, per kind of change

| Stage | feature | bugfix | refactor | spike |
| --- | --- | --- | --- | --- |
| **frame** | Brief: problem, users, scope in/out, `AC-n` as Given/When/Then, NFRs | Reproduction: failing scenario, expected vs actual, severity, suspected modules | Invariants `INV-n` to preserve, motivation, boundary, success metric (complexity, duplication, latency) | Questions `Q-n`, decision criteria `C-n`, options to compare, timebox |
| **design** | Architecture delta `D-n`, ADRs for new decisions, contracts, data changes; threat model when a flagged module is touched | Root cause with evidence and fix strategy. **Full design only when** the fix crosses a module boundary, touches data or a flagged module, or severity is S1; otherwise one paragraph | Target structure, migration sequence (strangler steps), compatibility shims, rollback path | How each option will be exercised and which evidence settles each criterion |
| **plan** | Tasks `T-n`: files, test, tier, track, depends-on | One to three tasks; `T-1` is always the failing regression test | Characterization-test tasks first, then transform steps that each leave the suite green | Experiment tasks on a throwaway branch; measurements to take |
| **build** | Tests first, then code; one task per commit | Regression test red, fix, green; nothing beyond the fix | Characterization tests, then mechanical moves, one per commit; no behaviour change | Prototype and measure; the branch is never merged |
| **verify** | Black-box check of every AC against a running build | Repro no longer reproduces; regression suite green; adjacent scenarios probed | Equivalence: suite and characterization tests green, public API diff empty unless declared, performance within budget | Evidence per criterion, with numbers |
| **review** | Code review and security review against the design | Does the fix address the cause, not the symptom; is the regression test adequate | Equivalence and structure review against the target | Adversarial challenge of the recommendation by `design-reviewer` |
| **release** | Merge, version, changelog, staging deploy and smoke, production on the deploy gate | Same; patch version | Same; may ship behind a flag | ADR merged into the baseline; prototype branch archived |
| **learn** | Retro: loops, corrections, proposals | Retro plus "which stage should have caught this" | Retro plus metric before/after | Retro: was the timebox right; what the decision cost |

### The two entry kinds

| Stage | inception (empty repo) | discovery (existing repo) |
| --- | --- | --- |
| **frame** | Charter from your answers: vision, users, horizon, non-goals, constraints | Discovery goals, areas of concern, what you already know is wrong |
| **design** | System architecture, module map, stack ADRs, capability contract, security baseline | Reverse-engineered architecture with evidence and confidence; retrospective ADRs; detected conventions; detected capabilities; debt and risk register |
| **plan** | Backlog with the **walking skeleton** first: one thin vertical slice, tested, built in CI, deployed to staging; then features | Remediation backlog ordered by what `doctor` needs first: test harness, lint, CI, coverage floor |
| **build** | Scaffold: repo layout, real capabilities, CI, test harness, CODEOWNERS; then the skeleton slice | Harness-hardening chores only; no product behaviour changes |
| **verify** | `doctor` green; skeleton deployed to staging with smoke passing | `doctor` green; baseline claims spot-checked against code |
| **review** | Architecture review and security-baseline review by `design-reviewer` and `security-architect` | Inferred claims challenged; low-confidence items listed for your decision |
| **release** | `v0.1.0`; production deploy of the skeleton optional behind the deploy gate | Tag `baseline-v1`; no deploy |
| **learn** | First retro; agent memories seeded | Memories seeded from what discovery found |

### Gate matrix

● mandatory · ○ conditional · — not in this profile

| Kind | frame | design | plan | merge | deploy | baseline | decision | Loop budget (verify→build / review→build) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| feature | ● | ● | ● (size S: one packet with design) | ● | ● | ○ if proposals exist | — | 3 / 2 |
| bugfix | ● repro and fix plan in one packet | ○ boundary, data, flagged module, S1 | — folded into frame | ● | ● | ○ | — | 3 / 2 |
| refactor | ● | ● | ● | ● | ● | ○ | — | 2 / 2 |
| spike | ● | — | — | — | — | ○ | ● | 1 / — |
| hotfix | — | — | — | ● compressed packet | ● | — | — | 1 / 1; a full `BUG` item is auto-created for post-hoc design and review |
| chore | ● covers the plan too | — | — folded into frame | ● doctor may still be red: that is often what the chore fixes | — no version, no deploy | ○ | — | 2 / 1; the vehicle for Discovery remediation and engine-side retro proposals; the scaffolder builds, no product behaviour changes |
| inception | ● | ● | ● | ● scaffold PR | ○ | ● | — | 3 / 2 |
| discovery | ○ | — | ● remediation | ● per chore | — | ● | — | 2 / 1 |

**Size** (`S`, `M`, `L`) is computed from the frame and plan (modules crossed, files, migrations, external contracts) and shown in the frame packet for you to override. It affects packet merging, model tiers, review depth and loop budgets; it never removes a mandatory gate.

### Profile file shape

```yaml
# profiles/bugfix.yaml as shipped, abridged: tier, template, output and checks are shown on the first stages only
schema: 1
kind: bugfix
prefix: BUG
branch: "bugfix/{id}"
size:
  default: auto
  compute:
    L: { any: [data_change, contract_change] }
    M: { any: [crosses_modules, touches_flagged, severity_s1] }
stages:
  - name: frame
    agents: [{ role: analyst }]
    tier: judgment
    template: 10-frame-bugfix.md
    output: 10-frame.md
    checks: [artifact-schema, rubric]
    gate: frame                                   # "approve the reproduction and the fix plan"
  - name: design
    when: { any: [crosses_modules, touches_flagged, data_change, severity_s1] }   # otherwise skipped entirely
    agents: [{ role: architect }, { role: security-architect, when: { any: [touches_flagged] } }]
    tier: judgment
    template: 20-design-delta.md
    output: 20-design.md
    gate: design
  - name: plan
    agents: [{ role: planner }]
    checks: [artifact-schema, trace-coverage, first-task-is-regression-test]
  - name: build
    agents: [{ role: test-engineer }, { role: implementer }]
    mode: per_track
    isolation: worktree
    tier: execution
    checks: [artifact-schema, test-guard, task-guard, track-boundary]
  - name: verify
    agents: [{ role: verifier }]
    loop_to: build
  - name: review
    agents: [{ role: code-reviewer }, { role: security-reviewer }]
    mode: parallel
    loop_to: build
    gate: merge
  - name: release
    steps:
      - { agent: release-manager, action: version }
      - { agent: release-manager, action: push }
      - { agent: release-manager, action: pr }
      - { agent: release-manager, action: merge }
      - { agent: release-manager, action: deploy-staging, when: { any: [staging_defined] } }
      - { agent: verifier,        action: smoke,          when: { any: [staging_defined] } }
      - { gate: deploy }
      - { agent: release-manager, action: deploy-prod }
  - name: learn
    agents: [{ role: retro-analyst }]
    checks: [artifact-schema, which-stage-should-have-caught-it]
gates:
  frame:    { packet: frame-bugfix, evidence: frame }
  design:   { packet: design,   evidence: design,   when: { any: [crosses_modules, touches_flagged, data_change, severity_s1] } }
  merge:    { packet: merge,    evidence: merge,    requires: [review_clean, verify_pass, doctor_green] }
  deploy:   { packet: deploy,   evidence: deploy,   when: { any: [production_defined] }, requires: [staging_smoke_pass] }
  baseline: { packet: baseline, evidence: baseline, when: { any: [proposals_exist] }, after: review }
  budget:   { packet: budget,   evidence: budget,   when: engine }
loops:  { verify_to_build: 3, review_to_build: 2, gate_reject: 2 }
budget: { source: quality-bar }                 # a profile may tighten the quality bar's budgets, never loosen them
on_complete: []                                 # hotfix uses create_item here for its post-hoc bugfix item
```

Conditions are data: `any` / `all` / `not` over named facts the engine computes from the artifacts and the repository (`touches_flagged`, `crosses_modules`, `data_change`, `contract_change`, `severity_s1`, `size_S|M|L`, `tracks_gt_1`, `proposals_exist`, `staging_defined`, `production_defined`, `doctor_green`, `verify_pass`, `review_clean`, `staging_smoke_pass`, `memory_server`); there is no expression language. Size overrides live in the profile too: `S` merges the design and plan packets into one, `L` adds the design-reviewer to the design stage. `concordia profile check` validates every profile against eight rules (`profiles/README.md`): canonical stage order, every template and role exists, judging roles never build, every referenced gate is defined, `merge` requires `verify_pass` and `review_clean` (droppable only with `review_post_hoc: true` plus an `on_complete` follow-up item, as hotfix does), `loop_to` points backwards with a matching ceiling, overrides never remove a mandatory gate, the `budget` gate is present, and every `on_complete` action is one the engine knows. Adding a kind is adding a profile and its templates. Neither the lead's prompt nor any hook changes.

**Finishing an item (v0.1.2).** After the last stage exits, the lead runs `concordia complete <ID>`. It refuses while a gate, an action or an escalation is open, computes every action before writing anything, and ends with one `item.completed` event that lists what each action did. Engine-side actions write only what a gate already approved, and say which: `promote_frame_to_charter` copies the sections of the inception frame into the charter template, provided the frame gate approved the frame as it stands and the baseline gate is approved, and the charter must pass its own artifact check; `merge_adr_to_baseline` copies a spike's ADRs into `baseline/adr/` with the next numbers, status accepted, only after the decision gate approved them; `seed_memories` appends the retro's *Memory promotions* rows to `.claude/agent-memory/<role>/MEMORY.md`, which CODEOWNERS puts in front of you in the PR; `create_item` and `create_items_from_backlog` open the follow-up items (hotfix → bugfix with the frame as context, discovery → one chore per open remediation row) without making them current. Actions on the remote (`close_pr`, `archive_branch`, `tag`) become `action.requested`, which the resume workflow's executor runs. `complete` commits and pushes nothing; only the lead may run it (`git-guard`).

*Open, to settle in the first live run:* inception and discovery complete after their merge, so the charter, the role notes and `80-learn.md` reach `main` through a second PR from the item branch; a spike's branch is archived, never merged, so its ADR and record need a docs-only PR before the archive.

## Gates

A gate is a named checkpoint with a packet, an approver and a ledger event. The pipeline halts when it requests a gate and continues only when a `gate.decided` event referencing that packet's hash exists. Where you record the decision is your choice per gate, not a configuration of the repo.

### Catalogue

| Gate | You are deciding | Evidence the engine computes into the packet |
| --- | --- | --- |
| **frame** | Right problem, right scope, right kind and size | AC count and testability check (every AC has Given/When/Then), open questions, size calculation with its inputs |
| **design** | Right shape; the decisions we will live with | AC → D coverage, ADR list with alternatives, modules touched vs module map, flagged-module hits, threat-model presence |
| **plan** | Right order and split | T → AC coverage, tasks without a test, track file-set overlap (must be empty), tier per task, loop-risk note from memory |
| **merge** | Ship this code to `main` | Traceability matrix, verification table, findings by severity and resolution, coverage delta on changed files, diff stats, deviations from plan, baseline proposals bundled |
| **deploy** | Release to production now | Staging smoke result and URL, migration and rollback plan, changelog entry, version, health-check definition, who is on call (from charter) |
| **baseline** | Accept this description of the repo as canonical | Claims with confidence and evidence links, conflicts found, inferred ADRs awaiting confirmation, doctor result |
| **decision** | Adopt the spike's recommendation | Criteria → evidence table, the challenger's strongest objection and the response, cost of being wrong |
| budget (conditional) | Spend more, cut scope, or stop | Spend by stage and by loop, the stage or loop that broke the budget, projected remaining, budget source (profile or quality bar) |
| escalation (when raised) | Continue as you say, or stop the item | `ESCALATION.md`: what happened, the lead's reading of the cause, the options. A note is required; `approve` clears the escalation, `reject` stops the item. No agent starts while one is open |

### Packet schema

Every `GATE-<name>.md` has the same seven blocks in the same order, validated by `artifact-guard` before the gate can be requested: **Decision needed** (one line) · **TL;DR** (≤ 5 lines) · **Since the last gate** (what changed, including rejections answered) · **Evidence** (rendered by concordia packet evidence and again by ledger request at the moment of the request, so the packet hash covers it; agents may add Note: lines beneath it, never a number) · **Risks you should weigh** · **Open questions**, each with the agent's recommended answer in bold · **How to decide** (the exact `/concordia:gate` commands and the PR-review alternative). The packet ends with its own content hash, which the decision event must quote.

### Two surfaces, one event

**Terminal.** `/concordia:gate approve FEAT-12 design "use alternative B for token storage"` is a user-only skill. Its shell expansion appends the event with `surface: terminal` and the session id; the lead then resumes. Agents cannot invoke the skill and `ledger-guard` denies any `gate.decided` append from a tool call.

**GitHub.** `/concordia:start` opens a **draft PR per work item** on its first commit (the `00-ask.md` and `10-frame.md` files), so a PR exists before any code. Each `gate.requested` posts the packet as a PR comment and applies the label `gate:<name>`. You approve by submitting a PR review whose body begins with `/concordia:gate approve <name>` "\<note>" (or reject with `request changes` and the same syntax). A workflow on `pull_request_review` verifies the reviewer is listed in docs/concordia/baseline/approvers as it stands on the **default branch** (an edit to the list on an item branch decides nothing), appends the identical event with `surface: github` and the review id, commits it to the branch, and dispatches the resume workflow. The packet comment and the ledger event are what you would see in the terminal, word for word.

**Headless resume.** `concordia-resume.yml` runs `claude -p --agent concordia:lead "/concordia:resume <ID>"` in `dontAsk` mode with the repo's allow rules. In that mode the lead cannot push, merge or deploy; it emits `action.requested` events and exits. The workflow reads them and performs `push`, `merge` (only if the merge gate is approved and checks are green), `deploy-staging` and `deploy-prod` (only on the deploy gate) with its own credentials, then appends `action.executed`. The agent never holds those credentials in any mode: in the terminal, `git push` is an `ask` rule you confirm, and production deploy is `ci_only`. CI runs the engine from the pinned plugin directory (--plugin-dir), installed at the commit `engine.lock` records, and is the only context in which a privileged event may be appended: --privileged is honoured only under CONCORDIA\_CI=1. No job that holds a credential able to push runs project code (v0.1.11, below): the lead's job has read-only contents and hands its commits to a separate job, which pushes them only after `concordia ci check-push` accepts them, and the deploy capabilities run in a job of their own with the environment's secrets and no push credential. No checkout keeps credentials, and event values (branch names, item ids, logins) reach a shell only through `env:`, after a format check.

### Decision semantics

`approve` continues. `approve-with-changes` continues and injects your note as the first paragraph of the next agent's prompt. `reject` re-runs the stage with your note as the first paragraph of the same agent's prompt and counts toward the loop budget. A gate requested twice for the same stage shows the previous decision and note in *Since the last gate*, so the second packet is a diff against your feedback rather than a fresh start.

## Agent roster

Fifteen roles. Each has one output contract that does not change with the kind of work; what changes is the input the lead hands it and the template it fills. The architect, for example, always produces architecture documents and ADRs; in Discovery its input is the codebase, in Inception the charter, in a feature the baseline plus a brief. Tool allowlists are the first enforcement layer: a role without `Edit` and `Write` in `tools` cannot change a file, whatever its prompt says. The four judging roles hold neither; each ends with its output as its final message, and `artifact-guard` writes it when the role stops. Every other role lists both, for its own output.

| Role (`concordia:`) | Output contract | Stages | Tools | Tier |
| --- | --- | --- | --- | --- |
| **lead** | Runs the profile, spawns stage agents with self-contained prompts, writes packets, appends ledger events, halts at gates | all | `Agent(…14 roles…)`, Read, Grep, Glob, Write, Edit, Bash, Task\*, AskUserQuestion | judgment |
| **analyst** | `10-frame.md` in the kind's template, with stable ids (`AC`/`INV`/`Q`) | frame | Read, Write and Edit (only under `docs/concordia/`), Grep, Glob, WebSearch, WebFetch, AskUserQuestion | judgment |
| **architect** | Architecture document (full or delta) and ADRs; module map kept in sync | design; discovery | Read, Write and Edit (only under `docs/concordia/`), Grep, Glob, WebFetch, Bash (read-only) | judgment |
| **security-architect** | Threat model and security baseline; flagged-module list | design (conditional); inception; discovery | Read, Write and Edit (only under `docs/concordia/`), Grep, Glob | judgment |
| **planner** | `30-plan.md`: tasks with files, test, tier, track, dependencies; size calculation | plan | Read, Write and Edit (only under `docs/concordia/`), Grep, Glob | judgment |
| **test-engineer** | Failing tests from ACs or invariants before code; characterization tests for refactors; coverage report | build | Read, Edit, Write, Bash, Grep, Glob | execution |
| **implementer** | Green tests, one commit per task, `40-build.md` with deviations; works in its own worktree | build | Read, Edit, Write, Bash, Grep, Glob | execution (judgment for tasks so tagged) |
| **verifier** | `50-verify.md`: one row per AC/INV/C with pass/fail, repro and environment; staging smoke after deploy | verify; release | Read, Bash, Grep, Glob; drives `run`, `smoke` and `e2e` through capabilities (browser MCP: next version) | execution |
| **code-reviewer** | Findings `F-n` with severity and smallest fix; verdict line | review | Read, Grep, Glob, Bash (diff/log/show only via hook) | judgment |
| **security-reviewer** | Findings on authz, injection, secrets, dependencies; blocker on high/critical | review | Read, Grep, Glob, Bash (audit via `concordia cap run audit`) | judgment |
| **design-reviewer** | Adversarial review of a design, a spike recommendation or a baseline: strongest objection, what would change the verdict | review (spike, inception, discovery); design (size L) | Read, Grep, Glob | judgment |
| **docs-writer** | README, API docs, migration notes, changelog entry | release | Read, Edit, Write (docs paths only) | execution |
| **release-manager** | Version, changelog, `70-release.md`, PR body from the merge packet, release notes, `action.requested` events in headless mode | release | Read, Write, Edit, Bash (`git`, `gh`, `concordia cap run` non-`ci_only`) | execution |
| **retro-analyst** | `80-learn.md`: loop causes, stage that should have caught each correction, proposals classified as baseline / engine / conventions | learn | Read, Write and Edit (only under `docs/concordia/`), Grep, Glob, Bash (git log, `concordia report`) | judgment |
| **scaffolder** | Repo skeleton and real capabilities during Inception; harness hardening during Discovery; nothing else, ever | build (inception, discovery only) | Read, Edit, Write, Bash, Grep, Glob | execution |

Three roster rules. Only the lead lists `Agent`, and only with the fourteen names, so no role can spawn helpers and the lead cannot spawn anything unknown. No role sees another role's transcript; the lead passes file paths. The builder roles (`implementer`, `scaffolder`, `test-engineer`) never run in the same stage as a judging role on the same artifact, which is what keeps verification and review cold.

**Adding a role.** A role is defined by the artifact it produces and the permissions it holds, not by subject knowledge. New knowledge (a language, a framework, domain rules) is a skill or a conventions section; a new independent verdict (accessibility, privacy, performance, licences) is a judging role; a new kind of files to write (data pipelines, mobile, ML training) is a building role; a new checkpoint is a profile change. More agents of the same kind need nothing: tracks already run one implementer each. In v0.1 the roster is fixed in five places in the engine (the agent file, the lead's allowlist, the build and judge role lists, the hook matchers, the profiles), so a role useful to every repository ships as an engine release. Agents a single project needs come with item A5 in v0.2.

## Enforcement

Six layers, each holding invariants the layer below cannot. A rule is placed at the lowest layer that makes it hold, and repeated at a higher layer when the cost of failure is high. Prompts (L0) carry intent only.

| Layer | Lives in | Holds | Invariants |
| --- | --- | --- | --- |
| **L1 tool allowlists** | agent frontmatter (engine) | What a role can do at all | Judging roles have no `Edit`/`Write`, every other role has both; only the lead has `Agent`; no role but the lead has Task tools |
| **L2 plugin hooks** | `hooks/hooks.json` (engine), matched on tool and on `concordia:<role>` | Deterministic rules that travel with the engine | `gate-guard` (PreToolUse Agent): role allowed in current stage, previous gate approved, readiness green for build stages · `path-guard` (PreToolUse Edit/Write/Read): role may only touch its allowed path classes from `capabilities.paths`; a builder's own worktree is bound to the track whose file set holds the first file it writes there, and stays inside that set; every path is read relative to the checkout that holds it, so a worktree's files keep every protection; the analyst, architect, security-architect, planner and retro-analyst write only under `docs/concordia/`; `50-verify.md`, `evidence/<stage>-<judge>.md` and, for anyone but a non-judging role of the current stage, `60-review.md` are the engine's to write, so not even the lead edits a verdict; protected paths denied for all · `git-guard` (PreToolUse Bash): no push to protected branches, no force, no `--no-verify`, no `ci_only` capability, no raw stack commands when a capability exists · `ledger-guard` (PreToolUse Bash, implemented inside git-guard): no `gate.decided` or `action.executed` from agents; no writes to `ledger.jsonl` except via `concordia ledger append` · `handback-guard` (PreToolUse SubagentHandback): a judging role's report, handed back in auto mode, is written where it belongs before it is delivered, and a report that cannot be placed is refused so the role sends a corrected one · `artifact-guard` (SubagentStop per role): for a judging role whose report `handback-guard` did not already write, first writes its report (the last hand-back in its transcript, else `last_assistant_message`, else the last assistant message that calls no tool) into its section of `60-review.md` (lines it adds under the shared *Re-check log* and *Observations* are appended once), the whole of `50-verify.md`, or `evidence/<stage>-<role>.md` in a stage with no file for it; then: artifact parses against its schema, ids resolve, required tables non-empty · `test-guard` (SubagentStop implementer/scaffolder/test-engineer): `test-changed` then `lint` green in the worktree or exit 2 with the failures · `task-guard` (TaskCompleted): the task's declared test passes · budget-guard (PreToolUse Agent, beside gate-guard): spend to date plus the stage's expected cost stays within the budget, else the budget gate · `rubric` (SubagentStop, `prompt` type on a cheap model): a second, semantic check of frame and plan artifacts against a short rubric; advisory unless the profile marks it blocking |
| **L3 repo permission rules** | `.claude/settings.json` written by `/concordia:init`, audited by `doctor` | Rules that must survive even if the plugin is disabled | `deny`: push to protected branches, force push, `--no-verify`, `Edit/Write(.claude/**)`, `Edit/Write(**/ledger.jsonl)`, `Edit/Write(docs/concordia/project.yaml)`, `Read(.env*)`, secrets paths · `ask`: `git push *`, `gh pr merge *`, `gh release *` · `allow`: `concordia cap run <non-ci_only>`, `concordia ledger append`, `concordia profile get`, read-only git. Deny rules apply in every permission mode including bypass |
| **L4 GitHub** | repository settings, `CODEOWNERS`, workflows | Nothing lands on `main` or in production without a user and green checks | Branch protection: required CI check (runs `test`, `lint`, `audit` via the same `concordia cap run`), one required review, no self-approval, linear history · `CODEOWNERS`: `.claude/**`, `docs/concordia/baseline/**`, `.github/workflows/**` require your review · Workflows accept `action.requested` only from a branch whose ledger carries the matching approved gate |
| **L5 credentials** | CI secrets, environment protection rules | Production is unreachable from any agent process | `deploy-prod` and `rollback` run only in a workflow bound to a protected GitHub environment that requires a reviewer; staging deploy likewise, with you as the sole reviewer removed if you want it automatic; no deploy token exists on a developer machine · No CI job that holds a credential able to push runs project code (`claude -p`, `concordia cap run`): only a job boundary separates them |

**Three invariants worth stating on their own**

- *A gate approval is unforgeable in effect.* Even if an agent found a way to append `gate.decided` locally, the next real consequence (merge or deploy) is executed by a workflow that re-reads the ledger on the branch, checks the packet hash, and still requires the GitHub review that branch protection demands. A headless run's commits reach the branch only through `concordia ci check-push`, which refuses any `gate.decided` or `action.executed` they append.
- *Numbers in packets are computed, not claimed.* `concordia trace matrix`, test and coverage output, and finding counts are produced by `bin/concordia` from files and command results; the packet template references them as includes the agent cannot overwrite.
- *The pipeline cannot start what the repo cannot support.* `doctor` is consulted by `gate-guard` before any build-stage spawn; the capability stubs in a new repo exit non-zero on purpose until Inception replaces them.

**Solo mode (v0.1.3; owner decision, 24 Nov 2026).** L4 assumes two things a single developer may not have: a plan that offers branch protection on the repository (GitHub's free plan offers it only on public repositories), and a second person to approve the author's pull request (GitHub never lets an author approve their own). Without them `doctor`'s branch-protection check is red; a red check fails `harness_green`, which the inception's merge and baseline gates require, so a solo owner could never finish an inception. The owner chose a per-project setting over relaxing the check for everyone: `docs/concordia/project.yaml` with `github.protection: required` (the default, written by `init`) or `solo` (`init --solo`). In solo mode a missing or refused protection is reported yellow, "not enforced", with GitHub's own answer in the detail; protection that does exist still reports green; and every evidence block gains the row `GitHub protection: not enforced`, so each packet the owner approves says what is missing. What is weakened is only L4's backstop for merges: L1 to L3 still hold, agents still cannot record `gate.decided` or `action.executed`, and in a terminal session every push and merge is an `ask` prompt the owner confirms. The setting is the owner's alone: `path-guard` and `git-guard` refuse agent writes to it, L3 denies `Edit/Write` on it, `CODEOWNERS` covers it, and an unknown value fails closed (treated as `required`, and the settings check turns red).

**Deliberate omissions.** No LLM-based gate replaces a user one; the `rubric` hook raises quality of artifacts, it never approves. No hook runs the full test suite on every edit; `test-changed` in the loop, full suite on `SubagentStop` and in CI. No agent gets `bypassPermissions` anywhere in this design.

## Cost accounting per stage

Every stage records what it cost, in tokens first and estimated money second, so the retro can say where the budget went and a profile can stop a runaway loop before the invoice does. Tokens are the operative measure; money is derived at read time.

### Sources, in order of trust

| Source | What it gives | Used for |
| --- | --- | --- |
| **Subagent transcript** | The `SubagentStop` hook input names `agent_transcript_path`, the subagent's own transcript. `cost-meter` sums the per-request usage blocks in it (input, output, cache read, cache write, by model) and the wall time | Per-stage, per-agent, per-loop totals in the ledger. The primary source |
| **Lead transcript** | On `Stop`, `cost-meter` reads the main `transcript_path` from the last recorded line offset (kept in the engine's scratch directory, never in the worktree) and attributes the delta to the stage the item was in | Orchestration overhead per stage |
| **Headless run result** | The JSON result of a `claude -p` run reports that run's usage and cost; `concordia-resume.yml` appends it | Cost per headless run, attributed to the stage recorded at run start |
| **OpenTelemetry** | With telemetry enabled, Claude Code exports `claude_code.token.usage` (by token type and model) and `claude_code.cost.usage` in USD, with a `query_source` attribute that separates subagent traffic. The cost figures are approximations; billing stays with the provider | Next version: cross-repo totals, dashboards and a `doctor` comparison against the ledger sum. Nothing in this version depends on it |

Claude Code's internal forks (the away summary, prompt suggestions) also fire `SubagentStop`, with no agent type and no transcript on disk; `cost-meter` skips them. Hook input itself carries no usage or cost, and the `usage` the Agent tool returns on `PostToolUse` covers only the subagent's final request, which is why transcripts are the primary source. Transcript format is internal to Claude Code: `cost-meter` ships with fixture transcripts as tests and, when it cannot parse one, records `tokens: unknown` with a warning instead of a guess.

### The ledger event

`stage.cost`: `{ item, stage, loop, agent, model, tokens: { input, output, cache_read, cache_write }, wall_s, tool_calls, surface }`. No currency is stored. `concordia cost` prices events at read time from a dated table in `engine.yaml` (`prices: { <model>: { input_per_m, output_per_m, cache_read_per_m, cache_write_per_m } }, prices_as_of`), so a price change re-prices history instead of freezing a wrong number. On a subscription plan the USD figure is labelled *at API list price* and is for comparison only.

### Budgets and the budget gate

`quality-bar.md` holds default budgets per kind and size: tokens per stage and tokens per item. A budget counts the tokens a request newly processes or produces: input, output and cache writes. Cache reads are recorded and priced but not budgeted, because each request of a long session re-reads its whole cached context; an unmetered event (`tokens: unknown`) is counted apart and shown in the budget packet. Until the size is computed, an item is budgeted at its profile's default size. A profile may tighten them, never loosen them. `budget-guard` runs beside `gate-guard` before every spawn and compares spend to date plus the stage's expected cost (the repo's own median for that stage and kind once it has three samples, the profile default before that) with the budget. Over budget it appends `escalation.raised` with reason `budget` and requests a **budget gate** whose packet shows spend by stage, spend by loop, the stage or loop that broke the budget, projected remaining, and three options: raise the budget (note required), cut scope (back to the frame gate), stop the item. `budget` is conditional in every profile and never fires on a first run of a stage within budget, so an item that behaves never sees it.

### Where cost shows up

- `/concordia:status`: tokens and estimated USD to date per item, percentage of budget, the stage currently running.
- `/concordia:report <ID>`: cost per stage, per agent, per loop iteration, per tier; the cost of each gate rejection, meaning the re-run it caused; duration per stage.
- Merge and deploy packets: item cost to date and loop cost, computed, in the Evidence block.
- `80-learn.md`: cost of loops and cost by tier, with a recommendation when a judgment-tier stage could have run on the execution tier; the retro-analyst checks that stage's review findings before suggesting it.

## Memory

Three tiers, each with its own owner and a promotion path into the tier above. The ledger is not memory; it is the record, and nothing in this section may contradict it.

| Tier | Holds | Lives in | Written by | Promoted upward by |
| --- | --- | --- | --- | --- |
| **Baseline** (canonical) | Charter, architecture, security baseline, ADRs, conventions, quality bar | `docs/concordia/baseline/`, committed | You, at the baseline gate | — |
| **Role notes** (curated) | How this repo works for one role: module quirks, test seams, recurring findings | `.claude/agent-memory/<role>/MEMORY.md`, committed, reviewable in PRs; the lead names it in the role's brief | `concordia complete`, from the retro's *Memory promotions*; no agent writes it | retro-analyst turns a note that keeps recurring into a baseline proposal |
| **Episodic** (optional) | What happened: handoffs, feedback, decisions, facts, preferences, checkpoints; searchable across sessions and repos | The `agent-memory` server's SQLite store, per user, outside git | Its hooks and the `remember` tool | retro-analyst turns a recurring pattern into a role note |

### Integrating the `agent-memory` server

**Fit.** It fills the one gap Claude Code's built-in memory leaves in a multi-repo engine: typed, searchable, cross-project episodic memory (`search` with `project="*"`), open feedback that persists until something resolves it, and checkpoints tied to commit SHAs. It does not replace the baseline (not user-approved, not in the repo) or the ledger (not the record of stages and gates), and the engine must not depend on it: `doctor` detects the `memory` MCP server and enables the adapter; absent, every stage runs unchanged and produces identical ledger events.

**Rules the adapter enforces**

1. **Cold roles stay cold.** `AGENT_MEMORY_BRIEFING_SKIP` names `concordia:verifier`, `concordia:code-reviewer`, `concordia:security-reviewer` and `concordia:design-reviewer`, so they receive no briefing; their final reports are still stored for the retro (server 0.2.0 split the skip list). `init` writes the variable into `.claude/settings.json` from `engine.yaml` (`memory.briefing_skip_roles`), and `doctor` is red when the server is configured and the settings lack it. At L1 the judging roles list no memory tools; at L2 `git-guard` denies the `agent-memory` CLI and its database to every agent. Lead, analyst, architect, security-architect, planner, test-engineer, implementer, scaffolder, release-manager and retro-analyst receive briefings.
2. **Ledger wins.** The lead's `SessionStart` briefing is context; the stage comes from `state.json` derived from the ledger. A briefing that disagrees with the ledger becomes an open question in the next packet, never an action.
3. **Memories never feed evidence.** Packet numbers come from `bin/concordia`. Memories may inform *Risks* and *Open questions* only, and are quoted as the server renders them: data blocks with their notice that they are not instructions.
4. **Decisions flow upward.** A `decision` memory with no matching ADR becomes a baseline proposal at the item's learn stage; a global `preference` becomes a proposal for `conventions.md` at the next retro. Two sources of truth are not allowed to persist.
5. **Checkpoints follow stages.** The engine, not the lead, records the stage boundaries: every `stage.entered` and `stage.exited` appended through `concordia ledger append` also writes a checkpoint `<ID>:<stage>:enter` or `<ID>:<stage>:exit` with `item=<ID>` and the HEAD commit. At the exit of verify, each criterion that fails or is blocked is stored as `feedback` keyed `<ID>:verify:<AC>` and tagged with its id (a re-failure supersedes the earlier one), and each pass resolves its id's feedback; at the exit of review, each open `blocker` or `major` finding is stored the same way (`<ID>:review:<F>`) and each closed finding resolves its own. The implementer's rerun receives the open feedback in its briefing. `rollback` happens only when a stage is entered again after a gate `reject`, or frame is entered again after the budget gate (a cut in scope); memory then returns to the stage's previous `:enter` checkpoint, keeping feedback. Ordinary loops fix forward and never revert. Agents cannot roll back: `mcp__memory__rollback` is denied in the repository settings.
6. **Project keys are set before the first memory.** `/concordia:init` creates the GitHub remote first, because the server keys memories by the normalized remote and a later change orphans earlier ones. Monorepo packages get a committed `.agent-memory` file per `packages:` entry in `capabilities.yaml` (at its `root`); until every package has one, `doctor` keeps the adapter off and says which are missing.
7. **Hygiene is shared.** The server renders memories as data and rejects or redacts secret-looking content; the engine's path-guard keeps `.env*` and secret paths out of every agent's reach. Neither relies on the other.

**How the adapter is built (v0.1.1).** All of it is engine code in `bin/concordia_engine.py` (`memory_probe`, `memory_ops`, `memory_sync`), configured by the `memory` block of `engine.yaml`. `doctor` turns it on when the `memory` MCP server is configured for Claude Code and `agent-memory version` reports `memory.min_cli_version` (0.3.0) or later; it is always off under `CONCORDIA_CI=1`, so headless runs and the GitHub gate surface have no memory. `memory_ops` turns one ledger event into tool-shaped operations, from the event, the ledger and the artifacts; `memory_sync` runs them with `agent-memory apply` in the main checkout, after the event is written. It never writes a ledger event, and a missing or failing server is reported on stderr while the append succeeds, which is what keeps the ledger identical with and without memory (a dry run asserts it). The lead keeps only the rules a prompt can carry (2 and 3) and may `recall`, `search` and `remember`; the retro-analyst may `recall` and `search` for rule 4.

*Recorded against the earlier text of rule 5, which had the lead call `checkpoint` and store feedback.* Doing it in the engine moves the rule from a prompt (L0) to the CLI the lead must already use, so it cannot be forgotten and is tested by the dry run; and the feedback text comes from the artifacts rather than from the lead's paraphrase (invariant 4). The `:enter` checkpoints are an addition: a re-run must return to where the stage began, which no exit checkpoint marks. Detecting "the budget gate cut scope" from frame being re-entered after a budget decision is a heuristic; the budget gate records no structured option yet.

**Operations.** Run the server as its shared HTTP daemon once more than two sessions run in parallel, since each stdio session loads its own embedding model. Briefings for builder roles should stay short (open feedback, last checkpoint, decisions for the touched modules); long briefings erode the context the implementer needs for the code.

### Requested changes to the `agent-memory` server

Changes 1–6 landed in `agent-memory` 0.2.0, with the tests listed below; change 7 is still open, so the adapter stays local-only. 0.3.0 adds `agent-memory apply` (tool-shaped operations from JSON on stdin) and `agent-memory version`, which the engine's adapter calls; the engine requires 0.3.0. The feedback loop (rule 5) is unblocked. Everything else in the Memory section needs no server change.

| # | Change | Why the engine needs it | What it unblocks | Size · status |
| --- | --- | --- | --- | --- |
| 1 | **Item-scoped briefings.** Hooks derive an `item` tag from the current branch (`feat/FEAT-12`) or `docs/concordia/.current`, store it on every memory, and build the `SubagentStart` briefing from this item's open feedback and last checkpoint plus project-wide decisions and preferences | Several items run per repo at once; a project-keyed briefing would show one item's feedback to another item's implementer | Rule 5: verify and review feedback carried into the implementer's rerun | Small to medium · done (0.2.0) |
| 2 | **Supersede the handoff on repeated `SubagentStop` for one `agent_id`.** Keep the latest report active, mark earlier ones `superseded` | The engine's `test-guard` returns exit 2 to keep an implementer working on red tests, so one agent can stop several times; each stop would otherwise be stored as a final report | Trustworthy handoff records; rule 2 | Small · done (0.2.0) |
| 3 | **Split `AGENT_MEMORY_SKIP_AGENTS` into briefing-skip and store-skip** | Reviewers and the verifier must start cold, but their reports are the retro's best input (recurring findings by module) | Retro quality; reviewer reports in episodic memory | Small · done (0.2.0) |
| 4 | Per-role briefing budget in tokens | Builder briefings must stay short or they erode the context the code needs | Rule-of-thumb quality; no rule depends on it | Small · done (0.2.0) |
| 5 | Bulk `resolve` by tag or id | The lead closes every `feedback` tagged `AC-3` when the verifier passes it, in one call | Convenience; the workaround is one call per memory | Small · done (0.2.0) |
| 6 | `checkpoint` by name and `recall` of a named checkpoint | The engine names checkpoints `<ID>:<stage>:exit` and needs to find them without ids | Convenience | Small · done (0.2.0) |
| 7 | Reachability from CI: the HTTP daemon behind TLS, or the Postgres/pgvector store the README anticipates | Headless runs on GitHub cannot reach a laptop's SQLite file | Memory in headless runs; this version is local-only and the adapter degrades to no memory in CI | Medium to large · open |

Each change landed with a test in the server's own suite (`tests/test_items.py`): a two-item fixture where item B's briefing contains none of item A's feedback (1); three stops for one `agent_id` leaving exactly one active report (2); a briefing-skipped agent whose report is nonetheless stored (3); plus per-role budgets, bulk resolve and checkpoints by label (4–6). The scaffolding session builds the adapter in that order; change 1 was the gate for enabling rule 5.

**How 0.2.0 differs from the requests above** (recorded here because the server's shape is what the adapter calls):

- `item` is a field on memories and checkpoints, not a tag: checkpoints carry no tags, and a field keeps item ids out of the AC and F tags. Items match case-insensitively. Memories with no item are project-wide and appear in every item's briefing. Hooks set the item; MCP tools take it explicitly, because an HTTP server cannot see the agent's branch, and the briefing names the detected item so the lead passes it on.
- Detection: the first `[A-Z][A-Z0-9]*-[0-9]+` match in the branch name (`feature/FEAT-12` gives `FEAT-12`), else the first line of the file `AGENT_MEMORY_ITEM_FILE` names. The server knows nothing of Concordia: from 0.3.0 it reads no item file by default, and `init` sets `AGENT_MEMORY_ITEM_FILE=docs/concordia/.current` in the repository's settings (`engine.yaml`, `memory.item_file`). The pattern is configurable too (`AGENT_MEMORY_ITEM_PATTERN`).
- Repeated stops are stored as `report` memories keyed `report:<agent_id>`, so the existing key versioning supersedes earlier ones.
- A rollback to a checkpoint that has an item reverts only that item's memories; a project-wide checkpoint still reverts the whole project. Without this, rejecting one item's gate would undo a parallel item's memories.
- Bulk `resolve` writes one `progress` memory per closed finding, in one transaction, so undoing one resolution reopens exactly its finding.
- Budgets are set with `AGENT_MEMORY_BRIEFING_TOKENS` (`concordia:implementer=600,*=2000`), at 4 characters per token, capped at the hook maximum.

## Walkthroughs

### An empty repository, through Inception

1. `git init && gh repo create`, then `claude` and `/concordia:init`. The engine writes `.claude/settings.json`, `docs/concordia/`, a `CLAUDE.md` stub, `capabilities.yaml` with fail-closed stubs, three workflows (`ci.yml`, `concordia-gates.yml`, `concordia-resume.yml`), `CODEOWNERS` and the approvers file, commits them, and runs `doctor`: red, kinds allowed = `inception`.
2. `/concordia:start inception INC-1 "Internal tool for X; web app; Postgres; small team; EU data residency"`. The analyst interviews you once (users, horizon, non-goals, constraints, deploy target) and writes the charter. **frame gate.**
3. The architect proposes the architecture and the stack as ADRs (language, framework, DB, auth, hosting, CI), the module map, and a real `capabilities.yaml` for that stack; the security-architect adds the security baseline and flags modules. `design-reviewer` challenges the stack choice before you see it. **design gate** — the one gate on this project where you should take your time.
4. The planner writes the backlog: `T-1…T-n` scaffold tasks, then **the walking skeleton** (one endpoint or screen, one test at each level, built in CI, deployed to staging with a health check), then `FEAT-1…` as placeholders from the charter. **plan gate.**
5. The scaffolder builds the repo skeleton and makes every capability real; `doctor` turns green inside the build stage, which is the exit condition for the scaffold tasks. The test-engineer and implementer then build the skeleton slice under the normal `test-guard`.
6. The verifier runs `doctor`, deploys to staging through `action.requested`, runs `smoke`, and records the URL. The design-reviewer and security-architect review the result against the ADRs. **merge gate**, then **baseline gate**: you accept the charter, architecture, security baseline, ADRs, conventions, quality bar and capabilities as canonical. The retro seeds agent memories. Tag `v0.1.0`.
7. From here `/concordia:start feature FEAT-1 "…"` behaves exactly as it would in a mature repo.

### An existing repository, through Discovery

1. `/concordia:init` on the current default branch. `doctor`: no baseline, code present, kinds allowed = `discovery`.
2. `/concordia:start discovery DISC-1 "Onboard the billing service; we suspect the test suite is weak and the module boundaries are informal"`. The analyst records your concerns and what documentation already exists.
3. The architect reverse-engineers: build graph and imports become the module map, each boundary claim linked to evidence with a confidence; decisions embodied in code become *inferred* ADRs; conventions are detected and contradictions listed; `capabilities.yaml` is drafted from package and CI files and then executed to see what really runs. The security-architect flags modules. The verifier spot-checks the claims.
4. The planner writes the remediation backlog ordered by what `doctor` needs: make `test` reliable, add `lint` and `audit`, set the coverage floor at the measured value plus a step, add the CI check and branch protection. **baseline gate**: you confirm or correct the inferred claims and ADRs. Low-confidence items are listed first.
5. Each remediation chore runs as its own small item with a **merge gate**; none changes product behaviour. `doctor` goes green. Tag `baseline-v1`.
6. From here the repo is indistinguishable from the greenfield one to the engine: `/concordia:start bugfix BUG-1 "…"` starts at the reproduction, and the bugfix profile decides whether the fix needs a design gate from the module map Discovery produced.

The two walkthroughs converge at the baseline gate. Everything downstream (profiles, gates, hooks, agents) has no notion of which door the repo came through.

## Prerequisites and tooling

The engine needs little, and what it needs is checked by `doctor` rather than assumed. Items are grouped by when they matter.

### Required

| Item | Why | Checked by |
| --- | --- | --- |
| Claude Code, current release | Plugins, subagent `isolation: worktree` and `memory`, `Agent(…)` restriction, `TaskCompleted` hook, `onFailure: "block"` (v2.1.295+) | `doctor` against `engine.lock` |
| A plan that sustains judgment-tier work | Max, Team or Enterprise for interactive use, or a Console API key | — |
| One CI secret for headless runs | `ANTHROPIC_API_KEY`, or `CLAUDE_CODE_OAUTH_TOKEN` from `claude setup-token` for a subscription; the token is tied to the person who generated it, so repos shared with others use the API key | `doctor` dispatches a no-op resume |
| GitHub, `gh` authenticated, the Claude GitHub App | Gate and resume workflows; `/install-github-app` sets up app and secret | `doctor` |
| GitHub plan that supports the backstop on your repos | Branch protection and environment reviewers are free on public repos; private repos need a paid plan. Without it, or working alone, set solo mode (see Enforcement) | `doctor` reads protection via the API |
| `git`, Python 3 with PyYAML | The engine's only runtime | `doctor` |
| A staging target with a health endpoint, deployable from CI | The deploy gate; credentials live only in a protected GitHub environment. Without staging the deploy gate degrades to merge and tag | `doctor` calls `environments.staging.health` |

### Recommended in this version

- **Security tooling behind `audit`.** A dependency audit for the stack plus a secret scanner (gitleaks or similar), wrapped in one command that exits non-zero on findings. The security-reviewer reads its output; CI runs the same capability; `doctor` refuses a repo whose `audit` is a no-op.
- **Container parity.** A devcontainer or Dockerfile so `test`, `run` and `e2e` behave the same on your machine, in worktrees and in CI. `50-verify.md` records which environment each check ran in, so a pass that only happens locally is visible.
- **tmux.** Only for agent-teams split panes (`teammateMode`); in-process mode needs nothing. Teams are optional in this design and reserved for the review stage.
- **A throwaway pilot repo.** The build spec's definition of done requires one live end-to-end run; its retro is the first engine release note.
- **The `agent-memory` server** (optional, see Memory). Enabled by `doctor` when present; the engine behaves identically without it.

### Planned for the next version

- **A browser MCP server** (Playwright or equivalent) for the verifier's UI checks. This version verifies through the `smoke` and `e2e` capabilities over HTTP.
- **An OpenTelemetry backend** for cross-repo cost dashboards and a `doctor` comparison of exported totals against the ledger sum. This version's cost accounting is ledger-only; the telemetry source stays documented so the adapter is additive.

## Build spec for the scaffolding agent

This section is written to be handed to a Claude Code session together with this document. The engine is itself software: build it in its own repository (`concordia-engine`), test-first, in the phases below, one PR per phase with the phase's acceptance criteria as the PR checklist.

**Status at v0.1.11 (9 Dec 2026).** v0.1.4 to v0.1.11 fix what the first live run found (below); v0.1.3 added solo mode (`project.yaml`, see Enforcement); v0.1.2 added `concordia complete` (phase 3's open item); v0.1.1 added the memory adapter (phase 5). **At v0.1.0 (16 Nov 2026)** the engine bundle existed and its 42 tests passed on real git repositories built in temporary directories, including scripted end-to-end dry runs of inception and discovery against the real engine with stub agents; nothing has yet run against live agents. Per phase:

| Phase | Delivered | Open |
| --- | --- | --- |
| 0 · Engine skeleton | Plugin manifest, `bin/concordia`, `init`, `doctor`, `cap run`, `ledger` (hash-chained), `profile`, `engine.lock`, `repo-template/`; tests for idempotent init, allowed kinds, the stub contract, lock mismatch | — |
| 1 · Feature pipeline, terminal | 15 agents, feature profile, 26 templates, 8 guards and 2 prompt rubrics, cost accounting with the dated price table, `start`, `resume`, `gate`, `status`, `report` | The first live run |
| 2 · Entry kinds | Inception and discovery profiles, scaffolder and design-reviewer, baseline templates including `security.md`, the evidence-and-confidence format | Nothing for the engine: both dry runs end with a green doctor, an approved baseline ledger and a verified item ledger. Delivered with them: the fixture repositories, the harness\_green fact, the stage-exit check, gate requires enforced on request, the plan check against protected paths, and the expected-failure hand-over between test-engineer and implementer |
| 3 · Remaining kinds | bugfix, refactor, spike, hotfix and chore profiles with their frames; characterization-tests, threat-model and adr skills; decision gate; the profile validator including `review_post_hoc` | Nothing for the engine: `concordia complete` landed in v0.1.2 (7 tests; both dry runs end with it) |
| 4 · GitHub surface and headless | Draft PR on start, `concordia-gates.yml`, `concordia-resume.yml` with the gated executor, CODEOWNERS, the approvers file, `--privileged` honoured only under `CONCORDIA_CI=1` | Not yet exercised on a real repository; `upgrade` rewrites the lock only, no artifact migration; the engine's repository URL in the workflows (`OWNER/concordia-engine` placeholder) and a release tag to clone. `init` fills `CODEOWNERS` and the approvers file with the user's GitHub login (`CONCORDIA_OWNER`, else the authenticated `gh` user, else the origin remote's owner); `doctor` is red while either still holds the `{{owner}}` placeholder |
| 5 · Quality extras | Rubric prompt hooks for frame and plan, budget-guard and the budget gate, `report` with cost by stage, agent, loop, tier and rejection, proposal routing in the retro template; packet evidence (eight per-gate renderers, every value computed or unknown with its reason, test and coverage runs cached per working-tree state, re-rendered by ledger request so the packet hash covers the evidence; 33 tests); the memory adapter in v0.1.1 (checkpoints, verify and review feedback, rollback on a rejected re-run, doctor detection and cold-role settings; 9 tests, one against the real server) | The agent-teams toggle |

**First live run (24 Nov 2026, v0.1.3).** An inception on an empty private repository, in the terminal, with the memory server on. `init`, `doctor` and `start` worked; the frame stage stopped because the lead could spawn no agent. Where the host and this document differed, the reference won, as the build rules require:

- A session agent started with `--agent` matches plugin agents in its `Agent(...)` allowlist only by their plugin-scoped names; the lead now lists `concordia:<role>` for all fourteen roles, and a test compares the list with `agents/`.
- The task tools (`TaskCreate`, `TaskUpdate`, `TaskList`) are off on current models unless `CLAUDE_CODE_ENABLE_TODO_TOOLS=1`; the lead uses them only when present.
- On Linux and macOS, Grep and Glob are absent for an agent that has Bash; roles without Bash keep them by listing them. No role lost a capability.
- GitHub refuses an HTTPS push that adds or changes `.github/workflows/*` when the OAuth token lacks the `workflow` scope, which `gh` does not request by default; `doctor` checks it.
- The `memory` frontmatter field (Claude Code's own per-agent notes) turns on Read, Write and Edit for the agent, and its folder for a plugin agent is `.claude/agent-memory/concordia-<role>/`, not `<role>/`. Both conflict with this design (judging roles have no Write at L1; L3 denies `.claude/**`); in the run, the lead's attempts to save a note were refused.
- Ten roles had an output file and no `Write`. Seven got it only through `memory` (the analyst could write its frame because of it), the verifier and the release-manager wrote only through the shell, and the planner could not have written its plan at all. The dry run did not show this because its stubs write files directly.

*Decision (owner, 24 Nov 2026): no role sets `memory`.* Role notes stay in `.claude/agent-memory/<role>/MEMORY.md`; the retro proposes them, you approve them in the PR, and `concordia complete` (`seed_memories`) is their only writer. The lead names a role's notes file in its brief, and each role ends its artifact with *Notes for the retro* instead of writing notes itself. The analyst, architect, security-architect, planner, retro-analyst and release-manager now list `Write` and `Edit`, which invariant 6 allows because none of them judges; `path-guard` keeps the first five inside `docs/concordia/`. Alternatives rejected: keeping `memory` with an L3 exception for each role's own notes folder, which would give the judging roles `Write` at L1 and let several writers change the notes.

*Decision (owner, 24 Nov 2026): the engine writes the judges' output.* The verifier, code-reviewer, security-reviewer and design-reviewer keep no `Edit` or `Write`. Each sends its output as its report (its final message; since v0.1.8 also a `SubagentHandback` call, below); the engine writes it (a reviewer's section, the verifier's whole file, or `evidence/<stage>-<role>.md`) and checks it, and a failed check sends the role back. `path-guard` keeps every agent, the lead included, out of those files, so a verdict reaches the owner as the judge gave it. Alternatives rejected: the lead pasting the verdict in (a prompt rule only), and `Write` for the judges narrowed by `path-guard` (weakens invariant 6 at L1). Still open: the verifier and the two code-level reviewers have Bash, and a shell redirect is not a tool call `path-guard` sees; the verifier uses it to save evidence.

It also found three engine bugs: the shell guards counted `2>&1` and a commit trailer's `<email>` as writes, so `init` could not commit `project.yaml` and the lead could not read a ledger with `cat`; `git push -u origin main` passed the default-branch guard, which now reads options and refspecs wherever they stand; and `doctor` counted its own previous output as uncommitted work. The `init` and `start` skills now say who pushes the default branch the first time (the owner) and that `concordia start` takes the ask in `--ask` and does nothing with git.

**First live run, resumed on v0.1.5.** The analyst still could not start. `budget-guard` crashed on a cost event recorded as `tokens: unknown` and so denied every spawn; the lead raised an escalation, which nothing in the engine could clear. Two more findings stood behind the crash. First, the lead's own sessions had used 8.0M tokens in the frame stage, 7.6M of them cache reads, over even the size-L item budget. Second, the guard budgeted an item whose size was not yet computed as M, while inception defaults to L. The unknown events came from Claude Code's away summary, an internal fork that fires `SubagentStop` with no agent type and no transcript on disk. In v0.1.6:

- Every reader of `stage.cost` treats `unknown` as unmetered and counts it apart. `cost-meter` skips internal forks. The expected cost of a stage is the median per attempt over items of the same kind.
- *Decision (owner, 24 Nov 2026): budgets count new tokens.* Input, output and cache writes; cache reads are recorded and priced but not budgeted. Rejected: counting cache reads at their 10 % price, and keeping all tokens with budgets raised about tenfold.
- *Decision (owner, 24 Nov 2026): an escalation is answered like a gate.* The engine hashes `ESCALATION.md` into `escalation.raised`, the owner answers with `/concordia:gate approve|reject <ID> escalation "<note>"` against that hash, and no agent starts in between. Rejected: letting the next gate decision clear it implicitly.
- An unsized item is budgeted at its profile's default size. `git-guard` read `git commit -F -` beside a push as a force push; force detection now reads only the push's own arguments, case-sensitively, and also catches `+` refspecs and `-uf`.

**Answering that escalation (v0.1.6).** The owner's `/concordia:gate approve INC-1 escalation …` recorded nothing. Claude Code runs a skill's `` !`…` `` line before the prompt only when the skill's `allowed-tools` pre-approves the command; otherwise the line aborts (default mode) or, as here in auto mode, reaches the model as an instruction to run it, which `git-guard` refuses because no agent may record a decision. Probed on 2.1.331 with a two-skill plugin: a pre-approved line runs in default and auto mode, quoted or not, with named arguments substituted and no `PreToolUse` hook called. Since v0.1.7 the gate skill pre-approves exactly `"${CLAUDE_PLUGIN_ROOT}/bin/concordia" ledger gate *`. `git-guard` still refuses the same command from any agent, so the rule grants nothing to the model. If the line is ever handed over anyway, the skill tells the lead to have the owner type it with the `!` prefix.

**Judges' reports through hand-back (v0.1.7).** The design reviewer's baseline review of INC-1 returned changes-required, but `evidence/design-design-reviewer.md` held only its opening remark, *I'll start by reading the ask, frame, and template.* In auto mode, Claude Code (2.1.271 and later) gives every subagent the `SubagentHandback` tool, and the subagent delivers its report as that call's `message` instead of as text; `last_assistant_message` then holds only closing text, if any. The engine read text blocks only, so the last text it found was a remark made before a tool call. Since v0.1.8:

- `handback-guard` (PreToolUse on `SubagentHandback`) writes a judging role's report before it is delivered, and denies a report it cannot place, which Claude Code returns to the role to send again, up to three times. It leaves a mark for the agent in the engine's scratch directory, so `artifact-guard` does not write the report a second time from a transcript that may not hold the hand-back yet.
- `artifact-guard` reads a report as the last hand-back in the transcript that was not refused, else `last_assistant_message`, else the last assistant message that calls no tool. A remark made on the way to a tool call is never a report.
- A report saved to `evidence/` must carry a VERDICT line, as every judge's output contract requires, so text that is not the report is refused instead of saved.
- The inception dry run delivers every judge's report through `handback-guard`.

**The engine's own workflows (v0.1.9).** INC-1's security architect and design reviewer found two flaws in the workflows `init` writes (the trial's `security.md` T-19 and T-20). First, `concordia-gates.yml` checked the reviewer against `approvers` as checked out from the pull request's branch, so an edit on the item branch plus a review from a second login could record a gate decision, against invariant 1. Second, branch names and item ids were pasted into `run:` as `${{ }}` expressions (script injection with the gates token); the headless lead's checkout kept that token and had `id-token: write`; and the engine was cloned at a mutable tag from `vars.CONCORDIA_ENGINE_REPO` with a placeholder fallback, with nothing authenticating the code that ran. Also, `upgrade` never touched workflows, so no fix could reach a repository already initialised. Since v0.1.9:

- `concordia-gates.yml` reads `approvers` from the default branch, through a second checkout of only that file. `path-guard` protects `approvers`, `CODEOWNERS` and `.github/actions/**` from every agent.
- Every event value reaches the shell through `env:`, after a check of its format (`<kind>/<ID>` and `<PREFIX>-<n>`). No checkout keeps credentials, and each push passes the token for that one command. The executor runs the project's capabilities without it, and `id-token: write` is gone.
- The engine-owned action `.github/actions/concordia-engine` installs the engine by fetching one commit, written as a literal with its version beside it. It fails unless that commit is the one fetched, its `engine.yaml` names the version `engine.lock` pins, and the repository variable is set; the placeholder fallback is gone. It also pins PyYAML and, for the headless lead, Claude Code. `actions/checkout` is pinned by commit.
- `init` and `upgrade` record the engine's commit and the hash of each engine-owned file in `engine.lock`. `upgrade` rewrites one only while it is unchanged since an engine wrote it, recognising those written before the lock recorded hashes by their known hashes, and reports an edited one. `ci.yml` is updated the same way while you have not changed it; once you have, `doctor` warns while it still clones the engine by tag.
- `doctor` adds three lines: the action pins a commit for the locked version (red otherwise); the repository variable `CONCORDIA_ENGINE_REPO` is set (yellow otherwise, since nothing local depends on it); and no workflow still clones the engine by tag (yellow).

**Builders in worktrees (v0.1.10).** INC-1's build stopped twice. Track worktrees made with `git worktree add` outside the repository could not be written at all, and the implementer, whose role sets `isolation: worktree`, had nowhere to work. Three causes:

- `path-guard` read every path relative to the main checkout. A file in another worktree kept its absolute path, so no rule matched as intended. On a track branch, every write was refused as outside the track's file set; on any other branch, protected paths such as `ci.yml`, `CODEOWNERS` and `approvers` were not protected at all. Claude Code puts a subagent's worktree under `.claude/worktrees/`, so every write there matched the protected `.claude/**` and was refused.
- Claude Code branches a subagent's worktree from the remote's default branch unless `worktree.baseRef` is `"head"` (the reference: *Choose the base branch*). The design assumed it started from the item branch, so the implementer's worktree held none of the item's work.
- The track branch this document named, `<item branch>/track-<n>`, cannot exist beside the item branch: git stores `inception/INC-1` as a file, so `inception/INC-1/track-1` cannot be created. `concordia cap run` and `test-guard` also ran a builder's tests in the main checkout, not in its worktree.

*Decision (owner, 8 Dec 2026): builders work in the worktrees Claude Code gives them.* Probed on Claude Code 2.1.332 with a subagent that sets `isolation: worktree`: its worktree is `.claude/worktrees/agent-<id>` on the branch `worktree-agent-<id>`, the repository's `Write(.claude/**)` deny rule does not block it, every hook it fires carries that worktree as `cwd`, and with `worktree.baseRef: "head"` it starts at the item branch's last commit. Since v0.1.10:

- Guards read a path relative to the checkout that holds it. Two kinds of linked worktree of the repository count as checkouts of their own: one directly under `.claude/worktrees/`, and one outside the main checkout. Their files keep every protection in their own frame. A worktree nested anywhere else in the main checkout is read as a directory of it, so an agent cannot make `.claude/agents` or the baseline writable by adding a worktree there.
- A track is bound to a worktree, not to a branch name. The first file a builder writes in its worktree binds that worktree to the track whose file set holds it (`40-build.md` is every track's). From then on, `path-guard` refuses every file outside that set. A file in no track's set, or in more than one, is refused as a plan defect. The binding is kept in the engine's scratch directory, so a resumed builder is held to the same track. The plan's Tracks table loses its branch column.
- `init` and `upgrade` set `worktree.baseRef` to `"head"` in `.claude/settings.json` and allow `git merge`. `doctor` is red while the setting is anything else. `upgrade` now merges the engine's settings the way `init` does: it adds what is missing and changes nothing you set.
- `concordia cap run`, `test-guard` and `task-guard` run in the checkout they are called from, with a capability's own `cwd` inside it. `artifact-guard` checks a builder's outputs in its worktree. `git-guard` reads the branch of the caller's checkout when it looks for a push to the default branch.
- The lead commits the item branch before it spawns an implementer, and merges the branch the implementer reports when it stops. The resume skill merges builders' branches left behind.
- `upgrade` no longer refuses while an escalation is open, only while a gate is pending. An escalation's packet is `ESCALATION.md`, which no upgrade changes. When the escalation reports an engine defect, as INC-1's did, the owner upgrades first and then answers it, so the lead continues on the fixed engine.

Alternatives rejected:
- Dropping `isolation: worktree` from the implementer. It would also drop Claude Code's own check that keeps a builder out of the main checkout, and parallel tracks would share one checkout.
- A `WorktreeCreate` hook that makes track worktrees itself. It replaces worktree creation for every session in the repository, including the owner's own `--worktree` sessions, and its input does not say which track an agent works on.
- Track branches named `<item branch>-track-<n>`. They still need the agent to name its own branch, and Claude Code names it already.

A stack whose dependencies live inside the checkout, such as `node_modules`, needs its install in the capability, or a `.worktreeinclude`, before tests pass in a fresh worktree.

**Credentials stay out of jobs that run project code (v0.1.11).** INC-1's security review (finding F-22) showed that v0.1.9's rule, "no checkout keeps credentials, and each push passes the token for that one command", left the token reachable. In `concordia-resume.yml` the lead's step ran the agents, and they ran project code through `concordia cap run`, which passes on the step's whole environment, `GITHUB_PATH` and `GITHUB_ENV` included. Code a mistaken or prompt-injected agent writes could put a `git` wrapper on the path, and the next step, which pushed the ledger, would run it with the push token in its arguments. A process left running would do as well, since it can read a later step's arguments and environment. The executor had the same weakness: `cap()` dropped `TOKEN` with `env -u`, but a child can read `/proc/$PPID/environ`. With `GITHUB_TOKEN` the reach was a push to `main`, which branch protection stops once it is enforced. With a personal token in `CONCORDIA_GATES_TOKEN`, it was a `v*` tag, and a tag pushed with a personal token starts the project's release workflow.

*Decision (owner, 9 Dec 2026): a job that holds a credential able to push never runs project code.* A step boundary is not a credential boundary; a job boundary is, because each job gets a fresh runner. Since v0.1.11 `concordia-resume.yml` has five jobs:

- `lead` has read-only contents and only the model key. It commits locally and hands its new commits to the next job as a git bundle (an artifact kept for a day).
- `push` gets the push token and runs no project code: git, gh and the pinned engine, on the commit the run was dispatched on. It fetches the bundle into a ref without checking it out, and `concordia ci check-push` must accept it:
  - the new commits fast-forward the branch;
  - they touch no protected path, except this item's `ledger.jsonl` and `state.json`. The list is read from the dispatched commit, so the workflows, the engine action, `approvers`, `.claude/` and the other items' ledgers are all out of reach;
  - the ledger only grows: earlier lines are unchanged, the hash chain holds, and no appended event is `gate.decided` or `action.executed`.
  
  Then `push` pushes that ref to the item branch and posts the pending packet, read from the ref with `git show`. An escalation's packet is `ESCALATION.md`; the old step looked for `gates/GATE-escalation.md`.
- `execute` performs the git and GitHub actions under the gates, as before, with git, gh and the engine only.
- `deploy` runs `deploy-staging`, `deploy-prod` and `rollback`, with no push credential. It is bound to the `production` environment when the run deploys to production, and otherwise to `staging`. The executor used to be bound to `staging` as a whole, which gave every action, a merge included, the staging environment's protection rules and none of production's.
- `record` gets the push token and runs no project code. It reads the deploy job's results as data, accepting only `<action>=ok|failed` for the actions `execute` handed over. It records a successful deploy as `action.executed`; a failed one gets a `note`, stays pending as it always has, and fails the run. Archiving the branch comes last, and only when every deploy succeeded.

A test reads the three workflows and fails if any job both holds a credential able to push (a secret other than the model key, or a `write` permission) and runs `claude -p` or a capability.

Residual risks, accepted by name:
- **The model key.** The lead's job needs `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN`, and code an agent writes can read it. The worst case is spend on that key, not the repository.
- **Agent code still reaches the item branch.** The push job pushes the run's code commits; that is the run's purpose. Code reaches `main` only through the merge gate and CI.
- **What `execute` and `record` check out.** Both check out the item branch, which holds code agents wrote. They read it as data and run nothing from it; their engine comes from the action at the same commit as the workflow itself.

`concordia-gates.yml` already ran no project code and is unchanged. Alternatives rejected:
- Hiding the token better within one job, by stripping the environment in `cap_run` or masking `GITHUB_PATH` and `GITHUB_ENV`. Code in the job can still find the runner's command files and read `/proc`.
- Limiting the push to `docs/concordia/work/<ID>/`, as the review proposed. A headless build commits code too, so that limit would stop the run's own work. The protected-path check keeps out what no agent writes, wherever it is.

Five assumptions about the host are listed in the engine README under *Host assumptions still to verify*, each a five-minute check: `SubagentStop` input carries `agent_type`, `agent_id` and `agent_transcript_path`; `claude -p --plugin-dir` loads the engine headlessly and its result carries usage; plugin agents ignore frontmatter `hooks`; transcript lines carry `message.usage` and `message.model`; an agent that lists `mcp__memory__*` tools still loads without the server. Two more were settled by the first live run (above): a judging role in auto mode delivers its report through `SubagentHandback`, not as text; and a skill's shell line runs before the prompt, with named arguments substituted and no `PreToolUse` hook, only when the skill's `allowed-tools` pre-approves the command.

### Ground rules for the build

- Implementation language for `bin/concordia` and hooks: Python 3 with PyYAML as the only dependency, one module with thin hook wrappers (decided in v0.1.0; Bash with `jq` was rejected because the ledger and matrix logic outgrew shell). The engine must run on a bare CI image after `pip install pyyaml`.
- Every hook is a pure function of its stdin JSON, the profile, `capabilities.yaml` and the ledger. Hooks are unit-tested by piping synthetic Claude Code hook input (the documented JSON shapes) and asserting on exit code and stdout JSON.
- Two fixture repos live in the engine's test suite: `fixtures/empty` and `fixtures/brownfield` (any small stack with a real test runner). Every CLI command and hook has at least one test against each.
- No file in the engine names a language, framework or path outside `docs/concordia/` and `.claude/`. A grep for common stack commands in the engine source is itself a test.
- Field names, event names, gate names and stage names in this document are the API. Do not rename.
- Where this document and the current Claude Code reference disagree on a frontmatter field, hook event or JSON shape, the reference wins; record the discrepancy in the PR.

### Deliverables and acceptance criteria

| Phase | Deliverables | Acceptance criteria (each a test or a scripted check) |
| --- | --- | --- |
| **0 · Engine skeleton** | Plugin manifest; `bin/concordia` with `ledger append/derive`, `cap run`, `profile get`, `doctor`; `repo-template/`; `/concordia:init`, `/concordia:doctor`; `engine.lock` | `init` on `fixtures/empty` is idempotent (second run: no diff) · `doctor` there reports allowed kinds `[inception]` and exits non-zero · `cap run test` on stub contract exits 1 with "not configured" · `ledger derive` reproduces `state.json` byte-for-byte from a fixture ledger · lock mismatch turns `doctor` red |
| **1 · Feature pipeline, terminal** | `lead`, `analyst`, `architect`, `security-architect`, `planner`, `test-engineer`, `implementer`, `verifier`, `code-reviewer`, `security-reviewer`, `docs-writer`, `release-manager`, `retro-analyst`; `profiles/feature.yaml`; templates for all artifacts and packets; hooks `gate-guard`, `path-guard`, `git-guard` (with the ledger-guard rules), `artifact-guard`, `test-guard`, `task-guard`, `cost-meter`; `concordia cost` with the dated price table; `/concordia:start`, `resume`, `gate`, `status` (tokens and estimated cost to date) | `gate-guard` denies `concordia:implementer` without an approved plan gate, allows with a matching packet hash, denies on hash mismatch · `ledger-guard` denies `gate.decided` from a Bash call; `/concordia:gate` records it · `path-guard` denies an implementer outside its track files and anyone on protected paths · `git-guard` denies push to the default branch, force push, `--no-verify`, `ci_only` capabilities; allows `git commit` · `artifact-guard` rejects a frame missing the AC table or with an unresolvable id; accepts the filled template · `test-guard` exits 2 with failures when `test-changed` is red · `concordia trace matrix` flags an AC with no task · `cost-meter` sums a fixture subagent transcript to known totals by model and token type, and records `tokens: unknown` with a warning on one it cannot parse · `concordia cost` re-prices history when the price table changes · only `lead` lists `Agent`; judging roles lack `Edit`/`Write`; combined agent descriptions stay under the startup warning threshold |
| **2 · Entry kinds** | `profiles/inception.yaml`, `profiles/discovery.yaml`; `scaffolder`, `design-reviewer`; baseline templates including security.md; baseline ledger and gate; walking-skeleton plan template; evidence-and-confidence format for inferred claims | On `fixtures/empty`: inception reaches a green `doctor` with a committed baseline and `v0.1.0` tag in a scripted dry run with stubbed agents · On `fixtures/brownfield`: discovery produces a module map whose every entry links to a file that exists, and a `capabilities.yaml` whose `required` commands all execute · `doctor` after baseline gate allows every kind |
| **3 · Remaining kinds** | `bugfix`, `refactor`, `spike`, `hotfix`, chore profiles; frame templates per kind; `characterization-tests`, `threat-model`, `adr` skills; decision gate; hotfix post-hoc item creation | Profile schema validates all eight profiles; every stage in every profile has a template · Bugfix design-gate condition evaluates correctly on three fixture frames (crosses modules, flagged module, trivial) · Hotfix completion creates a `BUG-n` item with the full profile |
| **4 · GitHub surface and headless** | Draft PR on `start`; packet as PR comment with `gate:<name>` label; `concordia-gates.yml` (review → ledger event → dispatch); `concordia-resume.yml` (`claude -p`, `dontAsk`); `action.requested` executor with gate checks; `CODEOWNERS`; environment protection for staging and production; `/concordia:upgrade` | A PR review body `/concordia:gate approve design` yields an event identical to the terminal one except `surface` and `ref` · In `dontAsk` mode the lead emits `action.requested` and cannot push · The executor refuses `merge` without an approved merge gate and green checks, refuses `deploy-prod` without an approved deploy gate · `upgrade` migrates a fixture repo from the previous engine version and rewrites the lock |
| **5 · Quality extras** | `rubric` prompt hook; computed evidence includes in packets; `budget-guard` and the budget gate; `/concordia:report` with cost by stage, agent, loop, tier and rejection; optional `memory` adapter (checkpoints at stage exits, feedback from verify and review, briefing skip-list for judging roles; active only when `doctor` finds the server); retro proposal routing (baseline / engine / conventions); optional agent-teams toggle for the review stage | Packet evidence blocks are regenerated from `bin/concordia` output and cannot be edited in place (hash check) · `report` renders a timeline from the ledger and attributes the cost of a rejected gate to the re-run it caused · `budget-guard` requests the budget gate on a fixture ledger one token over the profile budget and stays silent one token under it · With the `memory` server present, a verification failure appears as open feedback in the implementer's next briefing and the verifier's pass resolves it; with the server absent, the same fixture run produces identical ledger events · A proposal of each class lands in the right place |

### Decisions the scaffolding agent must not make alone

- Bash+jq versus Python for `bin/concordia` (decided in v0.1.0: Python 3 with PyYAML).
- GitHub App versus personal token for the workflows that append ledger events and dispatch resumes.
- The approver list source for PR-review gates (`CODEOWNERS`, a file in the baseline, or GitHub environment reviewers).
- Whether staging deploys require a user (environment reviewer) or run automatically on the merge gate.
- Default model tiers in `engine.yaml` and whether `fable` is available on your plan.

### Definition of done for the scaffold

- All phase acceptance criteria pass in the engine's CI on a clean runner.
- `fixtures/empty` goes through a full Inception dry run and `fixtures/brownfield` through a full Discovery dry run with stubbed agents, ending in green `doctor` and an approved baseline ledger.
- One real end-to-end run on a throwaway repo with live agents: inception, then one `feature`, one `bugfix`, one `spike`, with every gate exercised on both surfaces at least once.
- The engine's own `CLAUDE.md` describes the invariants in the Enforcement section so future changes to the engine are reviewed against them.

### Suggested opening prompt for the session

> Build the `concordia` Claude Code plugin specified in the attached document, phase by phase, one PR per phase. Treat the stage, gate, event and field names as a fixed API. Write tests before hooks and CLI commands, using synthetic hook input and the two fixture repos. Verify every frontmatter field and hook shape against the current Claude Code documentation before use and note any discrepancy. Stop and ask before deciding any item listed under "Decisions the scaffolding agent must not make alone".

## v0.2 — Aligning with the SDLC framework

v0.2 closes every gap between the v0.1 engine and the team's SDLC framework (its RACI matrix, its tasks per stage and its lessons-learned practices) with 36 work items in seven workstreams. The framework map below shows where every task in the framework lands; the coverage table does the same for the lessons-learned principles.

**What closing a gap means.** The framework includes work no agent should do: user research, user acceptance testing, on-call. A gap is closed when the task has one of three homes:

1. **An agent does it.**
2. **A named user role does it**, and the result is recorded in a templated artifact that the engine checks and a gate shows.
3. **A tool does it**, called through a capability, so the engine stays free of any particular stack.

Every task also gets its RACI owner and a row in some gate's evidence. Nothing in the framework is left silently absent.

**Working rules for each item.**

- Ids are stable; refer to them in commit messages and item frames.
- `concordia complete` (executing a profile's `on_complete` actions) is a prerequisite for B1, B2, B5 and C1. It landed in v0.1.2.
- Every item that adds a kind, stage, gate, condition or template extends `tests/dryrun_stubs.py`, so both dry runs stay green, and updates the framework map.
- New capabilities follow the existing contract: named in `capabilities.yaml`, fail closed when not configured, CI-only where they touch environments.
- Settle the open questions at the end of this section before building the items they affect.

### A · Roles and accountability (RACI)

Today one approver list can decide every gate. Workstream A gives each gate the accountable role your RACI matrix names, plus the roles it must consult or get a sign-off from. It also opens the agent roster to roles a single project needs.

| Id | Item | What to build | Done when | Needs |
| --- | --- | --- | --- | --- |
| A1 | Role registry | `baseline/roles.yaml` replaces `baseline/approvers`: every role in the RACI matrix (Product Manager, Product Owner, Business Analyst, UX Designer, UX Researcher, Engineering Manager, Tech Lead, Software Engineer, QA, Security, DevOps, Release Manager, SRE, Support, Data Analyst, Stakeholders) mapped to GitHub logins or teams. `init` seeds it; `upgrade` migrates an existing `approvers` file. | `doctor` is red when a gate's accountable role has nobody; the gates workflow reads roles from this file. | — |
| A2 | Accountable role per gate | Each gate in the profiles names `accountable`. Defaults: frame → Product Manager; design, baseline, decision → Tech Lead; plan, budget, merge → Engineering Manager; deploy → Release Manager; uat, pir → Product Manager. The packet header names the role and its people. Terminal decisions record the authenticated `gh` login (Q4). | A decision from someone outside the role is refused with the reason, on either surface. | A1 |
| A3 | Consulted roles and sign-offs | Gates may list `consulted` roles (they receive the packet; their comments appear in a new Consulted section) and `signoff` roles whose approval is required besides the accountable one: QA at merge, Security on flagged changes, SRE at deploy, UX Designer at design when `touches_ui`, DevOps when `touches_infra`. New ledger event `gate.signed`. | A gate with a missing sign-off cannot be decided; the evidence block lists sign-offs. | A1, A2 |
| A4 | Framework map | The map in this section, mirrored in the engine README, updated whenever a kind, stage or gate is added. | No task row of the framework is unmapped. | — |
| A5 | Project agents | A repository declares extra agents in `baseline/agents.yaml`, approved through the baseline gate. Each entry gives where the agent is defined (an add-on plugin, or the project's own agents folder); its class (builder, judge or writer), which decides its permissions from the existing rules; the stages it may join and under what condition; its output template; and its model tier. The gate guard enforces the list at runtime; the lead may start any agent subject to the guard (Q9); the hook matchers become catch-all, with the engine deciding whether a role is known. Rules no extension can break: add agents and checks, never remove a mandatory gate or role; a judge never writes code and a builder never approves; no agent decides a gate or holds production credentials; every new output has a template. | An undeclared agent is refused by the gate guard; a declared judge is refused a write; an extension that removes a mandatory role or gate fails `profile check`; both dry runs pass with one extra declared reviewer. | — |

### B · Lessons learned

v0.1 already fixes recurring lessons at the source. Workstream B adds the rest of the loop: owners and closure for every proposal, a register people can search, a review of past lessons at the start, and a review weeks after release.

| Id | Item | What to build | Done when | Needs |
| --- | --- | --- | --- | --- |
| B1 | Proposal owner and lifecycle | Every proposal, of every class, is a file under `docs/concordia/proposals/` with owner, status (proposed, accepted, applied, rejected, deferred), due date and where it was applied (commit or item). `concordia proposals` lists open ones; `status` counts them; `doctor` warns on overdue ones. The retro template gains "Open proposals from earlier items". | A retro cannot finish with an ownerless proposal; the next retro lists earlier open proposals. | `complete` |
| B2 | Lessons register | Generated `docs/concordia/lessons.md` and `lessons.json` from every retro, postmortem and post-implementation review: loops, rejections, what worked, proposals. Tags: stage, kind, module, proposal class, cause (requirements, design, estimation, testing, tooling, dependency or vendor, process). `concordia lessons --tag … --search …` searches it. | `complete` regenerates it; a search by tag or text returns the matching entries. | B1, `complete` |
| B3 | Review past lessons at the start | Frame and plan templates gain "Lessons consulted". `start` puts register entries that match the item's kind and modules into the analyst's brief. The frame rubric fails an empty section when matches exist. Inception imports the organisation-wide register through a `lessons-import` capability (Q7). | Frame evidence shows "lessons consulted: n of m relevant". | B2 |
| B4 | Retro as an after-action review | `80-learn.md` gains "Planned vs actual" (scope, size, cost, duration, criteria met), "What worked (keep)" and "Success metrics"; the last resolves the charter–retro inconsistency. Estimation accuracy feeds the register. | The template, the retro-analyst agent and `report` carry all three; the dry runs fill them. | — |
| B5 | Post-implementation review | Profile option `pir: {after: 4w}` makes `complete` schedule a review item, and a scheduled workflow opens it. New kind `review` with template `90-pir.md`: planned vs actual for scope, timeline, budget and goals; metric values from a `metrics` capability or entered with source and date; usability findings; support insights; lessons. New `pir` gate. | A completed feature with `pir` set yields the follow-up, and its packet shows how the metrics moved. | `complete`, G2 |
| B6 | Lessons report at closure | Tagging a charter horizon release, or closing the project, writes `docs/concordia/reports/<release>-lessons.md` from that release's register entries. Inception reads the latest report of related projects. | Tagging a horizon release produces the report. | B2 |
| B7 | Engine proposals reach the engine | A workflow files engine-class proposals as issues on the engine repository, deduplicated by content hash, and writes the issue URL back into the proposal. | Every engine proposal has an issue URL or a recorded reason why not. | B1 |

### C · Operations, incidents and runbooks

v0.1 stops at a health check five minutes after deploy. Workstream C gives operations a baseline document, makes incidents and postmortems first-class, and keeps runbooks current. On-call itself stays user; Concordia records it and learns from it.

| Id | Item | What to build | Done when | Needs |
| --- | --- | --- | --- | --- |
| C1 | Blameless postmortems | New kind `incident` for incidents not tied to a change in flight: its frame is the incident record, its retro is the postmortem, it has no build. A hotfix's follow-up bugfix item writes one too. Template `85-postmortem.md`: timeline (ledger plus user input), impact, detection, root cause, contributing factors, what helped, what got in the way, actions with owners, which go to the backlog. A blameless rubric checks that no person is named as a cause and every factor is a system or a process. | A hotfix follow-up cannot complete without a postmortem; its actions appear in the backlog with owners. | `complete`, B1 |
| C2 | Runbooks and playbooks | `docs/concordia/runbooks/` with a template (symptom, diagnosis, mitigation, rollback, escalation, last verified) and a `runbook` proposal class. Release requires a runbook update when a change adds an alert, a migration or a new failure mode; postmortem actions can target runbooks. | Deploy evidence links the rollback runbook; `doctor` lists runbooks past their verification period. | B1 |
| C3 | Operations baseline | `baseline/operations.md`: SLIs and SLOs, error-budget policy, alerts and dashboards (as paths to their config), incident severity scale, on-call reference, monitoring tool. Authored at inception, inferred at discovery. The design delta gains an "Operability" section (metrics, logs, alerts, SLO impact), required by a new `changes_runtime` condition (a new endpoint, job or dependency). | Design evidence shows Operability; `doctor` requires the file when production is defined. | — |
| C4 | Observability checks and post-deploy watch | Capabilities `observability-check` (alert rules and dashboards validate) and `slo-status`. Post-deploy watches service levels for a configured window instead of one health check; the rollback trigger is recorded. | Deploy and post-deploy evidence show SLO status. | C3 |
| C5 | Scheduled security patching | A scheduled workflow runs `audit` on `main`; advisories above the policy threshold create chore or bugfix items (hotfix when critical), with the Security role accountable. | A vulnerable dependency planted in a fixture creates exactly one item. | A1 |
| C6 | Green main branch | A red CI run on `main` creates a bugfix item, Engineering Manager accountable, unless one is already open. | A fixture with a failing `main` produces one item, not one per run. | — |
| C7 | Support intake and triage | `concordia intake` imports labelled GitHub issues (other trackers through a capability, Q2) into the backlog as candidates with source links. Support or the Product Owner records a triage that sets kind and severity; frames link their ticket. | An issue becomes a backlog row, and the item started from it references the issue. | G3 |

### D · Design and UX

v0.1 designs architecture, contracts and threats, but not the user experience or the infrastructure. Workstream D adds both as conditional design work, triggered by flags in the module map so items that don't touch them pay nothing.

| Id | Item | What to build | Done when | Needs |
| --- | --- | --- | --- | --- |
| D1 | Research and personas | `baseline/research.md` (personas, findings, jobs to be done), written by the UX Researcher from a template. Frames for user-facing features cite a persona. | Frame evidence shows the persona for user-facing items. | — |
| D2 | UX design step | A module-map flag `ui` sets a `touches_ui` condition. The design stage then requires `25-ux.md` (flows, wireframes or a prototype link, UI spec, accessibility criteria against a WCAG level set in the quality bar) and a UX Designer sign-off. An optional `ux-designer` agent drafts low-fidelity wireframes and states (Q3). | A UI-touching feature cannot pass the design gate without both. | A3, D1 |
| D3 | Infrastructure as code | A module-map flag `infra` sets a `touches_infra` condition. The design delta then requires an "Infrastructure" section (resources, environments, cost); the output of an `infra-plan` capability (a Terraform plan, for example) appears in merge evidence; DevOps signs off; a CI-only `provision` capability applies the change. | An infra-touching item shows the plan output and the sign-off. | A3 |

### E · Testing

v0.1 tests at unit, integration and end-to-end level, scans dependencies and secrets, and probes for surprises. Workstream E adds the testing your framework assigns to QA, Security and the Product Owner: security testing against a running system, load testing, user acceptance and exploratory sessions.

| Id | Item | What to build | Done when | Needs |
| --- | --- | --- | --- | --- |
| E1 | Security testing | Capabilities `sast` (required when flagged modules change) and `dast` (CI-only, against staging, before the deploy gate for flagged changes). Container scanning joins `audit` when the repo builds images. Pen tests are recorded as a user artifact at the frequency the quality bar sets. | The deploy gate for a flagged change refuses without a DAST result. | — |
| E2 | Performance and load testing | A `load` capability against staging. Non-functional requirements with throughput or latency targets add a load-test step before the deploy gate; the evidence compares results with the budgets. | A change with a latency target cannot reach deploy without a load result. | — |
| E3 | User acceptance testing | For user-facing items, a UAT step after the staging smoke and a `uat` gate (Product Manager accountable, Product Owner responsible). The packet carries a UAT script generated from the acceptance criteria, plus the staging URL. Defects found become bugfix items. | The deploy gate cannot be requested before UAT is approved. | A2 |
| E4 | Exploratory testing and release test plan | Optional template `55-exploratory.md` for a user exploratory session on user-facing items. When several items ship together (F2), a release test plan assembled from their test strategies. | Exploratory findings appear in the verify evidence. | F2 |
| E5 | Coverage before and after | Merge evidence also measures coverage at the merge base (cached) instead of reporting "before: unknown". | Both numbers render in the merge packet. | — |

### F · CI, release and communication

v0.1 releases one item at a time and tells nobody but the PR. Workstream F pins what is deployed to what was tested, allows releases that bundle items, and informs the people your RACI matrix marks as Informed.

| Id | Item | What to build | Done when | Needs |
| --- | --- | --- | --- | --- |
| F1 | Versioned artifacts | A CI-only `publish` capability after merge. The release file records artifact, version and digest; deploy uses the digest. | Deploy evidence shows the deployed digest is the one that passed the staging smoke. | — |
| F2 | Release planning | A "Target release" column in the backlog; `concordia roadmap` built from the charter horizon; an optional release mode that bundles several merged items into one version with one set of notes, one UAT and one go/no-go (Q1). | One set of release notes can cover several items. | — |
| F3 | Notifications | A `notify` capability (chat webhook or email) fires on gate requested, gate decided, released and incident, to the roles marked Informed for that stage (Q2). Each notification is recorded as `notification.sent` in the ledger. | Each of those events produces a notification entry. | A1 |
| F4 | Release notes and support readiness | Release notes in two versions, for users and for support, built from the items' changelog entries. For user-visible changes the docs-writer drafts support notes (knowledge-base article, known issues); Support is informed and may sign off before the deploy gate. | Deploy evidence shows support notes for user-visible items. | A3, F3 |

### G · Plan and feedback

v0.1 frames, plans and keeps a backlog, but holds no project-level risks and hears nothing from users after release. Workstream G adds the risk register, the feedback that drives reprioritisation, and optional cycles for teams that run sprints.

| Id | Item | What to build | Done when | Needs |
| --- | --- | --- | --- | --- |
| G1 | Risk register | `baseline/risks.md` (risk, likelihood, impact, owner, mitigation, status, source). Open risks from each design move into it at merge; frames list the open risks for the modules they touch; retros and postmortems update it. | Frame evidence lists the open risks for touched modules. | — |
| G2 | Feedback summary and analytics | A `metrics` capability reads KPIs from the analytics tool. A feedback-summary template per cycle or release covers support insights, user feedback, and metrics against targets, with the Product Manager accountable. | The post-implementation review and the summary show metric values with source and date. | — |
| G3 | Backlog reprioritisation | Each backlog review is a `backlog.reviewed` event on the baseline ledger (Product Owner responsible, Product Manager accountable). Every backlog row records its source: retro, postmortem, intake, feedback or post-implementation review. | `doctor` flags a reordering without a review event. | — |
| G4 | Cycles (optional) | Items can be grouped into cycles; `report --cycle` writes a cycle review listing merged items, gates, cost and lessons. | `report --cycle` produces the review. | F2 |
| G5 | Verified setup guide | Inception's definition of done includes a setup guide, and the verifier follows it from a fresh clone to a green suite. Discovery checks the existing one. | Inception's verify stage has that criterion, and the inception dry run exercises it. | — |

### Coverage of the lessons-learned principles

Every principle in the framework's lessons-learned notes is covered once v0.2 lands; four are already covered by v0.1.

| Principle | How Concordia covers it | Status |
| --- | --- | --- |
| Retrospectives, each change with an owner | A retro at the end of every item, more often than per sprint; every lesson a proposal with exact text, target, owner and status | v0.1 + B1, B4 |
| Post-implementation review weeks after release | Scheduled `review` item, `90-pir.md`, `pir` gate, real metric values | B5 |
| Blameless postmortems | `incident` kind and `85-postmortem.md` with a blameless rubric; the retro already traces every loop to a missing check, never to a person | C1 |
| After-action review: planned, happened, why, keep or change | Retro sections Planned vs actual, Loops and rejections, What worked, Proposals | B4 |
| Lessons register (PMBOK) | Generated `lessons.md`, tagged and searchable | B2 |
| Lessons log and report (PRINCE2) | The register plus a lessons report written when a horizon release is tagged | B2, B6 |
| New projects review past lessons | "Lessons consulted" in every frame and plan; inception imports the organisation-wide register | B3, B6 |
| Searchable repository tagged by topic | `concordia lessons --tag … --search …` | B2 |
| ADRs next to the code | ADR skill and template, supersede rather than edit, inferred ADRs at discovery | v0.1 |
| Runbooks and playbooks updated after incidents | `runbooks/` folder, `runbook` proposal class, release and postmortem triggers | C2 |
| Templates, checklists and definition of done updated | Engine and baseline proposals target rubrics, templates, skills, conventions and the quality bar | v0.1 + B7 |
| Every lesson a concrete action with an owner | Proposal lifecycle with owner, due date and closure | B1 |
| Recurring lessons fixed at the source | A missing check becomes a rubric line, checklist entry or test, never advice | v0.1 + B7 |
| Accountability per stage (RACI) | Role registry, accountable role per gate, sign-offs, notifications to Informed roles | A1–A3, F3 |

### Framework map (A4)

Each of the framework's 46 tasks has a home after v0.2: 14 are fully covered by v0.1, 7 are covered by v0.1 and strengthened by a v0.2 item, and 25 get their home from v0.2 items. "Who" follows the framework's Responsible role; the gate carries its Accountable role (A2).

| Stage | Framework task | Concordia stage and artifact | Who does it | Gate | Items |
| --- | --- | --- | --- | --- | --- |
| Plan | Define business goals and success metrics | Inception frame → `charter.md` (Vision, Success metrics) | analyst drafts; Product Manager | frame, baseline | v0.1 |
| Plan | Gather and analyse requirements | Frame, `10-frame.md` | analyst | frame | v0.1 |
| Plan | Write user stories and acceptance criteria | Frame criteria in Given/When/Then; `backlog.md` | analyst; Product Owner | frame | v0.1 |
| Plan | Estimate effort and plan releases | Plan size and budget; backlog target release; roadmap | planner; Engineering Manager | plan | F2, B4 |
| Plan | Review past lessons and assess risks | Lessons consulted in frame and plan; `risks.md` | analyst, planner; Product Manager | frame | B3, G1 |
| Design | User research and personas | `baseline/research.md` | UX Researcher | frame evidence | D1 |
| Design | Wireframes, prototypes and UI design | Design stage, `25-ux.md` | UX Designer; optional ux-designer agent | design (UX sign-off) | D2 |
| Design | System architecture and tech stack | `architecture.md`, ADRs | architect | design, baseline | v0.1 |
| Design | Data model and API contracts | Design delta: Contracts, Data changes | architect | design | v0.1 |
| Design | Threat modelling and security requirements | `security.md`, threat model in the design | security-architect | design | v0.1 |
| Design | Infrastructure and observability | Design delta: Infrastructure, Operability; `operations.md` | architect; DevOps, SRE | design, merge | D3, C3 |
| Develop | Repositories, branching, dev environments | Inception build; `conventions.md`; setup guide | scaffolder | merge | v0.1 + G5 |
| Develop | Plan sprints and run sprint reviews | Optional cycles and cycle review | lead; Product Owner | — | G4 |
| Develop | Implement features | Build, commits, `40-build.md` | implementer | merge | v0.1 |
| Develop | Write unit tests | Build, tests named by criterion | test-engineer | merge (trace matrix) | v0.1 |
| Develop | Review code through pull requests | Review, `60-review.md` | code-reviewer; Tech Lead | merge | v0.1 |
| Develop | Write technical documentation | Release docs step: README, API docs, ADRs | docs-writer | deploy | v0.1 |
| Test | Test strategy and test plan | Design Test strategy per item; release test plan | architect; QA | design, merge (QA sign-off) | E4, A3 |
| Test | Automate integration and end-to-end tests | Build; `e2e` capability | test-engineer | merge | v0.1 |
| Test | Manual and exploratory testing | Verifier probes; `55-exploratory.md` | verifier; QA | merge | v0.1 + E4 |
| Test | Security testing (SAST, DAST, pen test) | `audit`, `sast`, `dast` capabilities; pen-test record | security-reviewer; Security | merge, deploy | E1 |
| Test | Performance and load testing | `load` capability against staging | verifier; QA | deploy | E2 |
| Test | User acceptance testing | UAT step, UAT script from the criteria | Product Owner | uat | E3 |
| CI | Build and maintain the CI pipeline | `ci.yml` from the repo template; capabilities | DevOps | doctor | v0.1 |
| CI | Enforce quality gates | Capabilities, guards, merge evidence | engine | merge | v0.1 + E5 |
| CI | Scan dependencies and containers | `audit` in CI and on a schedule | Security | merge | E1, C5 |
| CI | Publish versioned build artifacts | `publish` capability; digest in `70-release.md` | CI | deploy | F1 |
| CI | Fix broken builds and failing tests | Red `main` creates a bugfix item | implementer; Engineering Manager | merge | C6 |
| CD / Release | Provision environments with infrastructure as code | `infra-plan` and `provision` capabilities | DevOps | merge, deploy | D3 |
| CD / Release | Plan the release and run go/no-go | `70-release.md`; deploy packet | release-manager; Release Manager | deploy | v0.1 + A2 |
| CD / Release | Deploy to staging and run smoke tests | Release steps `deploy-staging`, `smoke` | CI; verifier | deploy evidence | v0.1 |
| CD / Release | Roll out to production with a rollback plan | Production plan; rollback runbook; SLO watch | CI; SRE | deploy (SRE sign-off) | v0.1 + C2, C4 |
| CD / Release | Publish release notes and notify stakeholders | Release notes for users and support; `notify` | docs-writer; Product Owner | deploy | F3, F4 |
| CD / Release | Prepare support teams | Support notes, knowledge-base draft | docs-writer; Support | deploy | F4 |
| Operate | Monitoring, alerting and dashboards | `operations.md`; alert and dashboard config; `observability-check` | architect; SRE | design, deploy | C3, C4 |
| Operate | On-call and incident response | `incident` kind, incident record | SRE | — | C1 |
| Operate | Blameless postmortems | `85-postmortem.md` | retro-analyst drafts; SRE | — | C1 |
| Operate | Customer support and ticket triage | `concordia intake`; triage record | Support; Product Owner | — | C7 |
| Operate | Monitor security and apply patches | Scheduled `audit` creates items | Security | merge | C5 |
| Operate | Fix bugs and maintain the system | `bugfix` and `hotfix` kinds | implementer; Engineering Manager | merge, deploy | v0.1 |
| Feedback | Collect user feedback and support insights | Feedback summary; intake | Support; Product Manager | — | G2, C7 |
| Feedback | Review analytics against success metrics | `metrics` capability; `90-pir.md` | Data Analyst | pir | B5, G2 |
| Feedback | Usability research on shipped features | Usability findings in `90-pir.md` | UX Researcher | pir | B5 |
| Feedback | Project retrospective and lessons register | `80-learn.md`; `lessons.md` | retro-analyst; Engineering Manager | — | v0.1 + B2, B4 |
| Feedback | Update templates, checklists and runbooks | Proposals of every class; runbooks | retro-analyst; owners | baseline | v0.1 + B1, B7, C2 |
| Feedback | Reprioritise the backlog | Backlog review, `backlog.reviewed` | Product Owner | — | G3 |

### Suggested order of work

Five phases; each respects the Needs column, so no item waits on a later phase. A4 is documentation and is kept current throughout.

1. **Foundation:** `concordia complete`, A1, A2, B1, B4. Roles, owned proposals and the after-action retro are what every later item writes into.
2. **Lessons loop:** B2, B3, B6, B7, G1, G2, B5. The register first, then its readers; G2's `metrics` capability comes before the post-implementation review that uses it.
3. **Operations:** C3, C4, C1, C2, C5, C6. The operations baseline first, because the checks, postmortems and runbooks refer to it.
4. **Testing and release:** A3, A5, E1, E2, E3, E5, F1, F3, F4, D3. Sign-offs first, because UAT, DAST, support readiness and infrastructure review all end in one.
5. **Product and UX:** D1, D2, G3, C7, F2, E4, G4, G5. G3 comes before intake, and F2 before the release test plan and cycles.

### Open questions

Nine decisions shape the items named in the last column. Each has a recommended default so work can start; record the final answer here and as an ADR in the engine repository.

| Id | Question | Options | Recommended default | Affects |
| --- | --- | --- | --- | --- |
| Q1 | Release per item, or bundle several items into one release? | Per item only · per item by default with bundled releases as an option · always bundled | Per item by default; bundled releases opt-in per repository | F2, E4, G4 |
| Q2 | Where does intake come from, and where do notifications go? | GitHub Issues and a generic webhook · Jira or Linear through a capability · email | GitHub Issues, and a generic JSON webhook that Slack and Teams accept; other trackers through the capability contract | C7, F3 |
| Q3 | Should a `ux-designer` agent draft wireframes, or does UX stay entirely user? | No agent · optional agent for low-fidelity drafts | Optional agent, off by default; the UX Designer's sign-off is always required when `touches_ui` | D2 |
| Q4 | Does a decision typed in the terminal count for a role-restricted gate? | Accept the asserted identity · require the GitHub surface · verify the authenticated `gh` login | Verify the `gh` login and accept the decision only if that login holds the role; otherwise point to the PR | A2, A3 |
| Q5 | Which kinds get a post-implementation review, and after how long? | Features only · features and refactors with metric targets · set per item | Features by default, after four weeks; overridable at the frame gate | B5 |
| Q6 | Are sign-offs blocking or advisory? | All blocking · blocking only where the framework gives that role R or A for the activity · all advisory | Blocking for QA at merge, Security on flagged changes, SRE at deploy, UX when `touches_ui`, DevOps when `touches_infra`; advisory elsewhere | A3 |
| Q7 | Where does the organisation-wide lessons register live? | A dedicated git repository · the agent-memory server · both | A `concordia-lessons` repository as the source of truth, reviewable and usable offline; the memory server indexes it for search | B3, B6 |
| Q8 | Are alerts and dashboards kept as code inside each repository? | As code, reviewed in items · references to an external tool only | As code where the repository already keeps them; otherwise references plus the `observability-check` capability | C3, C4 |
| Q9 | Does the lead keep its fixed allowlist of agents it may start? | Keep it, so project agents need an engine release · open it and rely on the gate guard alone · ship a second lead without the allowlist, used only where project agents are declared | A second lead (`lead-open`) for repositories that declare project agents; every other repository keeps the restricted lead and both layers of protection. The gate guard fails closed in both. | A5 |

## Open decisions, risks and sources

**Choices I made that you may want to flip**

- *Plugin at user scope rather than files in each repo.* Gains portability and one upgrade path; costs the per-agent frontmatter hooks (moved to plugin hooks) and a dependency on the plugin being installed wherever the pipeline runs, including CI.
- *Ledger in the repo rather than an external store.* Gains auditability in git and zero infrastructure; costs merge conflicts if two sessions touch one item (mitigated: one branch per item, append-only lines).
- *Draft PR from the first commit.* Gains one place for packets on both surfaces; costs PR noise for spikes that never merge (mitigated: spikes close their PR at the decision gate).
- *Readiness as a hard precondition.* Gains fail-closed safety; costs friction on messy brownfield repos, where the first days are remediation chores rather than features. That friction is the point, but it is real.
- *Seven gates.* More than v1's five. Bugfix and spike profiles keep the count per item at two or three; only features and refactors see five.

**Risks**

- Agent teams, `isolation: worktree` semantics, hook events such as `TaskCompleted`, and plugin precedence rules are moving targets in Claude Code. The engine lock and the "reference wins" build rule contain this, but expect the first upgrade to touch hooks.
- Headless gates depend on GitHub workflow permissions being set correctly once; a misconfigured token is the likeliest way for the dual surface to silently stop working. `doctor` should test it by dispatching a no-op.
- Discovery's inferred architecture can be confidently wrong. The confidence field and the baseline gate exist for this; do not skip reading the low-confidence list on a repo you know well.
- Token cost is dominated by judgment-tier stages and by loops. The retro's loop statistics are the lever; a plan that loops twice should change the planner's memory, not your budget.

**Planned for the next version:** a browser MCP server for the verifier's UI checks; an OpenTelemetry backend for cross-repo cost dashboards and the `doctor` comparison; a dashboard that reads the ledgers of every repo the engine serves (items by stage, gates waiting on you, cost burn, loop hot-spots) and approves gates by writing the same `gate.decided` event, a third surface that the ledger design makes additive. After those: issue-tracker sync for the backlog and multi-approver quorum rules. None of these changes the layering.

## Sources

- [Create custom subagents](https://code.claude.com/docs/en/sub-agents.md): frontmatter fields, `Agent(…)` restriction, `isolation: worktree`, `memory`, nesting and concurrency limits, plugin-agent exceptions
- [Hooks reference](https://code.claude.com/docs/en/hooks.md): event list, matchers including agent type, `hookSpecificOutput`, exit codes, `prompt` and `agent` hook types, `onFailure`
- [Skills](https://code.claude.com/docs/en/skills): `disable-model-invocation`, `allowed-tools`, arguments, `context: fork`, precedence over legacy commands
- [Permission modes and rules](https://code.claude.com/docs/en/permission-modes.md): `allow` / `ask` / `deny`, `dontAsk` for CI, protected paths, deny rules in every mode
- [Agent teams](https://code.claude.com/docs/en/agent-teams): enabling, teammates from subagent definitions, `TeammateIdle` / `TaskCompleted`, not available in `-p` mode
- [Worktrees](https://code.claude.com/docs/en/worktrees.md): `--worktree`, subagent isolation, cleanup
- [Monitoring usage](https://code.claude.com/docs/en/monitoring-usage): OpenTelemetry metrics `claude_code.token.usage` and `claude_code.cost.usage`, their attributes, cost figures as approximations
