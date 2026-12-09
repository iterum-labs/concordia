#!/usr/bin/env python3
"""Concordia engine — the single implementation behind `bin/concordia` and every hook.

Design rules this file holds to:
  * Pure functions over files. The ledger is append-only; state is derived by replay.
  * No stack command is named here; everything runs through the capability contract.
  * Every guard is a function of (hook input, profile, capabilities, ledger) and is unit-testable.
  * User errors exit 1 with one line; guard denials exit 0 with hook JSON (PreToolUse) or exit 2 (Stop hooks).

Runtime: Python 3.10+, PyYAML (the only dependency).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import fnmatch
import glob
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any, Iterable

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover
    sys.stderr.write("concordia: PyYAML is required (pip install pyyaml)\n")
    sys.exit(1)

ENGINE_VERSION = "0.1.11"
STAGES = ["frame", "design", "plan", "build", "verify", "review", "release", "learn"]
KINDS = ["feature", "bugfix", "refactor", "spike", "hotfix", "chore", "inception", "discovery"]
PREFIX = {"feature": "FEAT", "bugfix": "BUG", "refactor": "REF", "spike": "SPK", "hotfix": "HOT",
          "chore": "CHORE", "inception": "INC", "discovery": "DISC"}
JUDGING_ROLES = {"verifier", "code-reviewer", "security-reviewer", "design-reviewer"}
BUILD_ROLES = {"implementer", "scaffolder"}
# Roles whose every output lives in docs/concordia/ (frame, design, ADRs, threat model, plan, learn): path-guard
# keeps their Write and Edit there.
DOCS_ONLY_ROLES = {"analyst", "architect", "security-architect", "planner", "retro-analyst"}
ID_RE = re.compile(r"\b(AC|INV|NFR|OQ|Q|C|D|T|F|P)-(\d+)\b")
PRIVILEGED_EVENTS = {"gate.decided", "action.executed"}
AGENT_EVENTS = {"stage.entered", "stage.exited", "gate.requested", "loop.started", "escalation.raised",
                "action.requested", "baseline.proposed", "stage.cost", "note", "engine.upgraded", "item.created",
                "item.completed", "checkpoint"}
DEFAULT_PROTECTED = [".claude/**", "docs/concordia/**/ledger.jsonl", "docs/concordia/**/state.json",
                     "docs/concordia/engine.lock", "docs/concordia/project.yaml", ".github/workflows/**", ".github/actions/**",
                     ".github/CODEOWNERS", "docs/concordia/baseline/approvers", ".env", ".env.*", "**/secrets/**"]
# Files the engine keeps current. init writes them; upgrade rewrites one only while it is unchanged since the engine
# wrote it (its hash is in engine.lock, or is one an earlier engine wrote), and reports an edited one instead.
ENGINE_FILES = (".github/actions/concordia-engine/action.yml", ".github/workflows/concordia-gates.yml",
                ".github/workflows/concordia-resume.yml", ".github/workflows/ci.yml")
# SHA-256 of what earlier engines wrote for those files, so repositories initialised before engine.lock recorded
# file hashes can still be upgraded in place.
EARLIER_ENGINE_FILES = {
    ".github/workflows/concordia-gates.yml": {"5ca22bf29dfaee8d8d4a4171d28353a861b704e70e0f2b64c60fab6fedb3a0e0"},
    ".github/workflows/concordia-resume.yml": {"b92bb764458f0cad3b188f224e7fb11208b4e52e63d7f082a42cc40ada8a2d46",
                                               "d36a232b3f662a033e4fc642ceb0faa576652338f242016cf6c3ac5f98ab7a41"},
    ".github/workflows/ci.yml": {"d92e1b2d66f3fb7bceb802b9fecaa1249d3713040c3fa7038ce3ac947b14a5c6"},
}
UNPINNED_ENGINE = "0" * 40
PROTECTION_MODES = ("required", "solo")
REQUIRED_DENY = ["Bash(git push --force*)", "Bash(git push -f *)", "Bash(git commit --no-verify*)",
                 "Edit(.claude/**)", "Write(.claude/**)", "Edit(**/ledger.jsonl)", "Write(**/ledger.jsonl)",
                 "Edit(docs/concordia/project.yaml)", "Write(docs/concordia/project.yaml)", "Read(./.env*)"]
REQUIRED_ASK = ["Bash(git push *)", "Bash(gh pr merge *)", "Bash(gh release *)"]


# ----------------------------------------------------------------------------- utilities
class UserError(Exception):
    """An error the owner can act on; printed as one line, exit 1."""


def now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).astimezone().isoformat(timespec="seconds")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_text(path.read_text(encoding="utf-8")) if path.exists() else ""


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8") or "null")


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def load_yaml(path: Path) -> Any:
    if not path.exists():
        raise UserError(f"missing file: {path}")
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def sh(cmd: list[str], cwd: Path | None = None, check: bool = False, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, check=check, timeout=timeout)


def code_tree(repo: Repo) -> str:
    """Identity of the committed tree without docs/concordia/**: readiness describes the code and its harness, and
    committing readiness itself, a ledger or an artifact must not make it stale."""
    listing = [line for line in git(repo.root, "ls-tree", "-r", "HEAD").splitlines() if "\tdocs/concordia/" not in line]
    return sha256_text("\n".join(listing))[:40] if listing else ""


def git(root: Path, *args: str) -> str:
    cp = sh(["git", *args], cwd=root)
    return cp.stdout.strip() if cp.returncode == 0 else ""


def cache_dir(repo: "Repo") -> Path:
    """Per-repository scratch outside the worktree (never committed, never protected)."""
    import tempfile
    d = Path(tempfile.gettempdir()) / f"concordia-{sha256_text(str(repo.root))[:12]}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def plugin_root() -> Path:
    env = os.environ.get("CLAUDE_PLUGIN_ROOT")
    if env:
        return Path(env)
    return Path(__file__).resolve().parent.parent


def project_root(start: Path | None = None) -> Path:
    """The main checkout of the repository, even when called from a subagent worktree."""
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    start = Path(env) if env else (start or Path.cwd())
    top = git(start, "rev-parse", "--show-toplevel")
    root = Path(top) if top else start
    worktrees = git(root, "worktree", "list", "--porcelain")
    if worktrees:
        first = worktrees.splitlines()[0]
        if first.startswith("worktree "):
            main = Path(first[len("worktree "):])
            if main != root and (main / "docs" / "concordia").exists():
                return main
    return root


def norm(path: Path | str, root: Path) -> str:
    p = Path(path)
    if not p.is_absolute():
        p = (root / p)
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return p.resolve().as_posix()


def linked_worktree(repo: "Repo", path: Path | str) -> Path | None:
    """The top level of the linked worktree of this repository that holds `path`; None for the main checkout, for a
    path in no git checkout and for a checkout of another repository."""
    common = repo.common_dir
    if common is None:
        return None
    p = Path(path)
    p = (p if p.is_absolute() else repo.root / p).resolve()
    d = p if p.is_dir() else p.parent
    while not d.exists() and d != d.parent:
        d = d.parent
    out = git(d, "rev-parse", "--path-format=absolute", "--show-toplevel", "--git-common-dir").splitlines()
    if len(out) != 2:
        return None
    top = Path(out[0]).resolve()
    if top == repo.root.resolve() or Path(out[1]).resolve() != common:
        return None
    return top


def checkout_rel(repo: "Repo", path: Path | str) -> tuple[str, Path | None]:
    """A path as the guards read it, relative to the checkout that holds it, and that checkout when it is a builder's
    own worktree. A linked worktree of this repository is a checkout of its own where Claude Code puts a subagent's
    (`.claude/worktrees/<name>`) and anywhere outside the main checkout. One nested anywhere else in the main checkout
    is only a directory of it, so an agent cannot make a protected directory writable by adding a worktree there."""
    wt = linked_worktree(repo, path)
    if wt is not None:
        main = repo.root.resolve()
        if not wt.is_relative_to(main) or wt.parent == main / ".claude" / "worktrees":
            return norm(path, wt), wt
    return norm(path, repo.root), None


def checkout_root(repo: "Repo", cwd: Path | str | None) -> Path:
    """The checkout a command runs in: the linked worktree of this repository that holds `cwd`, else the main one."""
    return (linked_worktree(repo, cwd) if cwd else None) or repo.root


def match_any(rel: str, patterns: Iterable[str]) -> bool:
    for pat in patterns:
        if fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch("/" + rel, pat):
            return True
        if pat.endswith("/**") and (rel == pat[:-3] or rel.startswith(pat[:-3] + "/")):
            return True
        if "**/" in pat and fnmatch.fnmatch(rel, pat.replace("**/", "")):
            return True
    return False


# ----------------------------------------------------------------------------- markdown
def strip_comments(md: str) -> str:
    """Drop HTML comments: templates carry guidance and worked examples in them, and an example row or
    heading inside a comment must never be read as content. The template marker is read separately."""
    return re.sub(r"<!--.*?-->", "", md, flags=re.S)


def headings(md: str) -> list[tuple[int, str]]:
    md = strip_comments(md)
    return [(len(m.group(1)), m.group(2).strip()) for m in re.finditer(r"^(#{1,6})\s+(.+?)\s*$", md, re.M)]


def section(md: str, heading: str) -> str:
    """Text of the first section whose heading starts with `heading` (case-insensitive), to the next heading of same or higher level."""
    lines = strip_comments(md).splitlines()
    start = level = None
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if m and m.group(2).strip().lower().startswith(heading.lower()):
            start, level = i + 1, len(m.group(1))
            break
    if start is None:
        return ""
    out = []
    for line in lines[start:]:
        m = re.match(r"^(#{1,6})\s+", line)
        if m and len(m.group(1)) <= level:
            break
        out.append(line)
    return "\n".join(out)


def tables(md: str) -> list[list[list[str]]]:
    """All pipe tables in `md` as lists of rows (header first), cells stripped."""
    out, cur = [], []
    for line in strip_comments(md).splitlines() + [""]:
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
                continue
            cur.append(cells)
        elif cur:
            out.append(cur)
            cur = []
    return out


def table_under(md: str, heading: str) -> list[list[str]]:
    t = tables(section(md, heading))
    return t[0] if t else []


def rows(table: list[list[str]]) -> list[dict[str, str]]:
    if len(table) < 2:
        return []
    hdr = [h.lower() for h in table[0]]
    return [dict(zip(hdr, r + [""] * (len(hdr) - len(r)))) for r in table[1:]]


def col(row: dict[str, str], *names: str) -> str:
    for n in names:
        for k, v in row.items():
            if k.startswith(n.lower()):
                return v
    return ""


def ids_in(text: str, kinds: Iterable[str] | None = None) -> list[str]:
    found = [f"{m.group(1)}-{m.group(2)}" for m in ID_RE.finditer(strip_comments(text))]
    return [i for i in found if kinds is None or i.split("-")[0] in kinds]


def defined_ids(md: str) -> set[str]:
    """Ids defined in the first column of any table in the artifact."""
    out = set()
    for t in tables(md):
        for r in t[1:]:
            if r and re.fullmatch(r"\*{0,2}(AC|INV|NFR|OQ|Q|C|D|T|F|P)-\d+\*{0,2}", r[0]):
                out.add(r[0].strip("*"))
    return out


def template_marker(md: str) -> dict[str, str]:
    m = re.search(r"<!--\s*concordia:\s*(.*?)\s*-->", md)
    if not m:
        return {}
    return dict(kv.split("=", 1) for kv in m.group(1).split() if "=" in kv)


# ----------------------------------------------------------------------------- engine config
class Engine:
    def __init__(self, root: Path | None = None):
        self.root = root or plugin_root()
        self.config = load_yaml(self.root / "engine.yaml")
        self.version = self.config.get("engine_version", ENGINE_VERSION)

    def profile(self, kind: str) -> dict:
        if kind not in KINDS:
            raise UserError(f"unknown kind '{kind}'; kinds: {', '.join(KINDS)}")
        return load_yaml(self.root / "profiles" / f"{kind}.yaml")

    def template(self, name: str) -> Path:
        for base in (self.root / "templates" / "work", self.root / "templates", self.root / "templates" / "gates"):
            p = base / name
            if p.exists():
                return p
        raise UserError(f"template not found: {name}")

    def commit(self) -> str | None:
        """The engine's git commit when it runs from a git checkout. CI installs exactly this commit (the pin in
        .github/actions/concordia-engine), so it must also exist in the repository CONCORDIA_ENGINE_REPO names."""
        sha = git(self.root, "rev-parse", "HEAD") if (self.root / ".git").exists() else ""
        return sha if re.fullmatch(r"[0-9a-f]{40}", sha) else None

    def checksum(self) -> str:
        h = hashlib.sha256()
        for p in sorted(list((self.root / "profiles").glob("*.yaml")) + list((self.root / "templates").rglob("*.md"))):
            h.update(p.read_bytes())
        return h.hexdigest()[:16]

    def model_for(self, tier: str) -> str:
        return self.config.get("tiers", {}).get(tier, "inherit")


def stage_roles(stage: dict) -> set[str]:
    roles = {a["role"] for a in stage.get("agents", [])}
    roles |= {r["role"] for r in stage.get("stage_review", [])}
    roles |= {s["agent"] for s in stage.get("steps", []) if "agent" in s}
    return roles


def profile_check(engine: Engine, kind: str) -> list[str]:
    """Validator rules from profiles/README.md. Returns problems; empty means valid."""
    p = engine.profile(kind)
    problems: list[str] = []
    names = [s["name"] for s in p.get("stages", [])]
    if names != [n for n in STAGES if n in names] or len(set(names)) != len(names):
        problems.append("stages must be a subset of the canonical order, each at most once")
    agents_dir = engine.root / "agents"
    gates = p.get("gates", {})
    for s in p.get("stages", []):
        for role in stage_roles(s):
            if not (agents_dir / f"{role}.md").exists():
                problems.append(f"stage {s['name']}: unknown role {role}")
            if s["name"] == "build" and role in JUDGING_ROLES:
                problems.append(f"build stage may not include {role}")
            if s["name"] != "build" and role in BUILD_ROLES and "steps" not in s:
                problems.append(f"{role} may only appear in build")
        if s.get("template"):
            try:
                engine.template(s["template"])
            except UserError as e:
                problems.append(str(e))
        g = s.get("gate")
        if g and g not in gates:
            problems.append(f"stage {s['name']} references undefined gate {g}")
        for st in s.get("steps", []):
            if "gate" in st and st["gate"] not in gates:
                problems.append(f"release step references undefined gate {st['gate']}")
        if s.get("loop_to"):
            if s["loop_to"] not in names[: names.index(s["name"])]:
                problems.append(f"stage {s['name']}: loop_to must point to an earlier stage")
            if f"{s['name']}_to_{s['loop_to']}" not in p.get("loops", {}):
                problems.append(f"stage {s['name']}: loops.{s['name']}_to_{s['loop_to']} missing")
    if "merge" in gates:
        req = set(gates["merge"].get("requires", []))
        if "verify_pass" not in req:
            problems.append("merge gate must require verify_pass")
        if "review_clean" not in req and not gates["merge"].get("review_post_hoc"):
            problems.append("merge gate must require review_clean unless review_post_hoc: true and on_complete creates a follow-up item")
        if gates["merge"].get("review_post_hoc") and not any(a.get("action") == "create_item" for a in p.get("on_complete", [])):
            problems.append("review_post_hoc requires an on_complete create_item action")
    for act in p.get("on_complete") or []:
        if act.get("action") not in COMPLETE_ACTIONS:
            problems.append(f"on_complete: unknown action {act.get('action')}")
        elif act["action"] in ("create_item", "create_items_from_backlog") and act.get("kind") not in KINDS:
            problems.append(f"on_complete.{act['action']}: kind must be one of the kinds")
    if "deploy" in gates and "staging_smoke_pass" not in gates["deploy"].get("requires", []):
        problems.append("deploy gate must require staging_smoke_pass")
    if gates.get("budget", {}).get("when") != "engine":
        problems.append("budget gate with when: engine is mandatory")
    for size, ov in (p.get("size", {}).get("overrides") or {}).items():
        for group in ov.get("merge_gates", []):
            for g in group:
                if g not in gates:
                    problems.append(f"size {size} merges unknown gate {g}")
    return problems


# ----------------------------------------------------------------------------- repository model
class Repo:
    def __init__(self, root: Path | None = None, engine: Engine | None = None):
        self.root = root or project_root()
        self.engine = engine or Engine()
        self.docs = self.root / "docs" / "concordia"
        self.baseline = self.docs / "baseline"
        self.work = self.docs / "work"

    @property
    def common_dir(self) -> Path | None:
        """The repository's shared git directory, which every one of its worktrees names as its common dir."""
        if not hasattr(self, "_common_dir"):
            out = git(self.root, "rev-parse", "--path-format=absolute", "--git-common-dir")
            self._common_dir = Path(out).resolve() if out else None
        return self._common_dir

    # -- config
    @property
    def capabilities(self) -> dict:
        p = self.baseline / "capabilities.yaml"
        return load_yaml(p) if p.exists() else {}

    @property
    def protected_paths(self) -> list[str]:
        return list(DEFAULT_PROTECTED) + list((self.capabilities.get("paths") or {}).get("protected") or [])

    @property
    def flagged_modules(self) -> list[dict]:
        return [m for m in (self.capabilities.get("modules") or []) if m.get("flagged")]

    def module_for(self, rel: str) -> str | None:
        for m in self.capabilities.get("modules") or []:
            if match_any(rel, m.get("paths") or []):
                return m["name"]
        return None

    @property
    def lock(self) -> dict:
        return read_json(self.docs / "engine.lock", {}) or {}

    def settings(self) -> tuple[dict, str | None]:
        """docs/concordia/project.yaml and the reason it is invalid, if it is. Owner-written; absent means defaults."""
        p = self.docs / "project.yaml"
        if not p.exists():
            return {}, None
        try:
            data = load_yaml(p) or {}
        except yaml.YAMLError as e:
            return {}, f"not valid YAML: {str(e).splitlines()[0]}"
        if not isinstance(data, dict):
            return {}, "not a mapping"
        mode = (data.get("github") or {}).get("protection", "required")
        if mode not in PROTECTION_MODES:
            return data, f"github.protection is {mode!r}; it must be required or solo"
        return data, None

    @property
    def solo(self) -> bool:
        """GitHub protection is not enforced, by the owner's choice. An invalid file fails closed (required)."""
        data, err = self.settings()
        return not err and (data.get("github") or {}).get("protection") == "solo"

    @property
    def current(self) -> str | None:
        p = self.docs / ".current"
        return p.read_text(encoding="utf-8").strip() if p.exists() else None

    def set_current(self, item: str | None) -> None:
        p = self.docs / ".current"
        if item is None:
            p.unlink(missing_ok=True)
        else:
            p.write_text(item + "\n", encoding="utf-8")

    def item_dir(self, item: str) -> Path:
        return self.work / item

    def items(self) -> list[str]:
        return sorted(p.name for p in self.work.glob("*") if (p / "ledger.jsonl").exists()) if self.work.exists() else []

    def artifact(self, item: str, name: str) -> str:
        p = self.item_dir(item) / name
        return p.read_text(encoding="utf-8") if p.exists() else ""

    def quality_bar_budget(self, kind: str, size: str) -> dict:
        md = (self.baseline / "quality-bar.md").read_text(encoding="utf-8") if (self.baseline / "quality-bar.md").exists() else ""
        for r in rows(table_under(md, "Token budgets")):
            if col(r, "kind").lower() == kind and size in col(r, "size").upper().split("/"):
                try:
                    return {"per_stage": int(col(r, "per stage").replace(",", "").split()[0]),
                            "per_item": int(col(r, "per item").replace(",", "").split()[0]), "source": "quality bar"}
                except (ValueError, IndexError):
                    break
        d = self.engine.config.get("budget_defaults", {})
        return {"per_stage": d.get("tokens_per_stage", {}).get(size, 400000),
                "per_item": d.get("tokens_per_item", {}).get(size, 2500000), "source": "engine defaults"}


# ----------------------------------------------------------------------------- ledger
def ledger_path(repo: Repo, item: str) -> Path:
    if item == "baseline":
        return repo.baseline / "ledger.jsonl"
    return repo.item_dir(item) / "ledger.jsonl"


def ledger_read(repo: Repo, item: str) -> list[dict]:
    p = ledger_path(repo, item)
    if not p.exists():
        return []
    out = []
    for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise UserError(f"{p}:{n}: corrupt ledger line ({e})")
    return out


def ledger_verify(repo: Repo, item: str) -> list[str]:
    """Hash-chain check; returns problems."""
    return chain_problems(ledger_read(repo, item))


def chain_problems(events: list[dict]) -> list[str]:
    prev, problems = "", []
    for ev in events:
        if ev.get("prev") != prev:
            problems.append(f"seq {ev.get('seq')}: chain broken")
        body = {k: v for k, v in ev.items() if k != "hash"}
        if sha256_text(json.dumps(body, sort_keys=True)) != ev.get("hash"):
            problems.append(f"seq {ev.get('seq')}: hash mismatch")
        prev = ev.get("hash", "")
    return problems


ITEM_ID = re.compile(r"[A-Z]+-[0-9]+")


