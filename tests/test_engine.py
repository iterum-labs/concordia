"""Engine tests. Each test builds a real git repository in a temp dir, initialises it with the engine, and drives
the CLI functions and the hook guards exactly as Claude Code would (hook JSON on stdin for the wrapper tests).

Run:  python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import re
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ENGINE / "bin"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import concordia_engine as ce  # noqa: E402


def run(cmd, cwd, env=None, check=True):
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.run(cmd, cwd=cwd, env=e, capture_output=True, text=True, check=check)


FRAME = """<!-- concordia: kind=frame-feature schema=1 -->
# FEAT-1 · Brief

## Problem
Users forget passwords and support spends an hour a day resetting them.

## Users and situations
| User | Situation | Today they… | Success looks like |
| --- | --- | --- | --- |
| member | returning after weeks | reset password | signs in from an email link |

## Scope
### In
- magic-link sign-in
### Out
- SSO

## Acceptance criteria
| Id | Given | When | Then | Priority |
| --- | --- | --- | --- | --- |
| AC-1 | a registered email | the user requests a link | an email with a single-use link is sent within 30 s | must |
| AC-2 | a link issued 16 minutes ago | the user opens it | 410 link.expired and no session | must |

## Non-functional requirements
| Id | Requirement | Target (number) | Measured how |
| --- | --- | --- | --- |
| NFR-1 | redeem latency | p95 < 300 ms | staging smoke |

## Constraints and dependencies
- existing mail provider

## Size inputs
| Input | Value |
| --- | --- |
| Modules likely touched (from module map) | auth |
| Flagged modules touched (auth, PII, payments, network, secrets) | {flagged} |
| Data or schema change expected | no |
| External contract change expected | no |

## Open questions
| Id | Question | Recommended answer | Status |
| --- | --- | --- | --- |
| OQ-1 | link TTL? | **15 min** | assumed |

## Since the last gate
First request.
"""

DESIGN = """<!-- concordia: kind=design-delta schema=1 -->
# FEAT-1 · Design

## Approach
Hash tokens, single-use rows, HTTP 410 on expiry.

## Design elements
| Id | Element | Satisfies | Module(s) | Kind (new / changed / removed) |
| --- | --- | --- | --- | --- |
| D-1 | LinkService.issue | AC-1 | auth | new |
| D-2 | LinkService.redeem with expiry | AC-2 | auth | new |

## Coverage check
| Criterion | Covered by |
| --- | --- |
| AC-1 | D-1 |
| AC-2 | D-2 |

## Contracts
| Contract | Change | Compatibility | Announced how |
| --- | --- | --- | --- |
| POST /auth/link | new | n/a | changelog |

## Data changes
| Store | Change | Migration | Rollback | Volume / duration |
| --- | --- | --- | --- | --- |

## Decisions
| ADR | Decision | Supersedes |
| --- | --- | --- |
| ADR-014 | store hashes | — |

## Modules touched
| Module | Flagged | Owner | Why touched |
| --- | --- | --- | --- |
| auth | yes | @you | token flow |

**Touches a flagged area:** yes → security-architect required: yes

## Risks
| Risk | Likelihood | Impact | Mitigation (D-n or T-n) |
| --- | --- | --- | --- |
| redeem storm | M | H | D-2 rate limit |

## Test strategy
| Criterion | Level (unit / integration / e2e) | Where | Notes |
| --- | --- | --- | --- |
| AC-1 | integration | tests/auth | |

## Threat model
Added by security-architect.

## Since the last gate
First request.
"""

PLAN = """<!-- concordia: kind=plan schema=1 -->
# FEAT-1 · Plan

## Size
| Input | Value |
| --- | --- |
| Modules crossed | 1 |
| Files expected | 4 |
| Data or schema change | no |
| External contract change | no |
| Flagged module | yes |
| **Computed size** | M |
| **owner override at gate** | |

## Tracks
| Track | File set (globs) | Tasks |
| --- | --- | --- |
| 1 | `src/auth/**`, `tests/auth/**` | T-1, T-2 |
| 2 | `src/mail/**`, `tests/mail/**` | T-3 |

## Tasks
| Id | Title | Satisfies | Files | Acceptance test | Tier | Track | Depends on | Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T-1 | issue link | AC-1, D-1 | src/auth/link.py | tests/auth/test_link.py::test_ac_1_issue | execution | 1 | — | S |
| T-2 | expiry | AC-2, D-2 | src/auth/link.py | tests/auth/test_link.py::test_ac_2_expired | execution | 1 | T-1 | S |
| T-3 | mail template | AC-1 | src/mail/tpl.py | tests/mail/test_tpl.py::test_ac_1_mail | execution | 2 | — | S |

## Coverage check
| Criterion | Tasks |
| --- | --- |
| AC-1 | T-1, T-3 |
| AC-2 | T-2 |

## Order of work
1. T-1
2. T-2

## Loop risk
None recorded.

