"""Tests for fiveg.pdsch – PDSCH resource allocation and TBS."""
import pytest
from fiveg import pdsch


def test_mcs_table1_mcs0_qpsk():
    assert pdsch.mcs_table(0, 1)["qm"] == 2


def test_mcs_table1_mcs27_64qam():
    assert pdsch.mcs_table(27, 1)["qm"] == 6


def test_mcs_table2_high_256qam():
    assert pdsch.mcs_table(27, 2)["qm"] == 8


def test_mcs_invalid_index():
    with pytest.raises(ValueError):
        pdsch.mcs_table(100, 1)


def test_mcs_invalid_table():
    with pytest.raises(ValueError):
        pdsch.mcs_table(0, 3)


def test_n_re_per_prb_positive():
    assert pdsch.n_re_per_prb() > 0


def test_n_re_per_prb_at_most_168():
    assert pdsch.n_re_per_prb() <= 168


def test_n_re_overhead_reduces():
    base = pdsch.n_re_per_prb(n_oh=0)
    with_oh = pdsch.n_re_per_prb(n_oh=12)
    assert with_oh < base


def test_tbs_increases_with_prb():
    assert pdsch.tbs_approximate(14, 25) > pdsch.tbs_approximate(14, 10)


def test_tbs_increases_with_layers():
    assert pdsch.tbs_approximate(14, 25, n_layers=4) > pdsch.tbs_approximate(14, 25, n_layers=1)


def test_tbs_positive():
    assert pdsch.tbs_approximate(0, 1) > 0


def test_riv_round_trip_simple():
    r = pdsch.riv(0, 10, 100)
    s, l = pdsch.riv_decode(r, 100)
    assert s == 0 and l == 10


def test_riv_round_trip_start():
    r = pdsch.riv(5, 10, 100)
    s, l = pdsch.riv_decode(r, 100)
    assert s == 5 and l == 10


def test_throughput_positive():
    assert pdsch.throughput_mbps(20, 25, 2, 0.5) > 0


def test_throughput_increases_with_layers():
    t1 = pdsch.throughput_mbps(14, 25, 1, 0.5)
    t4 = pdsch.throughput_mbps(14, 25, 4, 0.5)
    assert t4 > t1
