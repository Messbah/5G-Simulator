"""The browser animations use a JavaScript port of the physics in fiveg/.
These tests run that port under Node and check it gives the same numbers as
the Python package, so the animations and the lessons never disagree."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from fiveg import latency, link, nr, propagation, scheduler, slicing

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "webapp" / "static" / "anim" / "core.js"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="Node.js is not installed")

DISTANCES = [1, 5, 10, 18, 25, 50, 120, 200, 450, 800, 1500, 3000, 9000]
FREQS = [0.7, 1.8, 3.5, 6.0, 28.0]
SINRS = [round(x, 2) for x in np.arange(-12, 32, 0.35)]

JS = r"""
const A = require(process.argv[1]);
const P = A.phy;
const input = JSON.parse(process.argv[2]);
const out = {};
out.fspl = input.f.map(f => input.d.map(d => P.fsplDb(d, f)));
out.los = input.f.map(f => input.d.map(d => P.umaPathLossDb(d, f, true)));
out.nlos = input.f.map(f => input.d.map(d => P.umaPathLossDb(d, f, false)));
out.plos = input.d.map(d => P.losProbability(d));
out.noise = [[1, 0], [20e6, 7], [100e6, 7], [400e6, 9]].map(([b, n]) => P.noiseDbm(b, n));
out.cqi = input.s.map(s => P.sinrToCqi(s));
out.bler = [1, 4, 8, 12, 15].map(c => input.s.map(s => P.bler(s, c)));
out.rate = [[0, 50], [1, 100], [2, 60], [3, 400]].map(([mu, bw]) => input.s.map(s => P.rateMbps(s, mu, bw)));
out.goodput = input.s.map(s => P.rateMbps(s, 1, 100, 0.5, 2, true));
out.shannon = input.s.map(s => P.shannon(s));
out.nprb = P.N_PRB;
out.peak = [[1, 100, 4, 8, "FR1"], [0, 50, 2, 6, "FR1"], [3, 400, 2, 8, "FR2"], [2, 100, 1, 4, "FR1"]]
  .map(([mu, bw, l, qm, fr]) => P.peakRateMbps(mu, bw, l, qm, 948 / 1024, fr));
out.range = [[43, -77, 3.5, "uma_nlos", 15], [43, -77, 28, "uma_nlos", 15], [43, -100, 0.7, "fspl", 0],
             [30, -60, 3.5, "uma_los", 0], [20, 0, 3.5, "uma_nlos", 0]]
  .map(([t, m, f, model, g]) => P.maxRangeM(t, m, f, model, g));
