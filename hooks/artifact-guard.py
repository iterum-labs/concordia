#!/usr/bin/env python3
"""Claude Code hook: artifact-guard. Reads the hook JSON on stdin and delegates to the engine (see bin/concordia_engine.py)."""
import json, os, sys

NAME = "artifact-guard"
PRE_TOOL_USE = False  # PreToolUse guards fail closed; Stop and TaskCompleted hooks fail open, loudly

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bin"))
try:
    from concordia_engine import Repo, run_hook  # inside the try: a missing PyYAML or a broken engine is a failure too
    code = run_hook(Repo(), NAME)
except BaseException as e:  # noqa: BLE001 - any failure to evaluate, expected or not
    reason = f"concordia {NAME} could not evaluate: {type(e).__name__}: {e}"
    if PRE_TOOL_USE:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                "permissionDecisionReason": reason}}))
        sys.exit(0)
    sys.stderr.write(reason + "\n")
    sys.exit(1)
sys.exit(code)
