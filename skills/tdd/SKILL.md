---
name: tdd
description: Test-driven development as practised in this engine: red for the right reason, the smallest green, refactor under green, one task one commit, tests named for the criterion they prove. Injected into test-engineer and implementer; also loads when Claude is about to write code against an acceptance criterion.
when_to_use: writing a test before code, making a failing test pass, naming tests for AC ids, deciding a test level, choosing what to mock, a test that will not go red, a test that passes for the wrong reason
user-invocable: false
---
# TDD in Concordia

The loop is red → green → refactor, and every step has an exit condition. The discipline is not ceremony: each step prevents a specific, expensive failure later in the pipeline.

## Red: the test fails for the right reason
1. Write the assertion from the criterion's *Then* clause first, then the action from *When*, then the fixture from *Given*.
2. Run the single test (`concordia cap run test-changed`). Read the failure line.
3. The failure must be the **behaviour missing**, not a `NameError`, an import failure, a fixture bug or a typo. If the failure is incidental, fix the test until the failure is the real one. Record the failing line; `40-build.md` needs it.
4. If the test passes before any implementation, stop: either the behaviour already exists (report, task may be done) or the test proves nothing (rewrite). Never proceed from a green that you did not earn.

**Exit:** one test, failing, with a failure message that names the criterion.

**Hand-over across agents.** The test-guard lets no builder stop while the suite is red, and that includes the
test-engineer. A test that must stay red until the implementer's task is marked as an **expected failure** —
`@unittest.expectedFailure`, `@pytest.mark.xfail(strict=True, reason="T-n")`, Jest `it.failing`, Vitest
`it.fails`, Go `t.Skip` is not acceptable (it hides the assertion) — with the task id as the reason, after the
real failure line has been recorded in `40-build.md`. The implementer removes the marker in the commit that makes
the test pass; a marker that survives the task is a `major` review finding, and a marker whose test passes
unexpectedly fails the suite (strict), which is the point.

## Green: the smallest change that passes
1. Write the least code that makes this test pass, even if it is embarrassingly specific. Generality is earned by the next test, not guessed.
2. Run `test-changed`. Green. Run the surrounding module's tests. Still green.
3. Do not touch any other test to get here. If another test turns red, your change broke a behaviour; understand it before continuing.

**Exit:** the target test green, nothing else red, no test edited.

## Refactor: better under green
1. With green as a safety net: names that say what things are, functions that do one thing, duplication you just introduced removed, the pattern the neighbouring code uses adopted.
2. Run the tests after each refactoring step, not at the end.
3. Refactoring never changes behaviour; if you want different behaviour, that is a new test first.

**Exit:** still green; the diff reads as if it were written clean the first time.

## Commit
One task, one commit: `<type>(<ID>): <task title>`, body `Task: T-n` and the criteria ids. Red, green and refactor land together; never commit a red state and never squash two tasks.

## Naming tests for the trace matrix
`concordia trace matrix` finds tests by criterion id. Name tests `test_ac_<n>_<slug>` (or the convention's equivalent: `it("AC-3 …")`, `@pytest.mark.ac("AC-3")`). One id per test; a test that proves two criteria is two tests. Invariants use `inv_<n>`, spike criteria `c_<n>`.

## Choosing the level
Use the lowest level that can **observe the outcome the criterion names**, as the design's test strategy allows:
- Pure logic, a rule, a transformation → unit, real objects, no I/O.
- A contract between modules, a query, a message → integration with the real adapter against a test instance.
- A user-visible flow across layers → e2e, sparingly: one per happy path, the error paths at lower levels.
A unit test that cannot observe the outcome without mocking the thing under test is at the wrong level; go up one.

## Mocking boundaries
- Fake at the seams the design names (an interface, a port), with a fake that behaves like the real thing on the paths tested.
- Mock only what you cannot run: third-party networks, payment gateways, the clock, randomness.
- Never mock the unit under test; never assert on a value a mock returned; never mock a collaborator just to avoid building a fixture.
- Inject the clock and the random source; a test that reads wall time is a flake with a delay.

## When the test will not go red
- The behaviour exists already: find the test that already proves it; if none, your test is the first and it should pass only after you check it would fail if the behaviour were removed (comment out the production branch locally, watch it fail, restore).
- The assertion is too weak (asserting the call returned, not what it returned): assert the observable value and side effects.
- The fixture bypasses the path (feature flag off, wrong environment): fix the fixture to the criterion's *Given*.

## When the test passes for the wrong reason
Signs: a mocked return value is what you assert; the assertion is on a type rather than a value; the test has no assertion that could fail; the test depends on another test having run. Each is a defect in the test; fix the test before fixing anything else.

## Legacy code without seams
When a criterion touches code with no testable seam: write the narrowest seam that lets you observe the outcome (an injected collaborator, an extracted function), covered by a characterization test first (see `characterization-tests`), then proceed with red–green. A seam is a production change; test-engineer requests it, implementer makes it.

## Anti-patterns
- Writing the implementation first and "adding tests after"; the test then proves the implementation, not the criterion.
- Making a test pass by editing the test.
- `sleep`, retries in tests, order dependence, shared mutable fixtures, snapshot tests for specified behaviour.
- Testing private functions directly instead of the behaviour through the public surface.
- Skipping the refactor step because "it works".

## Self-check before moving to the next task
- The test was seen red with the right message, then green.
- No other test was edited.
- The test's name carries its criterion id.
- The commit holds exactly this task.
