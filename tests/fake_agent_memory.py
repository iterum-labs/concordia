#!/usr/bin/env python3
"""A stand-in for the agent-memory CLI in engine tests: `version` prints FAKE_MEMORY_VERSION (default 0.3.0);
`apply` appends the ops it receives to FAKE_MEMORY_LOG as one JSON line and answers like the real CLI.
FAKE_MEMORY_FAIL=1 makes every op fail."""
import json
import os
import sys

if sys.argv[1:2] == ["version"]:
    print(os.environ.get("FAKE_MEMORY_VERSION", "0.3.0"))
    sys.exit(0)
if sys.argv[1:2] == ["apply"]:
    ops = json.load(sys.stdin)["ops"]
    with open(os.environ["FAKE_MEMORY_LOG"], "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"cwd": sys.argv[3] if len(sys.argv) > 3 else None, "ops": ops}) + "\n")
    fail = os.environ.get("FAKE_MEMORY_FAIL") == "1"
    print(json.dumps({"project": "fake", "results": [{"op": o.get("op"), "ok": not fail, **({"error": "boom"} if fail else {})}
                                                     for o in ops]}))
    sys.exit(1 if fail else 0)
sys.exit(2)
