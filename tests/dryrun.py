#!/usr/bin/env python3
"""Scripted dry runs of the two entry kinds on the fixture repositories.

The lead's protocol is driven by this script; the specialists are replaced by stubs that write what a good agent
would write (tests/dryrun_stubs.py); the owner is replaced by a decision script. Everything else is the real
engine: the guards decide whether a spawn or a write is allowed, the artifact and test checks run on every stop,
gates render their evidence and bind hashes, the ledger is appended only through the engine, doctor is real, the
capability commands really run. A dry run therefore proves that profiles, templates, guards and evidence agree
with each other end to end, which no unit test does.

    python3 tests/dryrun.py inception                  # fixtures/empty      → INC-1  → green doctor, v0.1.0
    python3 tests/dryrun.py discovery                  # fixtures/brownfield → DISC-1 → green doctor, baseline-v1
    python3 tests/dryrun.py inception --keep /tmp/inc  # leave the finished repository for inspection
    python3 tests/dryrun.py discovery -v               # print every step

Deliberately not simulated: worktrees (builders write in the item branch), the GitHub surface (the script plays
CI for push, pr, merge and tag and appends action.executed under CONCORDIA_CI=1). The run ends with the real
`concordia complete`, so the profile's on_complete actions (charter promotion, remediation chores) are the engine's.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE / "bin"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import concordia_engine as ce  # noqa: E402

FIXTURES = ENGINE / "tests" / "fixtures"


class DryRunError(AssertionError):
    pass


def git(root: Path, *args: str) -> str:
    return ce.sh(["git", *args], cwd=root).stdout.strip()


class DryRun:
    """One scripted run of one item. `decisions` maps a gate name to the owner's answers per attempt:
    "approve", "approve-with-changes:<note>" or "reject:<note>"; unlisted gates are approved."""

    def __init__(self, fixture: str, kind: str, item: str, ask: str, stubs: dict, decisions: dict | None = None,
                 keep: Path | None = None, verbose: bool = False, memory: str | None = None, handback: bool = False):
        self.fixture, self.kind, self.item, self.ask = fixture, kind, item, ask
        self.handback = handback                 # judges deliver their report through SubagentHandback, as in auto mode
        self.memory = memory                     # an agent-memory command: the run then has the memory server
        self.stubs, self.decisions, self.verbose = stubs, decisions or {}, verbose
        self.tmp = Path(tempfile.mkdtemp(prefix=f"concordia-dryrun-{kind}-")) if keep is None else keep
        self.root = self.tmp / "repo"
        self.log: list[str] = []
        self.attempt: dict[str, int] = {}        # stage name → attempts so far
        self.gate_attempt: dict[str, int] = {}   # gate name → requests so far
        self.actions: list[dict] = []
        self.findings: list[str] = []            # things the run noticed about the engine, reported at the end
        self._t0 = time.time()

    # ------------------------------------------------------------------ plumbing
    def say(self, msg: str) -> None:
        self.log.append(msg)
        if self.verbose:
            print(f"[{time.time() - self._t0:6.1f}s] {msg}", flush=True)

    def commit(self, msg: str) -> None:
        git(self.root, "add", "-A")
        if git(self.root, "status", "--porcelain"):
            git(self.root, "commit", "-qm", msg)

    def must(self, cond: bool, msg: str) -> None:
        if not cond:
            raise DryRunError(msg + "\n--- run log ---\n" + "\n".join(self.log[-30:]))

    # ------------------------------------------------------------------ set-up: the fixture becomes a repo, init, doctor
    def setup(self) -> None:
        if self.root.exists():
            shutil.rmtree(self.root)
        shutil.copytree(FIXTURES / self.fixture, self.root, ignore=shutil.ignore_patterns("__pycache__", ".gitkeep"))
        self.root.mkdir(exist_ok=True)
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "user.email", "dryrun@example.com"); git(self.root, "config", "user.name", "Concordia dry run")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "import fixture")
        self.commit("import fixture files")
        os.environ["CLAUDE_PLUGIN_ROOT"] = str(ENGINE)
        os.environ["CLAUDE_PROJECT_DIR"] = str(self.root)
        os.environ.pop("CONCORDIA_CI", None)
        os.environ["CONCORDIA_MEMORY_SERVER"] = "1" if self.memory else "0"   # never the developer's own server
        os.environ["CONCORDIA_OWNER"] = "octo-owner"                         # never the developer's own login
        if self.memory:
            os.environ["CONCORDIA_MEMORY_CMD"] = self.memory
        else:
            os.environ.pop("CONCORDIA_MEMORY_CMD", None)
        self.engine = ce.Engine(ENGINE)
        self.repo = ce.Repo(self.root, self.engine)
        ce.cmd_init(self.repo)
        before = git(self.root, "status", "--porcelain")
        ce.cmd_init(self.repo)                                           # idempotent: the second run changes nothing more
        self.must(git(self.root, "status", "--porcelain") == before, "init is not idempotent")
        self.commit("chore: concordia init")
        self.repo = ce.Repo(self.root, self.engine)
        rd = ce.doctor(self.repo)
        self.say(f"doctor after init: {rd['verdict']} · allowed kinds {rd['allowed_kinds']}")
        self.must(self.kind in rd["allowed_kinds"], f"doctor does not allow {self.kind} on fixtures/{self.fixture}: {rd['allowed_kinds']}")
        self.commit("chore: readiness after init")

    def start(self) -> None:
        ce.cmd_start(self.repo, self.kind, self.item, self.ask)
        self.repo = ce.Repo(self.root, self.engine)
        branch = self.profile["branch"].format(id=self.item)
        git(self.root, "checkout", "-qb", branch)
        self.commit(f"{self.kind}({self.item}): open item")
        self.say(f"started {self.item} on {branch}")

    @property
    def profile(self) -> dict:
        return self.engine.profile(self.kind)

    @property
    def state(self) -> dict:
        return ce.derive(self.repo, self.item)

    @property
    def facts(self) -> dict:
        return ce.conditions(self.repo, self.item)

    # ------------------------------------------------------------------ the lead's moves, each through the real guard
    def spawn(self, role: str, stage: dict, action: str | None = None) -> None:
        """What the lead's Agent() call goes through: gate-guard and budget-guard, stage.entered on the first allowed
        spawn, the stub's writes through path-guard, then the SubagentStop checks."""
        hook = {"tool_name": "Agent", "tool_input": {"subagent_type": f"concordia:{role}", "prompt": f"{stage['name']} for {self.item}"}}
        d = ce.guard_agent(self.repo, hook)
        self.must(d is None, f"gate-guard denied spawning {role} for {stage['name']}: {(d or {}).get('hookSpecificOutput', {}).get('permissionDecisionReason')}")
        d = ce.guard_budget(self.repo, hook)
        self.must(d is None, f"budget-guard denied spawning {role}: {d}")
        st = self.state
        if st.get("stage") != stage["name"] or st.get("stage_status") != "in_progress":
            self.attempt[stage["name"]] = self.attempt.get(stage["name"], 0) + 1
            ce.ledger_append(self.repo, self.item, "stage.entered", {"stage": stage["name"], "attempt": self.attempt[stage["name"]]})
        key = (stage["name"], role, action) if action else (stage["name"], role)
        stub = self.stubs.get(key) or self.stubs.get(role)
        self.must(stub is not None, f"no stub for {key}")
        self.say(f"spawn {role} · {stage['name']}" + (f" · {action}" if action else "") + f" · attempt {self.attempt[stage['name']]}")
        self.final = ""
        stub(self, self.attempt[stage["name"]])
        hook = {"agent_type": f"concordia:{role}", "agent_id": f"dry-{self.item}-{role}-{stage['name']}-{self.attempt[stage['name']]}",
                "cwd": str(self.root), "last_assistant_message": self.final}
        if self.handback and role in ce.JUDGING_ROLES:
            # the report goes through handback-guard; SubagentStop then sees no closing text and a transcript that lags
            d = ce.guard_handback(self.repo, {**hook, "hook_event_name": "PreToolUse", "tool_name": "SubagentHandback",
                                              "tool_input": {"message": self.final}})
            self.must(d is None, f"handback-guard refused {role}'s report in {stage['name']}: "
                                 f"{(d or {}).get('hookSpecificOutput', {}).get('permissionDecisionReason')}")
            hook["last_assistant_message"] = ""
        problems = ce.stop_artifacts(self.repo, hook)
        self.must(not problems, f"artifact-guard rejected {role}'s output in {stage['name']}:\n  " + "\n  ".join(problems))
        problems = ce.stop_tests(self.repo, hook)
        self.must(not problems, f"test-guard rejected {role} in {stage['name']}:\n" + "\n".join(problems))
        tokens = {"analyst": 9000, "architect": 22000, "security-architect": 8000, "planner": 7000, "scaffolder": 15000,
                  "test-engineer": 11000, "implementer": 18000, "verifier": 6000, "code-reviewer": 12000, "design-reviewer": 9000,
                  "docs-writer": 4000, "release-manager": 3000, "retro-analyst": 7000}.get(role, 5000)
        ce.ledger_append(self.repo, self.item, "stage.cost", {
            "stage": stage["name"], "loop": self.attempt[stage["name"]], "agent": role, "model": "claude-sonnet-4-5",
            "tier": stage.get("tier", "execution"), "tokens": {"input": tokens, "output": tokens // 5, "cache_read": 0, "cache_write": 0},
            "wall_s": 60, "tool_calls": 12, "surface": "dryrun"})

    def answer(self, role: str, text: str) -> None:
        """A judging role has no Write: its report is its output, which the engine writes when the role hands it back
        (handback-guard) or stops (artifact-guard)."""
        self.must(role in ce.JUDGING_ROLES, f"{role} writes its own files")
        self.final = text

    def write(self, role: str, rel: str, text: str) -> Path:
        """A stub's Write goes through path-guard exactly as the agent's would."""
        p = self.root / rel
        d = ce.guard_path(self.repo, {"tool_name": "Write", "tool_input": {"file_path": str(p)}, "cwd": str(self.root),
                                      "agent_type": f"concordia:{role}"})
        self.must(d is None, f"path-guard denied {role} writing {rel}: {(d or {}).get('hookSpecificOutput', {}).get('permissionDecisionReason')}")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def exit_stage(self, stage: dict) -> None:
        problems = ce.stage_exit_check(self.repo, self.item, stage["name"])   # what the CLI refuses on `ledger append stage.exited`
        self.must(not problems, f"stage {stage['name']} cannot exit:\n  " + "\n  ".join(problems))
        ce.ledger_append(self.repo, self.item, "stage.exited", {"stage": stage["name"], "attempt": self.attempt[stage["name"]]})
        self.commit(f"{self.kind}({self.item}): {stage['name']} artifacts (attempt {self.attempt[stage['name']]})")
        self.say(f"exit {stage['name']}")

    def gate(self, name: str) -> str:
        """Packet from the template, request (the engine renders the evidence), then the scripted decision."""
        n = self.gate_attempt[name] = self.gate_attempt.get(name, 0) + 1
        st = self.state
        prev = st["gates"].get(name, {})
        since = "First request." if n == 1 else f"Previous decision: **{prev.get('status')}** — \"{prev.get('note', '')}\". Answered: see the artifact's *Since the last gate*."
        tpl = (ENGINE / "templates" / "gates" / "GATE.md").read_text(encoding="utf-8")
        text = (tpl.replace("{{gate title}}", name.capitalize()).replace("{{gate}}", name).replace("{{ID}}", self.item)
                .replace("{{one line: approve the <artifact> at <path>}}", f"approve the {name} artifact(s) of {self.item}")
                .replace("{{kind}}", self.kind).replace("{{size}}", st.get("size") or ce.computed_size(self.repo, self.item))
                .replace("{{n}}", str(n)).replace("{{timestamp}}", ce.now()).replace("{{pr}}", "#1 (dry run)"))
        text = text.replace("## Since the last gate\n", f"## Since the last gate\n{since}\n", 1)
        text = text.replace("1. \n2. \n3. \n", f"1. Dry run of {self.kind}: approve {name} for {self.item}.\n2. Trade-off: none worth a sentence in a dry run.\n3. Not asked today: anything after this gate.\n", 1)
        spec = self.profile.get("gates", {}).get(name) or {}
        if name == "baseline" or {"doctor_green", "harness_green"} & set(spec.get("requires", [])):
            ce.doctor(self.repo)                                        # the lead runs doctor before a gate that requires it; the evidence reads readiness.json
            self.commit(f"{self.kind}({self.item}): readiness before gate {name}")
        pk = self.repo.item_dir(self.item) / "gates" / f"GATE-{name}.md"
        pk.parent.mkdir(parents=True, exist_ok=True)
        pk.write_text(text, encoding="utf-8")
        ev = ce.gate_request(self.repo, self.item, name, pk)
        body = pk.read_text(encoding="utf-8")
        self.must("{{" not in ce.strip_comments(body), f"packet {name} still holds a placeholder")
        self.must(ce.evidence_hash_in(body) == ev["data"]["evidence_hash"], "evidence hash not stamped into the packet")
        self.commit(f"{self.kind}({self.item}): request gate {name} ({n})")
        script = self.decisions.get(name) or []
        raw = script[n - 1] if n - 1 < len(script) else "approve"
        decision, _, note = raw.partition(":")
        note = note or (f"dry-run {decision}")
        ce.gate_decide(self.repo, self.item, name, decision, note, "terminal", f"dryrun-session-{n}")
        self.commit(f"{self.kind}({self.item}): gate {name} {decision}")
        self.say(f"gate {name} #{n}: {decision}" + (f" — {note}" if decision != "approve" else ""))
        return decision

    def loop(self, src: str, dst: str, reason: str) -> None:
        key = f"{src}_to_{dst}"
        count = self.state["loops"].get(key, 0) + 1
        ce.ledger_append(self.repo, self.item, "loop.started", {"from": src, "to": dst, "key": key, "reason": reason, "count": count})
        self.say(f"loop {src} → {dst} #{count}: {reason}")

    def ci(self, action: str, value: str | None = None) -> None:
        """The workflow's half of a headless action: perform it with CI's own credentials and append action.executed."""
        branch = git(self.root, "rev-parse", "--abbrev-ref", "HEAD")
        sha = git(self.root, "rev-parse", "--short", "HEAD")
        ce.ledger_append(self.repo, self.item, "action.requested", {"action": action, "branch": branch, "sha": sha, "value": value})
        result = "ok"
        if action == "push":
            result = "ok (dry run: no remote)"
        elif action == "pr":
            result = "ok: PR #1 (dry run)"
        elif action == "merge":
            git(self.root, "checkout", "-q", "main")
            git(self.root, "merge", "-q", "--no-ff", "-m", f"Merge {branch} ({self.item})", branch)
            git(self.root, "checkout", "-q", branch)
            git(self.root, "merge", "-q", "--ff-only", "main")
        elif action == "tag":
            git(self.root, "tag", value, "main")
            result = f"ok: {value} on main"
        else:
            result = f"skipped in dry run ({action})"
        os.environ["CONCORDIA_CI"] = "1"
        try:
            ce.ledger_append(self.repo, self.item, "action.executed", {"action": action, "run_id": f"dryrun-{len(self.actions) + 1}", "result": result},
                             actor="ci", privileged=True)
        finally:
            os.environ.pop("CONCORDIA_CI", None)
        self.actions.append({"action": action, "result": result})
        self.commit(f"ci: {action} executed")
        self.say(f"ci {action}: {result}")

    # ------------------------------------------------------------------ the pipeline
    def run_stage(self, stage: dict) -> None:
        name = stage["name"]
        before = ce.gate_before(self.profile, self.facts, name)
        if before:
            self.must(self.state["gates"].get(before, {}).get("status", "").startswith("approve"), f"{name} cannot start: gate {before} not approved")
        if stage.get("steps"):
            self.run_steps(stage)
        else:
            for a in stage.get("agents", []):
                if ce.evaluate(a.get("when"), self.facts):
                    self.spawn(a["role"], stage)
            for r in stage.get("stage_review", []):
                self.spawn(r["role"], stage)
            self.exit_stage(stage)
        verdict = self.verdict_of(name)
        if stage.get("loop_to") and verdict in ("fail", "changes-required"):
            # the lead re-spawns only the fixing role with the failing ids, then the judging stage again
            self.loop(name, stage["loop_to"], f"{name} verdict {verdict}")
            target = ce.stage_by_name(self.profile, stage["loop_to"])
            fixer = "implementer" if "implementer" in ce.stage_roles(target) else "scaffolder"
            self.spawn(fixer, target)
            self.exit_stage(target)
            self.run_stage(stage)
            return
        g = stage.get("gate")
        if g and ce.evaluate(self.profile["gates"].get(g, {}).get("when"), self.facts):
            while self.gate(g) == "reject":
                self.run_stage_again(stage)

    def run_stage_again(self, stage: dict) -> None:
        """A rejected gate re-runs the stage with the note as input: same guards, next attempt."""
        for a in stage.get("agents", []):
            if ce.evaluate(a.get("when"), self.facts):
                self.spawn(a["role"], stage)
        for r in stage.get("stage_review", []):
            self.spawn(r["role"], stage)
        self.exit_stage(stage)

    def run_steps(self, stage: dict) -> None:
        for step in stage["steps"]:
            if not ce.evaluate(step.get("when"), self.facts):
                self.say(f"step {step.get('action') or 'gate ' + step['gate']}: skipped (condition false)")
                continue
            if "gate" in step:
                d = self.gate(step["gate"])
                self.must(d != "reject", f"gate {step['gate']} rejected inside release steps; the dry run does not script that path")
                continue
            action = step["action"]
            if action in ("push", "pr", "merge", "tag", "deploy-staging", "deploy-prod"):
                self.spawn(step["agent"], stage, action)            # the release-manager writes 70-release.md and requests
                self.ci(action, step.get("value"))                   # the workflow executes
            else:
                self.spawn(step["agent"], stage, action)
        self.exit_stage(stage)

    def verdict_of(self, stage_name: str) -> str | None:
        art = {"verify": "50-verify.md", "review": "60-review.md"}.get(stage_name)
        if not art:
            return None
        md = self.repo.artifact(self.item, art)
        lines = [line for line in md.splitlines() if line.startswith("VERDICT:")]
        if not lines:
            return None
        if stage_name == "verify":
            return "fail" if any("fail" in line for line in lines) else "pass"
        return "changes-required" if any("changes-required" in line for line in lines) else "approve"

    def run(self) -> dict:
        self.setup()
        self.start()
        for stage in ce.active_stages(self.profile, self.facts):
            self.run_stage(stage)
        return self.finish()

    def finish(self) -> dict:
        """`concordia complete`: the profile's on_complete actions, then item.completed."""
        res = ce.complete(self.repo, self.item)
        for a in res["actions"]:
            self.say(f"on_complete.{a['action']}: " + json.dumps({k: v for k, v in a.items() if k != "action"}, sort_keys=True))
        self.completion = res
        self.commit(f"{self.kind}({self.item}): complete")
        self.repo = ce.Repo(self.root, self.engine)
        rd = ce.doctor(self.repo)
        self.commit("chore: readiness at completion")
        problems = ce.ledger_verify(self.repo, self.item)
        ok = not problems
        self.say(f"doctor at completion: {rd['verdict']} · allowed {rd['allowed_kinds']} · ledger verify {'ok' if ok else problems}")
        return {"verdict": rd["verdict"], "allowed": rd["allowed_kinds"], "red": [c["check"] for c in rd["checks"] if c["result"] == "red"],
                "ledger_ok": ok, "actions": self.actions, "findings": self.findings, "root": self.root,
                "cost": ce.cost_summary(self.repo, self.item), "state": self.state, "log": self.log,
                "completion": self.completion}


def main(argv: list[str] | None = None) -> int:
    import dryrun_stubs as stubs
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["inception", "discovery"])
    ap.add_argument("--keep", type=Path, help="directory to run in and leave behind")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    run = stubs.inception_run(keep=a.keep, verbose=a.verbose) if a.kind == "inception" else stubs.discovery_run(keep=a.keep, verbose=a.verbose)
    try:
        res = run.run()
    except DryRunError as e:
        print(f"DRY RUN FAILED: {e}", file=sys.stderr)
        return 1
    print(f"{a.kind} on fixtures/{run.fixture}: doctor {res['verdict']} · allowed kinds {res['allowed']} · ledger verified {res['ledger_ok']}")
    print(f"actions: " + ", ".join(f"{x['action']} → {x['result']}" for x in res["actions"]))
    print(f"cost: {res['cost']['tokens']:,} tokens over {len(res['cost']['by_stage'])} stages")
    for f in res["findings"]:
        print(f"finding: {f}")
    print(f"repository: {res['root']}" + ("" if a.keep else " (temporary)"))
    if a.keep is None:
        shutil.rmtree(run.tmp, ignore_errors=True)
    return 0 if res["verdict"] == "green" and res["ledger_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
