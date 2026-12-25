"""Scaffold entry point for the future aggregate-data pipeline."""

import os
from pathlib import Path


def main() -> int:
    project_root = Path(__file__).resolve().parents[1]
    configured_data_dir = os.environ.get("STL_DATA_DIR")
    data_dir = Path(configured_data_dir).expanduser() if configured_data_dir else (
        project_root.parent / "stl-hackathon-2026-grid-starter"
    )
    if not data_dir.is_absolute():
        data_dir = project_root / data_dir

    if not data_dir.is_dir():
        print(
            f"STL_DATA_DIR does not point to an existing directory: {data_dir}\n"
            "Set STL_DATA_DIR to the external dataset location."
        )
        return 1

    print(
        "Pipeline scaffold only: no parser or aggregate output is implemented. "
        "Review the dataset README.md and AGENTS.md and confirm its schema first."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())