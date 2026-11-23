---
name: adr
description: How to recognise a decision that needs an ADR, write one that a future reader can overturn for a reason, state alternatives and consequences honestly, mark inferred decisions, and supersede rather than edit. Injected into architect; loads whenever a technology, boundary, data or contract choice is being made.
when_to_use: choosing a library, framework, store, protocol or boundary; changing a contract; recording a decision already embodied in code; superseding a previous decision
user-invocable: false
---
# Architecture decision records

An ADR exists so that in two years someone can ask "why is it like this?" and get the forces, the options that lost and the price we knew we were paying — and can change it without re-fighting a battle nobody remembers.

## What needs an ADR
Write one when a choice is **hard to reverse** or **shapes many later changes**: a language, framework, store, queue, hosting or CI choice; a module boundary or dependency direction; a data ownership or schema strategy; an external contract shape or versioning rule; a cross-cutting mechanism (auth, errors, logging, configuration); a new runtime dependency; a security posture (token format, key handling); an explicit acceptance of a risk or a debt.
Do not write one for choices a reviewer would not question (a local variable name, a helper's signature) or that the conventions already settle.

## Anatomy, and the test each part must pass
- **Title**: a short phrase naming the decision, not the topic. *"Store magic-link token hashes"*, not *"Token storage"*.
- **Status**: `proposed` until the gate; `accepted` after; `inferred` when written from existing code in discovery; `superseded by ADR-nnn`; `deprecated`. Status changes are appended, never overwritten.
- **Context**: the forces — requirements, constraints, what hurts today, what the charter says. Test: someone reading only this section could predict two reasonable options.
- **Decision**: one sentence in the active voice: *"We will …"*. Test: no "should", no "consider", no hedging.
- **Alternatives considered**: at least one, each with why it lost **in terms of the forces above**. Test: the strongest alternative is described well enough that its advocate would say "yes, that was my case".
- **Consequences**: *easier* and *harder*, and the harder list is never empty. Test: a consequence you dislike is named and someone owns it (a follow-up item, a monitoring rule, a revisit trigger).
- **Compliance**: how we will know the decision is still followed — a lint rule, a dependency constraint, a test, a review checklist line. Test: it names something a hook or a reviewer can check.
- **Evidence** (inferred only): the files, configs or history that embody the decision, with confidence.

## Writing well
- Decide, then explain. An ADR that reads like a debate transcript has not decided.
- Keep the forces honest: if the deciding force was "the team knows it", say so; it is a legitimate force and hiding it makes the ADR useless when the team changes.
- State the revisit trigger when one exists: *"revisit when daily redeems exceed 1 M"*, *"revisit when the key-management ADR lands"*.
- Keep it short: a page. Link to the spike or the design for detail.
- Numbering is global and monotonic (`ADR-014`); an item's ADRs are referenced from `20-design.md` and live in `baseline/adr/` after the gate.

## Inferred ADRs (discovery)
Write the decision the code embodies even if nobody made it consciously: *"We use a single shared database across all services"*. Context is what you can infer; alternatives may be *"unknown; likely not considered"*; consequences are the ones you observe now; evidence and confidence are mandatory; status `inferred`. The baseline gate turns `inferred` into `accepted` or opens a replacement.

## Superseding
Never edit a decided ADR's decision. Write a new ADR whose context says what changed, set the old one's status to `superseded by`, and keep both. The ADR index in `architecture.md` shows the chain.

## Worked example
> **ADR-014 · Store magic-link token hashes, not tokens**
> **Status:** proposed (FEAT-12)
> **Context:** Links are single-use credentials valid 15 minutes (AC-3, AC-4). The charter requires that a read-only database compromise must not yield usable credentials (constraint C-3). Support needs to find a link by id for debugging.
> **Decision:** We will persist `sha256(token)` and compare with constant-time equality; the raw token exists only in the email.
> **Alternatives:** *Store the raw token* — simplest lookup; rejected: violates C-3. *HMAC with a server key* — resists offline guessing of low-entropy tokens; rejected for now: tokens are 256-bit random, so the gain is small and it adds key rotation to operations; revisit if token entropy is ever reduced.
> **Consequences:** *Easier:* database leaks do not leak credentials. *Harder:* support cannot search by token value → D-4 adds a link id; incident forensics must correlate by id.
> **Compliance:** security-reviewer checklist line "tokens compared with `compare_digest`"; test AC-9.

## Anti-patterns
- An ADR with no alternative ("there was no other way") — there always was, including doing nothing.
- Consequences that are all positive.
- Editing an accepted ADR's decision in place.
- Writing the ADR after the code to justify it; in a feature, the ADR is proposed in the design and read at the design gate.
- A compliance section that says "code review".
