"""The scripted dry runs as tests: the build spec's acceptance criteria for the two entry kinds, asserted on the
finished repositories. Slow (~10 s each); run alone with `python3 -m unittest tests.test_dryrun`."""
from __future__ import annotations

import json
import shutil
import sys
import unittest
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE / "bin"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import concordia_engine as ce  # noqa: E402
import dryrun_stubs as stubs  # noqa: E402
from dryrun import git  # noqa: E402


class DryRunCase(unittest.TestCase):
    def finish(self, run):
        self.addCleanup(shutil.rmtree, run.tmp, ignore_errors=True)
        res = run.run()
        self.assertEqual(res["verdict"], "green", res["red"])
        self.assertEqual(res["allowed"], list(ce.KINDS))              # doctor after the baseline gate allows every kind
        self.assertTrue(res["ledger_ok"])
        bl = [e for e in ce.ledger_read(run.repo, "baseline") if e["event"] == "gate.decided"]
        self.assertTrue(bl and bl[-1]["data"]["decision"].startswith("approve"))   # an approved baseline ledger
        return res


class TestInceptionOnEmpty(DryRunCase):
    def test_inception_reaches_green_doctor_with_a_committed_baseline_and_v0_1_0(self):
        run = stubs.inception_run()
        res = self.finish(run)
        root = run.root
        self.assertIn("v0.1.0", git(root, "tag"))
        self.assertEqual(git(root, "status", "--porcelain"), "")                          # committed, not just written
        for f in ("charter.md", "architecture.md", "security.md", "conventions.md", "quality-bar.md", "capabilities.yaml", "backlog.md"):
            self.assertFalse(ce.untouched_template(run.repo, run.repo.baseline / f), f)   # every baseline file was authored
        st = res["state"]
        self.assertEqual(st["gates"]["design"]["status"], "approve")
        self.assertEqual(st["loops"], {"gate_reject": 1, "verify_to_build": 1})            # the scripted rejection and loop
        self.assertEqual(st["gates"]["baseline"]["status"], "approve")
        # the main branch holds the merged scaffold; the skeleton really runs there
        self.assertTrue((root / "src" / "roster" / "__main__.py").exists())
        self.assertIn("v0.1.0", git(root, "describe", "--tags", "main"))
        matrix = ce.trace_matrix(run.repo, "INC-1")
        self.assertEqual(matrix["gaps"], [])
        self.assertTrue(all(r["tests"] for r in matrix["criteria"]), matrix["criteria"])   # every AC has a named test
        self.assertEqual(sum(1 for a in res["actions"] if a["action"] == "merge"), 1)
        # concordia complete: the approved frame became the charter, the retro's role note was seeded
        self.assertEqual([a["action"] for a in res["completion"]["actions"]], ["promote_frame_to_charter", "seed_memories"])
        charter = (run.repo.baseline / "charter.md").read_text()
        self.assertIn("**Promoted from:** INC-1/10-frame.md", charter)
        self.assertIn("| On call | Novus |", charter)
        self.assertEqual(ce.artifact_check(run.repo, run.repo.baseline / "charter.md"), [])
        self.assertIn("pin both edges of every date range", (root / ".claude" / "agent-memory" / "test-engineer" / "MEMORY.md").read_text())
        self.assertTrue(ce.derive(run.repo, "INC-1")["completed"])
        packet = (run.repo.item_dir("INC-1") / "gates" / "GATE-merge.md").read_text()
        self.assertIn("| Verification | pass 3 · fail 0 · blocked 0 · loops 1 |", packet)   # engine-rendered evidence
        self.assertIn("Previous decision: **reject**", (run.repo.item_dir("INC-1") / "gates" / "GATE-design.md").read_text())


