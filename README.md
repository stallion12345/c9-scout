# C9 Scout

A scaffold for a VALORANT esports scouting tool. This repository currently
contains no match analysis or generated aggregate data.

## Data location and license warning

The source dataset must remain outside this repository. Set `STL_DATA_DIR` to
its directory; if unset, the pipeline uses the sibling directory
`../stl-hackathon-2026-grid-starter`.

PowerShell:

```powershell
$env:STL_DATA_DIR = 'C:\path\to\stl-hackathon-2026-grid-starter'
```

Before using any external dataset, read its `README.md`, `AGENTS.md`, license,
and hackathon rules. Confirm that the proposed analysis and any derived output
are permitted. Access to the files is not permission to redistribute them:
never copy or commit raw/decompressed data, per-event/per-cast rows, caches, or
other restricted data to this repository. Keep `STL_DATA_DIR` outside the repo.

## Pipeline run order

When the corresponding pipeline scripts are available and authorized for the
external dataset, run the stages in this order:

1. `pipeline/build_duels.py`
2. `pipeline/build_rounds.py`
3. `pipeline/make_report.py`
4. Open `web/index.html` and load the generated report.

This checkout currently contains `pipeline/build_rounds.py`, but does not
contain `pipeline/build_duels.py`, `pipeline/make_report.py`, `pipeline/analyze.py`,
`pipeline/flagscan.py`, or `web/index.html`; those stages cannot be run from this
checkout yet. Do not run against real GRID data. Never copy or commit raw data
or derived output such as `out/` or `report_*.json`.

For safe local checks, run `python -m pytest`. The synthetic fixture command
`python -m pipeline.make_fixture` writes `web/sample_report.json`, explicitly
labelled as synthetic and not derived from match data.

## Pipeline status

Before using any external dataset, read its `README.md`, `AGENTS.md`, license,
and hackathon rules. Confirm that the proposed analysis and any derived output
are permitted. Access to the files is not permission to redistribute them.

## Web app

Serve the static site and synthetic report from the repository root:

```powershell
python -m http.server 8000 --directory .\web
```

Open <http://localhost:8000> for the site or
<http://localhost:8000/sample_report.json> for the synthetic report. The plain
HTML/CSS/JavaScript client reads only aggregate JSON files from
`web/public/data/`. It does not use Riot map artwork or other Riot assets, and
it has no LLM or chat-box functionality.