def push_check(repo: Repo, item: str, base: str, head: str) -> dict:
    """Check the headless lead's commits before a job that holds a push credential pushes them (design: *Credentials
    stay out of jobs that run project code*). The lead's job runs project code, so whatever it hands over is untrusted:
    `head` must fast-forward `base`, touch no protected path except this item's ledger and state, and extend the
    ledger only by appending well-chained events that no agent may write. Reads `head` through git only; nothing from
    it is checked out or run. `base` is the commit the workflow was dispatched on, whose protected paths apply."""
    if not ITEM_ID.fullmatch(item or ""):
        raise UserError(f"not a Concordia item id: {item!r}")
    for ref in (base, head):
        if sh(["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], cwd=repo.root).returncode != 0:
            raise UserError(f"no such commit: {ref}")
    problems: list[str] = []
    if sh(["git", "merge-base", "--is-ancestor", base, head], cwd=repo.root).returncode != 0:
        problems.append(f"{head} does not fast-forward {base}")
    commits = int(git(repo.root, "rev-list", "--count", f"{base}..{head}") or 0)
    cp = sh(["git", "diff", "--name-only", "--no-renames", "-z", base, head], cwd=repo.root)
    paths = [p for p in cp.stdout.split("\0") if p]
    item_rel = repo.item_dir(item).relative_to(repo.root).as_posix()
    ledger_rel, own = f"{item_rel}/ledger.jsonl", {f"{item_rel}/ledger.jsonl", f"{item_rel}/state.json"}
    for rel in paths:
        if rel not in own and match_any(rel, repo.protected_paths):
            problems.append(f"{rel}: a protected path, which no agent writes")

    def show(ref: str) -> str:
        cp = sh(["git", "show", f"{ref}:{ledger_rel}"], cwd=repo.root)
        return cp.stdout if cp.returncode == 0 else ""

    old, new = show(base), show(head)
    events: list[dict] = []
    if not new.startswith(old):
        problems.append(f"{ledger_rel}: earlier lines were changed; the ledger is append-only")
    else:
        for n, line in enumerate(new.splitlines(), 1):
            if not line.strip():
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError as e:
                problems.append(f"{ledger_rel}:{n}: corrupt ledger line ({e})")
                continue
            events.append(ev)
            if n > len(old.splitlines()) and ev.get("event") in PRIVILEGED_EVENTS:
                problems.append(f"{ledger_rel}:{n}: {ev.get('event')} is written by the owner or by CI, never by a headless run")
        problems += [f"{ledger_rel}: {p}" for p in chain_problems(events)]
    pending = (derive(repo, item, events).get("pending_gate") or {}).get("gate") if events and not problems else None
    return {"item": item, "base": base, "head": head, "commits": commits, "paths": paths, "pending_gate": pending,
            "problems": problems}


def ledger_append(repo: Repo, item: str, event: str, data: dict | None = None, actor: str = "agent",
                  privileged: bool = False) -> dict:
    if event in PRIVILEGED_EVENTS and not privileged:
        raise UserError(f"{event} may only be written by the owner (/concordia:gate) or CI")
    if event not in PRIVILEGED_EVENTS | AGENT_EVENTS:
        raise UserError(f"unknown event type {event}")
    if event == "escalation.raised" and item != "baseline":
        packet = repo.item_dir(item) / "ESCALATION.md"
        if not packet.exists():
            raise UserError(f"write {packet.relative_to(repo.root)} first: the owner answers an escalation against it")
        data = {**(data or {}), "path": packet.relative_to(repo.root).as_posix(), "hash": packet_hash(packet)}
    events = ledger_read(repo, item)
    prev = events[-1]["hash"] if events else ""
    ev = {"seq": len(events) + 1, "ts": now(), "actor": actor, "item": item, "event": event, "data": data or {}, "prev": prev}
    ev["hash"] = sha256_text(json.dumps(ev, sort_keys=True))
    p = ledger_path(repo, item)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(ev, sort_keys=True) + "\n")
    if item != "baseline":
        write_json(repo.item_dir(item) / "state.json", derive(repo, item))
        memory_sync(repo, item, ev)
    return ev


TOKEN_KINDS = ("input", "output", "cache_read", "cache_write")
# Budgets count the tokens a request newly processes or produces. A cache read re-reads context that was counted when
# it was written, and every request of a long session re-reads all of it, so cache reads are reported and priced but
# not budgeted (owner's decision, 24 Nov 2026).
BUDGET_TOKEN_KINDS = ("input", "output", "cache_write")
ESCALATION_GATE = "escalation"   # an escalation is answered like a gate, against the hash of ESCALATION.md


def event_tokens(data: dict) -> dict[str, int] | None:
    """A stage.cost event's tokens by kind, or None when cost-meter could not measure them ("unknown")."""
    t = data.get("tokens")
    if not isinstance(t, dict):
        return None
    try:
        return {k: int(t.get(k, 0) or 0) for k in TOKEN_KINDS}
    except (TypeError, ValueError):
        return None


def budget_tokens(t: dict[str, int] | None) -> int:
    return sum(t[k] for k in BUDGET_TOKEN_KINDS) if t else 0


def derive(repo: Repo, item: str, events: list[dict] | None = None) -> dict:
    """Replay the ledger (or the given events) into the current state. Never read state.json to decide anything."""
    st: dict[str, Any] = {"item": item, "kind": None, "size": None, "stage": None, "stage_status": None, "loop_target": None,
                          "attempt": {}, "gates": {}, "pending_gate": None, "loops": {}, "pending_actions": [],
                          "escalation": None, "completed": False,
                          "cost": {"tokens": 0, "budget_tokens": 0, "unmetered": 0, "by_stage": {}, "budget_by_stage": {}},
                          "last_event": None, "engine_version": None}
    for ev in ledger_read(repo, item) if events is None else events:
        d, e = ev.get("data", {}), ev["event"]
        st["last_event"] = e
        if e == "item.created":
            st.update(kind=d.get("kind"), size=d.get("size"), engine_version=d.get("engine_version"))
        elif e == "stage.entered":
            st["stage"], st["stage_status"] = d["stage"], "in_progress"
            st["attempt"][d["stage"]] = st["attempt"].get(d["stage"], 0) + 1
            st["pending_gate"] = None
            st["loop_target"] = None
        elif e == "stage.exited":
            st["stage"], st["stage_status"] = d["stage"], "exited"
        elif e == "gate.requested":
            st["pending_gate"] = {"gate": d["gate"], "packet_hash": d["packet_hash"], "at": ev["ts"]}
            st["gates"].setdefault(d["gate"], {})["status"] = "requested"
            st["gates"][d["gate"]]["packet_hash"] = d["packet_hash"]
        elif e == "gate.decided":
            st["gates"][d["gate"]] = {"status": d["decision"], "note": d.get("note", ""), "at": ev["ts"],
                                      "packet_hash": d["packet_hash"], "surface": d.get("surface")}
            st["pending_gate"] = None
            if d["gate"] == ESCALATION_GATE:   # approved: the item goes on as the note says; rejected: it stops here
                if d["decision"] == "reject" and st["escalation"]:
                    st["escalation"] = {**st["escalation"], "decision": "reject", "note": d.get("note", "")}
                else:
                    st["escalation"] = None
            elif d["decision"] == "reject":   # a rejection re-runs the stage: it is a loop, and status/report count it as one
                st["loops"]["gate_reject"] = st["loops"].get("gate_reject", 0) + 1
        elif e == "loop.started":
            key = d.get("key") or f"{d.get('from')}_to_{d.get('to')}"
            st["loops"][key] = st["loops"].get(key, 0) + 1
            st["loop_target"] = d.get("to") or key.split("_to_")[-1]
            st["pending_gate"] = None
        elif e == "escalation.raised":
            st["escalation"] = {"reason": d.get("reason"), "at": ev["ts"], "packet_hash": d.get("hash")}
            st["pending_gate"] = {"gate": ESCALATION_GATE, "packet_hash": d.get("hash"), "at": ev["ts"]}
            st["gates"][ESCALATION_GATE] = {"status": "requested", "packet_hash": d.get("hash")}
        elif e == "action.requested":
            st["pending_actions"].append({**{k: v for k, v in d.items() if k != "action"}, "action": d["action"], "at": ev["ts"], "seq": ev["seq"]})
        elif e == "action.executed":
            st["pending_actions"] = [a for a in st["pending_actions"] if a["action"] != d["action"]]
        elif e == "stage.cost":
            t, c, s = event_tokens(d), st["cost"], d.get("stage", "?")
            c["unmetered"] += t is None
            c["tokens"] += sum(t.values()) if t else 0
            c["budget_tokens"] += budget_tokens(t)
            c["by_stage"][s] = c["by_stage"].get(s, 0) + (sum(t.values()) if t else 0)
            c["budget_by_stage"][s] = c["budget_by_stage"].get(s, 0) + budget_tokens(t)
        elif e == "item.completed":
            st["completed"] = True
        elif e == "engine.upgraded":
            st["engine_version"] = d.get("to")
    if st["size"] is None:
        st["size"] = size_override(repo, item) or st["size"]
    return st


def size_override(repo: Repo, item: str) -> str | None:
    """Size from the plan: the owner override wins over the computed size."""
    md = repo.artifact(item, "30-plan.md")
    computed = None
    for r in rows(table_under(md, "Size")):
        label, value = col(r, "input").lower(), col(r, "value").strip().upper()
        if value not in ("S", "M", "L"):
            continue
        if label.startswith("owner override"):
            return value
        if label.startswith("computed size"):
            computed = value
    return computed


def packet_hash(path: Path) -> str:
    """Hash of the packet with its own hash line excluded, so writing the hash does not change it."""
    text = path.read_text(encoding="utf-8")
    body = re.sub(r"\*\*Packet hash:\*\*.*\n?", "", text)
    body = body.replace("{{sha256}}", "")
    return sha256_text(body)


def gate_request(repo: Repo, item: str, gate: str, packet: Path, render: bool = True, run: bool = True) -> dict:
    """Stamp the packet and append gate.requested. The Evidence block is re-rendered by the engine first (unless
    render=False), so the numbers the owner decides on are the state at the moment of the request; the packet
    hash then covers them."""
    if not packet.exists():
        raise UserError(f"packet not found: {packet}")
    st = derive(repo, item)
    if st.get("kind") in KINDS:
        spec = repo.engine.profile(st["kind"]).get("gates", {}).get(gate) or {}
        facts = conditions(repo, item)
        missing = [f for f in spec.get("requires", []) if not facts.get(f)]
        if missing:
            raise UserError(f"gate {gate} cannot be requested: {', '.join(missing)} not satisfied (fix the cause; the gate's requires are not negotiable)")
    text = packet.read_text(encoding="utf-8")
    ev = None
    if render and gate in EVIDENCE_GATES and item != "baseline":
        ev = evidence(repo, item, gate, run=run)
        text = evidence_into_packet(text, evidence_markdown(ev))
        packet.write_text(text, encoding="utf-8")
    h = packet_hash(packet)
    if "{{sha256}}" in text:
        text = text.replace("{{sha256}}", h)
    elif "**Packet hash:**" in text:
        text = re.sub(r"\*\*Packet hash:\*\* `?[0-9a-f]*`?", f"**Packet hash:** `{h}`", text)
    else:
        text = text.rstrip("\n") + f"\n\n**Packet hash:** `{h}`\n"
    packet.write_text(text, encoding="utf-8")
    return ledger_append(repo, item, "gate.requested", {"gate": gate, "packet": norm(packet, repo.root), "packet_hash": h,
                                                        "evidence_hash": ev["hash"] if ev else evidence_hash_in(text) or None})


def gate_decide(repo: Repo, item: str, gate: str, decision: str, note: str, surface: str, ref: str) -> dict:
    if decision not in ("approve", "approve-with-changes", "reject"):
        raise UserError("decision must be approve, approve-with-changes or reject")
    if (decision != "approve" or gate == ESCALATION_GATE) and not note.strip():
        raise UserError("note required for reject, approve-with-changes and every escalation decision"
                        if gate == ESCALATION_GATE else "note required for reject and approve-with-changes")
    st = derive(repo, item) if item != "baseline" else {"pending_gate": None}
    pending = st.get("pending_gate")
    if item != "baseline":
        if not pending or pending["gate"] != gate:
            raise UserError(f"no pending gate '{gate}' on {item}" + (f" (pending: {pending['gate']})" if pending else ""))
        packet = repo.item_dir(item) / ("ESCALATION.md" if gate == ESCALATION_GATE else f"gates/GATE-{gate}.md")
        if not packet.exists() or packet_hash(packet) != pending["packet_hash"]:
            raise UserError("packet hash mismatch: the packet changed after it was requested; re-request the gate")
        h = pending["packet_hash"]
    else:
        h = ""
    actor = "owner" if surface in ("terminal", "github") else surface
    data = {"gate": gate, "decision": decision, "note": note, "surface": surface, "ref": ref, "packet_hash": h}
    ev = ledger_append(repo, item, "gate.decided", data, actor=actor, privileged=True)
    if gate == "baseline" and item != "baseline":
        # doctor reads the baseline's own ledger; the item's ledger keeps the packet-bound copy
        ledger_append(repo, "baseline", "gate.decided", {**data, "item": item}, actor=actor, privileged=True)
    return ev


# ----------------------------------------------------------------------------- memory adapter
# The optional episodic memory (the agent-memory server, design: Memory). The engine records it at stage boundaries
# itself, from the artifacts, so nothing depends on the lead remembering to: a checkpoint at every stage entry and exit,
# verify failures and open blocking review findings as feedback (resolved when they pass or close), and a rollback to
# the stage's entry when a gate rejection or a budget cut re-runs it. It never writes a ledger event and never fails
# the command that triggered it: with the server absent, off, or broken, every ledger event is identical.
MEMORY_MIN_VERSION = "0.3.0"
MEMORY_AGENT = "concordia"


def _version_tuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3]) or (0,)


def memory_command() -> list[str] | None:
    """The agent-memory CLI: CONCORDIA_MEMORY_CMD (tests, non-PATH installs), else `agent-memory` on PATH."""
    if os.environ.get("CONCORDIA_MEMORY_CMD"):
        return shlex.split(os.environ["CONCORDIA_MEMORY_CMD"])
    exe = shutil.which("agent-memory")
    return [exe] if exe else None


def memory_probe(repo: Repo) -> dict:
    """What doctor reports: is the server configured for Claude Code, is the CLI new enough, may the adapter run."""
    cfg = repo.engine.config.get("memory") or {}
    configured = os.environ.get("CONCORDIA_MEMORY_SERVER") == "1"    # "1" forces present, "0" absent (tests, CI images)
    claude_json = Path.home() / ".claude.json"
    if not configured and os.environ.get("CONCORDIA_MEMORY_SERVER") != "0" and claude_json.exists():
        configured = "agent-memory" in claude_json.read_text(encoding="utf-8", errors="ignore")
    out = {"configured": configured, "version": None, "adapter": False}
    if cfg.get("adapter", "auto") == "off":
        out["detail"] = "adapter off in engine.yaml"
        return out
    if not configured:
        out["detail"] = "absent; adapter off"
        return out
    cmd = memory_command()
    if cmd:
        cp = sh([*cmd, "version"], cwd=repo.root, timeout=15)
        out["version"] = cp.stdout.strip() if cp.returncode == 0 else None
    need = cfg.get("min_cli_version", MEMORY_MIN_VERSION)
    if not out["version"] or _version_tuple(out["version"]) < _version_tuple(need):
        out["detail"] = (f"server configured, but the agent-memory CLI is {out['version'] or 'not on PATH'}; "
                         f"the adapter needs {need} or later and stays off")
        return out
    missing = [p.get("root") for p in repo.capabilities.get("packages") or []
               if isinstance(p, dict) and p.get("root") and not (repo.root / p["root"] / ".agent-memory").is_file()]
    if missing:
        out["detail"] = ("adapter off until each package has a committed .agent-memory marker (memories are keyed per "
                         "package): missing in " + ", ".join(missing))
        return out
    out["adapter"] = True
    out["detail"] = f"present (agent-memory {out['version']}); adapter on"
    return out


def memory_settings_problems(repo: Repo) -> list[str]:
    """The repository settings the memory server needs before it may run here: judging roles start cold (no briefing),
    and memory rollback is the engine's alone."""
    cfg = repo.engine.config.get("memory") or {}
    settings = read_json(repo.root / ".claude" / "settings.json", {}) or {}
    skip = {r.strip() for r in str((settings.get("env") or {}).get("AGENT_MEMORY_BRIEFING_SKIP", "")).split(",")}
    problems = [f"AGENT_MEMORY_BRIEFING_SKIP lacks concordia:{r}" for r in cfg.get("briefing_skip_roles") or []
                if f"concordia:{r}" not in skip]
    if "mcp__memory__rollback" not in set((settings.get("permissions") or {}).get("deny") or []):
        problems.append("deny rule mcp__memory__rollback missing")
    return problems


def memory_settings_env(engine: Engine, existing: dict) -> dict:
    """The env block init merges into .claude/settings.json, from engine.yaml: required skips are added to whatever the
    repository already lists; a budget the repository set is kept."""
    cfg = engine.config.get("memory") or {}
    env = dict(existing or {})
    skip = [r.strip() for r in str(env.get("AGENT_MEMORY_BRIEFING_SKIP", "")).split(",") if r.strip()]
    for r in cfg.get("briefing_skip_roles") or []:
        if f"concordia:{r}" not in skip:
            skip.append(f"concordia:{r}")
    if skip:
        env["AGENT_MEMORY_BRIEFING_SKIP"] = ",".join(skip)
    tokens = cfg.get("briefing_tokens") or {}
    if tokens and "AGENT_MEMORY_BRIEFING_TOKENS" not in env:
        env["AGENT_MEMORY_BRIEFING_TOKENS"] = ",".join(f"{r if r == '*' else 'concordia:' + r}={n}" for r, n in tokens.items())
    if cfg.get("item_file") and "AGENT_MEMORY_ITEM_FILE" not in env:
        env["AGENT_MEMORY_ITEM_FILE"] = cfg["item_file"]
    return env


def memory_enabled(repo: Repo) -> bool:
    cfg = repo.engine.config.get("memory") or {}
    if cfg.get("adapter", "auto") == "off" or os.environ.get("CONCORDIA_CI") == "1":
        return False
    return bool((read_json(repo.docs / "readiness.json", {}) or {}).get("memory_server")) and bool(memory_command())


def _detail(md: str, rid: str, limit: int = 1200) -> str:
    """The text under a heading that is exactly `rid` (e.g. `### AC-2` in Failures in detail)."""
    lines = strip_comments(md).splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if m and m.group(2).strip() == rid:
            out = []
            for nxt in lines[i + 1:]:
                h = re.match(r"^(#{1,6})\s+", nxt)
                if h and len(h.group(1)) <= len(m.group(1)):
                    break
                out.append(nxt)
            return " ".join(" ".join(out).split())[:limit]
    return ""


def _feedback_ops(repo: Repo, item: str, stage: str) -> list[dict]:
    cfg = repo.engine.config.get("memory") or {}
    ops: list[dict] = []
    rel = norm(repo.item_dir(item), repo.root)
    if stage == "verify":
        md = repo.artifact(item, "50-verify.md")
        for r in rows(table_under(md, "Criteria")):
            rid, verdict = col(r, "id"), _word(col(r, "verdict"))
            if not ID_RE.fullmatch(rid or ""):
                continue
            if verdict.startswith("pass"):
                ops.append({"op": "resolve", "agent": MEMORY_AGENT, "tags": [rid.lower()], "item": item,
                            "note": f"{rid} passed verification ({rel}/50-verify.md)."})
                continue
            parts = [f"{rid} {verdict or 'blocked'} at verification.", f"Steps: {col(r, 'steps and inputs', 'steps')}.",
                     f"Observed: {col(r, 'observed')}.", f"Environment: {col(r, 'environment')}."]
            if d := _detail(md, rid):
                parts.append(f"Detail: {d}")
            parts.append(f"Source: {rel}/50-verify.md.")
            ops.append({"op": "remember", "kind": "feedback", "agent": f"{MEMORY_AGENT}:verifier", "item": item,
                        "key": f"{item}:verify:{rid}", "tags": [rid.lower(), "verify"], "content": " ".join(parts)})
    elif stage == "review":
        severities = {s.lower() for s in cfg.get("feedback_severities") or ["blocker", "major"]}
        md = repo.artifact(item, "60-review.md")
        for t in tables(md):
            for r in rows(t):
                rid = col(r, "id")
                if not re.fullmatch(r"F-\d+", rid or ""):
                    continue
                sev, status = _word(col(r, "severity")), _word(col(r, "status"))
                if status not in ("", "open", "regressed"):
                    ops.append({"op": "resolve", "agent": MEMORY_AGENT, "tags": [rid.lower()], "item": item,
                                "note": f"{rid} {status} in review ({rel}/60-review.md)."})
                elif sev in severities:
                    fix = col(r, "smallest fix")
                    content = (f"{rid} ({sev}, {status or 'open'}) at {col(r, 'file:line') or 'n/a'}: "
                               f"{col(r, 'problem', 'exploit sketch', 'category / cwe')}. "
                               + (f"Why it matters: {col(r, 'why it matters')}. " if col(r, 'why it matters') else "")
                               + (f"Smallest fix: {fix}. " if fix else "") + f"Source: {rel}/60-review.md.")
                    ops.append({"op": "remember", "kind": "feedback", "agent": f"{MEMORY_AGENT}:review", "item": item,
                                "key": f"{item}:review:{rid}", "tags": [rid.lower(), "review", sev], "content": content})
    return ops


def memory_ops(repo: Repo, item: str, ev: dict) -> list[dict]:
    """The operations one ledger event implies. Pure: reads the event, the ledger and the artifacts."""
    cfg = repo.engine.config.get("memory") or {}
    e, d = ev.get("event"), ev.get("data") or {}
    stage = d.get("stage")
    if e not in ("stage.entered", "stage.exited") or stage not in STAGES:
        return []
    ops: list[dict] = []
    if e == "stage.entered":
        # Re-running a stage because the owner rejected its gate, or going back to frame to cut scope after the budget
        # gate, rolls its memories back to the previous entry. Ordinary verify/review loops fix forward instead.
        when = set(cfg.get("rollback_only_on") or [])
        events = [x for x in ledger_read(repo, item) if x.get("seq", 0) < ev.get("seq", 0)]
        prev = [i for i, x in enumerate(events) if x["event"] == "stage.entered" and (x.get("data") or {}).get("stage") == stage]
        if prev:
            decided = [x["data"] for x in events[prev[-1]:] if x["event"] == "gate.decided" and x["data"].get("gate") != ESCALATION_GATE]
            if (("gate_reject" in when and any(x.get("decision") == "reject" for x in decided))
                    or ("budget_cut_scope" in when and stage == "frame" and any(x.get("gate") == "budget" for x in decided))):
                ops.append({"op": "rollback", "agent": MEMORY_AGENT, "to_checkpoint": f"{item}:{stage}:enter",
                            "missing_ok": True, "keep_feedback": True})
        if cfg.get("checkpoint_on_stage_exit", True):
            ops.append({"op": "checkpoint", "agent": MEMORY_AGENT, "item": item, "label": f"{item}:{stage}:enter"})
        return ops
    if stage in (cfg.get("feedback_from") or []):
        ops += _feedback_ops(repo, item, stage)
    if cfg.get("checkpoint_on_stage_exit", True):
        ops.append({"op": "checkpoint", "agent": MEMORY_AGENT, "item": item, "label": f"{item}:{stage}:exit"})
    return ops


def memory_sync(repo: Repo, item: str, ev: dict) -> None:
    """Apply memory_ops through `agent-memory apply`. Never raises: memory is optional, so a failure is reported on
    stderr and the command that appended the event still succeeds."""
    try:
        if not memory_enabled(repo):
            return
        ops = memory_ops(repo, item, ev)
        if not ops:
            return
        cmd = memory_command() or []
        cp = subprocess.run([*cmd, "apply", "--cwd", str(repo.root)], input=json.dumps({"ops": ops}),
                            capture_output=True, text=True, timeout=60)
        if cp.returncode != 0:
            failed = []
            try:
                failed = [f"{r.get('op')}: {r.get('error')}" for r in json.loads(cp.stdout)["results"] if not r.get("ok")]
            except (ValueError, KeyError, TypeError):
                pass
            sys.stderr.write("concordia: memory adapter: " + ("; ".join(failed) or (cp.stderr.strip() or f"exit {cp.returncode}")[:300]) + "\n")
    except Exception as e:  # noqa: BLE001 - optional component; degrade loudly, never block the ledger
        sys.stderr.write(f"concordia: memory adapter: {type(e).__name__}: {e}\n")


