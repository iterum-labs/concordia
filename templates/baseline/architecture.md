<!-- concordia: kind=architecture schema=1 -->
<!--
WHO FILLS THIS: the architect — authored at inception (every claim is a decision with an ADR) or inferred at
discovery (every claim carries evidence and a confidence until a owner confirms it at the baseline gate).
WHO READS IT: the architect on every item (designs are deltas to this); the planner (module map → tracks); the
security-architect and reviewers (Flagged column); the path-guard (module map mirrored in capabilities.yaml);
the analyst (which module a frame touches).

THE ONE RULE: the module map is the contract. If a path is not in a module, the engine cannot tell what the
change touches, so an item that adds a directory updates the map in the same change. In an inferred baseline a
claim without evidence is written as a question, not as a fact.

CHECKS: all ## headings; Containers and Module map tables non-empty; modules here equal `modules:` in
capabilities.yaml (doctor compares names and paths); every ADR in the index exists under adr/.
-->
# Architecture

<!-- Canonical. In an inferred baseline every claim carries evidence and confidence until a owner confirms it. -->

**Mode:** authored / inferred · **Approved:** {{date}}

## Context
<!-- The system as one box, its users and every external system it talks to, with the direction of each arrow. One diagram (Mermaid is fine) or one paragraph; not both, not more. -->

## Containers
<!--
Deployable units: a service, a worker, a database, a queue, a static site. Technology names its ADR. Evidence
(inferred): the file that proves it (Dockerfile, compose service, terraform resource). Confidence: high =
executed or declared in config; medium = inferred from code; low = inferred from naming or docs.
GOOD: api | HTTP API for clinics and the SMS webhook | FastAPI (ADR-003) | Fly.io, 2 machines | fly.toml:12, Dockerfile | high
-->
| Container | Responsibility | Technology (ADR) | Runs where | Evidence | Confidence |
| --- | --- | --- | --- | --- | --- |

## Module map
<!--
Mirrored in capabilities.yaml `modules:` — same names, same globs. A module is a directory tree with one owner
and one reason to change. Flagged lists the sensitive concerns it handles; any flagged module routes the
security-architect into design and the security-reviewer into review. Depends on: modules it imports, which the
Boundaries table constrains.
GOOD: auth | `src/auth/**`, `tests/auth/**` | @platform | core, storage | auth, secrets | src/auth/__init__.py | high
BAD:  backend | `src/**` | team | — | — | — | high    (one module for everything tells the engine nothing)
-->
| Module | Paths | Owner | Depends on | Flagged (auth / PII / payments / network / secrets) | Evidence | Confidence |
| --- | --- | --- | --- | --- | --- | --- |

## Boundaries and rules
<!--
Allowed dependency directions and layering, each with how it is enforced — an import-linter contract, a test,
or "review" (which the code-reviewer then checks by hand). A rule enforced by nothing is a hope; list it with
"review" and propose an enforcement item in the backlog.
GOOD: `api` may import `core` and `storage`; nothing imports `api` | import-linter contract `layers` | .importlinter | high
-->
| Rule | Enforced by | Evidence | Confidence |
| --- | --- | --- | --- |

## Data ownership
<!-- One module writes each data set; others read through its interface. Classification drives the Flagged column and the retention row drives migrations and the security baseline. -->
| Data | Owning module | Store | Classification | Retention |
| --- | --- | --- | --- | --- |

## Integration points
<!-- Every external system from the Context, with where its contract lives (OpenAPI file, SDK version, event schema) and the failure mode the code handles today (timeout, retry, circuit breaker, "none — see gaps"). -->
| External system | Direction | Protocol | Contract location | Failure mode handled |
| --- | --- | --- | --- | --- |

## Cross-cutting concerns
<!-- Where each lives and the one rule a new module must follow (e.g. "errors: raise DomainError subclasses; the HTTP layer maps them in ErrorMapper — never return status codes from services"). Reviewers check conformance to these rules. -->
| Concern | Where | Rule |
| --- | --- | --- |

## Walking skeleton (inception only)
<!-- The first vertical slice, as a list: entry point → one domain operation → one store → a test at each level → CI green → deployed to staging with a health endpoint. It proves every pipe before any feature uses them; it is FEAT-1 in the backlog. -->

## Known gaps and debt (inferred baselines)
<!-- What discovery found missing or inconsistent, with the user-visible impact and the remediation item in the backlog. Honest gaps make the first doctor run red for the right reasons. -->
| Gap | Impact | Remediation item |
| --- | --- | --- |

## Decision log
<!-- Index only; the ADR files are canonical. Status: proposed / accepted / inferred / superseded / deprecated. -->
See `adr/`. Index:
| ADR | Title | Status |
| --- | --- | --- |
