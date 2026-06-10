"""Self-contained HTML mission reports for non-technical readers."""

from __future__ import annotations

import html

from glider_tracker.export import ChangeRecord, pair_diff_changes
from glider_tracker.timefmt import format_utc_display

REPORT_STYLES = """
body {
  font-family: "Segoe UI", system-ui, sans-serif;
  line-height: 1.5;
  color: #1a1a1a;
  background: #fff;
  margin: 0;
  padding: 2rem;
  max-width: 900px;
}
h1 { font-size: 1.6rem; margin: 0 0 0.5rem; }
h2 { font-size: 1.1rem; margin: 0 0 0.75rem; color: #333; }
h3 { font-size: 0.95rem; margin: 1rem 0 0.5rem; font-family: Consolas, monospace; }
.meta { color: #555; font-size: 0.9rem; margin-bottom: 1.5rem; }
.summary-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 0.75rem;
  margin: 1.25rem 0 2rem;
}
.summary-card {
  background: #f4f6f8;
  border: 1px solid #dde3ea;
  border-radius: 8px;
  padding: 0.75rem 1rem;
}
.summary-card strong { display: block; font-size: 1.25rem; }
.summary-card span { font-size: 0.8rem; color: #666; }
.event {
  border: 1px solid #dde3ea;
  border-radius: 8px;
  padding: 1rem 1.25rem;
  margin-bottom: 1.25rem;
  page-break-inside: avoid;
}
.event-header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 0.75rem;
  padding-bottom: 0.5rem;
  border-bottom: 1px solid #e8ecf0;
}
.event-time { font-weight: 600; }
.event-meta { font-size: 0.85rem; color: #666; }
.batch-note {
  font-size: 0.85rem;
  color: #444;
  background: #eef4ff;
  border-radius: 4px;
  padding: 0.35rem 0.6rem;
  margin-bottom: 0.75rem;
}
.change-list { margin: 0; padding-left: 1.25rem; }
.change-list li { margin-bottom: 0.4rem; }
.change-modified .old { color: #9b1c1c; text-decoration: line-through; }
.change-modified .new { color: #0d6832; }
.change-removed { color: #9b1c1c; }
.change-added { color: #0d6832; }
.line-num { color: #888; font-size: 0.85rem; }
code, .mono { font-family: Consolas, "Cascadia Code", monospace; font-size: 0.88rem; }
.appendix { margin-top: 2rem; }
details { margin-top: 0.5rem; }
details summary { cursor: pointer; font-size: 0.85rem; color: #555; }
.audit-block { margin-top: 0.5rem; font-size: 0.82rem; }
@media print {
  body { padding: 0.5in; }
  .event { page-break-inside: avoid; }
}
"""


def _escape(text: str) -> str:
    return html.escape(text, quote=True)


def _mission_date_range(events: list[dict]) -> str:
    if not events:
        return "—"
    first = events[0]["timestamp"]
    last = events[-1]["timestamp"]
    if first == last:
        return format_utc_display(first)
    return f"{format_utc_display(first)} – {format_utc_display(last)}"


def _render_change_item(change: ChangeRecord) -> str:
    line_label = f'<span class="line-num">Line {change["line_number"]}:</span>'
    kind = change["change_kind"]

    if kind == "modified":
        return (
            f'<li class="change-modified">{line_label} '
            f'<span class="old mono">{_escape(change["old_text"])}</span> → '
            f'<span class="new mono">{_escape(change["new_text"])}</span></li>'
        )
    if kind == "removed":
        return (
            f'<li class="change-removed">{line_label} '
            f'<span class="mono">Removed: {_escape(change["old_text"])}</span></li>'
        )
    return (
        f'<li class="change-added">{line_label} '
        f'<span class="mono">Added: {_escape(change["new_text"])}</span></li>'
    )


def _render_file_section(file_entry: dict) -> str:
    changes = pair_diff_changes(file_entry.get("diff", []))
    if not changes:
        return ""

    items = "".join(_render_change_item(change) for change in changes)
    stats = file_entry.get("stats", {})
    return (
        f'<h3>{_escape(file_entry["name"])}</h3>'
        f'<p class="event-meta">+{stats.get("add", 0)} / -{stats.get("rem", 0)} lines</p>'
        f'<ul class="change-list">{items}</ul>'
    )


def _render_audit_appendix(mission: dict) -> str:
    blocks: list[str] = []
    for event_index, event in enumerate(mission.get("events", []), start=1):
        for file_entry in event.get("files", []):
            changes = pair_diff_changes(file_entry.get("diff", []))
            if not changes:
                continue
            lines = "<br>".join(
                _escape(
                    f"[{change['change_kind']}] L{change['line_number']}: "
                    f"{change['old_text']!r} -> {change['new_text']!r}"
                )
                for change in changes
            )
            blocks.append(
                f'<div class="audit-block">'
                f'<strong>Event {event_index} — {_escape(file_entry["name"])}</strong><br>{lines}'
                f"</div>"
            )

    if not blocks:
        return ""

    return (
        '<section class="appendix">'
        "<details>"
        "<summary>Appendix: raw change audit log</summary>"
        f'{"".join(blocks)}'
        "</details>"
        "</section>"
    )


def _render_event(event_index: int, event: dict) -> str:
    files = event.get("files", [])
    stats = event.get("stats", {})
    file_names = ", ".join(file_entry["name"] for file_entry in files)
    batch_note = ""
    if len(files) > 1:
        batch_note = (
            f'<p class="batch-note">Files updated together: {_escape(file_names)}</p>'
        )

    file_sections = "".join(_render_file_section(file_entry) for file_entry in files)
    return (
        f'<article class="event" id="event-{event_index}">'
        f'<div class="event-header">'
        f'<span class="event-time">{format_utc_display(event["timestamp"])}</span>'
        f'<span class="event-meta">'
        f'{len(files)} file{"s" if len(files) != 1 else ""} · '
        f'+{stats.get("add", 0)} / -{stats.get("rem", 0)} lines'
        f"</span>"
        f"</div>"
        f"{batch_note}"
        f"{file_sections}"
        f"</article>"
    )


def render_mission_report(mission: dict) -> str:
    """Render a self-contained HTML report for a mission."""
    mission_id = mission["mission_id"]
    summary = mission.get("summary", {})
    events = mission.get("events", [])
    generated_at = format_utc_display(mission.get("generated_at", ""))

    summary_cards = (
        f'<div class="summary-card"><strong>{summary.get("events", 0)}</strong>'
        f"<span>Events</span></div>"
        f'<div class="summary-card"><strong>{summary.get("files_modified", 0)}</strong>'
        f"<span>Files modified</span></div>"
        f'<div class="summary-card"><strong>{summary.get("total_changes", 0)}</strong>'
        f"<span>Line changes</span></div>"
        f'<div class="summary-card"><strong>{len(events)}</strong>'
        f"<span>Upload events</span></div>"
    )

    event_blocks = "".join(
        _render_event(index, event) for index, event in enumerate(events, start=1)
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Config Change Report — {_escape(mission_id)}</title>
  <style>{REPORT_STYLES}</style>
</head>
<body>
  <header>
    <h1>Glider Configuration Change Report</h1>
    <p class="meta">
      Mission <strong>{_escape(mission_id)}</strong> ·
      Generated {_escape(generated_at)} ·
      Change period: {_escape(_mission_date_range(events))}
    </p>
    <div class="summary-grid">{summary_cards}</div>
  </header>

  <main>
    <h2>Chronological changelog</h2>
    {event_blocks}
  </main>

  {_render_audit_appendix(mission)}
</body>
</html>
"""
