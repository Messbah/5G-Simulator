"""Tests for fiveg.baseband – NR downlink baseband chain."""
import math
import numpy as np
import pytest
from fiveg import baseband


def test_crc24a_length():
    bits = np.zeros(100, dtype=np.uint8)
    crc = baseband.crc24a(bits)
    assert len(crc) == 24


def test_crc24a_nonzero_for_nonzero_input():
    # CRC of a non-trivial input is non-zero
    bits = np.array([1, 0, 1, 0, 1, 1, 0, 0] * 10, dtype=np.uint8)
    crc = baseband.crc24a(bits)
    assert crc.sum() > 0


def test_crc24a_changes_with_flip():
    bits = np.zeros(100, dtype=np.uint8)
    crc1 = baseband.crc24a(bits)
    bits[0] = 1
    crc2 = baseband.crc24a(bits)
    assert not np.array_equal(crc1, crc2)


def test_select_bg1_large_tb():
    assert baseband.select_base_graph(10000, 0.5) == 1


def test_select_bg2_small_tb():
    assert baseband.select_base_graph(100, 0.3) == 2


def test_select_bg2_low_rate():
    assert baseband.select_base_graph(5000, 0.20) == 2


def test_lifting_size_in_valid_set():
    z_set = {2, 4, 8, 16, 24, 32, 40, 48, 56, 64, 72, 80, 96, 112, 128,
             144, 160, 176, 192, 208, 224, 240, 256, 288, 320, 352, 384}
    assert baseband.lifting_size(100) in z_set


def test_lifting_size_satisfies_constraint_bg1():
    k = 500
    z = baseband.lifting_size(k, bg=1)
    assert 22 * z >= k


def test_lifting_size_satisfies_constraint_bg2():
    k = 200
    z = baseband.lifting_size(k, bg=2)
    assert 10 * z >= k


def test_segment_single_block():
    seg = baseband.segment_transport_block(1000, bg=1)
    assert seg["C"] == 1
    assert seg["K"] > 0
    assert seg["filler_bits"] >= 0


def test_segment_multiple_blocks():
    seg = baseband.segment_transport_block(50000, bg=1)
    assert seg["C"] > 1


def test_qam_symbols_shape():
    bits = np.array([0, 1, 0, 1, 0, 1, 0, 1], dtype=np.uint8)
    syms = baseband.qam_symbols(bits, 4)
    assert syms.shape == (2,)


def test_qam_symbols_unit_power_qpsk():
    rng = np.random.default_rng(0)
    bits = rng.integers(0, 2, 2000, dtype=np.uint8)
    syms = baseband.qam_symbols(bits, 2)
    assert math.isclose(np.mean(np.abs(syms) ** 2), 1.0, rel_tol=0.05)


def test_qam_symbols_unit_power_64qam():
    rng = np.random.default_rng(1)
    bits = rng.integers(0, 2, 6000, dtype=np.uint8)
    syms = baseband.qam_symbols(bits, 6)
    assert math.isclose(np.mean(np.abs(syms) ** 2), 1.0, rel_tol=0.05)


def test_qam_symbols_bad_length():
    with pytest.raises(ValueError):
        baseband.qam_symbols(np.zeros(5, dtype=np.uint8), 4)


def test_ofdm_modulate_length():
    syms = np.ones(64, dtype=complex)
    out = baseband.ofdm_modulate(syms, n_fft=128, cp_len=9)
    assert len(out) == 128 + 9


def test_ofdm_modulate_cp_prefix():
    syms = np.ones(64, dtype=complex)
    out = baseband.ofdm_modulate(syms, n_fft=128, cp_len=9)
    # CP is a copy of the last cp_len samples of the OFDM symbol body
    np.testing.assert_allclose(out[:9], out[128:128 + 9], atol=1e-10)


def test_tbs_from_ninfo_positive():
    tbs = baseband.tbs_from_ninfo(1000.0, 0.5, 6)
    assert tbs > 0


def test_tbs_increases_with_ninfo():
    t1 = baseband.tbs_from_ninfo(500.0, 0.5, 6)
    t2 = baseband.tbs_from_ninfo(2000.0, 0.5, 6)
    assert t2 > t1


def test_rate_match_bits_positive():
    rm = baseband.rate_match(100, 2, 6, 0.5)
    assert rm["bits_per_slot"] > 0
    assert rm["info_bits"] > 0
    assert 0 < rm["actual_rate"] <= 1
