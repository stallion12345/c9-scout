import pytest

from pipeline.common import CLASS, ROLE, norm, wilson


def test_shared_maps_and_normalization_keep_existing_values():
    assert CLASS["vandal"] == "rifle"
    assert CLASS["operator"] == "sniper"
    assert ROLE["jett"] == "duelist"
    assert ROLE["sage"] == "sentinel"
    assert norm("Omen #1") == "omen"


def test_wilson_interval_for_half_successes():
    lower, upper = wilson(5, 10)

    assert lower == pytest.approx(0.2366, abs=0.0001)
    assert upper == pytest.approx(0.7634, abs=0.0001)