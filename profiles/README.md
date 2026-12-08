# Profiles — the contract between the lead and the guards

A profile is the single description of how one kind of work moves through the engine. The lead reads it to
decide what to do next; `gate-guard`, `artifact-guard`, `budget-guard` and `bin/concordia` read the same file
to decide what is allowed. Nothing about sequence, gates, conditions, loops, tiers or templates lives
anywhere else, so adding a kind of work is adding a file here and its templates — no prompt and no hook changes.

Eight profiles ship: `feature`, `bugfix`, `refactor`, `spike`, `hotfix`, `chore`, `inception`, `discovery`.
`chore` is the vehicle for harness and tooling work that changes no product behaviour; Discovery's
remediation backlog is made of chores, and a retro's engine-side proposals usually become one.

## Schema (version 1)

```yaml
schema: 1
kind: feature                 # file name == kind
prefix: FEAT                  # item ids are <prefix>-<n>
branch: "feature/{id}"        # builders work in worktrees of their own, on branches Claude Code names; the lead merges them here
summary: one line shown by /concordia:status

size:                         # how the item's size is computed; the owner may override at the frame gate
  default: auto               # auto | S | M | L
  compute:                    # first rule that matches wins; else S
    L: { any: [...] }
    M: { any: [...] }
  overrides:                  # per-size behaviour changes; only ever tighten or merge, never remove a mandatory gate
    S: { merge_gates: [[design, plan]] }      # one packet decides both; recorded as two gate.decided events
    L: { stage_review: { design: [design-reviewer] } }

stages:                       # ordered; the lead may not skip or reorder
  - name: frame               # one of: frame design plan build verify review release learn
    agents:                   # run in list order unless mode: parallel
      - role: analyst
      - role: security-architect
        when: { any: [touches_flagged] }      # conditional agent
    mode: sequential          # sequential | parallel | per_track (build only)
    tier: judgment            # judgment | execution | cheap; a plan task may override with tier: judgment
    template: 10-frame-feature.md
    output: 10-frame.md       # a list is allowed
    checks: [artifact-schema, rubric]   # SubagentStop guards; test-guard and task-guard are implied for build
    isolation: worktree       # build only
    loop_to: build            # verify/review: where a failure sends the item; budget key is <stage>_to_<loop_to>
    gate: design              # name from `gates`, requested after the stage exits; may carry its own `when`
    steps: [...]              # release only: deterministic sub-steps (see feature.yaml)

gates:                        # every gate the profile can request; absence means the kind never has it
  frame:    { packet: frame,  evidence: frame }
  design:   { packet: design, evidence: design, when: always }
  budget:   { packet: budget, evidence: budget, when: engine }   # requested by budget-guard, never by the lead
  baseline: { packet: baseline, evidence: baseline, when: { any: [proposals_exist] }, after: review }

loops:                        # maximum re-entries before escalation
  verify_to_build: 3
  review_to_build: 2
  gate_reject: 2              # rejections of the same gate before escalation

budget:
  source: quality-bar         # tokens per stage and per item come from baseline/quality-bar.md for this kind and size
  tighten: {}                 # optional explicit caps; a profile may lower a budget, never raise it

on_complete: []               # run by `concordia complete` after the last stage: promote_frame_to_charter, seed_memories,
                              # create_item, create_items_from_backlog, merge_adr_to_baseline, close_pr, archive_branch, tag
```

## Conditions

Conditions are boolean names computed by `concordia profile eval <ID>` from the artifacts and the repo, combined
with `any`, `all`, `not` (nestable). No expression language, no strings to parse.

| Name | True when | Source |
| --- | --- | --- |
| `always` | — | — |
| `engine` | only the engine may request this gate | — |
| `touches_flagged` | modules touched ∩ flagged modules ≠ ∅ | frame size inputs, design *Modules touched*, `capabilities.modules[].flagged` |
| `crosses_modules` | more than one module touched | same |
| `data_change` | design *Data changes* has a row, or frame size input says yes | design / frame |
| `contract_change` | design *Contracts* has a changed row | design |
| `severity_s1` | bugfix frame severity is S1 | frame |
| `size_S` / `size_M` / `size_L` | computed or overridden size | plan, gate note |
| `tracks_gt_1` | plan has more than one track | plan |
| `proposals_exist` | `docs/concordia/proposals/` has a file from this item | repo |
| `production_defined` | `capabilities.environments.production` set | capabilities |
| `staging_defined` | `capabilities.environments.staging` set | capabilities |
| `memory_server` | doctor detected the memory MCP server | readiness |
| `doctor_green` | last readiness run green at this tree hash | readiness |
| `harness_green` | last readiness run at this tree hash has no red line other than "Baseline gate recorded" — what inception and discovery can achieve before their own baseline gate | readiness |
| `verify_pass` | last `50-verify.md` verdict is pass | verify |
| `review_clean` | no blocker or major open in `60-review.md` | review |
| `staging_smoke_pass` | staging smoke recorded pass in this item | verify / release |

## Rules the validator enforces (`concordia profile check`)

1. `stages[].name` are from the fixed vocabulary and appear at most once, in the canonical order
   `frame design plan build verify review release learn` (any subset).
2. Every `template` exists under `templates/`; every `output` has a schema.
3. Every `agents[].role` exists under `agents/`; `security-architect`, `verifier`, `code-reviewer`,
   `security-reviewer`, `design-reviewer` never appear in a `build` stage; `implementer` and `scaffolder` never
   appear outside `build`.
4. Every `gate` referenced by a stage is defined in `gates`; `merge` requires `verify_pass` and `review_clean` — a profile may
   drop `review_clean` only with `review_post_hoc: true` **and** an `on_complete` `create_item` that performs the review
   afterwards (hotfix); `deploy` requires `staging_smoke_pass` and `production_defined`.
5. `loop_to` points to an earlier stage; the matching `loops` key exists.
6. `size.overrides` may merge or add gates and reviews; it may not remove a gate present in `gates` with `when: always`.
7. `budget.tighten` values are ≤ the quality bar's values for the kind and size.
8. The `budget` gate is present in every profile with `when: engine`.

## How the guards use a profile

- `gate-guard` (PreToolUse Agent): the requested `subagent_type` must be an agent of the **current** stage;
  the stage's preceding gate (if any) must have a `gate.decided` quoting the current packet hash; build stages
  additionally require `doctor_green`.
- `artifact-guard` (SubagentStop): the stage's `output` files exist and pass their schema; `rubric` runs when listed.
- `budget-guard` (PreToolUse Agent): spend to date + expected cost of the stage ≤ budget, else requests `budget`.
- `bin/concordia profile eval` evaluates `when` clauses for conditional agents, reviews and gates.
