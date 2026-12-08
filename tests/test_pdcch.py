"""Tests for fiveg.pdcch – PDCCH and DCI."""
import pytest
from fiveg import pdcch


def test_cce_count_minimum():
    # 6 RBs × 1 sym = 6 REGs = 1 CCE
    assert pdcch.cce_count(6, 1) == 1


def test_cce_count_larger():
    # 24 RBs × 1 sym = 24 REGs = 4 CCEs
    assert pdcch.cce_count(24, 1) == 4


def test_cce_count_multi_sym():
    assert pdcch.cce_count(12, 2) == 4  # 24 REGs / 6 = 4


def test_candidates_al1_bounded():
    assert pdcch.candidates(1, 10) <= 10


def test_candidates_al16_bounded():
    assert pdcch.candidates(16, 32) <= 2


def test_candidates_invalid_al():
    with pytest.raises(ValueError):
        pdcch.candidates(3, 10)


def test_total_blind_decodes_positive():
    assert pdcch.total_blind_decodes(24, 1) > 0


def test_dci_payload_0_0():
    assert pdcch.dci_payload_bits("0_0") > 0


def test_dci_payload_1_1_larger():
    assert pdcch.dci_payload_bits("1_1") > pdcch.dci_payload_bits("1_0")


def test_dci_invalid_format():
    with pytest.raises(ValueError):
        pdcch.dci_payload_bits("9_9")


def test_polar_encoded_min():
    # 28 + 24 = 52 → next power of 2 is 64
    assert pdcch.polar_encoded_length(28) == 64


def test_polar_encoded_cap():
    assert pdcch.polar_encoded_length(1000) == 512


def test_decode_prob_high_snr():
    assert pdcch.decode_success_prob(20.0, 1) > 0.90


def test_decode_prob_low_snr():
    assert pdcch.decode_success_prob(-10.0, 1) < 0.80


def test_false_alarm_small():
    # 44 candidates, 24-bit CRC
    assert pdcch.blind_decode_false_alarm(44) < 1e-3