## Since the last gate
First request.
"""

TRANSCRIPT = "\n".join(json.dumps(x) for x in [
    {"type": "user", "timestamp": "2026-11-16T10:00:00Z", "message": {"role": "user", "content": "go"}},
    {"type": "assistant", "timestamp": "2026-11-16T10:00:05Z", "message": {"role": "assistant", "model": "claude-sonnet-4-5", "usage": {"input_tokens": 1000, "output_tokens": 200, "cache_read_input_tokens": 5000, "cache_creation_input_tokens": 100}}},
    {"type": "assistant", "timestamp": "2026-11-16T10:01:05Z", "message": {"role": "assistant", "model": "claude-sonnet-4-5", "usage": {"input_tokens": 1500, "output_tokens": 300, "cache_read_input_tokens": 6000, "cache_creation_input_tokens": 0}}},
])


class RepoCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="concordia-test-"))
        self.root = self.tmp / "repo"
        self.root.mkdir()
        run(["git", "init", "-q", "-b", "main"], self.root)
        run(["git", "config", "user.email", "t@example.com"], self.root)
        run(["git", "config", "user.name", "t"], self.root)
        (self.root / "README.md").write_text("# demo\n")
        run(["git", "add", "."], self.root); run(["git", "commit", "-qm", "init"], self.root)
        os.environ["CLAUDE_PLUGIN_ROOT"] = str(ENGINE)
        os.environ["CLAUDE_PROJECT_DIR"] = str(self.root)
        os.environ.pop("CONCORDIA_CI", None)
        os.environ["CONCORDIA_MEMORY_SERVER"] = "0"          # never the developer's own memory server
        os.environ["CONCORDIA_OWNER"] = "octo-owner"         # never the developer's own GitHub login
        for k in ("CONCORDIA_MEMORY_CMD", "FAKE_MEMORY_LOG", "FAKE_MEMORY_VERSION", "FAKE_MEMORY_FAIL"):
            os.environ.pop(k, None)
        self.engine = ce.Engine(ENGINE)
        self.repo = ce.Repo(self.root, self.engine)
        ce.cmd_init(self.repo)
        shutil.rmtree(ce.cache_dir(self.repo), ignore_errors=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # helpers
    def green(self, allowed=None):
        ce.write_json(self.repo.docs / "readiness.json", {"verdict": "green", "allowed_kinds": allowed or ce.KINDS,
                                                          "tree": ce.code_tree(self.repo), "memory_server": False})

    def real_caps(self, test_rc=0, lint_rc=0):
        caps = self.repo.capabilities
        caps["commands"]["test"] = {"cmd": f"exit {test_rc}"}
        caps["commands"]["test-changed"] = {"cmd": f"exit {test_rc}", "required": False}
        caps["commands"]["test-one"] = {"cmd": "test -n \"$TEST\" && exit %d" % test_rc, "required": False}
        caps["commands"]["lint"] = {"cmd": f"exit {lint_rc}"}
        caps["commands"]["audit"] = {"cmd": "exit 0"}
        caps["commands"]["fmt"] = {"cmd": "exit 0"}
        caps["commands"]["build"] = {"cmd": "exit 0"}
        caps["commands"]["smoke"] = {"cmd": "exit 0"}
        caps["modules"] = [{"name": "auth", "paths": ["src/auth/**"], "flagged": True}, {"name": "mail", "paths": ["src/mail/**"]}]
        import yaml
        (self.repo.baseline / "capabilities.yaml").write_text(yaml.safe_dump(caps, sort_keys=False))

    def start_feature(self):
        self.green()
        ce.cmd_start(self.repo, "feature", "FEAT-1", "Passwordless sign-in with magic links", "M")
        return "FEAT-1"

    def write(self, item, name, text):
        p = self.repo.item_dir(item) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    def packet(self, item, gate):
        tpl = (ENGINE / "templates" / "gates" / "GATE.md").read_text()
        text = tpl.replace("{{gate}}", gate).replace("{{ID}}", item).replace("{{gate title}}", gate).replace("{{kind}}", "feature") \
            .replace("{{size}}", "M").replace("{{n}}", "1").replace("{{timestamp}}", "t").replace("{{evidence}}", "| x | 1 |").replace("{{pr}}", "#1") \
            .replace("{{one line: approve the <artifact> at <path>}}", "approve")
        return self.write(item, f"gates/GATE-{gate}.md", text)


class TestProfilesAndInit(RepoCase):
    def test_all_profiles_valid(self):
        for k in ce.KINDS:
            self.assertEqual(ce.profile_check(self.engine, k), [], k)

    def test_init_is_idempotent_and_pins_lock(self):
        lock = self.repo.lock
        self.assertEqual(lock["engine_version"], self.engine.version)
        before = {p: p.read_text() for p in self.root.rglob("*") if p.is_file() and ".git/" not in str(p)}
        ce.cmd_init(self.repo)
        after = {p: p.read_text() for p in self.root.rglob("*") if p.is_file() and ".git/" not in str(p)}
        self.assertEqual(before, after)
        settings = ce.read_json(self.root / ".claude" / "settings.json")
        for rule in ce.REQUIRED_DENY:
            self.assertIn(rule, settings["permissions"]["deny"])

    def test_doctor_on_empty_repo_allows_only_inception(self):
        r = ce.doctor(self.repo, quick=True)
        self.assertEqual(r["verdict"], "red")
        self.assertEqual(r["allowed_kinds"], ["inception"])
        self.assertTrue((self.repo.baseline / "readiness.md").exists())

    def test_doctor_with_code_allows_only_discovery(self):
        (self.root / "src").mkdir(); (self.root / "src" / "app.py").write_text("print(1)\n")
        r = ce.doctor(self.repo, quick=True)
        self.assertEqual(r["allowed_kinds"], ["discovery"])

    def test_doctor_executes_capabilities(self):
        self.real_caps(test_rc=1)
        r = ce.doctor(self.repo)
        caps = next(c for c in r["checks"] if c["check"].startswith("Capabilities"))
        self.assertEqual(caps["result"], "red")
        self.assertIn("test: exit 1", caps["detail"])


class TestLedgerAndGates(RepoCase):
    def test_start_refused_when_readiness_forbids(self):
        self.green(allowed=["inception"])
        with self.assertRaises(ce.UserError):
            ce.cmd_start(self.repo, "feature", "FEAT-1", "x", "M")

    def test_start_creates_item_and_state(self):
        item = self.start_feature()
        self.assertEqual(self.repo.current, item)
        st = ce.derive(self.repo, item)
        self.assertEqual(st["kind"], "feature"); self.assertEqual(st["size"], "M")
        self.assertIn("Passwordless", (self.repo.item_dir(item) / "00-ask.md").read_text())
        self.assertEqual(ce.ledger_verify(self.repo, item), [])

    def test_ledger_chain_detects_tampering(self):
        item = self.start_feature()
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "frame"})
        p = ce.ledger_path(self.repo, item)
        lines = p.read_text().splitlines()
        ev = json.loads(lines[0]); ev["data"]["kind"] = "hotfix"
        lines[0] = json.dumps(ev, sort_keys=True); p.write_text("\n".join(lines) + "\n")
        self.assertTrue(ce.ledger_verify(self.repo, item))

    def test_agents_cannot_write_privileged_events(self):
        item = self.start_feature()
        with self.assertRaises(ce.UserError):
            ce.ledger_append(self.repo, item, "gate.decided", {"gate": "frame"})

    def test_gate_request_and_decide_with_hash(self):
        item = self.start_feature()
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "frame"})
        self.write(item, "10-frame.md", FRAME.format(flagged="no"))
        ce.ledger_append(self.repo, item, "stage.exited", {"stage": "frame"})
        pk = self.packet(item, "frame")
        ce.gate_request(self.repo, item, "frame", pk)
        self.assertIn("**Packet hash:** `", pk.read_text())
        st = ce.derive(self.repo, item)
        self.assertEqual(st["pending_gate"]["gate"], "frame")
        with self.assertRaises(ce.UserError):
            ce.gate_decide(self.repo, item, "design", "approve", "", "terminal", "s1")
        with self.assertRaises(ce.UserError):
            ce.gate_decide(self.repo, item, "frame", "reject", "", "terminal", "s1")   # note required
        ce.gate_decide(self.repo, item, "frame", "approve", "", "terminal", "s1")
        st = ce.derive(self.repo, item)
        self.assertEqual(st["gates"]["frame"]["status"], "approve"); self.assertIsNone(st["pending_gate"])

    def test_decide_fails_when_packet_changed(self):
        item = self.start_feature()
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "frame"})
        ce.ledger_append(self.repo, item, "stage.exited", {"stage": "frame"})
        pk = self.packet(item, "frame")
        ce.gate_request(self.repo, item, "frame", pk)
        pk.write_text(pk.read_text().replace("## TL;DR", "## TL;DR\nchanged after request"))
        with self.assertRaises(ce.UserError) as cm:
            ce.gate_decide(self.repo, item, "frame", "approve", "", "terminal", "s1")
        self.assertIn("hash mismatch", str(cm.exception))


class TestArtifactsAndTrace(RepoCase):
    def test_frame_passes_and_defects_are_named(self):
        item = self.start_feature()
        p = self.write(item, "10-frame.md", FRAME.format(flagged="no"))
        self.assertEqual(ce.artifact_check(self.repo, p, item), [])
        bad = FRAME.format(flagged="no").replace("| AC-2 | a link issued 16 minutes ago | the user opens it | 410 link.expired and no session | must |",
                                                 "| AC-2 | a link issued 16 minutes ago | the user opens it |  | must |")
        p.write_text(bad)
        probs = ce.artifact_check(self.repo, p, item)
        self.assertTrue(any("AC-2" in x and "Given/When/Then" in x for x in probs), probs)
        p.write_text(FRAME.format(flagged="no").replace("## Scope\n", "## Scoop\n"))
        self.assertTrue(any("missing section '## Scope'" in x for x in ce.artifact_check(self.repo, p, item)))

    def test_plan_may_not_schedule_a_protected_path(self):
        item = self.start_feature()
        self.write(item, "10-frame.md", FRAME.format(flagged="no")); self.write(item, "20-design.md", DESIGN)
        p = self.write(item, "30-plan.md", PLAN.replace("| AC-1, D-1 | src/auth/link.py |", "| AC-1, D-1 | src/auth/link.py, .github/workflows/ci.yml |", 1))
        probs = ce.artifact_check(self.repo, p, item)
        self.assertTrue(any("protected path(s) .github/workflows/ci.yml" in x for x in probs), probs)

    def test_guidance_comments_are_invisible_to_the_schema(self):
        """Templates carry worked examples in HTML comments; an agent that keeps them must not be graded on them."""
        item = self.start_feature()
        noise = ("<!-- GOOD:\n## Not a section\n| Id | Given | When | Then | Priority |\n| --- | --- | --- | --- | --- |\n"
                 "| AC-99 | example | example | example | must |\nunfilled {{placeholder}} in an example -->\n")
        p = self.write(item, "10-frame.md", FRAME.format(flagged="no").replace("## Acceptance criteria\n", noise + "## Acceptance criteria\n"))
        self.assertEqual(ce.artifact_check(self.repo, p, item), [])
        self.assertNotIn("AC-99", {r.get("id") for r in ce.rows(ce.table_under(p.read_text(), "Acceptance criteria"))})
        self.assertNotIn((2, "Not a section"), ce.headings(p.read_text()))
        for tpl in (ENGINE / "templates").rglob("*.md"):   # no template leaks an example into its schema
            self.assertFalse([h for _, h in ce.headings(tpl.read_text()) if h.startswith("GOOD") or h.startswith("BAD")], tpl)

    def test_plan_references_must_resolve_upstream(self):
        item = self.start_feature()
        self.write(item, "10-frame.md", FRAME.format(flagged="no"))
        self.write(item, "20-design.md", DESIGN)
        p = self.write(item, "30-plan.md", PLAN)
        self.assertEqual(ce.artifact_check(self.repo, p, item), [])
        p.write_text(PLAN.replace("| T-2 | expiry | AC-2, D-2 |", "| T-2 | expiry | AC-9, D-2 |"))
        self.assertTrue(any("AC-9" in x for x in ce.artifact_check(self.repo, p, item)))
        p.write_text(PLAN.replace("| 2 | `src/mail/**`, `tests/mail/**` |", "| 2 | `src/auth/**`, `tests/mail/**` |"))
        self.assertTrue(any("share file-set" in x for x in ce.artifact_check(self.repo, p, item)))

    def test_trace_matrix_finds_tests_and_gaps(self):
        item = self.start_feature()
        self.real_caps()
        self.write(item, "10-frame.md", FRAME.format(flagged="yes"))
        self.write(item, "20-design.md", DESIGN)
        self.write(item, "30-plan.md", PLAN)
        (self.root / "tests" / "auth").mkdir(parents=True)
        (self.root / "tests" / "auth" / "test_link.py").write_text("def test_ac_1_issue():\n    pass\n")
        m = ce.trace_matrix(self.repo, item)
        ac1 = next(r for r in m["criteria"] if r["criterion"] == "AC-1")
        ac2 = next(r for r in m["criteria"] if r["criterion"] == "AC-2")
        self.assertEqual(ac1["tasks"], ["T-1", "T-3"]); self.assertEqual(ac1["tests"], ["tests/auth/test_link.py"])
        self.assertEqual(ac2["tests"], [])
        self.assertTrue(any("AC-2" in g and "tests not found" in g for g in m["gaps"]))

    def test_conditions_and_bugfix_design_skip(self):
        item = self.start_feature()
        self.real_caps()
        self.write(item, "10-frame.md", FRAME.format(flagged="yes"))
        facts = ce.conditions(self.repo, item)
        self.assertTrue(facts["touches_flagged"]); self.assertFalse(facts["data_change"]); self.assertTrue(facts["size_M"])
        self.assertTrue(ce.evaluate({"any": ["data_change", {"all": ["touches_flagged", {"not": "size_L"}]}]}, facts))
        bug = self.engine.profile("bugfix")
        quiet = dict(facts, touches_flagged=False, crosses_modules=False, data_change=False, severity_s1=False)
        self.assertEqual([s["name"] for s in ce.active_stages(bug, quiet)][:3], ["frame", "plan", "build"])
        self.assertEqual(ce.next_stage(bug, quiet, "frame")["name"], "plan")
        self.assertEqual(ce.gate_before(bug, quiet, "plan"), "frame")
        self.assertEqual(ce.next_stage(bug, facts, "frame")["name"], "design")

    def test_size_overrides_merge_gates_and_add_reviewers(self):
        item = self.start_feature()
        feat = self.engine.profile("feature")
        facts = ce.conditions(self.repo, item)
        small = dict(facts, size_S=True, size_M=False, size_L=False)
        large = dict(facts, size_S=False, size_M=False, size_L=True)
        self.assertEqual(ce.gate_before(feat, facts, "plan"), "design")        # M: design gate halts before plan
        self.assertIsNone(ce.gate_before(feat, small, "plan"))                 # S: no halt between design and plan
        self.assertEqual(ce.gate_before(feat, small, "build"), "design")       # S: one packet named after the first gate
        self.assertEqual(ce.gate_before(feat, facts, "build"), "plan")
        design = ce.stage_by_name(feat, "design")
        self.assertNotIn("design-reviewer", ce.allowed_roles(feat, facts, design))
        self.assertIn("design-reviewer", ce.allowed_roles(feat, large, design))


class TestGuards(RepoCase):
    def spawn(self, role):
        return {"tool_name": "Agent", "tool_input": {"subagent_type": f"concordia:{role}", "prompt": "x"}}

    def test_gate_guard_follows_profile_and_gates(self):
        item = self.start_feature()
        self.real_caps()
        self.assertIsNone(ce.guard_agent(self.repo, self.spawn("analyst")))
        self.assertIn("not part of the frame stage", ce.guard_agent(self.repo, self.spawn("implementer"))["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertIsNone(ce.guard_agent(self.repo, {"tool_input": {"subagent_type": "Explore"}}))   # not a concordia role
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "frame"})
        self.write(item, "10-frame.md", FRAME.format(flagged="no"))
        ce.ledger_append(self.repo, item, "stage.exited", {"stage": "frame"})
        self.assertIn("not approved", ce.guard_agent(self.repo, self.spawn("architect"))["hookSpecificOutput"]["permissionDecisionReason"])
        ce.gate_request(self.repo, item, "frame", self.packet(item, "frame"))
        self.assertIsNotNone(ce.guard_agent(self.repo, self.spawn("architect")))
        ce.gate_decide(self.repo, item, "frame", "approve", "", "terminal", "s")
        self.assertIsNone(ce.guard_agent(self.repo, self.spawn("architect")))
        # conditional agent: security-architect only when flagged
        self.assertIn("conditional", ce.guard_agent(self.repo, self.spawn("security-architect"))["hookSpecificOutput"]["permissionDecisionReason"])
        self.write(item, "10-frame.md", FRAME.format(flagged="yes"))
        self.assertIsNone(ce.guard_agent(self.repo, self.spawn("security-architect")))

    def test_gate_guard_reject_rerun_and_loops(self):
        item = self.start_feature()
        self.real_caps()
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "frame"})
        self.write(item, "10-frame.md", FRAME.format(flagged="no"))
        ce.ledger_append(self.repo, item, "stage.exited", {"stage": "frame"})
        ce.gate_request(self.repo, item, "frame", self.packet(item, "frame"))
        ce.gate_decide(self.repo, item, "frame", "reject", "scope too wide", "terminal", "s")
        self.assertIsNone(ce.guard_agent(self.repo, self.spawn("analyst")))          # re-run allowed
        self.assertIsNotNone(ce.guard_agent(self.repo, self.spawn("architect")))     # next stage still blocked
        # build requires doctor green; loops re-enter build
        for stage in ("design", "plan"):
            ce.ledger_append(self.repo, item, "stage.entered", {"stage": stage}); ce.ledger_append(self.repo, item, "stage.exited", {"stage": stage})
        for g in ("frame", "design", "plan"):
            ce.gate_request(self.repo, item, g, self.packet(item, g)); ce.gate_decide(self.repo, item, g, "approve", "", "terminal", "s")
        self.write(item, "20-design.md", DESIGN); self.write(item, "30-plan.md", PLAN)
        ce.write_json(self.repo.docs / "readiness.json", {"verdict": "red", "allowed_kinds": ce.KINDS, "tree": "x"})
        self.assertIn("readiness", ce.guard_agent(self.repo, self.spawn("implementer"))["hookSpecificOutput"]["permissionDecisionReason"])
        self.green()
        self.assertIsNone(ce.guard_agent(self.repo, self.spawn("implementer")))
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "build"}); ce.ledger_append(self.repo, item, "stage.exited", {"stage": "build"})
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "verify"}); ce.ledger_append(self.repo, item, "stage.exited", {"stage": "verify"})
        self.assertIsNotNone(ce.guard_agent(self.repo, self.spawn("implementer")))   # verify exited, no loop declared → review next
        for _ in range(3):
            ce.ledger_append(self.repo, item, "loop.started", {"key": "verify_to_build", "to": "build"})
        self.assertIsNone(ce.guard_agent(self.repo, self.spawn("implementer")))
        ce.ledger_append(self.repo, item, "loop.started", {"key": "verify_to_build", "to": "build"})
        self.assertIn("loop budget", ce.guard_agent(self.repo, self.spawn("implementer"))["hookSpecificOutput"]["permissionDecisionReason"])

    def bash(self, cmd):
        return ce.guard_bash(self.repo, {"tool_name": "Bash", "tool_input": {"command": cmd}})

    def test_git_guard(self):
        self.real_caps()
        self.assertIsNotNone(self.bash("git push origin main"))
        self.assertIsNotNone(self.bash("git push --force origin feature/x"))
        self.assertIsNotNone(self.bash("git push -f"))
        for c in ("git push -uf origin feature/x", "git push origin +feature/x", "git push --force-with-lease origin feature/x"):
            self.assertIsNotNone(self.bash(c), c)
        # a commit message read from stdin (`-F -`) beside a push is not a force push (first live run)
        self.assertIsNone(self.bash("git commit -q -F - <<'EOF'\nmsg\nEOF\ngit push -u origin feature/x"))
        self.assertIsNotNone(self.bash("git commit --no-verify -m x"))
        self.assertIsNotNone(self.bash("git reset --hard HEAD~1"))
        self.assertIsNotNone(self.bash("rm -rf ."))
        self.assertIsNone(self.bash("rm -rf build/tmp"))
        self.assertIsNotNone(self.bash("echo x >> docs/concordia/work/FEAT-1/ledger.jsonl"))
        self.assertIsNotNone(self.bash("concordia ledger gate --item FEAT-1 --gate frame --decision approve"))
        self.assertIsNotNone(self.bash("concordia ledger append FEAT-1 gate.decided --data '{}'"))
        self.assertIsNone(self.bash("concordia ledger append FEAT-1 stage.entered --data '{\"stage\":\"frame\"}'"))
        self.assertIsNone(self.bash("git commit -m 'feat(FEAT-1): x'"))
        self.assertIsNone(self.bash("git push origin feature/FEAT-1"))
        self.assertIsNone(self.bash("concordia cap run test"))
        # options anywhere in a push still name the default branch (first live run: `-u` slipped past the old pattern)
        for cmd in ("git push -u origin main inception/INC-1 2>&1", "git push --set-upstream origin main",
                    "git push origin HEAD:main", "git push origin +main", "git push origin x:refs/heads/main",
                    "git push --all origin", "git push -o ci.skip origin main"):
            self.assertIsNotNone(self.bash(cmd), cmd)
        for cmd in ("git push -u origin inception/INC-1 2>&1", "git push origin HEAD:feature/FEAT-1", "git push -o main origin feature/x"):
            self.assertIsNone(self.bash(cmd), cmd)
        run(["git", "switch", "-q", "-c", "feature/FEAT-1"], self.root)
        self.assertIsNone(self.bash("git push -u origin HEAD"))
        run(["git", "switch", "-q", "main"], self.root)
        for cmd in ("git push -u origin HEAD", "git push", "git push -u origin"):
            self.assertIsNotNone(self.bash(cmd), cmd)

    def test_protected_files_may_be_read_and_staged(self):
        """Redirects that cannot write a file (`2>&1`, `>/dev/null`) and a commit trailer's `<email>` are not writes;
        both were refused in the first live run."""
        ledger = "docs/concordia/work/INC-1/ledger.jsonl"
        for cmd in (f"cat {ledger}; gh pr list --state open 2>&1", f"wc -l {ledger} >/dev/null 2>&1",
                    "git add docs/concordia/project.yaml .claude/settings.json && git commit -q -F - <<'EOF'\n"
                    "chore(concordia): initialise engine\n\nCo-Authored-By: Someone <someone@example.com>\nEOF\ngit status --short"):
            self.assertIsNone(self.bash(cmd), cmd)
        for cmd in (f"echo x >> {ledger} 2>&1", f"f={ledger}; echo x >> $f", f"cat /tmp/x > {ledger}",
                    "echo 'github: {protection: solo}' > docs/concordia/project.yaml 2>/dev/null",
                    f"tee -a {ledger} < /tmp/x", "echo x >docs/concordia/work/INC-1/state.json"):
            self.assertIsNotNone(self.bash(cmd), cmd)
        # ci_only and raw stack commands
        caps = self.repo.capabilities
        caps["commands"]["deploy-prod"] = {"cmd": "kubectl rollout prod", "ci_only": True}
        caps["commands"]["test"] = {"cmd": "pytest -q"}
        import yaml
        (self.repo.baseline / "capabilities.yaml").write_text(yaml.safe_dump(caps, sort_keys=False))
        self.assertIsNotNone(self.bash("concordia cap run deploy-prod"))
        self.assertIsNotNone(self.bash("kubectl rollout prod"))
        self.assertIsNotNone(self.bash("pytest -q tests/x.py"))
        self.assertIsNone(self.bash("pytest-cov --version"))

    def path(self, tool, p, cwd=None):
        h = {"tool_name": tool, "tool_input": {"file_path": str(self.root / p)}}
        if cwd:
            h["cwd"] = str(cwd)
        return ce.guard_path(self.repo, h)

    def test_path_guard_protects_and_scopes(self):
        item = self.start_feature()
        self.real_caps()
        self.assertIsNotNone(self.path("Edit", ".claude/settings.json"))
        self.assertIsNotNone(self.path("Write", f"docs/concordia/work/{item}/ledger.jsonl"))
        self.assertIsNotNone(self.path("Read", ".env"))
        self.assertIsNone(self.path("Read", "src/app.py"))
        self.assertIsNotNone(self.path("Edit", "docs/concordia/baseline/architecture.md"))
        self.assertIsNotNone(self.path("Edit", f"docs/concordia/work/{item}/00-ask.md"))
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "frame"})
        self.assertIsNone(self.path("Write", f"docs/concordia/work/{item}/10-frame.md"))
        self.assertIsNotNone(self.path("Write", f"docs/concordia/work/{item}/20-design.md"))
        self.assertIsNone(self.path("Write", f"docs/concordia/work/{item}/gates/GATE-frame.md"))

    def test_path_guard_keeps_the_docs_only_roles_in_docs_concordia(self):
        """The analyst, architect, security-architect, planner and retro-analyst write their artifacts, and nothing else."""
        item = self.start_feature()
        self.real_caps()
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "frame"})
        write = lambda agent, rel: ce.guard_path(self.repo, {"tool_name": "Write", "agent_type": agent,  # noqa: E731
                                                            "tool_input": {"file_path": str(self.root / rel)}})
        self.assertIsNone(write("concordia:analyst", f"docs/concordia/work/{item}/10-frame.md"))
        for agent in ("concordia:analyst", "concordia:planner", "retro-analyst"):
            self.assertIsNotNone(write(agent, "src/app.py"), agent)
            self.assertIsNotNone(write(agent, "README.md"), agent)
        self.assertIsNotNone(write("concordia:architect", str(self.tmp / "elsewhere.md")))
        self.assertIsNone(write("concordia:implementer", "src/app.py"))
        self.assertIsNone(write("concordia:release-manager", "CHANGELOG.md"))
        self.assertIsNone(ce.guard_path(self.repo, {"tool_name": "Read", "agent_type": "concordia:analyst",
                                                    "tool_input": {"file_path": str(self.root / "src/app.py")}}))

    def test_path_guard_leaves_the_judges_output_to_the_engine(self):
        """No agent, the lead included, edits a verdict: the engine writes it from the judge's final message."""
        write = lambda agent, rel: ce.guard_path(self.repo, {"tool_name": "Write", "agent_type": agent,  # noqa: E731
                                                            "tool_input": {"file_path": str(self.root / rel)}})
        item = self.start_feature()
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "review"})
        w = f"docs/concordia/work/{item}"
        for agent in ("concordia:lead", None, "concordia:code-reviewer", "concordia:implementer"):
            self.assertIsNotNone(write(agent, f"{w}/60-review.md"), agent)
            self.assertIsNotNone(write(agent, f"{w}/50-verify.md"), agent)
            self.assertIsNotNone(write(agent, f"{w}/evidence/review-code-reviewer.md"), agent)
        self.assertIsNone(write("concordia:lead", f"{w}/evidence/ac-3.http"))
        self.assertIsNone(ce.guard_path(self.repo, {"tool_name": "Read", "tool_input": {"file_path": str(self.root / w / "60-review.md")}}))
        ce.cmd_start(self.repo, "inception", "INC-1", "A roster tool", "S")
        ce.ledger_append(self.repo, "INC-1", "stage.entered", {"stage": "review"})
        self.assertIsNone(write("concordia:security-architect", "docs/concordia/work/INC-1/60-review.md"))   # a non-judging reviewer
        self.assertIsNotNone(write("concordia:lead", "docs/concordia/work/INC-1/60-review.md"))

    def test_stop_guards(self):
        item = self.start_feature()
        self.real_caps(test_rc=1)
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "build"})
        probs = ce.stop_tests(self.repo, {"agent_type": "concordia:implementer", "agent_id": "a1", "cwd": str(self.root)})
        self.assertTrue(probs and "test-changed" in probs[0])
        self.assertEqual(ce.stop_tests(self.repo, {"agent_type": "concordia:verifier", "cwd": str(self.root)}), [])
        self.real_caps(test_rc=0)
        self.assertEqual(ce.stop_tests(self.repo, {"agent_type": "concordia:implementer", "agent_id": "a1", "cwd": str(self.root)}), [])
        # artifact guard: analyst must leave a valid frame
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "frame"})
        self.assertTrue(ce.stop_artifacts(self.repo, {"agent_type": "concordia:analyst"}))
        self.write(item, "10-frame.md", FRAME.format(flagged="no"))
        self.assertEqual(ce.stop_artifacts(self.repo, {"agent_type": "concordia:analyst"}), [])
        self.assertEqual(ce.stop_artifacts(self.repo, {"agent_type": "concordia:implementer"}), [])   # not this stage's role

    def test_task_done_runs_declared_test(self):
        item = self.start_feature()
        self.real_caps(test_rc=0)
        self.write(item, "30-plan.md", PLAN)
        self.assertEqual(ce.task_done(self.repo, {"task_subject": "T-1 issue link"}), [])
        self.real_caps(test_rc=1)
        self.assertTrue(ce.task_done(self.repo, {"task_subject": "T-1 issue link"}))
        self.assertEqual(ce.task_done(self.repo, {"task_subject": "unrelated"}), [])


