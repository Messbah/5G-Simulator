"""Tests for fiveg.pusch – PUSCH and uplink power control."""
import pytest
from fiveg import pusch


def test_dfts_valid_72():
    # 72 = 8 × 9 = 2^3 × 3^2
    assert pusch.is_dfts_ofdm_valid(72) is True


def test_dfts_valid_120():
    # 120 = 8 × 15 = 2^3 × 3 × 5
    assert pusch.is_dfts_ofdm_valid(120) is True


def test_dfts_invalid_11():
    assert pusch.is_dfts_ofdm_valid(11) is False


def test_dfts_invalid_7():
    assert pusch.is_dfts_ofdm_valid(7) is False


def test_dfts_valid_1():
    assert pusch.is_dfts_ofdm_valid(1) is True


def test_papr_cp_ofdm_higher():
    assert pusch.papr_db("cp_ofdm") > pusch.papr_db("dfts_ofdm")


def test_papr_invalid_waveform():
    with pytest.raises(ValueError):
        pusch.papr_db("unknown")


def test_pusch_power_clamped_to_max():
    p = pusch.pusch_power_dbm(-60.0, 170.0, 25)
    assert p <= 23.0


def test_pusch_power_increases_with_path_loss():
    p_low = pusch.pusch_power_dbm(-80.0, 100.0, 25)
    p_high = pusch.pusch_power_dbm(-80.0, 120.0, 25)
    assert p_high >= p_low


def test_pusch_power_increases_with_prb():
    p1 = pusch.pusch_power_dbm(-80.0, 100.0, 1)
    p25 = pusch.pusch_power_dbm(-80.0, 100.0, 25)
    assert p25 > p1


def test_coverage_gain_positive():
    assert pusch.coverage_gain_db(100, 10) > 0


def test_coverage_gain_zero_when_equal():
    import math
    assert math.isclose(pusch.coverage_gain_db(25, 25), 0.0, abs_tol=1e-9)


def test_coverage_gain_invalid():
    with pytest.raises(ValueError):
        pusch.coverage_gain_db(0, 10)


def test_uci_overhead_bounded():
    # At most 20 % of 1000 = 200 REs
    assert pusch.uci_overhead_re(2, 11, 1000) <= 200


def test_uci_overhead_zero_bits():
    assert pusch.uci_overhead_re(0, 0, 1000) == 0


def test_effective_code_rate_range():
    r = pusch.effective_code_rate(1000, 500, 50, 6)
    assert 0 < r <= 1.0
