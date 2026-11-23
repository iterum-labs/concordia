"""Fixtures for the evidence tests: a verification, a review and a build log in the shape the templates require."""

VERIFY = """<!-- concordia: kind=verify schema=1 -->
# FEAT-1 · Verification

**Loop:** 1 · **Environment(s):** local · **Build:** `abc`

## Criteria
| Id | Verdict | Steps and inputs | Observed | Environment | Evidence |
| --- | --- | --- | --- | --- | --- |
| AC-1 | pass | POST /auth/link | 202, mail sent in 3 s | local | `evidence/ac-1.txt` |
| AC-2 | fail | clock+16m; GET link | 500 stack trace | local | `evidence/ac-2.txt` |

## Failures in detail
### AC-2
- **Criterion says:** 410
- **Observed:** 500
- **Reproduce:** see steps

## Suite and quality checks
| Check | Result | Detail |
| --- | --- | --- |
| `concordia cap run test` | pass | |

## Observations outside the criteria
- none

## Summary
Pass: 1 · Fail: 1 · Blocked: 0

VERDICT: fail (1 criteria)
"""

REVIEW = """<!-- concordia: kind=review schema=1 -->
# FEAT-1 · Review

## Code review
### Findings
| Id | File:line | Severity | Concerns (T-n / D-n) | Problem | Why it matters | Smallest fix | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F-1 | src/auth/link.py:40 | major | T-2 / D-2 | expiry compared in local time | AC-2 fails across DST | compare in UTC | open |
| F-2 | src/auth/link.py:12 | nit | T-1 | unused import | noise | delete it | resolved |

### Conformance to design
As designed.

### Tests
Adequate.

VERDICT: changes-required · blocker 0 · major 1 · minor 0 · nit 1

## Security review
### Findings
| Id | File:line | Severity | Category / CWE | Threat-model row | Exploit sketch | Smallest fix | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F-3 | src/auth/link.py:55 | blocker | CWE-208 | unmodelled | timing leak on == | hmac.compare_digest | open |

### Audit
| Source | Finding | Severity | Disposition |
| --- | --- | --- | --- |
| dependency audit | none | — | — |

VERDICT: changes-required · blocker 1 · major 0 · minor 0

## Design review
Not required.

## Re-check log
| Loop | Reviewer | Findings re-checked | Resolved | Open | Regressed |
| --- | --- | --- | --- | --- | --- |

## Observations outside the diff
- none
"""

BUILD = """<!-- concordia: kind=build schema=1 -->
# FEAT-1 · Build log

## Task log
### T-1 · issue link
- **Track:** 1 · **Agent:** implementer · **Worktree:** wt
- **Failing test observed:** `cap run test-changed` → `FAILED`
- **Commits:** `abc feat(FEAT-1): issue link (Task: T-1)`
- **Files touched:** src/auth/link.py
- **Deviations from plan:** none
- **Requests to other roles:** none

## Test changes for review
| Test | Change | Reason |
| --- | --- | --- |
| tests/auth/test_link.py::test_ac_2_expired | clock fixture added | deterministic expiry |

## Deviations summary
| Task | Plan said | Built instead | Why | Design impact |
| --- | --- | --- | --- | --- |
| T-2 | status in http.py | status in ErrorMapper | existing owner of codes | none |

## Suite status at hand-over
- `concordia cap run test`: pass (12) · 4 s

## Blocked or stopped
"""

ADR_014 = """<!-- concordia: kind=adr schema=1 -->
# ADR-014 · Store token hashes

**Status:** accepted

## Context
Links must be revocable.

## Decision
We store sha256(token) per link.

## Alternatives considered
| Alternative | Why not |
| --- | --- |
| Stateless JWT links | no revocation |

## Consequences
### Easier
- revocation
### Harder
- one lookup per redeem

## Evidence (inferred ADRs)

## Compliance
Review item: no module but auth reads the links table.
"""
