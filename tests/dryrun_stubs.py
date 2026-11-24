"""Stubbed specialists for the dry runs: each writes what a good agent would write for its stage, in the exact
shape the templates require, so the real artifact checks, guards and evidence renderers run against realistic
content. Nothing here is loaded by the engine; the harness (tests/dryrun.py) spawns these in place of agents.

Two runs are scripted:
  inception on fixtures/empty      → INC-1  "Roster: who is on call this week" (a stdlib Python CLI skeleton);
                                     one gate rejection (design) and one verify→build loop are scripted on purpose
  discovery on fixtures/brownfield → DISC-1 "Onboard the billing service"; the architect stub really reads the tree
"""
from __future__ import annotations

import ast
import re
import textwrap
from pathlib import Path

from dryrun import DryRun

W = "docs/concordia/work"
B = "docs/concordia/baseline"


def dedent(s: str) -> str:
    return textwrap.dedent(s).lstrip("\n")


def block(s: str, n: int = 4) -> str:
    """A multi-line value interpolated into an indented template: re-indent its later lines so dedent() still works."""
    return s.replace("\n", "\n" + " " * n)


# =============================================================================== inception · INC-1
INC = "INC-1"


def inc_analyst(run: DryRun, attempt: int) -> None:
    run.write("analyst", f"{W}/{INC}/10-frame.md", dedent(f"""
    <!-- concordia: kind=frame-inception schema=1 -->
    # {INC} · Inception frame

    ## Vision
    A small team sees who is on call this week from the shell, from one JSON roster file they already keep, and never
    phones around again. Success looks like the roster file being the only place the answer lives.

    ## Users
    | User | Job to be done | Frequency | Today's alternative |
    | --- | --- | --- | --- |
    | On-call engineer | Know whether I am on call today and who is next | daily | a pinned chat message that goes stale |
    | Team lead | Change the roster when someone is away | weekly | editing the pinned message and hoping |

    ## Horizon
    | Release | Must | Must not |
    | --- | --- | --- |
    | v0.1 | Walking skeleton: `roster --health`, `roster who <date>` reading `roster.json`; tested at unit and CLI level; CI green | Notifications, a web UI, calendar sync |
    | v0.2 | `roster next` and swaps | Multi-team rosters |

    ## Non-goals
    - Paging or alerting: the on-call tool of record stays where it is.
    - Authentication: the roster file lives in the team's repository; git is the audit trail.

    ## Constraints
    | Kind | Constraint | Source |
    | --- | --- | --- |
    | technical | Python 3.10+ standard library only; no third-party runtime dependency | team policy, README of the infra repo |
    | organisational | One engineer maintains it part-time | charter interview |

    ## Success metrics
    | Metric | Baseline | Target | By when |
    | --- | --- | --- | --- |
    | "Who is on call?" asked in chat per week | 6 (counted over the last month) | 0 | v0.2 + 4 weeks |

    ## Acceptance criteria (walking skeleton)
    | Id | Given | When | Then | Priority |
    | --- | --- | --- | --- | --- |
    | AC-1 | the package is installed in a clean shell | `python -m roster --health` runs | it prints `ok` and exits 0 within 1 s | must |
    | AC-2 | a `roster.json` with Anna on call from 2026-11-10 to 2026-11-16 inclusive | `python -m roster who 2026-11-16 --file roster.json` runs | it prints `Anna` and exits 0; a date nobody covers prints `nobody` and exits 1 | must |
    | AC-3 | the repository | `concordia cap run test` runs | the suite passes with at least one unit test and one CLI-level test, in under 10 s | must |

    ## Deploy target and environments
    Local CLI; no staging or production environment for v0.1. The deploy gate is therefore not in play until a hosted
    surface exists (v0.3 at the earliest).

    ## On call and ownership
    | Role | Person |
    | --- | --- |
    | Gate approver | Novus |
    | Production deploy reviewer | n/a for v0.1 (no production) |
    | On call | Novus |

    ## Open questions
    | Id | Question | Recommended answer | Status |
    | --- | --- | --- | --- |
    | OQ-1 | Is the end date of a roster entry inclusive? | **Yes**: people think in "until Sunday", not "until Monday 00:00" | assumed |

    ## Since the last gate
    First request.
    """))


def inc_architect(run: DryRun, attempt: int) -> None:
    harder = "- One JSON file means one writer at a time; two concurrent edits lose one. Acceptable for one team; a store with locking is ADR material for v0.2.\n" if attempt >= 2 else ""
    run.write("architect", f"{B}/architecture.md", dedent(f"""
    <!-- concordia: kind=architecture schema=1 -->
    # Architecture

    **Mode:** authored · **Approved:** pending the baseline gate

    ## Context
    One container, a command-line program, run by an engineer in a shell. It reads one file (`roster.json`) in the
    working directory or at `--file`, and writes nothing. No external systems.

    ## Containers
    | Container | Responsibility | Technology (ADR) | Runs where | Evidence | Confidence |
    | --- | --- | --- | --- | --- | --- |
    | cli | parse the command, load the roster, answer | Python 3 stdlib (ADR-001) | the engineer's shell | authored | high |

    ## Module map
    | Module | Paths | Owner | Depends on | Flagged (auth / PII / payments / network / secrets) | Evidence | Confidence |
    | --- | --- | --- | --- | --- | --- | --- |
    | roster | `src/roster/**`, `tests/**` | @novus | — | no | authored | high |

    ## Boundaries and rules
    | Rule | Enforced by | Evidence | Confidence |
    | --- | --- | --- | --- |
    | `roster.roster` (domain) imports nothing from `roster.store` or `roster.__main__`; the CLI wires them | review | authored | high |

    ## Data ownership
    | Data | Owning module | Store | Classification | Retention |
    | --- | --- | --- | --- | --- |
    | Roster entries (name, start, end) | roster | `roster.json` in the team repository (ADR-002) | internal | git history |

    ## Integration points
    | External system | Direction | Protocol | Contract location | Failure mode handled |
    | --- | --- | --- | --- | --- |
    | none | — | — | — | — |

    ## Cross-cutting concerns
    | Concern | Where | Rule |
    | --- | --- | --- |
    | errors | `roster.__main__` | domain functions raise `RosterError`; only `__main__` maps to exit codes and messages |
    | time | `roster.roster` | dates are `datetime.date`; parsing happens once, at the CLI edge |

    ## Walking skeleton (inception only)
    1. `python -m roster --health` → `ok` (entry point, packaging, CI).
    2. `roster.store.load(path)` → entries (one store).
    3. `roster.roster.who(entries, day)` → name or `None` (one domain operation).
    4. A unit test for `who`, a CLI-level test for `--health` and `who`; `concordia cap run test` green in CI.

    ## Known gaps and debt (inferred baselines)
    | Gap | Impact | Remediation item |
    | --- | --- | --- |

    ## Decision log
    See `adr/`. Index:
    | ADR | Title | Status |
    | --- | --- | --- |
    | ADR-001 | Python standard library CLI, no framework | accepted |
    | ADR-002 | The roster lives in one JSON file in the repository | accepted |
    """))
    run.write("architect", f"{B}/adr/ADR-001.md", dedent("""
    <!-- concordia: kind=adr schema=1 -->
    # ADR-001 · Python standard library CLI, no framework

    **Status:** accepted
    **Date:** 2026-11-16 · **Item:** INC-1 · **Deciders:** Novus (gate) · **Confidence (inferred only):** n/a

    ## Context
    The charter forbids third-party runtime dependencies and the tool is a two-command CLI maintained part-time. The
    cost of a framework is paid on every upgrade; the benefit is argument parsing we get from `argparse`.

    ## Decision
    We will write the CLI with `argparse` and the standard library only, packaged with `pyproject.toml`.

    ## Alternatives considered
    | Alternative | Why not |
    | --- | --- |
    | click or typer | a runtime dependency the charter forbids, for two subcommands |
    | a shell script | no unit-testable domain function; date arithmetic in shell is where bugs live |

    ## Consequences
    ### Easier
    - Zero install friction; `python -m roster` works anywhere Python 3.10 is.
    ### Harder
    - Help text and validation are hand-written; keep the surface small.

    ## Evidence (inferred ADRs)

    ## Compliance
    `pyproject.toml` has an empty `dependencies` list; the code-reviewer checks any new import against the stdlib.
    """))
    run.write("architect", f"{B}/adr/ADR-002.md", dedent(f"""
    <!-- concordia: kind=adr schema=1 -->
    # ADR-002 · The roster lives in one JSON file in the repository

    **Status:** accepted
    **Date:** 2026-11-16 · **Item:** INC-1 · **Deciders:** Novus (gate) · **Confidence (inferred only):** n/a

    ## Context
    The team already keeps the roster by hand; the charter's audit trail is git. A database would be the first
    operational component of a tool that otherwise has none.

    ## Decision
    We will read the roster from a JSON file (`roster.json`, a list of entries with name, start and end dates); edits
    are commits to the team repository.

    ## Alternatives considered
    | Alternative | Why not |
    | --- | --- |
    | SQLite file | adds a schema and migrations for a list of a dozen rows; the file is not diffable in review |
    | A calendar (CalDAV) | network, credentials and a dependency; explicitly out of the v0.1 horizon |

    ## Consequences
    ### Easier
    - Reviewable changes; no runtime state beyond the file.
    ### Harder
    - The file must be valid JSON by hand; a bad edit is caught only when the tool runs. A `roster check` command is v0.2 backlog.
    {harder}
    ## Evidence (inferred ADRs)

    ## Compliance
    Only `roster.store` opens the file; the code-reviewer flags any other `open(` of a roster path.
    """))
    run.write("architect", f"{B}/conventions.md", dedent("""
    <!-- concordia: kind=conventions schema=1 -->
    # Conventions

    ## Code
    | Rule | Example | Enforced by (fmt / lint / review) |
    | --- | --- | --- |
    | Public functions take and return domain types, never raw dicts past the store | `def who(entries: list[Entry], day: date) -> str \\| None` | review |
    | Modules compile cleanly and have no tabs | `python3 -m compileall -q src tests` | lint |
    | Snake_case everywhere; a class per record type | `Entry`, `load_roster` | review |

    ## Layering and dependencies
    `roster.roster` imports only the standard library. `roster.store` imports `roster.roster` for the `Entry` type.
    `roster.__main__` imports both and nothing imports it. Checked by review until an import-linter chore lands.

    ## Errors and logging
    | Rule | Enforced by |
    | --- | --- |
    | Domain code raises `RosterError`; only `__main__` prints messages and chooses exit codes (0 ok, 1 nobody, 2 usage) | review |
    | No logging in v0.1; print only in `__main__` | review |

    ## Testing strategy
    | Level | What belongs here | Location | Naming (must include the AC/INV id) | Runs in |
    | --- | --- | --- | --- | --- |
    | unit | `who`, date boundaries, store parsing | `tests/test_roster.py`, `tests/test_store.py` | `test_ac_<n>_<slug>` | test-changed |
    | integration | the CLI through `subprocess` with a temp roster file | `tests/test_cli.py` | `test_ac_<n>_<slug>` | test |
    | e2e | none in v0.1 | — | — | e2e |

    ## Branching, commits, versioning
    - Branch per item: `<kind>/<ID>`; tracks: `<kind>/<ID>/track-<n>`
    - Commit: `<type>(<ID>): <summary>` with `Task: T-n` in the body
    - Version rule: semver; `pyproject.toml` is the source; minor for a new command, patch for a fix
    - Changelog format: Keep a Changelog

    ## Documentation
    | What | Where | Updated by |
    | --- | --- | --- |
    | Setup and usage | `README.md` | docs-writer at release |
    | Roster file format | `README.md` § Roster file | docs-writer at release |

    ## Contradictions found (inferred baselines)
    | Convention A | Convention B | Where each appears | Decision |
    | --- | --- | --- | --- |

    ## Change log
    | Date | Proposal | Change |
    | --- | --- | --- |
    """))
    run.write("architect", f"{B}/quality-bar.md", dedent("""
    <!-- concordia: kind=quality-bar schema=1 -->
    # Quality bar

    ## Definition of done
    - [ ] Every acceptance criterion has a passing automated test that names its id, and a verifier pass.
    - [ ] `test`, `lint`, `audit` green locally and in CI.
    - [ ] No open finding above minor.
    - [ ] README and changelog updated.
    - [ ] `40-build.md` lists every deviation from the approved plan with a reason.

    ## Coverage policy
    | Scope | Threshold | Measured by |
    | --- | --- | --- |
    | Changed files | 80 % | not measured in v0.1 (no coverage tool offline); CHORE candidate |
    | Whole repo (floor, raised by retro) | unmeasured | |

    ## Review severity scale
    | Severity | Definition | Blocks merge |
    | --- | --- | --- |
    | blocker | Correctness or data-loss risk, security high/critical, undeclared departure from design | yes |
    | major | Defect that will reach users or maintainers soon | yes |
    | minor | Should fix; may ship with an issue | no |
    | nit | Style within conventions | no |

    ## Bug severity
    | Level | Rule | Response |
    | --- | --- | --- |
    | S1 | wrong person named as on call | hotfix profile |
    | S2 | a command exits non-zero on valid input | bugfix, next release |
    | S3 | wrong message or exit code on invalid input | bugfix |
    | S4 | help text | chore |

    ## Security policy
    | Rule | Threshold |
    | --- | --- |
    | Dependency advisories | none possible: no dependencies; the audit command checks for committed keys |
    | Secrets in repo | block always |
    | Flagged modules | none in v0.1 |

    ## Performance budgets
    | Surface | Metric | Budget | Measured by |
    | --- | --- | --- | --- |
    | `roster who` | wall time | < 1 s | the CLI test's timeout |

    ## Loop budgets
    | Kind | verify → build | review → build |
    | --- | --- | --- |
    | feature | 3 | 2 |
    | bugfix | 3 | 2 |
    | refactor | 2 | 2 |
    | spike | 1 | — |
    | hotfix | 1 | 1 |

    ## Token budgets
    | Kind | Size | Per stage (tokens) | Per item (tokens) |
    | --- | --- | --- | --- |
    | feature | S | 150000 | 600000 |
    | feature | M | 300000 | 1500000 |
    | feature | L | 400000 | 2500000 |
    | inception | L | 400000 | 2500000 |

    ## Change log
    | Date | Proposal | Change |
    | --- | --- | --- |
    """))
    run.write("architect", f"{B}/capabilities.yaml", dedent("""
    # concordia: kind=capabilities schema=1
    # Authored at inception for the stdlib Python stack; real commands from day one, red until the scaffold exists.
    version: 1
    commands:
      test:           { cmd: "PYTHONPATH=src python3 -m unittest discover -s tests -q", timeout_s: 300 }
      test-changed:   { cmd: "PYTHONPATH=src python3 -m unittest discover -s tests -q", required: false }
      test-one:       { cmd: "cd tests && PYTHONPATH=../src python3 -m unittest -q \\"$TEST\\"", required: false }
      lint:           { cmd: "python3 -m compileall -q src tests" }
      fmt:            { cmd: "python3 -m tabnanny ${FILE:-src}" }
      typecheck:      { cmd: "echo 'typecheck: not configured' >&2; exit 1", required: false }
      audit:          { cmd: "! grep -rnE 'BEGIN (RSA|EC|OPENSSH) PRIVATE KEY|AKIA[0-9A-Z]{16}' src tests" }
      build:          { cmd: "python3 -m compileall -q src" }
      run:            { cmd: "PYTHONPATH=src python3 -m roster --health", required: false }
      e2e:            { cmd: "echo 'e2e: not configured' >&2; exit 1", required: false }
      migrate:        { cmd: "echo 'migrate: not configured' >&2; exit 1", required: false }
      smoke:          { cmd: "PYTHONPATH=src python3 -m roster --health" }
      deploy-staging: { cmd: "echo 'deploy-staging: not configured' >&2; exit 1", ci_only: true }
      deploy-prod:    { cmd: "echo 'deploy-prod: not configured' >&2; exit 1", ci_only: true }
      rollback:       { cmd: "echo 'rollback: not configured' >&2; exit 1", ci_only: true }
    paths:
      source: [src/**]
      tests: [tests/**]
      docs: [docs/**, README.md, CHANGELOG.md]
      generated: []
      protected: []
    modules:
      - { name: roster, paths: ["src/roster/**", "tests/**"], owner: "@novus", flagged: [] }
    environments: {}
    coverage: { tool: "", min_changed_files_pct: 80 }
    packages: []
    """))


