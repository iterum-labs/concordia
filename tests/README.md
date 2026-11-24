# Tests

    python3 -m unittest discover -s tests -v

Each test builds a real git repository in a temp directory, runs `init`, and drives the engine the way Claude Code
will: CLI functions directly, and the hook wrappers through a subprocess with the hook JSON on stdin. Fixtures are
inline (a filled frame, design and plan for FEAT-1, and a two-request transcript) so a failure is readable without
opening other files; the longer ones the evidence tests need (a verification, a review, a build log, an ADR) live
in `_evidence_fixtures.py`. `TestEvidence` is the spec for `packet evidence`: every row computed, the suite run
once per working-tree state, the block re-rendered on request with `Note:` lines kept and both hashes in
`gate.requested`. `TestMemoryAdapter` is the spec for the optional memory adapter; it drives `fake_agent_memory.py`,
a stand-in for the `agent-memory` CLI that logs the operations it receives. Set `CONCORDIA_TEST_AGENT_MEMORY` to a real
`agent-memory` command (0.3.0 or later) to also run the acceptance criterion against the real server; the tests point
`AGENT_MEMORY_DB` at a temp file and force `CONCORDIA_MEMORY_SERVER=0` elsewhere, so they never touch your own
memory. Add a test for every guard rule you change; the rules in `profiles/README.md` are the spec.

## Dry runs

`test_dryrun.py` runs `dryrun.py` on both fixtures and asserts the build spec's acceptance criteria for the entry
kinds on the finished repositories: inception ends with an authored baseline in every file, a merged scaffold tagged
`v0.1.0`, a trace matrix with a named test per criterion and the scripted rejection and loop in the ledger; discovery
ends with a module map whose every row cites a file that exists, the import cycle found rather than assumed, every
required capability executing, inferred ADRs, a filled contradictions table and `baseline-v1`. `dryrun_stubs.py` holds
the stub agents; each writes in the exact shape its template requires, so a template change that breaks an agent's
output breaks a dry run first. `TestMemoryAdapterInDryRun` runs inception twice, without and with the (fake) memory
server, and asserts the ledgers are the same and the server received the checkpoints, the verify feedback and its
resolution, and one rollback for the scripted design rejection. Both runs end with the real `concordia complete`: inception
promotes its approved frame to the charter and seeds the retro's role note; discovery opens one chore item per
remediation entry left in the backlog.
