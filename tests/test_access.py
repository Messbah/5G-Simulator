import numpy as np
import pytest

from fiveg import access


def test_beam_directions_cover_sector():
    d = access.beam_directions(8, 120)
    assert len(d) == 8
    assert d[0] == pytest.approx(-52.5) and d[-1] == pytest.approx(52.5)
    assert np.allclose(np.diff(d), 15)
    with pytest.raises(ValueError):
        access.beam_directions(0)


def test_best_beam_points_at_the_phone():
    d = access.beam_directions(8)
    for i, ang in enumerate(d):
        assert access.best_beam(float(ang), 8) == i
    g = access.ssb_gains_db(float(d[3]), 8)
    assert g[3] == pytest.approx(10 * np.log10(8))


def test_more_beams_more_gain():
    assert access.ssb_gains_db(0.0, 16).max() > access.ssb_gains_db(0.0, 4).max()


def test_sweep_timing():
    assert access.sweep_duration_ms(8, 1) == pytest.approx(2.0)
    assert access.sweep_duration_ms(64, 3) == pytest.approx(4.0)
    assert access.mean_sync_wait_ms() == pytest.approx(10.0)


def test_preamble_collisions():
    assert access.unique_preamble_prob(1) == 1.0
    assert access.unique_preamble_prob(64) == pytest.approx((63 / 64) ** 63)
    assert access.expected_collisions(10) < access.expected_collisions(100)
    assert access.unique_preamble_prob(20, 128) > access.unique_preamble_prob(20, 64)
    with pytest.raises(ValueError):
        access.unique_preamble_prob(0)


def test_detect_prob():
    assert access.detect_prob(0) == pytest.approx(0.5)
    assert access.detect_prob(10) > 0.99
    assert access.detect_prob(-10) < 0.01


def test_rach_crowds_take_longer():
    few = access.simulate_rach(5, runs=60, seed=1)
    many = access.simulate_rach(150, runs=60, seed=1)
    assert few["success"] == pytest.approx(1.0)
    assert many["collision_share"] > few["collision_share"]
    assert many["mean_delay_ms"] > few["mean_delay_ms"]


def test_power_ramping_rescues_weak_phones():
    flat = access.simulate_rach(5, start_margin_db=-4, ramp_db=0, runs=100, seed=2)
    ramp = access.simulate_rach(5, start_margin_db=-4, ramp_db=3, runs=100, seed=2)
    assert ramp["success"] > flat["success"]
    assert ramp["success"] == pytest.approx(1.0)
    with pytest.raises(ValueError):
        access.simulate_rach(5, max_attempts=0)


def test_rrc_steps():
    assert len(access.steps_to_connect("IDLE")) > len(access.steps_to_connect("INACTIVE")) > 0
    assert access.steps_to_connect("CONNECTED") == []
    with pytest.raises(ValueError):
        access.steps_to_connect("ASLEEP")
