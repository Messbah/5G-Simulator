import math

import numpy as np
import pytest

from fiveg import channel, latency, link, mimo, mobility, network, nr, propagation, scheduler, slicing


# ---------------------------------------------------------------- nr
def test_numerology_scaling():
    assert nr.Numerology(0).scs_khz == 15
    assert nr.Numerology(1).scs_khz == 30
    assert nr.Numerology(3).scs_khz == 120
    assert nr.Numerology(1).slot_ms == 0.5
    assert nr.Numerology(3).slots_per_frame == 80
    with pytest.raises(ValueError):
        nr.Numerology(5)


def test_prb_table_and_errors():
    assert nr.n_prb(1, 100) == 273
    assert nr.n_prb(3, 400) == 264
    with pytest.raises(ValueError):
        nr.n_prb(1, 7)


def test_peak_rate_matches_38306_example():
    # 100 MHz, 30 kHz, 4 layers, 256QAM, FR1 -> about 2.34 Gbit/s
    assert nr.peak_rate_mbps(1, 100, layers=4) == pytest.approx(2337, rel=0.01)


def test_peak_rate_scales_with_layers():
    assert nr.peak_rate_mbps(1, 100, layers=2) == pytest.approx(
        2 * nr.peak_rate_mbps(1, 100, layers=1))


def test_frequency_range():
    assert nr.frequency_range(3.5) == "FR1"
    assert nr.frequency_range(28) == "FR2"


# ---------------------------------------------------------------- propagation
def test_fspl_known_value():
    # 1 km at 1 GHz = 92.45 dB
    assert float(propagation.fspl_db(1000, 1.0)) == pytest.approx(92.45, abs=0.01)


def test_fspl_6db_per_distance_doubling():
    a = float(propagation.fspl_db(100, 3.5))
    b = float(propagation.fspl_db(200, 3.5))
    assert b - a == pytest.approx(6.02, abs=0.01)


def test_higher_frequency_more_loss():
    assert propagation.fspl_db(500, 28) > propagation.fspl_db(500, 3.5)


def test_nlos_not_better_than_los():
    d = np.array([50, 200, 800])
    los = propagation.uma_path_loss_db(d, 3.5, True)
    nlos = propagation.uma_path_loss_db(d, 3.5, False)
    assert np.all(nlos >= los)


def test_los_probability_decreases():
    p = propagation.los_probability_uma(np.array([10, 100, 500, 1000]))
    assert p[0] == 1.0
    assert np.all(np.diff(p) <= 0)


def test_thermal_noise():
    # 1 Hz, 0 dB NF -> -174 dBm
    assert propagation.thermal_noise_dbm(1.0, 0.0) == pytest.approx(-174.0)
    # 100 MHz, 7 dB NF
    assert propagation.thermal_noise_dbm(100e6, 7.0) == pytest.approx(-87.0, abs=0.01)


def test_max_range_monotonic_in_frequency():
    low = propagation.max_range_m(43, -100, 0.7)
    high = propagation.max_range_m(43, -100, 28.0)
    assert low > high > 0


def test_db_roundtrip():
    assert float(propagation.lin_to_db(propagation.db_to_lin(13.0))) == pytest.approx(13.0)


# ---------------------------------------------------------------- channel
def test_doppler():
    # 120 km/h at 3.5 GHz ~ 389 Hz
    assert channel.doppler_hz(120, 3.5) == pytest.approx(388.9, abs=0.5)


def test_rayleigh_mean_one():
    h = channel.rayleigh_power(200_000, np.random.default_rng(1))
    assert h.mean() == pytest.approx(1.0, abs=0.02)


def test_rician_mean_one_and_less_variance():
    rng = np.random.default_rng(2)
    ray = channel.rayleigh_power(100_000, rng)
    ric = channel.rician_power(100_000, 10.0, rng)
    assert ric.mean() == pytest.approx(1.0, abs=0.03)
    assert ric.var() < ray.var()


def test_clarke_correlation_depends_on_doppler():
    dt = 1e-3
    slow = channel.clarke_fading_power(2000, 5.0, dt, np.random.default_rng(3))
    fast = channel.clarke_fading_power(2000, 300.0, dt, np.random.default_rng(3))

    def lag1(x):
        return np.corrcoef(x[:-1], x[1:])[0, 1]

    assert lag1(slow) > lag1(fast)


def test_sinr_with_and_without_interference():
    clean = float(channel.sinr_db(-70, None, -90))
    assert clean == pytest.approx(20.0, abs=0.01)
    noisy = float(channel.sinr_db(-70, [-70], -90))
    assert noisy < 1.0  # equal-power interferer -> ~0 dB


# ---------------------------------------------------------------- link
def test_cqi_mapping():
    assert link.sinr_to_cqi(-20) == 0
    assert link.sinr_to_cqi(30) == 15
    assert link.sinr_to_cqi(0.2) == 4
    assert np.all(np.diff(link.sinr_to_cqi(np.linspace(-10, 30, 100))) >= 0)


