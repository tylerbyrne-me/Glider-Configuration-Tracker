#!/usr/bin/env python3
"""CLI entry point for the glider config change tracker."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from glider_tracker import (
    ALL_PRODUCTS,
    build_manifest_entry,
    build_mission,
    discover_mission_ids,
    write_mission_products,
    write_missions_manifest,
)
from glider_tracker.builder import ProductName

DEFAULT_ARCHIVE = Path("archive")
DEFAULT_OUTPUT = Path("output")


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(level=level, format="%(levelname)s: %(message)s")


def _parse_products(value: str) -> frozenset[ProductName]:
    if value == "all":
        return ALL_PRODUCTS

    selected: set[ProductName] = set()
    for part in value.split(","):
        name = part.strip().lower()
        if name not in ALL_PRODUCTS:
            raise argparse.ArgumentTypeError(
                f"Unknown product '{name}'. Choose from: viewer, report, tables, all"
            )
        selected.add(name)  # type: ignore[arg-type]

    if not selected:
        raise argparse.ArgumentTypeError("At least one product must be specified")
    return frozenset(selected)


def _process_mission(
    mission_id: str,
    archive_dir: Path,
    output_dir: Path,
    tolerance_seconds: int,
    products: frozenset[ProductName],
) -> tuple[dict, dict[str, str]]:
    mission = build_mission(mission_id, archive_dir / mission_id, tolerance_seconds=tolerance_seconds)
    product_paths = write_mission_products(mission, output_dir, products)
    return mission, product_paths


def _print_summary(mission_id: str, mission: dict, product_paths: dict[str, str]) -> None:
    summary = mission["summary"]
    parts = [f"{summary['events']} event(s)", f"{summary['files_modified']} file(s) modified"]
    if "viewer" in product_paths:
        parts.append(f"viewer -> {product_paths['viewer']}")
    if "report" in product_paths:
        parts.append(f"report -> {product_paths['report']}")
    if "events_csv" in product_paths:
        parts.append(f"tables -> {product_paths['events_csv']}, {product_paths['changes_csv']}")
    print(f"  {mission_id}: {summary['total_changes']} line change(s); {', '.join(parts)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Parse glider mission archives and produce timeline diff outputs."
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
        "--products",
        type=_parse_products,
        default="all",
        help="Comma-separated products to generate: viewer, report, tables, or all (default: all)",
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
        mission_ids = discover_mission_ids(args.archive) if args.all else [args.mission]
        if args.all and not mission_ids:
            print(f"No mission folders found in {args.archive}")
            return 1

        print(f"Processing {len(mission_ids)} mission(s)...")
        manifest_entries: list[dict] = []

        for mission_id in mission_ids:
            try:
                mission, product_paths = _process_mission(
                    mission_id,
                    args.archive,
                    args.output,
                    args.tolerance,
                    args.products,
                )
                _print_summary(mission_id, mission, product_paths)
                manifest_entries.append(build_manifest_entry(mission, product_paths))
            except FileNotFoundError as exc:
                logging.error("%s", exc)
            except OSError as exc:
                logging.error("Failed to process %s: %s", mission_id, exc)

        if manifest_entries:
            manifest_path = write_missions_manifest(manifest_entries, args.output)
            print(f"Manifest written to {manifest_path}")

        if not manifest_entries:
            return 1

        print(f"Done — {len(manifest_entries)} mission(s) written to {args.output}")
        return 0

    except FileNotFoundError as exc:
        logging.error("%s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
