"""Write a small, synthetic-only report for local UI and workflow checks."""

import json
from pathlib import Path


SYNTHETIC_REPORT = {
    "label": "SYNTHETIC FIXTURE — not derived from real match data",
    "synthetic": True,
    "n_rounds": 12,
    "n_matches": 2,
    "filters": ["synthetic fixture only", "no external dataset used"],
}


def main() -> int:
    output = Path(__file__).resolve().parents[1] / "web" / "sample_report.json"
    output.write_text(json.dumps(SYNTHETIC_REPORT, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote synthetic sample report: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())