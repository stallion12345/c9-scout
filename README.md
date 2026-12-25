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

## Safe local run steps

The checks and sample below use synthetic data only and do not read
`STL_DATA_DIR`:

```powershell
python -m pytest
python -m pipeline.make_fixture
```

The fixture command writes `web/sample_report.json`, labelled as synthetic and
not derived from match data.

## Pipeline status

`pipeline/main.py` is currently a scaffold. It checks whether the configured
external data directory exists but does not parse data or generate aggregates.
Do not treat it as an analysis pipeline. Any future aggregate JSON belongs
under `web/public/data/`; each aggregate must include `n_rounds`, `n_matches`,
and the filters used, and must comply with the dataset license and rules.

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