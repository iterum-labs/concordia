<!-- concordia: kind=gate-evidence schema=1 -->
<!--
WHO FILLS THIS: nobody by hand. `concordia packet evidence <ID> --gate <g>` computes every value from the artifacts,
the ledger, the trace matrix, git, readiness and the capability commands, and renders the block; `ledger request`
renders it again into the packet's Evidence section at the moment of the request, with a hash. WHO READS IT: the approver (the block is what they can trust without
opening a file); the retro-analyst (what the evidence failed to show is a proposal for a new row).

THE ONE RULE: a row is a computed fact or it is not a row. If a value cannot be computed it is rendered as
"unknown" with the reason — never left to an agent to type. Proposals to add a row go through the retro.

HOW TO READ A BLOCK: each row is a question the approver would otherwise have to open a file to answer. "n of n"
rows are complete when equal; "listed" rows expand inline when non-zero.
-->
# Evidence blocks per gate

Each block below is what `bin/concordia` renders into the packet's Evidence section for that gate. Every value is computed; none is typed by an agent.

## frame
<!-- Answers: is this frame testable, bounded and sized before anyone designs against it? Low Given/When/Then or NFR-with-number counts are the usual reason to approve-with-changes. -->
| Check | Value |
| --- | --- |
| Acceptance criteria | n (must n · should n) |
| Criteria that are Given/When/Then | n of n |
| Non-functional requirements with a number | n of n |
| Open questions | open n · assumed n · answered n |
| Size inputs | modules n · flagged yes/no · data change yes/no · contracts yes/no → computed size |
| Scope out lines | n |

## design
<!-- Answers: does every criterion have a mechanism, is every decision recorded with a cost, and did security look where it must? A coverage gap or a missing threat model on a flagged module is a reject, not a note. -->
| Check | Value |
| --- | --- |
| AC → D coverage | n of n covered (gaps listed) |
| ADRs | n, each with ≥ 1 rejected alternative: yes/no |
| Modules touched | list, flagged hits n |
| Threat model present | yes / no / not required |
| Contracts changed | n, breaking n |
| Data changes | n, with rollback n |

## plan
<!-- Answers: can this be built in parallel without conflict, is every task testable, and is the spend in budget? Track overlap and tasks-without-a-test are hard stops; the largest task is the approver's judgment call. -->
| Check | Value |
| --- | --- |
| T → AC coverage | n of n ACs; tasks without a test n |
| Tracks | n, file-set overlap: none / list |
| Tasks by tier | judgment n · execution n |
| Largest task | size, id |
| Loop-risk note present | yes / no |
| Budget | profile tokens per stage vs item estimate |

## merge
<!-- Answers: is the chain AC → task → test → verification → review unbroken, and what did the build change that nobody planned? Deviations and test changes are the two rows an approver should open before anything else. -->
| Check | Value |
| --- | --- |
| Traceability matrix | AC → T → test → verify → findings (table) |
| Verification | pass n · fail n · blocked n · loops n |
| Findings | blocker n · major n · minor n · nit n · open n |
| Test suite | pass/fail · duration |
| Coverage on changed files | before n % → after n % (threshold n %) |
| Diff | files n · +n −n · commits n |
| Deviations from plan | n (listed) |
| Test changes for review | n (listed) |
| Baseline proposals bundled | n |
| Cost to date | tokens n · est. $ · loops cost n % |

## deploy
<!-- Answers: did staging prove it, can it be undone, and who is watching? "Smoke pass at time" older than the merge sha is rendered as stale and blocks. -->
| Check | Value |
| --- | --- |
| Version | old → new |
| Staging | URL · smoke pass/fail at time · health |
| Migrations | n, rollback steps n |
| Changelog entry present | yes / no |
| Production health check defined | yes / no |
| On call | name from charter |
| Cost to date | tokens n · est. $ |

## baseline
<!-- Answers (discovery): how much of this description of the repository is proven, and can the engine operate on it yet? Low-confidence claims are not a reason to reject; unexecuted required capabilities are. -->
| Check | Value |
| --- | --- |
| Claims by confidence | high n · medium n · low n |
| Claims with evidence links | n of n |
| Inferred ADRs awaiting confirmation | n |
| Conventions contradictions found | n |
| Capabilities executed successfully | n of n required |
| Doctor | green / red (items) |

## decision
<!-- Answers (spike): was every criterion measured, which options were disqualified by evidence rather than preference, and did the spike stay in its box? -->
| Check | Value |
| --- | --- |
| Criteria with evidence | n of n |
| Options disqualified | list with the criterion |
| Design-reviewer verdict | approve / changes-required / needs-evidence |
| Timebox | used n of n hours · tokens n of n |
| Cost of being wrong (from frame) | text |

## budget
<!-- Answers: where did the tokens go and what does finishing cost? Raised by budget-guard, never by an agent. The three options are the only decisions; "continue as is" is "raise to n". -->
| Check | Value |
| --- | --- |
| Budget (source) | tokens n (profile / quality bar) |
| Spent | tokens n (n %) |
| By stage | table |
| By loop | table |
| Stage or loop that exceeded | id |
| Projected to finish | tokens n |
| Options | raise to n / cut scope (back to frame) / stop |
