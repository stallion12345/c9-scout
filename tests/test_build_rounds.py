from collections import Counter
import json
import pickle

from pipeline import build_rounds


def _finish(avenging_time):
    info = {
        "a1": {"team": "A", "side": "attacker", "role": "duelist"},
        "a2": {"team": "A", "side": "attacker", "role": "sentinel"},
        "b1": {"team": "B", "side": "defender", "role": "duelist"},
        "b2": {"team": "B", "side": "defender", "role": "sentinel"},
    }
    ctx = {
        "teams": {
            "A": {"side": "attacker", "tier": "pistol"},
            "B": {"side": "defender", "tier": "pistol"},
        },
        "winner": "A",
        "info": info,
        "invalid": False,
        "kills": [(10.0, "a1", "b1"), (avenging_time, "b2", "a1")],
        "map": "Ascent",
        "pm": "9",
        "rnd": 1,
        "game": "game-1",
        "plant": None,
        "plant_team": None,
    }
    player, rows, plant, stats, last_res = {}, {}, Counter(), Counter(), {}

    build_rounds.finish(ctx, last_res, player, rows, plant, stats)

    return player, rows, stats


def test_finish_marks_trade_and_first_deaths_within_three_seconds(monkeypatch):
    monkeypatch.setattr(build_rounds, "TRADE_WINDOW", 3.0)
    player, rows, stats = _finish(12.0)

    assert player[("Ascent", "9", "defender", "B", "b1", "duelist")][3] == 1
    assert player[("Ascent", "9", "defender", "B", "b1", "duelist")][4] == 1
    assert player[("Ascent", "9", "attacker", "A", "a1", "duelist")][3] == 0
    assert player[("Ascent", "9", "attacker", "A", "a1", "duelist")][4] == 1
    assert player[("Ascent", "9", "attacker", "A", "a2", "sentinel")][4] == 0
    assert player[("Ascent", "9", "defender", "B", "b2", "sentinel")][4] == 0
    assert {key[3]: key[7] for key in rows} == {"A": "got", "B": "gave"}
    assert stats["rounds_finished"] == 1


def test_finish_does_not_mark_trade_after_three_second_window(monkeypatch):
    monkeypatch.setattr(build_rounds, "TRADE_WINDOW", 3.0)
    player, rows, _stats = _finish(14.5)

    assert player[("Ascent", "9", "defender", "B", "b1", "duelist")][3] == 0
    assert player[("Ascent", "9", "attacker", "A", "a1", "duelist")][3] == 0
    assert {key[3]: key[7] for key in rows} == {"A": "got", "B": "gave"}


def test_process_discards_current_round_on_rollback(monkeypatch):
    envelopes = [
        {
            "occurredAt": "2020-01-01T00:00:00Z",
            "events": [{
                "type": "round-ended-freezetime",
                "seriesState": {
                    "games": [{
                        "id": "game-1",
                        "map": {"name": "Ascent"},
                        "teams": [
                            {"id": "A", "side": "attacker", "score": 0, "players": []},
                            {"id": "B", "side": "defender", "score": 0, "players": []},
                        ],
                    }]
                },
            }],
        },
        {
            "occurredAt": "2020-01-01T00:00:10Z",
            "events": [{
                "type": "player-killed-player",
                "actor": {"id": "a1"},
                "target": {"id": "b1"},
            }],
        },
        {"occurredAt": "2020-01-01T00:00:11Z", "events": [{"type": "round-rollback!"}]},
    ]
    monkeypatch.setattr(build_rounds, "read", lambda _path: iter(envelopes))

    result = build_rounds.process("synthetic-in-memory", set(), {})

    assert result["stats"]["rounds_opened"] == 1
    assert result["stats"]["rounds_dropped_by_rollback"] == 1
    assert result["stats"]["rounds_finished"] == 0


def test_main_writes_identical_json_for_same_synthetic_input(monkeypatch, tmp_path):
    players = [
        {"id": f"p{i:02}", "name": f"Player {i:02}", "character": {"name": "Jett"}}
        for i in (7, 3, 5, 1, 6, 2, 4, 0)
    ]
    envelopes = [
        {
            "occurredAt": "2020-01-01T00:00:00Z",
            "events": [{
                "type": "round-ended-freezetime",
                "seriesState": {
                    "valid": True,
                    "games": [{
                        "id": "game-1",
                        "map": {"name": "Ascent"},
                        "teams": [
                            {"id": "A", "side": "attacker", "score": 0, "players": players[:4]},
                            {"id": "B", "side": "defender", "score": 0, "players": players[4:]},
                        ],
                    }],
                },
            }],
        },
        {
            "occurredAt": "2020-01-01T00:00:01Z",
            "events": [{
                "type": "player-killed-player",
                "actor": {"id": "p07"},
                "target": {"id": "p06"},
            }],
        },
        {
            "occurredAt": "2020-01-01T00:00:02Z",
            "events": [{"type": "team-won-round", "actor": {"id": "A"}}],
        },
    ]
    monkeypatch.setattr(build_rounds, "read", lambda _path: iter(envelopes))
    result = build_rounds.process("synthetic-in-memory", set(), {"game-1": "9.1"})

    data_root = tmp_path / "synthetic-data"
    (data_root / "meta").mkdir(parents=True)
    (data_root / "val").mkdir()
    (data_root / "meta" / "games.csv").write_text(
        "title,game_id,patch,session_valid,team1_id,team1_name,team2_id,team2_name\n"
        "val,game-1,9.1,true,A,Team A,B,Team B\n",
        encoding="utf-8",
    )
    (data_root / "val" / "events_synthetic_grid.jsonl.zst").touch()
    monkeypatch.setenv("STL_DATA_DIR", str(data_root))

    outputs = []
    for run in (1, 2):
        out_dir = tmp_path / f"run-{run}"
        cache_dir = out_dir / "cache_rounds"
        cache_dir.mkdir(parents=True)
        with (cache_dir / "synthetic.pkl").open("wb") as cache_file:
            pickle.dump(result, cache_file)
        monkeypatch.setattr(build_rounds, "OUT", str(out_dir))
        build_rounds.main()
        outputs.append((out_dir / "rounds_Ascent.json").read_bytes())

    assert outputs[0] == outputs[1]
    report = json.loads(outputs[0])
    assert list(report["player_names"]) == sorted(report["player_names"])