class TestCost(RepoCase):
    def test_transcript_usage_and_cost_meter(self):
        item = self.start_feature()
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "build"})
        t = self.tmp / "agent-1.jsonl"; t.write_text(TRANSCRIPT + "\n")
        u = ce.transcript_usage(t)
        self.assertEqual(u["tokens"], {"input": 2500, "output": 500, "cache_read": 11000, "cache_write": 100})
        self.assertEqual(u["model"], "claude-sonnet-4-5"); self.assertEqual(u["wall_s"], 65)
        self.assertIsNone(ce.transcript_usage(self.tmp / "nothing.jsonl")["tokens"])
        ce.cost_meter(self.repo, {"agent_type": "concordia:implementer", "agent_transcript_path": str(t)})
        self.repo.engine.config["prices"]["sonnet"] = {"input_per_m": 3, "output_per_m": 15, "cache_read_per_m": 0.3, "cache_write_per_m": 3.75}
        c = ce.cost_summary(self.repo, item)
        self.assertEqual(c["tokens"], 14100); self.assertAlmostEqual(c["usd"], 0.0187, places=4)   # 2500*3 + 500*15 + 11000*0.3 + 100*3.75 = 18675 µ$
        self.assertEqual(c["by_stage"]["build"]["tokens"], 14100)
        # lead transcript is metered incrementally
        main = self.tmp / "main.jsonl"; main.write_text(TRANSCRIPT + "\n")
        ce.cost_meter(self.repo, {"transcript_path": str(main)})
        self.assertIsNone(ce.cost_meter(self.repo, {"transcript_path": str(main)}))   # nothing new
        main.write_text(TRANSCRIPT + "\n" + TRANSCRIPT.splitlines()[1] + "\n")
        ev = ce.cost_meter(self.repo, {"transcript_path": str(main)})
        self.assertEqual(ev["data"]["tokens"]["input"], 1000)

    def test_budget_guard(self):
        item = self.start_feature()
        self.real_caps()
        for _ in range(40):
            ce.ledger_append(self.repo, item, "stage.cost", {"stage": "frame", "tokens": {"input": 60000, "output": 10000}})
        out = ce.guard_budget(self.repo, {"tool_input": {"subagent_type": "concordia:analyst"}})
        self.assertIsNotNone(out); self.assertIn("budget", out["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertIsNone(ce.guard_budget(self.repo, {"tool_input": {"subagent_type": "Explore"}}))


class TestCliAndHooks(RepoCase):
    def test_hook_wrappers_speak_hook_json(self):
        self.start_feature()
        env = {"CLAUDE_PROJECT_DIR": str(self.root), "CLAUDE_PLUGIN_ROOT": str(ENGINE)}
        cp = subprocess.run([sys.executable, str(ENGINE / "hooks" / "git-guard.py")], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push origin main"}}),
                            capture_output=True, text=True, env={**os.environ, **env})
        self.assertEqual(cp.returncode, 0)
        self.assertEqual(json.loads(cp.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")
        cp = subprocess.run([sys.executable, str(ENGINE / "hooks" / "gate-guard.py")], input=json.dumps({"tool_name": "Agent", "tool_input": {"subagent_type": "concordia:analyst"}}),
                            capture_output=True, text=True, env={**os.environ, **env})
        self.assertEqual((cp.returncode, cp.stdout.strip()), (0, ""))
        cp = subprocess.run([sys.executable, str(ENGINE / "hooks" / "test-guard.py")], input=json.dumps({"agent_type": "concordia:implementer", "cwd": str(self.root)}),
                            capture_output=True, text=True, env={**os.environ, **env})
        self.assertEqual(cp.returncode, 2); self.assertIn("not configured", cp.stderr)

    def test_cli_round_trip(self):
        item = self.start_feature()
        self.real_caps()
        c = [sys.executable, str(ENGINE / "bin" / "concordia"), "--root", str(self.root)]
        self.assertEqual(run(c + ["profile", "check"], self.root).returncode, 0)
        self.assertEqual(run(c + ["ledger", "append", item, "stage.entered", "--data", '{"stage":"frame"}'], self.root).returncode, 0)
        self.write(item, "10-frame.md", FRAME.format(flagged="no"))
        self.assertEqual(run(c + ["artifact", "check", str(self.repo.item_dir(item) / "10-frame.md")], self.root).returncode, 0)
        self.assertEqual(run(c + ["ledger", "append", item, "stage.exited", "--data", '{"stage":"frame"}'], self.root).returncode, 0)
        self.packet(item, "frame")
        self.assertEqual(run(c + ["ledger", "request", item, "--gate", "frame"], self.root).returncode, 0)
        bad = run(c + ["ledger", "append", item, "action.executed", "--data", "{}", "--privileged"], self.root, check=False)
        self.assertEqual(bad.returncode, 1); self.assertIn("CONCORDIA_CI", bad.stderr)
        ok = run(c + ["ledger", "gate", "--item", item, "--gate", "frame", "--decision", "approve", "--surface", "terminal", "--session", "s"], self.root)
        self.assertIn("recorded gate.decided", ok.stdout)
        nxt = json.loads(run(c + ["profile", "next", item], self.root).stdout)
        self.assertEqual(nxt["stage"], "design"); self.assertEqual(nxt["gate_before"], "frame")
        st = run(c + ["status"], self.root).stdout
        self.assertIn(item, st); self.assertIn("lead: next stage", st)
        rep = run(c + ["report", item], self.root).stdout
        self.assertIn("## Gates", rep); self.assertIn("approve", rep)
        self.assertEqual(run(c + ["ledger", "verify", item], self.root).stdout.strip(), "ok")
        self.assertEqual(run(c + ["cap", "run", "test-one", "--env", "TEST=tests/x.py::t"], self.root, check=False).returncode, 0)
        self.assertEqual(run(c + ["cap", "run", "test-one"], self.root, check=False).returncode, 1)


class TestEvidence(RepoCase):
    """`packet evidence`: every row computed, re-rendered into the packet on request, annotations kept, hash stamped."""

    def staged(self):
        from _evidence_fixtures import ADR_014, BUILD, REVIEW, VERIFY  # noqa: F401
        item = self.start_feature()
        self.real_caps()
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "frame"})
        self.write(item, "10-frame.md", FRAME.format(flagged="yes"))
        ce.ledger_append(self.repo, item, "stage.exited", {"stage": "frame"})
        self.write(item, "20-design.md", DESIGN)
        self.write(item, "30-plan.md", PLAN)
        self.write(item, "40-build.md", BUILD)
        self.write(item, "50-verify.md", VERIFY)
        self.write(item, "60-review.md", REVIEW)
        ce.ledger_append(self.repo, item, "stage.cost", {"stage": "frame", "loop": 1, "agent": "analyst", "model": "claude-opus-4", "tier": "judgment",
                                                         "tokens": {"input": 1000, "output": 200, "cache_read": 0, "cache_write": 0}, "wall_s": 90})
        return item

    def value(self, ev, check):
        return next(r["value"] for r in ev["rows"] if r["check"] == check)

    def test_frame_design_plan_rows_are_computed(self):
        from _evidence_fixtures import ADR_014
        item = self.staged()
        f = ce.evidence(self.repo, item, "frame")
        self.assertEqual(self.value(f, "Acceptance criteria"), "2 (must 2 · should 0)")
        self.assertEqual(self.value(f, "Criteria that are Given/When/Then"), "2 of 2")
        self.assertEqual(self.value(f, "Open questions"), "open 0 · assumed 1 · answered 0")
        self.assertIn("flagged yes", self.value(f, "Size inputs")); self.assertIn("computed size M", self.value(f, "Size inputs"))
        self.assertEqual(self.value(f, "Scope out lines"), "1")
        d = ce.evidence(self.repo, item, "design")
        self.assertEqual(self.value(d, "AC → D coverage"), "2 of 2 covered")
        self.assertIn("ADR-014 (file missing)", self.value(d, "ADRs"))          # the design names an ADR nobody wrote
        self.assertEqual(self.value(d, "Threat model present"), "no")          # flagged module, prose instead of a table
        self.assertEqual(self.value(d, "Contracts changed"), "1, breaking 0")
        self.write(item, "adr/ADR-014.md", ADR_014)
        self.assertEqual(self.value(ce.evidence(self.repo, item, "design"), "ADRs"), "1, each with ≥ 1 rejected alternative: yes")
        p = ce.evidence(self.repo, item, "plan")
        self.assertEqual(self.value(p, "T → AC coverage"), "2 of 2 ACs; tasks without a test 0")
        self.assertEqual(self.value(p, "Tracks"), "2, file-set overlap: none")
        self.assertEqual(self.value(p, "Largest task"), "S, T-1")
        self.assertEqual(self.value(p, "Loop-risk note present"), "yes")
        self.write(item, "30-plan.md", PLAN.replace("`src/mail/**`, `tests/mail/**`", "`src/auth/**`, `tests/mail/**`"))
        self.assertIn("1∩2: src/auth/**", self.value(ce.evidence(self.repo, item, "plan"), "Tracks"))

    def test_merge_rows_count_verdicts_findings_diff_and_run_the_suite_once(self):
        item = self.staged()
        (self.root / "src" / "auth").mkdir(parents=True); (self.root / "src" / "auth" / "link.py").write_text("x = 1\n")
        run(["git", "checkout", "-qb", "feature/FEAT-1"], self.root); run(["git", "add", "src"], self.root)
        run(["git", "commit", "-qm", "feat(FEAT-1): link (Task: T-1)"], self.root)
        m = ce.evidence(self.repo, item, "merge")
        self.assertEqual(self.value(m, "Verification"), "pass 1 · fail 1 · blocked 0 · loops 0")
        self.assertEqual(self.value(m, "Findings"), "blocker 1 · major 1 · minor 0 · nit 1 · open 2")
        self.assertTrue(self.value(m, "Test suite").startswith("pass ·"))
        self.assertIn("files 1 · +1 −0 · commits 1 (vs main)", self.value(m, "Diff"))
        self.assertTrue(self.value(m, "Deviations from plan").startswith("1 (T-2:"))
        self.assertTrue(self.value(m, "Test changes for review").startswith("1 ("))
        self.assertIn("tokens 1,200", self.value(m, "Cost to date"))
        self.assertEqual(m["tables"][0]["title"], "Traceability matrix")
        m2 = ce.evidence(self.repo, item, "merge")
        self.assertIn("cached for this tree", self.value(m2, "Test suite"))   # same tree: the suite did not run again
        self.assertNotIn("cached", self.value(m, "Test suite")); self.assertEqual(self.value(m, "Test suite").split(" (")[0], self.value(m2, "Test suite").split(" (")[0])
        (self.root / "src" / "auth" / "link.py").write_text("x = 2\n")
        self.assertNotIn("cached", self.value(ce.evidence(self.repo, item, "merge"), "Test suite"))
        self.real_caps(test_rc=1)
        (self.root / "src" / "auth" / "link.py").write_text("x = 3\n")
        self.assertTrue(self.value(ce.evidence(self.repo, item, "merge"), "Test suite").startswith("fail ·"))

    def test_request_renders_evidence_keeps_notes_and_binds_the_hash(self):
        item = self.staged()
        pk = self.packet(item, "frame")
        self.assertIn("| x | 1 |", pk.read_text())                            # what an agent might have typed
        ev = ce.gate_request(self.repo, item, "frame", pk)
        text = pk.read_text()
        self.assertNotIn("| x | 1 |", text)                                   # replaced by the computed block
        self.assertIn("| Acceptance criteria | 2 (must 2 · should 0) |", text)
        self.assertEqual(ce.evidence_hash_in(text), ev["data"]["evidence_hash"])
        self.assertEqual(ce.packet_hash(pk), ev["data"]["packet_hash"])
        ce.gate_decide(self.repo, item, "frame", "reject", "AC-2 needs the DST case", "terminal", "s1")
        pk.write_text(text.replace("Evidence hash:", "Note: AC-2 will gain a DST row on re-run.\nEvidence hash:"))
        ce.gate_request(self.repo, item, "frame", pk)
        text = pk.read_text()
        self.assertEqual(text.count("Note: AC-2 will gain a DST row"), 1)     # annotation survives a re-render, once
        self.assertEqual(text.count("Evidence hash:"), 1)
        self.assertIn("## Risks you should weigh", text)                      # the sections after Evidence are intact
        pk.write_text(text.replace("## Evidence", "## Proof"))
        with self.assertRaises(ce.UserError):
            ce.gate_request(self.repo, item, "frame", pk)

    def test_baseline_decision_reaches_the_baseline_ledger(self):
        self.green()
        ce.cmd_start(self.repo, "discovery", "DISC-1", "Onboard the billing service")
        pk = self.packet("DISC-1", "baseline")
        ce.gate_request(self.repo, "DISC-1", "baseline", pk)
        self.assertIn("| Doctor | green", pk.read_text())
        ce.gate_decide(self.repo, "DISC-1", "baseline", "approve", "", "terminal", "s1")
        bl = [e for e in ce.ledger_read(self.repo, "baseline") if e["event"] == "gate.decided"]
        self.assertEqual(bl[-1]["data"]["item"], "DISC-1")
        self.assertEqual(ce.derive(self.repo, "DISC-1")["gates"]["baseline"]["status"], "approve")

    def test_cli_packet_evidence(self):
        item = self.staged()
        self.packet(item, "plan")
        env = {"CLAUDE_PLUGIN_ROOT": str(ENGINE), "CLAUDE_PROJECT_DIR": str(self.root)}
        c = [sys.executable, str(ENGINE / "bin" / "concordia_engine.py"), "packet", "evidence", item]
        self.assertEqual(json.loads(run(c + ["--gate", "plan", "--json"], self.root, env).stdout)["gate"], "plan")
        self.assertIn("written into", run(c + ["--gate", "plan", "--write"], self.root, env).stdout)
        self.assertIn("| Tracks | 2, file-set overlap: none |", (self.repo.item_dir(item) / "gates" / "GATE-plan.md").read_text())
        cp = run(c + ["--gate", "deploy", "--write"], self.root, env, check=False)
        self.assertEqual(cp.returncode, 1); self.assertIn("does not exist", cp.stderr + cp.stdout)


PRE_TOOL_GUARDS = ["gate-guard", "budget-guard", "git-guard", "path-guard", "handback-guard"]
STOP_HOOKS = ["artifact-guard", "test-guard", "task-guard", "cost-meter"]


def run_wrapper(name, payload, cwd, extra_env=None):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(cwd), "CLAUDE_PLUGIN_ROOT": str(ENGINE), **(extra_env or {})}
    return subprocess.run([sys.executable, str(ENGINE / "hooks" / f"{name}.py")], input=json.dumps(payload),
                          capture_output=True, text=True, cwd=cwd, env=env)


class TestMemoryAdapter(RepoCase):
    """The optional agent-memory adapter: checkpoints at stage boundaries, feedback from verify and review, rollback on a
    rejected gate's re-run; never a ledger event, never a failed command."""

    FAKE = Path(__file__).resolve().parent / "fake_agent_memory.py"

    def memory_on(self, version="0.3.0"):
        os.environ["CONCORDIA_MEMORY_SERVER"] = "1"
        os.environ["CONCORDIA_MEMORY_CMD"] = f"{sys.executable} {self.FAKE}"
        os.environ["FAKE_MEMORY_LOG"] = str(self.tmp / "memory-ops.jsonl")
        os.environ["FAKE_MEMORY_VERSION"] = version
        r = ce.doctor(self.repo, quick=True)
        self.assertTrue(r["memory_server"], [c for c in r["checks"] if "emory" in c["check"]])

    def logged(self):
        p = self.tmp / "memory-ops.jsonl"
        return [json.loads(line) for line in p.read_text().splitlines()] if p.exists() else []

    def ops(self, ev):
        return ce.memory_ops(self.repo, "FEAT-1", ev)

    def enter(self, stage):
        return ce.ledger_append(self.repo, "FEAT-1", "stage.entered", {"stage": stage})

    def test_ops_for_stage_boundaries_verify_and_review(self):
        from _evidence_fixtures import REVIEW, VERIFY
        item = self.start_feature()
        ev = self.enter("frame")
        self.assertEqual(self.ops(ev), [{"op": "checkpoint", "agent": "concordia", "item": item, "label": "FEAT-1:frame:enter"}])
        self.write(item, "50-verify.md", VERIFY)
        ops = self.ops({"event": "stage.exited", "seq": 99, "data": {"stage": "verify"}})
        self.assertEqual([o["op"] for o in ops], ["resolve", "remember", "checkpoint"])
        self.assertEqual(ops[0]["tags"], ["ac-1"])
        fb = ops[1]
        self.assertEqual((fb["kind"], fb["key"], fb["tags"], fb["item"]), ("feedback", "FEAT-1:verify:AC-2", ["ac-2", "verify"], item))
        self.assertIn("500 stack trace", fb["content"])
        self.assertEqual(ops[2]["label"], "FEAT-1:verify:exit")
        self.write(item, "60-review.md", REVIEW)
        ops = self.ops({"event": "stage.exited", "seq": 99, "data": {"stage": "review"}})
        by = {(o["op"], (o.get("key") or o["tags"][0])) for o in ops if o["op"] != "checkpoint"}
        self.assertEqual(by, {("remember", "FEAT-1:review:F-1"), ("resolve", "f-2"), ("remember", "FEAT-1:review:F-3")})
        self.assertEqual(self.ops({"event": "stage.exited", "seq": 99, "data": {"stage": "plan"}}),
                         [{"op": "checkpoint", "agent": "concordia", "item": item, "label": "FEAT-1:plan:exit"}])
        self.assertEqual(self.ops({"event": "gate.requested", "seq": 99, "data": {"gate": "frame"}}), [])

    def test_rollback_only_when_a_gate_rejection_or_budget_cut_reruns_a_stage(self):
        item = self.start_feature()
        self.real_caps()
        self.enter("frame")
        self.write(item, "10-frame.md", FRAME.format(flagged="no"))
        ce.ledger_append(self.repo, item, "stage.exited", {"stage": "frame"})
        ce.gate_request(self.repo, item, "frame", self.packet(item, "frame"))
        ce.gate_decide(self.repo, item, "frame", "reject", "scope too wide", "terminal", "s")
        ce.ledger_append(self.repo, item, "loop.started", {"key": "gate_reject", "to": "frame"})
        rerun = self.enter("frame")
        self.assertEqual([o["op"] for o in self.ops(rerun)], ["rollback", "checkpoint"])
        self.assertEqual(self.ops(rerun)[0]["to_checkpoint"], "FEAT-1:frame:enter")
        # an ordinary verify→build loop fixes forward
        for stage in ("build", "verify"):
            self.enter(stage); ce.ledger_append(self.repo, item, "stage.exited", {"stage": stage})
        ce.ledger_append(self.repo, item, "loop.started", {"key": "verify_to_build", "to": "build"})
        self.assertEqual([o["op"] for o in self.ops(self.enter("build"))], ["checkpoint"])
        # the budget gate sending the item back to frame is a cut in scope
        cfg = self.engine.config["memory"]
        cfg["rollback_only_on"] = ["gate_reject"]
        ev = {"event": "stage.entered", "seq": 10**6, "data": {"stage": "frame"}}
        ce.ledger_append(self.repo, item, "gate.requested", {"gate": "budget", "packet_hash": "h"})
        ce.ledger_append(self.repo, item, "gate.decided", {"gate": "budget", "decision": "approve-with-changes", "note": "cut",
                                                           "packet_hash": "h"}, privileged=True)
        self.assertEqual([o["op"] for o in self.ops(ev)], ["checkpoint"])   # only a budget decision since the last frame entry
        cfg["rollback_only_on"] = ["budget_cut_scope"]
        self.assertEqual([o["op"] for o in self.ops(ev)], ["rollback", "checkpoint"])
        cfg["rollback_only_on"] = []
        self.assertEqual([o["op"] for o in self.ops(ev)], ["checkpoint"])

    def test_sync_runs_only_when_enabled_and_never_adds_ledger_events(self):
        from _evidence_fixtures import VERIFY
        item = self.start_feature()
        self.enter("frame")                                        # server absent: nothing called
        self.assertEqual(self.logged(), [])
        self.memory_on()
        self.enter("design")
        self.write(item, "50-verify.md", VERIFY)
        ce.ledger_append(self.repo, item, "stage.exited", {"stage": "verify"})
        log = self.logged()
        self.assertEqual([[o["op"] for o in x["ops"]] for x in log], [["checkpoint"], ["resolve", "remember", "checkpoint"]])
        self.assertEqual(log[0]["cwd"], str(self.root))
        events = [e["event"] for e in ce.ledger_read(self.repo, item)]
        self.assertEqual(events, ["item.created", "stage.entered", "stage.entered", "stage.exited"])   # nothing of its own
        os.environ["CONCORDIA_CI"] = "1"                         # CI never has the server
        self.enter("plan")
        os.environ.pop("CONCORDIA_CI")
        self.assertEqual(len(self.logged()), 2)
        os.environ["FAKE_MEMORY_FAIL"] = "1"                     # a broken server degrades loudly, never blocks
        import contextlib
        import io
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            ev = self.enter("build")
        self.assertEqual(ev["event"], "stage.entered")
        self.assertIn("memory adapter: checkpoint: boom", err.getvalue())

    def test_doctor_detects_and_gates_the_adapter(self):
        def check(r, name):
            return next(c for c in r["checks"] if c["check"].startswith(name))
        r = ce.doctor(self.repo, quick=True)
        self.assertFalse(r["memory_server"])
        self.assertEqual(check(r, "Memory server")["result"], "yellow")
        self.assertFalse(any(c["check"].startswith("Memory settings") for c in r["checks"]))
        self.memory_on()
        r = ce.doctor(self.repo, quick=True)
        self.assertEqual((check(r, "Memory server")["result"], check(r, "Memory settings")["result"]), ("green", "green"))
        os.environ["FAKE_MEMORY_VERSION"] = "0.2.0"
        r = ce.doctor(self.repo, quick=True)
        self.assertFalse(r["memory_server"])
        self.assertIn("needs 0.3.0", check(r, "Memory server")["detail"])
        os.environ["FAKE_MEMORY_VERSION"] = "0.3.0"
        caps = self.repo.capabilities
        caps["packages"] = [{"name": "api", "root": "packages/api"}]
        import yaml
        (self.repo.baseline / "capabilities.yaml").write_text(yaml.safe_dump(caps, sort_keys=False))
        r = ce.doctor(self.repo, quick=True)
        self.assertFalse(r["memory_server"])
        self.assertIn("packages/api", check(r, "Memory server")["detail"])
        (self.root / "packages" / "api").mkdir(parents=True)
        (self.root / "packages" / "api" / ".agent-memory").write_text("api\n")
        self.assertTrue(ce.doctor(self.repo, quick=True)["memory_server"])
        # judging roles must stay cold whenever the server is configured: missing settings turn doctor red
        settings = json.loads((self.root / ".claude" / "settings.json").read_text())
        settings["env"]["AGENT_MEMORY_BRIEFING_SKIP"] = "concordia:verifier"
        (self.root / ".claude" / "settings.json").write_text(json.dumps(settings))
        r = ce.doctor(self.repo, quick=True)
        self.assertEqual(check(r, "Memory settings")["result"], "red")
        self.assertIn("concordia:code-reviewer", check(r, "Memory settings")["detail"])
        ce.cmd_init(self.repo)                                   # init merges the missing roles back
        self.assertEqual(check(ce.doctor(self.repo, quick=True), "Memory settings")["result"], "green")

    def test_init_writes_memory_settings_and_keeps_the_repos_own(self):
        s = json.loads((self.root / ".claude" / "settings.json").read_text())
        skip = s["env"]["AGENT_MEMORY_BRIEFING_SKIP"].split(",")
        self.assertEqual(set(skip), {f"concordia:{r}" for r in ce.JUDGING_ROLES})
        self.assertIn("concordia:implementer=600", s["env"]["AGENT_MEMORY_BRIEFING_TOKENS"])
        self.assertEqual(s["env"]["AGENT_MEMORY_ITEM_FILE"], "docs/concordia/.current")   # agent-memory assumes no file
        self.assertIn("mcp__memory__rollback", s["permissions"]["deny"])
        s["env"] = {"AGENT_MEMORY_BRIEFING_SKIP": "my-reviewer", "AGENT_MEMORY_BRIEFING_TOKENS": "*=500"}
        (self.root / ".claude" / "settings.json").write_text(json.dumps(s))
        ce.cmd_init(self.repo)
        env = json.loads((self.root / ".claude" / "settings.json").read_text())["env"]
        self.assertEqual(env["AGENT_MEMORY_BRIEFING_SKIP"].split(",")[0], "my-reviewer")
        self.assertEqual(len(env["AGENT_MEMORY_BRIEFING_SKIP"].split(",")), 5)
        self.assertEqual(env["AGENT_MEMORY_BRIEFING_TOKENS"], "*=500")

    def test_git_guard_keeps_the_memory_cli_and_database_from_agents(self):
        bash = lambda c: ce.guard_bash(self.repo, {"tool_name": "Bash", "tool_input": {"command": c}})  # noqa: E731
        self.assertIsNotNone(bash("agent-memory briefing --agent concordia:implementer"))
        self.assertIsNotNone(bash("cd /x && agent-memory apply < ops.json"))
        self.assertIsNotNone(bash("sqlite3 ~/.local/share/agent-memory/memory.db 'select * from memories'"))
        self.assertIsNone(bash("cat .claude/agent-memory/lead/MEMORY.md"))

    def test_judging_roles_have_no_memory_tools(self):
        for f in (ENGINE / "agents").glob("*.md"):
            tools = next(l for l in f.read_text().splitlines() if l.startswith("tools:"))
            has = "mcp__memory__" in tools
            if f.stem in ce.JUDGING_ROLES:
                self.assertFalse(has, f.stem)
            self.assertEqual(has, f.stem in ("lead", "retro-analyst"), f.stem)
            self.assertNotIn("mcp__memory__rollback", tools)

    @unittest.skipUnless(os.environ.get("CONCORDIA_TEST_AGENT_MEMORY"), "set CONCORDIA_TEST_AGENT_MEMORY to an agent-memory command")
    def test_with_the_real_server_feedback_reaches_the_implementer_and_a_pass_resolves_it(self):
        """The build spec's criterion, against the real agent-memory CLI."""
        from _evidence_fixtures import VERIFY
        item = self.start_feature()
        os.environ["AGENT_MEMORY_DB"] = str(self.tmp / "memory.db")
        self.addCleanup(os.environ.pop, "AGENT_MEMORY_DB", None)
        self.memory_on()
        os.environ["CONCORDIA_MEMORY_CMD"] = os.environ["CONCORDIA_TEST_AGENT_MEMORY"]
        cmd = os.environ["CONCORDIA_TEST_AGENT_MEMORY"].split()
        brief = lambda: run([*cmd, "briefing", "--agent", "concordia:implementer", "--item", item], self.root).stdout  # noqa: E731
        for stage in ("build", "verify"):
            self.enter(stage)
        self.write(item, "50-verify.md", VERIFY)
        ce.ledger_append(self.repo, item, "stage.exited", {"stage": "verify"})
        b = brief()
        self.assertIn("Open feedback", b)
        self.assertIn("AC-2 fail", b)
        self.assertIn("FEAT-1:verify:exit", b)
        self.write(item, "50-verify.md", VERIFY.replace("| AC-2 | fail |", "| AC-2 | pass |"))
        ce.ledger_append(self.repo, item, "loop.started", {"key": "verify_to_build", "to": "build"})
        self.enter("build"); self.enter("verify")
        ce.ledger_append(self.repo, item, "stage.exited", {"stage": "verify"})
        self.assertNotIn("AC-2 fail", brief())


class TestComplete(RepoCase):
    """`concordia complete`: a profile's on_complete actions run only after the last stage, write only what a gate
    approved, and turn remote work into action.requested."""

    def decide(self, item, gate, decision="approve"):
        ce.ledger_append(self.repo, item, "gate.decided", {"gate": gate, "decision": decision, "packet_hash": "0" * 64},
                         actor="owner", privileged=True)

    def walk(self, kind, item, upto=None, gates=()):
        """Enter and exit every active stage of the kind (to `upto`, exclusive), deciding the named gates after the
        stage that carries them."""
        self.green()
        ce.cmd_start(self.repo, kind, item, "ask", "S")
        prof = self.engine.profile(kind)
        for s in ce.active_stages(prof, ce.conditions(self.repo, item)):
            if s["name"] == upto:
                return
            ce.ledger_append(self.repo, item, "stage.entered", {"stage": s["name"]})
            ce.ledger_append(self.repo, item, "stage.exited", {"stage": s["name"]})
            for g in gates:
                if s.get("gate") == g or (s["name"] == "release" and g == "baseline"):
                    self.decide(item, g)

    def test_refuses_until_the_last_stage_exits_and_nothing_is_pending(self):
        self.walk("hotfix", "HOT-1", upto="learn")
        with self.assertRaisesRegex(ce.UserError, "last stage \\(learn\\) has not exited"):
            ce.complete(self.repo, "HOT-1")
        ce.ledger_append(self.repo, "HOT-1", "stage.entered", {"stage": "learn"})
        ce.ledger_append(self.repo, "HOT-1", "stage.exited", {"stage": "learn"})
        ce.ledger_append(self.repo, "HOT-1", "action.requested", {"action": "push"})
        with self.assertRaisesRegex(ce.UserError, "waiting for CI: push"):
            ce.complete(self.repo, "HOT-1")
        self.assertFalse(ce.derive(self.repo, "HOT-1")["completed"])
        self.assertEqual(sorted(p.name for p in self.repo.work.iterdir()), ["HOT-1"])        # nothing was created

    def test_hotfix_opens_its_post_hoc_bugfix_item_once(self):
        self.walk("hotfix", "HOT-1")
        self.write("HOT-1", "10-frame.md", "# HOT-1 · Reproduction\n\n## Symptom\nCheckout returns 500 for EU cards.\n")
        (self.repo.baseline / "backlog.md").write_text("# Backlog\n\n| Order | Id (reserved) | Kind | Title | Why now | Depends on | Size (guess) | Status |\n"
                                                      "| --- | --- | --- | --- | --- | --- | --- | --- |\n| 1 | BUG-1 | bugfix | reserved | — | — | S | ready |\n")
        res = ce.complete(self.repo, "HOT-1")
        self.assertEqual(res["actions"], [{"action": "create_item", "items": ["BUG-2"]}])   # past the reserved BUG-1
        created = next(e for e in ce.ledger_read(self.repo, "BUG-2") if e["event"] == "item.created")
        self.assertEqual((created["data"]["kind"], created["data"]["parent"]), ("bugfix", "HOT-1"))
        ask = (self.repo.item_dir("BUG-2") / "00-ask.md").read_text()
        self.assertIn("Post-hoc design and review of hotfix HOT-1", ask)
        self.assertIn("Checkout returns 500 for EU cards.", ask)                         # ask_from: 10-frame.md
        self.assertEqual(self.repo.current, "HOT-1")                                     # the new item does not take over
        done = ce.ledger_read(self.repo, "HOT-1")[-1]
        self.assertEqual((done["event"], done["data"]["actions"][0]["items"]), ("item.completed", ["BUG-2"]))
        with self.assertRaisesRegex(ce.UserError, "already completed"):
            ce.complete(self.repo, "HOT-1")

    def test_spike_merges_only_an_approved_adr_and_requests_the_branch_actions(self):
        self.walk("spike", "SPK-1")
        adr = self.repo.item_dir("SPK-1") / "adr" / "ADR-001-queue.md"
        adr.parent.mkdir(parents=True)
        adr.write_text("<!-- concordia: kind=adr schema=1 -->\n# ADR-001 · Use a queue\n\n**Status:** proposed\n\n## Decision\nQueue it.\n")
        (self.repo.baseline / "adr").mkdir(exist_ok=True)
        (self.repo.baseline / "adr" / "ADR-001.md").write_text("# ADR-001 · Existing\n")
        with self.assertRaisesRegex(ce.UserError, "decision gate is not approved"):
            ce.complete(self.repo, "SPK-1", dry_run=True)
        self.decide("SPK-1", "decision", "approve-with-changes")
        res = ce.complete(self.repo, "SPK-1")
        merged = self.repo.baseline / "adr" / "ADR-002-queue.md"
        text = merged.read_text()
        self.assertIn("# ADR-002 · Use a queue", text)
        self.assertIn("**Status:** accepted", text)
        self.assertIn("Accepted at the decision gate of SPK-1", text)
        self.assertEqual([a["action"] for a in res["actions"]], ["merge_adr_to_baseline", "close_pr", "archive_branch"])
        st = ce.derive(self.repo, "SPK-1")
        self.assertTrue(st["completed"])
        self.assertEqual([a["action"] for a in st["pending_actions"]], ["close-pr", "archive-branch"])   # CI executes them
        req = next(e for e in ce.ledger_read(self.repo, "SPK-1") if e["event"] == "action.requested")
        self.assertIs(req["data"]["merge"], False)
        self.assertEqual(next(r for r in ce.status(self.repo) if r["id"] == "SPK-1")["waiting"], "ci: close-pr")

    def test_backlog_chores_skip_closed_and_existing_items_and_dry_run_writes_nothing(self):
        self.walk("discovery", "DISC-1")
        ce.cmd_start(self.repo, "chore", "CHORE-2", "already started", "S", make_current=False)
        (self.repo.baseline / "backlog.md").write_text(
            "# Backlog\n\n| Order | Id (reserved) | Kind | Title | Why now | Depends on | Size (guess) | Status |\n"
            "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
            "| 1 | CHORE-1 | chore | lint | done in DISC-1 | — | S | done |\n"
            "| 2 | CHORE-2 | chore | tests | started | — | S | ready |\n"
            "| 3 | CHORE-3 | chore | coverage floor | measures nothing yet | — | M | ready |\n"
            "| 4 | FEAT-1 | feature | numbering | next feature | — | M | ready |\n")
        before = ce.ledger_read(self.repo, "DISC-1")
        plan = ce.complete(self.repo, "DISC-1", dry_run=True)
        self.assertEqual(plan["actions"][0], {"action": "create_items_from_backlog", "items": ["CHORE-3"]})
        self.assertEqual(ce.ledger_read(self.repo, "DISC-1"), before)
        self.assertFalse(self.repo.item_dir("CHORE-3").exists())
        ce.complete(self.repo, "DISC-1")
        st = ce.derive(self.repo, "CHORE-3")
        self.assertEqual((st["kind"], st["size"]), ("chore", "M"))
        self.assertIn("coverage floor. Why now: measures nothing yet.", (self.repo.item_dir("CHORE-3") / "00-ask.md").read_text())

    def test_charter_promotion_needs_the_frame_as_approved_and_the_baseline_gate(self):
        self.walk("inception", "INC-1", gates=("frame",))
        with self.assertRaisesRegex(ce.UserError, "baseline gate is not approved"):
            ce.complete(self.repo, "INC-1", dry_run=True)
        self.decide("INC-1", "baseline")
        ce.ledger_append(self.repo, "INC-1", "stage.entered", {"stage": "frame"})    # the frame re-opened after its approval
        for s in [s["name"] for s in ce.active_stages(self.engine.profile("inception"), ce.conditions(self.repo, "INC-1"))]:
            ce.ledger_append(self.repo, "INC-1", "stage.exited" if s == "frame" else "stage.entered", {"stage": s})
            if s != "frame":
                ce.ledger_append(self.repo, "INC-1", "stage.exited", {"stage": s})
        with self.assertRaisesRegex(ce.UserError, "no approved frame gate"):
            ce.complete(self.repo, "INC-1", dry_run=True)

    def test_only_the_lead_runs_complete(self):
        hook = lambda agent: {"tool_name": "Bash", "agent_type": agent, "tool_input": {"command": "concordia complete INC-1"}}  # noqa: E731
        self.assertIsNone(ce.guard_bash(self.repo, hook("concordia:lead")))
        self.assertEqual(ce.guard_bash(self.repo, hook("concordia:implementer"))["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_profiles_may_name_only_known_actions(self):
        from unittest import mock
        prof = dict(self.engine.profile("chore"), on_complete=[{"action": "deploy_everything"}, {"action": "create_item", "kind": "epic"}])
        with mock.patch.object(self.engine, "profile", return_value=prof):
            probs = ce.profile_check(self.engine, "chore")
        self.assertIn("on_complete: unknown action deploy_everything", probs)
        self.assertIn("on_complete.create_item: kind must be one of the kinds", probs)


class TestBudgetAndEscalation(RepoCase):
    def cost(self, item, stage="frame", loop=1, **tokens):
        data = {"stage": stage, "loop": loop, "agent": "lead", "model": "claude-opus-5-5", "tier": "judgment",
                "tokens": tokens or "unknown", "wall_s": 1}
        ce.ledger_append(self.repo, item, "stage.cost", data)

    def spawn(self, role="analyst"):
        return ce.guard_budget(self.repo, {"tool_name": "Agent", "tool_input": {"subagent_type": f"concordia:{role}"}})

    def test_unmetered_cost_is_counted_apart_and_breaks_nothing(self):
        """First live run: a "tokens": "unknown" event made budget-guard crash, so every spawn was denied."""
        item = self.start_feature()
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "frame"})
        self.cost(item)
        self.cost(item, input=10, output=20, cache_read=1000, cache_write=30)
        st = ce.derive(self.repo, item)
        self.assertEqual((st["cost"]["tokens"], st["cost"]["budget_tokens"], st["cost"]["unmetered"]), (1060, 60, 1))
        c = ce.cost_summary(self.repo, item)
        self.assertEqual((c["tokens"], c["budget_tokens"], c["unmetered"]), (1060, 60, 1))
        self.assertIsNone(self.spawn())
        rows = dict(ce._ev_budget(self.repo, item)[0])
        self.assertIn("1 unmetered", rows["Spent"])

    def test_the_budget_counts_new_tokens_not_cache_reads(self):
        item = self.start_feature()                    # size M: 2.5M per item, 400k per stage by default
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "frame"})
        self.cost(item, input=100, output=50000, cache_read=9000000, cache_write=100000)
        self.assertIsNone(self.spawn())
        self.cost(item, input=100, output=1000000, cache_read=0, cache_write=1000000)
        d = self.spawn()
        self.assertIsNotNone(d)
        self.assertIn("budget gate", d["hookSpecificOutput"]["permissionDecisionReason"])

    def test_an_unsized_item_is_budgeted_at_its_profile_default(self):
        """Inception defaults to L (6M per item); the guard used M (2.5M) while the size was not yet known."""
        self.green()
        ce.cmd_start(self.repo, "inception", "INC-1", "A roster tool", "auto")
        ce.ledger_append(self.repo, "INC-1", "stage.entered", {"stage": "frame"})
        self.assertIsNone(ce.derive(self.repo, "INC-1")["size"])
        self.cost("INC-1", input=0, output=3000000, cache_read=0, cache_write=0)
        self.assertIsNone(self.spawn())

    def test_expected_stage_cost_is_the_median_attempt_of_the_same_kind(self):
        self.green()
        for i, (kind, totals) in enumerate((("feature", [100, 200]), ("feature", [300]), ("bugfix", [9000, 9000]))):
            iid = f"{'FEAT' if kind == 'feature' else 'BUG'}-{i + 10}"
            ce.cmd_start(self.repo, kind, iid, "x", "M", make_current=False)
            for loop, n in enumerate(totals, 1):
                self.cost(iid, loop=loop, input=n // 2, output=n - n // 2, cache_read=10 ** 6, cache_write=0)
                self.cost(iid, loop=loop, input=0, output=0, cache_read=0, cache_write=0)
            self.cost(iid)                              # unmetered: no sample
        self.assertEqual(ce._expected_stage_cost(self.repo, "feature", "frame", 7), 200)
        self.assertEqual(ce._expected_stage_cost(self.repo, "feature", "frame", 7, exclude="FEAT-11"), 7)
        self.assertEqual(ce._expected_stage_cost(self.repo, "feature", "design", 7), 7)

    def test_cost_meter_skips_internal_forks(self):
        """Claude Code's away summary stops as a subagent with no type and no transcript on disk."""
        item = self.start_feature()
        n = len(ce.ledger_read(self.repo, item))
        self.assertIsNone(ce.cost_meter(self.repo, {"hook_event_name": "SubagentStop", "agent_transcript_path": str(self.tmp / "none.jsonl")}))
        self.assertEqual(len(ce.ledger_read(self.repo, item)), n)
        ev = ce.cost_meter(self.repo, {"hook_event_name": "SubagentStop", "agent_type": "concordia:analyst",
                                       "agent_transcript_path": str(self.tmp / "none.jsonl")})
        self.assertEqual(ev["data"]["tokens"], "unknown")          # a role's missing transcript is still recorded

    def test_an_escalation_is_answered_like_a_gate(self):
        item = self.start_feature()
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "frame"})
        agent = lambda: ce.guard_agent(self.repo, {"tool_name": "Agent", "tool_input": {"subagent_type": "concordia:analyst"}})  # noqa: E731
        self.assertIsNone(agent())
        with self.assertRaises(ce.UserError):                       # the owner answers a file, so it must exist
            ce.ledger_append(self.repo, item, "escalation.raised", {"reason": "engine"})
        esc = self.write(item, "ESCALATION.md", "# Escalation\n\nOptions: continue, stop.\n")
        ev = ce.ledger_append(self.repo, item, "escalation.raised", {"reason": "engine", "hash": "typed-by-an-agent"})
        self.assertEqual(ev["data"]["hash"], ce.packet_hash(esc))   # computed, not claimed
        st = ce.derive(self.repo, item)
        self.assertEqual(st["pending_gate"]["gate"], "escalation")
        self.assertIn("/concordia:gate approve|reject", agent()["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertEqual(ce.status(self.repo)[0]["waiting"], "you: escalation")
        with self.assertRaises(ce.UserError):
            ce.gate_decide(self.repo, item, "escalation", "approve", "", "terminal", "")      # a note is the choice
        esc.write_text("# Escalation\n\nchanged after it was raised\n")
        with self.assertRaises(ce.UserError):
            ce.gate_decide(self.repo, item, "escalation", "approve", "continue", "terminal", "")
        esc.write_text("# Escalation\n\nOptions: continue, stop.\n")
        ce.gate_decide(self.repo, item, "escalation", "approve", "engine fixed; continue the frame", "terminal", "")
        st = ce.derive(self.repo, item)
        self.assertEqual((st["escalation"], st["pending_gate"], st["loops"].get("gate_reject")), (None, None, None))
        self.assertIsNone(agent())
        esc.write_text("# Escalation\n\nThe loop budget is spent.\n")
        ce.ledger_append(self.repo, item, "escalation.raised", {"reason": "loop budget"})
        ce.gate_decide(self.repo, item, "escalation", "reject", "stop this item", "terminal", "")
        st = ce.derive(self.repo, item)
        self.assertEqual((st["escalation"]["decision"], st["loops"].get("gate_reject")), ("reject", None))
        self.assertIn("stopped", agent()["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertTrue(ce.status(self.repo)[0]["waiting"].startswith("stopped"))


class TestJudgeOutput(RepoCase):
    """Judging roles have no Write (invariant 6): artifact-guard writes a judge's final message where it belongs."""
    CODE = ("Here is my review.\n\n```markdown\n## Code review\n### Findings\n"
            "| Id | File:line | Severity | Concerns (T-n / D-n) | Problem | Why it matters | Smallest fix | Status |\n"
            "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
            "| F-1 | src/a.py:3 | minor | T-1 | x | y | z | open |\n"
            "### Conformance to design\nAs designed.\n### Tests\nFine.\n"
            "VERDICT: approve · blocker 0 · major 0 · minor 1 · nit 0\n\n"
            "## Security review\nVERDICT: changes-required\n\n"
            "## Re-check log\n| Loop | Reviewer | Findings re-checked | Resolved | Open | Regressed |\n"
            "| --- | --- | --- | --- | --- | --- |\n| 1 | code-reviewer | — | 0 | 1 | 0 |\n```\n")
    SEC = ("## Security review\n### Findings\n"
           "| Id | File:line | Severity | Category / CWE | Threat-model row | Exploit sketch | Smallest fix | Status |\n"
           "| --- | --- | --- | --- | --- | --- | --- | --- |\n### Audit\n| Source | Finding | Severity | Disposition |\n"
           "| --- | --- | --- | --- |\n| dependency audit | none | — | — |\nVERDICT: approve · blocker 0 · major 0 · minor 0\n\n"
           "## Re-check log\n| 1 | security-reviewer | — | 0 | 0 | 0 |\n")

    def stage(self, name):
        item = self.start_feature()
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": name})
        return item, ce.derive(self.repo, item), ce.stage_by_name(self.repo.engine.profile("feature"), name)

    def judge(self, item, st, stage, roles, role, text):
        return ce.judge_output(self.repo, item, st, stage, set(roles), role, {"last_assistant_message": text})

    def test_a_reviewer_writes_its_own_section_and_adds_to_the_shared_ones(self):
        item, st, stage = self.stage("review")
        roles, path = ["code-reviewer", "security-reviewer"], self.repo.item_dir(item) / "60-review.md"
        self.assertEqual(self.judge(item, st, stage, roles, "code-reviewer", self.CODE), [])
        md = path.read_text()
        self.assertIn(f"# {item} · Review", md)
        self.assertIn("| F-1 | src/a.py:3 | minor |", md)
        self.assertNotIn("```", md)
        # the other judge's section in the message is ignored, and the template's placeholder verdicts are gone
        self.assertEqual(re.findall(r"(?m)^VERDICT:.*", md), ["VERDICT: approve · blocker 0 · major 0 · minor 1 · nit 0"])
        self.assertIn("| 1 | code-reviewer | — | 0 | 1 | 0 |", md)
        self.assertEqual(ce.artifact_check(self.repo, path), [])
        for _ in range(2):                                      # a judge that stops twice rewrites, never duplicates
            self.assertEqual(self.judge(item, st, stage, roles, "security-reviewer", self.SEC), [])
        md = path.read_text()
        self.assertIn("| F-1 | src/a.py:3 | minor |", md)
        self.assertEqual(len(re.findall(r"(?m)^VERDICT:", md)), 2)
        self.assertEqual((md.count("| 1 | security-reviewer |"), md.count("| 1 | code-reviewer |")), (1, 1))
        self.assertEqual(ce.artifact_check(self.repo, path), [])
        # without its own section, or without any answer, the judge is sent back
        probs = self.judge(item, st, stage, roles, "code-reviewer", "All good, approve.")
        self.assertTrue(probs and "`## Code review`" in probs[0])
        self.assertTrue(self.judge(item, st, stage, roles, "code-reviewer", "  "))
        self.assertTrue(ce.stop_artifacts(self.repo, {"agent_type": "concordia:code-reviewer", "last_assistant_message": "LGTM"}))

    def test_the_verifier_writes_its_whole_file_and_a_judge_with_no_place_writes_evidence(self):
        from _evidence_fixtures import VERIFY
        item, st, stage = self.stage("verify")
        self.assertTrue(self.judge(item, st, stage, ["verifier"], "verifier", "## Criteria\nall pass"))
        self.assertEqual(self.judge(item, st, stage, ["verifier"], "verifier", f"Done.\n\n```\n{VERIFY}```\n"), [])
        self.assertEqual((self.repo.item_dir(item) / "50-verify.md").read_text().strip(), VERIFY.strip())
        design = ce.stage_by_name(self.repo.engine.profile("feature"), "design")
        self.assertEqual(self.judge(item, st, design, ["architect", "design-reviewer"], "design-reviewer", "No defect.\nVERDICT: approve"), [])
        self.assertEqual((self.repo.item_dir(item) / "evidence" / "design-design-reviewer.md").read_text(), "No defect.\nVERDICT: approve\n")

    def test_evidence_needs_a_verdict_line(self):
        # the live failure: a reviewer's opening remark was saved as its review
        item, st, _ = self.stage("verify")
        design = ce.stage_by_name(self.repo.engine.profile("feature"), "design")
        probs = self.judge(item, st, design, ["architect", "design-reviewer"], "design-reviewer",
                           "I'll start by reading the ask, frame, and template.")
        self.assertTrue(probs and "VERDICT" in probs[0])
        self.assertFalse((self.repo.item_dir(item) / "evidence" / "design-design-reviewer.md").exists())

    def handback(self, role, message, agent_id="agent-1"):
        return {"hook_event_name": "PreToolUse", "tool_name": "SubagentHandback", "agent_type": f"concordia:{role}",
                "agent_id": agent_id, "cwd": str(self.root), "tool_input": {"message": message}}

    def test_a_judge_report_handed_back_is_written_before_it_is_delivered(self):
        item, _, _ = self.stage("review")
        path = self.repo.item_dir(item) / "60-review.md"
        self.assertIsNone(ce.guard_handback(self.repo, self.handback("code-reviewer", self.CODE)))
        self.assertIn("| F-1 | src/a.py:3 | minor |", path.read_text())
        # at SubagentStop the report is not taken again from closing text or a transcript that lags
        before = path.read_text()
        stop = {"agent_type": "concordia:code-reviewer", "agent_id": "agent-1", "last_assistant_message": "Handed back."}
        self.assertEqual([p for p in ce.stop_artifacts(self.repo, stop) if "Code review" in p], [])
        self.assertEqual(path.read_text(), before)
        # a report the engine cannot place is refused, so the role hands back a corrected one
        out = ce.guard_handback(self.repo, self.handback("code-reviewer", "LGTM", "agent-2"))
        reason = out["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("not delivered", reason); self.assertIn("`## Code review`", reason)
        self.assertFalse(ce.handback_mark(self.repo, {"agent_id": "agent-2"}).exists())
        # roles that write their own files, and agents outside the stage, hand back freely
        self.assertIsNone(ce.guard_handback(self.repo, self.handback("implementer", "done")))
        self.assertIsNone(ce.guard_handback(self.repo, self.handback("design-reviewer", "anything")))
        self.assertIsNone(ce.guard_handback(self.repo, {**self.handback("code-reviewer", "x"), "agent_type": "Explore"}))

    def test_the_handback_guard_is_wired_on_its_tool(self):
        hooks = json.loads((ENGINE / "hooks" / "hooks.json").read_text())["hooks"]["PreToolUse"]
        entry = next(h for h in hooks if h["matcher"] == "SubagentHandback")
        self.assertIn("handback-guard.py", entry["hooks"][0]["command"])
        self.assertEqual(entry["hooks"][0]["onFailure"], "block")

    def test_transcript_report_is_the_last_delivered_handback(self):
        # the live transcript's shape: a remark before a tool call, thinking, then the report through SubagentHandback
        def msg(i, *blocks):
            return {"type": "assistant", "message": {"role": "assistant", "id": i, "content": list(blocks)}}

        def result(tid, error=False):
            return {"type": "user", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": tid, "is_error": error, "content": "x"}]}}

        def hb(tid, text):
            return {"type": "tool_use", "id": tid, "name": "SubagentHandback", "input": {"message": text}}
        lines = [msg("m1", {"type": "text", "text": "I'll start by reading the ask."}),
                 msg("m1", {"type": "tool_use", "id": "t1", "name": "Read", "input": {}}), result("t1"),
                 {"type": "api-request-blob", "message": {"role": "assistant", "content": [{"type": "text", "text": "replayed"}]}},
                 msg("m2", {"type": "thinking", "thinking": ""}), msg("m2", hb("t2", "draft\nVERDICT: approve")), result("t2", True),
                 msg("m3", {"type": "thinking", "thinking": ""}), msg("m3", hb("t3", "## Design review\nVERDICT: changes-required")),
                 result("t3")]
        tp = self.tmp / "agent.jsonl"
        tp.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
        report = "## Design review\nVERDICT: changes-required"
        self.assertEqual(ce.transcript_report(str(tp)), ("handback", report))
        self.assertEqual(ce.final_message({"agent_transcript_path": str(tp)}), report)
        # closing text after the hand-back is not the report
        self.assertEqual(ce.final_message({"agent_transcript_path": str(tp), "last_assistant_message": "Done."}), report)
        tp.write_text("\n".join(json.dumps(line) for line in lines[:3]) + "\n")
        self.assertEqual(ce.transcript_report(str(tp)), ("", ""))
        self.assertEqual(ce.final_message({"agent_transcript_path": str(tp)}), "")
        self.assertEqual(ce.final_message(self.handback("verifier", "the report")), "the report")

    def test_final_message_falls_back_to_the_transcript(self):
        msg = lambda i, *blocks: {"type": "assistant", "message": {"role": "assistant", "id": i, "content": list(blocks)}}  # noqa: E731
        lines = [msg("m1", {"type": "text", "text": "thinking aloud"}), msg("m1", {"type": "tool_use", "name": "Read", "input": {}}),
                 {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "x"}]}},
                 msg("m2", {"type": "text", "text": "## Code review"}), msg("m2", {"type": "text", "text": "VERDICT: approve"})]
        tp = self.tmp / "agent.jsonl"
        tp.write_text("\n".join(json.dumps(line) for line in lines) + "\nnot json\n")
        self.assertEqual(ce.final_message({"agent_transcript_path": str(tp)}), "## Code review\nVERDICT: approve")
        self.assertEqual(ce.final_message({"last_assistant_message": "given", "agent_transcript_path": str(tp)}), "given")
        self.assertEqual(ce.final_message({}), "")

    def test_file_lock_waits_and_takes_over_a_stale_lock(self):
        import time
        path, lock = self.tmp / "f.md", self.tmp / ".f.md.lock"
        lock.write_text("")
        with self.assertRaises(ce.UserError):
            with ce.file_lock(path, timeout=0.2):
                pass
        os.utime(lock, (time.time() - 600, time.time() - 600))
        with ce.file_lock(path, timeout=1):
            self.assertTrue(lock.exists())
        self.assertFalse(lock.exists())


class TestOwner(RepoCase):
    def test_init_names_the_users_login_and_doctor_flags_a_placeholder(self):
        self.assertIn("/docs/concordia/baseline/    @octo-owner", (self.root / ".github" / "CODEOWNERS").read_text())
        self.assertIn("\nocto-owner\n", (self.repo.baseline / "approvers").read_text())
        self.assertNotIn("iterum", (ENGINE / "repo-template" / ".github" / "CODEOWNERS").read_text())   # nobody's login ships
        check = lambda: next(c for c in ce.doctor(self.repo, quick=True)["checks"] if c["check"] == "Gate approver named")  # noqa: E731
        self.assertEqual(check()["result"], "green")
        (self.repo.baseline / "approvers").write_text("{{owner}}\n")
        self.assertEqual(check()["result"], "red")

    def test_owner_falls_back_to_the_remote(self):
        os.environ.pop("CONCORDIA_OWNER")
        os.environ["CONCORDIA_CI"] = "1"                      # keeps gh out of it
        try:
            run(["git", "remote", "add", "origin", "git@github.com:acme-corp/shop.git"], self.root)
            self.assertEqual(ce.owner_login(self.repo), "acme-corp")
        finally:
            os.environ.pop("CONCORDIA_CI")
            os.environ["CONCORDIA_OWNER"] = "octo-owner"


class TestSoloMode(RepoCase):
    """github.protection in docs/concordia/project.yaml. `required` (the default) keeps GitHub's branch protection a
    hard doctor check; `solo` reports it as not enforced, loudly, for one person working alone or a plan without it."""
    PLAN_ERROR = "Upgrade to GitHub Pro or make this repository public to enable this feature."

    def protection(self, ok, detail):
        from unittest import mock
        return mock.patch.object(ce, "branch_protection", return_value=(ok, detail))

    def check(self, name="Branch protection"):
        return next(c for c in ce.doctor(self.repo, quick=True)["checks"] if c["check"].startswith(name))

    def mode(self, value):
        (self.repo.docs / "project.yaml").write_text(f"github:\n  protection: {value}\n")

    def test_init_writes_required_and_solo_on_request(self):
        self.assertEqual(ce.load_yaml(self.repo.docs / "project.yaml")["github"]["protection"], "required")
        other = self.tmp / "other"
        other.mkdir()
        run(["git", "init", "-q", "-b", "main"], other)
        ce.cmd_init(ce.Repo(other, self.engine), solo=True)
        self.assertEqual(ce.load_yaml(other / "docs/concordia/project.yaml")["github"]["protection"], "solo")
        self.assertIn("/docs/concordia/project.yaml", (other / ".github/CODEOWNERS").read_text())

    def test_missing_protection_is_red_by_default_and_a_loud_yellow_in_solo_mode(self):
        with self.protection(False, self.PLAN_ERROR):
            self.assertEqual(self.check()["result"], "red")
            self.assertIn("github.protection: solo", self.check()["detail"])     # the red line names the way out
            self.mode("solo")
            c = self.check()
            self.assertEqual(c["result"], "yellow")
            self.assertIn("not enforced", c["detail"]); self.assertIn(self.PLAN_ERROR, c["detail"])
            self.assertNotIn("Branch protection", [x["check"] for x in ce.doctor(self.repo, quick=True)["checks"]
                                                   if x["result"] == "red"])
        with self.protection(True, "checks and ≥1 review"):
            self.assertEqual(self.check()["result"], "green")                  # protection that exists still counts

    def test_an_unknown_mode_fails_closed(self):
        self.mode("Solo")
        with self.protection(False, self.PLAN_ERROR):
            self.assertEqual(self.check()["result"], "red")
            s = self.check("Project settings")
            self.assertEqual(s["result"], "red"); self.assertIn("required or solo", s["detail"])

    def test_every_packet_says_protection_is_not_enforced_in_solo_mode(self):
        item = self.start_feature()
        rows = lambda: {r["check"]: r["value"] for r in ce.evidence(self.repo, item, "frame")["rows"]}  # noqa: E731
        self.assertNotIn("GitHub protection", rows())
        self.mode("solo")
        self.assertIn("not enforced", rows()["GitHub protection"])

    def test_agents_cannot_change_the_setting(self):
        hook = {"tool_name": "Write", "tool_input": {"file_path": str(self.repo.docs / "project.yaml")}}
        self.assertIn("protected path", ce.guard_path(self.repo, hook)["hookSpecificOutput"]["permissionDecisionReason"])
        for cmd in ("sed -i 's/required/solo/' docs/concordia/project.yaml", "echo x > docs/concordia/project.yaml"):
            self.assertIsNotNone(ce.guard_bash(self.repo, {"tool_name": "Bash", "tool_input": {"command": cmd}}), cmd)
        self.assertIsNone(ce.guard_bash(self.repo, {"tool_name": "Bash", "tool_input": {"command": "cat docs/concordia/project.yaml"}}))
        deny = json.loads((self.root / ".claude/settings.json").read_text())["permissions"]["deny"]
        self.assertIn("Write(docs/concordia/project.yaml)", deny)                # L3: holds with the plugin disabled


class TestReport(RepoCase):
    def test_report_numbers_each_attempt_and_status_shows_the_size_and_completion(self):
        self.start_feature()
        for stage in ("frame", "frame", "design"):
            ce.ledger_append(self.repo, "FEAT-1", "stage.entered", {"stage": stage})
            ce.ledger_append(self.repo, "FEAT-1", "stage.exited", {"stage": stage})
        rep = ce.report(self.repo, "FEAT-1")
        self.assertEqual([(t["stage"], t["attempt"]) for t in rep["timeline"]], [("frame", 1), ("frame", 2), ("design", 1)])
        row = next(r for r in ce.status(self.repo) if r["id"] == "FEAT-1")
        self.assertEqual((row["size"], row["stage"]), ("M", "design"))
        ce.ledger_append(self.repo, "FEAT-1", "item.completed", {})
        self.assertEqual(next(r for r in ce.status(self.repo) if r["id"] == "FEAT-1")["stage"], "done")


class TestWrappersFailSafe(RepoCase):
    """A PreToolUse guard that cannot evaluate denies; a Stop or TaskCompleted hook lets the agent go but says why."""

    def broken_engine_env(self):
        # A yaml module that raises on import: the engine cannot load, as with a broken or half-installed PyYAML.
        shim = self.tmp / "broken-yaml"
        shim.mkdir()
        (shim / "yaml.py").write_text("raise RuntimeError('simulated broken PyYAML')\n")
        return {"PYTHONPATH": str(shim)}

    def test_pre_tool_guards_deny_when_the_engine_cannot_load(self):
        env = self.broken_engine_env()
        for name in PRE_TOOL_GUARDS:
            cp = run_wrapper(name, {"tool_name": "Bash", "tool_input": {"command": "ls"}}, self.root, env)
            self.assertEqual(cp.returncode, 0, name)
            out = json.loads(cp.stdout)["hookSpecificOutput"]
            self.assertEqual(out["permissionDecision"], "deny", name)
            self.assertIn("simulated broken PyYAML", out["permissionDecisionReason"], name)

    def test_stop_hooks_fail_open_and_say_why_when_the_engine_cannot_load(self):
        env = self.broken_engine_env()
        for name in STOP_HOOKS:
            cp = run_wrapper(name, {"hook_event_name": "SubagentStop", "agent_type": "concordia:implementer"}, self.root, env)
            self.assertEqual(cp.returncode, 1, name)  # non-blocking error: shown, never a silent pass
            self.assertIn("could not evaluate", cp.stderr, name)
            self.assertEqual(cp.stdout.strip(), "", name)

    def test_unexpected_error_inside_a_guard_denies(self):
        # tool_input of the wrong shape makes the guard itself raise (not a UserError).
        cp = run_wrapper("git-guard", {"tool_name": "Bash", "tool_input": ["git", "push"]}, self.root)
        self.assertEqual(cp.returncode, 0)
        out = json.loads(cp.stdout)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")
        self.assertIn("could not evaluate", out["permissionDecisionReason"])


class TestOutsideConcordia(unittest.TestCase):
    """Installed at user scope, the hooks run in every session: outside a Concordia repo they must stay silent."""

    def test_every_hook_allows_outside_a_concordia_repo(self):
        for with_git in (True, False):
            tmp = Path(tempfile.mkdtemp(prefix="concordia-plain-"))
            try:
                if with_git:
                    run(["git", "init", "-q"], tmp)
                cases = [("git-guard", {"tool_name": "Bash", "tool_input": {"command": "ls -la"}}),
                         ("path-guard", {"tool_name": "Edit", "tool_input": {"file_path": str(tmp / "a.txt")}}),
                         ("path-guard", {"tool_name": "Read", "tool_input": {"file_path": str(tmp / "a.txt")}}),
                         ("gate-guard", {"tool_name": "Agent", "tool_input": {"subagent_type": "general-purpose"}}),
                         ("budget-guard", {"tool_name": "Agent", "tool_input": {"subagent_type": "general-purpose"}}),
                         ("handback-guard", {"tool_name": "SubagentHandback", "agent_type": "concordia:design-reviewer",
                                             "agent_id": "a1", "tool_input": {"message": "VERDICT: approve"}}),
                         ("cost-meter", {"hook_event_name": "Stop", "session_id": "s", "transcript_path": str(tmp / "none.jsonl")}),
                         ("artifact-guard", {"hook_event_name": "SubagentStop", "agent_type": "concordia:analyst"}),
                         ("test-guard", {"hook_event_name": "SubagentStop", "agent_type": "concordia:implementer"}),
                         ("task-guard", {"hook_event_name": "TaskCompleted"})]
                for name, payload in cases:
                    cp = run_wrapper(name, {**payload, "cwd": str(tmp)}, tmp)
                    self.assertEqual((cp.returncode, cp.stdout.strip()), (0, ""), f"{name} (git={with_git}): {cp.stderr}")
            finally:
                shutil.rmtree(tmp, ignore_errors=True)


class TestWorkflowHardening(RepoCase):
    """The engine's workflows (design review of INC-1, security.md T-19 and T-20): event values never reach a shell as
    expressions, no checkout keeps credentials, the approvers come from the default branch, and the engine is installed
    at a pinned commit through one engine-owned action that upgrade keeps current."""

    TEMPLATES = [".github/workflows/ci.yml", ".github/workflows/concordia-gates.yml",
                 ".github/workflows/concordia-resume.yml", ".github/actions/concordia-engine/action.yml"]

    def steps(self, rel):
        import yaml
        doc = yaml.safe_load((ENGINE / "repo-template" / rel).read_text())
        if "runs" in doc:
            return doc["runs"]["steps"]
        return [st for job in doc["jobs"].values() for st in job["steps"]]

    def test_no_expression_inside_a_shell_and_every_action_pinned(self):
        for rel in self.TEMPLATES:
            text = (ENGINE / "repo-template" / rel).read_text()
            self.assertNotIn("git clone", text, rel)
            self.assertNotIn("OWNER/", text, rel)
            self.assertNotIn("id-token", text, rel)
            for st in self.steps(rel):
                self.assertNotIn("${{", st.get("run", ""), (rel, st.get("name")))
                uses = st.get("uses", "")
                if uses:
                    self.assertRegex(uses, r"^(\./\.github/actions/concordia-engine|[\w.-]+/[\w.-]+@[0-9a-f]{40})$", (rel, uses))
                if uses.startswith("actions/checkout@"):
                    self.assertIs(st["with"]["persist-credentials"], False, (rel, st.get("name")))

    def test_gates_read_the_approvers_from_the_default_branch(self):
        steps = self.steps(".github/workflows/concordia-gates.yml")
        base = next(st for st in steps if st.get("with", {}).get("path") == ".concordia-base")
        self.assertEqual(base["with"]["ref"], "${{ github.event.repository.default_branch }}")
        self.assertEqual(base["with"]["sparse-checkout"], "docs/concordia/baseline/approvers")
        verify = next(st for st in steps if st.get("name") == "Verify the reviewer may decide gates")
        self.assertIn(".concordia-base/docs/concordia/baseline/approvers", verify["run"])
        # the branch is checked before anything is checked out or run; an item branch is <kind>/<ID>, nothing more
        self.assertIn('^[a-z]+/[A-Z]+-[0-9]+$', steps[0]["run"])

    def test_agents_cannot_write_the_approvers_or_the_engine_action(self):
        for rel in ("docs/concordia/baseline/approvers", ".github/actions/concordia-engine/action.yml", ".github/CODEOWNERS"):
            d = ce.guard_path(self.repo, {"tool_name": "Write", "tool_input": {"file_path": str(self.root / rel)},
                                          "agent_type": "concordia:architect"})
            self.assertIsNotNone(d, rel)

    def test_init_pins_the_engine_commit_and_records_its_files(self):
        act = (self.root / ".github/actions/concordia-engine/action.yml").read_text()
        sha = self.engine.commit()
        self.assertIn(f'ENGINE_SHA: "{sha or ce.UNPINNED_ENGINE}"', act)
        self.assertIn(f'ENGINE_VERSION: "{self.engine.version}"', act)
        self.assertNotIn("{{engine_", act)
        lock = self.repo.lock
        self.assertEqual(lock["engine_commit"], sha)
        self.assertEqual(sorted(lock["files"]), sorted(ce.ENGINE_FILES))
        line = next(c for c in ce.doctor(self.repo, quick=True)["checks"] if c["check"] == "CI installs the engine at a pinned commit")
        # yellow while the engine's version is bumped but not yet committed: CI would refuse that commit
        self.assertIn(line["result"], ("green", "yellow") if sha else ("red",), line)

    def test_upgrade_replaces_engine_files_you_did_not_change_and_keeps_the_rest(self):
        gates, ci, action = (self.root / r for r in (".github/workflows/concordia-gates.yml", ".github/workflows/ci.yml",
                                                       ".github/actions/concordia-engine/action.yml"))
        lock = self.repo.lock
        gates.write_text("an earlier engine's gates workflow\n")       # unchanged since that engine wrote it
        lock["files"][".github/workflows/concordia-gates.yml"] = ce.sha256_text(gates.read_text())
        ci.write_text(ci.read_text() + "      - run: make extra\n")    # the owner's own step
        action.unlink()
        lock["engine_version"] = "0.1.8"
        ce.write_json(self.repo.docs / "engine.lock", lock)
        plan = ce.cmd_upgrade(self.repo, dry_run=True)["engine_files"]
        self.assertEqual(plan, {"write": [".github/actions/concordia-engine/action.yml"],
                                "rewrite": [".github/workflows/concordia-gates.yml"], "keep": [".github/workflows/ci.yml"]})
        self.assertEqual(gates.read_text(), "an earlier engine's gates workflow\n")   # a dry run writes nothing
        ce.cmd_upgrade(self.repo, dry_run=False)
        self.assertEqual(gates.read_text(), ce.engine_file(self.engine, ".github/workflows/concordia-gates.yml"))
        self.assertTrue(action.exists())
        self.assertIn("make extra", ci.read_text())
        lock = self.repo.lock
        self.assertEqual(lock["engine_version"], self.engine.version)
        self.assertNotIn(".github/workflows/ci.yml", lock["files"])          # an edited file is no longer the engine's
        # an engine file the engine wrote before engine.lock recorded hashes is recognised by its known hash
        self.assertTrue(all(len(h) == 64 for hs in ce.EARLIER_ENGINE_FILES.values() for h in hs))

    def test_doctor_warns_about_a_workflow_that_clones_the_engine_by_tag(self):
        wf = self.root / ".github/workflows/old.yml"
        wf.write_text('steps:\n  - run: git clone --depth 1 --branch "v${VERSION}" "$REPO" .concordia-engine\n')
        self.assertEqual(ce.engine_installed_by_tag(self.repo), [".github/workflows/old.yml"])
        line = next(c for c in ce.doctor(self.repo, quick=True)["checks"]
                    if c["check"] == "Workflows install the engine through the pinned action")
        self.assertEqual(line["result"], "yellow")
        self.assertIn("old.yml", line["detail"])

    def test_an_unpinned_engine_fails_closed(self):
        orig = ce.Engine.commit
        ce.Engine.commit = lambda self: None
        try:
            text = ce.engine_file(self.engine, ".github/actions/concordia-engine/action.yml")
        finally:
            ce.Engine.commit = orig
        self.assertIn(f'ENGINE_SHA: "{ce.UNPINNED_ENGINE}"', text)
        self.assertIn('[ "$ENGINE_SHA" != "0000000000000000000000000000000000000000" ]', text)


class TestCredentialJobs(RepoCase):
    """A job that holds a credential able to push never runs project code (INC-1 security review F-22): a step can
    rewrite the next one through GITHUB_PATH or GITHUB_ENV, so only a job boundary separates them. The headless lead
    hands its commits over, and `concordia ci check-push` decides what a credentialed job may push."""

    WORKFLOWS = [".github/workflows/ci.yml", ".github/workflows/concordia-gates.yml", ".github/workflows/concordia-resume.yml"]
    MODEL_KEYS = {"ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN"}
    PROJECT_CODE = re.compile(r"\bclaude\s+-p\b|\bcap\s+run\b|\bcap\(\)")

    def jobs(self, rel):
        import yaml
        doc = yaml.safe_load((ENGINE / "repo-template" / rel).read_text())
        return doc, doc["jobs"]

    def test_no_job_holds_a_push_credential_and_runs_project_code(self):
        for rel in self.WORKFLOWS:
            doc, jobs = self.jobs(rel)
            for name, job in jobs.items():
                perms = job.get("permissions", doc.get("permissions", {}))
                text = json.dumps(job)
                secrets = set(re.findall(r"secrets\.([A-Z_]+)", text)) - self.MODEL_KEYS
                holds = bool(secrets) or "write" in json.dumps(perms) or "github.token" in text
                runs = any(self.PROJECT_CODE.search(st.get("run", "")) for st in job["steps"])
                self.assertFalse(holds and runs, f"{rel} job {name}: secrets {sorted(secrets)}, permissions {perms}")

    def test_the_lead_job_reads_only_and_hands_its_commits_over(self):
        doc, jobs = self.jobs(".github/workflows/concordia-resume.yml")
        self.assertEqual(doc["permissions"], {"contents": "read"})
        lead = jobs["lead"]
        self.assertEqual(lead["permissions"], {"contents": "read"})
        self.assertEqual(set(re.findall(r"secrets\.([A-Z_]+)", json.dumps(lead))), self.MODEL_KEYS)
        self.assertNotIn("git push", json.dumps(lead))
        self.assertTrue(any("git bundle create" in st.get("run", "") for st in lead["steps"]))
        push = jobs["push"]
        self.assertEqual(push["needs"], "lead")
        check = next(st for st in push["steps"] if st.get("id") == "push")["run"]
        # the check runs before the push, and the push sends the checked ref, nothing else
        self.assertLess(check.index("concordia ci check-push"), check.index(" push origin"))
        self.assertIn('push origin "refs/concordia/lead:refs/heads/$BRANCH"', check)
        self.assertNotIn("checkout", check)
        self.assertEqual(jobs["deploy"]["permissions"], {"contents": "read"})
        self.assertEqual(jobs["execute"]["needs"], "push")
        self.assertEqual(jobs["record"]["needs"], ["execute", "deploy"])

    # concordia ci check-push
    def head(self, message="lead"):
        run(["git", "add", "-A"], self.root); run(["git", "commit", "-qm", message, "--allow-empty"], self.root)
        return run(["git", "rev-parse", "HEAD"], self.root).stdout.strip()

    def started(self):
        ce.cmd_start(self.repo, "feature", "FEAT-1", "Passwordless sign-in with magic links", "M")
        return self.head("start")

    def test_check_push_accepts_code_and_appended_agent_events(self):
        base = self.started()
        (self.root / "src").mkdir(); (self.root / "src" / "app.py").write_text("print('hi')\n")
        ce.ledger_append(self.repo, "FEAT-1", "note", {"text": "built"})
        res = ce.push_check(self.repo, "FEAT-1", base, self.head())
        self.assertEqual(res["problems"], [], res)
        self.assertEqual(res["commits"], 1)
        self.assertIn("src/app.py", res["paths"])

    def test_check_push_reports_the_pending_gate_from_the_pushed_ledger(self):
        base = self.started()
        packet = self.repo.item_dir("FEAT-1") / "ESCALATION.md"
        packet.write_text("# FEAT-1 · Escalation\n")
        ce.ledger_append(self.repo, "FEAT-1", "escalation.raised", {"reason": "engine"})
        res = ce.push_check(self.repo, "FEAT-1", base, self.head())
        self.assertEqual((res["problems"], res["pending_gate"]), ([], "escalation"))

    def test_check_push_refuses_what_no_headless_run_may_push(self):
        base = self.started()
        ledger = self.repo.item_dir("FEAT-1") / "ledger.jsonl"
        cases = {
            "protected": lambda: (self.root / ".github/workflows/ci.yml").write_text("name: owned\n"),
            "approvers": lambda: (self.root / "docs/concordia/baseline/approvers").write_text("intruder\n"),
            "rewritten": lambda: ledger.write_text(ledger.read_text().replace('"FEAT-1"', '"FEAT-2"', 1)),
            "decided": lambda: ce.ledger_append(self.repo, "FEAT-1", "gate.decided",
                                                {"gate": "frame", "decision": "approve", "packet_hash": "x"},
                                                actor="owner", privileged=True),
            "unchained": lambda: ledger.write_text(ledger.read_text() + json.dumps({"seq": 99, "event": "note", "prev": "x",
                                                                                    "hash": "y", "data": {}}) + "\n"),
            "other item": lambda: (self.repo.docs / "work/FEAT-9").mkdir(parents=True) or
                                  (self.repo.docs / "work/FEAT-9/ledger.jsonl").write_text("{}\n"),
        }
        for name, change in cases.items():
            with self.subTest(name):
                run(["git", "checkout", "-q", "--detach", base], self.root)
                change()
                res = ce.push_check(self.repo, "FEAT-1", base, self.head(name))
                self.assertTrue(res["problems"], (name, res))
                self.assertIsNone(res["pending_gate"])
                run(["git", "reset", "-q", "--hard", base], self.root)

    def test_check_push_refuses_a_head_that_does_not_fast_forward(self):
        base = self.started()
        run(["git", "checkout", "-q", "--detach", "HEAD~1"], self.root)
        other = self.head("elsewhere")
        res = ce.push_check(self.repo, "FEAT-1", base, other)
        self.assertTrue(any("fast-forward" in p for p in res["problems"]), res)

    def test_check_push_cli_fails_with_the_reasons(self):
        base = self.started()
        (self.root / ".claude/agents").mkdir(parents=True, exist_ok=True)
        (self.root / ".claude/agents/x.md").write_text("x\n")
        head = self.head()
        cp = run([str(ENGINE / "bin/concordia"), "ci", "check-push", "FEAT-1", "--base", base, "--head", head], self.root, check=False)
        self.assertEqual(cp.returncode, 1, cp.stderr)
        self.assertIn("::error::.claude/agents/x.md: a protected path", cp.stderr)
        self.assertEqual(json.loads(cp.stdout)["problems"], [".claude/agents/x.md: a protected path, which no agent writes"])
        with self.assertRaises(ce.UserError):
            ce.push_check(self.repo, "feat-1; rm", base, head)


class TestWorktrees(RepoCase):
    """Builders work in worktrees of their own (v0.1.10). A path is read in the checkout that holds it, so a worktree's
    files keep their protections and a track's builder stays in its track; capabilities run in the caller's checkout."""

    def commit(self):
        run(["git", "add", "-A"], self.root); run(["git", "commit", "-qm", "wip", "--allow-empty"], self.root)

    def worktree(self, where, branch=None, base=None):
        self.commit()
        cmd = ["git", "worktree", "add", "-q"] + (["-b", branch] if branch else []) + [str(where)] + ([base] if base else [])
        run(cmd, self.root)
        return where

    def agent_wt(self, agent_id):
        """Where Claude Code puts a subagent's worktree (isolation: worktree), on the branch it names."""
        return self.worktree(self.root / ".claude" / "worktrees" / f"agent-{agent_id}", f"worktree-agent-{agent_id}")

    def write_in(self, wt, rel, tool="Write", agent="concordia:implementer"):
        h = {"tool_name": tool, "tool_input": {"file_path": str(wt / rel)}, "cwd": str(wt), "agent_type": agent,
             "agent_id": wt.name}
        return ce.guard_path(self.repo, h)

    def build(self):
        item = self.start_feature()
        self.real_caps()
        self.write(item, "30-plan.md", PLAN)
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "build"})
        return item

    def test_a_subagent_worktree_under_dot_claude_is_writable_and_keeps_its_protections(self):
        item = self.build()
        wt = self.agent_wt("a1")
        self.assertIsNone(self.write_in(wt, "src/auth/link.py"))
        for rel in (".github/workflows/ci.yml", ".claude/settings.json", "docs/concordia/baseline/approvers",
                    f"docs/concordia/work/{item}/ledger.jsonl", f"docs/concordia/work/{item}/00-ask.md"):
            self.assertIsNotNone(self.write_in(wt, rel), rel)
        self.assertIn("protected", self.write_in(wt, ".github/workflows/ci.yml")["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertIsNotNone(self.write_in(wt, ".env", tool="Read"))
        self.assertIsNone(self.write_in(wt, "src/auth/link.py", tool="Read"))

    def test_a_worktree_outside_the_checkout_keeps_the_protections_on_any_branch(self):
        """The hole the trial found: a worktree on a branch that is not a track's wrote protected files freely."""
        item = self.start_feature()
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "frame"})
        wt = self.worktree(self.tmp / "elsewhere", "scratch")
        self.assertIsNotNone(self.write_in(wt, ".github/workflows/ci.yml"))
        self.assertIsNotNone(self.write_in(wt, ".github/CODEOWNERS"))
        self.assertIsNotNone(self.write_in(wt, ".claude/settings.json"))
        self.assertIsNone(self.write_in(wt, "src/app.py"))

    def test_a_worktree_nested_anywhere_else_in_the_checkout_is_just_a_directory_of_it(self):
        """A worktree an agent adds at .claude/agents or under the baseline must not turn protected paths writable."""
        item = self.start_feature()
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "frame"})
        for where in (".claude/agents", ".claude/worktrees/x/.claude/rules", "docs/concordia/baseline/x"):
            wt = self.worktree(self.root / where, "nested-" + where.replace("/", "-").replace(".", ""))
            self.assertIsNotNone(self.write_in(wt, "evil.md"), where)

    def test_a_builders_worktree_is_bound_to_one_track(self):
        item = self.build()
        wt1, wt2, wt3 = self.agent_wt("a1"), self.agent_wt("a2"), self.agent_wt("a3")
        self.assertIsNone(self.write_in(wt1, f"docs/concordia/work/{item}/40-build.md"))   # shared, binds nothing
        self.assertIsNone(self.write_in(wt1, "src/auth/link.py"))                          # binds wt1 to track 1
        reason = self.write_in(wt1, "src/mail/tpl.py")["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("track 1", reason)
        self.assertIsNotNone(self.write_in(wt1, "README.md"))
        self.assertIsNone(self.write_in(wt1, "tests/auth/test_link.py"))
        self.assertIsNone(self.write_in(wt2, "src/mail/tpl.py"))                           # binds wt2 to track 2
        self.assertIsNotNone(self.write_in(wt2, "tests/auth/test_link.py"))
        self.assertIn("no track", self.write_in(wt3, "README.md")["hookSpecificOutput"]["permissionDecisionReason"])
        # the binding outlives the agent: a resumed builder in wt1 is still track 1's
        self.assertIsNotNone(self.write_in(wt1, "src/mail/tpl.py", agent="concordia:test-engineer"))
        # the main checkout has no track: the lead merges there, and builders without a worktree work there
        self.assertIsNone(ce.guard_path(self.repo, {"tool_name": "Write", "cwd": str(self.root), "agent_type": "concordia:test-engineer",
                                                    "tool_input": {"file_path": str(self.root / "src/mail/tpl.py")}}))
        # outside the build stage there are no tracks
        ce.ledger_append(self.repo, item, "stage.entered", {"stage": "verify"})
        self.assertIsNone(self.write_in(wt1, "src/mail/tpl.py"))

    def test_capabilities_run_in_the_callers_checkout(self):
        self.real_caps()
        caps = self.repo.capabilities
        caps["commands"]["where"] = {"cmd": "pwd -P"}
        caps["commands"]["where-sub"] = {"cmd": "pwd -P", "cwd": "sub"}
        caps["commands"]["test-changed"] = {"cmd": 'test -f only-in-the-worktree'}
        import yaml
        (self.repo.baseline / "capabilities.yaml").write_text(yaml.safe_dump(caps, sort_keys=False))
        (self.root / "sub").mkdir(); (self.root / "sub" / "keep").write_text("")
        wt = self.worktree(self.tmp / "wt", "side")
        (wt / "only-in-the-worktree").write_text("")
        # the CLI, as an agent in its worktree runs it; CLAUDE_PROJECT_DIR still names the main checkout
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)}
        out = run([sys.executable, str(ENGINE / "bin" / "concordia_engine.py"), "cap", "run", "where"], wt / "sub", env=env)
        self.assertEqual(out.stdout.strip(), str(wt.resolve()))
        out = run([sys.executable, str(ENGINE / "bin" / "concordia_engine.py"), "cap", "run", "where-sub"], wt, env=env)
        self.assertEqual(out.stdout.strip(), str((wt / "sub").resolve()))
        out = run([sys.executable, str(ENGINE / "bin" / "concordia_engine.py"), "cap", "run", "where"], self.root, env=env)
        self.assertEqual(out.stdout.strip(), str(self.root.resolve()))
        # test-guard runs the builder's tests in the builder's worktree
        hook = {"agent_type": "concordia:implementer", "agent_id": "a1", "cwd": str(wt / "sub")}
        self.assertEqual(ce.stop_tests(self.repo, hook), [])
        self.assertTrue(ce.stop_tests(self.repo, {**hook, "cwd": str(self.root)}))

    def test_a_builders_output_is_checked_in_its_worktree(self):
        item = self.build()
        wt = self.agent_wt("a1")
        build_log = wt / "docs" / "concordia" / "work" / item / "40-build.md"
        build_log.write_text("# not a build log\n")
        hook = {"agent_type": "concordia:implementer", "agent_id": "a1", "cwd": str(wt)}
        self.assertTrue(ce.stop_artifacts(self.repo, hook))
        self.assertEqual(ce.stop_artifacts(self.repo, {**hook, "cwd": str(self.root)}), [])

    def test_git_guard_reads_the_branch_of_the_callers_checkout(self):
        run(["git", "checkout", "-q", "-b", "feature/FEAT-1"], self.root)
        wt = self.worktree(self.tmp / "on-main", base="main")
        push = lambda cwd: ce.guard_bash(self.repo, {"tool_name": "Bash", "tool_input": {"command": "git push"}, "cwd": str(cwd)})
        self.assertIsNotNone(push(wt))
        self.assertIsNone(push(self.root))

    def test_init_and_upgrade_start_builder_worktrees_from_the_item_branch(self):
        settings = self.root / ".claude" / "settings.json"
        self.assertEqual(ce.read_json(settings)["worktree"]["baseRef"], "head")
        line = lambda: next(c for c in ce.doctor(self.repo, quick=True)["checks"]
                            if c["check"] == "Builders' worktrees start from the item branch")
        self.assertEqual(line()["result"], "green")
        s = ce.read_json(settings); del s["worktree"]; s["permissions"]["allow"].remove("Bash(git merge *)")
        ce.write_json(settings, s)
        self.assertEqual(line()["result"], "red")
        diff = ce.cmd_upgrade(self.repo, dry_run=True)
        self.assertIn("worktree.baseRef", diff["settings"])
        self.assertIn("Bash(git merge *)", diff["settings"])
        ce.cmd_upgrade(self.repo, dry_run=False)
        s = ce.read_json(settings)
        self.assertEqual(s["worktree"]["baseRef"], "head")
        self.assertIn("Bash(git merge *)", s["permissions"]["allow"])
        self.assertEqual(line()["result"], "green")
        # an owner's own choice is kept, and doctor says why it blocks builds
        s["worktree"]["baseRef"] = "fresh"; ce.write_json(settings, s)
        ce.cmd_upgrade(self.repo, dry_run=False)
        self.assertEqual(ce.read_json(settings)["worktree"]["baseRef"], "fresh")
        self.assertEqual(line()["result"], "red")
        self.assertIn("default branch", line()["detail"])

    def test_upgrade_goes_ahead_under_an_open_escalation_but_not_under_a_pending_gate(self):
        """An engine defect is escalated, and answered by upgrading first; a gate packet must not change under a decision."""
        item = self.start_feature()
        self.write(item, "ESCALATION.md", "# escalation\n")
        ce.ledger_append(self.repo, item, "escalation.raised", {"reason": "engine", "hash": "abc"})
        self.assertEqual(ce.cmd_upgrade(self.repo, dry_run=True)["pending_gates"], [])
        ce.cmd_upgrade(self.repo, dry_run=False)
        ce.ledger_append(self.repo, item, "gate.requested", {"gate": "frame", "packet_hash": "def"})
        self.assertEqual(ce.cmd_upgrade(self.repo, dry_run=True)["pending_gates"], [item])
        with self.assertRaises(ce.UserError):
            ce.cmd_upgrade(self.repo, dry_run=False)

    def test_no_engine_file_names_a_track_branch(self):
        """`<item branch>/track-<n>` cannot exist beside the item branch in git; nothing may still promise it. The design
        records the old name once, as the finding that removed it."""
        hits = []
        for p in ENGINE.rglob("*"):
            if p.is_file() and ".git" not in p.parts and "tests" not in p.parts and p.suffix in (".md", ".yaml", ".yml", ".py", ".json") \
                    and p != ENGINE / "docs" / "design.md":
                if re.search(r"/track-(<n>|\{n\}|\d|\[)", p.read_text(encoding="utf-8", errors="ignore")):
                    hits.append(str(p.relative_to(ENGINE)))
        self.assertEqual(hits, [])