def inc_security_architect(run: DryRun, attempt: int) -> None:
    run.write("security-architect", f"{B}/security.md", dedent("""
    <!-- concordia: kind=security schema=1 -->
    # Security baseline

    **Mode:** authored · **Approved:** pending the baseline gate

    ## Assets
    | Asset | Classification | Owning module | Where it lives |
    | --- | --- | --- | --- |
    | Roster entries (names and dates) | internal | roster | `roster.json` in the team repository |

    ## Trust boundaries
    | Boundary | What crosses | Checked how | Evidence | Confidence |
    | --- | --- | --- | --- | --- |
    | shell → CLI | arguments and the roster file path | argparse types; the file must parse as a list of entries | authored | high |

    ## Attackers in scope
    | Attacker | Capability | In scope |
    | --- | --- | --- |
    | Anyone with write access to the repository | edits the roster | no: that is the intended edit path; git is the audit trail |
    | A malicious roster file | arbitrary JSON | yes: parsing must fail closed, never execute |

    ## Controls
    | Control | Threat addressed | Where | Verified by |
    | --- | --- | --- | --- |
    | `json.load` only; no `eval`, no pickle | malicious roster file | `roster.store` | code review; `tests/test_store.py` rejects a non-list |
    | No network, no subprocess | exfiltration via the tool | the whole package | code review: no `socket`, `urllib`, `subprocess` import outside tests |

    ## Secrets handling
    | Secret | Lives in | Rotated by | Never appears in |
    | --- | --- | --- | --- |
    | none | — | — | the repository (audit greps for committed keys) |

    ## Dependencies and supply chain
    | Rule | Enforced by |
    | --- | --- |
    | No third-party runtime dependency | `pyproject.toml` `dependencies = []`; review |

    ## Known gaps (inferred baselines)
    | Gap | Impact | Remediation item |
    | --- | --- | --- |

    ## Change log
    | Date | Proposal | Change |
    | --- | --- | --- |
    """))


def inc_design_reviewer_stage(run: DryRun, attempt: int) -> None:
    run.write("design-reviewer", f"{W}/{INC}/evidence/design-review-{attempt}.md", dedent(f"""
    # Design review of the authored baseline · attempt {attempt}

    Strongest objection: ADR-002 says nothing about concurrent edits of the roster file.
    {"Answered in attempt 2: the Harder consequence names the single-writer limitation and defers locking to v0.2." if attempt >= 2 else "Unanswered: a owner should decide whether that is acceptable for one team."}

    VERDICT: {"approve" if attempt >= 2 else "needs-evidence"}
    """))


def inc_planner(run: DryRun, attempt: int) -> None:
    run.write("planner", f"{W}/{INC}/30-plan.md", dedent(f"""
    <!-- concordia: kind=plan schema=1 -->
    # {INC} · Plan

    ## Size
    | Input | Value |
    | --- | --- |
    | Modules crossed | roster |
    | Files expected | 9 |
    | Data or schema change | no (new store) |
    | External contract change | no |
    | Flagged module | no |
    | **Computed size** | L (inception default) |
    | **owner override at gate** | |

    ## Tracks
    | Track | File set (globs) | Tasks | Worktree branch |
    | --- | --- | --- | --- |
    | 1 | `src/**`, `tests/**`, `pyproject.toml`, `README.md` | T-1, T-2, T-3 | inception/INC-1/track-1 |

    ## Tasks
    | Id | Title | Satisfies | Files | Acceptance test | Tier | Track | Depends on | Size |
    | --- | --- | --- | --- | --- | --- | --- | --- | --- |
    | T-1 | Scaffold the package, test layout and real capabilities; doctor green | AC-3 | pyproject.toml, src/roster/__init__.py, tests/test_smoke.py | tests/test_smoke.py::test_ac_3_suite_has_both_levels | execution | 1 | — | S |
    | T-2 | `--health` entry point | AC-1 | src/roster/__main__.py, tests/test_cli.py | tests/test_cli.py::test_ac_1_health_prints_ok | execution | 1 | T-1 | S |
    | T-3 | `who <date>` over a JSON roster with inclusive end dates | AC-2 | src/roster/roster.py, src/roster/store.py, src/roster/__main__.py, tests/test_roster.py, tests/test_cli.py | tests/test_roster.py::test_ac_2_who_names_the_person_on_call | execution | 1 | T-2 | M |

    ## Coverage check
    | Criterion | Tasks |
    | --- | --- |
    | AC-1 | T-2 |
    | AC-2 | T-3 |
    | AC-3 | T-1 |

    ## Order of work
    1. T-1: the scaffold makes every required capability exit 0 so doctor turns green before any feature code.
    2. T-2: the thinnest end-to-end path (entry point → output) through packaging and CI.
    3. T-3: the domain operation and the store, with the boundary case from OQ-1 spelled out in the tests.

    ## Loop risk
    No history yet. The likely loop is the inclusive end date (OQ-1): the test-engineer should pin the last day
    explicitly, not only a mid-range date.

    ## Since the last gate
    First request.
    """))
    run.write("planner", f"{B}/backlog.md", dedent("""
    <!-- concordia: kind=backlog schema=1 -->
    # Backlog

    | Order | Id (reserved) | Kind | Title | Why now | Depends on | Size (guess) | Status |
    | --- | --- | --- | --- | --- | --- | --- | --- |
    | 1 | FEAT-1 | feature | `roster next`: who is on call after the current entry | the second question people ask in chat | INC-1 | S | ready |
    | 2 | FEAT-2 | feature | `roster check`: validate the roster file and report gaps | a hand-edited JSON file breaks silently (ADR-002 Harder) | INC-1 | S | ready |
    | 3 | CHORE-1 | chore | coverage tool and import-linter contract | the quality bar measures nothing yet | INC-1 | S | ready |

    ## Parked
    | Id | Title | Why parked | Revisit when |
    | --- | --- | --- | --- |
    | FEAT-9 | swaps between two people | needs a write path and a locking story | ADR-002 is superseded |
    """))


def _build_log(run: DryRun, entries: list[str], test_changes: str = "", deviations: str = "", suite: str = "pass") -> None:
    run.write("implementer", f"{W}/{INC}/40-build.md", dedent(f"""
    <!-- concordia: kind=build schema=1 -->
    # {INC} · Build log

    ## Task log
    """) + "\n".join(entries) + dedent(f"""

    ## Test changes for review
    | Test | Change | Reason |
    | --- | --- | --- |
    {test_changes}
    ## Deviations summary
    | Task | Plan said | Built instead | Why | Design impact |
    | --- | --- | --- | --- | --- |
    {deviations}
    ## Suite status at hand-over
    - `concordia cap run test`: {suite} · lint: pass · typecheck: n.a. · coverage on changed files: unmeasured

    ## Blocked or stopped
    """))


ENTRY_T1 = dedent("""
    ### T-1 · Scaffold the package, test layout and real capabilities
    - **Track:** 1 · **Agent:** scaffolder · **Worktree:** (dry run: item branch)
    - **Failing test observed:** `concordia cap run test` → `No module named roster` (before the scaffold)
    - **Commits:** `chore(INC-1): scaffold package and test layout (Task: T-1, AC-3)`
    - **Files touched:** pyproject.toml, src/roster/__init__.py, tests/test_smoke.py
    - **Deviations from plan:** none
    - **Requests to other roles:** none
    """)
