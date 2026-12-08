/* 5G Simulator - animation framework, physics and drawing helpers.
 *
 * Loaded in the browser as a plain script (window.Anim). Also loadable from
 * Node (module.exports) so the physics can be checked against the Python
 * package and every animation can be smoke-tested without a browser.
 *
 * An animation registers itself with Anim.register(id, def):
 *   def = { title, intro, hint, width, height, speeds, draggable, log,
 *           controls: [{key, type: "range"|"select"|"check", ...} | {type: "button", label, action}],
 *           create(api) -> instance }
 *   instance = { update(dt), draw(g), onChange?(key, value), action?(name), step?(),
 *                clock?(), pointerDown?(x, y), pointerMove?(x, y), pointerUp?(), cursor?(x, y) }
 * The api gives the instance its parameter values (api.p), the logical canvas
 * size (api.W, api.H), the colour theme and ways to report what is happening
 * (api.caption, api.stats, api.log).
 */
(function (root) {
  "use strict";

  const Anim = { registry: Object.create(null) };
  Anim.register = function (id, def) { Anim.registry[id] = def; };

  // ------------------------------------------------------------------ utils
  const SUP = { "0": "\u2070", "1": "\u00b9", "2": "\u00b2", "3": "\u00b3", "4": "\u2074", "5": "\u2075",
                "6": "\u2076", "7": "\u2077", "8": "\u2078", "9": "\u2079", "-": "\u207b" };
  const U = {
    clamp: (v, lo, hi) => Math.min(hi, Math.max(lo, v)),
    lerp: (a, b, t) => a + (b - a) * t,
    /** Move `cur` towards `target`, frame-rate independent. */
    ease: (cur, target, rate, dt) => target + (cur - target) * Math.exp(-rate * dt),
    /** Number with a proper minus sign. */
    num(v, d = 1) {
      if (!Number.isFinite(v)) return v > 0 ? "\u221e" : "\u2013";
      const s = Math.abs(v).toFixed(d);
      return (v < 0 && Number(s) !== 0 ? "\u2212" : "") + s;
    },
    signed: (v, d = 1) => (v >= 0 ? "+" : "\u2212") + Math.abs(v).toFixed(d),
    pct: (v, d = 1) => (Number.isFinite(v) ? (100 * v).toFixed(d) + "%" : "\u2013"),
    /** 5.2e12 -> "5 x 10^12" with superscripts, for "times weaker" messages. */
    sci(x) {
      if (!(x > 0) || !Number.isFinite(x)) return "\u2013";
      if (x < 1000) return x.toFixed(0);
      let e = Math.floor(Math.log10(x));
      let m = Math.round(x / Math.pow(10, e));
      if (m >= 10) { m = 1; e += 1; }
      return `${m} \u00d7 10${String(e).split("").map((c) => SUP[c]).join("")}`;
    },
    ms: (v) => (v >= 10 ? v.toFixed(1) : v >= 1 ? v.toFixed(2) : v.toFixed(3)) + " ms",
    percentile(values, q) {
      const a = values.filter(Number.isFinite).sort((x, y) => x - y);
      if (!a.length) return NaN;
      const pos = (a.length - 1) * q;
      const lo = Math.floor(pos), hi = Math.ceil(pos);
      return a[lo] + (a[hi] - a[lo]) * (pos - lo);
    },
  };
  Anim.U = U;

  // ---------------------------------------------------------- random numbers
  /** Seeded generator (mulberry32) with gauss(), range(), int(), exp(). */
  function rng(seed) {
    let a = (seed >>> 0) || 0x9e3779b9;
    let spare = null;
    const next = function () {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    next.gauss = function () {
      if (spare !== null) { const s = spare; spare = null; return s; }
      let u = 0;
      while (u === 0) u = next();
      const r = Math.sqrt(-2 * Math.log(u)), th = 2 * Math.PI * next();
      spare = r * Math.sin(th);
      return r * Math.cos(th);
    };
    next.range = (lo, hi) => lo + (hi - lo) * next();
    next.int = (n) => Math.floor(next() * n);
    next.exp = (mean) => -mean * Math.log(1 - next());
    return next;
  }
  Anim.rng = rng;

  // ----------------------------------------------------------------- physics
  // Straight ports of fiveg/*.py. tests/test_js_parity.py checks they agree.
  const phy = {};
  phy.C = 299792458;
  phy.dbToLin = (db) => Math.pow(10, db / 10);
  phy.linToDb = (x) => 10 * Math.log10(Math.max(x, 1e-300));

  phy.fsplDb = (d, fGHz) => 32.45 + 20 * Math.log10(fGHz * 1000) + 20 * Math.log10(Math.max(d, 1) / 1000);

  phy.losProbability = function (d) {
    d = Math.max(d, 1e-3);
    if (d <= 18) return 1;
    return U.clamp(18 / d + Math.exp(-d / 63) * (1 - 18 / d), 0, 1);
  };

  phy.umaPathLossDb = function (d2d, fGHz, los, hBs = 25, hUt = 1.5) {
    const d = Math.max(d2d, 10);
    const d3 = Math.sqrt(d * d + (hBs - hUt) ** 2);
    const dbp = Math.max((4 * (hBs - 1) * (hUt - 1) * fGHz * 1e9) / phy.C, 1);
    const plLos = d <= dbp
      ? 28 + 22 * Math.log10(d3) + 20 * Math.log10(fGHz)
      : 28 + 40 * Math.log10(d3) + 20 * Math.log10(fGHz) - 9 * Math.log10(dbp * dbp + (hBs - hUt) ** 2);
    if (los) return plLos;
    const plN = 13.54 + 39.08 * Math.log10(d3) + 20 * Math.log10(fGHz) - 0.6 * (hUt - 1.5);
    return Math.max(plLos, plN);
  };

  phy.pathLossDb = function (model, d, fGHz) {
    if (model === "fspl") return phy.fsplDb(d, fGHz);
    if (model === "uma_los") return phy.umaPathLossDb(d, fGHz, true);
    return phy.umaPathLossDb(d, fGHz, false);
  };

  phy.noiseDbm = (bwHz, nf = 7) => -174 + 10 * Math.log10(bwHz) + nf;

  /** Same bisection as propagation.max_range_m. */
  phy.maxRangeM = function (txDbm, minRxDbm, fGHz, model = "fspl", gainsDb = 0) {
    const maxPl = txDbm + gainsDb - minRxDbm;
    let lo = 10, hi = 1e6;
    if (phy.pathLossDb(model, lo, fGHz) > maxPl) return 0;
    for (let i = 0; i < 80; i++) {
      const mid = 0.5 * (lo + hi);
      if (phy.pathLossDb(model, mid, fGHz) <= maxPl) lo = mid; else hi = mid;
    }
    return lo;
  };

  // CQI table, TS 38.214 Table 5.2.2.1-2 (same values as fiveg/link.py)
  phy.CQI = [
    [1, "QPSK", 2, 78, 0.1523, -6.7], [2, "QPSK", 2, 120, 0.2344, -4.7],
    [3, "QPSK", 2, 193, 0.3770, -2.3], [4, "QPSK", 2, 308, 0.6016, 0.2],
    [5, "QPSK", 2, 449, 0.8770, 2.4], [6, "QPSK", 2, 602, 1.1758, 4.3],
    [7, "16QAM", 4, 378, 1.4766, 5.9], [8, "16QAM", 4, 490, 1.9141, 8.1],
    [9, "16QAM", 4, 616, 2.4063, 10.3], [10, "64QAM", 6, 466, 2.7305, 11.7],
    [11, "64QAM", 6, 567, 3.3223, 14.1], [12, "64QAM", 6, 666, 3.9023, 16.3],
    [13, "64QAM", 6, 772, 4.5234, 18.7], [14, "64QAM", 6, 873, 5.1152, 21.0],
    [15, "64QAM", 6, 948, 5.5547, 22.7],
  ].map(([cqi, mod, qm, cr, eff, thr]) => ({ cqi, mod, qm, cr, eff, thr }));
  phy.BLER_SLOPE = 1.5;
  phy.OVERHEAD = 0.14;
  phy.RE_PER_PRB_SLOT = 168;

  /** Highest CQI whose threshold is met (0 = out of range). */
  phy.sinrToCqi = function (s) {
    let c = 0;
    while (c < 15 && phy.CQI[c].thr <= s) c++;
    return c;
  };
  phy.efficiency = (cqi) => (cqi >= 1 ? phy.CQI[Math.min(cqi, 15) - 1].eff : 0);
  phy.bler = function (s, cqi) {
    if (cqi < 1) return 1;
    const x0 = phy.CQI[Math.min(cqi, 15) - 1].thr - Math.log(9) / phy.BLER_SLOPE;
    return 1 / (1 + Math.exp(phy.BLER_SLOPE * (s - x0)));
  };
  phy.shannon = (s) => Math.log2(1 + Math.pow(10, s / 10));

  // N_RB table, TS 38.101-1/-2 (same as fiveg/nr.py). Key "mu,bandwidth".
  phy.N_PRB = {
    "0,5": 25, "0,10": 52, "0,15": 79, "0,20": 106, "0,25": 133, "0,30": 160, "0,40": 216, "0,50": 270,
    "1,5": 11, "1,10": 24, "1,15": 38, "1,20": 51, "1,25": 65, "1,30": 78, "1,40": 106, "1,50": 133,
    "1,60": 162, "1,70": 189, "1,80": 217, "1,90": 245, "1,100": 273,
    "2,10": 11, "2,15": 18, "2,20": 24, "2,25": 31, "2,30": 38, "2,40": 51, "2,50": 65, "2,60": 79,
    "2,70": 93, "2,80": 107, "2,90": 121, "2,100": 135,
    "3,50": 32, "3,100": 66, "3,200": 132, "3,400": 264,
  };
  phy.nPrb = function (mu, bw) {
    const n = phy.N_PRB[`${mu},${bw}`];
    if (n === undefined) throw new Error(`No standard PRB count for mu=${mu}, bandwidth=${bw} MHz`);
    return n;
  };
  phy.peakRateMbps = function (mu, bw, layers = 1, qm = 8, cr = 948 / 1024, fr = "FR1", downlink = true) {
    const oh = { "FR1,true": 0.14, "FR1,false": 0.08, "FR2,true": 0.18, "FR2,false": 0.1 }[`${fr},${downlink}`];
    const ts = 1e-3 / (14 * 2 ** mu);
    return (layers * qm * cr * ((phy.nPrb(mu, bw) * 12) / ts) * (1 - oh)) / 1e6;
  };
  /** CQI-based downlink rate [Mbit/s] (link.rate_mbps). */
  phy.rateMbps = function (s, mu, bw, share = 1, layers = 1, withBler = false) {
    const cqi = phy.sinrToCqi(s);
    const res = phy.nPrb(mu, bw) * share * phy.RE_PER_PRB_SLOT * 1000 * 2 ** mu;
    let r = (phy.efficiency(cqi) * res * (1 - phy.OVERHEAD) * layers) / 1e6;
    if (withBler) r *= 1 - phy.bler(s, cqi);
    return r;
  };
  phy.dopplerHz = (kmh, fGHz) => ((kmh / 3.6) * fGHz * 1e9) / phy.C;
  phy.coherenceMs = (fd) => (fd <= 0 ? Infinity : (0.423 / fd) * 1000);
  phy.wavelengthM = (fGHz) => phy.C / (fGHz * 1e9);

  phy.jain = function (x) {
    const s = x.reduce((a, b) => a + b, 0);
    if (s === 0) return 1;
    return (s * s) / (x.length * x.reduce((a, b) => a + b * b, 0));
  };

  // latency.py
  phy.latencyParts = function (mu, symbols = 14, retx = 0, procSlots = 1, harqSlots = 4, transport = 0.5) {
    const slot = 1 / 2 ** mu, tx = symbols * (slot / 14);
    const o = { alignment: 0.5 * Math.max(tx, slot / 14), transmission: tx, processing: procSlots * slot,
                harq: retx * harqSlots * slot, transport };
    o.total = o.alignment + o.transmission + o.processing + o.harq + o.transport;
    return o;
  };
  phy.reliability = (bler, maxRetx) => 1 - Math.pow(bler, maxRetx + 1);
  /** One Monte-Carlo packet, same model as latency.latency_samples_ms. */
  phy.sampleLatency = function (rnd, mu, bler, symbols, maxRetx, transport, procSlots = 1, harqSlots = 4) {
    const slot = 1 / 2 ** mu, sym = slot / 14, tx = symbols * sym;
    const align = rnd() * Math.max(tx, sym);
    let fails = 0;
    while (fails <= maxRetx && rnd() < bler) fails++;
    const base = { align, tx, proc: procSlots * slot, harq: harqSlots * slot, transport };
    if (fails > maxRetx) return Object.assign(base, { lost: true, retx: maxRetx, total: Infinity });
    return Object.assign(base, { lost: false, retx: fails,
      total: align + tx + procSlots * slot + fails * harqSlots * slot + transport });
  };

  // slicing.py (static = guarantee only, dynamic = guarantee + lend leftovers by priority)
  phy.allocateSlices = function (capacity, slices, dynamic) {
    const alloc = {};
    for (const s of slices) alloc[s.name] = Math.min(s.demand, s.share * capacity);
    const used = () => Object.values(alloc).reduce((a, b) => a + b, 0);
    if (dynamic) {
      let left = capacity - used();
      for (const s of [...slices].sort((a, b) => a.priority - b.priority)) {
        if (left <= 0) break;
        const extra = Math.min(left, s.demand - alloc[s.name]);
        if (extra > 0) { alloc[s.name] += extra; left -= extra; }
      }
    }
    const sat = {};
    for (const s of slices) sat[s.name] = s.demand <= 0 ? 1 : Math.min(1, alloc[s.name] / s.demand);
    return { alloc, sat, util: used() / capacity };
  };

  // ofdm.py - complex numbers are [re, im] pairs
  const cx = {
    mul: (a, b) => [a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0]],
    div: (a, b) => { const d = b[0] * b[0] + b[1] * b[1]; return [(a[0] * b[0] + a[1] * b[1]) / d, (a[1] * b[0] - a[0] * b[1]) / d]; },
    exp: (ph) => [Math.cos(ph), Math.sin(ph)],
    abs2: (a) => a[0] * a[0] + a[1] * a[1],
  };
  phy.cx = cx;
  const TC = 1 / (480e3 * 4096);
  phy.ofdmUsefulUs = (mu) => 1e3 / (15 * 2 ** mu);
  phy.ofdmCpUs = function (mu, extended = false) {
    if (extended && mu !== 2) throw new Error("NR only allows the extended cyclic prefix with 60 kHz (mu=2)");
    return ((extended ? 512 : 144) * 64 * TC) / 2 ** mu * 1e6;
  };
  phy.cpOverhead = (frac) => frac / (1 + frac);
  phy.echoPathM = (us) => us * 299.792458;
  phy.qamPoints = function (qm) {
    const m = 2 ** (qm / 2), pts = [];
    for (let a = 0; a < m; a++) for (let b = 0; b < m; b++) pts.push([2 * a - (m - 1), 2 * b - (m - 1)]);
    const rms = Math.sqrt(pts.reduce((s, p) => s + p[0] * p[0] + p[1] * p[1], 0) / pts.length);
    return pts.map((p) => [p[0] / rms, p[1] / rms]);
  };
  /** Transmitted OFDM signal of one symbol (array of K points) at local time s (units of U). */
  phy.ofdmTx = function (sym, s) {
    let re = 0, im = 0;
    for (let k = 0; k < sym.length; k++) {
      const ph = 2 * Math.PI * (k + 1) * s, c = Math.cos(ph), d = Math.sin(ph);
      re += sym[k][0] * c - sym[k][1] * d;
      im += sym[k][0] * d + sym[k][1] * c;
    }
    return [re, im];
  };
  /** Receive symbol i of X (same model as ofdm.receive + ofdm.equalise). Returns
   *  { Y (DFT output), Z (equalised, phase tracked), H (channel per subcarrier) }. */
  phy.ofdmReceive = function (X, i, cp, delay, echo, cfo = 0, M = 64, noiseStd = 0, rnd = null) {
    const K = X[i].length, P = 1 + cp, y = [];
    for (let n = 0; n < M; n++) {
      const s = n / M;
      let v = phy.ofdmTx(X[i], s);
      if (echo[0] !== 0 || echo[1] !== 0) {
        const te = i * P + cp + s - delay, sym = Math.floor(te / P);
        if (sym >= 0) v = [v[0], v[1]].map((x, j) => x + cx.mul(echo, phy.ofdmTx(X[sym], te - sym * P - cp))[j]);
      }
      if (cfo) v = cx.mul(v, cx.exp(2 * Math.PI * cfo * s));
      if (noiseStd && rnd) v = [v[0] + (noiseStd * rnd.gauss()) / Math.SQRT2, v[1] + (noiseStd * rnd.gauss()) / Math.SQRT2];
      y.push(v);
    }
    const Y = [], H = [], Z = [];
    for (let k = 1; k <= K; k++) {
      let re = 0, im = 0;
      for (let n = 0; n < M; n++) {
        const ph = (-2 * Math.PI * n * k) / M, c = Math.cos(ph), d = Math.sin(ph);
        re += y[n][0] * c - y[n][1] * d;
        im += y[n][0] * d + y[n][1] * c;
      }
      Y.push([re / M, im / M]);
      const e = cx.mul(echo, cx.exp(-2 * Math.PI * k * delay));
      H.push([1 + e[0], e[1]]);
    }
    for (let k = 0; k < K; k++) Z.push(cx.div(Y[k], H[k]));
    let sr = 0, si = 0;
    for (let k = 0; k < K; k++) { const t = cx.mul(Z[k], [X[i][k][0], -X[i][k][1]]); sr += t[0]; si += t[1]; }
    const rot = cx.exp(-Math.atan2(si, sr));
    return { Y, H, Z: Z.map((z) => cx.mul(z, rot)) };
  };
  // duplex.py
  phy.symbolDirections = function (pattern, special = [10, 2, 2]) {
    const [dl, gp, ul] = special;
    if (Math.min(dl, gp, ul) < 0 || dl + gp + ul !== 14) throw new Error("special slot must split 14 symbols");
    let s = "";
    for (const c of pattern) s += c === "D" ? "D".repeat(14) : c === "U" ? "U".repeat(14) : "D".repeat(dl) + "G".repeat(gp) + "U".repeat(ul);
    return s;
  };
  phy.symbolSplit = function (pattern, special) {
    const s = phy.symbolDirections(pattern, special), n = s.length, c = (ch) => s.split(ch).length - 1;
    return { dl: c("D") / n, ul: c("U") / n, guard: c("G") / n };
  };
  phy.guardRadiusKm = (mu, g, switchUs = 0) => (Math.max(g * (1000 / 2 ** mu / 14) - switchUs, 0) * 1e-6 * phy.C) / 2 / 1000;
  phy.meanWaitMs = function (pattern, mu, dir, special = [10, 2, 2]) {
    const slot = 1 / 2 ** mu, sym = slot / 14, per = pattern.length * slot, [dl, gp, ul] = special, starts = [];
    [...pattern].forEach((c, i) => {
      const t0 = i * slot;
      if (c === dir) starts.push(t0);
      else if (c === "S") {
        if (dir === "D" && dl > 0) starts.push(t0);
        if (dir === "U" && ul > 0) starts.push(t0 + (dl + gp) * sym);
      }
    });
    if (!starts.length) return Infinity;
    let acc = 0;
    starts.forEach((a, i) => { const g = (i + 1 < starts.length ? starts[i + 1] : starts[0] + per) - a; acc += (g * g) / 2; });
    return acc / per;
  };
  // harq.py
  phy.HARQ_MODES = ["none", "chase", "ir"];
  phy.combinedSinrDb = function (list, mode, qm = 6) {
    if (mode === "none") return list[list.length - 1];
    if (mode === "chase") return 10 * Math.log10(list.reduce((s, x) => s + Math.pow(10, x / 10), 0));
    if (mode === "ir") {
      const info = Math.min(list.reduce((s, x) => s + Math.min(Math.log2(1 + Math.pow(10, x / 10)), qm), 0), 30);
      return 10 * Math.log10(Math.pow(2, info) - 1);
    }
    throw new Error("unknown combining mode");
  };
  phy.hammingEncode = function (d) {
    const c = [0, 0, 0, d[0], 0, d[1], d[2], d[3]];
    for (const p of [1, 2, 4]) { let s = 0; for (let i = 1; i < 8; i++) if (i & p && i !== p) s += c[i]; c[p] = s % 2; }
    return c.slice(1);
  };
  phy.hammingDecode = function (code) {
    const c = [0, ...code];
    let syn = 0;
    for (const p of [1, 2, 4]) { let s = 0; for (let i = 1; i < 8; i++) if (i & p) s += c[i]; if (s % 2) syn += p; }
    if (syn) c[syn] ^= 1;
    return { data: [c[3], c[5], c[6], c[7]], fixed: syn };
  };
  // access.py
  phy.beamDirections = function (n, sector = 120) {
    const step = sector / n;
    return Array.from({ length: n }, (_, i) => -sector / 2 + step / 2 + step * i);
  };
  phy.arrayGain = function (n, angDeg, steerDeg, spacing = 0.5) {
    const psi = 2 * Math.PI * spacing * (Math.sin((angDeg * Math.PI) / 180) - Math.sin((steerDeg * Math.PI) / 180));
    let re = 0, im = 0;
    for (let k = 0; k < n; k++) { re += Math.cos(psi * k); im += Math.sin(psi * k); }
    return (re * re + im * im) / n;
  };
  phy.ssbGainsDb = (ang, n, el = null, sector = 120) =>
    phy.beamDirections(n, sector).map((s) => 10 * Math.log10(Math.max(phy.arrayGain(el || n, ang, s), 1e-6)));
  phy.uniquePreambleProb = (k, n = 64) => Math.pow(1 - 1 / n, k - 1);
  phy.detectProb = (m) => 1 / (1 + Math.exp(-1.2 * m));
  // corenet.py
  phy.FIBRE_MS_PER_KM = 0.005;
  phy.coreHopMs = function (a, b, coreKm, radioMs, procMs) {
    if (a === "UE" || b === "UE") return radioMs;
    if (a === "gNB" || b === "gNB") return coreKm * phy.FIBRE_MS_PER_KM + procMs;
    return procMs;
  };
  phy.userPlaneRttMs = (upfKm, serverKm = 0, radioRtt = 4, nodeMs = 0.2) =>
    radioRtt + 2 * (upfKm + serverKm) * phy.FIBRE_MS_PER_KM + 2 * nodeMs;
  // wideband.py
  phy.TDL_PROFILES = {
    "TDL-A (NLOS, 5 taps)": [[0.0, -13.4], [0.3819, 0.0], [0.4025, -2.2], [0.5868, -4.0], [0.6100, -6.0]],
    "TDL-C (NLOS, 7 taps)": [[0.0, -4.4], [0.2099, -1.2], [0.2219, -3.5], [0.2514, -5.2], [0.5133, -7.0], [0.7705, -4.7], [1.0, -6.1]],
    "Two taps (echo)": [[0.0, 0.0], [1.0, -3.0]],
    "One tap (flat)": [[0.0, 0.0]],
  };
  phy.tapDelaysPowers = function (name, rmsNs) {
    const prof = phy.TDL_PROFILES[name];
    const d = prof.map((t) => t[0]);
    let p = prof.map((t) => Math.pow(10, t[1] / 10));
    const sum = p.reduce((a, b) => a + b, 0);
    p = p.map((x) => x / sum);
    const mean = d.reduce((a, x, i) => a + p[i] * x, 0);
    const spread = Math.sqrt(d.reduce((a, x, i) => a + p[i] * (x - mean) ** 2, 0));
    const scale = spread > 0 ? (rmsNs * 1e-9) / spread : 0;
    return { delays: d.map((x) => x * scale), powers: p };
  };
  phy.coherenceBwHz = (rmsS) => (rmsS <= 0 ? Infinity : 1 / (5 * rmsS));
  /** |H(f)|^2 in dB for given complex tap gains (array of [re, im]). */
  phy.freqResponseDb = function (delays, gains, freqs) {
    return freqs.map((f) => {
      let re = 0, im = 0;
      for (let i = 0; i < delays.length; i++) {
        const ph = -2 * Math.PI * f * delays[i], c = Math.cos(ph), s = Math.sin(ph);
        re += gains[i][0] * c - gains[i][1] * s;
        im += gains[i][0] * s + gains[i][1] * c;
      }
      return 10 * Math.log10(Math.max(re * re + im * im, 1e-12));
    });
  };
  // chanest.py (builds on the wideband port above)
  phy.pilotPositions = function (n, spacing, offset = 0) {
    const out = [];
    for (let i = offset % spacing; i < n; i += spacing) out.push(i);
    return out;
  };
  /** Linear interpolation of complex pilot values (array of [re, im]) onto 0..n-1. */
  phy.interpComplex = function (idx, vals, n) {
    const out = [];
    for (let x = 0; x < n; x++) {
      let j = 0;
      while (j < idx.length - 1 && idx[j + 1] <= x) j++;
      const a = idx[j], b = idx[Math.min(j + 1, idx.length - 1)];
      const t = b === a ? 0 : (x - a) / (b - a);
      const va = vals[j], vb = vals[Math.min(j + 1, idx.length - 1)];
      out.push([va[0] + (vb[0] - va[0]) * t, va[1] + (vb[1] - va[1]) * t]);
    }
    return out;
  };
  phy.nmseDb = function (est, truth) {
    let e = 0, pw = 0;
    for (let i = 0; i < truth.length; i++) {
      e += (est[i][0] - truth[i][0]) ** 2 + (est[i][1] - truth[i][1]) ** 2;
      pw += truth[i][0] ** 2 + truth[i][1] ** 2;
    }
    return 10 * Math.log10(e / pw);
  };
  // ldpc.py
  phy.H_SMALL = [[1, 1, 0, 1, 1, 0, 0], [1, 0, 1, 1, 0, 1, 0], [0, 1, 1, 1, 0, 0, 1]];
  phy.RV_ORDER = [0, 2, 3, 1];
  phy.ldpcSyndrome = (H, bits) => H.map((row) => row.reduce((s, v, i) => s + v * bits[i], 0) % 2);
  phy.ldpcIsCodeword = (H, bits) => phy.ldpcSyndrome(H, bits).every((s) => s === 0);
  /** One bit-flip step: returns {bits, flipped, votes, syndrome, done}. */
  phy.ldpcBitFlipStep = function (H, bits) {
    const s = phy.ldpcSyndrome(H, bits);
    if (s.every((x) => x === 0)) return { bits: bits.slice(), flipped: -1, votes: bits.map(() => 0), syndrome: s, done: true };
    const votes = bits.map(() => 0);
    s.forEach((bad, c) => { if (bad) H[c].forEach((v, b) => { if (v) votes[b]++; }); });
    let best = 0;
    for (let i = 1; i < votes.length; i++) if (votes[i] > votes[best]) best = i;
    const out = bits.slice();
    out[best] ^= 1;
    return { bits: out, flipped: best, votes, syndrome: s, done: false };
  };
  phy.shannonLimitDb = (rate) => 10 * Math.log10((Math.pow(2, 2 * rate) - 1) / 2);
  phy.waterfallBler = function (snrDb, rate, blockBits = 8448, gapDb = 1.5) {
    const thr = phy.shannonLimitDb(rate) + gapDb, slope = 0.9 + 0.25 * Math.log10(Math.max(blockBits, 1));
    return 1 / (1 + Math.exp(slope * (snrDb - thr)));
  };
  phy.circularBufferBits = function (nCoded, rv, nSent) {
    const start = Math.round((phy.RV_ORDER.indexOf(rv) / phy.RV_ORDER.length) * nCoded);
    return Array.from({ length: nSent }, (_, i) => (start + i) % nCoded);
  };
  phy.evm = function (Z, X) {
    let e = 0, p = 0;
    for (let i = 0; i < Z.length; i++) { e += cx.abs2([Z[i][0] - X[i][0], Z[i][1] - X[i][1]]); p += cx.abs2(X[i]); }
    return Math.sqrt(e / p);
  };
  Anim.phy = phy;

  // ----------------------------------------------------------------- drawing
  const D = {};
  D.font = (size = 12, weight = 400) =>
    `${weight} ${size}px system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`;
  D.text = function (g, s, x, y, o) {
    o = o || {};
    g.font = D.font(o.size || 12, o.weight || 400);
    g.fillStyle = o.color || "#000";
    g.textAlign = o.align || "left";
    g.textBaseline = o.base || "alphabetic";
    g.fillText(String(s), x, y);
  };
  /** Text on a rounded background so it stays readable over busy pictures. */
  D.label = function (g, s, x, y, o) {
    o = o || {};
    g.font = D.font(o.size || 12, o.weight || 600);
    const w = g.measureText(String(s)).width, h = (o.size || 12) + 6;
    const align = o.align || "center";
    const left = align === "center" ? x - w / 2 - 5 : align === "right" ? x - w - 10 : x;
    D.rr(g, left, y - h / 2, w + 10, h, 5);
    g.fillStyle = o.bg || "rgba(255,255,255,0.9)";
    g.fill();
    if (o.border) { g.strokeStyle = o.border; g.lineWidth = 1; g.stroke(); }
    D.text(g, s, left + 5, y + 0.5, { size: o.size || 12, weight: o.weight || 600, color: o.color, base: "middle" });
  };
  D.rr = function (g, x, y, w, h, r) {
    if (w < 0) { x += w; w = -w; }
    if (h < 0) { y += h; h = -h; }
    r = Math.max(0, Math.min(r, w / 2, h / 2));
    g.beginPath();
    g.moveTo(x + r, y);
    g.arcTo(x + w, y, x + w, y + h, r);
    g.arcTo(x + w, y + h, x, y + h, r);
    g.arcTo(x, y + h, x, y, r);
    g.arcTo(x, y, x + w, y, r);
    g.closePath();
  };
  D.line = function (g, x1, y1, x2, y2, color, width, dash) {
    g.beginPath();
    g.moveTo(x1, y1);
    g.lineTo(x2, y2);
    g.strokeStyle = color;
    g.lineWidth = width || 1;
    g.setLineDash(dash || []);
    g.stroke();
    g.setLineDash([]);
  };
  D.arrow = function (g, x1, y1, x2, y2, color, width, head) {
    width = width || 2;
    head = head || 8;
    const a = Math.atan2(y2 - y1, x2 - x1);
    D.line(g, x1, y1, x2 - Math.cos(a) * head * 0.6, y2 - Math.sin(a) * head * 0.6, color, width);
    g.beginPath();
    g.moveTo(x2, y2);
    g.lineTo(x2 - head * Math.cos(a - 0.45), y2 - head * Math.sin(a - 0.45));
    g.lineTo(x2 - head * Math.cos(a + 0.45), y2 - head * Math.sin(a + 0.45));
    g.closePath();
    g.fillStyle = color;
    g.fill();
  };
  D.circle = function (g, x, y, r, fill, stroke, lw) {
    g.beginPath();
    g.arc(x, y, Math.max(r, 0), 0, Math.PI * 2);
    if (fill) { g.fillStyle = fill; g.fill(); }
    if (stroke) { g.strokeStyle = stroke; g.lineWidth = lw || 1; g.stroke(); }
  };
  /** Base-station mast; (x, y) is the foot of the mast. */
  D.tower = function (g, x, y, s, color, label, labelColor) {
    s = s || 1;
    const h = 40 * s, w = 12 * s, top = y - h;
    g.strokeStyle = color;
    g.lineWidth = 2 * s;
    g.lineJoin = "round";
    g.beginPath();
    g.moveTo(x - w, y); g.lineTo(x, top); g.lineTo(x + w, y);
    g.moveTo(x - w * 0.55, y - h * 0.45); g.lineTo(x + w * 0.55, y - h * 0.45);
    g.moveTo(x - w * 0.28, y - h * 0.72); g.lineTo(x + w * 0.28, y - h * 0.72);
    g.stroke();
    g.lineWidth = 1.6 * s;
    for (const r of [7, 12]) {
      g.beginPath(); g.arc(x, top, r * s, -0.3 * Math.PI, 0.3 * Math.PI); g.stroke();
      g.beginPath(); g.arc(x, top, r * s, 0.7 * Math.PI, 1.3 * Math.PI); g.stroke();
    }
    D.circle(g, x, top, 3.5 * s, color);
    if (label) D.text(g, label, x, y + 14 * s, { align: "center", size: 12 * s, weight: 700, color: labelColor || color });
  };
  D.phone = function (g, x, y, s, color, screen) {
    s = s || 1;
    const w = 14 * s, h = 24 * s;
    D.rr(g, x - w / 2, y - h / 2, w, h, 3 * s);
    g.fillStyle = color;
    g.fill();
    D.rr(g, x - w / 2 + 2 * s, y - h / 2 + 3 * s, w - 4 * s, h - 8 * s, 1.5 * s);
    g.fillStyle = screen || "rgba(255,255,255,0.85)";
    g.fill();
  };
  D.car = function (g, x, y, s, color) {
    s = s || 1;
    D.rr(g, x - 9 * s, y - 15 * s, 18 * s, 10 * s, 3 * s);
    g.fillStyle = color; g.fill();
    D.rr(g, x - 6.5 * s, y - 13 * s, 13 * s, 6 * s, 2 * s);
    g.fillStyle = "rgba(255,255,255,0.75)"; g.fill();
    D.rr(g, x - 18 * s, y - 7 * s, 36 * s, 11 * s, 4 * s);
    g.fillStyle = color; g.fill();
    D.circle(g, x - 11 * s, y + 4 * s, 4 * s, "#222");
    D.circle(g, x + 11 * s, y + 4 * s, 4 * s, "#222");
  };
  /** Five signal bars; (x, y) is the bottom-left corner. */
  D.bars = function (g, x, y, level, on, off) {
    for (let i = 0; i < 5; i++) {
      const h = 4 + i * 3;
      g.fillStyle = i < level ? on : off;
      g.fillRect(x + i * 5, y - h, 3.5, h);
    }
  };
  D.alpha = function (hex, a) {
    const m = /^#([0-9a-f]{6})$/i.exec(String(hex).trim());
    if (!m) return hex;
    const n = parseInt(m[1], 16);
    return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`;
  };
  D.rgb = (c) => `rgb(${c[0] | 0},${c[1] | 0},${c[2] | 0})`;
  /** Linear interpolation through colour stops, t in 0..1. */
  D.ramp = function (stops, t) {
    t = U.clamp(Number.isFinite(t) ? t : 0, 0, 1) * (stops.length - 1);
    const i = Math.min(Math.floor(t), stops.length - 2), f = t - i;
    return [0, 1, 2].map((k) => stops[i][k] + (stops[i + 1][k] - stops[i][k]) * f);
  };
  D.RDYLGN = [[215, 48, 39], [244, 109, 67], [253, 174, 97], [254, 224, 139],
              [217, 239, 139], [166, 217, 106], [102, 189, 99], [26, 152, 80]];
  /** A chart frame: maps data coordinates into rectangle r = {x, y, w, h}. */
  D.plot = function (r, xmin, xmax, ymin, ymax) {
    return {
      r, xmin, xmax, ymin, ymax,
      x: (v) => r.x + ((v - xmin) / (xmax - xmin)) * r.w,
      y: (v) => r.y + r.h - ((U.clamp(v, ymin, ymax) - ymin) / (ymax - ymin)) * r.h,
    };
  };
  /** Grid lines and tick labels for a D.plot frame. */
  D.axes = function (g, P, theme, o) {
    o = o || {};
    const r = P.r;
    g.save();
    g.lineWidth = 1;
    for (const v of o.yticks || []) {
      const y = P.y(v);
      D.line(g, r.x, y, r.x + r.w, y, D.alpha(theme.muted, 0.25) || theme.border, 1);
      D.text(g, o.yfmt ? o.yfmt(v) : U.num(v, 0), r.x - 4, y, { size: 10, color: theme.muted, align: "right", base: "middle" });
    }
    for (const v of o.xticks || []) {
      const x = P.x(v);
      if (o.xgrid) D.line(g, x, r.y, x, r.y + r.h, D.alpha(theme.muted, 0.2), 1);
      D.text(g, o.xfmt ? o.xfmt(v) : U.num(v, 0), x, r.y + r.h + 12, { size: 10, color: theme.muted, align: "center" });
    }
    g.strokeStyle = theme.border;
    g.strokeRect(r.x, r.y, r.w, r.h);
    if (o.title) D.text(g, o.title, r.x, r.y - 6, { size: 12, weight: 700, color: theme.text });
    if (o.ylabel) D.text(g, o.ylabel, r.x + r.w, r.y - 6, { size: 10, color: theme.muted, align: "right" });
    g.restore();
  };
  Anim.draw = D;

  // ------------------------------------------------------------------- theme
  const DEFAULT_THEME = {
    bg: "#ffffff", text: "#1c2430", muted: "#5b6676", border: "#dde2ea", accent: "#2563eb", code: "#eef1f6",
    dark: false, good: "#16a34a", bad: "#dc2626", warn: "#d97706",
    c: ["#2563eb", "#f59e0b", "#10b981", "#ef4444", "#8b5cf6", "#ec4899", "#14b8a6", "#84cc16"],
  };
  function readTheme() {
    const t = Object.assign({}, DEFAULT_THEME);
    if (typeof document === "undefined" || typeof getComputedStyle === "undefined") return t;
    const cs = getComputedStyle(document.documentElement);
    for (const [k, v] of [["bg", "--panel"], ["text", "--text"], ["muted", "--muted"], ["border", "--border"],
                          ["accent", "--accent"], ["code", "--code-bg"]]) {
      const val = cs.getPropertyValue(v).trim();
      if (val) t[k] = val;
    }
    // Manual theme (data-theme on <html>) overrides the OS preference.
    // Dark (neon) is the native theme; only an explicit data-theme="light" is light.
    t.dark = document.documentElement.getAttribute("data-theme") !== "light";
    if (t.dark) Object.assign(t, { good: "#19f5c8", bad: "#ff5d7a", warn: "#ffd166" });
    return t;
  }
  Anim.defaultTheme = DEFAULT_THEME;
  Anim.readTheme = readTheme;

  /** Initial parameter values from a definition's controls. */
  Anim.defaults = function (def) {
    const p = {};
    for (const c of def.controls || []) if (c.key) p[c.key] = c.value;
    return p;
  };

  // ------------------------------------------------------------------ player
  const SPEEDS = [0.25, 0.5, 1, 2, 4];

  function h(tag, attrs, text) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === false || v == null) continue;
      n.setAttribute(k, v === true ? "" : v);
    }
    if (text !== undefined) n.textContent = text;
    return n;
  }
  /** Fill `node` with `str`, turning **x** into <strong>x</strong> (no HTML parsing). */
  function richText(node, str) {
    node.replaceChildren();
    String(str).split("**").forEach((part, i) => {
      if (part) node.append(i % 2 ? h("strong", {}, part) : document.createTextNode(part));
    });
  }
  function fmtControl(c, v) {
    if (c.format) return c.format(v);
    if (c.type === "select") {
      const o = c.options.find((x) => x[0] === v);
      return o ? o[1] : String(v);
    }
    const n = Number(v);
    const s = Number.isInteger(c.step) && Number.isInteger(n) ? n.toLocaleString("en") : String(Math.round(n * 1000) / 1000);
    return c.unit ? `${s} ${c.unit}` : s;
  }

  class Player {
    constructor(container, id) {
      const def = Anim.registry[id];
      if (!def) throw new Error(`No animation registered for ${id}`);
      this.def = def;
      this.W = def.width || 800;
      this.H = def.height || 450;
      this.speeds = def.speeds || SPEEDS;
      this.speed = def.defaultSpeed || 1;
      this.values = Anim.defaults(def);
      this.inputs = {};
      this.reduced = !!(root.matchMedia && root.matchMedia("(prefers-reduced-motion: reduce)").matches);
      this.playing = !this.reduced;
      this.active = true;
      this.theme = readTheme();
      this.build(container);
      this.createInstance();
      this.loop = this.loop.bind(this);
      this.raf = requestAnimationFrame(this.loop);
    }

    // ---------------------------------------------------------------- DOM
    build(container) {
      const def = this.def;
      const rootEl = h("div", { class: "anim" });
      if (def.intro) {
        const p = h("p", { class: "anim-intro" });
        richText(p, def.intro);
        rootEl.append(p);
      }

      const stage = h("div", { class: "anim-stage" });
      const canvas = h("canvas", { role: "img", "aria-label":
        `Animation: ${def.title}. The "What is happening" text below describes it in words.` });
      canvas.style.aspectRatio = `${this.W} / ${this.H}`;
      canvas.style.touchAction = def.draggable ? "none" : "auto";
      stage.append(canvas);
      rootEl.append(stage);
      this.canvas = canvas;
      this.g = canvas.getContext("2d");

      const bar = h("div", { class: "anim-bar" });
      this.playBtn = h("button", { type: "button", class: "primary anim-play" });
      this.playBtn.addEventListener("click", () => this.setPlaying(!this.playing));
      this.stepBtn = h("button", { type: "button", title: "Advance one step while paused" }, "Step");
      this.stepBtn.addEventListener("click", () => this.stepOnce());
      const restart = h("button", { type: "button" }, "Restart");
      restart.addEventListener("click", () => { this.clearLog(); this.createInstance(); });
      const speedLabel = h("label", { class: "anim-speed" });
      speedLabel.append(document.createTextNode("Speed "));
      const speedSel = h("select", { "aria-label": "Animation speed" });
      for (const s of this.speeds) {
        const o = h("option", { value: String(s) }, `${s}\u00d7`);
        if (s === this.speed) o.selected = true;
        speedSel.append(o);
      }
      speedSel.addEventListener("change", () => { this.speed = Number(speedSel.value); });
      speedLabel.append(speedSel);
      this.clockEl = h("span", { class: "anim-clock" });
      bar.append(this.playBtn, this.stepBtn, restart, speedLabel, this.clockEl);
      rootEl.append(bar);

      const cap = h("div", { class: "anim-caption" });
      cap.append(h("span", { class: "anim-caption-title" }, "What is happening"));
      this.captionEl = h("p", {});
      cap.append(this.captionEl);
      rootEl.append(cap);

      const form = h("form", { class: "anim-controls", autocomplete: "off", "aria-label": "Animation settings" });
      form.addEventListener("submit", (e) => e.preventDefault());
      const actions = h("div", { class: "anim-actions" });
      (def.controls || []).forEach((c, i) => {
        if (c.type === "button") {
          const b = h("button", { type: "button" }, c.label);
          b.addEventListener("click", () => this.call("action", c.action));
          actions.append(b);
          return;
        }
        form.append(this.buildControl(c, i));
      });
      if (actions.childElementCount) form.append(actions);
      rootEl.append(form);

      const lower = h("div", { class: "anim-lower" });
      this.statsEl = h("dl", { class: "anim-stats" });
      lower.append(this.statsEl);
      if (def.log !== false) {
        const logBox = h("div", { class: "anim-log" });
        logBox.append(h("h3", {}, "Event log"));
        this.logEl = h("ol", { "aria-live": "off" });
        logBox.append(this.logEl);
        lower.append(logBox);
      }
      rootEl.append(lower);

      container.replaceChildren(rootEl);
      this.rootEl = rootEl;
      this.updatePlayButton();

      this.ro = new ResizeObserver(() => this.resize());
      this.ro.observe(stage);
      this.resize();

      canvas.addEventListener("pointerdown", (e) => this.onPointer("down", e));
      canvas.addEventListener("pointermove", (e) => this.onPointer("move", e));
      canvas.addEventListener("pointerup", (e) => this.onPointer("up", e));
      canvas.addEventListener("pointercancel", (e) => this.onPointer("up", e));
      this.mq = root.matchMedia ? root.matchMedia("(prefers-color-scheme: dark)") : null;
      this.onScheme = () => this.refreshTheme();
      if (this.mq && this.mq.addEventListener) this.mq.addEventListener("change", this.onScheme);
    }

    /** Re-read the CSS theme (called on OS scheme change or a manual toggle). */
    refreshTheme() {
      this.theme = readTheme();
      this.call("onTheme");
      this.dirty = true;
    }

    buildControl(c, i) {
      const id = `anim-ctl-${c.key}-${i}`;
      const field = h("div", { class: "field" + (c.type === "check" ? " field-check" : "") });
      if (c.type === "check") {
        const input = h("input", { type: "checkbox", id });
        input.checked = !!this.values[c.key];
        input.addEventListener("change", () => this.changed(c, input.checked));
        const label = h("label", { for: id }, c.label);
        field.append(input, label);
        this.inputs[c.key] = { c, input };
      } else {
        const row = h("div", { class: "row" });
        const label = h("label", { for: id }, c.label);
        // A dropdown already shows its value, so only sliders get a value readout.
        const out = h("output", { for: id, hidden: c.type === "select" }, fmtControl(c, this.values[c.key]));
        row.append(label, out);
        let input;
        if (c.type === "select") {
          input = h("select", { id });
          c.options.forEach(([v, text], k) => {
            const o = h("option", { value: String(k) }, text);
            if (v === this.values[c.key]) o.selected = true;
            input.append(o);
          });
          input.addEventListener("change", () => this.changed(c, c.options[Number(input.value)][0]));
        } else {
          input = h("input", { id, type: "range", min: c.min, max: c.max, step: c.step, value: this.values[c.key] });
          input.setAttribute("aria-valuetext", fmtControl(c, this.values[c.key]));
          input.addEventListener("input", () => this.changed(c, Number(input.value)));
        }
        field.append(row, input);
        this.inputs[c.key] = { c, input, out };
      }
      if (c.help) field.append(h("small", {}, c.help));
      return field;
    }

    changed(c, v) {
      this.values[c.key] = v;
      this.refreshControl(c.key);
      this.call("onChange", c.key, v);
      this.dirty = true;
    }

    refreshControl(key) {
      const e = this.inputs[key];
      if (!e) return;
      const v = this.values[key];
      if (e.c.type === "check") { e.input.checked = !!v; return; }
      if (e.c.type === "select") {
        const k = e.c.options.findIndex((o) => o[0] === v);
        if (k >= 0) e.input.value = String(k);
      } else {
        e.input.value = String(v);
        e.input.setAttribute("aria-valuetext", fmtControl(e.c, v));
      }
      e.out.textContent = fmtControl(e.c, v);
    }

    /** Programmatic change from inside an animation (presets). */
    setValue(key, v) {
      if (!(key in this.values)) return;
      this.values[key] = v;
      this.refreshControl(key);
      this.call("onChange", key, v);
      this.dirty = true;
    }

    // ----------------------------------------------------------- instance
    makeApi() {
      const self = this;
      return {
        p: this.values,
        W: this.W,
        H: this.H,
        get theme() { return self.theme; },
        caption(text) { self.pendingCaption = text; },
        stats(list) { self.pendingStats = list; },
        log(text, kind) { self.addLog(text, kind); },
        set(key, v) { self.setValue(key, v); },
        makeCanvas(w, hgt) {
          const c = document.createElement("canvas");
          c.width = w;
          c.height = hgt;
          return c;
        },
        rng: Anim.rng, phy: Anim.phy, draw: Anim.draw, U: Anim.U,
      };
    }

    createInstance() {
      this.failed = false;
      this.pendingCaption = "";
      this.pendingStats = [];
      this.shownCaption = null;
      this.shownStats = null;
      try {
        this.inst = this.def.create(this.makeApi());
      } catch (err) {
        this.fail(err);
        return;
      }
      this.stepBtn.hidden = typeof this.inst.step !== "function";
      this.dirty = true;
      this.flush(true);
    }

    call(name, ...args) {
      if (this.failed || !this.inst || typeof this.inst[name] !== "function") return undefined;
      try {
        return this.inst[name](...args);
      } catch (err) {
        this.fail(err);
        return undefined;
      }
    }

    fail(err) {
      this.failed = true;
      console.error(err);
      richText(this.captionEl, `The animation stopped because of an error: ${err && err.message ? err.message : err}. Try Restart.`);
    }

    // ---------------------------------------------------------------- loop
    loop(ts) {
      if (this.destroyed) return;
      this.raf = requestAnimationFrame(this.loop);
      const dt = this.last == null ? 0 : Math.min((ts - this.last) / 1000, 0.05);
      this.last = ts;
      if (!this.active || this.failed) return;
      if (this.playing && dt > 0) {
        this.call("update", dt * this.speed);
        this.dirty = true;
      }
      if (this.dirty) this.render();
      if (ts - (this.lastFlush || 0) > 300) {
        this.lastFlush = ts;
        this.flush(false);
      }
    }

    render() {
      if (!this.canvasReady || this.failed) return;
      this.dirty = false;
      const g = this.g, s = this.scale * this.dpr;
      g.setTransform(s, 0, 0, s, 0, 0);
      g.fillStyle = this.theme.bg;
      g.fillRect(0, 0, this.W, this.H);
      this.call("draw", g);
    }

    flush(force) {
      if (this.failed) return;
      if (force || this.pendingCaption !== this.shownCaption) {
        this.shownCaption = this.pendingCaption;
        richText(this.captionEl, this.pendingCaption || "");
      }
      const key = JSON.stringify(this.pendingStats || []);
      if (force || key !== this.shownStats) {
        this.shownStats = key;
        this.statsEl.replaceChildren();
        for (const [label, value] of this.pendingStats || []) {
          this.statsEl.append(h("dt", {}, label), h("dd", {}, String(value)));
        }
      }
      const clock = this.call("clock");
      this.clockEl.textContent = clock || "";
    }

    stepOnce() {
      this.setPlaying(false);
      this.call("step");
      this.dirty = true;
      this.render();
      this.flush(false);
    }

    setPlaying(on) {
      this.playing = on;
      this.updatePlayButton();
    }

    updatePlayButton() {
      this.playBtn.textContent = this.playing ? "Pause" : "Play";
      this.playBtn.setAttribute("aria-pressed", String(this.playing));
    }

    /** Pause drawing while the "Detailed results" tab is shown. */
    setActive(on) {
      this.active = on;
      this.last = null;
      if (on) { this.resize(); this.dirty = true; }
    }

    resize() {
      const w = this.canvas.clientWidth;
      if (!w) return;
      this.dpr = Math.min(root.devicePixelRatio || 1, 2);
      this.canvas.width = Math.round(w * this.dpr);
      this.canvas.height = Math.round(((w * this.H) / this.W) * this.dpr);
      this.scale = w / this.W;
      this.canvasReady = true;
      this.dirty = true;
      this.render();
    }

    onPointer(kind, e) {
      if (!this.inst || this.failed) return;
      const r = this.canvas.getBoundingClientRect();
      const x = ((e.clientX - r.left) * this.W) / r.width, y = ((e.clientY - r.top) * this.H) / r.height;
      if (kind === "down") {
        if (this.call("pointerDown", x, y)) {
          this.dragging = true;
          this.canvas.setPointerCapture(e.pointerId);
          e.preventDefault();
          this.dirty = true;
        }
      } else if (kind === "move") {
        if (this.dragging) { this.call("pointerMove", x, y); this.dirty = true; }
        else this.canvas.style.cursor = this.call("cursor", x, y) || "";
      } else if (this.dragging) {
        this.dragging = false;
        this.call("pointerUp");
        this.dirty = true;
      }
    }

    // ------------------------------------------------------------------ log
    addLog(text, kind) {
      if (!this.logEl) return;
      const li = h("li", { class: `log-${kind || "info"}` });
      richText(li, text);
      this.logEl.prepend(li);
      while (this.logEl.childElementCount > 40) this.logEl.lastElementChild.remove();
    }

    clearLog() { if (this.logEl) this.logEl.replaceChildren(); }

    destroy() {
      this.destroyed = true;
      cancelAnimationFrame(this.raf);
      if (this.ro) this.ro.disconnect();
      if (this.mq && this.mq.removeEventListener) this.mq.removeEventListener("change", this.onScheme);
      this.rootEl.remove();
    }
  }
  Anim.Player = Player;

  root.Anim = Anim;
  if (typeof module !== "undefined" && module.exports) module.exports = Anim;
})(typeof window !== "undefined" ? window : globalThis);
