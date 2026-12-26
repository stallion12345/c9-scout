import pytest

from pipeline.common import CLASS, ROLE, norm, parse_ts, wilson


def test_shared_maps_and_normalization_keep_existing_values():
    assert CLASS["vandal"] == "rifle"
    assert CLASS["operator"] == "sniper"
    assert CLASS["bandit"] == "pistol"
    assert ROLE["jett"] == "duelist"
    assert ROLE["sage"] == "sentinel"
    assert norm("Omen #1") == "omen"


def test_parse_ts_accepts_iso_timestamps_and_returns_none_for_invalid_values():
    assert parse_ts("1970-01-01T00:00:12.500Z") == 12.5
    assert parse_ts(12.5) is None
    assert parse_ts("not-a-timestamp") is None


def test_wilson_interval_for_half_successes():
    lower, upper = wilson(5, 10)

    assert lower == pytest.approx(0.2366, abs=0.0001)
    assert upper == pytest.approx(0.7634, abs=0.0001)