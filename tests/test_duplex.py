import pytest

from fiveg import duplex


def test_parse_pattern():
    assert duplex.parse_pattern(" dddsu ") == "DDDSU"
    for bad in ("", "DDX", "D D"):
        with pytest.raises(ValueError):
            duplex.parse_pattern(bad)


def test_special_slot_must_have_14_symbols():
    assert duplex.check_special((10, 2, 2)) == (10, 2, 2)
    with pytest.raises(ValueError):
        duplex.check_special((10, 2, 3))
    with pytest.raises(ValueError):
        duplex.check_special((16, -2, 0))


def test_symbol_directions():
    s = duplex.symbol_directions("DSU", (10, 2, 2))
    assert len(s) == 42
    assert s[:14] == "D" * 14
    assert s[14:28] == "D" * 10 + "GG" + "UU"
    assert s[28:] == "U" * 14


def test_dddsu_split():
    sp = duplex.symbol_split("DDDSU")
    assert sp["dl"] == pytest.approx(52 / 70)
    assert sp["ul"] == pytest.approx(16 / 70)
    assert sp["guard"] == pytest.approx(2 / 70)
    assert sum(sp.values()) == pytest.approx(1.0)


def test_more_uplink_slots_more_uplink():
    a = duplex.symbol_split("DDDSU")["ul"]
    b = duplex.symbol_split("DDSUU")["ul"]
    c = duplex.symbol_split("DSUUU")["ul"]
    assert a < b < c


def test_period():
    assert duplex.period_ms("DDDSU", 1) == pytest.approx(2.5)
    assert duplex.period_ms("DDDDDDDSUU", 1) == pytest.approx(5.0)
    assert duplex.period_ms("DDDSU", 0) == pytest.approx(5.0)


def test_tdd_rates():
    dl, ul = duplex.tdd_rates(1000, "DDDSU")
    assert dl == pytest.approx(742.857, abs=1e-3)
    assert ul == pytest.approx(228.571, abs=1e-3)


def test_guard_radius():
    # 2 symbols at 30 kHz = 71.4 us -> round trip covers 10.7 km
    assert duplex.guard_radius_km(1, 2) == pytest.approx(10.71, abs=0.01)
    assert duplex.guard_radius_km(1, 4) == pytest.approx(2 * duplex.guard_radius_km(1, 2))
    assert duplex.guard_radius_km(0, 2) == pytest.approx(2 * duplex.guard_radius_km(1, 2))
    assert duplex.guard_radius_km(1, 2, switch_us=1e6) == 0.0
    assert duplex.round_trip_us(duplex.guard_radius_km(1, 2)) == pytest.approx(2 * 1000 / 28, rel=1e-6)


def test_uplink_waits_longer_than_downlink_in_dl_heavy_pattern():
    d = duplex.mean_wait_ms("DDDSU", 1, "D")
    u = duplex.mean_wait_ms("DDDSU", 1, "U")
    assert d < u
    assert d > duplex.fdd_mean_wait_ms(1)
    assert duplex.fdd_mean_wait_ms(1) == pytest.approx(0.25)


def test_wait_matches_simple_cases():
    # all-downlink: one chance every slot -> half a slot
    assert duplex.mean_wait_ms("DDDD", 1, "D") == pytest.approx(0.25)
    # one uplink slot every 5 slots (no uplink in S): gap 2.5 ms -> mean 1.25 ms
    assert duplex.mean_wait_ms("DDDSU", 1, "U", special=(14, 0, 0)) == pytest.approx(1.25)
    assert duplex.mean_wait_ms("DDDD", 1, "U") == float("inf")
    with pytest.raises(ValueError):
        duplex.mean_wait_ms("DDDSU", 1, "X")


def test_neighbour_conflicts():
    assert duplex.conflict_fraction("DDDSU", "DDDSU") == 0.0
    assert duplex.conflict_fraction("DDDSU", "DSUUU") > duplex.conflict_fraction("DDDSU", "DDSUU") > 0
    # different period lengths are aligned by repetition
    assert 0 <= duplex.conflict_fraction("DDDSU", "DDDDDDDSUU") <= 1
