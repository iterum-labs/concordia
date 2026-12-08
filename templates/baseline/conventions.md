<!-- concordia: kind=conventions schema=1 -->
<!--
WHO FILLS THIS: the architect at inception; discovery infers it from the code and records every place the
codebase disagrees with itself in Contradictions. WHO READS IT: the implementer (follows it); the code-reviewer
(does NOT restyle code that follows it — a finding against a convention is a proposal, not a finding); the
test-engineer (Testing strategy: levels, locations, naming); the release-manager (branching, versioning);
CLAUDE.md quotes the rules that apply to every edit.

THE ONE RULE: a rule names how it is enforced. "fmt" and "lint" rules are not reviewed by hand; "review" rules
are checked by the code-reviewer and are the first candidates for a lint rule in the next retro.

CHECKS: all ## headings; Code and Testing strategy tables non-empty; test naming pattern matches
engine.yaml `trace.test_id_patterns` (the trace matrix depends on it).
-->
# Conventions

<!-- Canonical. Agents follow these; reviewers do not restyle code that follows them. Each rule names how it is enforced. -->

## Code
<!--
One rule per row, with a concrete example — the example is what the implementer copies.
GOOD: Public functions take and return domain types, never dicts | `def redeem(token: Token) -> Session` | review
GOOD: Line length 100, double quotes | — | fmt (ruff format)
BAD:  Write clean, readable code | — | review
-->
| Rule | Example | Enforced by (fmt / lint / review) |
| --- | --- | --- |

## Layering and dependencies
<!-- The Boundaries table of architecture.md restated as the reviewer's checklist: "a file under src/core/ imports nothing from src/api/ or src/storage/", with the import-linter contract or test that enforces it. -->

## Errors and logging
<!-- The error taxonomy (which exceptions exist, who maps them to status codes), what is logged at which level, what must never be logged (tokens, PII — cross-reference security.md). -->
| Rule | Enforced by |
| --- | --- |

## Testing strategy
<!-- Where each level lives, what belongs there, and the naming rule that the trace matrix reads: an acceptance test's name contains its criterion id. The Runs-in column names the capability that executes it. -->
| Level | What belongs here | Location | Naming (must include the AC/INV id) | Runs in |
| --- | --- | --- | --- | --- |
| unit | | | `test_ac_<n>_<slug>` | test-changed |
| integration | | | | test |
| e2e | | | | e2e |

## Branching, commits, versioning
<!-- The engine's defaults are listed; change them here only if the repository already uses something else (discovery records the existing scheme). Commit messages must carry the item id — the trace matrix reads it. -->
- Branch per item: `<kind>/<ID>`; a builder's worktree is on a branch Claude Code names, merged into the item branch by the lead
- Commit: `<type>(<ID>): <summary>` with `Task: T-n` in the body
- Version rule: semver; bump decided by …
- Changelog format: Keep a Changelog

## Documentation
<!-- What documentation exists, where, and which role updates it (docs-writer in release; implementer for docstrings). A doc with no updater is the one that rots. -->
| What | Where | Updated by |
| --- | --- | --- |

## Contradictions found (inferred baselines)
<!--
Discovery only: two styles in the same codebase, each with where it appears (file counts help). The owner
picks a side at the baseline gate; the Decision column records it and a remediation chore applies it.
GOOD: snake_case JSON keys | camelCase JSON keys | 14 endpoints in src/api/v1; 6 in src/api/v2 | v2 style; CHORE-3 migrates v1
-->
| Convention A | Convention B | Where each appears | Decision |
| --- | --- | --- | --- |

## Change log
| Date | Proposal | Change |
| --- | --- | --- |
