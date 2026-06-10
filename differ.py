"""Block 2 — structured line-by-line diff between two file versions."""

from __future__ import annotations

import difflib
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

DiffLine = dict[str, str | int]
CONTEXT_LINES = 3


def _read_lines(filepath: Path | None) -> list[str]:
    if filepath is None:
        return []
    try:
        return filepath.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        logger.warning("Could not read file %s: %s", filepath, exc)
        return []
    except UnicodeDecodeError as exc:
        logger.warning("Could not decode file %s as UTF-8: %s", filepath, exc)
        return []


def _build_full_diff(old_lines: list[str], new_lines: list[str]) -> list[DiffLine]:
    """Build a complete line diff with add/rem/ctx entries and line numbers."""
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines)
    entries: list[DiffLine] = []
    old_line = 1
    new_line = 1

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for offset, line in enumerate(old_lines[i1:i2]):
                entries.append({"type": "ctx", "ln": old_line + offset, "text": line})
            old_line += i2 - i1
            new_line += j2 - j1
        elif tag == "delete":
            for offset, line in enumerate(old_lines[i1:i2]):
                entries.append({"type": "rem", "ln": old_line + offset, "text": line})
            old_line += i2 - i1
        elif tag == "insert":
            for offset, line in enumerate(new_lines[j1:j2]):
                entries.append({"type": "add", "ln": new_line + offset, "text": line})
            new_line += j2 - j1
        elif tag == "replace":
            for offset, line in enumerate(old_lines[i1:i2]):
                entries.append({"type": "rem", "ln": old_line + offset, "text": line})
            old_line += i2 - i1
            for offset, line in enumerate(new_lines[j1:j2]):
                entries.append({"type": "add", "ln": new_line + offset, "text": line})
            new_line += j2 - j1

    return entries


def _trim_context(entries: list[DiffLine], context: int = CONTEXT_LINES) -> list[DiffLine]:
    """Keep only context lines within ±context of each add/rem."""
    if not entries:
        return entries

    change_indices = [i for i, entry in enumerate(entries) if entry["type"] != "ctx"]
    if not change_indices:
        return []

    keep: set[int] = set()
    for idx in change_indices:
        start = max(0, idx - context)
        end = min(len(entries), idx + context + 1)
        keep.update(range(start, end))

    return [entries[i] for i in sorted(keep)]


def compute_diff(previous_path: Path | None, new_path: Path) -> list[DiffLine]:
    """
    Produce a structured diff between two file versions.

    previous_path may be None for a brand-new file (all lines are additions).
    """
    old_lines = _read_lines(previous_path)
    new_lines = _read_lines(new_path)

    if not old_lines and not new_lines:
        return []

    full_diff = _build_full_diff(old_lines, new_lines)
    return _trim_context(full_diff)


def diff_stats(diff: list[DiffLine]) -> dict[str, int]:
    """Count added and removed lines in a diff."""
    adds = sum(1 for line in diff if line["type"] == "add")
    rems = sum(1 for line in diff if line["type"] == "rem")
    return {"add": adds, "rem": rems}
