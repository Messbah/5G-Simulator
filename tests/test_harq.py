import itertools

import numpy as np
import pytest

from fiveg import harq


def test_hamming_corrects_every_single_bit_error():
    for d in itertools.product((0, 1), repeat=4):
        c = harq.hamming_encode(d)
        assert len(c) == 7
        assert harq.hamming_decode(c) == (list(d), 0)
        for e in range(7):
            cc = c.copy()
            cc[e] ^= 1
            assert harq.hamming_decode(cc) == (list(d), e + 1)


def test_hamming_two_errors_are_not_fixed():
    c = harq.hamming_encode([1, 0, 1, 1])
    c[0] ^= 1
    c[1] ^= 1
    assert harq.hamming_decode(c)[0] != [1, 0, 1, 1]


def test_hamming_input_checks():
    with pytest.raises(ValueError):
        harq.hamming_encode([1, 0, 1])
    with pytest.raises(ValueError):
        harq.hamming_decode([0] * 6)


def test_coding_lowers_block_errors():
    for p in (0.01, 0.05, 0.1):
        assert harq.hamming_block_error(p) < harq.uncoded_block_error(p)
    assert harq.hamming_block_error(0.01) == pytest.approx(0.00203, abs=1e-5)


def test_combined_sinr():
    assert harq.combined_sinr_db([5.0], "chase") == pytest.approx(5.0)
    assert harq.combined_sinr_db([5, 5], "chase") == pytest.approx(5 + 10 * np.log10(2))
    assert harq.combined_sinr_db([5, 5], "none") == 5
    assert harq.combined_sinr_db([5, 5], "ir", 4) > harq.combined_sinr_db([5, 5], "chase")
    assert harq.combined_sinr_db([3.0], "ir", 6) == pytest.approx(3.0)
    with pytest.raises(ValueError):
        harq.combined_sinr_db([1], "magic")


def test_decode_prob_increases_with_retransmissions():
    one = harq.decode_prob([4.0], 8, "chase")
    two = harq.decode_prob([4.0, 4.0], 8, "chase")
    assert two > one
    assert harq.decode_prob([8.1], 8, "none") == pytest.approx(0.9)


def test_simulate_at_threshold_without_fading():
    r = harq.simulate(8.1, 8, "none", 4, fading=False, n=40000)
    assert r["first_bler"] == pytest.approx(0.1, abs=0.01)
    assert r["by_tx"].sum() + r["lost"] == pytest.approx(1.0)


def test_combining_ranking():
    res = {m: harq.simulate(5.0, 8, m, 4, fading=False, n=20000, seed=2) for m in harq.MODES}
    assert res["none"]["lost"] > 0.5
    assert res["chase"]["lost"] < 0.01
    assert res["ir"]["mean_tx"] <= res["chase"]["mean_tx"]
    assert res["ir"]["efficiency"] >= res["chase"]["efficiency"] > res["none"]["efficiency"]


def test_simulate_checks_inputs():
    with pytest.raises(ValueError):
        harq.simulate(5, 8, "magic")
    with pytest.raises(ValueError):
        harq.simulate(5, 8, "chase", max_tx=0)


def test_stop_and_wait():
    assert harq.stop_and_wait_share(1, 4) == 0.25
    assert harq.stop_and_wait_share(8, 4) == 1.0
    with pytest.raises(ValueError):
        harq.stop_and_wait_share(0, 4)


def test_helpers():
    assert harq.best_cqi_for(10.0) == 8
    assert harq.best_cqi_for(-20) == 1
    assert harq.residual_after(0.1, 3) == pytest.approx(1e-3)
