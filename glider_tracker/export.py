"""Tabular exports and diff pairing for static reporting products."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Literal, TypedDict

ChangeKind = Literal["modified", "added", "removed"]


class ChangeRecord(TypedDict):
    line_number: int
    change_kind: ChangeKind
    old_text: str
    new_text: str


class EventRow(TypedDict):
    mission_id: str
    event_index: int
    timestamp_utc: str
    file_count: int
    files: str
    lines_added: int
    lines_removed: int


class ChangeRow(TypedDict):
    mission_id: str
    event_index: int
    timestamp_utc: str
    file_name: str
    file_type: str
    line_number: int
    change_kind: ChangeKind
    old_text: str
    new_text: str


EVENTS_CSV_FIELDS = [
    "mission_id",
    "event_index",
    "timestamp_utc",
    "file_count",
    "files",
    "lines_added",
    "lines_removed",
]

CHANGES_CSV_FIELDS = [
    "mission_id",
    "event_index",
    "timestamp_utc",
    "file_name",
    "file_type",
    "line_number",
    "change_kind",
    "old_text",
    "new_text",
]


def pair_diff_changes(diff: list[dict]) -> list[ChangeRecord]:
    """
    Convert a viewer diff array into paired change records.

    When rem at line N is immediately followed by add at line N, emit one
    modified record. Lone rem -> removed; lone add -> added. ctx lines skipped.
    """
    changes: list[ChangeRecord] = []
    non_ctx = [line for line in diff if line.get("type") != "ctx"]
    index = 0

    while index < len(non_ctx):
        current = non_ctx[index]
        line_type = current.get("type")
        line_number = int(current.get("ln", 0))
        text = str(current.get("text", ""))

        if line_type == "rem":
            next_line = non_ctx[index + 1] if index + 1 < len(non_ctx) else None
            if (
                next_line is not None
                and next_line.get("type") == "add"
                and int(next_line.get("ln", -1)) == line_number
            ):
                changes.append(
                    {
                        "line_number": line_number,
                        "change_kind": "modified",
                        "old_text": text,
                        "new_text": str(next_line.get("text", "")),
                    }
                )
                index += 2
                continue

            changes.append(
                {
                    "line_number": line_number,
                    "change_kind": "removed",
                    "old_text": text,
                    "new_text": "",
                }
            )
            index += 1
            continue

        if line_type == "add":
            changes.append(
                {
                    "line_number": line_number,
                    "change_kind": "added",
                    "old_text": "",
                    "new_text": text,
                }
            )
            index += 1
            continue

        index += 1

    return changes


def build_events_table(mission: dict) -> list[EventRow]:
    """Build one row per upload event."""
    mission_id = mission["mission_id"]
    rows: list[EventRow] = []

    for event_index, event in enumerate(mission.get("events", []), start=1):
        files = event.get("files", [])
        stats = event.get("stats", {})
        rows.append(
            {
                "mission_id": mission_id,
                "event_index": event_index,
                "timestamp_utc": event["timestamp"],
                "file_count": len(files),
                "files": "; ".join(file_entry["name"] for file_entry in files),
                "lines_added": stats.get("add", 0),
                "lines_removed": stats.get("rem", 0),
            }
        )

    return rows


def build_changes_table(mission: dict) -> list[ChangeRow]:
    """Build one row per paired line change (no context lines)."""
    mission_id = mission["mission_id"]
    rows: list[ChangeRow] = []

    for event_index, event in enumerate(mission.get("events", []), start=1):
        timestamp = event["timestamp"]
        for file_entry in event.get("files", []):
            for change in pair_diff_changes(file_entry.get("diff", [])):
                rows.append(
                    {
                        "mission_id": mission_id,
                        "event_index": event_index,
                        "timestamp_utc": timestamp,
                        "file_name": file_entry["name"],
                        "file_type": file_entry.get("type", "unknown"),
                        "line_number": change["line_number"],
                        "change_kind": change["change_kind"],
                        "old_text": change["old_text"],
                        "new_text": change["new_text"],
                    }
                )

    return rows


def write_events_csv(rows: list[EventRow], out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=EVENTS_CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return out_path


def write_changes_csv(rows: list[ChangeRow], out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CHANGES_CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return out_path
