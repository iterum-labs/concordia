<!-- concordia: kind=frame-chore schema=1 -->
<!--
WHO FILLS THIS: analyst (cheap tier). WHO READS IT: the owner at the frame gate (this packet also covers the
plan); the scaffolder, who builds it; the verifier, who checks the doctor line or the CI run.

THE ONE RULE: a chore changes no product behaviour. If any AC is about what users see, this is a feature or a
bugfix. The path-guard enforces that touched paths stay outside capabilities.paths.source.

CHECKS: all ## headings; at least one AC; paths listed are outside source paths.
-->
# {{ID}} · Chore frame

## Change
<!-- One paragraph: what in the harness, tooling, CI or configuration changes, and the state afterwards. -->

## Why
<!-- The doctor line, retro proposal, convention or incident that asks for it. Link the evidence. -->
| Source | Reference |
| --- | --- |
| doctor line / proposal P-n / incident | |

## Acceptance criteria
<!--
Checks, not behaviours: a doctor line green, a CI job present and green, a command's exit code, a measured number.
GOOD: AC-1 | the repository at HEAD | `concordia doctor` runs | the line "audit is not a no-op" is green
GOOD: AC-2 | a planted fake secret in a scratch file | `concordia cap run audit` runs | exit 1 naming the file
-->
| Id | Given | When | Then |
| --- | --- | --- | --- |
| AC-1 | | `concordia doctor` runs | line "…" is green |

## Paths touched
<!-- Must stay outside capabilities.paths.source; list them so the plan's file set is exact. -->
- 

## Risk to the suite or CI
<!-- What could break for every other item while this lands (a changed lint rule, a new required check) and how it is verified before merge. -->

## Open questions
| Id | Question | Recommended answer | Status |
| --- | --- | --- | --- |
