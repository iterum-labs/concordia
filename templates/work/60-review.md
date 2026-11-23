<!-- concordia: kind=review schema=1 -->
<!--
WHO FILLS THIS: code-reviewer and security-reviewer, each its own section, in parallel; design-reviewer for
spikes, inception, discovery and size-L designs. WHO READS IT: the implementer (fixes every finding without
asking a question — so each finding carries file:line, mechanism, consequence, smallest fix); the lead (any open
blocker/major → loop; the reviewer re-checks only its own findings); the owner at the merge gate (counts by
severity are in the Evidence block).

THE ONE RULE: a finding names a defect and a fix, or it is an observation. Severity comes from quality-bar.md's
scale, not from how strongly you feel.

CHECKS: all ## headings; at least one VERDICT line; verdict counts are read by the merge gate's review_clean fact
(any open blocker or major, or any changes-required verdict, blocks the gate).
-->
# {{ID}} · Review

**Diff:** `git diff <base>...<head>` · **Loop:** {{n}}

## Code review
### Findings
<!--
GOOD: F-3 | src/billing/invoice.py:88 | major | T-4 / D-2 | retry loop regenerates the idempotency key on attempts 2+ | a gateway timeout can double-charge (AC-2) | compute the key once before the loop; cap at PAYMENT_RETRIES | open
BAD:  F-7 | src/billing/invoice.py | major | — | consider caching the rate lookup | may be slow | — | open
Status: open → resolved (name the commit) / regressed on re-check.
-->
| Id | File:line | Severity | Concerns (T-n / D-n) | Problem | Why it matters | Smallest fix | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F-1 | | blocker / major / minor / nit | | | | | open |

### Conformance to design
<!-- Per D-n: implemented as designed / deviates (declared in 40-build.md: justified or not / undeclared → blocker). Disagreement with the design itself is one line here; the gate decides, not the verdict. -->

### Tests
<!-- Do the tests prove the ACs or exercise the code? Any entry in "Test changes for review" that weakened a criterion; important paths with no test (error branches first). -->

VERDICT: approve | changes-required · blocker n · major n · minor n · nit n

## Security review
### Findings
<!--
GOOD: F-9 | src/auth/link_service.py:61 | blocker | CWE-208 | row "token guessing" | == comparison leaks timing; hash recoverable byte by byte via the unlimited redeem endpoint | hmac.compare_digest; keep F-10 rate limit | open
Threat-model row: the row the finding relates to, or "unmodelled" (hand it to the security-architect via the retro).
-->
| Id | File:line | Severity | Category / CWE | Threat-model row | Exploit sketch | Smallest fix | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F-n | | | | | | | open |

### Audit
<!-- Every advisory and secret-scan hit from `concordia cap run audit`, dispositioned. "accept" needs a reason and a name. Pre-existing hits above the policy threshold still block; mark them pre-existing and propose an item. -->
| Source | Finding | Severity | Disposition |
| --- | --- | --- | --- |
| dependency audit | | | fix / accept (reason) |
| secret scan | | | |

VERDICT: approve | changes-required · blocker n · major n · minor n

## Design review
<!-- Only for spikes, inception, discovery and size-L designs. Objections carry a consequence and "what would change my mind"; defects affect the verdict, disagreements never do. -->
### Strongest objection
### Further objections
### What would change my mind
### Defects
| Id | Severity | Defect | Smallest fix |
| --- | --- | --- | --- |
### Disagreements (no verdict weight)
VERDICT: approve | changes-required | needs-evidence

## Re-check log
<!-- On each loop, each reviewer updates only its own findings and adds a row here; new findings only where a fix introduced them. -->
| Loop | Reviewer | Findings re-checked | Resolved | Open | Regressed |
| --- | --- | --- | --- | --- | --- |

## Observations outside the diff
<!-- Pre-existing issues, the other reviewer's domain, design disagreements: recorded, no verdict weight, proposed as new items. -->
