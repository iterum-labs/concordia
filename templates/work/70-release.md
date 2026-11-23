<!-- concordia: kind=release schema=1 -->
<!--
WHO FILLS THIS: release-manager, step by step as the release stage's steps run (docs → version → push → pr →
merge → deploy-staging → smoke → [deploy gate] → deploy-prod → post-deploy). WHO READS IT: the owner at the
deploy gate (Staging and Production plan are the Evidence block); the on-call person at 2 a.m. (Migration and
rollback must be followable without context); the retro-analyst (actions table = what really happened).

THE ONE RULE: every step is recorded before the next starts, and nothing reaches production without the
staging smoke in THIS file. Pushes, merges and deploys are ask prompts or action.requested events; the agent
never holds the credential.

CHECKS: all ## headings; Actions table rows pair requested/executed; the deploy gate's staging_smoke_pass fact
reads the Staging section.
-->
# {{ID}} · Release

## Version
<!-- The rule from conventions.md applied: breaking contract → major; new behaviour → minor; fix only → patch. Write the reasoning so the next release-manager can follow it. -->
| Previous | New | Rule (conventions.md) | Why this bump |
| --- | --- | --- | --- |
| | | | |

## Changelog entry
<!-- Copied verbatim from CHANGELOG.md under the new version. One line per user-visible change, referencing the item id. -->

## Migration and rollback
<!--
Preconditions, the command, how to verify, how to roll back, how long at the design's stated volume. Expand →
deploy → migrate → contract: a migration the running version cannot tolerate is a design defect; stop and report.
-->
| Step | Command or action | Reversible by | Verified in |
| --- | --- | --- | --- |
| | | | staging / not yet |

## Pull request
- **URL:** · **Labels:** gate:merge · **Required checks:** green / pending · **Review:** 

## Actions
<!-- One row per action.requested, completed with its action.executed (run id and result). A row without an executed half is pending; a failed result is an escalation, never a retry. -->
| Action | Requested at | Surface | Executed at | Run id | Result |
| --- | --- | --- | --- | --- | --- |
| push | | terminal / github | | | |
| merge | | | | | |
| deploy-staging | | | | | |
| deploy-prod | | | | | |

## Staging
<!-- Filled from the verifier's smoke run: URL, health, result and time. The deploy gate cannot be requested without it. -->
- **URL:** · **Health:** · **Smoke:** pass / fail (link to `50-verify.md` staging section) · **Verified at:** 

## Production plan
<!-- Written BEFORE deploy-prod is requested. The rollback trigger is a measurable condition (health check failing for 5 min, error rate > x%), not a feeling. -->
| Item | Value |
| --- | --- |
| Window | |
| Health check | |
| Rollback trigger | |
| Rollback command | `concordia cap run rollback` (CI only) |
| On call | from charter |

## Post-deploy
<!-- Health at +5 min and production smoke, recorded with time; a rollback opens a hotfix item and is recorded here. -->
- **Health at +5 min:** · **Smoke on production:** · **Rollback executed:** no / yes (hotfix item id)
