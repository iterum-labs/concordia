<!-- concordia: kind=frame-discovery schema=1 -->
<!--
WHO FILLS THIS: analyst. WHO READS IT: the architect (inferred mode: every owner claim below is a hypothesis to
confirm against the code, with evidence and confidence); the design-reviewer (ranks low-confidence claims); the
planner (remediation backlog). There is no frame gate for discovery: the baseline gate is where the owner decides.

THE ONE RULE: what the owner believes is recorded as belief with a confidence, not as fact. Discovery exists to
find out where belief and code disagree.
-->
# {{ID}} · Discovery frame

## Why now
<!-- What prompted onboarding this repository into the pipeline; what the first feature after discovery is likely to be. -->

## What the owner already knows
<!--
Hypotheses, each with the owner's confidence and where it comes from ("I wrote it", "the last team said",
"it feels slow"). The architect confirms or refutes each with evidence in architecture.md.
-->
| Claim | Confidence | Source |
| --- | --- | --- |
| | | |

## Areas of concern
<!-- Where the owner expects trouble: flaky suite, unknown module boundaries, secrets in config, no CI, undocumented deploy. -->
- 

## Existing documentation
<!-- Everything that claims to describe the system; the architect treats "stale" and "unknown" docs as evidence of lower weight than the code. -->
| Document | Location | Trust (current / stale / unknown) |
| --- | --- | --- |
| | | |

## Required outcome
<!-- The baseline files discovery must produce and the doctor checks that must be green before features flow. Tick as they land. -->
- [ ] charter.md (from README and this frame)
- [ ] architecture.md with evidence and confidence
- [ ] adr/ with inferred ADRs
- [ ] conventions.md with contradictions listed
- [ ] quality-bar.md with measured current state
- [ ] capabilities.yaml executed and confirmed
- [ ] remediation backlog

## Acceptance criteria (discovery outcome)
<!--
What "the baseline is usable" means for this repository, as testable criteria the verifier checks after the
remediation build: every required capability executes, the suite is deterministic, the module map matches the
tree. The plan's remediation tasks satisfy these; the trace matrix follows them.
GOOD: AC-1 | the detected capabilities.yaml | concordia doctor runs | every required command exits 0 and audit is not a no-op
-->
| Id | Given | When | Then |
| --- | --- | --- | --- |
| AC-1 | | | |

## Open questions
| Id | Question | Recommended answer | Status |
| --- | --- | --- | --- |
