---
name: threat-model
description: The threat-modelling method the engine uses: data-flow first, six questions at every trust boundary, a threat table whose every row ends in an owner element, a task or a named accepted risk, and security criteria the verifier can run. Injected into security-architect and security-reviewer; loads when a change touches auth, PII, payments, network boundaries or secrets.
when_to_use: threat model, STRIDE, trust boundary, flagged module, authentication or session design, secrets handling, security acceptance criteria
user-invocable: false
---
# Threat modelling

The model is useful only if every threat ends as a mechanism (an element, a task, a test) or a named acceptance. Everything else is a list.

## Step 1 — Draw the flows
List every element in the design and trace data from entry to storage and back out. Mark each **trust boundary**: user → application; application → store; application → third party; operator → application; CI → environment; one tenant → another. Threats live at crossings; a model without a flow picture is guessing.

## Step 2 — Six questions at every crossing
| Question | Category | Typical answer that fails |
| --- | --- | --- |
| Can the caller be someone else? | spoofing | token accepted without expiry or single-use; identity taken from the request body |
| Can the data be altered in flight or at rest? | tampering | unsigned messages; writable config from user input; SQL built from strings |
| Can the actor deny the action? | repudiation | security events not logged with actor, target, outcome, time |
| Can the data leak? | information disclosure | secrets in logs/URLs/errors; stack traces to clients; over-broad responses |
| Can the path be exhausted? | denial of service | no rate or size limit on a new public endpoint; unbounded query |
| Can the caller gain more than intended? | elevation | authorization checked in the UI only; object-level checks missing; tenant from the body |

Answer each with a concrete attack or an explicit *"none: <why>"*. "N/A" is not an answer.

## Step 3 — The stories that break most designs
Walk these explicitly, because the table misses them:
- **Identity lifecycle**: issue → store → transmit → validate → expire → revoke → rotate. Most failures are at revoke and rotate.
- **Secrets lifecycle**: created where, stored where, read by what (including tests and CI), rotated how, what happens on rotation mid-flight.
- **The hostile insider**: an authenticated user doing the feature a million times, or against another user's ids.
- **Partial failure**: process dies between two writes; retry re-sends; message delivered twice.
- **The operator**: what does the on-call see; can they revoke, roll back, or disable without a deploy.

## Step 4 — The table
`threat · category · entry point · affected D-n · likelihood (L/M/H) · impact (L/M/H) · mitigation · owner`
- **Mitigation** names the mechanism, the place and the check: *"single-use enforced by marking the hash row consumed in the same transaction as session creation; consumed and unknown return identical 410"*. "Validate input" is not a mitigation.
- **Owner** is a `D-n` (exists in the design), a `T-n` (the planner must add), or `accepted: <name>, <reason>, <revisit trigger>`. Nothing else.
- Likelihood and impact above low → an owner that is an element or a task. Low/low may be accepted.

## Step 5 — Security criteria
Every mitigation implies a test. Write it as a draft `AC-n`, Given/When/Then, observable from outside, with the side effects that must not happen:
> Given a link already redeemed, when it is opened again, then `410 link.expired`, no session created, one `auth.link_reuse` event with the link id.
The analyst or planner adopts these; the verifier runs them; the security reviewer looks for their mitigations in the diff.

## Step 6 — Denied things
List configurations and dependencies this design must not introduce: wildcard CORS, `eval` on templates with user input, TLS verification off, debug endpoints in production, secrets in environment files committed, a new crypto primitive outside the platform's library.

## Logging and data rules
State what **must** be logged (security events: actor, target, outcome, time, correlation id) and what **must never** be logged (tokens, passwords, personal data beyond an opaque id, full request bodies on flagged paths). Classify new data per the charter and state retention and deletion.

## Calibration
- One flagged module: 5–12 threats, 2–5 needing new elements or tasks. Thirty rows means categories were listed instead of attacks.
- Every accepted risk appears in the gate packet; the owner accepts it by name.
- The reviewer's conformance check later reads this table row by row; write rows a reviewer can verify in code.

## Anti-patterns
- A STRIDE table that would fit any web application.
- Mitigations without an owner; owners that are a sentence.
- Treating transport security as the mitigation for storage, logging or forwarding leaks.
- Re-modelling an accepted risk without a changed premise.
- Finishing when the table is full instead of when the criteria exist.