class TestDiscoveryOnBrownfield(DryRunCase):
    def test_discovery_infers_a_module_map_that_matches_the_tree_and_executable_capabilities(self):
        run = stubs.discovery_run()
        res = self.finish(run)
        root = run.root
        self.assertIn("baseline-v1", git(root, "tag"))
        arch = (run.repo.baseline / "architecture.md").read_text()
        rows = [r for r in ce.rows(ce.table_under(arch, "Module map")) if ce.col(r, "module")]
        self.assertEqual({ce.col(r, "module") for r in rows}, {"invoice", "tax", "customers", "cli"})
        for r in rows:                                                                   # every entry links to a file that exists
            self.assertTrue((root / ce.col(r, "evidence")).exists(), ce.col(r, "evidence"))
        self.assertIn("invoice ↔ tax", arch)                                             # the cycle was found, not assumed
        self.assertIn("pii", next(ce.col(r, "flagged") for r in rows if ce.col(r, "module") == "customers"))
        rd = json.loads((run.repo.docs / "readiness.json").read_text())
        caps = next(c for c in rd["checks"] if c["check"].startswith("Capabilities"))
        self.assertEqual(caps["result"], "green", caps["detail"])                         # every required command executes
        self.assertEqual(ce.capabilities_check(run.repo, run.repo.baseline / "capabilities.yaml"), [])
        adrs = [p.read_text() for p in sorted((run.repo.baseline / "adr").glob("ADR-*.md"))]
        self.assertTrue(adrs and all("**Status:** inferred" in a for a in adrs))
        conv = (run.repo.baseline / "conventions.md").read_text()
        self.assertIn("camelCase functions", conv)                                        # the contradiction table is filled
        self.assertEqual(res["state"]["gates"]["baseline"]["status"], "approve-with-changes")
        self.assertNotIn("no linter configured", (root / "Makefile").read_text())        # the remediation chore landed
        self.assertTrue((root / "tests" / "test_tax.py").exists())
        self.assertEqual(git(root, "status", "--porcelain"), "")
        self.assertTrue((run.repo.item_dir("DISC-1") / "evidence" / "ci-lint.diff").exists())   # the protected CI change is left for the owner
        self.assertNotIn("make lint", (root / ".github" / "workflows" / "ci.yml").read_text())  # …and no agent wrote it
        # concordia complete: one chore item per remaining remediation entry, each pointing back at DISC-1
        chores = res["completion"]["actions"][0]
        self.assertEqual(chores, {"action": "create_items_from_backlog", "items": ["CHORE-1", "CHORE-2", "CHORE-3", "CHORE-4"]})
        for c in chores["items"]:
            created = ce.ledger_read(run.repo, c)[0]
            self.assertEqual((created["event"], created["data"]["kind"], created["data"]["parent"]), ("item.created", "chore", "DISC-1"))
        self.assertEqual(run.repo.current, "DISC-1")



class TestMemoryAdapterInDryRun(unittest.TestCase):
    """The build spec's criterion for the memory adapter, on the full inception run (one design rejection, one
    verify→build loop): with the server present the engine records checkpoints, feedback and the rejection's rollback;
    with it absent the ledger events are the same."""

    def events(self, run):
        keep = ("stage", "gate", "decision", "action", "key", "to")
        return [(e["event"], tuple((k, e["data"].get(k)) for k in keep)) for e in ce.ledger_read(run.repo, run.item)]

    def test_same_ledger_with_and_without_the_server(self):
        import os
        fake = Path(__file__).resolve().parent / "fake_agent_memory.py"
        without = stubs.inception_run()
        self.addCleanup(shutil.rmtree, without.tmp, ignore_errors=True)
        without.run()
        with_mem = stubs.inception_run(memory=f"{sys.executable} {fake}")
        self.addCleanup(shutil.rmtree, with_mem.tmp, ignore_errors=True)
        log = with_mem.tmp / "memory-ops.jsonl"
        os.environ["FAKE_MEMORY_LOG"] = str(log)
        try:
            with_mem.run()
        finally:
            for k in ("FAKE_MEMORY_LOG", "CONCORDIA_MEMORY_CMD"):
                os.environ.pop(k, None)
            os.environ["CONCORDIA_MEMORY_SERVER"] = "0"
        self.assertEqual(self.events(with_mem), self.events(without))
        ops = [o for line in log.read_text().splitlines() for o in json.loads(line)["ops"]]
        labels = [o["label"] for o in ops if o["op"] == "checkpoint"]
        self.assertIn("INC-1:frame:enter", labels)
        self.assertIn("INC-1:learn:exit", labels)
        rollbacks = [o["to_checkpoint"] for o in ops if o["op"] == "rollback"]
        self.assertEqual(rollbacks, ["INC-1:design:enter"])                    # the scripted design rejection, nothing else
        fails = [o["key"] for o in ops if o["op"] == "remember" and o["kind"] == "feedback" and ":verify:" in o["key"]]
        self.assertTrue(fails, "the scripted verify failure was not recorded as feedback")
        resolved = {t for o in ops if o["op"] == "resolve" for t in o["tags"]}
        self.assertTrue({k.rsplit(":", 1)[1].lower() for k in fails} <= resolved)   # …and the pass after the loop resolved it


if __name__ == "__main__":
    unittest.main()
