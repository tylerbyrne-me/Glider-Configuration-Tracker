#!/usr/bin/env python3
"""Block 5 — CLI entry point for the glider config change tracker."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from builder import build_mission, write_mission_json, write_missions_manifest
from parser import MODIFIED_FILES_DIR, ORIGINAL_FILES_DIR

DEFAULT_ARCHIVE = Path("archive")
DEFAULT_OUTPUT = Path("output")


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(level=level, format="%(levelname)s: %(message)s")


def _is_mission_dir(entry: Path) -> bool:
    if not entry.is_dir() or entry.name.startswith("."):
        return False
    return (entry / ORIGINAL_FILES_DIR).is_dir() or (entry / MODIFIED_FILES_DIR).is_dir()


def _discover_mission_ids(archive_dir: Path) -> list[str]:
    if not archive_dir.is_dir():
        raise FileNotFoundError(f"Archive directory not found: {archive_dir}")
    return sorted(entry.name for entry in archive_dir.iterdir() if _is_mission_dir(entry))


def _process_mission(
    mission_id: str,
    archive_dir: Path,
    output_dir: Path,
    tolerance_seconds: int,
) -> tuple[dict, Path]:
    mission_dir = archive_dir / mission_id
    mission = build_mission(mission_id, mission_dir, tolerance_seconds=tolerance_seconds)
    out_path = write_mission_json(mission, output_dir)
    return mission, out_path


def _print_summary(mission_id: str, mission: dict, out_path: Path) -> None:
    summary = mission["summary"]
    print(
        f"  {mission_id}: {summary['events']} event(s), "
        f"{summary['files_modified']} file(s) modified, "
        f"{summary['total_changes']} line change(s) -> {out_path}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Parse glider mission archives and produce timeline diff JSON."
    )
    parser.add_argument(
        "--archive",
        type=Path,
        default=DEFAULT_ARCHIVE,
        help=f"Path to archive root (default: {DEFAULT_ARCHIVE})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Path to output directory (default: {DEFAULT_OUTPUT})",
    )
    parser.add_argument(
        "--mission",
        type=str,
        help="Process a single mission ID (e.g. m222)",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Process every mission subdirectory in the archive",
    )
    parser.add_argument(
        "--tolerance",
        type=int,
        default=5,
        help="Seconds within which uploads are grouped into one event (default: 5)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )

    args = parser.parse_args(argv)
    _configure_logging(args.verbose)

    if not args.mission and not args.all:
        parser.error("Specify --mission <id> or --all")
    if args.mission and args.all:
        parser.error("Use either --mission or --all, not both")

    try:
        if args.all:
            mission_ids = _discover_mission_ids(args.archive)
            if not mission_ids:
                print(f"No mission folders found in {args.archive}")
                return 1
        else:
            mission_ids = [args.mission]

        print(f"Processing {len(mission_ids)} mission(s)...")
        written_ids: list[str] = []

        for mission_id in mission_ids:
            try:
                mission, out_path = _process_mission(
                    mission_id,
                    args.archive,
                    args.output,
                    args.tolerance,
                )
                _print_summary(mission_id, mission, out_path)
                written_ids.append(mission_id)
            except FileNotFoundError as exc:
                logging.error("%s", exc)
            except OSError as exc:
                logging.error("Failed to process %s: %s", mission_id, exc)

        if written_ids:
            manifest_path = write_missions_manifest(written_ids, args.output)
            print(f"Manifest written to {manifest_path}")

        if not written_ids:
            return 1

        print(f"Done — {len(written_ids)} mission JSON file(s) in {args.output}")
        return 0

    except FileNotFoundError as exc:
        logging.error("%s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