ENTRY_T2_T3_TESTS = dedent("""
    ### T-2 · `--health` entry point (tests)
    - **Track:** 1 · **Agent:** test-engineer · **Worktree:** (dry run: item branch)
    - **Failing test observed:** `concordia cap run test-changed` → `test_ac_1_health_prints_ok ... FAIL: No module named roster.__main__` — marked `expectedFailure` (reason T-2) for hand-over
    - **Commits:** `test(INC-1): acceptance tests for AC-1 and AC-2 (Task: T-2, T-3)`
    - **Files touched:** tests/test_cli.py, tests/test_roster.py
    - **Deviations from plan:** none
    - **Requests to other roles:** implementer: expose `who(entries, day)` and `load(path)` as the plan names them

    ### T-3 · `who <date>` (tests)
    - **Track:** 1 · **Agent:** test-engineer · **Worktree:** (dry run: item branch)
    - **Failing test observed:** `concordia cap run test-changed` → `test_ac_2_who_names_the_person_on_call ... FAIL: cannot import name 'who'` — marked `expectedFailure` (reason T-3)
    - **Commits:** (same commit as T-2 tests)
    - **Files touched:** tests/test_roster.py
    - **Deviations from plan:** none
    - **Requests to other roles:** none
    """)
ENTRY_T2_T3_IMPL = dedent("""
    ### T-2 · `--health` entry point
    - **Track:** 1 · **Agent:** implementer · **Worktree:** (dry run: item branch)
    - **Failing test observed:** marker removed; `concordia cap run test-changed` → `test_ac_1_health_prints_ok ... FAIL: No module named roster.__main__`
    - **Commits:** `feat(INC-1): --health entry point (Task: T-2, AC-1)`
    - **Files touched:** src/roster/__main__.py, tests/test_cli.py
    - **Deviations from plan:** none
    - **Requests to other roles:** none

    ### T-3 · `who <date>` over a JSON roster
    - **Track:** 1 · **Agent:** implementer · **Worktree:** (dry run: item branch)
    - **Failing test observed:** marker removed; `concordia cap run test-changed` → `test_ac_2_who_names_the_person_on_call ... FAIL: cannot import name 'who'`
    - **Commits:** `feat(INC-1): who <date> over roster.json (Task: T-3, AC-2)`
    - **Files touched:** src/roster/roster.py, src/roster/store.py, src/roster/__main__.py, tests/test_roster.py
    - **Deviations from plan:** none
    - **Requests to other roles:** none
    """)
ENTRY_LOOP = dedent("""
    ### T-3 · `who <date>` (verify loop 1: AC-2 end date)
    - **Track:** 1 · **Agent:** implementer · **Worktree:** (dry run: item branch)
    - **Failing test observed:** new unit test `test_ac_2_last_day_is_inclusive` → `AssertionError: None != 'Anna'`
    - **Commits:** `fix(INC-1): the roster end date is inclusive (Task: T-3, AC-2)`
    - **Files touched:** src/roster/roster.py, tests/test_roster.py
    - **Deviations from plan:** none
    - **Requests to other roles:** none
    """)


def inc_scaffolder(run: DryRun, attempt: int) -> None:
    gi = run.root / ".gitignore"
    run.write("scaffolder", ".gitignore", gi.read_text() + "__pycache__/\n*.pyc\n")
    run.write("scaffolder", "pyproject.toml", dedent("""
    [project]
    name = "roster"
    version = "0.0.0"
    description = "Who is on call this week"
    requires-python = ">=3.10"
    dependencies = []

    [tool.setuptools.packages.find]
    where = ["src"]
    """))
    run.write("scaffolder", "src/roster/__init__.py", '"""roster: who is on call this week."""\n__version__ = "0.0.0"\n')
    run.write("scaffolder", "tests/test_smoke.py", dedent("""
    import unittest
    from pathlib import Path


    class SmokeTest(unittest.TestCase):
        def test_ac_3_suite_has_both_levels(self):
            tests = {p.name for p in Path(__file__).parent.glob("test_*.py")}
            self.assertIn("test_smoke.py", tests)  # the CLI-level and unit-level files arrive with T-2 and T-3

        def test_package_imports(self):
            import roster
            self.assertTrue(roster.__version__)
    """))
    _build_log(run, [ENTRY_T1])
    run.commit("chore(INC-1): scaffold package and test layout\n\nTask: T-1, AC-3")


def inc_test_engineer(run: DryRun, attempt: int) -> None:
    run.write("test-engineer", "tests/test_cli.py", dedent("""
    import json
    import os
    import subprocess
    import sys
    import tempfile
    import unittest
    from pathlib import Path

    SRC = str(Path(__file__).resolve().parents[1] / "src")


    def cli(*args, cwd=None):
        env = {**os.environ, "PYTHONPATH": SRC}
        return subprocess.run([sys.executable, "-m", "roster", *args], capture_output=True, text=True, env=env, cwd=cwd, timeout=10)


    class CliTest(unittest.TestCase):
        @unittest.expectedFailure  # T-2
        def test_ac_1_health_prints_ok(self):
            cp = cli("--health")
            self.assertEqual((cp.returncode, cp.stdout.strip()), (0, "ok"))

        @unittest.expectedFailure  # T-3
        def test_ac_2_who_via_cli_and_nobody_exits_1(self):
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "roster.json"
                p.write_text(json.dumps([{"name": "Anna", "start": "2026-11-10", "end": "2026-11-16"}]))
                self.assertEqual((cli("who", "2026-11-12", "--file", str(p)).returncode), 0)
                cp = cli("who", "2026-12-01", "--file", str(p))
                self.assertEqual((cp.returncode, cp.stdout.strip()), (1, "nobody"))
    """))
    run.write("test-engineer", "tests/test_roster.py", dedent("""
    import unittest
    from datetime import date


    class WhoTest(unittest.TestCase):
        @unittest.expectedFailure  # T-3
        def test_ac_2_who_names_the_person_on_call(self):
            from roster.roster import Entry, who
            entries = [Entry("Anna", date(2026, 11, 10), date(2026, 11, 16)), Entry("Bo", date(2026, 11, 17), date(2026, 11, 23))]
            self.assertEqual(who(entries, date(2026, 11, 12)), "Anna")
            self.assertEqual(who(entries, date(2026, 11, 20)), "Bo")
            self.assertIsNone(who(entries, date(2026, 12, 1)))
    """))
    _build_log(run, [ENTRY_T1, ENTRY_T2_T3_TESTS])
    run.commit("test(INC-1): acceptance tests for AC-1 and AC-2\n\nTask: T-2, T-3")


def _roster_py(inclusive_end: bool) -> str:
    cmp = "<=" if inclusive_end else "<"
    return dedent(f"""
    \"\"\"Domain: who is on call on a given day.\"\"\"
    from __future__ import annotations

    from dataclasses import dataclass
    from datetime import date


    class RosterError(ValueError):
        pass


    @dataclass(frozen=True)
    class Entry:
        name: str
        start: date
        end: date  # inclusive (OQ-1)

        def covers(self, day: date) -> bool:
            return self.start <= day {cmp} self.end


    def who(entries: list[Entry], day: date) -> str | None:
        for e in entries:
            if e.covers(day):
                return e.name
        return None
    """)


def inc_implementer(run: DryRun, attempt: int) -> None:
    if attempt == 1:
        run.write("implementer", "src/roster/roster.py", _roster_py(inclusive_end=False))   # the boundary bug the verifier will find
        run.write("implementer", "src/roster/store.py", dedent("""
        \"\"\"Store: the roster is one JSON file (ADR-002).\"\"\"
        from __future__ import annotations

        import json
        from datetime import date
        from pathlib import Path

        from roster.roster import Entry, RosterError


        def load(path: Path) -> list[Entry]:
            try:
                raw = json.loads(Path(path).read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                raise RosterError(f"cannot read roster {path}: {e}") from None
            if not isinstance(raw, list):
                raise RosterError("roster must be a list of entries")
            try:
                return [Entry(str(r["name"]), date.fromisoformat(r["start"]), date.fromisoformat(r["end"])) for r in raw]
            except (KeyError, TypeError, ValueError) as e:
                raise RosterError(f"bad entry: {e}") from None
        """))
        run.write("implementer", "src/roster/__main__.py", dedent("""
        \"\"\"CLI edge: parse, load, answer, exit code. Domain errors become messages here and nowhere else.\"\"\"
        from __future__ import annotations

        import argparse
        import sys
        from datetime import date
        from pathlib import Path

        from roster.roster import RosterError, who
        from roster.store import load


        def main(argv: list[str] | None = None) -> int:
            ap = argparse.ArgumentParser(prog="roster")
            ap.add_argument("--health", action="store_true")
            sub = ap.add_subparsers(dest="cmd")
            w = sub.add_parser("who")
            w.add_argument("day", type=date.fromisoformat)
            w.add_argument("--file", type=Path, default=Path("roster.json"))
            a = ap.parse_args(argv)
            if a.health:
                print("ok")
                return 0
            if a.cmd == "who":
                try:
                    name = who(load(a.file), a.day)
                except RosterError as e:
                    print(str(e), file=sys.stderr)
                    return 2
                print(name or "nobody")
                return 0 if name else 1
            ap.print_usage()
            return 2


        if __name__ == "__main__":
            raise SystemExit(main())
        """))
        for f in ("tests/test_cli.py", "tests/test_roster.py"):
            p = run.root / f
            p.write_text(re.sub(r"\n\s*@unittest\.expectedFailure  # T-\d\n", "\n", p.read_text()))   # markers removed as each task lands
        _build_log(run, [ENTRY_T1, ENTRY_T2_T3_TESTS, ENTRY_T2_T3_IMPL])
        run.commit("feat(INC-1): --health entry point\n\nTask: T-2, AC-1")
        run.commit("feat(INC-1): who <date> over roster.json\n\nTask: T-3, AC-2")
    else:
        run.write("implementer", "src/roster/roster.py", _roster_py(inclusive_end=True))
        p = run.root / "tests/test_roster.py"
        p.write_text(p.read_text() + dedent("""

            def test_ac_2_last_day_is_inclusive(self):
                from roster.roster import Entry, who
                self.assertEqual(who([Entry("Anna", date(2026, 11, 10), date(2026, 11, 16))], date(2026, 11, 16)), "Anna")
                self.assertIsNone(who([Entry("Anna", date(2026, 11, 10), date(2026, 11, 16))], date(2026, 11, 17)))
        """).replace("\n    ", "\n    ", 1))
        _build_log(run, [ENTRY_T1, ENTRY_T2_T3_TESTS, ENTRY_T2_T3_IMPL, ENTRY_LOOP],
                   test_changes="| tests/test_roster.py | added `test_ac_2_last_day_is_inclusive` | verify loop 1: the boundary the acceptance test did not pin |\n")
        run.commit("fix(INC-1): the roster end date is inclusive\n\nTask: T-3, AC-2")


