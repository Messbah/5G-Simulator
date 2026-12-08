"""Tests for fiveg.pucch – PUCCH formats and UCI capacity."""
import pytest
from fiveg import pucch


def test_format0_1bit_short():
    assert pucch.select_format(1, 2) == 0


def test_format1_1bit_many_syms():
    assert pucch.select_format(1, 10) == 1


def test_format2_many_bits_short():
    assert pucch.select_format(5, 1) == 2


def test_format3_many_bits_long():
    assert pucch.select_format(5, 10) == 3


def test_format0_sequences_unrestricted():
    assert pucch.format0_sequences(0) == 12


def test_format0_sequences_restricted():
    assert pucch.format0_sequences(2) == 6


def test_format2_prbs_one_bit():
    assert pucch.format2_prbs(1) >= 1


def test_format2_prbs_scales():
    assert pucch.format2_prbs(44) > pucch.format2_prbs(10)


def test_mux_capacity_format0():
    assert pucch.multiplexing_capacity(0) == 12


def test_mux_capacity_format4():
    assert pucch.multiplexing_capacity(4) == 4


def test_mux_capacity_format2_one():
    assert pucch.multiplexing_capacity(2) == 1


def test_mux_invalid_format():
    with pytest.raises(ValueError):
        pucch.multiplexing_capacity(5)


def test_harq_ack_format0_max():
    assert pucch.harq_ack_capacity(0, 2, 1) <= 2


def test_harq_ack_format2_scales():
    assert pucch.harq_ack_capacity(2, 2, 2) > pucch.harq_ack_capacity(2, 2, 1)


def test_detection_high_snr():
    assert pucch.detection_prob(20.0, 2, 0) > 0.90


def test_detection_low_snr():
    assert pucch.detection_prob(-10.0, 2, 0) < 0.80


def test_pucch_power_clamped():
    assert pucch.pucch_power_dbm(30.0, 10.0) <= 23.0