class TestDoctorHost(RepoCase):
    """Doctor lines added after the first live run."""

    def fake_gh(self, scopes):
        bindir = self.tmp / "bin"
        bindir.mkdir(exist_ok=True)
        gh = bindir / "gh"
        gh.write_text(f"#!/bin/sh\necho \"  - Token scopes: {scopes}\"\n")
        gh.chmod(0o755)
        self.old_path = os.environ["PATH"]
        os.environ["PATH"] = f"{bindir}{os.pathsep}{self.old_path}"
        self.addCleanup(lambda: os.environ.__setitem__("PATH", self.old_path))

    def line(self, name):
        return next(c for c in ce.doctor(self.repo)["checks"] if c["check"] == name)

    def commit_all(self, msg="init"):
        run(["git", "add", "-A"], self.root); run(["git", "commit", "-qm", msg], self.root)

    def test_doctor_does_not_count_its_own_outputs_as_changes(self):
        self.commit_all()
        ce.doctor(self.repo)
        self.commit_all("record readiness")
        ce.doctor(self.repo)                       # rewrites both readiness files
        self.assertEqual(self.line("Worktree clean")["result"], "green")
        (self.root / "notes.txt").write_text("x")
        self.assertEqual(self.line("Worktree clean")["result"], "red")

    def test_workflow_scope_for_https_pushes(self):
        self.commit_all()
        check = "Push credentials may update workflow files"
        self.assertEqual(self.line(check)["result"], "green")                   # no remote yet
        run(["git", "remote", "add", "origin", "git@github.com:octo-owner/demo.git"], self.root)
        self.assertEqual(self.line(check)["result"], "green")                   # SSH
        run(["git", "remote", "set-url", "origin", "https://github.com/octo-owner/demo.git"], self.root)
        run(["git", "config", "credential.https://github.com.helper", "!gh auth git-credential"], self.root)
        self.fake_gh("'gist', 'read:org', 'repo'")
        line = self.line(check)
        self.assertEqual(line["result"], "red")                                 # workflows not on GitHub yet
        self.assertIn("gh auth refresh -h github.com -s workflow", line["detail"])
        run(["git", "update-ref", "refs/remotes/origin/main", "HEAD"], self.root)
        self.assertEqual(self.line(check)["result"], "yellow")                  # pushed; later upgrades need it
        self.fake_gh("'gist', 'read:org', 'repo', 'workflow'")
        self.assertEqual(self.line(check)["result"], "green")