def inc_verifier(run: DryRun, attempt: int) -> None:
    import subprocess, sys  # noqa: E401
    env = {"PYTHONPATH": "src", "PATH": "/usr/bin:/bin:/usr/local/bin"}
    roster = run.root / "docs/concordia/work/INC-1/evidence/roster.json"
    roster.parent.mkdir(parents=True, exist_ok=True)
    roster.write_text('[{"name": "Anna", "start": "2026-11-10", "end": "2026-11-16"}]')
    probes = {}
    for label, args in {"health": ["--health"], "mid": ["who", "2026-11-12", "--file", str(roster)],
                        "last": ["who", "2026-11-16", "--file", str(roster)], "none": ["who", "2026-12-01", "--file", str(roster)]}.items():
        cp = subprocess.run([sys.executable, "-m", "roster", *args], cwd=run.root, env=env, capture_output=True, text=True, timeout=10)
        probes[label] = (cp.returncode, cp.stdout.strip())
        (roster.parent / f"ac-probe-{label}.txt").write_text(f"$ python -m roster {' '.join(args)}\\n{cp.stdout}{cp.stderr}exit {cp.returncode}\\n")
    suite = subprocess.run("PYTHONPATH=src python3 -m unittest discover -s tests -q", shell=True, cwd=run.root, capture_output=True, text=True)
    ac1 = "pass" if probes["health"] == (0, "ok") else "fail"
    ac2 = "pass" if probes["mid"] == (0, "Anna") and probes["last"] == (0, "Anna") and probes["none"] == (1, "nobody") else "fail"
    ac3 = "pass" if suite.returncode == 0 and (run.root / "tests/test_cli.py").exists() and (run.root / "tests/test_roster.py").exists() else "fail"
    fails = [a for a, v in (("AC-1", ac1), ("AC-2", ac2), ("AC-3", ac3)) if v == "fail"]
    detail = ""
    if ac2 == "fail":
        detail = dedent(f"""
        ### AC-2
        - **Criterion says:** Anna on call from 2026-11-10 to 2026-11-16 inclusive; `who 2026-11-16` prints `Anna`
        - **Observed:** `who 2026-11-16` → exit {probes['last'][0]}, `{probes['last'][1]}`; `who 2026-11-12` → `Anna` as expected
        - **Reproduce:** write the roster above to roster.json; `python -m roster who 2026-11-16 --file roster.json`
        """)
    run.write("verifier", f"{W}/{INC}/50-verify.md", dedent(f"""
    <!-- concordia: kind=verify schema=1 -->
    # {INC} · Verification

    **Loop:** {attempt} · **Environment(s):** local · **Build:** `{run.repo and __import__('dryrun').git(run.root, 'rev-parse', '--short', 'HEAD')}`

    ## Criteria
    | Id | Verdict | Steps and inputs | Observed | Environment | Evidence |
    | --- | --- | --- | --- | --- | --- |
    | AC-1 | {ac1} | `python -m roster --health` | exit {probes['health'][0]}, stdout `{probes['health'][1]}` | local | `evidence/ac-probe-health.txt` |
    | AC-2 | {ac2} | roster.json with Anna 2026-11-10..16; `who 2026-11-12`, `who 2026-11-16`, `who 2026-12-01` | mid → `{probes['mid'][1]}` ({probes['mid'][0]}); last day → `{probes['last'][1]}` ({probes['last'][0]}); none → `{probes['none'][1]}` ({probes['none'][0]}) | local | `evidence/ac-probe-last.txt`, `evidence/ac-probe-none.txt` |
    | AC-3 | {ac3} | `concordia cap run test` | exit {suite.returncode}; files tests/test_cli.py (CLI level) and tests/test_roster.py (unit) present | local | `evidence/suite.txt` |

    ## Failures in detail
    {block(detail)}
    ## Suite and quality checks
    | Check | Result | Detail |
    | --- | --- | --- |
    | `concordia cap run test` | {"pass" if suite.returncode == 0 else "fail"} | {(suite.stderr.strip().splitlines() or ["ok"])[-1]} |
    | `e2e` | n/a | not configured for v0.1 |
    | Public API diff (refactor) | n/a | |
    | Performance vs budget (refactor) | n/a | |
    | Coverage on changed files | unmeasured | no coverage tool (quality-bar.md) |

    ## Observations outside the criteria
    - `who` with a malformed date prints an argparse usage error and exits 2; no criterion covers the message text.

    ## Summary
    Pass: {3 - len(fails)} · Fail: {len(fails)} · Blocked: 0

    VERDICT: {"pass" if not fails else f"fail ({len(fails)} criteria)"}
    """))
    (roster.parent / "suite.txt").write_text(suite.stdout + suite.stderr)


def _review(run: DryRun, parts: dict) -> None:
    code = parts.get("code-reviewer", "pending")
    sec = parts.get("security-architect", "pending")
    design = parts.get("design-reviewer", "pending")
    run.write("code-reviewer", f"{W}/{INC}/60-review.md", dedent(f"""
    <!-- concordia: kind=review schema=1 -->
    # {INC} · Review

    **Diff:** `git diff main...HEAD` · **Loop:** 1

    ## Code review
    ### Findings
    | Id | File:line | Severity | Concerns (T-n / D-n) | Problem | Why it matters | Smallest fix | Status |
    | --- | --- | --- | --- | --- | --- | --- | --- |
    | F-1 | src/roster/__main__.py:14 | nit | T-2 | `--health` is a flag beside subcommands | `roster --health who …` parses oddly | make `health` a subcommand in v0.2 | open |

    ### Conformance to design
    {code}

    ### Tests
    Acceptance tests name their criteria; the verify loop added the boundary test the plan's loop-risk note predicted.

    VERDICT: approve · blocker 0 · major 0 · minor 0 · nit 1

    ## Security review
    ### Findings
    | Id | File:line | Severity | Category / CWE | Threat-model row | Exploit sketch | Smallest fix | Status |
    | --- | --- | --- | --- | --- | --- | --- | --- |

    ### Audit
    | Source | Finding | Severity | Disposition |
    | --- | --- | --- | --- |
    | dependency audit | no dependencies | — | — |
    | secret scan | clean | — | — |

    {sec}

    VERDICT: approve · blocker 0 · major 0 · minor 0

    ## Design review
    ### Strongest objection
    {design}
    ### Further objections
    None.
    ### What would change my mind
    A second team adopting the file: then ADR-002's single-writer consequence becomes a defect.
    ### Defects
    | Id | Severity | Defect | Smallest fix |
    | --- | --- | --- | --- |
    ### Disagreements (no verdict weight)
    None.
    VERDICT: approve

    ## Re-check log
    | Loop | Reviewer | Findings re-checked | Resolved | Open | Regressed |
    | --- | --- | --- | --- | --- | --- |

    ## Observations outside the diff
    - `tests/test_smoke.py::test_ac_3_suite_has_both_levels` asserts on file names; a stronger AC-3 check would count tests per level.
    """))


def inc_review_role(role: str):
    texts = {"code-reviewer": "As designed: `roster.roster` imports only the stdlib; the CLI edge owns exit codes; the store is the only `open(`.",
             "security-architect": "Security baseline as built: `json.load` only, no network or subprocess imports outside tests; controls table holds.",
             "design-reviewer": "The architecture as built matches the authored one: one container, one module, the walking skeleton's four steps all present."}

    def stub(run: DryRun, attempt: int) -> None:
        run.review_parts = getattr(run, "review_parts", {})
        run.review_parts[role] = texts[role]
        _review(run, run.review_parts)
    return stub


def inc_docs_writer(run: DryRun, attempt: int) -> None:
    run.write("docs-writer", "README.md", dedent("""
    # roster

    Who is on call this week, from the shell, from the `roster.json` the team already keeps.

    ## Setup
    Python 3.10 or newer, nothing else: `PYTHONPATH=src python -m roster --health` prints `ok`.

    ## Usage
    - `python -m roster who 2026-11-16` — prints the name, exit 0; prints `nobody` and exits 1 when no entry covers the day.
    - `--file path/to/roster.json` — the roster to read (default `./roster.json`).

    ## Roster file
    A JSON list of entries; end dates are inclusive:

        [{"name": "Anna", "start": "2026-11-10", "end": "2026-11-16"}]
    """))


def _release_md(run: DryRun, actions: list[tuple[str, str]], pr: str = "") -> None:
    rows_ = "\n".join(f"| {a} | {t} | terminal (dry run) | {x} | {rid} | {res} |" for a, t, x, rid, res in
                      [(a, "requested", "", "", "pending") if res == "" else (a, "requested", "executed", "dryrun", res) for a, res in actions])
    run.write("release-manager", f"{W}/{INC}/70-release.md", dedent(f"""
    <!-- concordia: kind=release schema=1 -->
    # {INC} · Release

    ## Version
    | Previous | New | Rule (conventions.md) | Why this bump |
    | --- | --- | --- | --- |
    | 0.0.0 | 0.1.0 | first release of the horizon's v0.1 | the walking skeleton ships |

    ## Changelog entry
    ### 0.1.0 — 2026-11-16
    - `roster --health` and `roster who <date> --file roster.json` (INC-1, AC-1..AC-3).

    ## Migration and rollback
    | Step | Command or action | Reversible by | Verified in |
    | --- | --- | --- | --- |
    | none | no data; the roster file is the team's | — | — |

    ## Pull request
    - **URL:** {pr or "pending"} · **Labels:** gate:merge · **Required checks:** green · **Review:** approved via /concordia:gate

    ## Actions
    | Action | Requested at | Surface | Executed at | Run id | Result |
    | --- | --- | --- | --- | --- | --- |
    {block(rows_)}

    ## Staging
    - **URL:** none for v0.1 · **Health:** n/a · **Smoke:** n/a (no staging environment; charter) · **Verified at:** n/a

    ## Production plan
    | Item | Value |
    | --- | --- |
    | Window | n/a: no production environment in v0.1 |
    | Health check | n/a |
    | Rollback trigger | n/a |
    | Rollback command | n/a |
    | On call | Novus |

    ## Post-deploy
    - **Health at +5 min:** n/a · **Smoke on production:** n/a · **Rollback executed:** no
    """))


def inc_release_manager(action: str):
    def stub(run: DryRun, attempt: int) -> None:
        run.release_actions = getattr(run, "release_actions", [])
        if action == "version":
            p = run.root / "pyproject.toml"
            run.write("release-manager", "pyproject.toml", p.read_text().replace('version = "0.0.0"', 'version = "0.1.0"'))
            run.write("release-manager", "src/roster/__init__.py", '"""roster: who is on call this week."""\n__version__ = "0.1.0"\n')
            run.write("release-manager", "CHANGELOG.md", "# Changelog\n\n## 0.1.0 — 2026-11-16\n- `roster --health` and `roster who <date>` (INC-1).\n")
        else:
            run.release_actions.append((action, ""))
        done = [(a, r) for a, r in run.release_actions]
        _release_md(run, done, pr="#1 (dry run)" if any(a == "pr" for a, _ in done) else "")
    return stub


def inc_retro(run: DryRun, attempt: int) -> None:
    st = run.state
    c = run.repo and __import__("concordia_engine").cost_summary(run.repo, INC)
    stage_rows = "\n".join(f"| {s} | — | — | {v['attempts'] - 1} | {v['tokens']:,} | {v['usd']:.2f} |" for s, v in c["by_stage"].items())
    run.write("retro-analyst", f"{W}/{INC}/80-learn.md", dedent(f"""
    <!-- concordia: kind=learn schema=1 -->
    # {INC} · Retro

    ## Timeline
    | Stage | Started | Duration | Loops | Tokens | Est. cost (at API list) |
    | --- | --- | --- | --- | --- | --- |
    {block(stage_rows)}
    | **Total** | | | {sum(st['loops'].values())} | {c['tokens']:,} | {c['usd']:.2f} vs budget: {round(100 * c['tokens'] / 2500000)} % |

    ## Loops and rejections
    | Event | What happened | Stage that should have caught it | Missing check |
    | --- | --- | --- | --- |
    | design gate reject 1 | ADR-002 had no consequence for concurrent edits of the roster file | design | design-reviewer rubric: "every store decision states its concurrency story, even if it is 'one writer'" |
    | verify loop 1 (AC-2 fail: last day returned nobody) | the acceptance test used a mid-range date; the plan's loop-risk note predicted exactly this boundary | build (test-engineer) | tdd skill self-check: "a criterion with a range has a test on each edge" |

    ## Cost
    - By loop: the verify loop cost one implementer and one verifier run; the design rejection one architect, one security-architect and one design-reviewer run.
    - By tier: judgment {round(100 * sum(v['tokens'] for k, v in c['by_stage'].items() if k in ('frame', 'design', 'plan', 'review', 'learn')) / max(c['tokens'], 1))} % · execution the rest · cheap 0 %
    - Cost of gate rejections (re-runs they caused): the design re-run
    - Tier downgrade candidates (only stages with no blocker findings): none yet (one item)

    ## Proposals
    | Id | Class | Proposal (exact text or diff) | Evidence from this item | Target file |
    | --- | --- | --- | --- | --- |
    | P-1 | engine | tdd skill, Self-check: add "a criterion with a date, size or count range has a test on each edge of the range" | 50-verify.md loop 1; 30-plan.md Loop risk | concordia-engine/skills/tdd/SKILL.md |
    | P-2 | engine | design-reviewer, Expertise: add "a store decision with no concurrency statement is an objection, not a question" | gates/GATE-design.md attempt 1 | concordia-engine/agents/design-reviewer.md |
    | P-3 | baseline | quality-bar.md Coverage policy: measure with `coverage` once the CHORE-1 tool lands; threshold 80 % | 50-verify.md coverage unmeasured | docs/concordia/baseline/quality-bar.md |

    ## Memory promotions
    | From | To | Note |
    | --- | --- | --- |
    | episodic | role notes (`test-engineer/MEMORY.md`) | roster: pin both edges of every date range |
    | role notes | baseline proposal | none yet |

    ## Open questions for the owner
    - Accept P-1 and P-2 as engine issues?
    """))