# ----------------------------------------------------------------------------- artifacts
def capabilities_check(repo: Repo, path: Path) -> list[str]:
    """The capability contract: parses, names every command, and its module map mirrors architecture.md."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        return [f"capabilities.yaml does not parse: {e}"]
    problems = []
    if not isinstance(data, dict) or data.get("version") != 1:
        problems.append("capabilities.yaml needs `version: 1`")
    cmds = data.get("commands") if isinstance(data, dict) else None
    if not isinstance(cmds, dict) or not cmds:
        return problems + ["capabilities.yaml needs a `commands:` map"]
    for name in ("test", "lint", "fmt", "audit", "build", "smoke"):
        spec = cmds.get(name)
        if not spec or not (spec.get("cmd") if isinstance(spec, dict) else spec):
            problems.append(f"command `{name}` missing or without cmd")
    mods = data.get("modules") or []
    names = {m.get("name") for m in mods if isinstance(m, dict)}
    for m in mods:
        if not isinstance(m, dict) or not m.get("name") or not m.get("paths"):
            problems.append(f"module entry without name or paths: {m}")
    arch = repo.baseline / "architecture.md"
    if arch.exists():
        mapped = {col(r, "module") for r in rows(table_under(arch.read_text(encoding="utf-8"), "Module map")) if col(r, "module")}
        if mapped and mapped != names:
            problems.append(f"module map differs from architecture.md: only in architecture {sorted(mapped - names)}, only in capabilities {sorted(names - mapped)}")
    return problems


def artifact_check(repo: Repo, path: Path, item: str | None = None) -> list[str]:
    """Headings and tables of the template are the schema; ids must resolve upstream."""
    if not path.exists():
        return [f"missing artifact {path}"]
    if path.suffix in (".yaml", ".yml"):
        return capabilities_check(repo, path)
    md = path.read_text(encoding="utf-8")
    marker = template_marker(md)
    kind = marker.get("kind")
    if not kind:
        return ["no concordia template marker on line 1"]
    problems = []
    tpl = None
    for cand in repo.engine.root.glob(f"templates/**/*.md"):
        if template_marker(cand.read_text(encoding="utf-8")).get("kind") == kind:
            tpl = cand.read_text(encoding="utf-8")
            break
    if tpl is None:
        return [f"unknown template kind {kind}"]
    have = {h for _, h in headings(md)}
    for lvl, h in headings(tpl):
        if lvl == 2 and h not in have and not h.startswith("{{"):
            problems.append(f"missing section '## {h}'")
    for lvl, h in headings(tpl):
        if lvl <= 3 and tables(section(tpl, h)) and h in have and not tables(section(md, h)):
            problems.append(f"section '{h}' must contain its table")
    # pending placeholders
    if re.search(r"\{\{(?!sha256)[a-zA-Z_|]+\}\}", strip_comments(md)):
        problems.append("unfilled {{placeholder}} remains")
    # upstream id resolution
    if item:
        upstream = set()
        order = ["10-frame.md", "20-design.md", "30-plan.md", "40-build.md", "50-verify.md", "60-review.md"]
        if path.name in order:
            for name in order[: order.index(path.name)]:
                upstream |= defined_ids(repo.artifact(item, name))
            own = defined_ids(md)
            for ref in set(ids_in(md, {"AC", "INV", "D", "T", "Q", "C"})):
                if ref not in upstream and ref not in own:
                    problems.append(f"{ref} is referenced but defined nowhere upstream")
    # kind-specific rules
    if kind.startswith("frame"):
        acs = [r for r in rows(table_under(md, "Acceptance criteria")) if col(r, "id")]
        if kind in ("frame-feature", "frame-bugfix", "frame-chore") and not acs:
            problems.append("at least one acceptance criterion required")
        for r in acs:
            if not (col(r, "given") and col(r, "when") and col(r, "then")):
                problems.append(f"{col(r, 'id')}: Given/When/Then must all be filled")
        if kind == "frame-refactor" and not [r for r in rows(table_under(md, "Invariants")) if col(r, "id")]:
            problems.append("a refactor needs at least one invariant")
        if kind == "frame-spike":
            for r in rows(table_under(md, "Decision criteria")):
                if col(r, "id") and not col(r, "disqualifying"):
                    problems.append(f"{col(r, 'id')}: disqualifying result required")
    if kind == "plan":
        plan_rows = [r for r in rows(table_under(md, "Tasks")) if col(r, "id")]
        if not plan_rows:
            problems.append("plan has no tasks")
        for r in plan_rows:
            if not col(r, "acceptance test"):
                problems.append(f"{col(r, 'id')}: acceptance test required")
            if not col(r, "satisfies"):
                problems.append(f"{col(r, 'id')}: must name what it satisfies")
        sets = {}
        for r in rows(table_under(md, "Tracks")):
            if col(r, "track"):
                sets[col(r, "track")] = [g.strip("` ") for g in col(r, "file set").split(",") if g.strip()]
        for a in sets:
            for b in sets:
                if a < b and set(sets[a]) & set(sets[b]):
                    problems.append(f"tracks {a} and {b} share file-set entries")
        # no agent can write a protected path (path-guard), so a plan that schedules one schedules a guaranteed deviation
        prot = repo.protected_paths
        for r in plan_rows:
            hits = [f for f in (x.strip("` ") for x in col(r, "files").split(",")) if f and match_any(f, prot)]
            if hits:
                problems.append(f"{col(r, 'id')}: lists protected path(s) {', '.join(hits)}; no agent can write them. "
                                "Put the change in a task's evidence as a diff for the owner, and say so in Order of work")
        for t, globs in sets.items():
            hits = [g for g in globs if match_any(g, prot)]
            if hits:
                problems.append(f"track {t}: file set includes protected path(s) {', '.join(hits)}")
    if kind == "verify":
        if not re.search(r"^VERDICT:\s*(pass|fail)", md, re.M):
            problems.append("verify needs a VERDICT line")
        for r in rows(table_under(md, "Criteria")):
            if col(r, "id") and col(r, "verdict").lower() not in ("pass", "fail", "blocked"):
                problems.append(f"{col(r, 'id')}: verdict must be pass, fail or blocked")
    if kind == "review" and not re.search(r"^VERDICT:\s*(approve|changes-required)", md, re.M):
        problems.append("review needs at least one VERDICT line")
    return problems


# ----------------------------------------------------------------------------- conditions
def _yes(v: str) -> bool:
    return v.strip().lower().startswith(("yes", "true", "y"))


def conditions(repo: Repo, item: str) -> dict[str, bool]:
    frame, design, plan = (repo.artifact(item, n) for n in ("10-frame.md", "20-design.md", "30-plan.md"))
    st = derive(repo, item)
    caps = repo.capabilities
    flagged = {m["name"] for m in repo.flagged_modules}
    modules: set[str] = set()
    for r in rows(table_under(design, "Modules touched")):
        if col(r, "module"):
            modules.add(col(r, "module"))
    for r in rows(table_under(frame, "Suspected modules")):
        if col(r, "module"):
            modules.add(col(r, "module"))
    touches_flagged = bool(modules & flagged)
    data_change = any(col(r, "store") for r in rows(table_under(design, "Data changes")))
    contract_change = any(col(r, "contract") and col(r, "change") and col(r, "change").lower() not in ("none", "") for r in rows(table_under(design, "Contracts")))
    for r in rows(table_under(frame, "Size inputs")):
        key, val = col(r, "input").lower(), col(r, "value")
        if "flagged" in key and _yes(val):
            touches_flagged = True
        if ("data" in key or "schema" in key) and _yes(val):
            data_change = True
        if "contract" in key and _yes(val):
            contract_change = True
        if "modules" in key:
            modules |= {m.strip() for m in val.split(",") if m.strip() and m.strip().lower() not in ("none", "")}
    crosses = len(modules) > 1
    severity_s1 = any(col(r, "level").upper().startswith("S1") for r in rows(table_under(frame, "Severity")))
    size = st.get("size") or "M"
    verify = repo.artifact(item, "50-verify.md")
    review = repo.artifact(item, "60-review.md")
    open_blocking = False
    for t in tables(review):
        for r in rows(t):
            if col(r, "severity").lower() in ("blocker", "major") and col(r, "status").lower() in ("open", "regressed", ""):
                open_blocking = True
    verdicts = re.findall(r"^VERDICT:\s*([a-z-]+)", review, re.M)
    review_clean = bool(verdicts) and all(v == "approve" for v in verdicts) and not open_blocking
    readiness = read_json(repo.docs / "readiness.json", {}) or {}
    tree = code_tree(repo)  # the committed code and harness, without docs/concordia
    return {
        "always": True, "engine": False,
        "touches_flagged": touches_flagged, "crosses_modules": crosses, "data_change": data_change,
        "contract_change": contract_change, "severity_s1": severity_s1,
        "size_S": size == "S", "size_M": size == "M", "size_L": size == "L",
        "tracks_gt_1": len([r for r in rows(table_under(plan, "Tracks")) if col(r, "track")]) > 1,
        "proposals_exist": any((repo.docs / "proposals").glob(f"*{item}*")) if (repo.docs / "proposals").exists() else False,
        "production_defined": bool((caps.get("environments") or {}).get("production", {}).get("url")),
        "staging_defined": bool((caps.get("environments") or {}).get("staging", {}).get("url")),
        "memory_server": bool(readiness.get("memory_server")),
        "doctor_green": readiness.get("verdict") == "green" and (not tree or readiness.get("tree") == tree),
        # the entry kinds: everything green except the baseline gate they are about to request
        "harness_green": bool(readiness) and (not tree or readiness.get("tree") == tree)
                         and all(c["result"] != "red" or c["check"].startswith("Baseline gate") for c in readiness.get("checks", [])),
        "verify_pass": bool(re.search(r"^VERDICT:\s*pass", verify, re.M)),
        "review_clean": review_clean,
        "staging_smoke_pass": bool(re.search(r"smoke[^\n]*pass", repo.artifact(item, "70-release.md"), re.I)) or bool(re.search(r"staging[^\n]*smoke[^\n]*pass", verify, re.I)),
    }


def evaluate(expr: Any, facts: dict[str, bool]) -> bool:
    if expr is None:
        return True
    if isinstance(expr, str):
        if expr == "always":
            return True
        if expr == "engine":
            return False
        if expr not in facts:
            raise UserError(f"unknown condition '{expr}'")
        return facts[expr]
    if isinstance(expr, dict):
        if "any" in expr:
            return any(evaluate(e, facts) for e in expr["any"])
        if "all" in expr:
            return all(evaluate(e, facts) for e in expr["all"])
        if "not" in expr:
            return not evaluate(expr["not"], facts)
    raise UserError(f"bad condition expression: {expr!r}")


def active_stages(profile: dict, facts: dict[str, bool]) -> list[dict]:
    return [s for s in profile["stages"] if evaluate(s.get("when"), facts)]


def next_stage(profile: dict, facts: dict[str, bool], current: str | None) -> dict | None:
    st = active_stages(profile, facts)
    if current is None:
        return st[0] if st else None
    names = [s["name"] for s in st]
    if current not in names:
        return None
    i = names.index(current)
    return st[i + 1] if i + 1 < len(st) else None


def stage_by_name(profile: dict, name: str) -> dict | None:
    return next((s for s in profile["stages"] if s["name"] == name), None)


def size_overrides(profile: dict, facts: dict[str, bool]) -> dict:
    """The size override block active for the item's size (S/M/L), or {}."""
    ov = (profile.get("size") or {}).get("overrides") or {}
    for size in ("S", "M", "L"):
        if facts.get(f"size_{size}") and size in ov:
            return ov[size] or {}
    return {}


def merge_group(profile: dict, facts: dict[str, bool], gate: str) -> list[str] | None:
    for group in size_overrides(profile, facts).get("merge_gates", []):
        if gate in group:
            return list(group)
    return None


def gate_before(profile: dict, facts: dict[str, bool], stage_name: str) -> str | None:
    """The gate that must be decided before `stage_name` may start: the previous active stage's gate, if any.

    With a size override that merges gates (S: design+plan), the group halts once, after its last stage, under the
    name of the group's first gate; the lead records one packet and two gate.decided events.
    """
    st = active_stages(profile, facts)
    names = [s["name"] for s in st]
    if stage_name not in names or names.index(stage_name) == 0:
        return None
    prev = st[names.index(stage_name) - 1]
    g = prev.get("gate")
    if not g or not evaluate(profile["gates"].get(g, {}).get("when"), facts):
        return None
    group = merge_group(profile, facts, g)
    if group:
        return group[0] if g == group[-1] else None
    return g


def allowed_roles(profile: dict, facts: dict[str, bool], stage: dict) -> set[str]:
    roles = stage_roles(stage)
    for r in (size_overrides(profile, facts).get("stage_review") or {}).get(stage["name"], []):
        roles.add(r)
    return roles


# ----------------------------------------------------------------------------- trace matrix
def trace_matrix(repo: Repo, item: str) -> dict:
    frame = repo.artifact(item, "10-frame.md")
    design = repo.artifact(item, "20-design.md")
    plan = repo.artifact(item, "30-plan.md")
    verify = repo.artifact(item, "50-verify.md")
    review = repo.artifact(item, "60-review.md")
    crit = [col(r, "id") for r in rows(table_under(frame, "Acceptance criteria")) if col(r, "id")]
    crit += [col(r, "id") for r in rows(table_under(frame, "Invariants")) if col(r, "id")]
    crit += [col(r, "id") for r in rows(table_under(frame, "Decision criteria")) if col(r, "id")]
    d_by_c: dict[str, list[str]] = {c: [] for c in crit}
    for r in rows(table_under(design, "Design elements")):
        for c in ids_in(col(r, "satisfies")):
            d_by_c.setdefault(c, []).append(col(r, "id"))
    t_by_c: dict[str, list[str]] = {c: [] for c in crit}
    t_test: dict[str, str] = {}
    for r in rows(table_under(plan, "Tasks")):
        tid = col(r, "id")
        t_test[tid] = col(r, "acceptance test")
        for c in ids_in(col(r, "satisfies"), {"AC", "INV", "C"}):
            t_by_c.setdefault(c, []).append(tid)
    patterns = [re.compile(p) for p in repo.engine.config.get("trace", {}).get("test_id_patterns", [])]
    tests_by_c: dict[str, set[str]] = {c: set() for c in crit}
    test_paths = (repo.capabilities.get("paths") or {}).get("tests") or []
    for pat in test_paths:
        for f in glob.glob(str(repo.root / pat.rstrip("/") / "**" / "*"), recursive=True) + glob.glob(str(repo.root / pat), recursive=True):
            fp = Path(f)
            if not fp.is_file() or fp.stat().st_size > 2_000_000:
                continue
            try:
                text = fp.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for p in patterns:
                for m in p.finditer(text):
                    prefix = "AC" if "ac" in p.pattern.lower() else "INV" if "inv" in p.pattern.lower() else "C"
                    cid = f"{prefix}-{m.group(1)}"
                    if cid in tests_by_c:
                        tests_by_c[cid].add(norm(fp, repo.root))
    verdict_by_c = {col(r, "id"): col(r, "verdict") for r in rows(table_under(verify, "Criteria")) if col(r, "id")}
    f_by_c: dict[str, list[str]] = {c: [] for c in crit}
    for t in tables(review):
        for r in rows(t):
            fid = col(r, "id")
            if not fid.startswith("F-"):
                continue
            for ref in ids_in(col(r, "concerns"), {"T", "D"}):
                for c in crit:
                    if ref in t_by_c.get(c, []) or ref in d_by_c.get(c, []):
                        f_by_c[c].append(f"{fid}({col(r, 'status') or 'open'})")
    matrix, gaps = [], []
    for c in crit:
        row = {"criterion": c, "design": d_by_c.get(c, []), "tasks": t_by_c.get(c, []),
               "tests": sorted(tests_by_c.get(c, set())), "verify": verdict_by_c.get(c, ""), "findings": f_by_c.get(c, [])}
        matrix.append(row)
        if design and not row["design"]:
            gaps.append(f"{c} has no design element")
        if plan and not row["tasks"]:
            gaps.append(f"{c} has no task")
        if plan and row["tasks"] and not row["tests"] and any(t_test.get(t) for t in row["tasks"]):
            gaps.append(f"{c}: declared tests not found in test paths")
    return {"criteria": matrix, "gaps": gaps, "tasks_without_test": [t for t, v in t_test.items() if not v]}


def matrix_markdown(m: dict) -> str:
    out = ["| Criterion | Design | Tasks | Tests | Verify | Findings |", "| --- | --- | --- | --- | --- | --- |"]
    for r in m["criteria"]:
        out.append(f"| {r['criterion']} | {', '.join(r['design']) or '—'} | {', '.join(r['tasks']) or '—'} | "
                   f"{len(r['tests']) or '—'} | {r['verify'] or '—'} | {', '.join(r['findings']) or '—'} |")
    if m["gaps"]:
        out.append("")
        out.append("Gaps: " + "; ".join(m["gaps"]))
    return "\n".join(out)


# ----------------------------------------------------------------------------- cost
def price(engine: Engine, model: str, tokens: dict) -> float:
    table = engine.config.get("prices", {})
    key = next((k for k in table if k not in ("prices_as_of", "label") and k in (model or "")), None)
    if not key:
        return 0.0
    p = table[key]
    return (tokens.get("input", 0) * p.get("input_per_m", 0) + tokens.get("output", 0) * p.get("output_per_m", 0)
            + tokens.get("cache_read", 0) * p.get("cache_read_per_m", 0) + tokens.get("cache_write", 0) * p.get("cache_write_per_m", 0)) / 1e6


def cost_summary(repo: Repo, item: str) -> dict:
    by_stage: dict[str, dict] = {}
    by_loop: dict[str, int] = {}
    by_tier: dict[str, int] = {}
    total_tokens, total_budget, total_usd, unmetered = 0, 0, 0.0, 0
    for ev in ledger_read(repo, item):
        if ev["event"] != "stage.cost":
            continue
        d = ev["data"]
        t = event_tokens(d)
        if t is None:
            unmetered += 1
            continue
        n = sum(t.values())
        usd = price(repo.engine, d.get("model") or "", t)
        s = by_stage.setdefault(d.get("stage", "?"), {"tokens": 0, "budget_tokens": 0, "usd": 0.0, "attempts": set()})
        s["tokens"] += n
        s["budget_tokens"] += budget_tokens(t)
        total_budget += budget_tokens(t)
        s["usd"] += usd
        s["attempts"].add(d.get("loop", 0))
        by_loop[f"{d.get('stage')}#{d.get('loop', 0)}"] = by_loop.get(f"{d.get('stage')}#{d.get('loop', 0)}", 0) + n
        by_tier[d.get("tier", "?")] = by_tier.get(d.get("tier", "?"), 0) + n
        total_tokens += n
        total_usd += usd
    for s in by_stage.values():
        s["attempts"] = len(s["attempts"])
    return {"tokens": total_tokens, "budget_tokens": total_budget, "unmetered": unmetered, "usd": round(total_usd, 4),
            "by_stage": by_stage, "by_loop": by_loop, "by_tier": by_tier,
            "label": repo.engine.config.get("prices", {}).get("label", ""), "prices_as_of": repo.engine.config.get("prices", {}).get("prices_as_of")}


def transcript_usage(path: Path, start_line: int = 0) -> dict:
    """Sum API usage from a Claude Code JSONL transcript from `start_line` on.

    Tolerant of unknown lines; reports how many usage blocks it parsed and the line count consumed so a caller
    can meter the same transcript incrementally (the lead's main transcript grows across turns).
    """
    tokens = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}
    models: dict[str, int] = {}
    first = last = None
    parsed = 0
    if not path.exists():
        return {"tokens": None, "model": None, "wall_s": 0, "parsed": 0, "lines": 0, "reason": "transcript missing"}
    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    for line in lines[start_line:]:
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        msg = rec.get("message") if isinstance(rec.get("message"), dict) else rec
        usage = msg.get("usage") if isinstance(msg, dict) else None
        ts = rec.get("timestamp")
        if ts:
            first = first or ts
            last = ts
        if not isinstance(usage, dict):
            continue
        parsed += 1
        tokens["input"] += int(usage.get("input_tokens", 0) or 0)
        tokens["output"] += int(usage.get("output_tokens", 0) or 0)
        tokens["cache_read"] += int(usage.get("cache_read_input_tokens", 0) or 0)
        tokens["cache_write"] += int(usage.get("cache_creation_input_tokens", 0) or 0)
        m = msg.get("model") or rec.get("model") or "unknown"
        models[m] = models.get(m, 0) + 1
    wall = 0
    try:
        if first and last:
            wall = int((_dt.datetime.fromisoformat(last.replace("Z", "+00:00")) - _dt.datetime.fromisoformat(first.replace("Z", "+00:00"))).total_seconds())
    except ValueError:
        wall = 0
    if parsed == 0:
        return {"tokens": None, "model": None, "wall_s": wall, "parsed": 0, "lines": len(lines),
                "reason": "no usage blocks found; transcript format may have changed or nothing new since last metering"}
    return {"tokens": tokens, "model": max(models, key=models.get), "wall_s": wall, "parsed": parsed, "lines": len(lines)}


# ----------------------------------------------------------------------------- capabilities
def cap_run(repo: Repo, name: str, args: list[str] | None = None, env: dict | None = None, cwd: Path | None = None,
            allow_ci_only: bool | None = None, capture: bool = False) -> subprocess.CompletedProcess:
    cmds = repo.capabilities.get("commands") or {}
    spec = cmds.get(name)
    if spec is None:
        raise UserError(f"capability '{name}' is not in capabilities.yaml")
    if isinstance(spec, str):
        spec = {"cmd": spec}
    if allow_ci_only is None:
        allow_ci_only = os.environ.get("CONCORDIA_CI") == "1"
    if spec.get("ci_only") and not allow_ci_only:
        raise UserError(f"capability '{name}' is ci_only and may not run from an agent session")
    cmd = spec.get("cmd") or ""
    if not cmd.strip():
        raise UserError(f"capability '{name}' not configured")
    full_env = dict(os.environ)
    full_env.update(env or {})
    full = cmd + (" " + " ".join(args) if args else "")
    # `cwd` is the checkout to run in (a builder's worktree, or the main one); the capability's own cwd is inside it
    return subprocess.run(full, shell=True, cwd=str((cwd or repo.root) / spec.get("cwd", ".")), env=full_env,
                          capture_output=capture, text=True, timeout=int(spec.get("timeout_s", 900)))