def test_bler_is_ten_percent_at_threshold():
    for e in link.CQI_TABLE:
        assert float(link.bler(e.sinr_threshold_db, e.cqi)) == pytest.approx(0.1, abs=1e-6)


def test_bler_decreases_with_sinr():
    s = np.linspace(0, 20, 50)
    b = link.bler(s, 8)
    assert np.all(np.diff(b) <= 0)


def test_efficiency_below_shannon():
    for s in np.linspace(-5, 25, 31):
        cqi = int(link.sinr_to_cqi(s))
        assert float(link.spectral_efficiency(cqi)) <= float(link.shannon_efficiency(s)) + 1e-9


def test_rate_below_peak_and_zero_out_of_range():
    peak = nr.peak_rate_mbps(1, 100, layers=1, qm=6)
    assert float(link.rate_mbps(40, 1, 100)) <= peak * 1.05
    assert float(link.rate_mbps(-30, 1, 100)) == 0.0


def test_rate_scales_with_prb_share():
    full = float(link.rate_mbps(15, 1, 100))
    half = float(link.rate_mbps(15, 1, 100, prb_share=0.5))
    assert half == pytest.approx(full / 2)


def test_goodput_not_above_rate():
    assert float(link.rate_mbps(10, 1, 100, with_bler=True)) <= float(link.rate_mbps(10, 1, 100))


# ---------------------------------------------------------------- mimo
def test_array_gain_peak_is_n():
    assert float(mimo.array_gain(8, 0.0, 0.0)) == pytest.approx(8.0)
    assert float(mimo.array_gain(64, 30.0, 30.0)) == pytest.approx(64.0)


def test_beam_narrows_with_more_elements():
    assert mimo.half_power_beamwidth_deg(64) < mimo.half_power_beamwidth_deg(8)


def test_beam_pattern_peak_zero_db():
    assert float(mimo.beam_pattern_db(16, 20.0, 20.0)) == pytest.approx(0.0, abs=1e-6)


def test_mimo_capacity_grows_with_antennas():
    rng = np.random.default_rng(0)
    c1 = mimo.mimo_capacity(10, 1, 1, 3000, rng)
    c4 = mimo.mimo_capacity(10, 4, 4, 3000, rng)
    assert c4 > 2.5 * c1


def test_siso_capacity_close_to_theory():
    # E[log2(1+snr*|h|^2)] for Rayleigh is below log2(1+snr) (Jensen)
    c = mimo.mimo_capacity(10, 1, 1, 20000, np.random.default_rng(5))
    assert c < math.log2(1 + 10)
    assert c > 2.5


def test_mrc_reduces_outage():
    rng = np.random.default_rng(0)
    o1 = mimo.mrc_outage(1, 10, 0, 50000, rng)
    o4 = mimo.mrc_outage(4, 10, 0, 50000, rng)
    assert o4 < o1 / 10


def test_zf_sum_rate_scales_with_users_and_validates():
    r1 = mimo.zf_sum_rate(8, 1, 15, 500, np.random.default_rng(0))
    r4 = mimo.zf_sum_rate(8, 4, 15, 500, np.random.default_rng(0))
    assert r4 > r1
    with pytest.raises(ValueError):
        mimo.zf_sum_rate(2, 4, 10)


# ---------------------------------------------------------------- scheduler
def test_jain_fairness_bounds():
    assert scheduler.jain_fairness([5, 5, 5]) == pytest.approx(1.0)
    assert scheduler.jain_fairness([1, 0, 0]) == pytest.approx(1 / 3)


def test_scheduler_tradeoffs():
    sinr = [20, 12, 4]
    rr = scheduler.simulate("round_robin", sinr, n_slots=4000)
    mx = scheduler.simulate("max_ci", sinr, n_slots=4000)
    pf = scheduler.simulate("proportional_fair", sinr, n_slots=4000)
    # Max C/I has best total throughput, round robin splits time equally
    assert mx.total_mbps > rr.total_mbps
    assert rr.slot_share == pytest.approx([1 / 3] * 3, abs=0.01)
    # Max C/I starves the weak user compared with PF, PF sits between
    assert pf.throughput_mbps[2] > mx.throughput_mbps[2]
    assert pf.total_mbps > rr.total_mbps
    assert pf.fairness >= mx.fairness - 1e-9
    assert sum(r.slot_share.sum() for r in (rr, mx, pf)) == pytest.approx(3.0)


def test_scheduler_rejects_unknown_policy():
    with pytest.raises(ValueError):
        scheduler.simulate("magic", [10, 10])


# ---------------------------------------------------------------- mobility
def test_handover_happens_once_with_sane_settings():
    r = mobility.simulate_handover(hysteresis_db=3.0, ttt_s=0.32, seed=1)
    assert r.n_handovers >= 1
    assert r.handovers[0][1] == 0 and r.handovers[0][2] == 1
    assert r.serving[0] == 0 and r.serving[-1] == 1