def inc_charter_from_frame(run: DryRun, frame: str) -> str:
    """on_complete.promote_frame_to_charter, performed by the dry run until `concordia complete` exists."""
    import concordia_engine as ce
    sec = lambda h: ce.section(frame, h)  # noqa: E731  (the section body, heading excluded)
    gate = next((e for e in reversed(ce.ledger_read(run.repo, INC)) if e["event"] == "gate.decided" and e["data"]["gate"] == "baseline"), None)
    return dedent(f"""
    <!-- concordia: kind=charter schema=1 -->
    # Charter

    <!-- Canonical. Changed only through a proposal approved at the baseline gate. Promoted from INC-1/10-frame.md. -->

    **Approved:** 2026-11-16 · **Baseline gate event:** {gate['hash'][:12] if gate else 'pending'}

    ## Vision
    {block(sec('Vision').strip())}

    ## Users
    {block(sec('Users').strip())}

    ## Horizon
    {block(sec('Horizon').strip())}

    ## Non-goals
    {block(sec('Non-goals').strip())}

    ## Constraints
    {block(sec('Constraints').strip())}

    ## Success metrics
    {block(sec('Success metrics').strip())}

    ## Environments and ownership
    | Role | Person or system |
    | --- | --- |
    | Gate approver(s) | Novus |
    | Production deploy reviewer | n/a for v0.1 |
    | On call | Novus |
    | Staging | none |
    | Production | none |

    ## Change log
    | Date | Proposal | Change |
    | --- | --- | --- |
    | 2026-11-16 | INC-1 | promoted from the inception frame at the baseline gate |
    """)


def inception_run(keep: Path | None = None, verbose: bool = False, memory: str | None = None) -> DryRun:
    stubs = {
        "analyst": inc_analyst, "architect": inc_architect, "security-architect": inc_security_architect,
        ("design", "design-reviewer"): inc_design_reviewer_stage, "planner": inc_planner,
        "scaffolder": inc_scaffolder, "test-engineer": inc_test_engineer, "implementer": inc_implementer, "verifier": inc_verifier,
        ("review", "design-reviewer"): inc_review_role("design-reviewer"), ("review", "security-architect"): inc_review_role("security-architect"),
        ("review", "code-reviewer"): inc_review_role("code-reviewer"),
        ("release", "docs-writer", "docs"): inc_docs_writer,
        **{("release", "release-manager", a): inc_release_manager(a) for a in ("version", "push", "pr", "merge", "tag", "deploy-staging", "deploy-prod")},
        "retro-analyst": inc_retro, "charter_from_frame": inc_charter_from_frame,
    }
    decisions = {"design": ["reject:ADR-002 says nothing about two people editing roster.json at once; state the consequence or choose a store with locking", "approve"]}
    return DryRun("empty", "inception", INC, "Roster: who is on call this week; stdlib Python CLI; one JSON file; one part-time maintainer",
                  stubs, decisions, keep=keep, verbose=verbose, memory=memory)


# =============================================================================== discovery · DISC-1
DISC = "DISC-1"


def disc_analyst(run: DryRun, attempt: int) -> None:
    run.write("analyst", f"{W}/{DISC}/10-frame.md", dedent(f"""
    <!-- concordia: kind=frame-discovery schema=1 -->
    # {DISC} · Discovery frame

    ## Why now
    The billing service is about to take its first feature in a year (per-country invoice numbering) and nobody
    trusts the test suite or the module boundaries enough to touch `tax.py`.

    ## What the owner already knows
    | Claim | Confidence | Source |
    | --- | --- | --- |
    | Only the invoice module has tests | high | README, "Known rough edges" |
    | `tax` and `invoice` import each other | high | README; the author remembers adding it |
    | docs/ARCHITECTURE.md is stale | high | it names modules that no longer exist |
    | There is no linter; CI runs tests only | medium | README; CI file not read yet |

    ## Areas of concern
    - The import cycle between `tax` and `invoice`: any boundary rule must name it or it will be "fixed" by accident.
    - Customer data (names, emails) in `customers.py` with no classification.

    ## Existing documentation
    | Document | Location | Trust (current / stale / unknown) |
    | --- | --- | --- |
    | README | `README.md` | current |
    | Architecture page | `docs/ARCHITECTURE.md` | stale |
    | CI definition | `.github/workflows/ci.yml` | current |

    ## Required outcome
    A baseline whose module map matches the tree, whose capabilities all execute, and a remediation plan whose first
    chores make `doctor` green: a real lint command and tests for `tax`.

    ## Acceptance criteria (discovery outcome)
    | Id | Given | When | Then |
    | --- | --- | --- | --- |
    | AC-1 | the inferred `capabilities.yaml` | `concordia doctor` runs | every required command exits 0 and `audit` is not a no-op |
    | AC-2 | the suite after remediation | `concordia cap run test` runs twice | both runs pass with the same number of tests, and `tax` has at least one test |
    | AC-3 | `architecture.md` | each module-map row is read | its Evidence path exists in the tree |

    ## Open questions
    | Id | Question | Recommended answer | Status |
    | --- | --- | --- | --- |
    | OQ-1 | Keep the camelCase customer API for the shop backend? | **Yes for now**: list it as a contradiction, decide at the baseline gate, migrate in a chore | open |
    """))


def _module_graph(root: Path) -> dict[str, dict]:
    """A real, if small, inference: modules from the package's files, dependencies from their imports."""
    pkg = next(p for p in (root / "src").iterdir() if p.is_dir())
    mods = {}
    for f in sorted(pkg.glob("*.py")):
        if f.name == "__init__.py":
            continue
        tree = ast.parse(f.read_text(encoding="utf-8"))
        deps = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == pkg.name:
                deps |= {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith(pkg.name + "."):
                deps.add(node.module.split(".")[1])
        camel = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and re.search(r"[a-z][A-Z]", n.name)]
        text = f.read_text(encoding="utf-8").lower()
        flagged = [k for k, words in {"pii": ("email", "customer"), "payments": ("charge", "card"), "secrets": ("secret", "token")}.items() if any(w in text for w in words)]
        mods[f.stem] = {"path": f"src/{pkg.name}/{f.name}", "deps": sorted(deps - {f.stem}), "camel": camel, "flagged": flagged, "pkg": pkg.name}
    return mods


