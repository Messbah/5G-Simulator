"""Tests for fiveg.prach – PRACH preamble generation and detection."""
import math
import numpy as np
import pytest
from fiveg import prach


def test_zc_constant_modulus():
    seq = prach.zc_sequence(1, 839)
    assert seq.shape == (839,)
    np.testing.assert_allclose(np.abs(seq), 1.0, atol=1e-10)


def test_zc_constant_modulus_short():
    seq = prach.zc_sequence(1, 139)
    np.testing.assert_allclose(np.abs(seq), 1.0, atol=1e-10)


def test_zc_different_roots():
    s1 = prach.zc_sequence(1, 839)
    s2 = prach.zc_sequence(2, 839)
    assert not np.allclose(s1, s2)


def test_zc_invalid_length():
    with pytest.raises(ValueError):
        prach.zc_sequence(1, 100)


def test_zc_invalid_root():
    with pytest.raises(ValueError):
        prach.zc_sequence(0, 839)


def test_cyclic_shift_length():
    seq = prach.zc_sequence(1, 839)
    shifted = prach.cyclic_shift(seq, 13)
    assert len(shifted) == len(seq)


def test_cyclic_shift_zero_is_identity():
    seq = prach.zc_sequence(1, 839)
    shifted = prach.cyclic_shift(seq, 0)
    np.testing.assert_array_equal(seq, shifted)


def test_preamble_shape():
    p = prach.preamble(0, 0, 13, 839)
    assert p.shape == (839,)


def test_preamble_different_shifts_differ():
    p0 = prach.preamble(0, 0, 13, 839)
    p1 = prach.preamble(0, 1, 13, 839)
    assert not np.allclose(p0, p1)


def test_rach_capacity_decreases_with_ncs():
    # Larger Ncs → fewer preambles per root
    assert prach.rach_capacity(13, 839) > prach.rach_capacity(76, 839)


def test_rach_capacity_ncs_zero():
    assert prach.rach_capacity(0, 839) == 1


def test_rach_capacity_exact():
    assert prach.rach_capacity(13, 839) == 839 // 13  # == 64


def test_detect_high_snr():
    result = prach.detect_preamble(20.0, ncs=13, seed=42)
    assert result["detected"] is True


def test_detect_returns_dict():
    result = prach.detect_preamble(-20.0, ncs=13, seed=0)
    assert "detected" in result
    assert "peak_db" in result
    assert "delay_samples" in result


def test_xcorr_peak_self():
    seq = prach.preamble(0, 0, 13, 839)
    best, pwr = prach.xcorr_peak(seq, [seq])
    assert best == 0
    assert pwr > 20  # very high peak when matching itself
