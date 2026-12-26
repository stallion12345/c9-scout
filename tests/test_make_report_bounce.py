import json
import math
import os
from pathlib import Path
import subprocess
import sys

import pytest


def test_report_compares_full_buy_win_rate_change_after_loss_with_league(tmp_path):
    out_dir = tmp_path / "synthetic-out"
    out_dir.mkdir()
    rounds = {
        "map": "Ascent",
        "teams": {"A": "Cloud9", "B": "Opponent"},
        "rounds": [
            ["9", "attacker", "A", "full", "full", "L", "got", 10, 8],
            ["9", "attacker", "A", "full", "full", "W", "got", 10, 2],
            ["9", "attacker", "B", "full", "full", "L", "gave", 10, 2],
            ["9", "attacker", "B", "full", "full", "W", "gave", 10, 8],
            ["9", "attacker", "A", "mixed", "full", "L", "got", 100, 0],
            ["9", "attacker", "A", "full", "mixed", "W", "got", 100, 100],
            ["9", "attacker", "A", "full", "full", "?", "got", 100, 0],
        ],
        "players": [],
        "plants": [],
    }
    (out_dir / "rounds_Ascent.json").write_text(json.dumps(rounds), encoding="utf-8")

    env = os.environ.copy()
    env.pop("STL_DATA_DIR", None)
    env.update({"C9_OUT_DIR": str(out_dir), "TEAM": "Cloud9", "MIN_N": "1", "Z": "0.01"})
    subprocess.run(
        [sys.executable, "-m", "pipeline.make_report"],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )

    report = json.loads((out_dir / "report_Cloud9.json").read_text(encoding="utf-8"))
    family_name = "round win rate after losing the previous round"
    checked = next(row for row in report["checked_families"] if row["family"] == family_name)
    assert checked["league_tests"] == 2
    assert checked["team_tests"] == 1
    assert checked["team_flagged"] == 1

    finding = next(row for row in report["standout_behaviours"] if row["family"] == family_name)
    expected_z = 0.6 / math.sqrt(0.8 * 0.2 / 10 + 0.2 * 0.8 / 10)
    assert finding["team"] == pytest.approx(0.6)
    assert finding["league"] == 0.0
    assert finding["z"] == pytest.approx(expected_z)