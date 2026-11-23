<!-- concordia: kind=security schema=1 -->
<!--
WHO FILLS THIS: the security-architect at inception (authored) or discovery (inferred: evidence and confidence
per claim). WHO READS IT: the security-architect on every flagged design (the threat model starts from the trust
boundaries here); the security-reviewer (every finding cites a control or an unmodelled threat); the
release-manager (secrets handling at deploy); the analyst (data classification decides whether a frame touches
PII).

THE ONE RULE: name the assets, the boundaries and the attackers before the controls. A control with no threat
is ceremony; a threat with no control is a backlog item with the security-architect's name on it.

CHECKS: all ## headings; Assets, Trust boundaries and Controls tables non-empty; flagged modules in the module
map each appear in at least one Controls row.
-->
# Security baseline

<!-- Canonical. Changed only through a proposal approved at the baseline gate; the threat model of each item is a delta to this. -->

**Mode:** authored / inferred · **Approved:** {{date}}

## Assets
<!--
What an attacker would want, with its classification (public / internal / confidential / regulated) and the
module that owns it (same names as the module map).
GOOD: Patient contact details | regulated (health, GDPR) | patients | storage: Postgres `patients`, encrypted at rest
-->
| Asset | Classification | Owning module | Where it lives |
| --- | --- | --- | --- |

## Trust boundaries
<!-- Each place data crosses from one level of trust to another: browser → API, API → database, API → third party, CI → production. What is checked at the crossing (authn, authz, validation, signature) and the evidence (inferred). -->
| Boundary | What crosses | Checked how | Evidence | Confidence |
| --- | --- | --- | --- | --- |

## Attackers in scope
<!-- Who you defend against and who you explicitly do not (a cloud provider insider, a nation state). An attacker out of scope is a charter decision; write it down so a reviewer does not grade against it. -->
| Attacker | Capability | In scope |
| --- | --- | --- |

## Controls
<!--
One row per control, naming the threat it addresses, where it is implemented and how its presence is verified
(a test, the audit capability, a config check in doctor, review). Flagged modules from the module map must each
appear here.
GOOD: Rate limit on link redeem | token guessing (T-2) | api middleware `RateLimit(auth.redeem, 10/min/ip)` | tests/auth/test_rate_limit.py
-->
| Control | Threat addressed | Where | Verified by |
| --- | --- | --- | --- |

## Secrets handling
<!-- Where secrets live (vault, CI environment, `.env` excluded by the protected-paths rule), how they rotate, and what may never be logged. The secret-scan half of `audit` enforces the last column. -->
| Secret | Lives in | Rotated by | Never appears in |
| --- | --- | --- | --- |

## Dependencies and supply chain
<!-- Lockfiles, the audit tool and its threshold (quality-bar.md security policy), how upgrades enter (a chore item), what is pinned by hash. -->
| Rule | Enforced by |
| --- | --- |

## Known gaps (inferred baselines)
<!-- Discovery only: threats with no control today, with impact and the remediation item. The first flagged item cannot be designed safely until the gaps it touches are closed or accepted here by name. -->
| Gap | Impact | Remediation item |
| --- | --- | --- |

## Change log
| Date | Proposal | Change |
| --- | --- | --- |