class TestEngineHygiene(unittest.TestCase):
    def test_lead_names_every_role_by_its_plugin_scoped_name(self):
        """Claude Code matches plugin agents in an `Agent(...)` allowlist only by their scoped name: with bare names
        the first live run had no agent to spawn ("Available agents: none")."""
        head = (ENGINE / "agents" / "lead.md").read_text().split("---")[1]
        allow = re.search(r"Agent\(([^)]*)\)", head).group(1)
        names = [n.strip() for n in allow.split(",")]
        roles = sorted(p.stem for p in (ENGINE / "agents").glob("*.md") if p.stem != "lead")
        self.assertEqual(sorted(names), [f"concordia:{r}" for r in roles])

    def tools(self, role: str) -> list[str]:
        head = (ENGINE / "agents" / f"{role}.md").read_text().split("---")[1]
        line = next(l for l in head.splitlines() if l.startswith("tools:"))
        return [t.strip() for t in re.sub(r"Agent\([^)]*\)", "Agent", line[len("tools:"):]).split(",")]

    def test_no_role_turns_on_claude_code_memory(self):
        """`memory:` switches on Read, Write and Edit and a notes folder under .claude/, which L3 denies. Role notes
        come from the retro through `concordia complete` instead (owner's decision, 24 Nov 2026)."""
        for f in (ENGINE / "agents").glob("*.md"):
            self.assertNotRegex(f.read_text().split("---")[1], r"(?m)^memory:", f.stem)

    def test_every_role_but_the_judges_can_write_its_artifact(self):
        """Judging roles hold no Edit or Write (invariant 6); every other role has an output file and the tool to
        write it. In the first live run the analyst could write its frame only through `memory: project`."""
        for f in (ENGINE / "agents").glob("*.md"):
            tools = self.tools(f.stem)
            can = {"Write", "Edit"} <= set(tools)
            self.assertEqual(can, f.stem not in ce.JUDGING_ROLES, f.stem)
            if f.stem in ce.JUDGING_ROLES:
                self.assertFalse({"Write", "Edit", "NotebookEdit"} & set(tools), f.stem)

    def test_every_skill_shell_line_is_pre_approved(self):
        """Claude Code runs a skill's !`...` line only when the skill's allowed-tools allows the command; otherwise it
        aborts, or in auto mode hands the line to the model. In the first live run /concordia:gate recorded nothing."""
        import fnmatch
        for f in (ENGINE / "skills").glob("*/SKILL.md"):
            _, head, body = f.read_text().split("---", 2)
            cmds = re.findall(r"(?m)(?:^|\s)!`([^`]+)`", body)
            allowed = next((l for l in head.splitlines() if l.startswith("allowed-tools:")), "")
            rules = re.findall(r"Bash\((.*?)\)(?=,|\s|$)", allowed)
            for cmd in cmds:
                self.assertTrue(any(fnmatch.fnmatchcase(cmd, r) for r in rules), (f.parent.name, cmd, rules))
        self.assertTrue((ENGINE / "skills" / "gate" / "SKILL.md").read_text().count("!`"))

    def test_no_os_junk_files_in_the_engine(self):
        junk = {".DS_Store", "Thumbs.db", "desktop.ini"}
        found = [str(p.relative_to(ENGINE)) for p in ENGINE.rglob("*") if p.name in junk and ".git" not in p.parts]
        self.assertEqual(found, [])

    def test_repo_template_names_a_real_owner(self):
        for rel in (".github/CODEOWNERS", "docs/concordia/baseline/approvers"):
            text = (ENGINE / "repo-template" / rel).read_text()
            self.assertNotIn("OWNER", text, rel)


if __name__ == "__main__":
    unittest.main()
