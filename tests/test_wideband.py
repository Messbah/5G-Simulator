import numpy as np
import pytest

from fiveg import wideband as wb


def test_profiles_and_validation():
    assert "One tap (flat)" in wb.TDL_PROFILES
    with pytest.raises(ValueError):
        wb.profile("nope")


def test_scaling_to_rms_delay_spread():
    for name in ("TDL-A (NLOS, 5 taps)", "TDL-C (NLOS, 7 taps)", "Two taps (echo)"):
        d, p = wb.tap_delays_powers(name, 300)
        assert wb.rms_delay_spread_ns(d, p) == pytest.approx(300, rel=1e-6)
        assert p.sum() == pytest.approx(1.0)
    d, p = wb.tap_delays_powers("One tap (flat)", 300)
    assert wb.rms_delay_spread_ns(d, p) == 0.0


def test_coherence_bandwidth():
    assert wb.coherence_bandwidth_hz(300e-9) == pytest.approx(1 / (5 * 300e-9))
    assert wb.coherence_bandwidth_hz(0) == float("inf")
    # more delay spread -> narrower coherence bandwidth
    assert wb.coherence_bandwidth_hz(1000e-9) < wb.coherence_bandwidth_hz(100e-9)
    assert wb.coherence_bandwidth_in_subcarriers(300, 30) == pytest.approx(667e3 / 30e3, rel=1e-3)


def test_flat_channel_is_flat_across_frequency():
    f, g = wb.subcarrier_gains_db("One tap (flat)", 0, 20, 128, np.random.default_rng(0))
    assert g.max() - g.min() < 1e-6
    assert wb.flat_fraction(g) == 1.0


def test_more_delay_spread_more_selective():
    rng = np.random.default_rng(3)
    _, g_lo = wb.subcarrier_gains_db("TDL-C (NLOS, 7 taps)", 30, 20, 600, np.random.default_rng(3))
    _, g_hi = wb.subcarrier_gains_db("TDL-C (NLOS, 7 taps)", 1000, 20, 600, np.random.default_rng(3))
    assert wb.flat_fraction(g_hi) < wb.flat_fraction(g_lo)
    assert (g_hi.max() - g_hi.min()) > (g_lo.max() - g_lo.min())


def test_frequency_response_matches_manual_two_tap():
    delays = np.array([0.0, 1e-6])
    gains = np.array([1.0 + 0j, 1.0 + 0j])
    # at f = 0.5 MHz the second tap is half a cycle late -> they cancel
    h = wb.frequency_response(delays, [0.5, 0.5], [0.5e6], gains=gains)
    assert abs(h[0]) == pytest.approx(0.0, abs=1e-9)
    h = wb.frequency_response(delays, [0.5, 0.5], [0.0], gains=gains)
    assert abs(h[0]) == pytest.approx(2.0)


def test_frequency_diversity_gain_positive_and_grows():
    lo = wb.frequency_diversity_gain_db("TDL-C (NLOS, 7 taps)", 100, 20, 300, 300, seed=1)
    hi = wb.frequency_diversity_gain_db("TDL-C (NLOS, 7 taps)", 1000, 20, 300, 300, seed=1)
    assert lo["diversity_gain_db"] > 0
    assert hi["diversity_gain_db"] > lo["diversity_gain_db"]
    assert lo["wide_p10_db"] > lo["narrow_p10_db"]
