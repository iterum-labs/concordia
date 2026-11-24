# docs/concordia

Managed by the Concordia engine. `baseline/` is canonical and owner-approved; `work/<ID>/` holds one folder per
work item with its numbered artifacts, gate packets and append-only `ledger.jsonl`; `proposals/` holds baseline
changes awaiting a gate; `engine.lock` pins the engine version; `project.yaml` holds the owner's settings (agents
cannot change it). Never edit a ledger or `state.json` by hand.
