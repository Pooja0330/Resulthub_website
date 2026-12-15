#!/usr/bin/env python3
"""Merge this GitHub scan into the newest main before it is saved.

The phone and the laptop (India scanners) push notices to main while a GitHub
scan runs. Before this script, the scan's save step rebased with "-X theirs",
so GitHub's copy of the notices list replaced theirs and their notices
vanished on the next save.

This is a three-way merge. Usage, from the repo root after
`git reset --hard origin/main`:

    python checker/merge_newer_main.py OUT_DIR

OUT_DIR holds this scan's own output (results.json, state.json, status.json,
approved.json) and what main looked like when the scan started
(base-results.json, base-state.json). The scan's output is kept as is, and
anything another scanner added to main since the scan started is added to it.
Anything the scan itself removed stays removed.
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402  (same dedupe and file format as the checker)


def load(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def when(record):
    return str((record or {}).get("checked_at") or "")


def main(out):
    ours = load(out / "results.json", None)
    if not isinstance(ours, list) or not ours:
        raise SystemExit("this scan's results are missing or empty; not merging")
    base_ids = {item.get("id") for item in load(out / "base-results.json", [])}
    main_results = load("site/data/results.json", [])
    our_ids = {item.get("id") for item in ours}
    added = [item for item in main_results
             if item.get("id") not in base_ids and item.get("id") not in our_ids]
    results = check.dedupe_same_title_same_source(
        check.deduplicate_published_results(ours + added))
    if not results:
        raise SystemExit("merge produced an empty feed; not saving")

    state = load(out / "state.json", None)
    if not isinstance(state, dict):
        raise SystemExit("this scan's state.json is missing; not merging")
    base_state = load(out / "base-state.json", {})
    main_state = load("checker/state.json", {})
    for key in ("seen", "held_alerts", "pending_alerts"):
        merged = dict(state.get(key) or {})
        base_keys = set((base_state.get(key) or {}).keys())
        for entry_id, value in (main_state.get(key) or {}).items():
            if entry_id not in base_keys and entry_id not in merged:
                merged[entry_id] = value
        state[key] = merged
    health = dict(state.get("source_health") or {})
    for source_id, record in (main_state.get("source_health") or {}).items():
        if when(record) > when(health.get(source_id)):
            health[source_id] = record
    state["source_health"] = health
    state["held_for_review_count"] = len(state.get("held_alerts") or {})
    state["pending_alert_count"] = len(state.get("pending_alerts") or {})

    check.save_json("checker/state.json", state)
    check.save_json("site/data/results.json", results)
    check.save_json("site/results.json", results)
    # This scan's health snapshot and approvals queue are its own.
    for name, dest in (("status.json", "site/data/status.json"),
                       ("approved.json", "checker/approved.json")):
        if (out / name).exists():
            shutil.copyfile(out / name, dest)
    print(f"merged: kept {len(ours)} from this scan, added {len(added)} "
          f"from other scanners, {len(results)} in the feed")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
