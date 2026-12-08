import numpy as np
import pytest

from fiveg import chanest as ce

NAME, N, BW = "TDL-C (NLOS, 7 taps)", 600, 20


def test_pilot_positions():
    assert list(ce.pilot_positions(12, 4)) == [0, 4, 8]
    assert list(ce.pilot_positions(12, 4, offset=1)) == [1, 5, 9]
    assert list(ce.pilot_positions(10, 1)) == list(range(10))
    with pytest.raises(ValueError):
        ce.pilot_positions(10, 0)


def test_ls_estimate_is_exact_without_noise():
    h = np.array([1 + 1j, 2 - 1j, 0.5j])
    assert np.allclose(ce.ls_estimate(h, np.ones(3)), h)


def test_interpolation_passes_through_pilots():
    idx = np.array([0, 4, 8])
    hp = np.array([1 + 0j, 0 + 1j, -1 + 0j])
    full = ce.interpolate(idx, hp, 9, "linear")
    assert np.allclose(full[idx], hp)
    assert np.allclose(full[2], 0.5 + 0.5j)       # halfway between pilot 0 and 1


def test_perfect_estimate_at_high_snr_dense_pilots():
    rng = np.random.default_rng(0)
    h = ce.true_channel(NAME, 100, N, BW, rng)
    _, hh = ce.estimate_channel(h, spacing=2, snr_db=40, rng=rng)
    assert ce.nmse_db(hh, h) < -25


def test_error_grows_when_pilots_too_sparse_for_delay_spread():
    rng = np.random.default_rng(1)
    def nmse(spacing):
        errs = []
        for _ in range(40):
            h = ce.true_channel(NAME, 1000, N, BW, rng)
            _, hh = ce.estimate_channel(h, spacing, 30, rng=rng)
            errs.append(ce.nmse_db(hh, h))
        return np.mean(errs)
    assert nmse(2) < nmse(12) < nmse(48)


def test_more_snr_better_estimate():
    rng = np.random.default_rng(2)
    def nmse(snr):
        errs = []
        for _ in range(40):
            h = ce.true_channel(NAME, 300, N, BW, rng)
            _, hh = ce.estimate_channel(h, 4, snr, rng=rng)
            errs.append(ce.nmse_db(hh, h))
        return np.mean(errs)
    assert nmse(30) < nmse(10) < nmse(0)


def test_averaging_neighbours_helps_at_low_snr():
    rng = np.random.default_rng(3)
    def nmse(avg):
        errs = []
        for _ in range(40):
            h = ce.true_channel(NAME, 100, N, BW, rng)
            _, hh = ce.estimate_channel(h, 2, 5, avg=avg, rng=rng)
            errs.append(ce.nmse_db(hh, h))
        return np.mean(errs)
    assert nmse(7) < nmse(1)


def test_max_pilot_spacing():
    # df = 20 MHz / 600 ~ 33.3 kHz; Nyquist for 100 ns = 10 MHz -> ~300 subcarriers
    assert ce.max_pilot_spacing(100, 20, 600) == pytest.approx(300, rel=1e-3)
    assert ce.max_pilot_spacing(1000, 20, 600) == pytest.approx(30, rel=1e-3)
    assert ce.max_pilot_spacing(0, 20, 600) == float("inf")


def test_time_correlation_drops_with_doppler():
    assert ce.time_correlation(0, 0.5) == pytest.approx(1.0)
    vals = [ce.time_correlation(f, 0.5) for f in (0, 50, 200, 500)]
    assert vals == sorted(vals, reverse=True)
    assert ce._j0(2.4048) == pytest.approx(0.0, abs=1e-4)   # first zero of J0
