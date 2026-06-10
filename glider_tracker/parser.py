"""Discover baseline and revision files in mission archive folders."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

REVISION_PATTERN = re.compile(r"^(\d{8}T\d{6})_(.+)$")

ORIGINAL_FILES_DIR = "original_files"
MODIFIED_FILES_DIR = "modified_files"

VersionEntry = tuple[datetime | None, Path]


def parse_revision_timestamp(timestamp_str: str) -> datetime:
    """
    Parse yyyymmddThhmmss revision prefix as UTC.

    The filename digits are treated as a UTC wall-clock time with no conversion.
    """
    naive_utc = datetime.strptime(timestamp_str, "%Y%m%dT%H%M%S")
    return naive_utc.replace(tzinfo=timezone.utc)


def is_revision_filename(filename: str) -> bool:
    return bool(REVISION_PATTERN.match(filename))


def parse_revision_filename(filename: str) -> tuple[datetime, str] | None:
    """Return (timestamp, base_filename) or None if not a revision file."""
    match = REVISION_PATTERN.match(filename)
    if not match:
        return None
    timestamp_str, base_filename = match.groups()
    try:
        return parse_revision_timestamp(timestamp_str), base_filename
    except ValueError:
        logger.warning("Malformed timestamp in revision filename: %s", filename)
        return None


def is_mission_dir(entry: Path) -> bool:
    """Return True if entry looks like a mission archive directory."""
    if not entry.is_dir() or entry.name.startswith("."):
        return False
    return (entry / ORIGINAL_FILES_DIR).is_dir() or (entry / MODIFIED_FILES_DIR).is_dir()


def discover_mission_ids(archive_dir: Path) -> list[str]:
    """List mission IDs under an archive root directory."""
    if not archive_dir.is_dir():
        raise FileNotFoundError(f"Archive directory not found: {archive_dir}")
    return sorted(entry.name for entry in archive_dir.iterdir() if is_mission_dir(entry))


def _mission_subdirs(mission_dir: Path) -> tuple[Path, Path]:
    """Return (original_files, modified_files) paths for a mission archive."""
    if not mission_dir.is_dir():
        raise FileNotFoundError(f"Mission directory not found: {mission_dir}")

    original_dir = mission_dir / ORIGINAL_FILES_DIR
    modified_dir = mission_dir / MODIFIED_FILES_DIR

    if not original_dir.is_dir() and not modified_dir.is_dir():
        raise FileNotFoundError(
            f"Mission {mission_dir.name} must contain "
            f"'{ORIGINAL_FILES_DIR}/' and/or '{MODIFIED_FILES_DIR}/' subdirectories"
        )

    return original_dir, modified_dir


def discover_mission_files(mission_dir: Path) -> dict[str, list[VersionEntry]]:
    """
    Walk a mission directory and group files by base filename.

    Baselines live in original_files/; timestamped revisions in modified_files/.

    Returns a dict keyed by base_filename; each value is an ordered list of
    (datetime | None, filepath) tuples with the baseline prepended as (None, path)
    followed by revisions sorted ascending by timestamp.
    """
    original_dir, modified_dir = _mission_subdirs(mission_dir)

    baselines: dict[str, Path] = {}
    revisions: dict[str, list[tuple[datetime, Path]]] = {}

    if original_dir.is_dir():
        for entry in original_dir.iterdir():
            if not entry.is_file():
                continue
            if is_revision_filename(entry.name):
                logger.warning(
                    "Skipping timestamped file in %s: %s",
                    ORIGINAL_FILES_DIR,
                    entry.name,
                )
                continue
            baselines[entry.name] = entry

    if modified_dir.is_dir():
        for entry in modified_dir.iterdir():
            if not entry.is_file():
                continue

            parsed = parse_revision_filename(entry.name)
            if parsed is not None:
                timestamp, base_filename = parsed
                revisions.setdefault(base_filename, []).append((timestamp, entry))
                continue

            if is_revision_filename(entry.name):
                logger.warning("Skipping malformed revision filename: %s", entry.name)
                continue

            logger.warning(
                "Skipping non-revision file in %s: %s",
                MODIFIED_FILES_DIR,
                entry.name,
            )

    version_lists: dict[str, list[VersionEntry]] = {}

    all_base_names = set(baselines) | set(revisions)
    for base_filename in sorted(all_base_names):
        chain: list[VersionEntry] = []

        baseline_path = baselines.get(base_filename)
        if baseline_path is not None:
            chain.append((None, baseline_path))
        elif base_filename not in revisions:
            continue

        revision_entries = revisions.get(base_filename, [])
        revision_entries.sort(key=lambda item: item[0])
        chain.extend(revision_entries)

        if len(chain) > 1 or (len(chain) == 1 and chain[0][0] is None):
            version_lists[base_filename] = chain
        elif len(chain) == 1 and chain[0][0] is not None:
            version_lists[base_filename] = [(None, chain[0][1])] + chain

    return version_lists
