<!-- concordia: kind=quality-bar schema=1 -->
<!--
WHO FILLS THIS: the architect at inception (targets); discovery measures the current state and proposes the
target next to it. WHO READS IT: the verifier (Definition of done, performance budgets); both reviewers (the
severity scale is the only scale); the release-manager (security policy); budget-guard (token budgets);
the lead (loop budgets); the analyst (bug severity → bugfix vs hotfix).

THE ONE RULE: every threshold here is enforced by something the engine can run, or it is a wish. The Measured-by
column names the capability; a row with no measurer is a backlog item, not a rule.

CHECKS: all ## headings; Coverage policy, Review severity, Loop budgets and Token budgets tables non-empty;
budget-guard refuses to run with an empty Token budgets table.
-->
# Quality bar

<!-- Canonical. Read by the verifier, both reviewers, release-manager and budget-guard. -->

## Definition of done
<!-- The list the merge gate checks; each line maps to a row in the merge evidence block. Add lines only with a corresponding evidence row (propose both in the retro). -->
- [ ] Every acceptance criterion has a passing automated test that names its id, and a verifier pass.
- [ ] `test`, `lint`, `typecheck` (if present), `audit` green locally and in CI.
- [ ] Coverage on changed files ≥ {{n}} % and not lower than before.
- [ ] No open finding above minor; every minor has an issue id or a one-line waiver in the merge packet.
- [ ] Docs and changelog updated; migration and rollback written when data or config changed.
- [ ] `40-build.md` lists every deviation from the approved plan with a reason.
- [ ] Baseline proposals from this item are filed, not applied.

## Coverage policy
<!-- Changed-files threshold is the one that blocks; the whole-repo floor is reported and raised by retro proposals as it rises. Discovery writes the measured current value and proposes the threshold. -->
| Scope | Threshold | Measured by |
| --- | --- | --- |
| Changed files | n % | capabilities.coverage |
| Whole repo (floor, raised by retro) | n % | |

## Review severity scale
<!-- Reviewers grade against these definitions, not against feeling. Change the definitions by proposal; never argue severity in a review. -->
| Severity | Definition | Blocks merge |
| --- | --- | --- |
| blocker | Correctness or data-loss risk, security high/critical, undeclared departure from design | yes |
| major | Defect that will reach users or maintainers soon | yes |
| minor | Should fix; may ship with an issue | no |
| nit | Style within conventions | no |

## Bug severity
<!--
The analyst applies this when framing a bug; S1 selects the hotfix profile. Rules are about user impact and
reach, not about how hard the fix is.
GOOD: S1 | Data loss, security exposure, or all users of a core job blocked, with no workaround | hotfix profile
-->
| Level | Rule | Response |
| --- | --- | --- |
| S1 | | hotfix profile |
| S2 | | bugfix, next release |
| S3 | | |
| S4 | | |

## Security policy
<!-- Thresholds the security-reviewer dispositions against; the audit capability must implement the first two or doctor reports it as a no-op. -->
| Rule | Threshold |
| --- | --- |
| Dependency advisories | block at high and above |
| Secrets in repo | block always |
| Flagged modules | security-architect on design, security-reviewer always |

## Performance budgets
<!-- One row per user-facing surface with a number and the command that measures it; the verifier checks refactors against these. No row means "not measured", and the retro will ask. -->
| Surface | Metric | Budget | Measured by |
| --- | --- | --- | --- |

## Loop budgets
<!-- Ceilings per kind; a loop past the ceiling raises the budget gate instead of re-running. Profiles may tighten, never loosen. -->
| Kind | verify → build | review → build |
| --- | --- | --- |
| feature | 3 | 2 |
| bugfix | 3 | 2 |
| refactor | 2 | 2 |
| spike | 1 | — |
| hotfix | 1 | 1 |

## Token budgets
<!-- Defaults per kind and size; profiles may tighten. budget-guard reads these and raises the budget gate at the ceiling. Start from engine.yaml budget_defaults, then let three retros calibrate. -->
| Kind | Size | Per stage (tokens) | Per item (tokens) |
| --- | --- | --- | --- |
| feature | S / M / L | | |
| bugfix | S / M / L | | |
| refactor | S / M / L | | |
| spike | — | | |

## Change log
| Date | Proposal | Change |
| --- | --- | --- |