def test_no_hysteresis_causes_more_handovers():
    base = dict(round_trip=True, seed=4, shadow_sigma_db=8.0)
    loose = mobility.simulate_handover(hysteresis_db=0.0, ttt_s=0.0, **base).n_handovers
    tight = mobility.simulate_handover(hysteresis_db=4.0, ttt_s=0.48, **base).n_handovers
    assert loose > tight


def test_huge_hysteresis_prevents_handover():
    r = mobility.simulate_handover(hysteresis_db=60.0, ttt_s=0.5)
    assert r.n_handovers == 0


# ---------------------------------------------------------------- slicing
SLICES = [
    slicing.Slice("eMBB", 900, min_share=0.4, priority=3),
    slicing.Slice("URLLC", 100, min_share=0.2, priority=1),
    slicing.Slice("mMTC", 50, min_share=0.1, priority=2),
]


def test_static_does_not_lend():
    r = slicing.allocate_static(1000, SLICES)
    assert r.allocated["eMBB"] == pytest.approx(400)
    assert r.allocated["URLLC"] == pytest.approx(100)
    assert r.allocated["mMTC"] == pytest.approx(50)


def test_dynamic_lends_unused_capacity():
    r = slicing.allocate_dynamic(1000, SLICES)
    assert r.allocated["eMBB"] == pytest.approx(850)
    assert sum(r.allocated.values()) <= 1000 + 1e-9
    assert r.utilisation > slicing.allocate_static(1000, SLICES).utilisation


def test_dynamic_protects_guarantee_under_overload():
    heavy = [slicing.Slice("eMBB", 5000, 0.4, 3), slicing.Slice("URLLC", 150, 0.2, 1)]
    r = slicing.allocate_dynamic(1000, heavy)
    assert r.allocated["URLLC"] == pytest.approx(150)  # priority + guarantee
    assert r.satisfaction["URLLC"] == pytest.approx(1.0)


def test_slice_validation():
    with pytest.raises(ValueError):
        slicing.allocate_dynamic(100, [slicing.Slice("a", 1, 0.7), slicing.Slice("b", 1, 0.7)])


# ---------------------------------------------------------------- latency
def test_higher_numerology_lowers_latency():
    l0 = latency.latency_breakdown_ms(0)["total"]
    l3 = latency.latency_breakdown_ms(3)["total"]
    assert l3 < l0


def test_mini_slot_lowers_latency():
    full = latency.latency_breakdown_ms(1, symbols=14)["total"]
    mini = latency.latency_breakdown_ms(1, symbols=2)["total"]
    assert mini < full


def test_retx_adds_latency():
    base = latency.latency_breakdown_ms(1)
    assert latency.latency_breakdown_ms(1, retx=2)["total"] > base["total"]
    assert base["harq"] == 0


def test_reliability_formula_and_samples():
    assert latency.reliability_after_retx(0.1, 0) == pytest.approx(0.9)
    assert latency.reliability_after_retx(0.1, 3) == pytest.approx(1 - 1e-4)
    s = latency.latency_samples_ms(1, 0.1, n=50_000, max_retx=3)
    delivered = np.isfinite(s).mean()
    assert delivered == pytest.approx(0.9999, abs=0.001)
    assert np.nanmin(s[np.isfinite(s)]) > 0


# ---------------------------------------------------------------- network
def test_hex_sites_counts():
    assert len(network.hex_sites(0, 500)) == 1
    assert len(network.hex_sites(1, 500)) == 7
    assert len(network.hex_sites(2, 500)) == 19
    s = network.hex_sites(1, 500)
    assert np.linalg.norm(s[1:], axis=1) == pytest.approx([500] * 6)


def test_drop_ues_inside_disc():
    xy = network.drop_ues(1000, 300, np.random.default_rng(0))
    assert np.linalg.norm(xy, axis=1).max() <= 300


def test_evaluate_shapes_and_attachment():
    net = network.Network(network.hex_sites(1, 500))
    ues = network.drop_ues(60, 500, np.random.default_rng(0))
    res = network.evaluate(net, ues, np.random.default_rng(1))
    assert res["sinr_db"].shape == (60,)
    assert res["cell_load"].sum() == 60
    assert np.all(res["rate_mbps"] >= 0)
    # a UE standing right next to a site attaches to it
    near = network.evaluate(net, np.array([[5.0, 5.0]]), np.random.default_rng(0), shadowing=False)
    assert near["serving"][0] == 0


def test_more_ues_lower_per_ue_rate():
    net = network.Network(network.hex_sites(1, 500))
    few = network.evaluate(net, network.drop_ues(7, 400, np.random.default_rng(0)),
                           np.random.default_rng(1))
    many = network.evaluate(net, network.drop_ues(140, 400, np.random.default_rng(0)),
                            np.random.default_rng(1))
    assert many["rate_mbps"].mean() < few["rate_mbps"].mean()


def test_sinr_map_shape_and_finite():
    xs, ys, grid = network.sinr_map(network.Network(network.hex_sites(1, 500)), 800, 40)
    assert grid.shape == (40, 40)
    assert np.isfinite(grid).all()
