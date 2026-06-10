"""Block 4 — build mission JSON and write output files."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from aggregator import build_events_for_mission


def _mission_summary(events: list[dict]) -> dict[str, int]:
    files_modified: set[str] = set()
    total_changes = 0

    for event in events:
        for file_entry in event.get("files", []):
            files_modified.add(file_entry["name"])
            stats = file_entry.get("stats", {})
            total_changes += stats.get("add", 0) + stats.get("rem", 0)

    return {
        "events": len(events),
        "files_modified": len(files_modified),
        "total_changes": total_changes,
    }


def build_mission(
    mission_id: str,
    mission_dir: Path,
    tolerance_seconds: int = 5,
) -> dict:
    """Build the serialisable mission object for a single mission."""
    events = build_events_for_mission(mission_dir, tolerance_seconds=tolerance_seconds)
    return {
        "mission_id": mission_id,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": _mission_summary(events),
        "events": events,
    }


def write_mission_json(mission: dict, output_dir: Path) -> Path:
    """Write a single mission JSON file and return its path."""
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / f"{mission['mission_id']}.json"
    out_path.write_text(json.dumps(mission, indent=2), encoding="utf-8")
    return out_path


def write_missions_manifest(mission_ids: list[str], output_dir: Path) -> Path:
    """Write output/missions.json listing all available mission IDs."""
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "missions.json"
    manifest = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "missions": sorted(mission_ids),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest_path
