# Glider Configuration Tracker

Parses glider mission config archives, reconstructs change history over time, and produces viewer JSON, HTML reports, and CSV tables for review and sharing.

**Requirements:** Python 3.9+ (stdlib only — see `requirements.txt`)

## Timezones

All revision filename timestamps (`yyyymmddThhmmss_`) are interpreted as **UTC wall-clock times** with no conversion. Event timestamps in JSON, CSV, HTML reports, and the viewer are stored and displayed in that same UTC value (e.g. `2026-05-19T19:15:50Z` → `2026-05-19 19:15:50 UTC`). The viewer does not use browser local time.

## Project structure

```
.
├── glider_diff.py          # CLI entry point
├── glider_tracker/         # Python package (pipeline + exporters)
│   ├── parser.py           # archive file discovery
│   ├── differ.py           # line-by-line diffs
│   ├── aggregator.py       # event grouping
│   ├── builder.py          # mission JSON + product writers
│   ├── export.py           # CSV tables + diff pairing
│   ├── report.py           # HTML reports
│   └── timefmt.py          # shared UTC timestamps
├── archive/                # input mission files (not committed by default)
├── output/                 # generated products (not committed by default)
├── viewer/                 # static timeline diff UI
├── requirements.txt
└── README.md
```

## Archive layout

Create `archive/` at the project root. Place each mission under `archive/<mission_id>/`:

```
archive/
└── m222/
    ├── original_files/     # baselines (e.g. yo10.ma)
    └── modified_files/     # uploads (e.g. 20260522T173141_yo10.ma)
```

Revision filenames use the prefix `yyyymmddThhmmss_` before the base filename.

## Generate outputs

```bash
python glider_diff.py --archive ./archive --mission m222
python glider_diff.py --archive ./archive --all
```

Options:

- `--output ./output` — output directory (default: `output`)
- `--products viewer,report,tables,all` — which products to write (default: `all`)
- `--tolerance 5` — seconds to group batch uploads into one event

## Output products

Each mission writes to its own folder under `output/`:

```
output/
├── missions.json
└── m222/
    ├── mission.json    # viewer data
    ├── report.html     # shareable changelog
    ├── events.csv      # one row per upload event
    └── changes.csv     # one row per line change
```

| Product | Path | Use |
|---------|------|-----|
| Viewer JSON | `output/<mission>/mission.json` | Interactive timeline UI |
| HTML report | `output/<mission>/report.html` | Shareable changelog (open in browser) |
| Events CSV | `output/<mission>/events.csv` | One row per upload event |
| Changes CSV | `output/<mission>/changes.csv` | One row per line change |
| Manifest | `output/missions.json` | Lists missions and product paths |

## Interactive viewer

From the project root:

```bash
python -m http.server
```

Open [http://localhost:8000/viewer/](http://localhost:8000/viewer/)

The HTML report (`output/<mission>/report.html`) opens directly in a browser with no server required.

## Pipeline overview

1. **Discover** baselines and timestamped revisions in `original_files/` and `modified_files/`
2. **Diff** each consecutive file version pair
3. **Group** simultaneous uploads into events (configurable tolerance)
4. **Export** viewer JSON, HTML report, and CSV tables per mission
