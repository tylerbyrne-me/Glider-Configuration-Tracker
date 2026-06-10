"""UTC timestamp parsing and formatting.

All revision filename timestamps and exported event times are treated as UTC
wall-clock values. This module never converts to local time.
"""

from __future__ import annotations

from datetime import datetime, timezone

ISO_Z_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
UTC_DISPLAY_FORMAT = "%Y-%m-%d %H:%M:%S UTC"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime(ISO_Z_FORMAT)


def ensure_utc(dt: datetime) -> datetime:
    """Return a UTC-aware datetime without applying local timezone assumptions."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_utc_datetime(dt: datetime) -> str:
    """Serialize a datetime as ISO-8601 UTC (e.g. 2026-05-19T19:15:50Z)."""
    return ensure_utc(dt).strftime(ISO_Z_FORMAT)


def format_utc_display(iso_timestamp: str) -> str:
    """
    Format an ISO-8601 UTC timestamp for human display.

    Parses the stored UTC value and renders the same wall-clock time with a
    UTC suffix — no conversion to local time.
    """
    if not iso_timestamp:
        return ""

    try:
        if iso_timestamp.endswith("Z"):
            dt = datetime.strptime(iso_timestamp, ISO_Z_FORMAT).replace(tzinfo=timezone.utc)
        else:
            dt = ensure_utc(datetime.fromisoformat(iso_timestamp.replace("Z", "+00:00")))
        return dt.strftime(UTC_DISPLAY_FORMAT)
    except ValueError:
        return iso_timestamp