out.doppler = [[3, 3.5], [120, 3.5], [30, 28]].map(([v, f]) => P.dopplerHz(v, f));
out.lat = [[0, 14, 0], [1, 14, 1], [3, 2, 1], [2, 7, 3]].map(([mu, s, r]) => P.latencyParts(mu, s, r).total);
out.rel = [[0.1, 0], [0.1, 3], [0.001, 1]].map(([b, r]) => P.reliability(b, r));
out.jain = [[5, 5, 5], [1, 0, 0], [3, 1, 2, 7]].map(x => P.jain(x));
out.slices = input.slices.map(([cap, sl, dyn]) => P.allocateSlices(cap, sl, dyn).alloc);
// Monte-Carlo latency: compare statistics, not samples (different RNGs).
const r = A.rng(12345);
const lat = [];
for (let i = 0; i < 200000; i++) lat.push(P.sampleLatency(r, 1, 0.1, 14, 3, 0.5).total);
out.mc_delivered = lat.filter(Number.isFinite).length / lat.length;
out.mc_mean = lat.filter(Number.isFinite).reduce((a, b) => a + b, 0) / lat.filter(Number.isFinite).length;
process.stdout.write(JSON.stringify(out));
"""

SLICE_CASES = [
    (1000, [("eMBB", 900, 0.4, 3), ("URLLC", 100, 0.2, 1), ("mMTC", 50, 0.1, 2)]),
    (1000, [("eMBB", 5000, 0.4, 3), ("URLLC", 150, 0.2, 1)]),
    (800, [("a", 100, 0.5, 2), ("b", 700, 0.1, 1), ("c", 0, 0.2, 3)]),
]


@pytest.fixture(scope="module")
def js():
    slices = []
    for cap, sl in SLICE_CASES:
        js_sl = [{"name": n, "demand": d, "share": s, "priority": p} for n, d, s, p in sl]
        slices += [[cap, js_sl, False], [cap, js_sl, True]]
    payload = json.dumps({"d": DISTANCES, "f": FREQS, "s": SINRS, "slices": slices})
    res = subprocess.run([NODE, "-e", JS, str(CORE), payload], capture_output=True, text=True, timeout=120)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def close(a, b, rel=1e-9, abs_=1e-9):
    np.testing.assert_allclose(np.asarray(a, dtype=float), np.asarray(b, dtype=float), rtol=rel, atol=abs_)


def test_path_loss_models(js):
    d = np.array(DISTANCES, dtype=float)
    close(js["fspl"], [propagation.fspl_db(d, f) for f in FREQS])
    close(js["los"], [propagation.uma_path_loss_db(d, f, True) for f in FREQS])
    close(js["nlos"], [propagation.uma_path_loss_db(d, f, False) for f in FREQS])
    close(js["plos"], propagation.los_probability_uma(d))


def test_noise_and_range(js):
    close(js["noise"], [propagation.thermal_noise_dbm(b, n) for b, n in [(1, 0), (20e6, 7), (100e6, 7), (400e6, 9)]])
    expected = [propagation.max_range_m(43, -77, 3.5, model="uma_nlos", gains_db=15),
                propagation.max_range_m(43, -77, 28, model="uma_nlos", gains_db=15),
                propagation.max_range_m(43, -100, 0.7, model="fspl"),
                propagation.max_range_m(30, -60, 3.5, model="uma_los"),
                propagation.max_range_m(20, 0, 3.5, model="uma_nlos")]
    close(js["range"], expected, rel=1e-7)


def test_link_adaptation(js):
    s = np.array(SINRS)
    assert js["cqi"] == link.sinr_to_cqi(s).tolist()
    close(js["bler"], [link.bler(s, c) for c in (1, 4, 8, 12, 15)])
    close(js["shannon"], link.shannon_efficiency(s))
    close(js["rate"], [link.rate_mbps(s, mu, bw) for mu, bw in [(0, 50), (1, 100), (2, 60), (3, 400)]])
    close(js["goodput"], link.rate_mbps(s, 1, 100, prb_share=0.5, layers=2, with_bler=True))


def test_prb_table_and_peak_rate(js):
    assert {tuple(map(int, k.split(","))): v for k, v in js["nprb"].items()} == nr._N_PRB
    close(js["peak"], [nr.peak_rate_mbps(1, 100, 4, 8, fr="FR1"), nr.peak_rate_mbps(0, 50, 2, 6, fr="FR1"),
                       nr.peak_rate_mbps(3, 400, 2, 8, fr="FR2"), nr.peak_rate_mbps(2, 100, 1, 4, fr="FR1")])


def test_doppler(js):
    from fiveg import channel
    close(js["doppler"], [channel.doppler_hz(3, 3.5), channel.doppler_hz(120, 3.5), channel.doppler_hz(30, 28)])


def test_latency(js):
    close(js["lat"], [latency.latency_breakdown_ms(mu, s, r)["total"] for mu, s, r in
                      [(0, 14, 0), (1, 14, 1), (3, 2, 1), (2, 7, 3)]])
    close(js["rel"], [latency.reliability_after_retx(b, r) for b, r in [(0.1, 0), (0.1, 3), (0.001, 1)]])
    py = latency.latency_samples_ms(1, 0.1, n=200_000, max_retx=3, seed=3)
    fin = py[np.isfinite(py)]
    assert js["mc_delivered"] == pytest.approx(np.isfinite(py).mean(), abs=0.0005)
    assert js["mc_mean"] == pytest.approx(fin.mean(), rel=0.01)


def test_fairness(js):
    close(js["jain"], [scheduler.jain_fairness(x) for x in ([5, 5, 5], [1, 0, 0], [3, 1, 2, 7])])


def test_slicing(js):
    expected = []
    for cap, sl in SLICE_CASES:
        objs = [slicing.Slice(n, d, s, p) for n, d, s, p in sl]
        expected += [slicing.allocate_static(cap, objs).allocated, slicing.allocate_dynamic(cap, objs).allocated]
    assert len(js["slices"]) == len(expected)
    for got, exp in zip(js["slices"], expected):
        assert got.keys() == exp.keys()
        close([got[k] for k in exp], [exp[k] for k in exp])



# ---------------------------------------------------------------- new lessons
def run_js(body: str, payload) -> dict:
    """Run a snippet with A (= Anim), P (= Anim.phy) and `input` defined; it must set `out`."""
    code = ("const A = require(process.argv[1]); const P = A.phy;"
            "const input = JSON.parse(process.argv[2]); let out = {};\n" + body +
            "\nprocess.stdout.write(JSON.stringify(out));")
    res = subprocess.run([NODE, "-e", code, str(CORE), json.dumps(payload)],
                         capture_output=True, text=True, timeout=120)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_ofdm_receiver_matches_python():
    from fiveg import ofdm
    X = ofdm.random_symbols(5, 12, 4, np.random.default_rng(3))
    cases = [(0.07, 0.0, 0.0, 0.0), (0.07, 0.05, 0.6, 0.0), (0.07, 0.15, 0.6, 0.0),
             (0.0, 0.03, 0.4, 0.0), (0.2, 0.33, 0.8, 0.05), (0.07, 0.0, 0.0, 0.1)]
    payload = {"X": [[[z.real, z.imag] for z in row] for row in X],
               "cases": [[cp, d, [0.0, e], f] for cp, d, e, f in cases]}
    got = run_js("""
      out.Z = input.cases.map(([cp, d, e, f]) =>
        [1, 2, 3, 4].map((i) => P.ofdmReceive(input.X, i, cp, d, e, f, 64).Z));
      out.cp = [0, 1, 2, 3].map((mu) => P.ofdmCpUs(mu)).concat([P.ofdmCpUs(2, true)]);
      out.qam = [2, 4, 6].map((q) => P.qamPoints(q));
    """, payload)
    for (cp, d, e, f), z_js in zip(cases, got["Z"]):
        Z = ofdm.equalise(ofdm.receive(X, cp, d, 1j * e, f, 64), d, 1j * e, X_ref=X)[1:]
        close(np.array(z_js)[..., 0], Z.real, abs_=1e-9)
        close(np.array(z_js)[..., 1], Z.imag, abs_=1e-9)
    close(got["cp"], [ofdm.nr_cp_us(mu) for mu in range(4)] + [ofdm.nr_cp_us(2, True)])
    for q, pts in zip((2, 4, 6), got["qam"]):
        ref = ofdm.qam_points(q)
        assert sorted(map(tuple, np.round(pts, 9))) == sorted(zip(np.round(ref.real, 9), np.round(ref.imag, 9)))



def test_duplex_matches_python():
    from fiveg import duplex
    pats = list(duplex.PATTERNS) + ["DDDD", "DSU"]
    specials = [(10, 2, 2), (12, 2, 0), (6, 4, 4), (14, 0, 0)]
    got = run_js("""
      out.split = []; out.wait = [];
      for (const p of input.pats) for (const s of input.specials) {
        out.split.push(P.symbolSplit(p, s));
        out.wait.push([0, 1, 3].map((mu) => ["D", "U"].map((d) => { const w = P.meanWaitMs(p, mu, d, s); return Number.isFinite(w) ? w : -1; })));
      }
      out.radius = [[0, 1], [1, 2], [3, 4], [1, 2, 5]].map((a) => P.guardRadiusKm(...a));
    """, {"pats": pats, "specials": specials})
    i = 0
    for p in pats:
        for s in specials:
            sp = duplex.symbol_split(p, s)
            close([got["split"][i][k] for k in ("dl", "ul", "guard")], [sp["dl"], sp["ul"], sp["guard"]])
            exp = [[duplex.mean_wait_ms(p, mu, d, s) for d in "DU"] for mu in (0, 1, 3)]
            exp = [[-1 if v == float("inf") else v for v in row] for row in exp]
            close(got["wait"][i], exp)
            i += 1
    close(got["radius"], [duplex.guard_radius_km(0, 1), duplex.guard_radius_km(1, 2),
                          duplex.guard_radius_km(3, 4), duplex.guard_radius_km(1, 2, 5)])



def test_harq_matches_python():
    from fiveg import harq
    cases = [[[5.0], "chase", 4], [[5, 5], "chase", 4], [[5, 5, 2], "ir", 4], [[-3, 1], "ir", 6],
             [[2, 9], "none", 2], [[20, 20, 20], "ir", 2]]
    words = [[(b >> i) & 1 for i in range(4)] for b in range(16)]
    got = run_js("""
      out.comb = input.cases.map(([s, m, q]) => P.combinedSinrDb(s, m, q));
      out.enc = input.words.map((w) => P.hammingEncode(w));
      out.dec = out.enc.map((c) => [0,1,2,3,4,5,6].map((e) => { const x = c.slice(); x[e] ^= 1; return P.hammingDecode(x); }));
    """, {"cases": cases, "words": words})
    close(got["comb"], [harq.combined_sinr_db(s, m, q) for s, m, q in cases])
    for w, enc, dec in zip(words, got["enc"], got["dec"]):
        assert enc == harq.hamming_encode(w)
        for e, r in enumerate(dec):
            assert r["data"] == w and r["fixed"] == e + 1



def test_access_matches_python():
    from fiveg import access
    angles = [-58, -30, -7.5, 0, 3.3, 22.5, 41, 60]
    got = run_js("""
      out.dirs = [4, 8, 64].map((n) => P.beamDirections(n));
      out.gains = input.angles.map((a) => [4, 8, 16].map((n) => P.ssbGainsDb(a, n)));
      out.uniq = [[1, 64], [10, 64], [100, 64], [20, 16]].map(([k, n]) => P.uniquePreambleProb(k, n));
      out.det = [-6, -1, 0, 2.5, 8].map((m) => P.detectProb(m));
    """, {"angles": angles})
    for n, d in zip((4, 8, 64), got["dirs"]):
        close(d, access.beam_directions(n))
    for a, row in zip(angles, got["gains"]):
        for n, g in zip((4, 8, 16), row):
            close(g, access.ssb_gains_db(a, n), abs_=1e-7)
    close(got["uniq"], [access.unique_preamble_prob(k, n) for k, n in [(1, 64), (10, 64), (100, 64), (20, 16)]])
    close(got["det"], [access.detect_prob(m) for m in (-6, -1, 0, 2.5, 8)])



def test_corenet_matches_python():
    from fiveg import corenet
    steps = {k: [[a, b] for a, b, _ in v] for k, v in corenet.PROCEDURES.items()}
    params = [[300, 2, 1], [0, 0.5, 0.1], [1500, 10, 5]]
    got = run_js("""
      out.t = Object.keys(input.steps).map((k) => input.params.map(([c, r, q]) =>
        input.steps[k].reduce((s, [a, b]) => s + P.coreHopMs(a, b, c, r, q), 0)));
      out.rtt = [0, 5, 100, 600, 1500].map((k) => P.userPlaneRttMs(k));
    """, {"steps": steps, "params": params})
    for k, row in zip(steps, got["t"]):
        close(row, [corenet.procedure_time_ms(k, *pp) for pp in params])
    close(got["rtt"], [corenet.user_plane_rtt_ms(k) for k in (0, 5, 100, 600, 1500)])



def test_core_animation_uses_the_same_message_flows():
    """a16_core_network.js has its own copy of the procedures; it must match fiveg.corenet."""
    import re
    from fiveg import corenet
    text = (ROOT / "webapp" / "static" / "anim" / "a16_core_network.js").read_text(encoding="utf-8")
    for name, steps in corenet.PROCEDURES.items():
        block = re.search(name + r": \{ title: .*?steps: \[(.*?)\] \}", text, re.S).group(1)
        js_steps = re.findall(r'\["(\w+)", "(\w+)", "([^"]+)"\]', block)
        assert js_steps == [tuple(s) for s in steps], name



def test_wideband_matches_python():
    from fiveg import wideband as wb
    names = list(wb.TDL_PROFILES)
    got = run_js("""
      out.tp = input.names.map((n) => P.tapDelaysPowers(n, 300));
      out.bc = [30e-9, 300e-9, 1000e-9, 0].map((r) => { const v = P.coherenceBwHz(r); return Number.isFinite(v) ? v : -1; });
      // fixed unit tap gains so Python and JS use identical gains
      const d = [0, 1e-6], g = [[1, 0], [1, 0]], f = [0, 0.25e6, 0.5e6, 1e6];
      out.h = P.freqResponseDb(d, g, f);
    """, {"names": names})
    for name, tp in zip(names, got["tp"]):
        d, p = wb.tap_delays_powers(name, 300)
        close(tp["delays"], d, abs_=1e-15)
        close(tp["powers"], p)
    close(got["bc"], [wb.coherence_bandwidth_hz(r) if r > 0 else -1 for r in (30e-9, 300e-9, 1000e-9, 0)])
    import numpy as np
    ref = 10 * np.log10(np.maximum(np.abs(wb.frequency_response([0, 1e-6], [0.5, 0.5], [0, 0.25e6, 0.5e6, 1e6],
                                                                 gains=np.array([1.0, 1.0]))) ** 2, 1e-12))
    close(got["h"], ref, abs_=1e-6)



def test_chanest_matches_python():
    from fiveg import chanest as ce
    import numpy as np
    # deterministic channel + fixed pilot noise, so JS and Python match exactly
    rng = np.random.default_rng(0)
    gains = rng.normal(size=7) + 1j * rng.normal(size=7)
    h = ce.true_channel("TDL-C (NLOS, 7 taps)", 300, 120, 20, gains=gains / np.sqrt((np.abs(gains) ** 2).sum()))
    noise = (rng.normal(size=len(ce.pilot_positions(120, 6))) + 1j * rng.normal(size=len(ce.pilot_positions(120, 6)))) * 0.05
    got = run_js("""
      const h = input.h.map(([re, im]) => [re, im]);
      const idx = P.pilotPositions(120, 6);
      const hp = idx.map((k, i) => [h[k][0] + input.noise[i][0], h[k][1] + input.noise[i][1]]);
      out.full = P.interpComplex(idx, hp, 120);
      out.nmse = P.nmseDb(out.full, h);
      out.idx = idx;
    """, {"h": [[z.real, z.imag] for z in h], "noise": [[z.real, z.imag] for z in noise]})
    idx = ce.pilot_positions(120, 6)
    hp = h[idx] + noise
    full = ce.interpolate(idx, hp, 120, "linear")
    close([z[0] for z in got["full"]], full.real, abs_=1e-9)
    close([z[1] for z in got["full"]], full.imag, abs_=1e-9)
    assert got["nmse"] == pytest.approx(ce.nmse_db(full, h), abs=1e-6)
    assert got["idx"] == list(idx)



def test_ldpc_matches_python():
    from fiveg import ldpc as L
    import numpy as np
    cws = [[(b >> i) & 1 for i in range(7)] for b in range(128)
           if L.is_codeword(L.H_SMALL, [(b >> i) & 1 for i in range(7)])]
    cw = cws[5]
    tests = []
    for e in range(7):
        r = cw.copy()
        r[e] ^= 1
        tests.append(r)
    got = run_js("""
      const H = P.H_SMALL;
      out.syn = input.tests.map((b) => P.ldpcSyndrome(H, b));
      out.step = input.tests.map((b) => { const s = P.ldpcBitFlipStep(H, b); return [s.flipped, s.votes, s.done]; });
      out.water = [[1/3, 100], [0.5, 8448], [0.8, 8448]].map(([r, bb]) => [-2, 0, 3].map((s) => P.waterfallBler(s, r, bb)));
      out.rv = P.RV_ORDER.map((rv) => P.circularBufferBits(12, rv, 6));
      out.shannon = [1/3, 0.5, 0.8].map((r) => P.shannonLimitDb(r));
    """, {"tests": tests})
    for r, syn in zip(tests, got["syn"]):
        close(syn, L.syndrome(L.H_SMALL, r))
    for r, (flipped, votes, done) in zip(tests, got["step"]):
        dec, _, _, hist = L.bit_flip_decode(L.H_SMALL, r, max_iter=1)
        # the bit JS flips is the one Python's first step changed (or -1 if already a codeword)
        py_flip = -1 if L.is_codeword(L.H_SMALL, r) else int(np.where(hist[1] != hist[0])[0][0])
        assert flipped == py_flip
    close(got["water"], [[L.waterfall_bler(s, r, bb) for s in (-2, 0, 3)] for r, bb in [(1/3, 100), (0.5, 8448), (0.8, 8448)]])
    for rv, win in zip(L.RV_ORDER, got["rv"]):
        assert win == L.circular_buffer_bits(12, rv, 6)
    close(got["shannon"], [L.shannon_limit_db(r) for r in (1/3, 0.5, 0.8)])
