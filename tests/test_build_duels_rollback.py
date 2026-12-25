from scratch import build_duels


def _kill_event():
    return {
        "type": "player-killed-player",
        "actor": {
            "id": "attacker",
            "state": {"teamId": "team-a", "side": "attacking", "game": {}},
            "stateDelta": {"round": {"weaponKills": {"vandal": 1}}},
        },
        "target": {
            "id": "victim",
            "state": {"teamId": "team-b", "game": {}},
        },
    }


def test_rollback_discards_only_unflushed_kills(monkeypatch):
    events = [
        {
            "type": "round-ended-freezetime",
            "seriesState": {
                "games": [
                    {
                        "id": "game-1",
                        "map": {"name": "Ascent"},
                        "titleVersion": "9.00",
                        "teams": [],
                    }
                ]
            },
        },
        _kill_event(),
        {"type": "round-rollback!"},
        _kill_event(),
        {"type": "game-ended-round"},
    ]
    monkeypatch.setattr(build_duels, "read", lambda _path: iter([{"events": events}]))

    result = build_duels.process("in-memory-only", set(), set(), {})

    assert result["stats"]["rollback_events"] == 1
    assert result["stats"]["kills_dropped_by_rollback"] == 1
    assert result["stats"]["kills"] == 2
    assert sum(result["matchups"].values()) == 1