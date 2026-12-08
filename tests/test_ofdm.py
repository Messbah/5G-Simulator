import numpy as np
import pytest

from fiveg import ofdm


@pytest.fixture
def X():
    return ofdm.random_symbols(10, 12, 2, np.random.default_rng(4))


def test_cp_lengths_match_3gpp():
    # TS 38.211: normal CP = 144*64*Tc/2^mu -> 4.69 / 2.34 / 1.17 / 0.59 us
    assert ofdm.nr_cp_us(0) == pytest.approx(4.6875, abs=1e-4)
    assert ofdm.nr_cp_us(1) == pytest.approx(2.34375, abs=1e-4)
    assert ofdm.nr_cp_us(3) == pytest.approx(0.5859, abs=1e-4)
    assert ofdm.nr_cp_us(2, extended=True) == pytest.approx(4.1667, abs=1e-4)
    with pytest.raises(ValueError):
        ofdm.nr_cp_us(1, extended=True)


def test_cp_is_same_share_of_every_numerology():
    fr = [ofdm.cp_fraction(mu) for mu in range(4)]
    assert fr == pytest.approx([144 / 2048] * 4)
    assert ofdm.cp_overhead(fr[0]) == pytest.approx(0.0657, abs=1e-4)
    with pytest.raises(ValueError):
        ofdm.cp_overhead(-0.1)


def test_useful_symbol_is_one_over_scs():
    assert ofdm.useful_symbol_us(0) == pytest.approx(66.667, abs=1e-3)
    assert ofdm.useful_symbol_us(1) == pytest.approx(33.333, abs=1e-3)


def test_echo_path_length():
    assert ofdm.echo_path_m(1.0) == pytest.approx(299.79, abs=0.01)
    assert ofdm.echo_path_m(ofdm.nr_cp_us(1)) == pytest.approx(702.6, abs=0.5)


def test_constellations_have_unit_power():
    for qm, n in ((2, 4), (4, 16), (6, 64)):
        pts = ofdm.qam_points(qm)
        assert len(pts) == n
        assert np.mean(np.abs(pts) ** 2) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        ofdm.qam_points(3)


def test_clean_channel_is_perfect(X):
    r = ofdm.run_link(X, cp=0.07)
    assert r["evm"] < 1e-10


@pytest.mark.parametrize("delay", [0.01, 0.035, 0.069])
def test_echo_inside_cp_is_removed_exactly(X, delay):
    r = ofdm.run_link(X, cp=0.07, delay=delay, echo=0.7 * np.exp(0.8j))
    assert r["evm"] < 1e-10
    assert not r["isi"]


def test_echo_longer_than_cp_causes_interference(X):
    short = ofdm.run_link(X, cp=0.07, delay=0.10, echo=0.6)
    long_ = ofdm.run_link(X, cp=0.07, delay=0.30, echo=0.6)
    assert short["isi"] and long_["isi"]
    assert short["evm"] > 0.05
    assert long_["evm"] > short["evm"]


def test_without_cp_even_a_short_echo_hurts(X):
    assert ofdm.run_link(X, cp=0.0, delay=0.02, echo=0.6)["evm"] > 0.02
    assert ofdm.run_link(X, cp=0.07, delay=0.02, echo=0.6)["evm"] < 1e-10


def test_longer_cp_survives_longer_echo(X):
    assert ofdm.run_link(X, cp=0.25, delay=0.2, echo=0.6)["evm"] < 1e-10


def test_frequency_error_breaks_orthogonality(X):
    e = [ofdm.run_link(X, cp=0.07, cfo=c)["evm"] for c in (0.0, 0.02, 0.1, 0.3)]
    assert e[0] < 1e-10
    assert e[1] < e[2] < e[3]


def test_noise_sets_evm(X):
    r = ofdm.run_link(X, cp=0.07, snr_db=20, rng=np.random.default_rng(0))
    assert r["evm_db"] == pytest.approx(-20, abs=1.5)


def test_symbol_errors(X):
    assert ofdm.symbol_errors(X, X) == 0
    assert ofdm.symbol_errors(-X, X) == 1.0


def test_channel_response_shape_and_values():
    h = ofdm.channel_response(8, 0.0, 0.5)
    assert h == pytest.approx([1.5] * 8)
    h = ofdm.channel_response(8, 0.5, 1.0)       # echo cancels on odd subcarriers
    assert np.abs(h[0]) == pytest.approx(0.0, abs=1e-12)
    assert np.abs(h[1]) == pytest.approx(2.0)


def test_receiver_needs_enough_samples(X):
    with pytest.raises(ValueError):
        ofdm.receive(X, 0.07, m=20)
