<!-- concordia: kind=frame-bugfix schema=1 -->
<!--
WHO FILLS THIS: analyst, after reproducing. WHO READS IT: the owner at the frame gate (this packet also carries
the fix plan: there is no separate plan gate for a bugfix); test-engineer, who turns Reproduction into T-1, the
failing regression test; the lead, who reads the Design gate condition table to decide whether a design stage runs.

THE ONE RULE: reproduce before you write. A frame that says "could not reproduce" is honest and useful; a frame
that invents steps poisons every later stage.

CHECKS: all ## headings; at least one AC with Given/When/Then; Severity row filled with the rule it applies;
Suspected modules named with evidence; Design gate condition table computed; no placeholders.
-->
# {{ID}} · Reproduction

## Symptom
<!-- What the user sees, in their words, one paragraph. Keep the reporter's wording; quote the ticket if there is one. -->

## Reproduction
<!--
Numbered steps a stranger can follow in under five minutes, each with the expected and the actual observation.
GOOD: 3 | open the link 16 min after issue | 410 link.expired | 500 with HTML stack trace
Record the environment precisely enough to reproduce: version/sha, platform, data state, feature flags, clock.
If intermittent, give the rate ("3 of 10 runs") and what differed between runs.
-->
| Step | Action | Expected | Actual |
| --- | --- | --- | --- |
| 1 | | | |

**Environment:** <!-- version/sha, platform, data state, feature flags, time zone -->
**Reproducible:** always / intermittent (n of m) / not yet reproduced

## Severity
<!--
From the Bug severity table in quality-bar.md; name the rule, not the reporter's tone.
S1 = hotfix profile; a bugfix frame at S1 should say why it is not a hotfix (e.g. workaround exists).
-->
| Level | Rule from quality-bar.md | Justification |
| --- | --- | --- |
| S1–S4 | | |

## Blast radius
<!-- Who is affected, how many (number or share), since when (first bad version or commit if bisected). -->

## Suspected modules
<!--
From the module map; evidence is a file:line, a log line or a bisect, never a hunch. The Flagged column comes
from capabilities.yaml and feeds the design gate condition. Two or more modules → the fix crosses a boundary.
-->
| Module | Evidence | Flagged? |
| --- | --- | --- |
| | | |

## Acceptance criteria
<!--
AC-1 is always the reproduction, inverted. Then add the adjacent behaviours the fix must not break: the valid
case next to the failing one, the boundary on the other side, the second user.
GOOD: AC-2 | a link issued 14 minutes ago | the user opens it | 200 and a session is created (the fix must not
      make valid links expire early)
-->
| Id | Given | When | Then |
| --- | --- | --- | --- |
| AC-1 | the environment above | the reproduction steps are followed | the expected result occurs |

## Design gate condition
<!--
Computed from the tables above: design stage required = crosses more than one module OR touches a flagged module
OR needs a data/schema change OR severity S1. Fill every row; the profile evaluates the same facts.
-->
| Check | Value |
| --- | --- |
| Crosses more than one module | yes / no |
| Touches a flagged module | yes / no |
| Needs a data or schema change | yes / no |
| Severity S1 | yes / no |
| **Design stage required** | yes / no |

## Open questions
<!-- Each with a recommended answer in bold; silence takes the recommendation. -->
| Id | Question | Recommended answer | Status |
| --- | --- | --- | --- |

## Since the last gate
<!-- "First request." or the owner's note verbatim with a line per clause on what changed. -->
