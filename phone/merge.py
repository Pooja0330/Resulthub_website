#!/usr/bin/env python3
"""Merge the phone's scan (saved in ~/phone-out) into GitHub's newest data.

Keeps everything GitHub added and adds what only the phone found.
Run from inside ~/Resulthub_website after resetting to origin/main.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, "checker")
import check  # noqa: E402  (the repo's own checker: same dedupe and file format)

out = Path(sys.argv[1]).expanduser()


def load(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def when(record):
    return str((record or {}).get("checked_at") or "")


gh_results = load("site/data/results.json", [])
phone_results = load(out / "results.json", [])
# Only notices the phone itself found count as new: anything that was already
# in the feed when the phone's scan started, and that GitHub has since tidied
# away, stays removed.
base_ids = {item.get("id") for item in load(out / "base-results.json", [])}
known = {item.get("id") for item in gh_results} | base_ids
added = [item for item in phone_results if item.get("id") not in known]
results = gh_results + added
results = check.dedupe_same_title_same_source(check.deduplicate_published_results(results))
if not results:
    raise SystemExit("merge produced an empty feed; not saving")

gh_state = load("checker/state.json", {})
phone_state = load(out / "state.json", {})
for key in ("seen", "held_alerts", "pending_alerts"):
    merged = dict(phone_state.get(key) or {})
    merged.update(gh_state.get(key) or {})
    gh_state[key] = merged
health = dict(gh_state.get("source_health") or {})
for source_id, record in (phone_state.get("source_health") or {}).items():
    if when(record) > when(health.get(source_id)):
        health[source_id] = record
gh_state["source_health"] = health
gh_state["held_for_review_count"] = len(gh_state.get("held_alerts") or {})
gh_state["pending_alert_count"] = len(gh_state.get("pending_alerts") or {})

check.save_json("checker/state.json", gh_state)
check.save_json("site/data/results.json", results)
check.save_json("site/results.json", results)
print(f"merged: {len(added)} new from the phone, {len(results)} in the feed")