def disc_architect(run: DryRun, attempt: int) -> None:
    mods = _module_graph(run.root)
    cycles = sorted({tuple(sorted((a, b))) for a, m in mods.items() for b in m["deps"] if a in mods.get(b, {}).get("deps", [])})
    camel_files = [m["path"] for m in mods.values() if m["camel"]]
    pkg = next(iter(mods.values()))["pkg"]
    rows_ = "\n".join(f"| {name} | `{m['path']}` | @shop-backend | {', '.join(m['deps']) or '—'} | {', '.join(m['flagged']) or 'no'} | {m['path']} | high |" for name, m in mods.items())
    run.write("architect", f"{B}/architecture.md", dedent(f"""
    <!-- concordia: kind=architecture schema=1 -->
    # Architecture

    **Mode:** inferred · **Approved:** pending the baseline gate

    ## Context
    One Python package, `{pkg}`, imported by the shop backend (not in this repository) and run from the shell through
    `python -m {pkg}.cli`. No database, no network: customers are a hard-coded table, invoice numbers are per process.

    ## Containers
    | Container | Responsibility | Technology (ADR) | Runs where | Evidence | Confidence |
    | --- | --- | --- | --- | --- | --- |
    | library | invoices, VAT, customer lookup for the shop backend | Python package, stdlib only (ADR-001) | inside the shop backend process | pyproject.toml | high |
    | cli | `--health` and `--invoice` from the shell | `python -m {pkg}.cli` (ADR-001) | operator shells | src/{pkg}/cli.py | high |

    ## Module map
    | Module | Paths | Owner | Depends on | Flagged (auth / PII / payments / network / secrets) | Evidence | Confidence |
    | --- | --- | --- | --- | --- | --- | --- |
    {block(rows_)}

    ## Boundaries and rules
    | Rule | Enforced by | Evidence | Confidence |
    | --- | --- | --- | --- |
    | `cli` is the only module that reads `sys.argv` or prints | nothing yet (review) | grep: `print(` only in cli.py | high |
    | No import cycles between modules | nothing yet; violated today by {', '.join(' ↔ '.join(c) for c in cycles) or 'none'} | import statements (see Known gaps) | high |

    ## Data ownership
    | Data | Owning module | Store | Classification | Retention |
    | --- | --- | --- | --- | --- |
    | Customer records (name, country, email) | customers | hard-coded dict in `src/{pkg}/customers.py` | confidential (PII) | until the shop backend owns them |
    | Invoice numbers | invoice | process memory (`_counter`) | internal | lost at restart (Known gaps) |

    ## Integration points
    | External system | Direction | Protocol | Contract location | Failure mode handled |
    | --- | --- | --- | --- | --- |
    | shop backend | inbound (imports `{pkg}.invoice`) | Python API | none written; the public functions of invoice.py | none |

    ## Cross-cutting concerns
    | Concern | Where | Rule |
    | --- | --- | --- |
    | errors | `tax.rate` raises `ValueError` for an unknown country; `customers` raises `KeyError` | inconsistent; a chore should pick one error type |
    | money | all modules | integers in cents; VAT rounded with `round()` (banker's rounding: a correctness question for a chore) |

    ## Walking skeleton (inception only)
    Not applicable: inferred baseline.

    ## Known gaps and debt (inferred baselines)
    | Gap | Impact | Remediation item |
    | --- | --- | --- |
    | Import cycle {', '.join(' ↔ '.join(c) for c in cycles) or '(none found)'} | any refactor of `tax` drags `invoice` along; import order matters at startup | CHORE-2 |
    | Only `invoice` has tests | `tax` rates and rounding are unprotected | CHORE-1 |
    | No lint command; CI runs tests only | style and dead imports drift | CHORE-1 |
    | Invoice numbers live in process memory | duplicates across processes | FEAT-1 (per-country numbering) must own this |
    | camelCase API in {', '.join(camel_files)} | two naming conventions in one package | OQ-1, CHORE-3 |

    ## Decision log
    See `adr/`. Index:
    | ADR | Title | Status |
    | --- | --- | --- |
    | ADR-001 | Standard-library Python package with unittest | inferred |
    | ADR-002 | Money as integer cents, VAT rounded half-even | inferred |
    """))
    run.write("architect", f"{B}/adr/ADR-001.md", dedent(f"""
    <!-- concordia: kind=adr schema=1 -->
    # ADR-001 · Standard-library Python package with unittest

    **Status:** inferred
    **Date:** 2026-11-16 · **Item:** DISC-1 · **Deciders:** pending the baseline gate · **Confidence (inferred only):** high

    ## Context
    The package declares no dependencies and its tests use `unittest`; CI runs `make test`. Whether this was a
    decision or an accident is unknown; it has held for the life of the repository.

    ## Decision
    (Inferred) The package stays dependency-free at runtime and tests with `unittest`.

    ## Alternatives considered
    | Alternative | Why not |
    | --- | --- |
    | pytest | not present in any file; adopting it is a chore the owner may still choose |

    ## Consequences
    ### Easier
    - Installs anywhere; the shop backend imports it without a dependency review.
    ### Harder
    - No fixtures or parametrisation; tests for `tax` rates will be verbose.

    ## Evidence (inferred ADRs)
    - `pyproject.toml` (`dependencies = []`), `tests/test_invoice.py` (`import unittest`), `Makefile` target `test`.

    ## Compliance
    `pyproject.toml` dependencies stay empty; review.
    """))
    run.write("architect", f"{B}/adr/ADR-002.md", dedent(f"""
    <!-- concordia: kind=adr schema=1 -->
    # ADR-002 · Money as integer cents, VAT rounded half-even

    **Status:** inferred
    **Date:** 2026-11-16 · **Item:** DISC-1 · **Deciders:** pending the baseline gate · **Confidence (inferred only):** medium

    ## Context
    Every amount in the package is an `int` named `*_cents`; VAT is `round(net * rate / 100)`, which in Python rounds
    half to even. Whether half-even is intended for invoices (most tax rules round half up) is unknown.

    ## Decision
    (Inferred) Amounts are integer cents; VAT rounding is Python's `round`.

    ## Alternatives considered
    | Alternative | Why not |
    | --- | --- |
    | `Decimal` with explicit rounding | not used anywhere; would be the fix if half-up is required |

    ## Consequences
    ### Easier
    - No floating-point drift in totals.
    ### Harder
    - A one-cent disagreement with the tax office is possible on .5 cases; a characterization test should pin today's behaviour first.

    ## Evidence (inferred ADRs)
    - `src/{pkg}/tax.py` (`round(net_cents * rate(country) / 100)`), `src/{pkg}/invoice.py` (`*_cents` everywhere).

    ## Compliance
    Review: no `float` in a money path.
    """))
    contradictions = "\n".join(f"| snake_case functions | camelCase functions | {len(mods) - len(camel_files)} files vs {', '.join(camel_files)} | pending OQ-1 at the baseline gate |" for _ in [0])
    run.write("architect", f"{B}/conventions.md", dedent(f"""
    <!-- concordia: kind=conventions schema=1 -->
    # Conventions

    ## Code
    | Rule | Example | Enforced by (fmt / lint / review) |
    | --- | --- | --- |
    | Money is an `int` in cents; names end in `_cents` | `net_cents`, `vat_cents()` | review |
    | `from __future__ import annotations` at the top of every module | all five modules | review |
    | Modules compile cleanly | `python3 -m compileall -q src tests` | lint (after CHORE-1) |

    ## Layering and dependencies
    Detected: `cli` → `customers`, `invoice`; `invoice` → `tax`; `tax` → `invoice` (cycle). Intended (proposed): `cli`
    on top, `invoice` on `tax` and `customers`, `tax` and `customers` on nothing.

    ## Errors and logging
    | Rule | Enforced by |
    | --- | --- |
    | Detected: `ValueError` for an unknown country, `KeyError` for an unknown customer; no logging anywhere | review (a chore should unify on one error type) |

    ## Testing strategy
    | Level | What belongs here | Location | Naming (must include the AC/INV id) | Runs in |
    | --- | --- | --- | --- | --- |
    | unit | pure functions of each module | `tests/test_<module>.py` | `test_ac_<n>_<slug>` for acceptance, `test_<slug>` otherwise | test-changed |
    | integration | the CLI through `subprocess` | `tests/test_cli.py` (missing) | `test_ac_<n>_<slug>` | test |
    | e2e | none | — | — | e2e |

    ## Branching, commits, versioning
    - Detected: single `main`, no tags; `pyproject.toml` version 0.4.2 with no changelog.
    - Engine defaults from here: branch per item `<kind>/<ID>`; commit `<type>(<ID>): <summary>` with `Task: T-n`; semver; Keep a Changelog.

    ## Documentation
    | What | Where | Updated by |
    | --- | --- | --- |
    | README | `README.md` | docs-writer at release |
    | `docs/ARCHITECTURE.md` | stale; superseded by this baseline | delete in CHORE-3 |

    ## Contradictions found (inferred baselines)
    | Convention A | Convention B | Where each appears | Decision |
    | --- | --- | --- | --- |
    {contradictions}

    ## Change log
    | Date | Proposal | Change |
    | --- | --- | --- |
    """))
    run.write("architect", f"{B}/quality-bar.md", dedent("""
    <!-- concordia: kind=quality-bar schema=1 -->
    # Quality bar

    ## Definition of done
    - [ ] Every acceptance criterion has a passing automated test that names its id, and a verifier pass.
    - [ ] `test`, `lint`, `audit` green locally and in CI.
    - [ ] No open finding above minor.
    - [ ] `40-build.md` lists every deviation from the approved plan with a reason.

    ## Coverage policy
    | Scope | Threshold | Measured by |
    | --- | --- | --- |
    | Changed files | 80 % (proposed; current: unmeasured, no tool) | CHORE-1 adds `coverage` |
    | Whole repo (floor, raised by retro) | unmeasured | |

    ## Review severity scale
    | Severity | Definition | Blocks merge |
    | --- | --- | --- |
    | blocker | Correctness or data-loss risk, security high/critical, undeclared departure from design | yes |
    | major | Defect that will reach users or maintainers soon | yes |
    | minor | Should fix; may ship with an issue | no |
    | nit | Style within conventions | no |

    ## Bug severity
    | Level | Rule | Response |
    | --- | --- | --- |
    | S1 | a wrong total or VAT amount on an issued invoice | hotfix profile |
    | S2 | an invoice cannot be produced for a supported country | bugfix, next release |
    | S3 | wrong error type or message | bugfix |
    | S4 | help text | chore |

    ## Security policy
    | Rule | Threshold |
    | --- | --- |
    | Dependency advisories | none possible today (no dependencies); audit greps for committed keys |
    | Secrets in repo | block always |
    | Flagged modules | customers (PII): security-architect on design, security-reviewer always |

    ## Performance budgets
    | Surface | Metric | Budget | Measured by |
    | --- | --- | --- | --- |
    | `Invoice.gross_cents` | per call | < 1 ms for 100 lines | not measured; propose in CHORE-1 |

    ## Loop budgets
    | Kind | verify → build | review → build |
    | --- | --- | --- |
    | feature | 3 | 2 |
    | bugfix | 3 | 2 |
    | refactor | 2 | 2 |
    | spike | 1 | — |
    | hotfix | 1 | 1 |

    ## Token budgets
    | Kind | Size | Per stage (tokens) | Per item (tokens) |
    | --- | --- | --- | --- |
    | feature | M | 300000 | 1500000 |
    | discovery | L | 400000 | 2500000 |
    | chore | S | 150000 | 500000 |

    ## Change log
    | Date | Proposal | Change |
    | --- | --- | --- |
    """))
    run.write("architect", f"{B}/charter.md", dedent("""
    <!-- concordia: kind=charter schema=1 -->
    # Charter

    <!-- Inferred from README and the frame; gaps are questions for the baseline gate. -->

    **Approved:** pending the baseline gate · **Baseline gate event:** pending

    ## Vision
    The shop issues correct EU VAT invoices for every customer country, from one small library the backend imports.
    (Inferred from README; the owner should confirm.)

    ## Users
    | User | Job to be done | Frequency | Today's alternative |
    | --- | --- | --- | --- |
    | shop backend (service) | price lines, apply VAT, number the invoice | every order | none; this is the only implementation |
    | operator | check a total from the shell | rarely | `python -m billing.cli --invoice` |

    ## Horizon
    | Release | Must | Must not |
    | --- | --- | --- |
    | baseline-v1 | module map, capabilities, chores for lint and tax tests | change any invoice total |
    | 0.5 | per-country invoice numbering (FEAT-1) | a database |

    ## Non-goals
    - Payments and refunds: the shop backend owns them.

    ## Constraints
    | Kind | Constraint | Source |
    | --- | --- | --- |
    | technical | no runtime dependencies (inferred) | pyproject.toml |
    | regulatory | VAT rates per country must match the published ones | gap: no source cited in the code; OQ for the owner |

    ## Success metrics
    | Metric | Baseline | Target | By when |
    | --- | --- | --- | --- |
    | modules with at least one test | 1 of 4 | 4 of 4 | after CHORE-1 |

    ## Environments and ownership
    | Role | Person or system |
    | --- | --- |
    | Gate approver(s) | Novus |
    | Production deploy reviewer | n/a (library; released by the backend) |
    | On call | shop backend on-call (inferred) |
    | Staging | none |
    | Production | none (embedded in the backend) |

    ## Change log
    | Date | Proposal | Change |
    | --- | --- | --- |
    """))
    run.write("architect", f"{B}/capabilities.yaml", dedent(f"""
    # concordia: kind=capabilities schema=1
    # Detected from Makefile and CI; `lint` was "no linter configured" and is made real by CHORE-1 (compileall until a linter lands).
    version: 1
    commands:
      test:           {{ cmd: "PYTHONPATH=src python3 -m unittest discover -s tests -q", timeout_s: 300 }}
      test-changed:   {{ cmd: "PYTHONPATH=src python3 -m unittest discover -s tests -q", required: false }}
      test-one:       {{ cmd: "cd tests && PYTHONPATH=../src python3 -m unittest -q \\"$TEST\\"", required: false }}
      lint:           {{ cmd: "python3 -m compileall -q src tests" }}
      fmt:            {{ cmd: "python3 -m tabnanny ${{FILE:-src}}" }}
      typecheck:      {{ cmd: "echo 'typecheck: not configured' >&2; exit 1", required: false }}
      audit:          {{ cmd: "! grep -rnE 'BEGIN (RSA|EC|OPENSSH) PRIVATE KEY|AKIA[0-9A-Z]{{16}}' src tests" }}
      build:          {{ cmd: "python3 -m compileall -q src" }}
      run:            {{ cmd: "PYTHONPATH=src python3 -m {pkg}.cli --health", required: false }}
      e2e:            {{ cmd: "echo 'e2e: not configured' >&2; exit 1", required: false }}
      migrate:        {{ cmd: "echo 'migrate: not configured' >&2; exit 1", required: false }}
      smoke:          {{ cmd: "PYTHONPATH=src python3 -m {pkg}.cli --health" }}
      deploy-staging: {{ cmd: "echo 'deploy-staging: not configured' >&2; exit 1", ci_only: true }}
      deploy-prod:    {{ cmd: "echo 'deploy-prod: not configured' >&2; exit 1", ci_only: true }}
      rollback:       {{ cmd: "echo 'rollback: not configured' >&2; exit 1", ci_only: true }}
    paths:
      source: [src/**]
      tests: [tests/**]
      docs: [docs/**, README.md]
      generated: []
      protected: []
    modules:
    """) + "".join(f'  - {{ name: {name}, paths: ["{m["path"]}"], owner: "@shop-backend", flagged: [{", ".join(m["flagged"])}] }}\n' for name, m in mods.items())
    + "environments: {}\ncoverage: { tool: \"\", min_changed_files_pct: 80 }\npackages: []\n")


