"""Build mission data and write output products."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from glider_tracker.aggregator import build_events_for_mission
from glider_tracker.export import build_changes_table, build_events_table, write_changes_csv, write_events_csv
from glider_tracker.report import render_mission_report
from glider_tracker.timefmt import utc_now_iso

ProductName = Literal["viewer", "report", "tables"]
ALL_PRODUCTS: frozenset[ProductName] = frozenset({"viewer", "report", "tables"})

VIEWER_FILENAME = "mission.json"
REPORT_FILENAME = "report.html"
EVENTS_CSV_FILENAME = "events.csv"
CHANGES_CSV_FILENAME = "changes.csv"
MANIFEST_SCHEMA_VERSION = "2"


def mission_output_dir(output_dir: Path, mission_id: str) -> Path:
    """Return the per-mission output directory, creating it if needed."""
    mission_dir = output_dir / mission_id
    mission_dir.mkdir(parents=True, exist_ok=True)
    return mission_dir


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
        "generated_at": utc_now_iso(),
        "summary": _mission_summary(events),
        "events": events,
    }


def _relative_product_path(output_dir: Path, path: Path) -> str:
    return path.relative_to(output_dir).as_posix()


def write_mission_products(
    mission: dict,
    output_dir: Path,
    products: frozenset[ProductName],
) -> dict[str, str]:
    """Write selected product files under output/<mission_id>/ and return relative paths."""
    mission_dir = mission_output_dir(output_dir, mission["mission_id"])
    product_paths: dict[str, str] = {}

    if "viewer" in products:
        viewer_path = mission_dir / VIEWER_FILENAME
        viewer_path.write_text(json.dumps(mission, indent=2), encoding="utf-8")
        product_paths["viewer"] = _relative_product_path(output_dir, viewer_path)

    if "report" in products:
        report_path = mission_dir / REPORT_FILENAME
        report_path.write_text(render_mission_report(mission), encoding="utf-8")
        product_paths["report"] = _relative_product_path(output_dir, report_path)

    if "tables" in products:
        events_path = write_events_csv(
            build_events_table(mission),
            mission_dir / EVENTS_CSV_FILENAME,
        )
        changes_path = write_changes_csv(
            build_changes_table(mission),
            mission_dir / CHANGES_CSV_FILENAME,
        )
        product_paths["events_csv"] = _relative_product_path(output_dir, events_path)
        product_paths["changes_csv"] = _relative_product_path(output_dir, changes_path)

    return product_paths


def build_manifest_entry(mission: dict, product_paths: dict[str, str]) -> dict:
    """Build a single mission entry for missions.json."""
    return {
        "id": mission["mission_id"],
        "summary": mission.get("summary", {}),
        "products": product_paths,
    }


def write_missions_manifest(mission_entries: list[dict], output_dir: Path) -> Path:
    """Write output/missions.json with enriched mission metadata."""
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "missions.json"
    manifest = {
        "generated_at": utc_now_iso(),
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "missions": sorted(mission_entries, key=lambda entry: entry["id"]),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest_path
