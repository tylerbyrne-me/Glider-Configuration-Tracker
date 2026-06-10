"""Block 3 — group file changes at the same upload timestamp into events."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from differ import DiffLine, compute_diff, diff_stats
from parser import VersionEntry, discover_mission_files

DEFAULT_TOLERANCE_SECONDS = 5


def _file_type(base_filename: str) -> str:
    """Derive a short type label from the file extension (e.g. yo10.ma -> ma)."""
    if "." in base_filename:
        return base_filename.rsplit(".", 1)[-1].lower()
    return "unknown"


def _format_timestamp(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def collect_file_changes(
    version_lists: dict[str, list[VersionEntry]],
) -> list[tuple[datetime, str, list[DiffLine], dict[str, int]]]:
    """
    Walk each file's version chain and emit a change tuple per revision.

    Each tuple is (timestamp, base_filename, diff, stats).
    """
    changes: list[tuple[datetime, str, list[DiffLine], dict[str, int]]] = []

    for base_filename, versions in version_lists.items():
        for index in range(1, len(versions)):
            prev_timestamp, prev_path = versions[index - 1]
            curr_timestamp, curr_path = versions[index]
            if curr_timestamp is None:
                continue

            diff = compute_diff(prev_path, curr_path)
            stats = diff_stats(diff)
            if stats["add"] == 0 and stats["rem"] == 0:
                continue

            changes.append((curr_timestamp, base_filename, diff, stats))

    changes.sort(key=lambda item: item[0])
    return changes


def group_changes_into_events(
    changes: list[tuple[datetime, str, list[DiffLine], dict[str, int]]],
    tolerance_seconds: int = DEFAULT_TOLERANCE_SECONDS,
) -> list[dict]:
    """Cluster changes whose timestamps fall within the tolerance window."""
    if not changes:
        return []

    events: list[dict] = []
    current_files: list[dict] = []
    anchor: datetime | None = None
    event_timestamp: datetime | None = None

    def flush_event() -> None:
        nonlocal current_files, anchor, event_timestamp
        if not current_files or event_timestamp is None:
            current_files = []
            anchor = None
            event_timestamp = None
            return

        total_add = sum(f["stats"]["add"] for f in current_files)
        total_rem = sum(f["stats"]["rem"] for f in current_files)
        events.append(
            {
                "timestamp": _format_timestamp(event_timestamp),
                "files": current_files,
                "stats": {"add": total_add, "rem": total_rem},
            }
        )
        current_files = []
        anchor = None
        event_timestamp = None

    for timestamp, base_filename, diff, stats in changes:
        if anchor is None or (timestamp - anchor).total_seconds() > tolerance_seconds:
            flush_event()
            anchor = timestamp
            event_timestamp = timestamp

        current_files.append(
            {
                "name": base_filename,
                "type": _file_type(base_filename),
                "diff": diff,
                "stats": stats,
            }
        )

    flush_event()
    return events


def build_events_for_mission(
    mission_dir: Path,
    tolerance_seconds: int = DEFAULT_TOLERANCE_SECONDS,
) -> list[dict]:
    """Run Blocks 1–3 for a single mission directory."""
    version_lists = discover_mission_files(mission_dir)
    changes = collect_file_changes(version_lists)
    return group_changes_into_events(changes, tolerance_seconds=tolerance_seconds)