def disc_security_architect(run: DryRun, attempt: int) -> None:
    mods = _module_graph(run.root)
    pii = [n for n, m in mods.items() if "pii" in m["flagged"]]
    run.write("security-architect", f"{B}/security.md", dedent(f"""
    <!-- concordia: kind=security schema=1 -->
    # Security baseline

    **Mode:** inferred · **Approved:** pending the baseline gate

    ## Assets
    | Asset | Classification | Owning module | Where it lives |
    | --- | --- | --- | --- |
    | Customer records (name, country, email) | confidential (PII) | {', '.join(pii) or 'customers'} | hard-coded in source: a gap in itself |
    | VAT rate table | internal | tax | `RATES` in tax.py |

    ## Trust boundaries
    | Boundary | What crosses | Checked how | Evidence | Confidence |
    | --- | --- | --- | --- | --- |
    | shop backend → library | customer ids, line amounts | nothing: amounts are trusted ints | invoice.py has no validation | high |
    | shell → cli | argv | `int()` on the amount; no other check | cli.py | high |

    ## Attackers in scope
    | Attacker | Capability | In scope |
    | --- | --- | --- |
    | a caller passing a negative or absurd amount | wrong invoice | yes: validation is missing (gap) |
    | anyone reading the repository | sees the customer table | yes: PII in source (gap) |

    ## Controls
    | Control | Threat addressed | Where | Verified by |
    | --- | --- | --- | --- |
    | no network, no file writes | exfiltration | the package | review: no `socket`, `urllib`, `open(... 'w')` |
    | audit greps for committed keys | leaked credentials | capabilities `audit` | doctor's no-op check |

    ## Secrets handling
    | Secret | Lives in | Rotated by | Never appears in |
    | --- | --- | --- | --- |
    | none today | — | — | the repository |

    ## Dependencies and supply chain
    | Rule | Enforced by |
    | --- | --- |
    | no runtime dependencies (inferred) | pyproject.toml; review |

    ## Known gaps (inferred baselines)
    | Gap | Impact | Remediation item |
    | --- | --- | --- |
    | PII hard-coded in `customers.py` | every clone holds customer emails | CHORE-4: move to the backend's store or a fixture |
    | no validation of amounts | negative invoices possible | FEAT-1 scope or a chore |

    ## Change log
    | Date | Proposal | Change |
    | --- | --- | --- |
    """))


def disc_verifier_design(run: DryRun, attempt: int) -> None:
    """The verifier's design-stage job in discovery: run the detected capabilities once and spot-check claims."""
    import concordia_engine as ce
    results = {n: ce.cap_result(run.repo, n) for n in ("test", "lint", "audit", "build", "smoke")}
    arch = (run.root / B / "architecture.md").read_text(encoding="utf-8")
    missing = [ce.col(r, "evidence") for r in ce.rows(ce.table_under(arch, "Module map")) if ce.col(r, "evidence") and not (run.root / ce.col(r, "evidence")).exists()]
    run.write("verifier", f"{W}/{DISC}/evidence/capabilities-executed.md", "# Detected capabilities, executed once\n\n" +
              "\n".join(f"- {n}: {'exit 0' if r.get('ok') else 'FAILED ' + str(r.get('rc', r.get('reason')))}" for n, r in results.items()) +
              f"\n\nModule-map evidence paths missing: {missing or 'none'}\n")
    run.must(not missing, f"architect's module map cites files that do not exist: {missing}")


def disc_design_reviewer_stage(run: DryRun, attempt: int) -> None:
    run.write("design-reviewer", f"{W}/{DISC}/evidence/design-review-{attempt}.md", dedent("""
    # Design review of the inferred baseline

    Low-confidence claims ranked by the cost of being wrong:
    1. ADR-002 (medium): half-even VAT rounding. If the tax office expects half-up, every .5 case is a one-cent error on an issued invoice (S1 by the quality bar). Pin with a characterization test before anyone touches tax.py.
    2. Charter constraint "VAT rates match the published ones": no source cited. Ask the owner for the source at the gate.

    VERDICT: approve
    """))


def disc_planner(run: DryRun, attempt: int) -> None:
    run.write("planner", f"{W}/{DISC}/30-plan.md", dedent(f"""
    <!-- concordia: kind=plan schema=1 -->
    # {DISC} · Plan

    ## Size
    | Input | Value |
    | --- | --- |
    | Modules crossed | tax, invoice (tests only) |
    | Files expected | 4 |
    | Data or schema change | no |
    | External contract change | no |
    | Flagged module | no (customers untouched) |
    | **Computed size** | L (discovery default) |
    | **owner override at gate** | |

    ## Tracks
    | Track | File set (globs) | Tasks | Worktree branch |
    | --- | --- | --- | --- |
    | 1 | `tests/**`, `Makefile` | T-1, T-2 | discovery/DISC-1/track-1 |

    ## Tasks
    | Id | Title | Satisfies | Files | Acceptance test | Tier | Track | Depends on | Size |
    | --- | --- | --- | --- | --- | --- | --- | --- | --- |
    | T-1 | Make `lint` real in the Makefile (compileall until a linter is chosen); CI step as a diff for the owner | AC-1 | Makefile, tests/test_harness.py | tests/test_harness.py::test_ac_1_lint_target_is_real | execution | 1 | — | S |
    | T-2 | Characterization tests for `tax`: every rate, unknown country, the .5 rounding case as it behaves today | AC-2 | tests/test_tax.py | tests/test_tax.py::test_ac_2_tax_has_tests_and_suite_is_deterministic | execution | 1 | — | S |

    ## Coverage check
    | Criterion | Tasks |
    | --- | --- |
    | AC-1 | T-1 |
    | AC-2 | T-2 |
    | AC-3 | verified against the baseline, no task |

    ## Order of work
    1. T-1: doctor's first red line is `lint`; nothing else can go green before it. `.github/workflows/ci.yml` is a protected path, so the one-line CI step is left as `evidence/ci-lint.diff` for the owner to apply.
    2. T-2: pins today's behaviour so the chores that follow (CHORE-2 cycle, CHORE-3 naming) are safe.

    ## Loop risk
    No history for this repository. The .5 rounding test may surprise the owner; it asserts current behaviour, not
    correctness, and says so in its name.

    ## Since the last gate
    First request.
    """))
    run.write("planner", f"{B}/backlog.md", dedent("""
    <!-- concordia: kind=backlog schema=1 -->
    # Backlog

    <!-- Remediation first, ordered by the first red doctor line; then the feature the owner is waiting for. -->

    | Order | Id (reserved) | Kind | Title | Why now | Depends on | Size (guess) | Status |
    | --- | --- | --- | --- | --- | --- | --- | --- |
    | 1 | CHORE-1 | chore | coverage tool and a real linter (replace compileall) | the quality bar measures nothing yet | DISC-1 | S | ready |
    | 2 | CHORE-2 | chore | break the tax ↔ invoice import cycle (move the type import behind TYPE_CHECKING) | every refactor of tax drags invoice along | CHORE-1 | S | ready |
    | 3 | CHORE-3 | chore | snake_case the customers API; delete docs/ARCHITECTURE.md | contradiction accepted at the baseline gate (OQ-1) | CHORE-2 | S | ready |
    | 4 | CHORE-4 | chore | move the customer table out of source | PII in every clone (security gap) | — | M | ready |
    | 5 | FEAT-1 | feature | per-country invoice numbering | the owner's next feature; needs a numbering store | CHORE-2 | M | ready |

    ## Parked
    | Id | Title | Why parked | Revisit when |
    | --- | --- | --- | --- |
    | REF-1 | Decimal money with explicit rounding | only if the owner confirms half-up is required (ADR-002) | the owner answers the rounding question |
    """))


def disc_scaffolder(run: DryRun, attempt: int) -> None:
    run.write("scaffolder", "Makefile", dedent("""
    .PHONY: test lint
    test:
    	PYTHONPATH=src python3 -m unittest discover -s tests -q

    lint:
    	python3 -m compileall -q src tests
    """).replace("\n    \t", "\n\t"))
    # .github/workflows/** is a protected path: the guard denies the write, so the change is proposed as a diff
    run.write("scaffolder", f"{W}/{DISC}/evidence/ci-lint.diff", dedent("""
    --- a/.github/workflows/ci.yml
    +++ b/.github/workflows/ci.yml
    @@ -7,4 +7,5 @@ jobs:
         steps:
           - uses: actions/checkout@v4
    +      - run: make lint
           - run: make test
    """))
    run.write("scaffolder", "tests/test_harness.py", dedent("""
    import subprocess
    import unittest
    from pathlib import Path

    ROOT = Path(__file__).resolve().parents[1]


    class HarnessTest(unittest.TestCase):
        def test_ac_1_lint_target_is_real(self):
            text = (ROOT / "Makefile").read_text()
            self.assertNotIn("no linter configured", text)
            self.assertEqual(subprocess.run(["make", "-s", "lint"], cwd=ROOT, capture_output=True).returncode, 0)
    """))
    run.write("scaffolder", "tests/test_tax.py", dedent("""
    import os
    import subprocess
    import sys
    import unittest
    from pathlib import Path

    from billing import tax

    ROOT = Path(__file__).resolve().parents[1]


    class TaxCharacterizationTest(unittest.TestCase):
        \"\"\"Pins today's behaviour (DISC-1, T-2). A failing test here means behaviour changed, not that it was wrong.\"\"\"

        def test_rates_as_of_discovery(self):
            self.assertEqual({c: tax.rate(c) for c in ("PL", "DE", "FR", "NL")}, {"PL": 23, "DE": 19, "FR": 20, "NL": 21})

        def test_unknown_country_raises_value_error(self):
            with self.assertRaises(ValueError):
                tax.rate("XX")

        def test_half_cent_rounds_half_even_today(self):
            self.assertEqual(tax.vat_cents(50, "FR"), 10)   # 10.0
            self.assertEqual(tax.vat_cents(25, "FR"), 5)    # 5.0
            self.assertEqual(tax.vat_cents(2, "PL"), 0)     # 0.46 → 0
            self.assertEqual(tax.vat_cents(50, "DE"), 10)   # 9.5 → 10 (half-even); half-up would also give 10
            self.assertEqual(tax.vat_cents(150, "DE"), 28)  # 28.5 → 28 (half-even); half-up would give 29: ADR-002

        def test_ac_2_tax_has_tests_and_suite_is_deterministic(self):
            if os.environ.get("BILLING_NESTED"):
                self.skipTest("nested run")
            cmd = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"]
            env = {"PYTHONPATH": "src", "PATH": "/usr/bin:/bin", "BILLING_NESTED": "1"}
            runs = [subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=env) for _ in range(2)]
            self.assertTrue(all(r.returncode == 0 for r in runs), runs[0].stderr)
            self.assertEqual(runs[0].stderr.splitlines()[-1], runs[1].stderr.splitlines()[-1])
    """))
    run.write("scaffolder", f"{W}/{DISC}/40-build.md", dedent(f"""
    <!-- concordia: kind=build schema=1 -->
    # {DISC} · Build log

    ## Task log
    ### T-1 · Make `lint` real in the Makefile and CI
    - **Track:** 1 · **Agent:** scaffolder · **Worktree:** (dry run: item branch)
    - **Failing test observed:** `tests/test_harness.py::test_ac_1_lint_target_is_real` → `AssertionError: 'no linter configured' unexpectedly found`
    - **Commits:** `chore(DISC-1): real lint target in Makefile and CI (Task: T-1, AC-1)`
    - **Files touched:** Makefile, tests/test_harness.py
    - **Deviations from plan:** none (the CI step is in `evidence/ci-lint.diff`, as the plan says)
    - **Requests to other roles:** none

    ### T-2 · Characterization tests for `tax`
    - **Track:** 1 · **Agent:** scaffolder · **Worktree:** (dry run: item branch)
    - **Failing test observed:** n/a: characterization tests pass on current code by definition; the .5 case documents half-even rounding
    - **Commits:** `test(DISC-1): characterization tests for tax (Task: T-2, AC-2)`
    - **Files touched:** tests/test_tax.py
    - **Deviations from plan:** none
    - **Requests to other roles:** none

    ## Test changes for review
    | Test | Change | Reason |
    | --- | --- | --- |

    ## Deviations summary
    | Task | Plan said | Built instead | Why | Design impact |
    | --- | --- | --- | --- | --- |

    ## Suite status at hand-over
    - `concordia cap run test`: pass · lint: pass · typecheck: n.a. · coverage on changed files: unmeasured

    ## Blocked or stopped
    """))
    run.commit("chore(DISC-1): real lint target in Makefile\n\nTask: T-1, AC-1")
    run.commit("test(DISC-1): characterization tests for tax\n\nTask: T-2, AC-2")


