#!/usr/bin/env python3
"""Claude Code hook: artifact-guard. Reads the hook JSON on stdin and delegates to the engine (see bin/concordia_engine.py)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bin"))
from concordia_engine import Repo, UserError, run_hook  # noqa: E402
try:
    sys.exit(run_hook(Repo(), "artifact-guard"))
except UserError as e:
    # A guard that cannot evaluate must fail closed for PreToolUse (deny) and open for Stop hooks (allow).
    if "artifact-guard".endswith("guard") and "artifact-guard" in ("gate-guard", "budget-guard", "git-guard", "path-guard"):
        import json
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": f"concordia: {e}"}}))
    else:
        sys.stderr.write(f"concordia: {e}\n")
    sys.exit(0)
