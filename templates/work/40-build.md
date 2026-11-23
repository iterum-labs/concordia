<!-- concordia: kind=build schema=1 -->
<!--
WHO FILLS THIS: test-engineer, implementer, scaffolder — appending, one section per task, as they go. WHO READS
IT: the code-reviewer (reads "Test changes for review" and "Deviations" FIRST; everything else here is a claim to
check against the diff); the retro-analyst (deviations and blocks are calibration data). The verifier never reads
this file; its independence depends on that.

THE ONE RULE: record facts, not reassurance. The failing test's actual output line, the commit shas, the files,
and every deviation with its reason. "Works" is not an entry.

CHECKS: all ## headings; the test-guard runs test-changed and lint before a builder may stop; Suite status filled.
-->
# {{ID}} · Build log

## Task log
<!--
One ### block per task in the order built. Keep the failing-test line verbatim: it is the proof the test could fail.
GOOD:
### T-4 · Reject expired links
- Track 1 · implementer · worktree .claude/worktrees/feat-12-t1
- Failing test observed: `concordia cap run test-changed` → `test_ac_3_expired_link_returns_410 FAILED: assert 200 == 410`
- Commits: `a1b2c3d feat(FEAT-12): reject expired links (Task: T-4, AC-3, D-3)`
- Files touched: src/auth/link_service.py, src/auth/http.py, tests/auth/test_link_service_unit.py
- Deviations from plan: status mapping lives in ErrorMapper (existing owner of status codes), not in http.py as the design placed it; D-3 behaviour unchanged.
- Requests to other roles: none
-->
### T-1 · {{title}}
- **Track:** 1 · **Agent:** implementer · **Worktree:** 
- **Failing test observed:** `<command>` → `<one line of the failure>`
- **Commits:** `<sha> <message>`
- **Files touched:** 
- **Deviations from plan:** none / <what and why>
- **Requests to other roles:** none / <seam needed from implementer, test needed from test-engineer>

## Test changes for review
<!-- Every edit to an acceptance or characterization test, however small, with the reason. An empty table is a claim the reviewer will verify against the diff. -->
| Test | Change | Reason |
| --- | --- | --- |
| | | |

## Deviations summary
<!-- One row per departure from 30-plan.md or 20-design.md. "Design impact: none" must be true; if an element changed meaning, say so — the reviewer grades an undeclared departure as a blocker. -->
| Task | Plan said | Built instead | Why | Design impact |
| --- | --- | --- | --- | --- |
| | | | | |

## Suite status at hand-over
<!-- Real command results at the moment you stop; the test-guard re-runs them, so a mismatch is visible. -->
- `concordia cap run test`: pass / fail (n) · duration
- `lint`: pass / fail · `typecheck`: pass / fail / n.a. · coverage on changed files: n %

## Blocked or stopped
<!-- A missing test, a plan defect (change needed outside the track's file set), a design element that cannot be built as written — with what you learned concretely, so the lead can route it. -->