def disc_verifier(run: DryRun, attempt: int) -> None:
    import subprocess
    import concordia_engine as ce
    ev = run.root / W / DISC / "evidence"
    ev.mkdir(parents=True, exist_ok=True)
    runs = [subprocess.run("PYTHONPATH=src python3 -m unittest discover -s tests -q", shell=True, cwd=run.root, capture_output=True, text=True) for _ in range(2)]
    (ev / "suite-run-1.txt").write_text(runs[0].stdout + runs[0].stderr); (ev / "suite-run-2.txt").write_text(runs[1].stdout + runs[1].stderr)
    same = runs[0].returncode == runs[1].returncode == 0 and runs[0].stderr.splitlines()[-1] == runs[1].stderr.splitlines()[-1]
    rd = ce.doctor(run.repo)
    caps = next(c for c in rd["checks"] if c["check"].startswith("Capabilities"))
    audit = next(c for c in rd["checks"] if c["check"].startswith("audit is not"))
    ac1 = "pass" if caps["result"] == "green" and audit["result"] == "green" else "fail"
    arch = (run.root / B / "architecture.md").read_text(encoding="utf-8")
    missing = [ce.col(r, "evidence") for r in ce.rows(ce.table_under(arch, "Module map")) if ce.col(r, "evidence") and not (run.root / ce.col(r, "evidence")).exists()]
    ac3 = "pass" if not missing else "fail"
    ac2 = "pass" if same and (run.root / "tests/test_tax.py").exists() else "fail"
    fails = [a for a, v in (("AC-1", ac1), ("AC-2", ac2), ("AC-3", ac3)) if v == "fail"]
    run.write("verifier", f"{W}/{DISC}/50-verify.md", dedent(f"""
    <!-- concordia: kind=verify schema=1 -->
    # {DISC} · Verification

    **Loop:** {attempt} · **Environment(s):** local · **Build:** `{__import__('dryrun').git(run.root, 'rev-parse', '--short', 'HEAD')}`

    ## Criteria
    | Id | Verdict | Steps and inputs | Observed | Environment | Evidence |
    | --- | --- | --- | --- | --- | --- |
    | AC-1 | {ac1} | `concordia doctor` | capabilities: {caps['result']} ({caps['detail'][:80]}); audit no-op check: {audit['result']} | local | `../../readiness.md` |
    | AC-2 | {ac2} | `concordia cap run test` twice | run 1: exit {runs[0].returncode}, `{runs[0].stderr.splitlines()[-1] if runs[0].stderr else ''}`; run 2: exit {runs[1].returncode}, `{runs[1].stderr.splitlines()[-1] if runs[1].stderr else ''}`; tests/test_tax.py present | local | `evidence/suite-run-1.txt`, `evidence/suite-run-2.txt` |
    | AC-3 | {ac3} | read every Module map row of architecture.md; stat its Evidence path | missing paths: {missing or 'none'} | local | `evidence/capabilities-executed.md` |

    ## Failures in detail

    ## Suite and quality checks
    | Check | Result | Detail |
    | --- | --- | --- |
    | `concordia cap run test` | {"pass" if runs[0].returncode == 0 else "fail"} | {runs[0].stderr.splitlines()[-1] if runs[0].stderr else ''} |
    | `e2e` | n/a | not configured |
    | Public API diff (refactor) | n/a | |
    | Performance vs budget (refactor) | n/a | |
    | Coverage on changed files | unmeasured | no coverage tool until CHORE-1 |

    ## Observations outside the criteria
    - `tax.vat_cents(150, "DE")` rounds 28.5 to 28 (half-even). Pinned by a characterization test; whether it is correct is ADR-002's open question.

    ## Summary
    Pass: {3 - len(fails)} · Fail: {len(fails)} · Blocked: 0

    VERDICT: {"pass" if not fails else f"fail ({len(fails)} criteria)"}
    """))


def disc_code_reviewer(run: DryRun, attempt: int) -> None:
    run.write("code-reviewer", f"{W}/{DISC}/60-review.md", dedent(f"""
    <!-- concordia: kind=review schema=1 -->
    # {DISC} · Review

    **Diff:** `git diff main...HEAD` · **Loop:** 1

    ## Code review
    ### Findings
    | Id | File:line | Severity | Concerns (T-n / D-n) | Problem | Why it matters | Smallest fix | Status |
    | --- | --- | --- | --- | --- | --- | --- | --- |
    | F-1 | tests/test_tax.py:30 | minor | T-2 | the determinism test shells out to the whole suite from inside the suite | doubles the suite's runtime at every run | move it to a `make test-twice` target the verifier calls; keep one in-process assertion here | open |

    ### Conformance to design
    Harness changes only, as the discovery profile requires: Makefile, CI, tests. No product path touched.

    ### Tests
    Characterization tests assert current behaviour and say so in the class docstring; the .5 case is named for what it pins.

    VERDICT: approve · blocker 0 · major 0 · minor 1 · nit 0

    ## Security review
    ### Findings
    | Id | File:line | Severity | Category / CWE | Threat-model row | Exploit sketch | Smallest fix | Status |
    | --- | --- | --- | --- | --- | --- | --- | --- |

    ### Audit
    | Source | Finding | Severity | Disposition |
    | --- | --- | --- | --- |
    | dependency audit | no dependencies | — | — |
    | secret scan | clean | — | — |

    Not run by a security-reviewer in discovery (harness changes only); the audit capability ran under doctor.

    VERDICT: approve · blocker 0 · major 0 · minor 0

    ## Design review
    Not required at this stage: the design-reviewer reviewed the inferred baseline before the baseline gate (evidence/design-review-1.md).
    ### Strongest objection
    ### Further objections
    ### What would change my mind
    ### Defects
    | Id | Severity | Defect | Smallest fix |
    | --- | --- | --- | --- |
    ### Disagreements (no verdict weight)
    VERDICT: approve

    ## Re-check log
    | Loop | Reviewer | Findings re-checked | Resolved | Open | Regressed |
    | --- | --- | --- | --- | --- | --- |

    ## Observations outside the diff
    - `customers.getCustomer` returns a copy; `customerCountry` does not: inconsistent, pre-existing, CHORE-3.
    """))


def disc_release_manager(action: str):
    def stub(run: DryRun, attempt: int) -> None:
        run.release_actions = getattr(run, "release_actions", [])
        run.release_actions.append(action)
        rows_ = "\n".join(f"| {a} | requested | terminal (dry run) | executed | dryrun | ok |" for a in run.release_actions)
        run.write("release-manager", f"{W}/{DISC}/70-release.md", dedent(f"""
        <!-- concordia: kind=release schema=1 -->
        # {DISC} · Release

        ## Version
        | Previous | New | Rule (conventions.md) | Why this bump |
        | --- | --- | --- | --- |
        | 0.4.2 | 0.4.2 | no bump: discovery ships no behaviour | tag `baseline-v1` marks the approved baseline |

        ## Changelog entry
        No user-visible change. `baseline-v1`: Concordia baseline approved; lint target made real; characterization tests for tax.

        ## Migration and rollback
        | Step | Command or action | Reversible by | Verified in |
        | --- | --- | --- | --- |
        | none | — | — | — |

        ## Pull request
        - **URL:** #1 (dry run) · **Labels:** gate:merge · **Required checks:** green · **Review:** approved via /concordia:gate

        ## Actions
        | Action | Requested at | Surface | Executed at | Run id | Result |
        | --- | --- | --- | --- | --- | --- |
        {block(rows_, 8)}

        ## Staging
        - **URL:** none (library) · **Health:** n/a · **Smoke:** n/a · **Verified at:** n/a

        ## Production plan
        | Item | Value |
        | --- | --- |
        | Window | n/a: no deploy for discovery |
        | Health check | n/a |
        | Rollback trigger | n/a |
        | Rollback command | n/a |
        | On call | shop backend on-call |

        ## Post-deploy
        - **Health at +5 min:** n/a · **Smoke on production:** n/a · **Rollback executed:** no
        """))
    return stub


def disc_retro(run: DryRun, attempt: int) -> None:
    import concordia_engine as ce
    c = ce.cost_summary(run.repo, DISC)
    stage_rows = "\n".join(f"| {s} | — | — | {v['attempts'] - 1} | {v['tokens']:,} | {v['usd']:.2f} |" for s, v in c["by_stage"].items())
    run.write("retro-analyst", f"{W}/{DISC}/80-learn.md", dedent(f"""
    <!-- concordia: kind=learn schema=1 -->
    # {DISC} · Retro

    ## Timeline
    | Stage | Started | Duration | Loops | Tokens | Est. cost (at API list) |
    | --- | --- | --- | --- | --- | --- |
    {block(stage_rows)}
    | **Total** | | | 0 | {c['tokens']:,} | {c['usd']:.2f} vs budget: {round(100 * c['tokens'] / 2500000)} % |

    ## Loops and rejections
    | Event | What happened | Stage that should have caught it | Missing check |
    | --- | --- | --- | --- |
    | none | no loop and no rejection on this item | — | — |

    ## Cost
    - By loop: none.
    - By tier: judgment {round(100 * sum(v['tokens'] for k, v in c['by_stage'].items() if k in ('frame', 'design', 'plan', 'review', 'learn')) / max(c['tokens'], 1))} % · execution the rest · cheap 0 %
    - Cost of gate rejections (re-runs they caused): none
    - Tier downgrade candidates (only stages with no blocker findings): review (one minor finding; a cheaper reviewer would have found it)

    ## Proposals
    | Id | Class | Proposal (exact text or diff) | Evidence from this item | Target file |
    | --- | --- | --- | --- | --- |
    | P-1 | engine | 10-frame-discovery.md: the AC table's example should show a determinism criterion phrased as "the same number of tests", because "passes twice" is satisfied by an empty suite | 10-frame.md AC-2 | concordia-engine/templates/work/10-frame-discovery.md |
    | P-2 | conventions | conventions.md Errors and logging: "domain errors are `BillingError` subclasses; `KeyError`/`ValueError` never cross a module boundary" | architecture.md Cross-cutting concerns | docs/concordia/baseline/conventions.md |
    | P-3 | conventions | apply `evidence/ci-lint.diff` so CI runs `make lint` (agents cannot edit workflows) | 40-build.md T-1 | .github/workflows/ci.yml |

    ## Memory promotions
    | From | To | Note |
    | --- | --- | --- |
    | episodic | role notes (`architect/MEMORY.md`) | billing: the tax ↔ invoice cycle is a type-only import; TYPE_CHECKING breaks it without behaviour change |
    | role notes | baseline proposal | none yet |

    ## Open questions for the owner
    - ADR-002: is half-even VAT rounding intended? (S1 if not.)
    - OQ-1: keep the camelCase customer API for the backend, or migrate in CHORE-3?
    """))


def discovery_run(keep: Path | None = None, verbose: bool = False) -> DryRun:
    stubs = {
        "analyst": disc_analyst, "architect": disc_architect, "security-architect": disc_security_architect,
        ("design", "verifier"): disc_verifier_design, ("design", "design-reviewer"): disc_design_reviewer_stage,
        "planner": disc_planner, "scaffolder": disc_scaffolder, ("verify", "verifier"): disc_verifier, "code-reviewer": disc_code_reviewer,
        **{("release", "release-manager", a): disc_release_manager(a) for a in ("push", "pr", "merge", "tag")},
        "retro-analyst": disc_retro,
    }
    decisions = {"baseline": ["approve-with-changes:OQ-1: keep the camelCase API until the backend migrates; CHORE-3 stays in the backlog"]}
    return DryRun("brownfield", "discovery", DISC, "Onboard the billing service; we suspect the test suite is weak and the module boundaries are informal",
                  stubs, decisions, keep=keep, verbose=verbose)
