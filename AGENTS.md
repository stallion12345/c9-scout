# Coding agent data-safety rules

- GRID data is external to this repository and is configured with `STL_DATA_DIR`.
- Never copy GRID data into this repository.
- Never commit GRID data or derived output, including files under `out/` and `report_*.json`.
- Do not run scripts, tests, or commands against real GRID data. Use synthetic fixtures or in-memory fake events only.
- Keep tests independent of `STL_DATA_DIR` and external datasets.