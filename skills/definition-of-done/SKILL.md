---
name: definition-of-done
description: The engine's definition of done as a set of checks, each with the evidence source that proves it and the role that owns it, so "done" is computed rather than claimed. Injected into lead, verifier and release-manager; loads when deciding whether a stage, item or release is complete.
when_to_use: is this done, merge readiness, deploy readiness, stage exit, definition of done, DoD
user-invocable: false
---
# Definition of done

"Done" is a property proven by evidence, not a word in a message. Each line below says what must be true, where the proof is, and who produces it. The quality bar in the repo (`baseline/quality-bar.md`) sets the numbers; this skill sets the method.

## Stage exits
| Stage | Done when | Evidence |
| --- | --- | --- |
| frame | Artifact passes schema; every AC is Given/When/Then with a nameable failing input; size inputs filled; open questions carry recommendations | `concordia artifact check`; frame packet evidence block |
| design | Coverage table has no gap; every ADR has an alternative and a harder consequence; flag line set; contracts and data tables present | artifact check; design evidence block |
| plan | Every AC has a task; every task has one test and files; track file sets disjoint; order keeps the suite green | artifact check; `concordia trace matrix` |
| build | Every task committed with its test seen red then green; `test`, `lint`, `typecheck` green at hand-over; `40-build.md` complete; no file outside track sets | `test-guard`; `git diff --stat`; build log |
| verify | Every criterion has a row with steps, inputs, observed, evidence; no `blocked` without a reason; suite and quality rows filled | `50-verify.md`; evidence files |
| review | No blocker or major open; every finding has a fix; re-check log current; verdict counts match | `60-review.md` |
| release | Version rule applied; changelog moved; staging smoke recorded before prod; actions table complete; rollback written before deploy | `70-release.md`; ledger actions |
| learn | Every loop attributed to a stage and a check; proposals have evidence ids and target files | `80-learn.md` |

## Item done (merge gate)
- [ ] Every acceptance criterion has a passing automated test that names its id **and** a verifier `pass` row. *Evidence:* trace matrix; `50-verify.md`.
- [ ] `test`, `lint`, `typecheck` (if present), `audit` green locally and in CI on the merge candidate. *Evidence:* CI run id in the packet.
- [ ] Coverage on changed files at or above the threshold and not below the base. *Evidence:* coverage delta in the packet.
- [ ] No finding above minor open; each minor has an issue id or a one-line waiver in the packet. *Evidence:* `60-review.md` status column.
- [ ] Every deviation from the plan is listed in `40-build.md` with a reason, and the reviewer judged it. *Evidence:* Conformance section.
- [ ] Docs updated for every user-visible AC; changelog entry under *Unreleased*. *Evidence:* docs-writer's files in the diff.
- [ ] Migration and rollback written when data or config changed. *Evidence:* design data table ↔ `70-release.md`.
- [ ] Baseline proposals filed, not applied. *Evidence:* `docs/concordia/proposals/`.

## Release done (deploy gate)
- [ ] Merge gate approved and quoted; checks green on `main`.
- [ ] Staging deployed; health and smoke recorded with time and URL.
- [ ] Production window, health check, rollback trigger and command, on-call named.
- [ ] Post-deploy: health at +5 minutes and production smoke recorded.

## How to evaluate a line
1. Find the evidence source named; do not accept the agent's statement in its place.
2. If the evidence is missing, the line is **not done**, whatever the message says.
3. If the evidence contradicts the claim, that is an escalation, not a judgement call.
4. Record the evaluation in the packet's self-check line as `[x]`, `[ ]`, or `n/a (reason)`.

## Common false "done"s
- "All tests pass" without a CI run id or a local command output path.
- A verifier table with `pass` and no steps.
- Coverage measured on the whole repo instead of changed files, hiding a drop.
- A minor finding "to be fixed later" with no issue id.
- A release with staging smoke "done earlier" but not in this item's file.

## Calibration
The checklist should take minutes to evaluate when the artifacts are complete; if it takes an hour, the artifacts are incomplete and that is the finding.