# ----------------------------------------------------------------------------- doctor
def doctor(repo: Repo, quick: bool = False) -> dict:
    checks: list[dict] = []

    def add(name: str, ok: bool | None, detail: str = "") -> None:
        checks.append({"check": name, "result": "green" if ok else ("yellow" if ok is None else "red"), "detail": detail})

    eng = repo.engine
    lock = repo.lock
    add("Engine lock matches installed plugin", bool(lock) and lock.get("engine_version") == eng.version and lock.get("checksum") == eng.checksum(),
        f"lock {lock.get('engine_version', 'none')}/{lock.get('checksum', '')} vs installed {eng.version}/{eng.checksum()}")
    action = repo.root / ENGINE_FILES[0]
    act = action.read_text(encoding="utf-8") if action.exists() else ""
    sha = (re.search(r'ENGINE_SHA: "([0-9a-f]{40})"', act) or [None, ""])[1]
    ver = (re.search(r'ENGINE_VERSION: "([^"]+)"', act) or [None, ""])[1]
    pinned: bool | None = bool(sha) and sha != UNPINNED_ENGINE and ver == lock.get("engine_version")
    detail = (f"{ENGINE_FILES[0]} is missing: run concordia upgrade" if not act else
              "no engine commit is pinned: run concordia upgrade from a git checkout of the engine" if not sha or sha == UNPINNED_ENGINE else
              f"it installs {ver} but engine.lock pins {lock.get('engine_version')}: run concordia upgrade" if ver != lock.get("engine_version") else
              f"{ver} at {sha[:12]}")
    if pinned and (eng.root / ".git").exists():
        # CI refuses a commit whose engine.yaml names another version; say so here first, where it can be checked
        shown = git(eng.root, "show", f"{sha}:engine.yaml")
        if shown and f"engine_version: {ver}" not in shown.splitlines():
            pinned, detail = None, (f"the pinned commit {sha[:12]} is not engine {ver}, so CI will refuse it: commit and tag the "
                                    f"engine, then run concordia upgrade")
    add("CI installs the engine at a pinned commit", pinned, detail)
    ok, detail = engine_repo_variable(repo, quick)
    add("Repository variable CONCORDIA_ENGINE_REPO", ok, detail)
    by_tag = engine_installed_by_tag(repo)
    add("Workflows install the engine through the pinned action", True if not by_tag else None,
        f"{', '.join(by_tag)} still clone the engine by tag; use `uses: ./.github/actions/concordia-engine` as the engine's "
        f"repo-template does" if by_tag else "")
    settings = read_json(repo.root / ".claude" / "settings.json", {}) or {}
    deny = set((settings.get("permissions") or {}).get("deny") or [])
    ask = set((settings.get("permissions") or {}).get("ask") or [])
    missing = [r for r in REQUIRED_DENY if r not in deny] + [r for r in REQUIRED_ASK if r not in ask]
    add(".claude/settings.json carries engine deny and ask rules", not missing, "missing: " + ", ".join(missing) if missing else "")
    base = (settings.get("worktree") or {}).get("baseRef")
    add("Builders' worktrees start from the item branch", base == "head",
        "" if base == "head" else f"worktree.baseRef is {json.dumps(base) if base else 'not set'} in .claude/settings.json, so "
        "Claude Code starts a builder's worktree from the default branch, without the item's work; "
        + ("set it to \"head\"" if base else "run concordia upgrade"))
    base_files = ["charter.md", "architecture.md", "security.md", "conventions.md", "quality-bar.md", "capabilities.yaml"]
    present = [f for f in base_files if (repo.baseline / f).exists()]
    add("Baseline files present", len(present) == len(base_files), "missing: " + ", ".join(sorted(set(base_files) - set(present))) if len(present) < len(base_files) else "")
    bl = [e for e in ledger_read(repo, "baseline") if e["event"] == "gate.decided" and e["data"].get("gate") == "baseline" and e["data"].get("decision", "").startswith("approve")]
    add("Baseline gate recorded", bool(bl), bl[-1]["ts"] if bl else "no approved baseline gate in baseline/ledger.jsonl")
    caps = repo.capabilities
    cmds = caps.get("commands") or {}
    cap_ok, cap_detail = True, []
    for name, spec in cmds.items():
        if isinstance(spec, str):
            spec = {"cmd": spec}
        if spec.get("required", True) is False or spec.get("ci_only"):
            continue
        if quick:
            ok = bool(spec.get("cmd")) and "not configured" not in spec.get("cmd", "")
            cap_detail.append(f"{name}: {'configured' if ok else 'stub'}")
            cap_ok &= ok
            continue
        try:
            cp = cap_run(repo, name, capture=True, env={"FILE": "", "BASE_URL": (caps.get("environments") or {}).get("staging", {}).get("url", ""), "TEST": ""})
            ok = cp.returncode == 0
            cap_detail.append(f"{name}: exit {cp.returncode}")
        except (UserError, subprocess.TimeoutExpired) as e:
            ok, _ = False, cap_detail.append(f"{name}: {e}")
        cap_ok &= ok
    add("Capabilities (required) run and exit 0", bool(cmds) and cap_ok, "; ".join(cap_detail) or "no commands defined")
    audit = cmds.get("audit", {})
    audit_cmd = audit.get("cmd", "") if isinstance(audit, dict) else audit
    add("audit is not a no-op", bool(audit_cmd) and "not configured" not in audit_cmd and audit_cmd.strip() not in ("true", "exit 0", ":"), audit_cmd[:60])
    co = (repo.root / ".github" / "CODEOWNERS")
    co_text = co.read_text(encoding="utf-8") if co.exists() else ""
    need = [".claude/", "docs/concordia/baseline/", "docs/concordia/project.yaml", ".github/workflows/"]
    add("Protected paths covered by CODEOWNERS", all(n in co_text for n in need), "missing: " + ", ".join(n for n in need if n not in co_text) if co_text else "no CODEOWNERS")
    unfilled = [f for f in OWNER_FILES if "{{owner}}" in ((repo.root / f).read_text(encoding="utf-8") if (repo.root / f).exists() else "")]
    add("Gate approver named", not unfilled, f"replace {{{{owner}}}} with a GitHub login in {', '.join(unfilled)}" if unfilled else "")
    settings, settings_err = repo.settings()
    mode = "required" if settings_err else (settings.get("github") or {}).get("protection", "required")
    add("Project settings (docs/concordia/project.yaml)", not settings_err,
        settings_err or (f"github.protection: {mode}" if settings else "absent; defaults apply (github.protection: required)"))
    ok, detail = branch_protection(repo, quick)
    if ok is False and mode == "solo":
        ok, detail = None, f"not enforced: solo mode in docs/concordia/project.yaml (GitHub: {detail})"
    elif ok is None and mode == "solo":
        detail = f"solo mode; {detail}"
    elif ok is False:
        detail += " · working alone, or no branch protection on this plan? set github.protection: solo in docs/concordia/project.yaml"
    add("Branch protection: required check + review", ok, detail)
    ok, detail = workflow_push_scope(repo, quick)
    add("Push credentials may update workflow files", ok, detail)
    staging = (caps.get("environments") or {}).get("staging") or {}
    if staging.get("url") and not quick:
        try:
            with urllib.request.urlopen(staging["url"].rstrip("/") + staging.get("health", "/healthz"), timeout=10) as r:
                add("Staging health endpoint reachable", r.status < 400, f"HTTP {r.status}")
        except Exception as e:  # noqa: BLE001
            add("Staging health endpoint reachable", False, str(e)[:120])
    else:
        add("Staging health endpoint reachable", None, "staging not configured" if not staging.get("url") else "--quick")
    probe = memory_probe(repo)
    mem = probe["adapter"]
    add("Memory server detected (optional)", True if mem else None, probe["detail"])
    if probe["configured"]:
        # The server's hooks brief every subagent whether or not the adapter runs; judging roles must start cold.
        probs = memory_settings_problems(repo)
        add("Memory settings keep judging roles cold", not probs,
            "; ".join(probs) + " (run concordia init to merge them)" if probs else "")
    # doctor's own outputs from an earlier run are not changes: every run rewrites them
    own = {"docs/concordia/readiness.json", "docs/concordia/baseline/readiness.md"}
    status = sh(["git", "status", "--porcelain", "-uall"], cwd=repo.root).stdout
    dirty = "\n".join(line for line in status.splitlines() if line[3:] not in own)
    add("Worktree clean", not dirty, f"{len(dirty.splitlines())} changed paths: " + ", ".join(line.split(None, 1)[-1] for line in dirty.splitlines()[:3]) if dirty else "")
    hard = [c for c in checks if c["result"] == "red"]
    code_present = False
    for p in (caps.get("paths") or {}).get("source") or ["src/**"]:
        base = repo.root / p.split("*")[0].rstrip("/")
        if base.exists() and any(f.is_file() for f in base.rglob("*")):
            code_present = True
    if not repo.docs.exists():
        allowed = []
    elif not (repo.baseline / "architecture.md").exists() or not bl:
        allowed = ["discovery"] if code_present else ["inception"]
    elif hard:
        allowed = ["chore", "spike"]
    else:
        allowed = list(KINDS)
    verdict = "green" if not hard else "red"
    tree = code_tree(repo)
    result = {"ts": now(), "engine": eng.version, "tree": tree, "checks": checks, "allowed_kinds": allowed, "verdict": verdict,
              "memory_server": bool(mem)}
    write_json(repo.docs / "readiness.json", result)
    md = ["<!-- concordia: kind=readiness schema=1 generated=true -->", "# Readiness", "",
          f"**Run:** {result['ts']} · **Engine:** {eng.version} · **Tree:** `{tree[:12]}`", "",
          "| Check | Result | Detail |", "| --- | --- | --- |"]
    md += [f"| {c['check']} | {c['result']} | {c['detail']} |" for c in checks]
    md += ["", f"**Allowed kinds now:** {', '.join(allowed) or 'none, run /concordia:init'}", "", f"**Verdict:** {verdict}"]
    repo.baseline.mkdir(parents=True, exist_ok=True)
    (repo.baseline / "readiness.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return result


# ----------------------------------------------------------------------------- init / start / status / report
OWNER_FILES = (".github/CODEOWNERS", "docs/concordia/baseline/approvers")


def owner_login(repo: Repo) -> str | None:
    """The GitHub login init writes as gate approver and code owner: CONCORDIA_OWNER, else the authenticated `gh`
    user, else the owner in the origin remote's URL. None when none of them is known."""
    if os.environ.get("CONCORDIA_OWNER"):
        return os.environ["CONCORDIA_OWNER"].strip().lstrip("@") or None
    if shutil.which("gh") and os.environ.get("CONCORDIA_CI") != "1":
        cp = sh(["gh", "api", "user", "--jq", ".login"], cwd=repo.root, timeout=15)
        if cp.returncode == 0 and re.fullmatch(r"[A-Za-z0-9-]+", cp.stdout.strip()):
            return cp.stdout.strip()
    m = re.search(r"github\.com[:/]([A-Za-z0-9-]+)/", git(repo.root, "config", "--get", "remote.origin.url") or "")
    return m.group(1) if m else None


def branch_protection(repo: Repo, quick: bool = False) -> tuple[bool | None, str]:
    """Whether the default branch requires a passing check and one approving review: True, False, or None when it
    cannot be checked here. Asks GitHub through gh."""
    if quick or not shutil.which("gh"):
        return None, "gh not available or --quick; verify in GitHub settings"
    if not git(repo.root, "remote", "get-url", "origin"):
        return None, "no origin remote yet; nothing to protect until the first push"
    branch = git(repo.root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").split("/")[-1] or "main"
    cp = sh(["gh", "api", f"repos/{{owner}}/{{repo}}/branches/{branch}/protection"], cwd=repo.root)
    if cp.returncode != 0:
        return False, (cp.stderr.strip() or "not configured")[:120]
    try:
        prot = json.loads(cp.stdout)
    except json.JSONDecodeError:
        return None, "unparseable response"
    ok = bool(prot.get("required_status_checks")) and (prot.get("required_pull_request_reviews") or {}).get("required_approving_review_count", 0) >= 1
    return ok, "checks and ≥1 review" if ok else "missing required checks or reviews"


def engine_repo_variable(repo: Repo, quick: bool = False) -> tuple[bool | None, str]:
    """CI installs the engine from the repository variable CONCORDIA_ENGINE_REPO and fails closed without it. Yellow,
    not red, when it is unset: nothing local depends on it."""
    fix = "set it: gh variable set CONCORDIA_ENGINE_REPO --body <the engine's git URL>"
    if quick or not shutil.which("gh"):
        return None, f"gh not available or --quick; if CI fails at the engine install, {fix}"
    if not git(repo.root, "remote", "get-url", "origin"):
        return None, f"no origin remote yet; after the first push, {fix}"
    cp = sh(["gh", "variable", "get", "CONCORDIA_ENGINE_REPO"], cwd=repo.root)
    if cp.returncode == 0 and cp.stdout.strip():
        return True, cp.stdout.strip()[:120]
    return None, f"not set, so CI stops at the engine install; {fix}"


def workflow_push_scope(repo: Repo, quick: bool = False) -> tuple[bool | None, str]:
    """GitHub refuses a push over HTTPS that adds or changes `.github/workflows/*` when the OAuth token lacks the
    `workflow` scope, and gh does not request that scope by default. Red only while workflow changes wait to be
    pushed; SSH remotes and other credential helpers are not checked."""
    url = git(repo.root, "remote", "get-url", "origin")
    if not url:
        return True, "no origin remote yet"
    if not url.startswith("https://"):
        return True, "SSH remote: token scopes do not apply"
    if not url.startswith("https://github.com/"):
        return None, "HTTPS remote outside github.com; not checked"
    if "gh auth git-credential" not in git(repo.root, "config", "--get-urlmatch", "credential.helper", "https://github.com"):
        return None, "HTTPS remote without gh as credential helper; its token needs the workflow scope"
    if quick or not shutil.which("gh"):
        return None, "gh not available or --quick"
    cp = sh(["gh", "auth", "status", "--hostname", "github.com"], cwd=repo.root, timeout=30)
    scopes = re.search(r"Token scopes:\s*(.*)", cp.stdout + cp.stderr)
    if not scopes:
        return None, "token scopes unknown (fine-grained token, or gh is not logged in)"
    if "'workflow'" in scopes.group(1):
        return True, "gh token has the workflow scope"
    remote = git(repo.root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD") or next(
        (f"origin/{b}" for b in DEFAULT_BRANCHES if git(repo.root, "rev-parse", "--verify", "-q", f"refs/remotes/origin/{b}")), "")
    if remote:
        pending = sh(["git", "diff", "--quiet", remote, "HEAD", "--", ".github/workflows"], cwd=repo.root).returncode != 0
    else:
        pending = bool(git(repo.root, "ls-files", ".github/workflows"))
    fix = "run `gh auth refresh -h github.com -s workflow`"
    if pending:
        return False, f"gh token lacks the workflow scope and workflow files are not on GitHub yet, so the push will be refused: {fix}"
    return None, f"gh token lacks the workflow scope; a later engine upgrade that changes workflows will need it: {fix}"


def engine_file(engine: Engine, rel: str) -> str:
    """An engine file as this engine writes it: the template, with the engine's commit and version filled in."""
    text = (engine.root / "repo-template" / rel).read_text(encoding="utf-8")
    return text.replace("{{engine_sha}}", engine.commit() or UNPINNED_ENGINE).replace("{{engine_version}}", engine.version)


def engine_files_plan(repo: Repo) -> dict:
    """What upgrade does to each engine file: write (absent), rewrite (unchanged since an engine wrote it), keep (you
    changed it; reported, never overwritten) or same."""
    recorded = (repo.lock.get("files") or {}) if isinstance(repo.lock.get("files"), dict) else {}
    plan: dict[str, list[str]] = {"write": [], "rewrite": [], "keep": [], "same": []}
    for rel in ENGINE_FILES:
        p = repo.root / rel
        if not p.exists():
            plan["write"].append(rel)
            continue
        cur = p.read_text(encoding="utf-8")
        if cur == engine_file(repo.engine, rel):
            plan["same"].append(rel)
        elif sha256_text(cur) == recorded.get(rel) or sha256_text(cur) in EARLIER_ENGINE_FILES.get(rel, set()):
            plan["rewrite"].append(rel)
        else:
            plan["keep"].append(rel)
    return plan


def engine_lock(repo: Repo) -> dict:
    """engine.lock for the installed engine: its version, checksum and commit, and the hash of each engine file that
    holds what this engine writes, so a later upgrade knows it may replace it."""
    files = {rel: sha256_text(engine_file(repo.engine, rel)) for rel in ENGINE_FILES
             if (repo.root / rel).exists() and (repo.root / rel).read_text(encoding="utf-8") == engine_file(repo.engine, rel)}
    return {"engine_version": repo.engine.version, "checksum": repo.engine.checksum(),
            "engine_commit": repo.engine.commit(), "files": files, "pinned_at": now()}


def engine_installed_by_tag(repo: Repo) -> list[str]:
    """Workflows that still clone the engine by its version tag (engines before 0.1.9), unpinned by commit."""
    wf = repo.root / ".github" / "workflows"
    return sorted(norm(p, repo.root) for p in (sorted(wf.glob("*.yml")) + sorted(wf.glob("*.yaml")) if wf.exists() else [])
                  if re.search(r"git clone[^\n]*concordia-engine", p.read_text(encoding="utf-8", errors="ignore")))


def merge_settings(repo: Repo, dry_run: bool = False) -> list[str]:
    """Merge the engine's repository settings into .claude/settings.json: the rules, env and hooks it lacks, and the
    worktree base when none is set. Nothing already there is removed or changed. Returns what is (or would be) added."""
    dst = repo.root / ".claude" / "settings.json"
    existing = read_json(dst, {}) or {}
    before = json.dumps(existing, sort_keys=True)
    frag = read_json(repo.engine.root / "repo-template" / ".claude" / "settings.json", {}) or {}
    added: list[str] = []
    perms = existing.setdefault("permissions", {})
    for key in ("deny", "ask", "allow"):
        have = perms.get(key) or []
        for rule in (frag.get("permissions") or {}).get(key) or []:
            if rule not in have:
                have.append(rule)
                added.append(rule)
        perms[key] = have
    env = memory_settings_env(repo.engine, {**(frag.get("env") or {}), **(existing.get("env") or {})})
    if env:
        added += [f"env.{k}" for k, v in env.items() if (existing.get("env") or {}).get(k) != v]
        existing["env"] = env
    hooks = existing.setdefault("hooks", {})
    for ev, entries in (frag.get("hooks") or {}).items():
        hooks.setdefault(ev, [])
        for e in entries:
            if e not in hooks[ev]:
                hooks[ev].append(e)
                added.append(f"hooks.{ev}")
    # builders' worktrees branch from the item branch (Claude Code's default is the remote's default branch); an
    # owner's own value is kept, and doctor reports it
    for key, value in (frag.get("worktree") or {}).items():
        wt = existing.setdefault("worktree", {})
        if key not in wt:
            wt[key] = value
            added.append(f"worktree.{key}")
    if not dry_run and (json.dumps(existing, sort_keys=True) != before or not dst.exists()):
        write_json(dst, existing)
    return added


def cmd_upgrade(repo: Repo, dry_run: bool) -> dict:
    lock = repo.lock
    plan = engine_files_plan(repo)
    diff = {"from": lock.get("engine_version"), "to": repo.engine.version, "checksum_changed": lock.get("checksum") != repo.engine.checksum(),
            # an open escalation does not block: its packet is ESCALATION.md, which no upgrade changes, and an engine
            # defect is answered by upgrading first
            "pending_gates": [i for i in repo.items() if (derive(repo, i).get("pending_gate") or {}).get("gate") not in (None, ESCALATION_GATE)],
            "engine_commit": repo.engine.commit(), "engine_files": {k: v for k, v in plan.items() if v and k != "same"},
            "settings": merge_settings(repo, dry_run=True)}
    if diff["engine_commit"]:
        # the commit CI will install; anything but the release tag is worth a second look before it is pinned
        diff["engine_commit_tag"] = git(repo.engine.root, "describe", "--exact-match", "--tags", diff["engine_commit"]) or None
    if dry_run:
        return diff
    if diff["pending_gates"]:
        raise UserError("refusing to upgrade while gates are pending: " + ", ".join(diff["pending_gates"]))
    for rel in plan["write"] + plan["rewrite"]:
        dst = repo.root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(engine_file(repo.engine, rel), encoding="utf-8")
    merge_settings(repo)
    write_json(repo.docs / "engine.lock", engine_lock(repo))
    for i in repo.items():
        ledger_append(repo, i, "engine.upgraded", {"from": diff["from"], "to": diff["to"]})
    diff["by_tag"] = engine_installed_by_tag(repo)
    return diff


def cmd_init(repo: Repo, force_settings: bool = False, solo: bool = False) -> list[str]:
    src = repo.engine.root / "repo-template"
    owner = owner_login(repo)
    written, skipped, merged = [], [], []
    for p in src.rglob("*"):
        if p.is_dir():
            continue
        rel = p.relative_to(src)
        dst = repo.root / rel
        if rel.as_posix() == ".claude/settings.json":
            merge_settings(repo)
            merged.append(rel.as_posix())
            continue
        if rel.name == "CLAUDE.md":
            cl = repo.root / "CLAUDE.md"
            snippet = p.read_text(encoding="utf-8")
            if cl.exists() and "Concordia pipeline contract" in cl.read_text(encoding="utf-8"):
                skipped.append("CLAUDE.md")
            else:
                with cl.open("a", encoding="utf-8") as fh:
                    fh.write(("\n" if cl.exists() else "") + snippet)
                written.append("CLAUDE.md")
            continue
        if dst.exists():
            skipped.append(rel.as_posix())
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if rel.as_posix() in ENGINE_FILES:
            dst.write_text(engine_file(repo.engine, rel.as_posix()), encoding="utf-8")
        elif rel.as_posix() in OWNER_FILES and owner:
            dst.write_text(p.read_text(encoding="utf-8").replace("{{owner}}", owner), encoding="utf-8")
        elif rel.as_posix() == "docs/concordia/project.yaml" and solo:
            dst.write_text(p.read_text(encoding="utf-8").replace("  protection: required\n", "  protection: solo\n"), encoding="utf-8")
        else:
            shutil.copy2(p, dst)
        written.append(rel.as_posix())
    for name in ("charter.md", "architecture.md", "security.md", "conventions.md", "quality-bar.md", "backlog.md"):
        dst = repo.baseline / name
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(repo.engine.root / "templates" / "baseline" / name, dst)
            written.append(norm(dst, repo.root))
    (repo.docs / "work").mkdir(parents=True, exist_ok=True)
    (repo.docs / "proposals").mkdir(parents=True, exist_ok=True)
    lock = repo.docs / "engine.lock"
    if not lock.exists():
        write_json(lock, engine_lock(repo))
        written.append("docs/concordia/engine.lock")
    return [f"written: {w}" for w in written] + [f"merged: {m}" for m in merged] + [f"skipped (exists): {s}" for s in skipped]


def cmd_start(repo: Repo, kind: str, item: str, ask: str, size: str = "auto", parent: str | None = None,
              make_current: bool = True) -> Path:
    if kind not in KINDS:
        raise UserError(f"unknown kind {kind}")
    if not re.fullmatch(rf"{PREFIX[kind]}-\d+", item):
        raise UserError(f"id for {kind} must look like {PREFIX[kind]}-<n>")
    d = repo.item_dir(item)
    if d.exists():
        raise UserError(f"{item} already exists")
    readiness = read_json(repo.docs / "readiness.json", {}) or {}
    allowed = readiness.get("allowed_kinds")
    if allowed is not None and kind not in allowed:
        raise UserError(f"{kind} is not allowed by readiness (allowed: {', '.join(allowed) or 'none'}); run /concordia:doctor")
    if not ask.strip():
        raise UserError("ask must not be empty")
    (d / "gates").mkdir(parents=True)
    (d / "evidence").mkdir()
    tpl = repo.engine.template("00-ask.md").read_text(encoding="utf-8")
    (d / "00-ask.md").write_text(tpl.replace("{{ID}}", item).replace("{{kind}}", kind).replace("{{size|auto}}", size)
                                 .replace("{{date}}", now()[:10]).replace("{{ask}}", ask.strip()), encoding="utf-8")
    ledger_append(repo, item, "item.created", {"kind": kind, "size": None if size == "auto" else size, "ask_sha": sha256_text(ask),
                                                "engine_version": repo.engine.version, "parent": parent})
    if make_current:
        repo.set_current(item)
    return d


# ----------------------------------------------------------------------------- completion (on_complete)
# What a profile may ask for after its last stage. Engine-side actions write only what a gate already approved and
# record where it came from; actions that touch the remote become action.requested, which CI (or the owner) executes.
COMPLETE_ACTIONS = {"promote_frame_to_charter", "seed_memories", "create_items_from_backlog", "create_item",
                    "merge_adr_to_baseline", "close_pr", "archive_branch", "tag"}
REQUESTED_ACTIONS = {"close_pr": "close-pr", "archive_branch": "archive-branch", "tag": "tag"}
CLOSED_BACKLOG = ("done", "parked", "dropped", "cancelled", "superseded")


def last_decision(repo: Repo, item: str, gate: str) -> dict | None:
    return next((e for e in reversed(ledger_read(repo, item)) if e["event"] == "gate.decided" and e["data"].get("gate") == gate), None)


def _approved(ev: dict | None) -> bool:
    return bool(ev) and str(ev["data"].get("decision", "")).startswith("approve")


def replace_section_body(md: str, heading: str, body: str) -> str:
    """Replace the body of the first `## heading` (exact, case-insensitive) up to the next heading of the same or a
    higher level. Comments inside the old body go with it; the rest of the document is kept byte for byte."""
    lines = md.splitlines()
    start = level = None
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if m and m.group(2).strip().lower() == heading.lower():
            start, level = i, len(m.group(1))
            break
    if start is None:
        raise UserError(f"template has no section '{heading}'")
    end = len(lines)
    for j in range(start + 1, len(lines)):
        m = re.match(r"^(#{1,6})\s+", lines[j])
        if m and len(m.group(1)) <= level:
            end = j
            break
    return "\n".join(lines[: start + 1] + ["", body.strip(), ""] + lines[end:]) + "\n"


def charter_from_frame(repo: Repo, item: str, baseline_ev: dict) -> str:
    """The inception frame the owner approved, rendered into the charter template. Sections are copied, never
    rewritten; Environments and ownership comes from the frame's ownership table and capabilities.yaml."""
    frame = repo.artifact(item, "10-frame.md")
    md = (repo.engine.root / "templates" / "baseline" / "charter.md").read_text(encoding="utf-8")
    date = baseline_ev["ts"][:10]
    md = md.replace("{{date}}", date).replace("{{ledger ref}}", f"`{baseline_ev['hash'][:12]}` · **Promoted from:** {item}/10-frame.md")
    for h in ("Vision", "Users", "Horizon", "Non-goals", "Constraints", "Success metrics"):
        md = replace_section_body(md, h, section(frame, h).strip() or "_not stated in the frame_")
    own = [(col(r, "role").lower(), col(r, "person")) for r in rows(table_under(frame, "On call and ownership"))]
    who = lambda word: next((p for role, p in own if word in role and _filled(p)), "unknown")  # noqa: E731
    envs = repo.capabilities.get("environments") or {}
    env_url = lambda name: (envs.get(name) or {}).get("url") or "none"  # noqa: E731
    table = ["| Role | Person or system |", "| --- | --- |",
             f"| Gate approver(s) | {who('approver')} |",
             f"| Production deploy reviewer | {who('deploy')} |",
             f"| On call | {who('on call')} |",
             f"| Staging | {env_url('staging')} |", f"| Production | {env_url('production')} |"]
    md = replace_section_body(md, "Environments and ownership", "\n".join(table))
    md = replace_section_body(md, "Change log", "\n".join(["| Date | Proposal | Change |", "| --- | --- | --- |",
                                                           f"| {date} | {item} | promoted from the inception frame at the baseline gate |"]))
    return md


def _next_item_id(repo: Repo, kind: str, taken: set[str]) -> str:
    """The next free id of a kind: past every existing item and every id the backlog reserves."""
    backlog = (repo.baseline / "backlog.md").read_text(encoding="utf-8") if (repo.baseline / "backlog.md").exists() else ""
    used = set(repo.items()) | taken | set(re.findall(rf"\b{PREFIX[kind]}-\d+\b", strip_comments(backlog)))
    n = max([int(i.split("-")[1]) for i in used if re.fullmatch(rf"{PREFIX[kind]}-\d+", i)] + [0])
    return f"{PREFIX[kind]}-{n + 1}"


def _roster(repo: Repo) -> set[str]:
    return {p.stem for p in (repo.engine.root / "agents").glob("*.md")}


def complete_plan(repo: Repo, item: str) -> list[dict]:
    """Everything `concordia complete` will do, computed and checked before anything is written. Raises with every
    problem at once; a plan that comes back is executable as it stands."""
    events = ledger_read(repo, item)
    if not any(e["event"] == "item.created" for e in events):
        raise UserError(f"unknown item {item}")
    st = derive(repo, item)
    if st["completed"]:
        raise UserError(f"{item} is already completed")
    kind = st.get("kind")
    if kind not in KINDS:
        raise UserError(f"{item} has unknown kind {kind}")
    prof = repo.engine.profile(kind)
    facts = conditions(repo, item)
    problems = []
    stages = active_stages(prof, facts)
    last = stages[-1]["name"] if stages else None
    if (st["stage"], st["stage_status"]) != (last, "exited"):
        problems.append(f"the last stage ({last}) has not exited; the item is at {st['stage'] or 'no stage'} ({st['stage_status'] or 'not started'})")
    if st["pending_gate"]:
        problems.append(f"gate {st['pending_gate']['gate']} is waiting for a decision")
    if st["pending_actions"]:
        problems.append("actions are waiting for CI: " + ", ".join(a["action"] for a in st["pending_actions"]))
    if st["escalation"]:
        problems.append(f"escalation unresolved: {st['escalation']['reason']}")
    plan: list[dict] = []
    taken: set[str] = set()
    for act in prof.get("on_complete") or []:
        name = act.get("action")
        if name not in COMPLETE_ACTIONS:
            problems.append(f"on_complete: unknown action {name}")
            continue
        if name == "promote_frame_to_charter":
            fr, bl = last_decision(repo, item, "frame"), last_decision(repo, item, "baseline")
            reentered = fr and any(e["event"] == "stage.entered" and e["data"].get("stage") == "frame" and e["seq"] > fr["seq"] for e in events)
            if not _approved(fr) or reentered:
                problems.append("promote_frame_to_charter: the frame as it stands has no approved frame gate")
            elif not _approved(bl):
                problems.append("promote_frame_to_charter: the baseline gate is not approved")
            else:
                text = charter_from_frame(repo, item, bl)
                with tempfile.TemporaryDirectory() as td:
                    tmp = Path(td) / "charter.md"
                    tmp.write_text(text, encoding="utf-8")
                    problems += [f"promote_frame_to_charter: charter would fail its check: {p}" for p in artifact_check(repo, tmp)]
                plan.append({"action": name, "write": "docs/concordia/baseline/charter.md", "text": text,
                             "from": f"{item}/10-frame.md", "frame_sha": sha256_text(repo.artifact(item, "10-frame.md")),
                             "frame_gate": fr["hash"][:12], "baseline_gate": bl["hash"][:12]})
        elif name == "seed_memories":
            roster, notes = _roster(repo), []
            for r in rows(table_under(repo.artifact(item, "80-learn.md"), "Memory promotions")):
                m = re.search(r"`?([a-z-]+)/MEMORY\.md`?", col(r, "to"))
                note = col(r, "note").strip()
                if not m or not note or "<role>" in col(r, "to"):
                    continue
                if m.group(1) not in roster:
                    problems.append(f"seed_memories: {m.group(1)} is not a role in the roster")
                    continue
                notes.append({"role": m.group(1), "note": note})
            plan.append({"action": name, "notes": notes})
        elif name == "create_items_from_backlog":
            new_kind = act.get("kind", "chore")
            backlog = (repo.baseline / "backlog.md").read_text(encoding="utf-8") if (repo.baseline / "backlog.md").exists() else ""
            items = []
            for r in rows(table_under(backlog, "Backlog")):
                iid, k = col(r, "id").strip("` "), col(r, "kind").strip().lower()
                if k != new_kind or not re.fullmatch(rf"{PREFIX[new_kind]}-\d+", iid):
                    continue
                if col(r, "status").strip().lower() in CLOSED_BACKLOG or repo.item_dir(iid).exists():
                    continue
                size = col(r, "size").strip().upper()[:1]
                ask = f"{col(r, 'title')}. Why now: {col(r, 'why now')}. From the backlog accepted at {item}'s baseline gate."
                items.append({"id": iid, "kind": new_kind, "size": size if size in ("S", "M", "L") else "auto", "ask": ask})
                taken.add(iid)
            plan.append({"action": name, "items": items})
        elif name == "create_item":
            new_kind = act.get("kind")
            if new_kind not in KINDS:
                problems.append(f"create_item: unknown kind {new_kind}")
                continue
            iid = _next_item_id(repo, new_kind, taken)
            taken.add(iid)
            note = str(act.get("note", "")).replace("{id}", item)
            src = act.get("ask_from")
            body = strip_comments(repo.artifact(item, src)).strip() if src else ""
            body = re.sub(r"\n{3,}", "\n\n", body)
            ask = note + (f"\n\nFrom {item}/{src}:\n\n{body[:4000]}" if body else "")
            plan.append({"action": name, "items": [{"id": iid, "kind": new_kind, "size": "auto", "ask": ask,
                                                    "parent": str(act.get("parent", "{id}")).replace("{id}", item)}]})
        elif name == "merge_adr_to_baseline":
            dec = last_decision(repo, item, "decision")
            adrs = sorted((repo.item_dir(item) / "adr").glob("ADR-*.md"))
            if not _approved(dec):
                problems.append("merge_adr_to_baseline: the decision gate is not approved")
                continue
            if not adrs:
                problems.append("merge_adr_to_baseline: the item has no adr/ADR-*.md")
                continue
            existing = [int(m.group(1)) for p in (repo.baseline / "adr").glob("ADR-*.md") if (m := re.match(r"ADR-(\d+)", p.name))]
            n, writes = max(existing + [0]), []
            for p in adrs:
                n += 1
                num = f"{n:03d}"
                text = re.sub(r"^# ADR-[0-9n{}]+", f"# ADR-{num}", p.read_text(encoding="utf-8"), count=1, flags=re.M)
                text = re.sub(r"\*\*Status:\*\*[^\n·]*", "**Status:** accepted ", text, count=1)
                text = text.rstrip("\n") + (f"\n\n<!-- Accepted at the decision gate of {item} (event {dec['hash'][:12]},"
                                            f" {dec['data'].get('decision')}); merged by concordia complete from {item}/adr/{p.name}. -->\n")
                writes.append({"write": f"docs/concordia/baseline/adr/{re.sub(r'^ADR-[^-.]+', f'ADR-{num}', p.name)}", "text": text,
                               "from": f"{item}/adr/{p.name}"})
            plan.append({"action": name, "files": writes, "decision_gate": dec["hash"][:12]})
        else:
            data = {"action": REQUESTED_ACTIONS[name], "on_complete": True}
            data.update({k: v for k, v in act.items() if k != "action"})
            plan.append({"action": name, "request": data})
    allowed = (read_json(repo.docs / "readiness.json", {}) or {}).get("allowed_kinds")
    for kind_ in sorted({i["kind"] for a in plan for i in a.get("items", [])}):
        if allowed is not None and kind_ not in allowed:
            problems.append(f"new {kind_} items are not allowed by readiness (allowed: {', '.join(allowed) or 'none'}); run doctor first")
    if problems:
        raise UserError(f"{item} cannot complete:\n  " + "\n  ".join(problems))
    return plan


def complete(repo: Repo, item: str, dry_run: bool = False) -> dict:
    """Run the profile's on_complete actions, then append item.completed with what each one did. Writes files and
    ledger events; commits and pushes nothing (the lead commits, and remote actions go to CI as action.requested)."""
    plan = complete_plan(repo, item)
    results = []
    for a in plan:
        r = {"action": a["action"]}
        if a["action"] == "promote_frame_to_charter":
            r.update(path=a["write"], frame_sha=a["frame_sha"], frame_gate=a["frame_gate"], baseline_gate=a["baseline_gate"])
            if not dry_run:
                (repo.root / a["write"]).write_text(a["text"], encoding="utf-8")
        elif a["action"] == "seed_memories":
            seeded = []
            for n in a["notes"]:
                p = repo.root / ".claude" / "agent-memory" / n["role"] / "MEMORY.md"
                have = p.read_text(encoding="utf-8") if p.exists() else ""
                if n["note"] in have:
                    continue
                seeded.append(n)
                if not dry_run:
                    p.parent.mkdir(parents=True, exist_ok=True)
                    head = "" if have else f"# {n['role']} notes\n"
                    p.write_text(have + head + ("\n" if have and not have.endswith("\n") else "") + f"- {n['note']} (from {item})\n", encoding="utf-8")
            r.update(seeded=[f"{n['role']}: {n['note']}" for n in seeded])
        elif a["action"] in ("create_items_from_backlog", "create_item"):
            r.update(items=[i["id"] for i in a["items"]])
            if not dry_run:
                for i in a["items"]:
                    cmd_start(repo, i["kind"], i["id"], i["ask"], i["size"], parent=i.get("parent", item), make_current=False)
        elif a["action"] == "merge_adr_to_baseline":
            r.update(files=[f["write"] for f in a["files"]], decision_gate=a["decision_gate"])
            if not dry_run:
                for f in a["files"]:
                    p = repo.root / f["write"]
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_text(f["text"], encoding="utf-8")
        else:
            r.update(requested=a["request"]["action"])
            if not dry_run:
                ledger_append(repo, item, "action.requested", a["request"])
        results.append(r)
    if not dry_run:
        ledger_append(repo, item, "item.completed", {"actions": results})
    return {"item": item, "dry_run": dry_run, "actions": results}


def status(repo: Repo) -> list[dict]:
    out = []
    for item in repo.items():
        st = derive(repo, item)
        kind = st.get("kind") or "?"
        try:
            prof = repo.engine.profile(kind) if kind in KINDS else {"stages": [], "gates": {}}
        except UserError:
            prof = {"stages": [], "gates": {}}
        budget = repo.quality_bar_budget(kind, st.get("size") or computed_size(repo, item))["per_item"] if kind in KINDS else 0
        if st["completed"]:
            waiting = f"ci: {st['pending_actions'][0]['action']}" if st["pending_actions"] else "—"
        elif st["escalation"]:
            waiting = "stopped (escalation rejected)" if st["escalation"].get("decision") == "reject" else "you: escalation"
        elif st["pending_gate"]:
            waiting = f"you: {st['pending_gate']['gate']}"
        elif st["pending_actions"]:
            waiting = f"ci: {st['pending_actions'][0]['action']}"
        elif st["stage_status"] == "in_progress":
            s = stage_by_name(prof, st["stage"]) or {}
            waiting = "agent: " + ",".join(sorted(stage_roles(s))) if s else "agent"
        else:
            waiting = "lead: next stage"
        cost = cost_summary(repo, item)
        out.append({"id": item, "kind": kind, "size": st.get("size") or (computed_size(repo, item) if kind in KINDS else "auto"),
                    "stage": "done" if st["completed"] else (st.get("stage") or "—"),
                    "waiting": waiting, "loops": f"{st['loops'].get('verify_to_build', 0)}/{st['loops'].get('review_to_build', 0)}",
                    "tokens": cost["tokens"], "budget_tokens": cost["budget_tokens"], "usd": cost["usd"],
                    "budget_pct": round(100 * cost["budget_tokens"] / budget) if budget else 0,
                    "completed": st["completed"]})
    order = {"you": 0, "esc": 1, "age": 2, "lea": 2, "ci:": 3, "—": 4}
    out.sort(key=lambda r: (order.get(r["waiting"][:3], 2), r["id"]))
    return out


def report(repo: Repo, item: str) -> dict:
    events = ledger_read(repo, item)
    st = derive(repo, item)
    timeline, open_stage, attempts = [], {}, {}
    for ev in events:
        d = ev["data"]
        if ev["event"] == "stage.entered":
            attempts[d["stage"]] = attempts.get(d["stage"], 0) + 1
            open_stage = {"stage": d["stage"], "started": ev["ts"], "attempt": attempts[d["stage"]]}
        elif ev["event"] == "stage.exited" and open_stage:
            try:
                dur = int((_dt.datetime.fromisoformat(ev["ts"]) - _dt.datetime.fromisoformat(open_stage["started"])).total_seconds())
            except ValueError:
                dur = 0
            timeline.append({**open_stage, "duration_s": dur, "exit": "exited"})
            open_stage = {}
    gates = [{"gate": e["data"]["gate"], "event": e["event"], "ts": e["ts"], "decision": e["data"].get("decision"), "note": e["data"].get("note"),
              "surface": e["data"].get("surface")} for e in events if e["event"] in ("gate.requested", "gate.decided")]
    actions = [{"action": e["data"]["action"], "event": e["event"], "ts": e["ts"], "result": e["data"].get("result")} for e in events
               if e["event"] in ("action.requested", "action.executed")]
    return {"item": item, "state": st, "timeline": timeline, "gates": gates, "actions": actions,
            "cost": cost_summary(repo, item), "matrix": trace_matrix(repo, item)}


# ----------------------------------------------------------------------------- evidence blocks
# One renderer per gate. Every value is computed from artifacts, the ledger, git, readiness and capability output;
# a value that cannot be computed is rendered as "unknown (<reason>)" rather than left for an agent to type. The
# block ends with a hash over its computed values; `ledger request` re-renders the block into the packet, so the
# evidence a owner decides on is the state at the moment the gate was requested.
EVIDENCE_GATES = ("frame", "design", "plan", "merge", "deploy", "baseline", "decision", "budget")
EVIDENCE_MARK = "Evidence hash:"


def _word(v: str) -> str:
    v = (v or "").strip()
    return v.split()[0].lower().strip("*`") if v else ""


def _filled(v: str) -> bool:
    return (v or "").strip() not in ("", "—", "-", "n/a", "none", "None")


def _count(rows_: list[dict], key: str) -> int:
    return sum(1 for r in rows_ if _filled(col(r, key)))


def _lines(text: str) -> list[str]:
    """Content lines of a section: comments stripped, headings and placeholders dropped."""
    out = []
    for line in strip_comments(text).splitlines():
        t = line.strip()
        if t and not t.startswith("#") and not re.fullmatch(r"[-*|]+", t):
            out.append(t)
    return out


def _tree_key(repo: Repo) -> str:
    """Identity of the working tree: HEAD tree plus uncommitted changes, so cached command results stay honest."""
    return sha256_text(git(repo.root, "rev-parse", "HEAD:") + git(repo.root, "status", "--porcelain") + git(repo.root, "diff"))[:16]


def cap_result(repo: Repo, name: str, run: bool = True, env: dict | None = None) -> dict:
    """Run a capability with output captured; cached per working-tree state so a preview and the request that
    follows it do not run the suite twice. Returns {ok, rc, seconds, output, cached, reason}."""
    cmds = repo.capabilities.get("commands") or {}
    spec = cmds.get(name)
    if isinstance(spec, str):
        spec = {"cmd": spec}
    if not spec or not spec.get("cmd") or "not configured" in spec.get("cmd", ""):
        return {"ok": None, "reason": f"{name} not configured"}
    if spec.get("ci_only") and os.environ.get("CONCORDIA_CI") != "1":
        return {"ok": None, "reason": f"{name} is ci_only"}
    key = cache_dir(repo) / f"cap-{name}-{_tree_key(repo)}.json"
    cached = read_json(key, None)
    if cached:
        cached["cached"] = True
        return cached
    if not run:
        return {"ok": None, "reason": f"{name} not run (--no-run)"}
    t0 = time.time()
    try:
        cp = cap_run(repo, name, env=env, capture=True)
        res = {"ok": cp.returncode == 0, "rc": cp.returncode, "seconds": round(time.time() - t0, 1),
               "output": (cp.stdout or "")[-4000:] + (cp.stderr or "")[-2000:], "cached": False}
    except subprocess.TimeoutExpired:
        res = {"ok": False, "rc": None, "seconds": round(time.time() - t0, 1), "output": "", "reason": "timeout", "cached": False}
    except UserError as e:
        return {"ok": None, "reason": str(e)}
    write_json(key, res)
    return res


def computed_size(repo: Repo, item: str) -> str:
    """The size the profile's rules compute from the facts; the plan's owner override wins when present."""
    st = derive(repo, item)
    if st.get("size") in ("S", "M", "L"):
        return st["size"]
    prof = repo.engine.profile(st["kind"]) if st.get("kind") in KINDS else {}
    facts = conditions(repo, item)
    size = prof.get("size") or {}
    for s in ("L", "M"):
        rule = (size.get("compute") or {}).get(s)
        if rule and evaluate(rule, facts):
            return s
    d = size.get("default", "auto")
    return d if d in ("S", "M", "L") else "S"


def _diff_stats(repo: Repo) -> dict:
    base = git(repo.root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").split("/")[-1]
    if not base:
        base = next((b for b in ("main", "master") if git(repo.root, "rev-parse", "--verify", "-q", b)), "")
    if not base:
        return {"reason": "no base branch (main/master) found"}
    mb = git(repo.root, "merge-base", base, "HEAD")
    if not mb:
        return {"reason": f"no merge base with {base}"}
    stat = git(repo.root, "diff", "--shortstat", f"{mb}..HEAD")
    files = int((re.search(r"(\d+) files? changed", stat) or [0, 0])[1])
    plus = int((re.search(r"(\d+) insertion", stat) or [0, 0])[1])
    minus = int((re.search(r"(\d+) deletion", stat) or [0, 0])[1])
    commits = int(git(repo.root, "rev-list", "--count", f"{mb}..HEAD") or 0)
    return {"base": base, "files": files, "plus": plus, "minus": minus, "commits": commits}


def _frame_criteria(repo: Repo, item: str, frame: str) -> tuple[str, list[dict]]:
    for heading in ("Acceptance criteria", "Invariants to preserve", "Decision criteria"):
        t = rows(table_under(frame, heading))
        if t:
            return heading, [r for r in t if col(r, "id")]
    return "Acceptance criteria", []


def _open_questions(frame: str) -> str:
    oq = [r for r in rows(table_under(frame, "Open questions")) if col(r, "id")]
    c = {"open": 0, "assumed": 0, "answered": 0}
    for r in oq:
        w = _word(col(r, "status"))
        c["answered" if w.startswith("answer") else "assumed" if w.startswith("assum") else "open"] += 1
    return f"open {c['open']} · assumed {c['assumed']} · answered {c['answered']}"


def _findings(review: str) -> dict:
    c = {"blocker": 0, "major": 0, "minor": 0, "nit": 0, "open": 0}
    for t in tables(review):
        for r in rows(t):
            if not col(r, "id").startswith("F-"):
                continue
            sev = _word(col(r, "severity"))
            if sev in c:
                c[sev] += 1
            if _word(col(r, "status")) in ("", "open", "regressed"):
                c["open"] += 1
    return c


def _verification(verify: str) -> dict:
    c = {"pass": 0, "fail": 0, "blocked": 0}
    for r in rows(table_under(verify, "Criteria")):
        if not col(r, "id"):
            continue
        w = _word(col(r, "verdict"))
        c["pass" if w.startswith("pass") else "fail" if w.startswith("fail") else "blocked"] += 1
    return c


def _cost_row(repo: Repo, item: str, with_loops: bool = False) -> str:
    c = cost_summary(repo, item)
    usd = f"est. ${c['usd']:.2f}" + (f" ({c['label']})" if c.get("label") else "")
    if not with_loops:
        return f"tokens {c['tokens']:,} · {usd}"
    rerun = sum(n for k, n in c["by_loop"].items() if not k.endswith("#0") and not k.endswith("#1"))
    pct = round(100 * rerun / c["tokens"]) if c["tokens"] else 0
    return f"tokens {c['tokens']:,} · {usd} · loops cost {pct} %"


def _ev_frame(repo: Repo, item: str) -> tuple[list, list]:
    frame = repo.artifact(item, "10-frame.md")
    st = derive(repo, item)
    kind = st.get("kind")
    heading, crit = _frame_criteria(repo, item, frame)
    out = []
    if heading == "Acceptance criteria":
        pr = [_word(col(r, "priority")) for r in crit]
        suffix = f" (must {pr.count('must')} · should {pr.count('should')})" if any(pr) else ""
        out.append(("Acceptance criteria", f"{len(crit)}{suffix}"))
        gwt = sum(1 for r in crit if all(_filled(col(r, k)) for k in ("given", "when", "then")))
        out.append(("Criteria that are Given/When/Then", f"{gwt} of {len(crit)}"))
    elif heading == "Invariants to preserve":
        out.append(("Invariants to preserve", str(len(crit))))
        out.append(("Invariants pinned by a named test", f"{_count(crit, 'pinned by')} of {len(crit)}"))
    else:
        q = [r for r in rows(table_under(frame, "Questions")) if col(r, "id")]
        opts = [r for r in rows(table_under(frame, "Options")) if col(r, "option")]
        out.append(("Questions · options · decision criteria", f"{len(q)} · {len(opts)} · {len(crit)}"))
        out.append(("Criteria with a disqualifying result", f"{_count(crit, 'disqualifying result')} of {len(crit)}"))
        tb = " ".join(_lines(section(frame, "Timebox")))
        out.append(("Timebox", re.sub(r"\*\*", "", tb)[:160] or "missing"))
    nfr = [r for r in rows(table_under(frame, "Non-functional requirements")) if col(r, "id")]
    if nfr or kind == "feature":
        out.append(("Non-functional requirements with a number", f"{sum(1 for r in nfr if re.search(r'\d', col(r, 'target')))} of {len(nfr)}"))
    if kind == "bugfix":
        sev = next((col(r, "level") for r in rows(table_under(frame, "Severity")) if col(r, "level")), "")
        steps = [r for r in rows(table_under(frame, "Reproduction")) if col(r, "step")]
        out.append(("Severity · reproduction steps", f"{sev or 'unset'} · {len(steps)}"))
        out.append(("Suspected modules", ", ".join(col(r, "module") for r in rows(table_under(frame, "Suspected modules")) if col(r, "module")) or "none"))
    if kind == "inception":
        cons = [r for r in rows(table_under(frame, "Constraints")) if col(r, "constraint")]
        out.append(("Users · horizon rows · constraints with a source", f"{_count(rows(table_under(frame, 'Users')), 'user')} · {_count(rows(table_under(frame, 'Horizon')), 'release')} · {_count(cons, 'source')} of {len(cons)}"))
    if kind == "discovery":
        out.append(("Claims the owner already holds · documents listed", f"{_count(rows(table_under(frame, 'What the owner already knows')), 'claim')} · {_count(rows(table_under(frame, 'Existing documentation')), 'document')}"))
    out.append(("Open questions", _open_questions(frame)))
    if table_under(frame, "Size inputs"):
        facts = conditions(repo, item)
        mods = set()
        for r in rows(table_under(frame, "Size inputs")):
            if "modules" in col(r, "input").lower():
                mods |= {m.strip() for m in col(r, "value").split(",") if _filled(m)}
        yn = lambda b: "yes" if b else "no"  # noqa: E731
        out.append(("Size inputs", f"modules {len(mods)} · flagged {yn(facts['touches_flagged'])} · data change {yn(facts['data_change'])} · "
                                   f"contracts {yn(facts['contract_change'])} → computed size {computed_size(repo, item)}"))
    scope = section(frame, "Scope")
    if scope:
        out.append(("Scope out lines", str(len(_lines(section(scope, "Out"))))))
    return out, []


def _ev_design(repo: Repo, item: str) -> tuple[list, list]:
    design = repo.artifact(item, "20-design.md")
    m = trace_matrix(repo, item)
    covered = [r for r in m["criteria"] if r["design"]]
    gaps = [r["criterion"] for r in m["criteria"] if not r["design"]]
    out = [("AC → D coverage", f"{len(covered)} of {len(m['criteria'])} covered" + (f" (gaps: {', '.join(gaps)})" if gaps else ""))]
    adrs = [col(r, "adr") for r in rows(table_under(design, "Decisions")) if col(r, "adr") and not col(r, "adr").startswith("ADR-{{")]
    missing = []
    for a in adrs:
        files = list((repo.item_dir(item) / "adr").glob(f"{a}*")) + list((repo.baseline / "adr").glob(f"{a}*"))
        ok = any(_count(rows(table_under(f.read_text(encoding="utf-8"), "Alternatives considered")), "alternative") for f in files)
        if not ok:
            missing.append(a + (" (file missing)" if not files else ""))
    out.append(("ADRs", f"{len(adrs)}, each with ≥ 1 rejected alternative: " + ("yes" if adrs and not missing else "no" + (f" ({', '.join(missing)})" if missing else "")) if adrs else "0"))
    flagged = {mm["name"] for mm in repo.flagged_modules}
    mods = [r for r in rows(table_under(design, "Modules touched")) if col(r, "module")]
    hits = [col(r, "module") for r in mods if col(r, "module") in flagged or _yes(col(r, "flagged"))]
    out.append(("Modules touched", f"{', '.join(col(r, 'module') for r in mods) or 'none'}; flagged hits {len(hits)}" + (f" ({', '.join(hits)})" if hits else "")))
    tm = section(design, "Threat model")
    tm_lines = _lines(tm)
    if any("not required" in line.lower() for line in tm_lines):
        tm_state = "not required"
    elif tables(tm) and any(rows(t) for t in tables(tm)):
        tm_state = "yes"
    else:
        tm_state = "no" if hits else "not required"
    out.append(("Threat model present", tm_state))
    contracts = [r for r in rows(table_under(design, "Contracts")) if col(r, "contract") and _filled(col(r, "change"))]
    breaking = [r for r in contracts if "break" in (col(r, "compatibility") + col(r, "change")).lower()]
    out.append(("Contracts changed", f"{len(contracts)}, breaking {len(breaking)}"))
    data = [r for r in rows(table_under(design, "Data changes")) if col(r, "store")]
    out.append(("Data changes", f"{len(data)}, with rollback {_count(data, 'rollback')}"))
    return out, []


def _ev_design_system(repo: Repo, item: str) -> tuple[list, list]:
    """Design gate of inception and discovery: the authored or inferred baseline, not a delta."""
    arch = (repo.baseline / "architecture.md").read_text(encoding="utf-8") if (repo.baseline / "architecture.md").exists() else ""
    sec = (repo.baseline / "security.md").read_text(encoding="utf-8") if (repo.baseline / "security.md").exists() else ""
    mods = [r for r in rows(table_under(arch, "Module map")) if col(r, "module")]
    caps_mods = {m.get("name"): m for m in (repo.capabilities.get("modules") or []) if isinstance(m, dict)}
    mirrored = {col(r, "module") for r in mods} == set(caps_mods)
    out = [("Module map", f"{len(mods)} modules; mirrored in capabilities.yaml: {'yes' if mirrored else 'no'}")]
    conts = [r for r in rows(table_under(arch, "Containers")) if col(r, "container")]
    out.append(("Containers", f"{len(conts)}, with a technology ADR {sum(1 for r in conts if 'ADR-' in col(r, 'technology'))}"))
    adrs = sorted((repo.baseline / "adr").glob("ADR-*.md"))
    missing = [a.stem for a in adrs if not _count(rows(table_under(a.read_text(encoding="utf-8"), "Alternatives considered")), "alternative")]
    out.append(("ADRs", f"{len(adrs)}, each with ≥ 1 rejected alternative: " + ("yes" if adrs and not missing else ("no (" + ", ".join(missing) + ")" if missing else "n/a"))))
    flagged = [col(r, "module") for r in mods if _filled(col(r, "flagged")) and _word(col(r, "flagged")) not in ("no", "none")]
    out.append(("Flagged modules", ", ".join(flagged) or "none"))
    out.append(("Security baseline", f"controls {_count(rows(table_under(sec, 'Controls')), 'control')} · trust boundaries {_count(rows(table_under(sec, 'Trust boundaries')), 'boundary')} · gaps {_count(rows(table_under(sec, 'Known gaps')), 'gap')}" if sec else "missing"))
    cmds = repo.capabilities.get("commands") or {}
    req = [n for n, c in cmds.items() if isinstance(c, dict) and c.get("required", True) and not c.get("ci_only")]
    real = [n for n in req if "not configured" not in (cmds[n].get("cmd") or "")]
    out.append(("Capabilities configured", f"{len(real)} of {len(req)} required commands are real (executed by doctor, not here)"))
    kind = derive(repo, item).get("kind")
    if kind == "inception":
        out.append(("Walking skeleton listed", "yes" if _lines(section(arch, "Walking skeleton")) else "no"))
    if kind == "discovery":
        claims = [r for t in tables(arch) for r in rows(t) if "confidence" in {k.lower() for k in r} and any(_filled(v) for v in r.values())]
        out.append(("Claims with evidence", f"{sum(1 for r in claims if _filled(col(r, 'evidence')))} of {len(claims)}"))
        out.append(("Known gaps and debt", str(_count(rows(table_under(arch, "Known gaps")), "gap"))))
    return out, []


def _ev_plan(repo: Repo, item: str) -> tuple[list, list]:
    plan = repo.artifact(item, "30-plan.md")
    st = derive(repo, item)
    m = trace_matrix(repo, item)
    with_tasks = [r for r in m["criteria"] if r["tasks"]]
    out = [("T → AC coverage", f"{len(with_tasks)} of {len(m['criteria'])} ACs; tasks without a test {len(m['tasks_without_test'])}"
            + (f" ({', '.join(m['tasks_without_test'])})" if m["tasks_without_test"] else ""))]
    tracks = [r for r in rows(table_under(plan, "Tracks")) if col(r, "track")]
    globs = {col(r, "track"): [g.strip().strip("`") for g in col(r, "file set (globs)", "file set").split(",") if g.strip()] for r in tracks}
    files = git(repo.root, "ls-files").splitlines()
    overlaps = []
    names = list(globs)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            shared = set(globs[a]) & set(globs[b])
            shared |= {f for f in files if match_any(f, globs[a]) and match_any(f, globs[b])}
            if shared:
                overlaps.append(f"{a}∩{b}: {', '.join(sorted(shared)[:3])}")
    out.append(("Tracks", f"{len(tracks)}, file-set overlap: " + ("none" if not overlaps else "; ".join(overlaps))))
    tasks = [r for r in rows(table_under(plan, "Tasks")) if col(r, "id")]
    tiers = [_word(col(r, "tier")) for r in tasks]
    out.append(("Tasks by tier", f"judgment {tiers.count('judgment')} · execution {tiers.count('execution')}"))
    order = {"l": 3, "m": 2, "s": 1}
    biggest = max(tasks, key=lambda r: order.get(_word(col(r, "size")), 0), default=None)
    out.append(("Largest task", f"{col(biggest, 'size').upper()}, {col(biggest, 'id')}" if biggest else "no tasks"))
    out.append(("Loop-risk note present", "yes" if _lines(section(plan, "Loop risk")) else "no"))
    b = repo.quality_bar_budget(st.get("kind") or "feature", st.get("size") or computed_size(repo, item))
    spent = st["cost"]["budget_tokens"]
    out.append(("Budget", f"per stage {b['per_stage']:,} · per item {b['per_item']:,} tokens; spent so far {spent:,} ({round(100 * spent / b['per_item']) if b['per_item'] else 0} %; cache reads not counted)"))
    return out, []


def _ev_merge(repo: Repo, item: str, run: bool = True) -> tuple[list, list]:
    build, verify, review = (repo.artifact(item, n) for n in ("40-build.md", "50-verify.md", "60-review.md"))
    st = derive(repo, item)
    m = trace_matrix(repo, item)
    v = _verification(verify)
    f = _findings(review)
    out = [("Traceability matrix", f"{len(m['criteria'])} criteria; gaps {len(m['gaps'])}" + (" — table below" if m["criteria"] else "")),
           ("Verification", f"pass {v['pass']} · fail {v['fail']} · blocked {v['blocked']} · loops {st['loops'].get('verify_to_build', 0)}"),
           ("Findings", f"blocker {f['blocker']} · major {f['major']} · minor {f['minor']} · nit {f['nit']} · open {f['open']}")]
    t = cap_result(repo, "test", run=run)
    out.append(("Test suite", "unknown (" + t["reason"] + ")" if t.get("ok") is None else f"{'pass' if t['ok'] else 'fail'} · {t.get('seconds', 0)} s" + (" (cached for this tree)" if t.get("cached") else "")))
    cov = (repo.capabilities.get("coverage") or {})
    thr = cov.get("min_changed_files_pct", "unset")
    if cov.get("tool"):
        key = cache_dir(repo) / f"cov-{_tree_key(repo)}.json"
        c = read_json(key, None)
        if c is None and run:
            try:
                cp = subprocess.run(cov["tool"], shell=True, cwd=str(repo.root), capture_output=True, text=True, timeout=900)
                nums = re.findall(r"(\d+(?:\.\d+)?)\s*%", cp.stdout + cp.stderr)
                c = {"after": nums[-1] if nums else None, "rc": cp.returncode}
            except (subprocess.TimeoutExpired, OSError) as e:
                c = {"after": None, "error": str(e)}
            write_json(key, c)
        after = (c or {}).get("after")
        out.append(("Coverage on changed files", f"before unknown → after {after} % (threshold {thr} %)" if after else f"unknown (coverage tool gave no percentage; threshold {thr} %)"))
    else:
        out.append(("Coverage on changed files", f"unknown (no coverage tool in capabilities.yaml; threshold {thr} %)"))
    d = _diff_stats(repo)
    out.append(("Diff", f"files {d['files']} · +{d['plus']} −{d['minus']} · commits {d['commits']} (vs {d['base']})" if "files" in d else f"unknown ({d['reason']})"))
    dev = [r for r in rows(table_under(build, "Deviations summary")) if col(r, "task")]
    out.append(("Deviations from plan", f"{len(dev)}" + (" (" + "; ".join(f"{col(r, 'task')}: {col(r, 'built instead')[:60]}" for r in dev) + ")" if dev else "")))
    tc = [r for r in rows(table_under(build, "Test changes for review")) if col(r, "test")]
    out.append(("Test changes for review", f"{len(tc)}" + (" (" + "; ".join(col(r, "test") for r in tc) + ")" if tc else "")))
    props = sorted(p.name for p in (repo.docs / "proposals").glob(f"*{item}*")) if (repo.docs / "proposals").exists() else []
    out.append(("Baseline proposals bundled", f"{len(props)}" + (f" ({', '.join(props)})" if props else "")))
    out.append(("Cost to date", _cost_row(repo, item, with_loops=True)))
    extra = [("Traceability matrix", matrix_markdown(m))] if m["criteria"] else []
    return out, extra


def _ev_deploy(repo: Repo, item: str) -> tuple[list, list]:
    rel = repo.artifact(item, "70-release.md")
    ver = next((r for r in rows(table_under(rel, "Version")) if col(r, "new")), None)
    out = [("Version", f"{col(ver, 'previous') or '?'} → {col(ver, 'new')}" if ver else "unknown (Version table empty)")]
    stg = " ".join(_lines(section(rel, "Staging")))
    url = (re.search(r"URL:\*\*\s*([^\s·]+)", stg) or [None, ""])[1]
    smoke = (re.search(r"Smoke:\*\*\s*(pass|fail)", stg, re.I) or [None, ""])[1].lower()
    health = (re.search(r"Health:\*\*\s*([^·]+?)\s*·", stg) or [None, ""])[1].strip()
    at = (re.search(r"Verified at:\*\*\s*([0-9T:+\-Z.]+)", stg) or [None, ""])[1]
    stale = ""
    head_time = git(repo.root, "log", "-1", "--format=%cI")
    try:
        if at and head_time and _dt.datetime.fromisoformat(at.replace("Z", "+00:00")) < _dt.datetime.fromisoformat(head_time):
            stale = " — STALE: predates the HEAD commit"
    except ValueError:
        pass
    out.append(("Staging", (f"{url or 'no URL'} · smoke {smoke or 'not recorded'}" + (f" at {at}" if at else "") + f" · health {health or 'not recorded'}" + stale)))
    mig = [r for r in rows(table_under(rel, "Migration and rollback")) if col(r, "step")]
    out.append(("Migrations", f"{len(mig)}, rollback steps {_count(mig, 'reversible by')}"))
    out.append(("Changelog entry present", "yes" if _lines(section(rel, "Changelog entry")) else "no"))
    plan = {col(r, "item").lower(): col(r, "value") for r in rows(table_under(rel, "Production plan"))}
    out.append(("Production health check defined", "yes" if _filled(plan.get("health check", "")) else "no"))
    charter = (repo.baseline / "charter.md").read_text(encoding="utf-8") if (repo.baseline / "charter.md").exists() else ""
    oncall = next((col(r, "person or system") for r in rows(table_under(charter, "Environments and ownership")) if col(r, "role").lower().startswith("on call")), "")
    out.append(("On call", oncall if _filled(oncall) else (plan.get("on call") if _filled(plan.get("on call", "")) else "unknown (charter has no on-call row)")))
    out.append(("Cost to date", _cost_row(repo, item)))
    return out, []


def _ev_baseline(repo: Repo, item: str) -> tuple[list, list]:
    conf = {"high": 0, "medium": 0, "low": 0}
    with_ev = total = 0
    for name in ("architecture.md", "security.md", "conventions.md"):
        p = repo.baseline / name
        if not p.exists():
            continue
        for t in tables(p.read_text(encoding="utf-8")):
            hdr = [h.lower() for h in t[0]]
            if "confidence" not in hdr:
                continue
            for r in rows(t):
                if not any(_filled(v) for v in r.values()):
                    continue
                total += 1
                w = _word(col(r, "confidence"))
                if w in conf:
                    conf[w] += 1
                if _filled(col(r, "evidence")):
                    with_ev += 1
    out = [("Claims by confidence", f"high {conf['high']} · medium {conf['medium']} · low {conf['low']}"),
           ("Claims with evidence links", f"{with_ev} of {total}")]
    inferred = [p.name for p in sorted((repo.baseline / "adr").glob("ADR-*.md")) if re.search(r"\*\*Status:\*\*\s*inferred", p.read_text(encoding="utf-8"))]
    out.append(("Inferred ADRs awaiting confirmation", f"{len(inferred)}" + (f" ({', '.join(inferred)})" if inferred else "")))
    conv = (repo.baseline / "conventions.md").read_text(encoding="utf-8") if (repo.baseline / "conventions.md").exists() else ""
    out.append(("Conventions contradictions found", str(_count(rows(table_under(conv, "Contradictions found (inferred baselines)")), "convention a"))))
    rd = read_json(repo.docs / "readiness.json", {}) or {}
    caps = next((c for c in rd.get("checks", []) if c["check"].startswith("Capabilities")), None)
    out.append(("Capabilities executed successfully", (caps["detail"] or caps["result"]) if caps else "unknown (run /concordia:doctor)"))
    red = [c["check"] for c in rd.get("checks", []) if c["result"] == "red"]
    fresh = rd.get("tree") == code_tree(repo)
    out.append(("Doctor", (rd.get("verdict") or "unknown (never run)") + (f" ({', '.join(red)})" if red else "") + ("" if fresh or not rd else " — stale: run again for this tree")))
    return out, []


def _ev_decision(repo: Repo, item: str) -> tuple[list, list]:
    frame, verify, review = (repo.artifact(item, n) for n in ("10-frame.md", "50-verify.md", "60-review.md"))
    crit = [col(r, "id") for r in rows(table_under(frame, "Decision criteria")) if col(r, "id")]
    vrows = {col(r, "id"): r for r in rows(table_under(verify, "Criteria")) if col(r, "id")}
    with_ev = [c for c in crit if c in vrows and _word(col(vrows[c], "verdict")) in ("pass", "fail")]
    out = [("Criteria with evidence", f"{len(with_ev)} of {len(crit)}")]
    failed = [f"{c}: {col(vrows[c], 'observed')[:80]}" for c in crit if c in vrows and _word(col(vrows[c], "verdict")) == "fail"]
    out.append(("Options disqualified", "; ".join(failed) if failed else "none recorded (no criterion failed in 50-verify.md)"))
    dr = section(review, "Design review")
    verdict = re.findall(r"^VERDICT:\s*([a-z-]+)", dr, re.M)
    out.append(("Design-reviewer verdict", verdict[-1] if verdict else "missing"))
    tb = " ".join(_lines(section(frame, "Timebox")))
    hours = (re.search(r"(\d+(?:\.\d+)?)\s*hours", tb) or [None, "?"])[1]
    toks = (re.search(r"([\d,]+)\s*tokens", tb) or [None, "?"])[1]
    used_s = sum(int(ev["data"].get("wall_s", 0) or 0) for ev in ledger_read(repo, item) if ev["event"] == "stage.cost")
    c = cost_summary(repo, item)
    out.append(("Timebox", f"used {used_s / 3600:.1f} of {hours} hours · tokens {c['tokens']:,} of {toks}"))
    dec = _lines(section(frame, "Decision to make"))
    out.append(("Cost of being wrong (from frame)", (" ".join(dec)[:200] or "missing")))
    return out, []


def _ev_budget(repo: Repo, item: str) -> tuple[list, list]:
    st = derive(repo, item)
    kind, size = st.get("kind") or "feature", st.get("size") or computed_size(repo, item)
    b = repo.quality_bar_budget(kind, size)
    source = b["source"]
    c = cost_summary(repo, item)
    spent = c["budget_tokens"]
    prof = repo.engine.profile(kind) if kind in KINDS else {"stages": []}
    facts = conditions(repo, item)
    names = [s["name"] for s in active_stages(prof, facts)]
    cur = st.get("stage") or (names[0] if names else "frame")
    remaining = names[names.index(cur):] if cur in names else names
    projected = spent + sum(_expected_stage_cost(repo, kind, s, b["per_stage"], exclude=item) for s in remaining)
    over_stage = next((s for s, v in c["by_stage"].items() if v["budget_tokens"] > b["per_stage"]), None)
    over = over_stage or ("item total" if spent > b["per_item"] else "projection")
    out = [("Budget (source)", f"tokens {b['per_item']:,} per item · {b['per_stage']:,} per stage ({source})"),
           ("Spent", f"tokens {spent:,} ({round(100 * spent / b['per_item']) if b['per_item'] else 0} %; cache reads not counted: "
                     f"{c['tokens'] - spent:,} more) · est. ${c['usd']:.2f}" + (f" · {c['unmetered']} unmetered" if c["unmetered"] else "")),
           ("By stage", "table below" if c["by_stage"] else "nothing metered yet"),
           ("By loop", "table below" if c["by_loop"] else "nothing metered yet"),
           ("Stage or loop that exceeded", over),
           ("Projected to finish", f"tokens {projected:,} ({round(100 * projected / b['per_item']) if b['per_item'] else 0} % of the item budget)"),
           ("Options", f"raise to {projected:,} / cut scope (back to frame) / stop")]
    extra = []
    if c["by_stage"]:
        extra.append(("By stage", "\n".join(["| Stage | Attempts | Tokens | Est. $ |", "| --- | --- | --- | --- |"] +
                                            [f"| {s} | {v['attempts']} | {v['tokens']:,} | {v['usd']:.2f} |" for s, v in c["by_stage"].items()])))
    if c["by_loop"]:
        extra.append(("By loop", "\n".join(["| Stage#loop | Tokens |", "| --- | --- |"] + [f"| {k} | {v:,} |" for k, v in c["by_loop"].items()])))
    return out, extra


def evidence(repo: Repo, item: str, gate: str, run: bool = True) -> dict:
    if gate not in EVIDENCE_GATES:
        raise UserError(f"no evidence block for gate '{gate}' (known: {', '.join(EVIDENCE_GATES)})")
    if not repo.item_dir(item).exists():
        raise UserError(f"unknown item {item}")
    design = _ev_design_system if derive(repo, item).get("kind") in ("inception", "discovery") else _ev_design
    fn = {"frame": _ev_frame, "design": design, "plan": _ev_plan, "merge": lambda r, i: _ev_merge(r, i, run),
          "deploy": _ev_deploy, "baseline": _ev_baseline, "decision": _ev_decision, "budget": _ev_budget}[gate]
    rows_, extra = fn(repo, item)
    if repo.solo:
        rows_ = list(rows_) + [("GitHub protection", "not enforced: solo mode in docs/concordia/project.yaml")]
    rows_ = [{"check": k, "value": v} for k, v in rows_]
    extra = [{"title": t, "markdown": m} for t, m in extra]
    h = sha256_text(json.dumps({"gate": gate, "rows": rows_, "tables": extra}, sort_keys=True))
    return {"gate": gate, "item": item, "rows": rows_, "tables": extra, "hash": h, "computed_at": now()}


def evidence_markdown(ev: dict) -> str:
    out = ["| Check | Value |", "| --- | --- |"]
    out += [f"| {r['check']} | {r['value'].replace('|', '/')} |" for r in ev["rows"]]
    for t in ev["tables"]:
        out += ["", f"**{t['title']}**", "", t["markdown"]]
    out += ["", f"{EVIDENCE_MARK} `{ev['hash']}` · computed {ev['computed_at']} · every value above was computed by the engine"]
    return "\n".join(out)


def evidence_into_packet(text: str, block: str) -> str:
    """Replace the body of the packet's `## Evidence` section with the rendered block, keeping any `Note:` lines an
    agent added beneath the previous render (annotation is allowed; editing a value is not)."""
    m = re.search(r"^## Evidence[^\n]*\n", text, re.M)
    if not m:
        raise UserError("packet has no '## Evidence' section")
    start = m.end()
    nxt = re.search(r"^## ", text[start:], re.M)
    end = start + nxt.start() if nxt else len(text)
    old = text[start:end]
    notes = [line for line in old.splitlines() if line.strip().startswith("Note:")]
    comments = re.findall(r"<!--.*?-->", old, re.S)
    body = "\n".join(comments + [block] + notes).strip("\n")
    return text[:start] + body + "\n\n" + text[end:].lstrip("\n")


def evidence_hash_in(text: str) -> str:
    m = re.search(re.escape(EVIDENCE_MARK) + r" `([0-9a-f]{64})`", text)
    return m.group(1) if m else ""


# ----------------------------------------------------------------------------- hook guards (pure functions over hook input)
def deny(reason: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}


def role_of(agent_type: str | None) -> str:
    return (agent_type or "").split(":")[-1]


def guard_agent(repo: Repo, hook: dict) -> dict | None:
    """PreToolUse on Agent: the role must belong to the current stage; the previous gate must be decided; build needs doctor."""
    role = role_of((hook.get("tool_input") or {}).get("subagent_type"))
    if not role:
        return None
    if not (repo.engine.root / "agents" / f"{role}.md").exists():
        return None  # not a concordia role (e.g. Explore); other rules apply
    item = repo.current
    if not item:
        return deny("No active work item. Run /concordia:start or /concordia:resume first.")
    st = derive(repo, item)
    kind = st.get("kind")
    if not kind:
        return deny(f"{item} has no item.created event; the ledger is incomplete")
    esc = st.get("escalation")
    if esc and esc.get("decision") == "reject":
        return deny(f"{item} was stopped when the owner rejected its escalation: {esc.get('note', '')}")
    if esc:
        return deny(f"{item} is escalated ({esc['reason']}); nothing runs until the owner answers ESCALATION.md with "
                    f"/concordia:gate approve|reject {item} escalation \"<note>\"")
    prof = repo.engine.profile(kind)
    facts = conditions(repo, item)
    stage = st.get("stage")
    # which stage is this role allowed in?
    if stage and st.get("stage_status") == "in_progress":
        target = stage_by_name(prof, stage)                      # re-spawn within the running stage
    elif st.get("loop_target"):
        target = stage_by_name(prof, st["loop_target"])          # a loop re-enters an earlier stage
    elif stage and st["gates"].get((stage_by_name(prof, stage) or {}).get("gate", ""), {}).get("status") == "reject":
        target = stage_by_name(prof, stage)                      # a rejected gate re-runs its stage
    else:
        target = next_stage(prof, facts, stage)
    if target is None:
        return deny(f"{item} has no next stage (completed or escalated)")
    allowed = allowed_roles(prof, facts, target)
    if role not in allowed:
        return deny(f"{role} is not part of the {target['name']} stage of a {kind}; allowed now: {', '.join(sorted(allowed))}")
    if st.get("stage_status") != "in_progress" and target["name"] != stage:
        pass  # the lead appends stage.entered after this spawn is allowed; the guard does not require it first
    # gate before this stage (not when re-running a stage after its own gate was rejected)
    if st.get("stage_status") != "in_progress" and target["name"] != stage:
        g = gate_before(prof, facts, target["name"])
        if g:
            gs = st["gates"].get(g, {})
            if not gs.get("status", "").startswith("approve"):
                return deny(f"gate '{g}' is not approved for {item}; request it and wait for /concordia:gate")
            pending = st.get("pending_gate")
            if pending:
                return deny(f"gate '{pending['gate']}' is pending; the lead must wait for the decision")
        if st.get("escalation"):
            return deny(f"{item} is escalated ({st['escalation']['reason']}); the owner must decide before any stage runs")
    if target["name"] == "build" and not facts["doctor_green"] and kind not in ("inception", "discovery", "chore"):
        return deny("readiness is not green for this tree; run /concordia:doctor before a build stage")
    # loop budget
    if st.get("loop_target") and stage:
        key = f"{stage}_to_{st['loop_target']}"
        if st["loops"].get(key, 0) > int(prof.get("loops", {}).get(key, 99)):
            return deny(f"loop budget {key} exhausted ({st['loops'][key]} of {prof.get('loops', {}).get(key)}); write ESCALATION.md and raise escalation")
    g_cur = (stage_by_name(prof, stage) or {}).get("gate") if stage else None
    if g_cur and st["gates"].get(g_cur, {}).get("status") == "reject" and target["name"] == stage:
        rejects = sum(1 for ev in ledger_read(repo, item) if ev["event"] == "gate.decided" and ev["data"].get("gate") == g_cur and ev["data"].get("decision") == "reject")
        if rejects > int(prof.get("loops", {}).get("gate_reject", 99)):
            return deny(f"gate {g_cur} rejected {rejects} times; escalate instead of re-running")
    # conditional agent in stage
    for a in target.get("agents", []):
        if a["role"] == role and not evaluate(a.get("when"), facts):
            return deny(f"{role} is conditional in {target['name']} and its condition is false for {item}")
    return None


def guard_budget(repo: Repo, hook: dict) -> dict | None:
    role = role_of((hook.get("tool_input") or {}).get("subagent_type"))
    item = repo.current
    if not role or not item or not (repo.engine.root / "agents" / f"{role}.md").exists():
        return None
    st = derive(repo, item)
    if not st.get("kind"):
        return None
    budget = repo.quality_bar_budget(st["kind"], st.get("size") or computed_size(repo, item))
    spent = st["cost"]["budget_tokens"]
    stage = st.get("stage") or "frame"
    expected = _expected_stage_cost(repo, st["kind"], stage, budget["per_stage"], exclude=item)
    if spent + expected > budget["per_item"] and st["gates"].get("budget", {}).get("status", "").startswith("approve") is False:
        return deny(f"budget: spent {spent} + expected {expected} for {stage} exceeds item budget {budget['per_item']} tokens; "
                    f"request the budget gate (/concordia:gate approve {item} budget \"raise to N\")")
    return None


def _expected_stage_cost(repo: Repo, kind: str, stage: str, default: int, exclude: str | None = None) -> int:
    """The repo's median budgeted cost of one attempt at this stage, over items of this kind (not `exclude`), once there
    are three attempts; `default` before that."""
    per_attempt: dict[tuple[str, Any], int] = {}
    for other in repo.items():
        if other == exclude:
            continue
        events = ledger_read(repo, other)
        if next((e["data"].get("kind") for e in events if e["event"] == "item.created"), None) != kind:
            continue
        for ev in events:
            t = event_tokens(ev["data"]) if ev["event"] == "stage.cost" and ev["data"].get("stage") == stage else None
            if t is not None:
                key = (other, ev["data"].get("loop", 1))
                per_attempt[key] = per_attempt.get(key, 0) + budget_tokens(t)
    samples = list(per_attempt.values())
    if len(samples) >= 3:
        samples.sort()
        return samples[len(samples) // 2]
    return default


DEFAULT_BRANCHES = ("main", "master")
PUSH_OPTS_WITH_VALUE = ("-o", "--push-option", "--repo", "--receive-pack", "--exec")


def pushes_force(cmd: str) -> bool:
    """Whether any `git push` in the command forces: `--force`, `--force-with-lease`, `-f` alone or among short flags,
    or a `+` refspec. Case-sensitive and read from the push's own arguments, so `git commit -F -` beside a push is not one."""
    for m in re.finditer(r"\bgit\s+push\b([^;&|\n]*)", cmd):
        for tok in m.group(1).split():
            if tok.startswith("--force") or (re.fullmatch(r"-[A-Za-z]+", tok) and "f" in tok) or \
                    (tok.startswith("+") and len(tok) > 1):
                return True
    return False


def pushes_default_branch(cmd: str, current: str) -> bool:
    """Whether any `git push` in a shell command can update main or master. Options are skipped wherever they stand
    (`git push -u origin main` names main as much as `git push origin main`); the first other word is the remote and
    the rest are refspecs, whose destination is the part after `:`. `HEAD` and a push without refspecs mean the
    current branch; `--all` and `--mirror` push every branch."""
    for m in re.finditer(r"\bgit\s+push\b([^;&|\n]*)", cmd):
        words, skip = [], False
        for tok in m.group(1).split():
            if skip:
                skip = False
            elif tok in ("--all", "--mirror"):
                return True
            elif tok in PUSH_OPTS_WITH_VALUE:
                skip = True
            elif not tok.startswith("-") and not re.match(r"\d*[<>]", tok):
                words.append(tok.strip("'\""))
        refspecs = words[1:]
        if not refspecs and current in DEFAULT_BRANCHES:
            return True
        for spec in refspecs:
            dst = spec.lstrip("+").split(":")[-1].removeprefix("refs/heads/")
            if (current if dst == "HEAD" else dst) in DEFAULT_BRANCHES:
                return True
    return False


def shell_writes(low: str) -> bool:
    """Whether a lower-cased shell command contains a write: an output redirection or a command that changes files.
    Forms that cannot write a file are removed first: duplicating or closing a descriptor (`2>&1`, `>&2`), a redirect
    to /dev/null, and an email address in angle brackets at the end of a line (a commit trailer)."""
    low = re.sub(r"\d*>&[\d-]", " ", low)
    low = re.sub(r"(&|\d)?>>?\s*/dev/null\b", " ", low)
    low = re.sub(r"<[^<>\s]+@[^<>\s]+>(?=[ \t]*(?:$|['\"]))", " ", low, flags=re.M)
    return bool(re.search(r"(>|\btee\b|sed\s+-i|\brm\b|\bmv\b|\btruncate\b|\bcp\b)", low))


def guard_bash(repo: Repo, hook: dict) -> dict | None:
    cmd = ((hook.get("tool_input") or {}).get("command") or "").strip()
    if not cmd:
        return None
    low = cmd.lower()
    # git safety
    if pushes_force(cmd):
        return deny("force push is never allowed")
    here = git(Path(hook["cwd"]), "rev-parse", "--abbrev-ref", "HEAD") if hook.get("cwd") and Path(hook["cwd"]).is_dir() else ""
    if re.search(r"\bgit\s+push\b", low) and pushes_default_branch(cmd, here or git(repo.root, "rev-parse", "--abbrev-ref", "HEAD")):
        return deny("pushing to the default branch is never allowed; work happens on the item branch and merges through a PR")
    if "--no-verify" in low:
        return deny("--no-verify bypasses hooks; not allowed")
    if re.search(r"\bgit\s+reset\s+--hard\b", low) or re.search(r"\bgit\s+checkout\s+--\s+\.", low):
        return deny("destructive git reset/checkout is not allowed; commit or stash deliberately")
    if re.search(r"\brm\s+-[a-z]*r[a-z]*\s", low):
        for tok in cmd.split()[2:]:
            if tok in ("/", "~", ".", "..", "*", "./", "../") or tok.rstrip("/") == str(repo.root) or ".." in tok:
                return deny("recursive delete of the repo, its parents or home is not allowed")
    # ledger integrity
    if "ledger.jsonl" in low and shell_writes(low):
        return deny("ledger.jsonl is append-only through `concordia ledger append`")
    if re.search(r"concordia\s+ledger\s+gate\b", low) or re.search(r"ledger\s+append.*(gate\.decided|action\.executed)", low):
        return deny("gate decisions and executed actions are recorded only by the owner (/concordia:gate) or CI")
    if "state.json" in low and shell_writes(low):
        return deny("state.json is derived; run `concordia ledger derive`")
    if "project.yaml" in low and shell_writes(low):
        return deny("docs/concordia/project.yaml holds the owner's settings; only the owner changes it")
    if re.search(r"concordia\s+complete\b", low) and hook.get("agent_type") and role_of(hook.get("agent_type")) != "lead":
        return deny("only the lead finishes an item (`concordia complete`)")
    # episodic memory: the engine writes it at stage boundaries; agents reach it only through the MCP tools their role
    # lists, so a judging role cannot read another role's briefing and nobody rolls memory back by hand
    if re.search(r"(?<![\w./-])agent-memory\s+\w", low) or "memory.db" in low:
        return deny("the agent-memory CLI and its database are the engine's; use the memory MCP tools your role has")
    # capability contract
    cmds = repo.capabilities.get("commands") or {}
    for name, spec in cmds.items():
        if isinstance(spec, str):
            spec = {"cmd": spec}
        raw = (spec.get("cmd") or "").strip()
        if spec.get("ci_only") and (re.search(rf"concordia\s+cap\s+run\s+{re.escape(name)}\b", low) or (raw and raw.lower() in low)):
            if os.environ.get("CONCORDIA_CI") != "1":
                return deny(f"'{name}' is ci_only; request it with `concordia ledger append <ID> action.requested` and let the workflow run it")
        if raw and not low.startswith("concordia") and (low == raw.lower() or low.startswith(raw.lower() + " ")):
            return deny(f"run the stack through the contract: `concordia cap run {name}`")
    return None


def guard_path(repo: Repo, hook: dict) -> dict | None:
    tool = hook.get("tool_name") or ""
    ti = hook.get("tool_input") or {}
    path = ti.get("file_path") or ti.get("path") or ti.get("notebook_path")
    if not path:
        return None
    rel, wt = checkout_rel(repo, path)
    if tool == "Read":
        if match_any(rel, [".env", ".env.*", "**/secrets/**"]) or rel.endswith((".pem", ".key")):
            return deny(f"{rel} may hold secrets and is never read by an agent")
        return None
    if match_any(rel, repo.protected_paths):
        return deny(f"{rel} is a protected path")
    role = role_of(hook.get("agent_type"))
    if role in DOCS_ONLY_ROLES and not rel.startswith("docs/concordia/"):
        return deny(f"the {role} writes only under docs/concordia/; {rel} is a builder's to change")
    item = repo.current
    if not item:
        return None
    st = derive(repo, item)
    kind, stage = st.get("kind"), st.get("stage")
    if rel.startswith("docs/concordia/baseline/") and kind not in ("inception", "discovery"):
        return deny("the baseline changes only through a proposal and the baseline gate")
    if rel.startswith(f"docs/concordia/work/{item}/"):
        name = rel.split("/", 4)[-1]
        if name == "00-ask.md":
            return deny("00-ask.md is the owner's words and is never edited")
        judges = "|".join(sorted(JUDGING_ROLES))
        if name == "50-verify.md" or re.fullmatch(rf"evidence/[a-z-]+-({judges})\.md", name) or (
                name == "60-review.md" and (role in JUDGING_ROLES or not stage or kind not in KINDS
                                            or role not in allowed_roles(repo.engine.profile(kind), conditions(repo, item),
                                                                         stage_by_name(repo.engine.profile(kind), stage) or {}))):
            return deny(f"{name} holds a judge's output, which the engine writes from the judge's final message; "
                        "no agent edits it")
        if stage and kind in KINDS:
            prof = repo.engine.profile(kind)
            s = stage_by_name(prof, stage) or {}
            outputs = s.get("output") or []
            outputs = [outputs] if isinstance(outputs, str) else outputs
            allowed_prefixes = ("gates/", "evidence/", "ESCALATION.md", "adr/", "proposals/")
            if name.startswith(allowed_prefixes) or any(fnmatch.fnmatch(name, o) for o in outputs):
                pass
            elif re.match(r"\d0-", name):
                return deny(f"{name} belongs to another stage; the {stage} stage writes {', '.join(outputs)}")
    if wt is not None and stage == "build":
        problem = track_boundary(repo, item, wt, rel)
        if problem:
            return deny(problem)
    return None


def plan_tracks(repo: Repo, item: str) -> dict[str, list[str]]:
    """The plan's tracks: number → file-set globs."""
    plan = repo.artifact(item, "30-plan.md")
    return {col(r, "track"): [g.strip("` ") for g in col(r, "file set").split(",") if g.strip()]
            for r in rows(table_under(plan, "Tracks")) if col(r, "track")}


def track_boundary(repo: Repo, item: str, wt: Path, rel: str) -> str | None:
    """A builder's own worktree belongs to one track: the one whose file set holds the first file written there (the
    build log is every track's). From then on every write there stays in that set. The binding is kept in the
    engine's scratch directory, so a resumed builder in the same worktree is held to the same track."""
    tracks = plan_tracks(repo, item)
    shared = f"docs/concordia/work/{item}/40-build.md"
    if not tracks or rel == shared:
        return None
    store = cache_dir(repo) / "tracks.json"
    bound = read_json(store, {}) or {}
    key = f"{item} {wt}"
    track = bound.get(key)
    if track is None:
        hits = [t for t, globs in tracks.items() if match_any(rel, globs)]
        if len(hits) == 1:
            bound[key] = hits[0]
            write_json(store, bound)
            return None
        where = "no track's file set" if not hits else f"the file sets of tracks {', '.join(hits)}"
        return f"{rel} is in {where}; a builder writes only its own track's files. Stop and report a plan defect"
    globs = tracks.get(track)
    if globs is None:
        return f"this worktree was track {track}'s, which the plan no longer has; stop and report a plan defect"
    if not match_any(rel, globs):
        return (f"{rel} is outside track {track}'s file set ({', '.join(globs + [shared])}). This worktree belongs to track "
                f"{track}: stop and report, so the lead gives that file's task to a builder of its own track, or records a "
                "plan defect if it belongs to none")
    return None


# Judging roles hold no Edit or Write (invariant 6). Their report is their output, and the engine writes it: handback-guard
# when the role hands the report back (SubagentHandback, auto mode), else artifact-guard at SubagentStop from its final
# message, before it checks the stage's outputs. It goes to a reviewer's section of the review file, the verifier's
# whole verification file, or, in a stage that has no place for the role, evidence/<stage>-<role>.md. A judge never writes
# another judge's section; to the sections no judge owns (re-check log, observations) it can only add lines.
JUDGE_SECTIONS = {"code-reviewer": "Code review", "security-reviewer": "Security review", "design-reviewer": "Design review"}
_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


HANDBACK_TOOL = "SubagentHandback"


def final_message(hook: dict) -> str:
    """A subagent's report. In auto mode Claude Code (2.1.271 and later) has a subagent deliver it as the `message` of a
    SubagentHandback call, and `last_assistant_message` then holds only the closing text after it, if any. So the report
    is: the call's input, when the hook is on that call; else the last hand-back in the subagent's transcript that was
    not refused; else `last_assistant_message`; else the transcript's last closing message (one that calls no tool)."""
    if hook.get("tool_name") == HANDBACK_TOOL:
        msg = (hook.get("tool_input") or {}).get("message")
        return msg if isinstance(msg, str) else ""
    kind, text = transcript_report(hook.get("agent_transcript_path"))
    if kind == "handback":
        return text
    msg = hook.get("last_assistant_message")
    if isinstance(msg, str) and msg.strip():
        return msg
    return text


def transcript_report(path: str | None) -> tuple[str, str]:
    """The last report in a subagent's transcript: ("handback", message) for a SubagentHandback call whose result is not
    an error, ("text", text) for an assistant message that calls no tool, or ("", "") for none. Remarks made on the way,
    in a message that goes on to call a tool, are never the report."""
    if not path or not Path(path).is_file():
        return "", ""
    order: list[str] = []
    blocks: dict[str, list] = {}
    refused: set[str] = set()
    for n, line in enumerate(Path(path).read_text(encoding="utf-8", errors="ignore").splitlines()):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        m = e.get("message") if isinstance(e, dict) else None
        if not isinstance(m, dict):
            continue
        content = m.get("content")
        content = [{"type": "text", "text": content}] if isinstance(content, str) else [
            b for b in content or [] if isinstance(b, dict)]
        if e.get("type") == "assistant" and m.get("role") == "assistant":
            key = m.get("id") or f"_{n}"
            if key not in blocks:
                order.append(key)
                blocks[key] = []
            blocks[key] += content
        elif m.get("role") == "user":
            refused |= {b.get("tool_use_id") for b in content if b.get("type") == "tool_result" and b.get("is_error")}
    last = ("", "")
    for key in order:
        calls = [b for b in blocks[key] if b.get("type") == "tool_use"]
        handed = [b for b in calls if b.get("name") == HANDBACK_TOOL and b.get("id") not in refused]
        msg = (handed[-1].get("input") or {}).get("message") if handed else None
        if isinstance(msg, str) and msg.strip():
            last = ("handback", msg)
        elif not calls:
            text = "\n".join(b.get("text", "") for b in blocks[key] if b.get("type") == "text")
            if text.strip():
                last = ("text", text)
    return last


def _outside_comments(lines: list[str]) -> list[bool]:
    """For each line, whether it lies outside an HTML comment, so a heading inside a template's guidance is ignored."""
    out, inside = [], False
    for line in lines:
        out.append(not inside and not line.lstrip().startswith("<!--"))
        if "<!--" in line and "-->" not in line.split("<!--", 1)[1]:
            inside = True
        elif inside and "-->" in line:
            inside = False
    return out


def _section_span(lines: list[str], heading: str) -> tuple[int, int] | None:
    """[start, end) of the level-2 section `## heading` (case-insensitive), ending at the next heading of level 1 or 2."""
    ok = _outside_comments(lines)
    start = None
    for i, line in enumerate(lines):
        m = _HEADING.match(line)
        if not m or not ok[i]:
            continue
        if start is None:
            if len(m.group(1)) == 2 and m.group(2).lower() == heading.lower():
                start = i
        elif len(m.group(1)) <= 2:
            return start, i
    return (start, len(lines)) if start is not None else None


def _unfence(lines: list[str]) -> list[str]:
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines[:-1] if lines and lines[-1].strip().startswith("```") else lines


def judge_output(repo: Repo, item: str, st: dict, stage: dict, roles: set[str], role: str, hook: dict) -> list[str]:
    """Write a judging role's report where its output belongs. Returns problems (the role answers again)."""
    msg = final_message(hook)
    if not msg.strip():
        return [f"the {role} has no Write: make your output your report (the message you hand back, or your final "
                f"message), and the engine saves it"]
    outputs = stage_outputs(repo, item, stage)
    loop = st["attempt"].get(stage["name"], 1)
    heading = JUDGE_SECTIONS.get(role)
    for o, p in outputs:
        tpl = repo.engine.root / "templates" / "work" / o
        if not (heading and tpl.exists() and _section_span(tpl.read_text(encoding="utf-8").splitlines(), heading)):
            continue
        lines = msg.splitlines()
        span = _section_span(lines, heading)
        if span is None:
            return [f"{o}: make your section your report, from its `## {heading}` heading to its VERDICT line; the "
                    f"engine writes it into {o}"]
        new = _unfence(lines[span[0]:span[1]])
        tpl_text = tpl.read_text(encoding="utf-8")
        # sections no judge owns (a re-check log, observations) are shared: each judge's new lines are appended
        shared = [h for lvl, h in headings(tpl_text) if lvl == 2 and h not in JUDGE_SECTIONS.values()]
        with file_lock(p):
            # a new file starts from the template without its placeholder verdicts, so a section no judge has written
            # yet never reads as a verdict
            md = p.read_text(encoding="utf-8") if p.exists() else re.sub(
                r"(?m)^VERDICT:.*\n", "", tpl_text.replace("{{ID}}", item).replace("{{n}}", str(loop)))
            have = md.splitlines()
            old = _section_span(have, heading)
            have = have[:old[0]] + new + [""] + have[old[1]:] if old else have + [""] + new
            for h in shared:
                theirs, mine = _section_span(lines, h), _section_span(have, h)
                if not theirs or not mine:
                    continue
                present = {ln.strip() for ln in have[mine[0]:mine[1]]}
                add = [ln for ln in _unfence(lines[theirs[0] + 1:theirs[1]]) if ln.strip() and ln.strip() not in present]
                end = mine[1]
                while end > mine[0] + 1 and not have[end - 1].strip():
                    end -= 1
                have = have[:end] + add + have[end:]
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("\n".join(have).rstrip("\n") + "\n", encoding="utf-8")
        return []
    if len(outputs) == 1 and roles == {role}:
        o, p = outputs[0]
        lines = msg.splitlines()
        first = next((i for i, line in enumerate(lines) if line.startswith("<!-- concordia:")), None)
        if first is None:
            return [f"{o}: make the whole file your report, from its first line `<!-- concordia: ...`; the engine "
                    f"writes it"]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(_unfence(lines[first:])) + "\n", encoding="utf-8")
        return []
    ev = repo.item_dir(item) / "evidence" / f"{stage['name']}-{role}.md"
    if not re.search(r"(?m)^VERDICT:", msg):
        # every judge's report ends with a verdict; without one, what was captured is not the report
        return [f"evidence/{ev.name}: what reached the engine has no VERDICT line, so it is not your report; make your "
                f"whole report, through its VERDICT line, the message you hand back or your final message"]
    ev.parent.mkdir(parents=True, exist_ok=True)
    ev.write_text(msg.strip() + "\n", encoding="utf-8")
    return []


class file_lock:
    """An exclusive lock beside `path` (portable: an O_EXCL lock file), for writers that may run in parallel, such as
    two reviewers stopping at once. A lock older than two minutes is taken as left by a killed hook."""

    def __init__(self, path: Path, timeout: float = 30.0):
        self.lock, self.timeout = path.with_name(f".{path.name}.lock"), timeout

    def __enter__(self) -> "file_lock":
        self.lock.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.monotonic() + self.timeout
        while True:
            try:
                os.close(os.open(self.lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return self
            except FileExistsError:
                try:
                    if time.time() - self.lock.stat().st_mtime > 120:
                        self.lock.unlink(missing_ok=True)
                        continue
                except FileNotFoundError:
                    continue
                if time.monotonic() > deadline:
                    raise UserError(f"{self.lock.name[1:-5]} is locked by another writer ({self.lock})")
                time.sleep(0.05)

    def __exit__(self, *exc: object) -> None:
        self.lock.unlink(missing_ok=True)


def stage_role(repo: Repo, hook: dict) -> tuple | None:
    """(item, state, stage, roles, role) when the hook's agent is a role of the current item's stage in progress."""
    role = role_of(hook.get("agent_type"))
    item = repo.current
    if not role or not item or not (repo.engine.root / "agents" / f"{role}.md").exists():
        return None
    st = derive(repo, item)
    if not st.get("kind") or st.get("stage_status") != "in_progress":
        return None
    prof = repo.engine.profile(st["kind"])
    s = stage_by_name(prof, st["stage"]) or {}
    roles = allowed_roles(prof, conditions(repo, item), s)
    return (item, st, s, roles, role) if role in roles else None


def handback_mark(repo: Repo, hook: dict) -> Path | None:
    """Where handback-guard notes that it wrote this agent's report, so artifact-guard does not write it again from a
    transcript that may not hold the hand-back yet (Claude Code writes transcripts asynchronously)."""
    agent = re.sub(r"[^A-Za-z0-9_.-]", "_", str(hook.get("agent_id") or ""))
    return cache_dir(repo) / "handback" / agent if agent.strip("._") else None


def guard_handback(repo: Repo, hook: dict) -> dict | None:
    """PreToolUse on SubagentHandback: a judging role's report is its output. The engine writes it where it belongs
    before the report is delivered, and refuses a report it cannot place, so the role hands back a corrected one."""
    if role_of(hook.get("agent_type")) not in JUDGING_ROLES:
        return None
    ctx = stage_role(repo, hook)
    if not ctx:
        return None
    item, st, s, roles, role = ctx
    problems = judge_output(repo, item, st, s, roles, role, hook)
    if problems:
        return deny("Your report was not delivered. " + "; ".join(problems) + ". Hand back the corrected report.")
    mark = handback_mark(repo, hook)
    if mark:
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text(json.dumps({"item": item, "stage": s.get("name"), "role": role,
                                    "sha256": sha256_text(final_message(hook))}) + "\n", encoding="utf-8")
    return None


def stop_artifacts(repo: Repo, hook: dict) -> list[str]:
    """SubagentStop: the stage's outputs exist and pass their checks. Returns problems (exit 2 if any). A judging
    role's output is first written from its report, unless handback-guard already wrote it."""
    ctx = stage_role(repo, hook)
    if not ctx:
        return []
    item, st, s, roles, role = ctx
    mark = handback_mark(repo, hook)
    if role in JUDGING_ROLES and not (mark and mark.exists()):
        problems = judge_output(repo, item, st, s, roles, role, hook)
        if problems:
            return problems
    problems = []
    # a builder in a worktree of its own wrote its outputs there; the lead merges them into the item branch later
    root = None if role in JUDGING_ROLES else linked_worktree(repo, hook.get("cwd") or repo.root)
    for o, p in stage_outputs(repo, item, s, root):
        if len(roles) > 1 and (not p.exists() or untouched_template(repo, p)):
            continue  # another agent of this stage writes it; stage_exit_check is the backstop
        for pr in artifact_check(repo, p, item):
            problems.append(f"{o}: {pr}")
    if "trace-coverage" in (s.get("checks") or []):
        problems += trace_matrix(repo, item)["gaps"]
    return problems


def stage_outputs(repo: Repo, item: str, stage: dict, root: Path | None = None) -> list[tuple[str, Path]]:
    outputs = stage.get("output") or []
    outputs = [outputs] if isinstance(outputs, str) else outputs
    docs = root / "docs" / "concordia" if root else repo.docs
    return [(o, docs / o if o.startswith("baseline/") else docs / "work" / item / o) for o in outputs if "*" not in o]


def untouched_template(repo: Repo, path: Path) -> bool:
    """True when the file is still the template init seeded (nobody has written it yet)."""
    if path.suffix in (".yaml", ".yml"):
        tpl = repo.engine.root / "templates" / "baseline" / path.name
        return tpl.exists() and tpl.read_bytes() == path.read_bytes()
    kind = template_marker(path.read_text(encoding="utf-8", errors="ignore")).get("kind")
    for cand in repo.engine.root.glob("templates/**/*.md"):
        if template_marker(cand.read_text(encoding="utf-8")).get("kind") == kind:
            return cand.read_bytes() == path.read_bytes()
    return False


def stage_exit_check(repo: Repo, item: str, stage_name: str) -> list[str]:
    """Before stage.exited is recorded: every output of the stage exists and passes its check. The CLI refuses the
    append on a problem, so the lead cannot leave a stage with a missing or broken artifact."""
    st = derive(repo, item)
    if st.get("kind") not in KINDS:
        return []
    s = stage_by_name(repo.engine.profile(st["kind"]), stage_name)
    if not s:
        return [f"unknown stage {stage_name}"]
    problems = []
    for o, p in stage_outputs(repo, item, s):
        if not p.exists():
            problems.append(f"{o}: missing")
        elif untouched_template(repo, p):
            problems.append(f"{o}: still the unfilled template")
        else:
            problems += [f"{o}: {pr}" for pr in artifact_check(repo, p, item)]
    if "trace-coverage" in (s.get("checks") or []):
        problems += trace_matrix(repo, item)["gaps"]
    return problems


def stop_tests(repo: Repo, hook: dict) -> list[str]:
    """SubagentStop for builders: test-changed (or test) then lint must pass in the agent's cwd."""
    role = role_of(hook.get("agent_type"))
    if role not in ("implementer", "scaffolder", "test-engineer"):
        return []
    cwd = checkout_root(repo, hook.get("cwd"))
    cmds = repo.capabilities.get("commands") or {}
    counter = cache_dir(repo) / "stop-counter.json"
    counts = read_json(counter, {}) or {}
    aid = hook.get("agent_id", role)
    problems = []
    for name in (["test-changed"] if "test-changed" in cmds else ["test"]) + ["lint"]:
        if name not in cmds:
            continue
        try:
            cp = cap_run(repo, name, cwd=cwd, capture=True)
        except UserError as e:
            problems.append(str(e))
            continue
        if cp.returncode != 0:
            tail = "\n".join((cp.stdout + cp.stderr).splitlines()[-40:])
            problems.append(f"`{name}` failed (exit {cp.returncode}). Fix before stopping:\n{tail}")
    if problems:
        counts[aid] = counts.get(aid, 0) + 1
        write_json(counter, counts)
        if counts[aid] > 3:
            return []  # let it stop; the lead sees red in 40-build.md and escalates
    return problems


def task_done(repo: Repo, hook: dict) -> list[str]:
    subject = hook.get("task_subject") or hook.get("subject") or ""
    m = re.search(r"\bT-(\d+)\b", subject)
    item = repo.current
    if not m or not item:
        return []
    tid = f"T-{m.group(1)}"
    plan = repo.artifact(item, "30-plan.md")
    test = next((col(r, "acceptance test") for r in rows(table_under(plan, "Tasks")) if col(r, "id") == tid), "")
    cmds = repo.capabilities.get("commands") or {}
    where = checkout_root(repo, hook.get("cwd"))
    try:
        if test and "test-one" in cmds:
            cp = cap_run(repo, "test-one", env={"TEST": test}, cwd=where, capture=True)
        elif "test-changed" in cmds:
            cp = cap_run(repo, "test-changed", cwd=where, capture=True)
        else:
            cp = cap_run(repo, "test", cwd=where, capture=True)
    except UserError as e:
        return [str(e)]
    if cp.returncode != 0:
        return [f"{tid} cannot complete: its test is red\n" + "\n".join((cp.stdout + cp.stderr).splitlines()[-30:])]
    return []


def cost_meter(repo: Repo, hook: dict) -> dict | None:
    role = role_of(hook.get("agent_type"))
    item = repo.current
    if not item:
        return None
    if not role and (hook.get("hook_event_name") == "SubagentStop" or hook.get("agent_transcript_path")):
        return None   # an internal fork (an away summary, a prompt suggestion): no role, no transcript on disk
    st = derive(repo, item)
    path = hook.get("agent_transcript_path") or hook.get("transcript_path")
    offsets_file = cache_dir(repo) / "transcript-offsets.json"
    offsets = read_json(offsets_file, {}) or {}
    start = offsets.get(path, 0) if path and not hook.get("agent_transcript_path") else 0   # subagent transcripts are metered once, whole
    usage = transcript_usage(Path(path), start) if path else {"tokens": None, "reason": "no transcript path in hook input"}
    if path and usage.get("lines") is not None:
        offsets[path] = usage["lines"]
        write_json(offsets_file, offsets)
    if usage.get("tokens") is None and usage.get("parsed") == 0 and start > 0:
        return None  # nothing new on the lead transcript since the last metering
    prof = repo.engine.profile(st["kind"]) if st.get("kind") in KINDS else {"stages": []}
    s = stage_by_name(prof, st.get("stage") or "") or {}
    data = {"stage": st.get("stage"), "loop": st["attempt"].get(st.get("stage"), 1), "agent": role or "lead", "model": usage.get("model"),
            "tier": s.get("tier"), "tokens": usage.get("tokens") or "unknown", "wall_s": usage.get("wall_s", 0),
            "tool_calls": None, "surface": "terminal", "reason": usage.get("reason")}
    return ledger_append(repo, item, "stage.cost", data)


# ----------------------------------------------------------------------------- CLI
def _print(obj: Any) -> None:
    print(json.dumps(obj, indent=2, sort_keys=True) if not isinstance(obj, str) else obj)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="concordia", description="Concordia engine CLI")
    ap.add_argument("--root", help="project root (default: detected)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init"); s.add_argument("--force-settings", action="store_true")
    s.add_argument("--solo", action="store_true", help="write github.protection: solo into docs/concordia/project.yaml")
    s = sub.add_parser("doctor"); s.add_argument("--quick", action="store_true")
    s = sub.add_parser("start"); s.add_argument("kind"); s.add_argument("item"); s.add_argument("--ask", required=True)
    s.add_argument("--size", default="auto"); s.add_argument("--parent")
    s = sub.add_parser("complete"); s.add_argument("item", nargs="?"); s.add_argument("--dry-run", action="store_true")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("status"); s.add_argument("--all", action="store_true"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("report"); s.add_argument("item"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("hash"); s.add_argument("path")
    s = sub.add_parser("profile"); s.add_argument("action", choices=["get", "check", "eval", "next"]); s.add_argument("arg", nargs="?")
    s = sub.add_parser("cap"); s.add_argument("action", choices=["run", "list"]); s.add_argument("name", nargs="?")
    s.add_argument("--env", action="append", default=[], help="VAR=value made available to the command (e.g. TEST=...)")
    s.add_argument("args", nargs=argparse.REMAINDER)
    s = sub.add_parser("ledger"); s.add_argument("action", choices=["append", "derive", "gate", "request", "verify", "read"])
    s.add_argument("item", nargs="?"); s.add_argument("event", nargs="?"); s.add_argument("--data", default="{}")
    s.add_argument("--item", dest="item_opt", help="item id (alternative to the positional)")
    s.add_argument("--decision"); s.add_argument("--gate"); s.add_argument("--note", default=""); s.add_argument("--surface", default="terminal")
    s.add_argument("--session", default=""); s.add_argument("--ref", default=""); s.add_argument("--packet"); s.add_argument("--actor", default="agent")
    s.add_argument("--privileged", action="store_true", help="allow action.executed; honoured only when CONCORDIA_CI=1")
    s.add_argument("--no-render", action="store_true", help="request: keep the packet's Evidence section as it is (not recommended)")
    s.add_argument("--no-run", action="store_true", help="request: do not run test/coverage commands for the evidence")
    s = sub.add_parser("artifact"); s.add_argument("action", choices=["check"]); s.add_argument("path"); s.add_argument("--item")
    s = sub.add_parser("packet"); s.add_argument("action", choices=["evidence"]); s.add_argument("item", nargs="?")
    s.add_argument("--gate", required=True, choices=list(EVIDENCE_GATES)); s.add_argument("--write", action="store_true", help="render into gates/GATE-<gate>.md")
    s.add_argument("--json", action="store_true"); s.add_argument("--no-run", action="store_true", help="do not run test/coverage commands; report them as not run")
    s = sub.add_parser("trace"); s.add_argument("action", choices=["matrix"]); s.add_argument("item"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("cost"); s.add_argument("item", nargs="?")
    s = sub.add_parser("hook"); s.add_argument("name", choices=["gate-guard", "budget-guard", "git-guard", "path-guard", "artifact-guard", "test-guard", "task-guard", "cost-meter"])
    s = sub.add_parser("upgrade"); s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("ci", help="checks the engine's workflows run between jobs")
    s.add_argument("action", choices=["check-push"]); s.add_argument("item")
    s.add_argument("--base", required=True); s.add_argument("--head", required=True)
    s = sub.add_parser("version")

    a = ap.parse_args(argv)
    try:
        if a.cmd == "version":
            print(ENGINE_VERSION); return 0
        repo = Repo(Path(a.root).resolve() if a.root else None)
        if a.cmd == "init":
            for line in cmd_init(repo, a.force_settings, a.solo):
                print(line)
            return 0
        if a.cmd == "doctor":
            r = doctor(repo, a.quick)
            print((repo.baseline / "readiness.md").read_text(encoding="utf-8"))
            return 0 if r["verdict"] == "green" else 1
        if a.cmd == "start":
            d = cmd_start(repo, a.kind, a.item, a.ask, a.size, a.parent)
            print(f"created {d}"); return 0
        if a.cmd == "complete":
            res = complete(repo, a.item or repo.current, dry_run=a.dry_run)
            if a.json:
                _print(res); return 0
            print(f"{res['item']}: {'would run' if res['dry_run'] else 'completed;'} {len(res['actions'])} on_complete action(s)")
            for r in res["actions"]:
                detail = {k: v for k, v in r.items() if k != "action"}
                print(f"  {r['action']}: " + "; ".join(f"{k} {', '.join(v) if isinstance(v, list) else v}" for k, v in detail.items()))
            return 0
        if a.cmd == "status":
            rows_ = [r for r in status(repo) if a.all or not r["completed"]]
            if a.json:
                _print(rows_); return 0
            print("| ID | kind | size | stage | waiting on | loops | tokens | est. $ | budget % |")
            print("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
            for r in rows_:
                print(f"| {r['id']} | {r['kind']} | {r['size']} | {r['stage']} | {r['waiting']} | {r['loops']} | {r['tokens']} | {r['usd']} | {r['budget_pct']} |")
            return 0
        if a.cmd == "report":
            r = report(repo, a.item)
            if a.json:
                _print(r); return 0
            st = r["state"]
            where = "completed" if st["completed"] else f"stage {st['stage']} ({st['stage_status']})"
            print(f"# {a.item} · {st['kind']} · size {st['size'] or computed_size(repo, a.item)} · {where}\n")
            print("## Timeline\n| stage | attempt | started | duration s |\n| --- | --- | --- | --- |")
            for t in r["timeline"]:
                print(f"| {t['stage']} | {t['attempt']} | {t['started']} | {t['duration_s']} |")
            print("\n## Gates\n| gate | event | ts | decision | note | surface |\n| --- | --- | --- | --- | --- | --- |")
            for g in r["gates"]:
                print(f"| {g['gate']} | {g['event']} | {g['ts']} | {g['decision'] or ''} | {g['note'] or ''} | {g['surface'] or ''} |")
            c = r["cost"]
            print(f"\n## Cost\ntokens {c['tokens']} · est. ${c['usd']} ({c['label']}, prices as of {c['prices_as_of']})")
            for stg, v in c["by_stage"].items():
                print(f"- {stg}: {v['tokens']} tokens over {v['attempts']} attempt(s)")
            print("\n## Trace matrix\n" + matrix_markdown(r["matrix"]))
            return 0
        if a.cmd == "hash":
            print(packet_hash(Path(a.path))); return 0
        if a.cmd == "profile":
            if a.action == "get":
                _print(repo.engine.profile(a.arg)); return 0
            if a.action == "check":
                bad = 0
                for k in ([a.arg] if a.arg else KINDS):
                    probs = profile_check(repo.engine, k)
                    bad += len(probs)
                    print(f"{k}: {'ok' if not probs else '; '.join(probs)}")
                return 0 if not bad else 1
            if a.action == "eval":
                _print(conditions(repo, a.arg or repo.current)); return 0
            if a.action == "next":
                item = a.arg or repo.current
                st = derive(repo, item); prof = repo.engine.profile(st["kind"]); facts = conditions(repo, item)
                nxt = next_stage(prof, facts, st["stage"] if st["stage_status"] == "exited" else None) if st["stage_status"] != "in_progress" else stage_by_name(prof, st["stage"])
                _print({"stage": nxt["name"] if nxt else None, "roles": sorted(stage_roles(nxt)) if nxt else [], "gate_before": gate_before(prof, facts, nxt["name"]) if nxt else None,
                        "model": repo.engine.model_for(nxt.get("tier", "execution")) if nxt else None}); return 0
        if a.cmd == "cap":
            if a.action == "list":
                _print(repo.capabilities.get("commands") or {}); return 0
            # argparse REMAINDER swallows options after the name; accept --env in either position.
            rest, env_pairs, it = [], list(a.env), iter(a.args)
            for x in it:
                if x == "--env":
                    env_pairs.append(next(it, ""))
                elif x.startswith("--env="):
                    env_pairs.append(x[len("--env="):])
                elif x != "--":
                    rest.append(x)
            env = dict(kv.split("=", 1) for kv in env_pairs if "=" in kv)
            cp = cap_run(repo, a.name, rest, env=env, cwd=checkout_root(repo, Path.cwd()))
            return cp.returncode
        if a.cmd == "ledger":
            if getattr(a, "item_opt", None):
                a.item = a.item_opt
            if a.action == "append":
                privileged = a.privileged and os.environ.get("CONCORDIA_CI") == "1"
                if a.privileged and not privileged:
                    raise UserError("--privileged is honoured only in CI (CONCORDIA_CI=1)")
                data = json.loads(a.data)
                if a.event == "stage.exited" and data.get("stage"):
                    probs = stage_exit_check(repo, a.item, data["stage"])
                    if probs:
                        raise UserError(f"stage {data['stage']} cannot exit:\n  " + "\n  ".join(probs))
                ev = ledger_append(repo, a.item, a.event, data, actor=a.actor, privileged=privileged)
                print(f"appended seq {ev['seq']} {ev['event']}"); return 0
            if a.action == "derive":
                _print(derive(repo, a.item or repo.current)); return 0
            if a.action == "read":
                _print(ledger_read(repo, a.item or repo.current)); return 0
            if a.action == "verify":
                probs = ledger_verify(repo, a.item or repo.current)
                print("ok" if not probs else "\n".join(probs)); return 0 if not probs else 1
            if a.action == "request":
                ev = gate_request(repo, a.item, a.gate, Path(a.packet) if a.packet else repo.item_dir(a.item) / "gates" / f"GATE-{a.gate}.md",
                                  render=not a.no_render, run=not a.no_run)
                print(f"requested gate {a.gate}: packet {ev['data']['packet_hash'][:12]}"
                      + (f", evidence {ev['data']['evidence_hash'][:12]}" if ev['data'].get('evidence_hash') else ", evidence not rendered")); return 0
            if a.action == "gate":
                ev = gate_decide(repo, a.item, a.gate, a.decision, a.note, a.surface, a.ref or a.session)
                print(f"recorded {ev['event']} seq {ev['seq']} for packet {ev['data']['packet_hash'][:12]}"); return 0
        if a.cmd == "packet":
            item = a.item or repo.current
            if not item:
                raise UserError("no item given and no current item")
            ev = evidence(repo, item, a.gate, run=not a.no_run)
            if a.write:
                pk = repo.item_dir(item) / "gates" / f"GATE-{a.gate}.md"
                if not pk.exists():
                    raise UserError(f"{norm(pk, repo.root)} does not exist; write the packet from templates/gates/GATE.md first")
                pk.write_text(evidence_into_packet(pk.read_text(encoding="utf-8"), evidence_markdown(ev)), encoding="utf-8")
                print(f"evidence for {a.gate} written into {norm(pk, repo.root)} ({len(ev['rows'])} rows, hash {ev['hash'][:12]})")
                return 0
            _print(ev) if a.json else print(evidence_markdown(ev)); return 0
        if a.cmd == "artifact":
            probs = artifact_check(repo, Path(a.path), a.item or repo.current)
            print("ok" if not probs else "\n".join(probs)); return 0 if not probs else 1
        if a.cmd == "trace":
            m = trace_matrix(repo, a.item)
            _print(m) if a.json else print(matrix_markdown(m)); return 0
        if a.cmd == "cost":
            _print(cost_summary(repo, a.item or repo.current)); return 0
        if a.cmd == "ci":
            res = push_check(repo, a.item, a.base, a.head)
            _print(res)
            for p in res["problems"]:
                print(f"::error::{p}", file=sys.stderr)
            return 1 if res["problems"] else 0
        if a.cmd == "upgrade":
            diff = cmd_upgrade(repo, a.dry_run)
            _print(diff)
            if a.dry_run:
                return 0
            changed = diff["engine_files"].get("write", []) + diff["engine_files"].get("rewrite", [])
            print("lock rewritten" + (f"; engine files written: {', '.join(changed)}" if changed else ""))
            for rel in diff["engine_files"].get("keep", []):
                print(f"kept {rel}: you changed it, so apply the engine's version by hand (repo-template/{rel})")
            for rel in diff["by_tag"]:
                print(f"{rel} still clones the engine by tag: use `uses: ./.github/actions/concordia-engine` (see the engine's repo-template)")
            return 0
        if a.cmd == "hook":
            return run_hook(repo, a.name)
    except UserError as e:
        sys.stderr.write(f"concordia: {e}\n")
        return 1
    return 0


def run_hook(repo: Repo, name: str) -> int:
    hook = json.loads(sys.stdin.read() or "{}")
    if name in ("gate-guard", "budget-guard", "git-guard", "path-guard", "handback-guard"):
        fn = {"gate-guard": guard_agent, "budget-guard": guard_budget, "git-guard": guard_bash, "path-guard": guard_path,
              "handback-guard": guard_handback}[name]
        try:
            out = fn(repo, hook)
        except UserError as e:
            out = deny(f"guard error: {e}")
        if out:
            print(json.dumps(out))
        return 0
    if name in ("artifact-guard", "test-guard", "task-guard"):
        fn = {"artifact-guard": stop_artifacts, "test-guard": stop_tests, "task-guard": task_done}[name]
        try:
            problems = fn(repo, hook)
        except UserError as e:
            problems = [f"guard error: {e}"]
        if problems:
            sys.stderr.write("\n".join(problems) + "\n")
            return 2
        return 0
    if name == "cost-meter":
        try:
            cost_meter(repo, hook)
        except UserError as e:
            sys.stderr.write(f"cost-meter: {e}\n")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
