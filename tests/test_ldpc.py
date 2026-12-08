import numpy as np
import pytest

from fiveg import ldpc as L


def codewords():
    return [np.array([(b >> i) & 1 for i in range(7)]) for b in range(128)
            if L.is_codeword(L.H_SMALL, [(b >> i) & 1 for i in range(7)])]


def test_parity_structure():
    assert L.H_SMALL.shape == (3, 7)
    assert len(L.check_nodes(L.H_SMALL)) == 3
    assert len(L.bit_nodes(L.H_SMALL)) == 7
    # 3 independent checks over 7 bits -> 2^(7-3) = 16 codewords
    assert len(codewords()) == 16


def test_syndrome_and_codeword():
    cw = codewords()[5]
    assert not L.syndrome(L.H_SMALL, cw).any()
    assert L.is_codeword(L.H_SMALL, cw)
    bad = cw.copy()
    bad[0] ^= 1
    assert L.syndrome(L.H_SMALL, bad).any()
    assert not L.is_codeword(L.H_SMALL, bad)


def test_bit_flip_corrects_errors_in_well_connected_bits():
    cw = codewords()[5]
    # bits 0..3 sit in two or three checks and are correctable by bit-flipping
    for e in range(4):
        r = cw.copy()
        r[e] ^= 1
        dec, iters, ok, hist = L.bit_flip_decode(L.H_SMALL, r)
        assert ok and np.array_equal(dec, cw)
        assert iters >= 1 and len(hist) >= 2


def test_bit_flip_leaves_valid_codeword_unchanged():
    cw = codewords()[3]
    dec, iters, ok, _ = L.bit_flip_decode(L.H_SMALL, cw)
    assert ok and iters == 0 and np.array_equal(dec, cw)


def test_sum_product_decodes_a_noisy_codeword():
    cw = codewords()[9]
    soft = np.where(cw == 0, 1.0, -1.0)
    rng = np.random.default_rng(0)
    ok_count = 0
    for _ in range(50):
        rx = soft + 0.5 * rng.normal(size=7)
        dec, _, ok = L.sum_product_decode(L.H_SMALL, L.llr_from_channel(rx, 1.0))
        ok_count += int(np.array_equal(dec, cw))
    assert ok_count > 40           # most light-noise cases decode correctly


def test_shannon_limit_rises_with_rate():
    r = [L.shannon_limit_db(x) for x in (1 / 3, 1 / 2, 2 / 3, 0.9)]
    assert r == sorted(r)
    with pytest.raises(ValueError):
        L.shannon_limit_db(1.0)


def test_waterfall_shape():
    thr = L.shannon_limit_db(0.5) + 1.5
    assert L.waterfall_bler(thr, 0.5) == pytest.approx(0.5, abs=1e-6)
    assert L.waterfall_bler(thr + 5, 0.5) < 1e-2
    assert L.waterfall_bler(thr - 5, 0.5) > 0.99
    # longer blocks have a steeper waterfall
    hi = L.waterfall_bler(thr + 2, 0.5, block_bits=8448)
    lo = L.waterfall_bler(thr + 2, 0.5, block_bits=100)
    assert hi < lo


def test_coding_gain_positive_and_larger_for_lower_rate():
    g_low = L.coding_gain_db(1 / 3)
    g_high = L.coding_gain_db(0.8)
    assert g_low > g_high > 0


def test_redundancy_version_windows():
    assert L.RV_ORDER == (0, 2, 3, 1)
    assert L.circular_buffer_bits(12, 0, 6) == [0, 1, 2, 3, 4, 5]
    assert L.circular_buffer_bits(12, 3, 6) == [6, 7, 8, 9, 10, 11]
    assert L.circular_buffer_bits(12, 1, 4) == [9, 10, 11, 0]     # wraps around
    with pytest.raises(ValueError):
        L.circular_buffer_bits(12, 7, 6)


def test_combined_rate_drops_with_more_rvs():
    info, n_coded = 100, 300
    r1 = L.combined_rate_after_rvs(info, 100, 1, n_coded)
    r2 = L.combined_rate_after_rvs(info, 100, 2, n_coded)
    assert r1 == pytest.approx(1.0)
    assert r2 == pytest.approx(0.5)
    assert L.combined_rate_after_rvs(info, 100, 5, n_coded) == pytest.approx(info / n_coded)
