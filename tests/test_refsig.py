"""Tests for fiveg.refsig – NR reference signals."""
import numpy as np
import pytest
from fiveg import refsig


def test_pss_length():
    assert len(refsig.pss_sequence(0)) == 127


def test_pss_constant_magnitude():
    for n in (0, 1, 2):
        seq = refsig.pss_sequence(n)
        np.testing.assert_allclose(np.abs(seq), 1.0, atol=1e-10)


def test_pss_different_roots():
    s0 = refsig.pss_sequence(0)
    s1 = refsig.pss_sequence(1)
    assert not np.allclose(s0, s1)


def test_pss_invalid_root():
    with pytest.raises(ValueError):
        refsig.pss_sequence(3)


def test_sss_length():
    assert len(refsig.sss_sequence(0, 0)) == 127


def test_sss_different_params():
    s0 = refsig.sss_sequence(0, 0)
    s1 = refsig.sss_sequence(1, 0)
    assert not np.allclose(s0, s1)


def test_cell_id_formula():
    assert refsig.cell_id(335, 2) == 3 * 335 + 2


def test_cell_id_min():
    assert refsig.cell_id(0, 0) == 0


def test_cell_id_max():
    assert refsig.cell_id(335, 2) == 1007


def test_dmrs_type_a_first_position():
    pos = refsig.dmrs_positions("A", 14)
    assert pos[0] == 2


def test_dmrs_type_b_first_position():
    pos = refsig.dmrs_positions("B", 7)
    assert pos[0] == 0


def test_dmrs_invalid_type():
    with pytest.raises(ValueError):
        refsig.dmrs_positions("C", 14)


def test_csi_rs_re_count_density1():
    assert refsig.csi_rs_re_count(1, 25) == 25


def test_csi_rs_re_count_density3():
    assert refsig.csi_rs_re_count(3, 25) == 75


def test_csi_rs_invalid_density():
    with pytest.raises(ValueError):
        refsig.csi_rs_re_count(2, 25)


def test_srs_length():
    assert len(refsig.srs_sequence(1, 0, 0, 36)) == 36


def test_srs_constant_magnitude():
    seq = refsig.srs_sequence(1, 0, 0, 36)
    np.testing.assert_allclose(np.abs(seq), 1.0, atol=1e-10)


def test_ptrs_low_rate_no_ptrs():
    result = refsig.ptrs_threshold(2, 4)
    assert result["use_ptrs"] is False


def test_ptrs_high_rate_uses_ptrs():
    result = refsig.ptrs_threshold(6, 50)
    assert result["use_ptrs"] is True


def test_ptrs_threshold_dict_keys():
    r = refsig.ptrs_threshold(4, 25)
    assert "use_ptrs" in r and "K_ptrs" in r and "L_ptrs" in r
