---
name: characterization-tests
description: How to pin existing behaviour before changing structure: probing inputs, asserting what the code does (including its oddities), covering the seams a refactor will cross, and proving equivalence afterwards. Injected into test-engineer; loads for any refactor or for a change to code with no tests.
when_to_use: refactor, legacy code with no tests, before extracting or moving code, proving behavioural equivalence, golden master, approval tests
user-invocable: false
---
# Characterization tests

A characterization test records what the code **does**, not what it should do. Its purpose is to make a refactor safe: if behaviour changes, a test fails. It is written before any structural change and it passes on the current code the day it is written.

## When
- Before any refactor task (`INV-n` in the frame must each be pinned).
- Before touching code with no tests in a bugfix or feature, for the paths the change will cross.
- Never as a substitute for an acceptance test: a characterization test says "unchanged", an acceptance test says "correct".

## Procedure
1. **Map the seams the refactor will cross.** From the refactor frame's boundary and the design's migration steps, list the public entry points (functions, endpoints, commands, messages) whose behaviour must survive. Each gets at least one test.
2. **Probe, don't guess.** For each entry point, call the current code with: typical inputs; each boundary you can find in the code (limits, empty, maximum, zero, negative, unicode, timezone edges); malformed input; the sequences the code's state machine allows (create → update → delete, and out of order). Record exactly what happens: return values, exceptions with types and messages, side effects (rows written, events emitted, files touched, logs at warning or above).
3. **Assert what you observed, including behaviour that looks wrong.** The refactor must preserve it unless an `INV` explicitly excludes it. Note the oddities under *Observations* in `40-build.md` so they become bugfix items, not silent changes.
4. **Prefer exact over approximate assertions** on values and shapes; prefer *golden master* (approval) tests for large or structured outputs: serialize deterministically, store the approved output, diff on each run. Normalize timestamps, ids and ordering explicitly rather than loosening the comparison.
5. **Cover side effects explicitly**: what must happen and what must not (no email on the dry-run path; exactly one row).
6. **Run the whole set twice**; any difference between runs is nondeterminism in the code (a clock, a dict order, a random id) that the refactor must not be blamed for. Pin it in the test (inject or normalize) and record it.
7. **Measure what the frame's success metric and performance budget need** before the refactor (p95 of the hot path, build time, complexity), with the command, so the verifier can compare after.

## Naming and location
`test_inv_<n>_<slug>` for tests pinning an invariant; `test_char_<entrypoint>_<case>` for coverage beyond the invariants. Same directory as the module's tests, in a file the refactor will not move.

## During the refactor
The characterization suite runs green after every mechanical step (extract, move, rename, inline, delete). A red test means the step changed behaviour: revert the step, understand, redo smaller. The suite is never edited to accommodate a step; if an `INV` says behaviour may change, that change is a separate, named task with its own acceptance test.

## After the refactor
Equivalence is shown by: the characterization suite green; the full suite green; the public API diff empty (or exactly the declared changes); the performance metric within the budget. Then, and only then, characterization tests that pinned incidental behaviour may be retired in a follow-up task with the owner's note, so they do not fossilize the new structure.

## What good looks like
> `test_char_invoice_total_rounding_half_cent`: given line items `[0.005, 0.005]`, when `total()`, then `0.01` (banker's rounding is **not** applied; current behaviour rounds half up). Observation logged: O-2.

Specific input, exact output, the oddity named and tracked.

## Anti-patterns
- Writing what the code *should* do; that is an acceptance test and will fail today.
- Loose assertions (`is not None`, `len > 0`) that pass through any refactor including a broken one.
- Mocking the collaborators of the code under characterization; you are pinning real behaviour, including the collaborator's.
- Skipping error paths because "nobody calls it that way".
- Deleting a characterization test mid-refactor because it is inconvenient.
