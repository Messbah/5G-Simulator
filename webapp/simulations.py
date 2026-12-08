"""Parameterised simulations for the web UI - one per lesson.

Each simulation declares its parameters (type, bounds, default). The server
validates and clamps every incoming value against those declarations, so a
browser can never ask for an unbounded amount of work. A simulation returns a
matplotlib Figure plus a few headline metrics and optional tables.

Figures are built with ``matplotlib.figure.Figure`` (not pyplot) so they are
safe to create from several server threads at once.
"""
from __future__ import annotations

import base64
import io
import math
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
from matplotlib.figure import Figure

from fiveg import (access, chanest, corenet, duplex, harq, latency, ldpc, link, mimo, mobility, network, nr,
                   ofdm, scheduler, slicing, wideband)
from fiveg import channel as ch
from fiveg import propagation as pr


# ---------------------------------------------------------------- parameters
@dataclass(frozen=True)
class Param:
    key: str
    label: str
    default: float
    kind: str = "range"            # "range" or "select"
    min: float = 0
    max: float = 1
    step: float = 1
    unit: str = ""
    options: tuple = ()            # for select: ((value, label), ...)
    help: str = ""

    def spec(self) -> dict:
        d = {"key": self.key, "label": self.label, "default": self.default,
             "kind": self.kind, "unit": self.unit, "help": self.help}
        if self.kind == "select":
            d["options"] = [{"value": v, "label": l} for v, l in self.options]
        else:
            d.update(min=self.min, max=self.max, step=self.step)
        return d

    def coerce(self, raw):
        """Validate/clamp a client-supplied value; raises ValueError if unusable."""
        if raw is None:
            return self.default
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise ValueError(f"'{self.label}' must be a number")
        v = float(raw)
        if not math.isfinite(v):
            raise ValueError(f"'{self.label}' must be a finite number")
        if self.kind == "select":
            for val, _ in self.options:
                if math.isclose(v, float(val), rel_tol=1e-9, abs_tol=1e-12):
                    return val
            raise ValueError(f"'{self.label}': {raw} is not one of the allowed choices")
        v = min(max(v, self.min), self.max)
        if float(self.step).is_integer() and float(self.min).is_integer():
            return int(round(v))
        return v


SEED = Param("seed", "Random seed", 7, min=0, max=9999, step=1,
             help="Change it to get a different random draw.")


@dataclass
class SimResult:
    fig: Figure
    metrics: list = field(default_factory=list)   # [(label, value-string)]
    tables: list = field(default_factory=list)    # [{"title", "columns", "rows"}]


@dataclass(frozen=True)
class Simulation:
    id: str
    title: str
    params: tuple
    fn: Callable
    blurb: str = ""

    def spec(self) -> dict:
        return {"id": self.id, "title": self.title, "blurb": self.blurb,
                "params": [p.spec() for p in self.params]}


SIMS: dict[str, Simulation] = {}


def _register(sim_id: str, title: str, params: list, blurb: str = ""):
    def deco(fn):
        SIMS[sim_id] = Simulation(sim_id, title, tuple(params), fn, blurb)
        return fn
    return deco


def _fig(w: float, h: float) -> Figure:
    return Figure(figsize=(w, h), layout="constrained")


def _m(d: float) -> str:
    return f"{d / 1000:.2f} km" if d >= 1000 else f"{d:.0f} m"


def _cdf(ax, x, label=None, **kw):
    x = np.sort(np.asarray(x, dtype=float))
    ax.plot(x, np.arange(1, len(x) + 1) / len(x), label=label, **kw)


# ---------------------------------------------------------------- lesson 1
@_register("01_numerology", "NR numerology and peak rate", [
    Param("layers", "MIMO layers", 4, min=1, max=8, step=1),
    Param("qm", "Modulation", 8, kind="select",
          options=((2, "QPSK"), (4, "16QAM"), (6, "64QAM"), (8, "256QAM"))),
], "Peak downlink rate for each numerology at its largest standard bandwidth.")
def _numerology(p):
    layers, qm = p["layers"], p["qm"]
    cfgs = [(0, "FR1", 50), (1, "FR1", 100), (2, "FR1", 100), (3, "FR2", 400)]
    fig = _fig(10, 4.2)
    a0, a1 = fig.subplots(1, 2)
    a0.bar([f"mu={m}\n{15 * 2 ** m} kHz" for m, _, _ in cfgs],
           [nr.Numerology(m).slot_ms for m, _, _ in cfgs], color="#3b82f6")
    a0.set_yscale("log")
    a0.set_ylabel("slot duration [ms]")
    a0.set_title("Higher numerology = shorter slots")
    for mu, fr, lab in [(0, "FR1", "FR1 15 kHz"), (1, "FR1", "FR1 30 kHz"),
                        (2, "FR1", "FR1 60 kHz"), (3, "FR2", "FR2 120 kHz")]:
        bws = nr.supported_bandwidths(mu)
        a1.plot(bws, [nr.peak_rate_mbps(mu, b, layers=layers, qm=qm, fr=fr) for b in bws],
                "o-", label=lab)
    a1.set_xlabel("channel bandwidth [MHz]")
    a1.set_ylabel("peak rate [Mbit/s]")
    a1.set_title(f"Peak rate ({layers} layers, {qm} bits/symbol)")
    a1.legend()
    a1.grid(alpha=0.3)
    rows = []
    for mu, fr, bw in cfgs:
        n = nr.Numerology(mu)
        rows.append([mu, f"{n.scs_khz} kHz", f"{n.slot_ms:.3f} ms", n.slots_per_frame,
                     f"{bw} MHz ({fr})", nr.n_prb(mu, bw),
                     f"{nr.peak_rate_mbps(mu, bw, layers=layers, qm=qm, fr=fr):,.0f} Mbit/s"])
    return SimResult(fig, [
        ("Peak rate, 100 MHz @ 30 kHz", f"{nr.peak_rate_mbps(1, 100, layers=layers, qm=qm):,.0f} Mbit/s"),
    ], [{"title": "Largest standard carrier per numerology",
         "columns": ["mu", "SCS", "slot", "slots/frame", "bandwidth", "PRBs", "peak rate"],
         "rows": rows}])


# ---------------------------------------------------------------- lesson 2
@_register("02_ofdm", "OFDM and the cyclic prefix", [
    Param("cp_pct", "Cyclic prefix length", 7, min=0, max=30, step=1, unit="% of symbol",
          help="5G's normal CP is about 7%."),
    Param("echo_pct", "Echo strength", 60, min=0, max=95, step=5, unit="%"),
    Param("delay_pct", "Echo delay (for the constellation)", 5, min=0, max=40, step=1, unit="% of symbol"),
    Param("qm", "Modulation", 4, kind="select", options=((2, "QPSK"), (4, "16QAM"), (6, "64QAM"))),
    Param("snr_db", "Signal-to-noise ratio", 40, min=0, max=40, step=1, unit="dB",
          help="40 dB means almost no noise."),
    SEED,
], "Sweep the echo delay and see where the cyclic prefix stops protecting the symbols.")
def _ofdm(p):
    cp, delay, qm = p["cp_pct"] / 100, p["delay_pct"] / 100, p["qm"]
    echo = p["echo_pct"] / 100 * np.exp(1j)
    rng = np.random.default_rng(p["seed"])
    X = ofdm.random_symbols(30, 12, qm, rng)
    snr = None if p["snr_db"] >= 40 else p["snr_db"]
    delays = np.linspace(0, 0.4, 41)
    curve = [ofdm.run_link(X, cp, d, echo, snr_db=snr, rng=np.random.default_rng(1))["evm_db"] for d in delays]
    curve0 = [ofdm.run_link(X, 0.0, d, echo, snr_db=snr, rng=np.random.default_rng(1))["evm_db"] for d in delays]
    r = ofdm.run_link(X, cp, delay, echo, snr_db=snr, rng=np.random.default_rng(1))
    fig = _fig(10, 4.6)
    a0, a1 = fig.subplots(1, 2)
    a0.plot(delays * 100, np.maximum(curve, -60), label=f"CP {p['cp_pct']}%")
    a0.plot(delays * 100, np.maximum(curve0, -60), "--", label="no CP")
    a0.axvline(p["cp_pct"], color="gray", ls=":", label="CP length")
    a0.axvline(p["delay_pct"], color="red", lw=1, label="your delay")
    a0.set_xlabel("echo delay [% of symbol]")
    a0.set_ylabel("EVM [dB] (lower is better, clipped at -60)")
    a0.set_title("Error vs echo delay")
    a0.legend(fontsize=8)
    a0.grid(alpha=0.3)
    pts = ofdm.qam_points(qm)
    a1.scatter(r["Z"].real.ravel(), r["Z"].imag.ravel(), s=7, alpha=0.6, label="received")
    a1.scatter(pts.real, pts.imag, marker="+", s=70, c="k", label="ideal")
    a1.set_aspect("equal")
    lim = 1.9 if qm == 2 else 1.6
    a1.set_xlim(-lim, lim)
    a1.set_ylim(-lim, lim)
    a1.set_title(f"Received points, delay {p['delay_pct']}%")
    a1.legend(loc="upper right", fontsize=8)
    a1.grid(alpha=0.3)
    errs = ofdm.symbol_errors(r["Z"], r["X"], qm)
    evm_txt = "perfect (no error at all)" if r["evm_db"] < -100 else f"{r['evm_db']:.1f} dB ({100 * r['evm']:.1f}%)"
    inside = ("no echo" if p["echo_pct"] == 0 else
              "yes - removed completely" if delay <= cp else "no - it leaks into the next symbol")
    return SimResult(fig, [
        ("Echo inside the cyclic prefix?", inside),
        ("EVM at your delay", evm_txt),
        ("Wrong symbols", f"{100 * errs:.1f}%"),
        ("Air time spent on the CP", f"{100 * ofdm.cp_overhead(cp):.1f}%"),
        ("Echo this CP absorbs at 30 kHz", f"{cp * ofdm.useful_symbol_us(1):.2f} \u00b5s = {ofdm.echo_path_m(cp * ofdm.useful_symbol_us(1)):.0f} m extra path"),
    ], [{"title": "5G normal cyclic prefix (TS 38.211)",
         "columns": ["subcarrier spacing", "symbol", "CP", "absorbs echoes up to"],
         "rows": [[f"{15 * 2 ** mu} kHz", f"{ofdm.useful_symbol_us(mu):.2f} \u00b5s", f"{ofdm.nr_cp_us(mu):.2f} \u00b5s",
                   f"{ofdm.echo_path_m(ofdm.nr_cp_us(mu)):.0f} m extra path"] for mu in range(4)]}])


# ---------------------------------------------------------------- lesson 3
_PATTERN_OPTS = tuple((i, p) for i, p in enumerate(duplex.PATTERNS))


@_register("03_duplexing", "TDD and FDD", [
    Param("pattern", "TDD pattern", 0, kind="select", options=_PATTERN_OPTS),
    Param("guard", "Guard symbols in the special slot", 2, min=1, max=6, step=1),
    Param("uplink_sym", "Uplink symbols in the special slot", 2, min=0, max=4, step=1),
    Param("mu", "Subcarrier spacing", 1, kind="select", options=((0, "15 kHz"), (1, "30 kHz"), (3, "120 kHz"))),
    Param("radius_km", "Cell radius", 5, min=0.5, max=50, step=0.5, unit="km"),
], "Compare TDD patterns with FDD: who gets how much time, who waits, and how big a cell can be.")
def _duplex(p):
    pat = _PATTERN_OPTS[p["pattern"]][1]
    special = (14 - p["guard"] - p["uplink_sym"], p["guard"], p["uplink_sym"])
    if special[0] < 0:
        raise ValueError("Guard and uplink symbols leave no room in the 14-symbol special slot.")
    mu = p["mu"]
    names = list(duplex.PATTERNS) + ["FDD"]
    dl = [duplex.tdd_rates(1000, n, special)[0] for n in duplex.PATTERNS] + [500]
    ul = [duplex.tdd_rates(1000, n, special)[1] for n in duplex.PATTERNS] + [500]
    wd = [duplex.mean_wait_ms(n, mu, "D", special) for n in duplex.PATTERNS] + [duplex.fdd_mean_wait_ms(mu)]
    wu = [duplex.mean_wait_ms(n, mu, "U", special) for n in duplex.PATTERNS] + [duplex.fdd_mean_wait_ms(mu)]
    fig = _fig(10, 6.8)
    ax = fig.subplot_mosaic([["strip", "strip"], ["rate", "wait"]], height_ratios=[1, 2.4])
    s = duplex.symbol_directions(pat, special)
    colors = {"D": "#2563eb", "U": "#f59e0b", "G": "#9ca3af"}
    for i, c in enumerate(s):
        ax["strip"].bar(i, 1, 1, color=colors[c], edgecolor="none", align="edge")
    for i in range(len(pat) + 1):
        ax["strip"].axvline(i * 14, color="k", lw=1)
    for i, c in enumerate(pat):
        ax["strip"].text(i * 14 + 7, 0.5, c, ha="center", va="center", color="white", fontsize=12, weight="bold")
    ax["strip"].set_xlim(0, len(s))
    ax["strip"].set_yticks([])
    ax["strip"].set_xlabel("OFDM symbols in one period (blue = downlink, orange = uplink, grey = guard)")
    ax["strip"].set_title(f"{pat}: one period = {duplex.period_ms(pat, mu)} ms at {15 * 2 ** mu} kHz")
    x = np.arange(len(names))
    for a, (d_, u_, yl, tt) in zip((ax["rate"], ax["wait"]),
                                  ((dl, ul, "Mbit/s (1000 if one direction only)", "Throughput"),
                                   (wd, wu, "average wait to send [ms]", "Waiting for a turn"))):
        a.bar(x - 0.2, d_, 0.4, label="downlink", color=colors["D"])
        a.bar(x + 0.2, u_, 0.4, label="uplink", color=colors["U"])
        a.set_xticks(x, names, rotation=15, fontsize=8)
        a.set_ylabel(yl)
        a.set_title(tt)
        a.legend(fontsize=8)
        a.grid(alpha=0.3, axis="y")
    sp = duplex.symbol_split(pat, special)
    radius = duplex.guard_radius_km(mu, p["guard"])
    ok = p["radius_km"] <= radius
    rt = duplex.round_trip_us(p["radius_km"])
    guard_us = p["guard"] * nr.Numerology(mu).symbol_us
    return SimResult(fig, [
        ("Time: downlink / uplink / guard", f"{100 * sp['dl']:.1f}% / {100 * sp['ul']:.1f}% / {100 * sp['guard']:.1f}%"),
        ("Average wait: downlink / uplink", f"{duplex.mean_wait_ms(pat, mu, 'D', special):.2f} / {duplex.mean_wait_ms(pat, mu, 'U', special):.2f} ms"),
        ("FDD wait (both directions)", f"{duplex.fdd_mean_wait_ms(mu):.2f} ms"),
        ("Guard period", f"{guard_us:.1f} \u00b5s"),
        ("Round trip at your cell edge", f"{rt:.1f} \u00b5s"),
        ("Largest cell for this guard", f"{radius:.1f} km"),
        ("Your cell fits?", "yes" if ok else "no - uplink from the cell edge would overlap the downlink"),
    ], [{"title": "Clash with a neighbour using another pattern",
         "columns": ["neighbour pattern", "time one sends while the other listens"],
         "rows": [[n, f"{100 * duplex.conflict_fraction(pat, n, special):.1f}%"] for n in duplex.PATTERNS]}])


# ---------------------------------------------------------------- lesson 4
@_register("04_path_loss", "Path loss and link budget", [
    Param("carrier_ghz", "Carrier frequency", 3.5, min=0.7, max=40, step=0.1, unit="GHz"),
    Param("tx_power_dbm", "Transmit power", 43, min=20, max=60, step=1, unit="dBm"),
    Param("gain_dbi", "Antenna gains (TX + RX)", 15, min=0, max=40, step=1, unit="dBi"),
    Param("bandwidth_mhz", "Bandwidth", 100, kind="select",
          options=((20, "20 MHz"), (50, "50 MHz"), (100, "100 MHz"), (400, "400 MHz"))),
    Param("snr_db", "Required SNR", 10, min=-5, max=30, step=1, unit="dB"),
], "How far does the signal reach? Change frequency and power and watch the range.")
def _pathloss(p):
    f, tx, gain = p["carrier_ghz"], p["tx_power_dbm"], p["gain_dbi"]
    noise = pr.thermal_noise_dbm(p["bandwidth_mhz"] * 1e6, 7.0)
    min_rx = noise + p["snr_db"]
    max_pl = tx + gain - min_rx
    d = np.logspace(1, math.log10(5000), 250)
    fig = _fig(7.5, 4.8)
    ax = fig.subplots()
    ax.semilogx(d, pr.fspl_db(d, f), "--", color="gray", label="free space")
    ax.semilogx(d, pr.uma_path_loss_db(d, f, True), label="urban macro LOS")
    ax.semilogx(d, pr.uma_path_loss_db(d, f, False), label="urban macro NLOS")
    ax.axhline(max_pl, color="red", ls=":", label=f"max allowed loss {max_pl:.0f} dB")
    ax.set_xlabel("distance [m]")
    ax.set_ylabel("path loss [dB]")
    ax.set_title(f"Path loss at {f:g} GHz")
    ax.legend()
    ax.grid(alpha=0.3, which="both")
    ranges = {}
    for model, name in (("fspl", "Free space"), ("uma_los", "Urban LOS"), ("uma_nlos", "Urban NLOS")):
        ranges[name] = pr.max_range_m(tx, min_rx, f, model=model, gains_db=gain)
    metrics = [("Noise floor", f"{noise:.1f} dBm"),
               ("Needed received power", f"{min_rx:.1f} dBm"),
               ("Max path loss allowed", f"{max_pl:.1f} dB")]
    metrics += [(f"Range - {k}", _m(v) if v > 0 else "no coverage") for k, v in ranges.items()]
    return SimResult(fig, metrics)


# ---------------------------------------------------------------- lesson 5
@_register("05_fading", "Fading and Doppler", [
    Param("speed_kmh", "UE speed", 60, min=0, max=350, step=5, unit="km/h"),
    Param("carrier_ghz", "Carrier frequency", 3.5, min=0.7, max=40, step=0.1, unit="GHz"),
    Param("k_db", "Rician K-factor", 6, min=-10, max=20, step=1, unit="dB",
          help="Strength of the line-of-sight path vs scattered paths."),
    SEED,
], "Faster UEs and higher frequencies mean faster fading; a LOS path softens deep fades.")
def _fading(p):
    f, v, k, seed = p["carrier_ghz"], p["speed_kmh"], p["k_db"], p["seed"]
    dt, n = 1e-4, 1500
    t = np.arange(n) * dt * 1000
    fig = _fig(7.5, 7)
    a0, a1 = fig.subplots(2, 1)
    metrics = []
    for label, speed in ((f"your UE: {v} km/h", v), ("pedestrian: 3 km/h", 3)):
        fd = ch.doppler_hz(speed, f)
        h = ch.clarke_fading_power(n, fd, dt, np.random.default_rng(seed))
        a0.plot(t, pr.lin_to_db(h), label=f"{label} (fd={fd:.0f} Hz)")
        coh = ch.coherence_time_ms(fd)
        metrics.append((f"Doppler / coherence ({speed} km/h)",
                        f"{fd:.1f} Hz / " + ("static" if math.isinf(coh) else f"{coh:.2f} ms")))
    a0.set_ylim(-35, 10)
    a0.set_xlabel("time [ms]")
    a0.set_ylabel("channel power [dB]")
    a0.set_title("Fading over 150 ms")
    a0.legend(fontsize=8)
    a0.grid(alpha=0.3)
    rng = np.random.default_rng(seed)
    for name, s in ((f"Rician K={k} dB", ch.rician_power(60_000, k, rng)),
                    ("Rayleigh (no LOS)", ch.rayleigh_power(60_000, rng))):
        db = pr.lin_to_db(s)
        _cdf(a1, db, name)
        metrics.append((f"1% worst fade - {name}", f"{np.percentile(db, 1):.1f} dB"))
    a1.set_xlim(-30, 8)
    a1.set_xlabel("fading power relative to average [dB]")
    a1.set_ylabel("CDF")
    a1.set_title("Statistics of the fading")
    a1.legend()
    a1.grid(alpha=0.3)
    return SimResult(fig, metrics)


# ---------------------------------------------------------------- lesson 6
_WB_PROFILES = tuple((i, n) for i, n in enumerate(wideband.TDL_PROFILES))


@_register("06_wideband", "Wideband (frequency-selective) fading", [
    Param("profile", "Channel profile", 1, kind="select", options=_WB_PROFILES),
    Param("rms_ns", "Delay spread", 300, min=10, max=3000, step=10, unit="ns",
          help="How spread out the echoes are. ~30 ns indoors, ~300 ns city, >1000 ns rural."),
    Param("bw_mhz", "Bandwidth shown", 20, kind="select", options=((5, "5 MHz"), (20, "20 MHz"), (100, "100 MHz"))),
    SEED,
], "See the channel ripple across the band, and how spreading a codeword wins back the notches.")
def _wideband(p):
    name = _WB_PROFILES[p["profile"]][1]
    rng = np.random.default_rng(p["seed"])
    f, g = wideband.subcarrier_gains_db(name, p["rms_ns"], p["bw_mhz"], 600, rng)
    bc = wideband.coherence_bandwidth_hz(p["rms_ns"] * 1e-9)
    fig = _fig(10, 4.6)
    a0, a1 = fig.subplots(1, 2)
    a0.plot(f / 1e6, g, lw=1, color="#2563eb")
    a0.axhline(10 * np.log10(np.mean(10 ** (g / 10))), color="gray", ls=":", label="average")
    a0.fill_between(f / 1e6, g, -40, where=(g < -10), color="#ef4444", alpha=0.25, label="deep notch (< \u221210 dB)")
    a0.set_ylim(-40, 8)
    a0.set_xlabel("frequency across the band [MHz]")
    a0.set_ylabel("channel power [dB]")
    a0.set_title("The channel at one instant")
    a0.legend(fontsize=8)
    a0.grid(alpha=0.3)
    rms_axis = np.array([10, 30, 100, 300, 1000, 3000])
    a1.loglog(rms_axis, [wideband.coherence_bandwidth_hz(r * 1e-9) / 1e3 for r in rms_axis], "o-")
    a1.axvline(p["rms_ns"], color="red", lw=1)
    a1.set_xlabel("delay spread [ns]")
    a1.set_ylabel("coherence bandwidth [kHz]")
    a1.set_title("Flat width shrinks as echoes spread")
    a1.grid(alpha=0.3, which="both")
    div = wideband.frequency_diversity_gain_db(name, p["rms_ns"], p["bw_mhz"], 400, 250, seed=p["seed"])
    return SimResult(fig, [
        ("Coherence bandwidth", f"{bc / 1e3:.0f} kHz ({wideband.coherence_bandwidth_in_subcarriers(p['rms_ns']):.0f} subcarriers)"),
        ("Subcarriers within 3 dB of average", f"{100 * wideband.flat_fraction(g):.0f}%"),
        ("Deepest notch", f"{g.min():.1f} dB"),
        ("Cell edge: one subcarrier", f"{div['narrow_p10_db']:.1f} dB"),
        ("Cell edge: spread across band", f"{div['wide_p10_db']:.1f} dB"),
        ("Frequency-diversity gain", f"+{div['diversity_gain_db']:.1f} dB"),
    ])


# ---------------------------------------------------------------- lesson 7
@_register("07_link_adaptation", "SINR, CQI and link adaptation", [
    Param("sinr_db", "Your SINR", 12, min=-10, max=30, step=0.5, unit="dB"),
    Param("bandwidth_mhz", "Bandwidth (30 kHz SCS)", 100, kind="select",
          options=((20, "20 MHz"), (50, "50 MHz"), (100, "100 MHz"))),
    Param("layers", "MIMO layers", 1, min=1, max=4, step=1),
], "Move your SINR and see which CQI, modulation and data rate the base station picks.")
def _link(p):
    s, bw, layers = p["sinr_db"], p["bandwidth_mhz"], p["layers"]
    x = np.linspace(-10, 30, 400)
    cqi_x = link.sinr_to_cqi(x)
    fig = _fig(9, 7)
    ax = fig.subplots(2, 2)
    ax[0, 0].step(x, cqi_x, where="post")
    ax[0, 0].set_title("CQI reported by the UE")
    ax[0, 0].set_ylabel("CQI (0 = out of range)")
    ax[0, 1].plot(x, link.shannon_efficiency(x), "k--", label="Shannon limit")
    ax[0, 1].step(x, link.spectral_efficiency(cqi_x), where="post", label="5G NR CQI table")
    ax[0, 1].set_title("Spectral efficiency")
    ax[0, 1].set_ylabel("bit/s/Hz")
    ax[0, 1].legend(fontsize=8)
    for c in (1, 5, 8, 12, 15):
        ax[1, 0].semilogy(x, np.maximum(link.bler(x, c), 1e-5), label=f"CQI {c}")
    ax[1, 0].axhline(0.1, color="gray", ls=":")
    ax[1, 0].set_ylim(1e-4, 1)
    ax[1, 0].set_title("BLER (10% at each CQI's threshold)")
    ax[1, 0].set_ylabel("BLER")
    ax[1, 0].legend(fontsize=8)
    ax[1, 1].plot(x, link.rate_mbps(x, 1, bw, layers=layers), label="rate")
    ax[1, 1].plot(x, link.rate_mbps(x, 1, bw, layers=layers, with_bler=True), label="goodput")
    ax[1, 1].set_title(f"{layers} layer(s), {bw} MHz")
    ax[1, 1].set_ylabel("Mbit/s")
    ax[1, 1].legend(fontsize=8)
    for a in ax.ravel():
        a.axvline(s, color="red", lw=1.2)
        a.set_xlabel("SINR [dB]")
        a.grid(alpha=0.3, which="both")
    cqi = int(link.sinr_to_cqi(s))
    rate = float(link.rate_mbps(s, 1, bw, layers=layers))
    good = float(link.rate_mbps(s, 1, bw, layers=layers, with_bler=True))
    if cqi:
        e = link.cqi_entry(cqi)
        mod = f"{e.modulation}, code rate {e.code_rate_x1024}/1024"
        eff = f"{e.efficiency:.2f} bit/RE"
        bl = f"{100 * float(link.bler(s, cqi)):.1f}%"
    else:
        mod, eff, bl = "none (below CQI 1)", "0", "100%"
    return SimResult(fig, [
        ("CQI", str(cqi)), ("Modulation", mod), ("Efficiency", eff),
        ("Shannon limit", f"{float(link.shannon_efficiency(s)):.2f} bit/s/Hz"),
        ("BLER at this SINR", bl),
        ("Rate", f"{rate:,.1f} Mbit/s"), ("Goodput (after errors)", f"{good:,.1f} Mbit/s"),
    ])


# ---------------------------------------------------------------- lesson 14
@_register("14_harq", "Error correction and HARQ", [
    Param("sinr_db", "Average SINR", 5, min=-5, max=20, step=0.5, unit="dB"),
    Param("cqi", "Modulation and coding (CQI)", 8, min=1, max=15, step=1,
          help="CQI 8 = 16QAM, needs 8.1 dB for 10% block errors."),
    Param("max_tx", "Maximum tries (1 = no HARQ)", 4, min=1, max=6, step=1),
    Param("fading", "Channel", 0, kind="select", options=((0, "Steady"), (1, "Fading (changes every try)"))),
    SEED,
], "How often blocks are rescued by retries, with and without combining.")
def _harq(p):
    cqi, mt, fad = p["cqi"], p["max_tx"], bool(p["fading"])
    res = {m: harq.simulate(p["sinr_db"], cqi, m, mt, fading=fad, n=20000, seed=p["seed"]) for m in harq.MODES}
    names = {"none": "no combining", "chase": "Chase combining", "ir": "incremental redundancy"}
    sweep = np.arange(-4, 16, 1.0)
    fig = _fig(10, 4.6)
    a0, a1 = fig.subplots(1, 2)
    x = np.arange(1, mt + 1)
    for i, m in enumerate(harq.MODES):
        a0.bar(x + (i - 1) * 0.27, 100 * res[m]["by_tx"], 0.27, label=names[m])
    a0.set_xticks(x, [f"try {k}" for k in x])
    a0.set_ylabel("blocks decoded on this try [%]")
    a0.set_title(f"At {p['sinr_db']} dB, CQI {cqi} ({link.cqi_entry(cqi).modulation})")
    a0.legend(fontsize=8)
    a0.grid(alpha=0.3, axis="y")
    for m, ls in zip(harq.MODES, ("-", "--", ":")):
        r = [harq.simulate(s, cqi, m, mt, fading=fad, n=3000, seed=p["seed"]) for s in sweep]
        a1.semilogy(sweep, [max(q["lost"], 1e-4) for q in r], ls, label=names[m])
    a1.axvline(p["sinr_db"], color="red", lw=1)
    a1.set_xlabel("SINR [dB]")
    a1.set_ylabel(f"blocks lost after {mt} tries")
    a1.set_title("Lost blocks")
    a1.legend(fontsize=8)
    a1.grid(alpha=0.3, which="both")
    rows = [[names[m], f"{100 * (1 - r['first_bler']):.1f}%", f"{100 * r['lost']:.2f}%", f"{r['mean_tx']:.2f}",
             f"{r['efficiency']:.2f}"] for m, r in res.items()]
    return SimResult(fig, [
        ("Decoded on the first try", f"{100 * (1 - res['chase']['first_bler']):.1f}%"),
        ("Lost with no combining", f"{100 * res['none']['lost']:.2f}%"),
        ("Lost with Chase combining", f"{100 * res['chase']['lost']:.2f}%"),
        ("Lost with incremental redundancy", f"{100 * res['ir']['lost']:.2f}%"),
        ("CQI normal link adaptation would pick", str(harq.best_cqi_for(p["sinr_db"]))),
    ], [{"title": "Summary", "columns": ["combining", "1st try ok", "lost", "average tries", "useful bits / RE"],
         "rows": rows}])


# ---------------------------------------------------------------- lesson 8
@_register("08_channel_estimation", "Channel estimation and pilots (DMRS)", [
    Param("profile", "Channel profile", 1, kind="select", options=_WB_PROFILES),
    Param("rms_ns", "Delay spread", 300, min=10, max=2000, step=10, unit="ns"),
    Param("spacing", "Pilot spacing", 4, min=1, max=48, step=1, unit="subcarriers",
          help="How far apart the known DMRS symbols are."),
    Param("snr_db", "SNR at the pilots", 20, min=-5, max=40, step=1, unit="dB"),
    Param("avg", "Average neighbouring pilots", 1, min=1, max=9, step=2),
    SEED,
], "Pilots measure the channel; see where the estimate breaks as they get sparser or noisier.")
def _chanest(p):
    name = _WB_PROFILES[p["profile"]][1]
    n, bw = 600, 20
    rng = np.random.default_rng(p["seed"])
    h = chanest.true_channel(name, p["rms_ns"], n, bw, rng)
    idx, hh = chanest.estimate_channel(h, p["spacing"], p["snr_db"], "linear", p["avg"], rng)
    # average NMSE over several channel draws for the headline number
    errs = []
    for _ in range(40):
        ht = chanest.true_channel(name, p["rms_ns"], n, bw, rng)
        _, he = chanest.estimate_channel(ht, p["spacing"], p["snr_db"], "linear", p["avg"], rng)
        errs.append(chanest.nmse_db(he, ht))
    nmse = float(np.mean(errs))
    fig = _fig(10, 4.6)
    a0, a1 = fig.subplots(1, 2)
    a0.plot(10 * np.log10(np.abs(h) ** 2), "k", lw=1.3, alpha=0.6, label="true channel")
    a0.plot(10 * np.log10(np.abs(hh) ** 2), color="#2563eb", lw=1, label="estimate")
    a0.plot(idx, 10 * np.log10(np.abs(h[idx]) ** 2), ".", color="#ef4444", ms=5, label="pilots")
    a0.set_ylim(-35, 8)
    a0.set_xlabel("subcarrier")
    a0.set_ylabel("channel power [dB]")
    a0.set_title("True channel vs estimate")
    a0.legend(fontsize=8)
    a0.grid(alpha=0.3)
    sp_axis = [1, 2, 4, 8, 16, 32, 64]
    for rms, c in ((100, "#2563eb"), (p["rms_ns"], "#f59e0b"), (1500, "#ef4444")):
        ys = []
        for s in sp_axis:
            e = [chanest.nmse_db(chanest.estimate_channel(ht := chanest.true_channel(name, rms, n, bw, rng),
                 s, p["snr_db"], "linear", p["avg"], rng)[1], ht) for _ in range(12)]
            ys.append(np.mean(e))
        a1.plot(sp_axis, ys, "o-", color=c, label=f"{rms} ns")
    a1.axvline(p["spacing"], color="red", lw=1)
    a1.set_xscale("log", base=2)
    a1.set_xlabel("pilot spacing [subcarriers]")
    a1.set_ylabel("estimate error NMSE [dB]")
    a1.set_title("Error vs how sparse the pilots are")
    a1.legend(fontsize=8, title="delay spread")
    a1.grid(alpha=0.3, which="both")
    max_sp = chanest.max_pilot_spacing(p["rms_ns"], bw, n)
    n_pilots = len(idx)
    aliased = p["spacing"] > max_sp
    if nmse < -20:
        quality = "excellent"
    elif nmse < -10:
        quality = "usable"
    elif aliased:
        quality = "broken: pilots too sparse (aliased)"
    else:
        quality = "poor: too much noise"
    return SimResult(fig, [
        ("Estimate error (NMSE)", f"{nmse:.1f} dB"),
        ("Quality", quality),
        ("Pilots used", f"{n_pilots} of {n} subcarriers ({100 * n_pilots / n:.0f}% overhead)"),
        ("Largest spacing that still works", f"{max_sp:.0f} subcarriers"),
        ("Your spacing vs that limit", "fine" if p["spacing"] <= max_sp else "too sparse: the ripple is aliased"),
    ])


# ---------------------------------------------------------------- lesson 9
@_register("09_network", "Cellular networks", [
    Param("isd_m", "Inter-site distance", 500, min=100, max=2000, step=50, unit="m"),
    Param("n_ues", "Users in the area", 300, min=20, max=600, step=20),
    Param("carrier_ghz", "Carrier frequency", 3.5, kind="select",
          options=((0.7, "0.7 GHz"), (1.8, "1.8 GHz"), (3.5, "3.5 GHz"), (6.0, "6 GHz"), (28.0, "28 GHz"))),
    Param("bandwidth_mhz", "Bandwidth", 100, kind="select",
          options=((20, "20 MHz"), (50, "50 MHz"), (100, "100 MHz"))),
    Param("tx_power_dbm", "Base-station power", 46, min=30, max=60, step=1, unit="dBm"),
    SEED,
], "19 base stations, random users. Denser cells and more bandwidth change who gets what.")
def _network(p):
    isd, n_ues, seed = p["isd_m"], p["n_ues"], p["seed"]
    net = network.Network(network.hex_sites(2, isd), carrier_ghz=p["carrier_ghz"],
                          tx_power_dbm=p["tx_power_dbm"], bandwidth_mhz=p["bandwidth_mhz"])
    rng = np.random.default_rng(seed)
    xs, ys, grid = network.sinr_map(net, 2.6 * isd / 2, 90, seed=seed)
    ues = network.drop_ues(n_ues, 1.2 * isd, rng)
    res = network.evaluate(net, ues, rng)
    fig = _fig(9, 8)
    ax = fig.subplot_mosaic([["map", "map"], ["sinr", "thr"]])
    im = ax["map"].imshow(grid, extent=(xs[0], xs[-1], ys[0], ys[-1]), origin="lower",
                          cmap="RdYlGn", vmin=-10, vmax=30)
    ax["map"].scatter(net.sites[:, 0], net.sites[:, 1], c="k", marker="^", s=30)
    ax["map"].scatter(ues[:, 0], ues[:, 1], c="white", edgecolors="k", s=8, linewidths=0.4, alpha=0.8)
    fig.colorbar(im, ax=ax["map"], label="SINR [dB]")
    ax["map"].set_title("Best-server SINR (triangles = base stations, dots = users)")
    ax["map"].set_xlabel("x [m]")
    ax["map"].set_ylabel("y [m]")
    _cdf(ax["sinr"], res["sinr_db"])
    ax["sinr"].set_xlabel("user SINR [dB]")
    ax["sinr"].set_ylabel("CDF")
    ax["sinr"].set_title("SINR of the users")
    ax["sinr"].grid(alpha=0.3)
    _cdf(ax["thr"], np.maximum(res["rate_mbps"], 0.01))
    ax["thr"].set_xscale("log")
    ax["thr"].set_xlabel("user throughput [Mbit/s] (log)")
    ax["thr"].set_title("Throughput (cell shared equally)")
    ax["thr"].grid(alpha=0.3, which="both")
    load = res["cell_load"]
    return SimResult(fig, [
        ("Noise floor", f"{net.noise_dbm:.1f} dBm"),
        ("SINR median / cell edge (5th pct)",
         f"{np.median(res['sinr_db']):.1f} / {np.percentile(res['sinr_db'], 5):.1f} dB"),
        ("Throughput median", f"{np.median(res['rate_mbps']):.1f} Mbit/s"),
        ("Throughput cell edge (5th pct)", f"{np.percentile(res['rate_mbps'], 5):.2f} Mbit/s"),
        ("Users with no service (CQI 0)", f"{100 * np.mean(res['cqi'] == 0):.1f}%"),
        ("Users per active cell (mean / max)", f"{load[load > 0].mean():.1f} / {load.max()}"),
    ])


# ---------------------------------------------------------------- lesson 10
@_register("10_mimo_beamforming", "Beamforming and MIMO", [
    Param("n_elements", "Antenna elements (beamforming)", 16, min=2, max=128, step=2),
    Param("steer_deg", "Steering angle", 20, min=-60, max=60, step=5, unit="deg"),
    Param("snr_db", "SNR", 15, min=0, max=30, step=1, unit="dB"),
    Param("zf_tx", "Base-station antennas (multi-user)", 16, min=4, max=32, step=2),
    SEED,
], "Narrow beams, parallel data streams, diversity and serving several users at once.")
def _mimo(p):
    n, steer, snr, n_tx, seed = p["n_elements"], p["steer_deg"], p["snr_db"], p["zf_tx"], p["seed"]
    rng = np.random.default_rng(seed)
    fig = _fig(9, 7.5)
    ax = fig.subplots(2, 2)
    ang = np.linspace(-90, 90, 1801)
    ax[0, 0].plot(ang, mimo.beam_pattern_db(n, ang, steer), label=f"{n} elements")
    ax[0, 0].plot(ang, mimo.beam_pattern_db(4, ang, steer), "--", color="gray", label="4 elements")
    ax[0, 0].set_ylim(-40, 3)
    ax[0, 0].set_xlabel("angle [deg]")
    ax[0, 0].set_ylabel("gain [dB]")
    ax[0, 0].set_title(f"Beam steered to {steer} deg")
    ax[0, 0].legend(fontsize=8)
    grid_snr = np.arange(0, 31, 3)
    caps = {}
    for k in (1, 2, 4, 8):
        ax[0, 1].plot(grid_snr, [mimo.mimo_capacity(s, k, k, 300, rng) for s in grid_snr],
                      "o-", ms=3, label=f"{k}x{k}")
        caps[k] = mimo.mimo_capacity(snr, k, k, 600, rng)
    ax[0, 1].axvline(snr, color="red", lw=1)
    ax[0, 1].set_xlabel("SNR [dB]")
    ax[0, 1].set_ylabel("capacity [bit/s/Hz]")
    ax[0, 1].set_title("Spatial multiplexing")
    ax[0, 1].legend(fontsize=8)
    snrs = np.arange(0, 31, 2)
    outs = {}
    for k in (1, 2, 4):
        o = [mimo.mrc_outage(k, s, 0.0, 40_000, rng) for s in snrs]
        ax[1, 0].semilogy(snrs, np.maximum(o, 1e-5), "o-", ms=3, label=f"{k} RX")
        outs[k] = mimo.mrc_outage(k, snr, 0.0, 100_000, rng)
    ax[1, 0].axvline(snr, color="red", lw=1)
    ax[1, 0].set_xlabel("mean SNR [dB]")
    ax[1, 0].set_ylabel("outage (SNR < 0 dB)")
    ax[1, 0].set_title("Receive diversity")
    ax[1, 0].legend(fontsize=8)
    users = np.arange(1, min(8, n_tx) + 1)
    zf = [mimo.zf_sum_rate(n_tx, int(u), snr, 300, rng) for u in users]
    ax[1, 1].plot(users, zf, "o-")
    ax[1, 1].set_xlabel("users served together")
    ax[1, 1].set_ylabel("sum rate [bit/s/Hz]")
    ax[1, 1].set_title(f"Multi-user MIMO ({n_tx} TX, {snr} dB)")
    for a in ax.ravel():
        a.grid(alpha=0.3, which="both")
    return SimResult(fig, [
        ("Array gain", f"{10 * math.log10(n):.1f} dBi"),
        ("Beamwidth (-3 dB)", f"{mimo.half_power_beamwidth_deg(n):.1f} deg (at broadside)"),
        ("Capacity 1x1 / 4x4 / 8x8", f"{caps[1]:.1f} / {caps[4]:.1f} / {caps[8]:.1f} bit/s/Hz"),
        ("Outage with 1 / 2 / 4 RX antennas", f"{outs[1]:.2e} / {outs[2]:.2e} / {outs[4]:.2e}"),
        ("Multi-user sum rate (max users)", f"{zf[-1]:.1f} bit/s/Hz with {users[-1]} users"),
    ])


# ---------------------------------------------------------------- lesson 11
@_register("11_initial_access", "Initial access", [
    Param("n_ues", "Phones connecting at once", 50, min=1, max=300, step=1),
    Param("n_preambles", "Preamble codes", 64, kind="select", options=((16, "16"), (32, "32"), (64, "64 (5G)"), (128, "128"))),
    Param("start_margin", "Loudness of the first try", -2, min=-8, max=6, step=1, unit="dB",
          help="Negative = too quiet to be heard reliably."),
    Param("ramp", "Power ramp per try", 2, min=0, max=6, step=1, unit="dB"),
    Param("n_beams", "SSB beams", 8, kind="select", options=((4, "4"), (8, "8"), (16, "16"), (64, "64 (mmWave)"))),
    SEED,
], "How fast a crowd of phones gets connected, and how the SSB beams cover the cell.")
def _access(p):
    r = access.simulate_rach(p["n_ues"], p["n_preambles"], p["start_margin"], p["ramp"], runs=80, seed=p["seed"])
    crowd = [1, 10, 25, 50, 100, 200, 300]
    sweep = [access.simulate_rach(k, p["n_preambles"], p["start_margin"], p["ramp"], runs=30, seed=p["seed"]) for k in crowd]
    fig = _fig(10, 4.6)
    a0, a1 = fig.subplots(1, 2)
    ang = np.linspace(-60, 60, 181)
    nb = p["n_beams"]
    gains = np.array([access.ssb_gains_db(a, nb) for a in ang])
    for i in range(nb):
        a0.plot(ang, gains[:, i], lw=1)
    a0.plot(ang, gains.max(axis=1), "k", lw=2, label="best beam")
    a0.set_ylim(-20, 10 * np.log10(nb) + 2)
    a0.set_xlabel("phone direction [deg]")
    a0.set_ylabel("gain [dBi]")
    a0.set_title(f"{nb} SSB beams")
    a0.legend(fontsize=8)
    a0.grid(alpha=0.3)
    a1.plot(crowd, [s["mean_delay_ms"] for s in sweep], "o-", label="average")
    a1.plot(crowd, [s["p95_delay_ms"] for s in sweep], "s--", label="95% of phones")
    a1.axvline(p["n_ues"], color="red", lw=1)
    a1.set_xlabel("phones connecting at once")
    a1.set_ylabel("time to get through [ms]")
    a1.set_title("Random access delay")
    a1.legend(fontsize=8)
    a1.grid(alpha=0.3)
    edge = float(gains.max(axis=1).min())
    return SimResult(fig, [
        ("Phones connected (within 10 tries)", f"{100 * r['success']:.1f}%"),
        ("Chance of a unique code on the first try", f"{100 * access.unique_preamble_prob(p['n_ues'], p['n_preambles']):.1f}%"),
        ("Failed tries caused by collisions", f"{100 * r['collision_share']:.0f}%"),
        ("Average tries", f"{r['mean_attempts']:.2f}" if r["success"] else "\u2013"),
        ("Average / 95% delay", f"{r['mean_delay_ms']:.0f} / {r['p95_delay_ms']:.0f} ms" if r["success"] else "\u2013"),
        ("Beam sweep time (30 kHz)", f"{access.sweep_duration_ms(nb, 1):.1f} ms every {access.SSB_PERIOD_MS:.0f} ms"),
        ("Weakest spot between beams", f"{edge:.1f} dBi (peak {10 * np.log10(nb):.1f})"),
    ])


# ---------------------------------------------------------------- lesson 12
_POLICY_NAMES = {"round_robin": "round robin", "max_ci": "max C/I",
                 "proportional_fair": "proportional fair"}


@_register("12_scheduling", "MAC scheduling", [
    Param("sinr0", "UE 0 average SINR (near)", 22, min=-5, max=35, step=1, unit="dB"),
    Param("sinr1", "UE 1 average SINR (middle)", 14, min=-5, max=35, step=1, unit="dB"),
    Param("sinr2", "UE 2 average SINR (cell edge)", 5, min=-5, max=35, step=1, unit="dB"),
    Param("n_slots", "Simulated slots", 5000, min=1000, max=20000, step=1000),
    Param("tc_slots", "PF averaging window", 100, min=10, max=1000, step=10, unit="slots"),
    SEED,
], "Who gets the next slot? Compare total throughput against fairness.")
def _sched(p):
    sinr = [p["sinr0"], p["sinr1"], p["sinr2"]]
    results = [scheduler.simulate(pol, sinr, n_slots=p["n_slots"], tc_slots=p["tc_slots"],
                                  seed=p["seed"]) for pol in scheduler.POLICIES]
    names = [_POLICY_NAMES[r.policy] for r in results]
    labels = [f"UE{i} ({s:g} dB)" for i, s in enumerate(sinr)]
    fig = _fig(9, 7)
    ax = fig.subplot_mosaic([["thr", "share"], ["tot", "tot"]])
    x, w = np.arange(3), 0.25
    for i, lab in enumerate(labels):
        ax["thr"].bar(x + (i - 1) * w, [r.throughput_mbps[i] for r in results], w, label=lab)
        ax["share"].bar(x + (i - 1) * w, [r.slot_share[i] for r in results], w, label=lab)
    for k, ttl, yl in (("thr", "Per-user throughput", "Mbit/s"), ("share", "Airtime share", "fraction of slots")):
        ax[k].set_xticks(x, names)
        ax[k].set_title(ttl)
        ax[k].set_ylabel(yl)
    ax["thr"].legend(fontsize=8)
    ax["tot"].bar(names, [r.total_mbps for r in results], color="#3b82f6")
    ax["tot"].set_ylabel("cell throughput [Mbit/s]")
    twin = ax["tot"].twinx()
    twin.plot(names, [r.fairness for r in results], "ro-")
    twin.set_ylim(0, 1.05)
    twin.set_ylabel("Jain fairness (red)")
    ax["tot"].set_title("Efficiency vs fairness")
    rows = [[n_, *[f"{t:.1f}" for t in r.throughput_mbps], f"{r.total_mbps:.1f}", f"{r.fairness:.3f}"]
            for n_, r in zip(names, results)]
    best = max(results, key=lambda r: r.total_mbps)
    fair = max(results, key=lambda r: r.fairness)
    return SimResult(fig, [
        ("Highest total throughput", _POLICY_NAMES[best.policy]),
        ("Fairest", _POLICY_NAMES[fair.policy]),
    ], [{"title": "Throughput [Mbit/s]",
         "columns": ["policy", "UE0", "UE1", "UE2", "total", "Jain fairness"], "rows": rows}])


# ---------------------------------------------------------------- lesson 13
@_register("13_handover", "Mobility and handover", [
    Param("hysteresis_db", "Hysteresis", 2, min=0, max=15, step=0.5, unit="dB"),
    Param("ttt_ms", "Time-to-trigger", 160, min=0, max=2000, step=40, unit="ms"),
    Param("speed_kmh", "UE speed", 60, min=10, max=200, step=10, unit="km/h"),
    Param("shadow_sigma_db", "Shadowing strength", 6, min=0, max=10, step=0.5, unit="dB"),
    SEED,
], "A UE drives A -> B -> A. Too little protection = ping-pong, too much = late handover.")
def _handover(p):
    kw = dict(round_trip=True, hysteresis_db=p["hysteresis_db"], ttt_s=p["ttt_ms"] / 1000,
              speed_kmh=p["speed_kmh"], shadow_sigma_db=p["shadow_sigma_db"])
    r = mobility.simulate_handover(seed=p["seed"], **kw)
    cell = "AB"
    fig = _fig(9, 6.5)
    a0, a1 = fig.subplots(2, 1, sharex=True)
    a0.plot(r.time_s, r.rsrp_dbm[0], label="cell A", alpha=0.85)
    a0.plot(r.time_s, r.rsrp_dbm[1], label="cell B", alpha=0.85)
    for t, _, _ in r.handovers:
        a0.axvline(t, color="red", ls="--", alpha=0.6, lw=1)
        a1.axvline(t, color="red", ls="--", alpha=0.6, lw=1)
    a0.set_ylabel("RSRP [dBm]")
    a0.set_title(f"{r.n_handovers} handovers, {r.ping_pongs} ping-pongs (red = handover)")
    a0.legend(loc="upper right")
    a1.plot(r.time_s, r.sinr_db, color="#16a34a")
    a1.axhline(-6.7, color="gray", ls=":", label="no service below this")
    a1.set_ylabel("SINR [dB]")
    a1.set_xlabel("time [s]")
    a1.legend(loc="lower right", fontsize=8)
    for a in (a0, a1):
        a.grid(alpha=0.3)
    # Average over several random shadowing realisations
    runs = [mobility.simulate_handover(seed=p["seed"] * 1000 + i, **kw) for i in range(20)]
    events = []
    for i, (t, f, to) in enumerate(r.handovers[:30]):
        pp = i > 0 and r.handovers[i - 1][1] == to and r.handovers[i - 1][2] == f \
            and t - r.handovers[i - 1][0] <= 5.0
        events.append([f"{t:.1f} s", f"{cell[f]} -> {cell[to]}", "ping-pong" if pp else ""])
    return SimResult(fig, [
        ("This run: handovers / ping-pongs", f"{r.n_handovers} / {r.ping_pongs}"),
        ("This run: time without service", f"{100 * r.outage_fraction:.2f}%"),
        ("Average of 20 runs: handovers", f"{np.mean([x.n_handovers for x in runs]):.2f}"),
        ("Average of 20 runs: ping-pongs", f"{np.mean([x.ping_pongs for x in runs]):.2f}"),
        ("Average of 20 runs: no service", f"{100 * np.mean([x.outage_fraction for x in runs]):.2f}%"),
        ("Average of 20 runs: mean SINR", f"{np.mean([x.sinr_db.mean() for x in runs]):.1f} dB"),
        ("Ideal", "2 handovers, 0 ping-pongs"),
    ], [{"title": "Handover events (this run)", "columns": ["time", "move", "note"], "rows": events}]
        if events else [])


# ---------------------------------------------------------------- lesson 15
@_register("15_ldpc", "LDPC channel coding", [
    Param("rate", "Code rate (useful bits / sent bits)", 0.5, kind="select",
          options=((1 / 3, "1/3 (strong)"), (0.5, "1/2"), (2 / 3, "2/3"), (0.8, "0.8"), (0.92, "0.92 (light)"))),
    Param("block_bits", "Block length", 8448, kind="select",
          options=((100, "100 bits (short)"), (1000, "1000 bits"), (8448, "8448 bits (5G max)"))),
    Param("snr_db", "SNR", 0, min=-8, max=12, step=0.5, unit="dB"),
    Param("target", "Target block error rate", 3, kind="select",
          options=((1, "10%"), (2, "1%"), (3, "0.1%"), (4, "0.01%"))),
], "The LDPC waterfall, coding gain, and how close a strong code gets to the Shannon limit.")
def _ldpc(p):
    rate, bb = p["rate"], p["block_bits"]
    target = 10 ** (-p["target"])
    snr = np.linspace(-8, 14, 400)
    fig = _fig(10, 4.6)
    a0, a1 = fig.subplots(1, 2)
    for r, c in ((1 / 3, "#16a34a"), (0.5, "#2563eb"), (0.8, "#ef4444")):
        a0.semilogy(snr, np.maximum(ldpc.waterfall_bler(snr, r, bb), 1e-6), color=c, lw=1.2, label=f"rate {r:.2f}")
        a0.axvline(ldpc.shannon_limit_db(r), color=c, ls=":", lw=1)
    a0.semilogy(snr, np.maximum(ldpc.waterfall_bler(snr, rate, bb), 1e-6), "k", lw=2, label=f"you: rate {rate:.2f}")
    a0.axvline(p["snr_db"], color="gray", lw=1)
    a0.axhline(target, color="gray", ls="--", lw=1)
    a0.set_ylim(1e-5, 1)
    a0.set_xlabel("SNR [dB]")
    a0.set_ylabel("block error rate")
    a0.set_title("Waterfall (dotted = Shannon limit)")
    a0.legend(fontsize=8)
    a0.grid(alpha=0.3, which="both")
    rates = np.linspace(0.1, 0.95, 40)
    a1.plot(rates, [ldpc.shannon_limit_db(r) for r in rates], label="Shannon limit")
    a1.plot(rates, [ldpc.coding_gain_db(r, target, bb) for r in rates], label="coding gain")
    a1.axvline(rate, color="gray", lw=1)
    a1.set_xlabel("code rate")
    a1.set_ylabel("dB")
    a1.set_title("Lower rate protects more")
    a1.legend(fontsize=8)
    a1.grid(alpha=0.3)
    bler_here = float(ldpc.waterfall_bler(p["snr_db"], rate, bb))
    thr = ldpc.shannon_limit_db(rate)
    return SimResult(fig, [
        ("Shannon limit for this rate", f"{thr:.1f} dB"),
        ("Block error rate at your SNR", f"{bler_here:.1%}" if bler_here > 1e-4 else f"{bler_here:.1e}"),
        ("Distance from the Shannon limit", f"{p['snr_db'] - thr:.1f} dB"),
        ("Coding gain vs no coding", f"+{ldpc.coding_gain_db(rate, target, bb):.1f} dB"),
        ("Redundancy-version order (HARQ)", "RV 0 \u2192 2 \u2192 3 \u2192 1"),
    ])


# ---------------------------------------------------------------- lesson 16
@_register("16_core_network", "The 5G core network", [
    Param("core_km", "Distance to the core data centre", 300, min=0, max=1500, step=50, unit="km"),
    Param("upf_km", "Distance to the UPF and server", 600, min=0, max=1500, step=25, unit="km"),
    Param("radio_ms", "One radio message", 2, min=0.5, max=10, step=0.5, unit="ms"),
    Param("proc_ms", "Processing per core message", 1, min=0.1, max=5, step=0.1, unit="ms"),
], "How long signalling takes, and how much latency the data path's distance adds.")
def _core(p):
    names = list(corenet.PROCEDURES)
    times = [corenet.procedure_time_ms(n, p["core_km"], p["radio_ms"], p["proc_ms"]) for n in names]
    fig = _fig(10, 4.6)
    a0, a1 = fig.subplots(1, 2)
    a0.bar(names, times, color="#2563eb")
    for i, v in enumerate(times):
        a0.text(i, v, f"{v:.1f} ms", ha="center", va="bottom", fontsize=9)
    a0.set_ylabel("time [ms]")
    a0.set_title(f"Signalling, core {p['core_km']} km away")
    a0.grid(alpha=0.3, axis="y")
    km = np.arange(0, 1601, 25)
    a1.plot(km, [corenet.user_plane_rtt_ms(k) for k in km])
    a1.axvline(p["upf_km"], color="red", lw=1, label="your UPF")
    a1.axhline(10, color="gray", ls=":", label="10 ms budget (5QI 82)")
    a1.set_xlabel("distance to the UPF and server [km]")
    a1.set_ylabel("ping time [ms]")
    a1.set_title("Data path round trip")
    a1.legend(fontsize=8)
    a1.grid(alpha=0.3)
    rtt = corenet.user_plane_rtt_ms(p["upf_km"])
    return SimResult(fig, [
        ("Registration", f"{times[0]:.1f} ms ({len(corenet.procedure_steps('registration'))} messages)"),
        ("Data session setup", f"{times[1]:.1f} ms"),
        ("Waking up (service request)", f"{times[2]:.1f} ms"),
        ("Ping time with your UPF", f"{rtt:.1f} ms"),
        ("Saving if the UPF moved to the edge (5 km)", f"{max(rtt - corenet.user_plane_rtt_ms(5), 0):.1f} ms"),
    ], [{"title": "Quality of service classes", "columns": ["5QI", "type", "delay budget", "errors below", "example", "your ping fits?"],
         "rows": [[q["5qi"], q["type"], f"{q['delay_ms']} ms", f"{q['error_rate']:.0e}", q["use"],
                   "yes" if rtt <= q["delay_ms"] else "no"] for q in corenet.QOS]}])


# ---------------------------------------------------------------- lesson 17
@_register("17_slicing", "Network slicing", [
    Param("capacity", "Carrier capacity", 1000, min=500, max=5000, step=100, unit="Mbit/s"),
    Param("embb_pct", "eMBB guaranteed share", 45, min=0, max=100, step=5, unit="%"),
    Param("urllc_pct", "URLLC guaranteed share", 20, min=0, max=100, step=5, unit="%"),
    Param("mmtc_pct", "mMTC guaranteed share", 10, min=0, max=100, step=5, unit="%"),
    Param("urllc_demand", "URLLC demand", 75, min=10, max=400, step=5, unit="Mbit/s"),
    Param("flash_mbps", "Flash-crowd eMBB demand (21-22 h, 0 = none)", 1400, min=0, max=6000, step=100,
          unit="Mbit/s"),
    SEED,
], "Static vs dynamic sharing over a day, including a flash crowd.")
def _slicing(p):
    cap = float(p["capacity"])
    total_pct = p["embb_pct"] + p["urllc_pct"] + p["mmtc_pct"]
    if total_pct > 100:
        raise ValueError(f"Guaranteed shares add up to {total_pct}%; they must be 100% or less.")
    rng = np.random.default_rng(p["seed"])
    hours = np.arange(0, 24, 0.25)
    scale = cap / 1000.0
    embb = scale * (250 + 450 * np.exp(-((hours - 20.5) ** 2) / 8) + 80 * rng.random(len(hours)))
    if p["flash_mbps"] > 0:
        embb[(hours >= 21) & (hours < 22)] = p["flash_mbps"]
    urllc = p["urllc_demand"] * (0.9 + 0.2 * rng.random(len(hours)))
    mmtc = scale * (30 + 40 * (np.sin(hours * 2 * np.pi / 6) > 0.9) + 5 * rng.random(len(hours)))
    names = ["eMBB", "URLLC", "mMTC"]
    shares = [p["embb_pct"] / 100, p["urllc_pct"] / 100, p["mmtc_pct"] / 100]
    prios = [3, 1, 2]

    def slices_at(i):
        d = [embb[i], urllc[i], mmtc[i]]
        return [slicing.Slice(n, float(x), s, pr_) for n, x, s, pr_ in zip(names, d, shares, prios)]

    res = {}
    for mode, fn in (("static", slicing.allocate_static), ("dynamic", slicing.allocate_dynamic)):
        al = [fn(cap, slices_at(i)) for i in range(len(hours))]
        res[mode] = {"alloc": {n: np.array([a.allocated[n] for a in al]) for n in names},
                     "sat": {n: np.array([a.satisfaction[n] for a in al]) for n in names},
                     "util": np.array([a.utilisation for a in al])}
    fig = _fig(10, 7)
    ax = fig.subplots(2, 2, sharex=True)
    for col, mode in enumerate(("static", "dynamic")):
        ax[0, col].stackplot(hours, *[res[mode]["alloc"][n] for n in names], labels=names)
        ax[0, col].plot(hours, embb + urllc + mmtc, "k--", lw=1, label="total demand")
        ax[0, col].axhline(cap, color="red", lw=1)
        ax[0, col].set_title(f"{mode.capitalize()}: allocated capacity")
        ax[0, col].set_ylabel("Mbit/s")
        ax[0, col].legend(loc="upper left", fontsize=7)
        for n in names:
            ax[1, col].plot(hours, res[mode]["sat"][n], label=n)
        ax[1, col].set_ylim(0, 1.05)
        ax[1, col].set_ylabel("demand satisfied")
        ax[1, col].set_xlabel("hour of day")
        ax[1, col].legend(fontsize=7)
        for a in (ax[0, col], ax[1, col]):
            a.grid(alpha=0.3)
    rows = [[m, f"{100 * r['util'].mean():.1f}%", f"{100 * r['sat']['eMBB'].mean():.1f}%",
             f"{100 * r['sat']['URLLC'].min():.1f}%", f"{100 * r['sat']['mMTC'].mean():.1f}%"]
            for m, r in res.items()]
    gain = 100 * (res["dynamic"]["util"].mean() - res["static"]["util"].mean())
    return SimResult(fig, [
        ("Guaranteed shares in total", f"{total_pct}%"),
        ("Utilisation gain from dynamic sharing", f"{gain:+.1f} points"),
        ("URLLC worst-case satisfaction (dynamic)", f"{100 * res['dynamic']['sat']['URLLC'].min():.1f}%"),
    ], [{"title": "Static vs dynamic",
         "columns": ["mode", "capacity used", "eMBB satisfied (avg)", "URLLC satisfied (worst)",
                     "mMTC satisfied (avg)"], "rows": rows}])


# ---------------------------------------------------------------- lesson 18
@_register("18_latency_urllc", "Latency and URLLC", [
    Param("mu", "Numerology", 1, kind="select",
          options=((0, "mu 0 - 15 kHz"), (1, "mu 1 - 30 kHz"), (2, "mu 2 - 60 kHz"), (3, "mu 3 - 120 kHz"))),
    Param("symbols", "Transmission length", 14, kind="select",
          options=((2, "2 symbols (mini-slot)"), (4, "4 symbols"), (7, "7 symbols"), (14, "14 symbols (full slot)"))),
    Param("bler", "Block error rate", 0.1, kind="select",
          options=((0.3, "30%"), (0.1, "10%"), (0.01, "1%"), (0.001, "0.1%"), (0.0001, "0.01%"))),
    Param("max_retx", "Max retransmissions", 3, min=0, max=4, step=1),
    Param("transport_ms", "Transport / core delay", 0.5, min=0, max=5, step=0.1, unit="ms"),
    Param("target_ms", "Latency target", 1.0, min=0.5, max=10, step=0.5, unit="ms"),
    SEED,
], "Can your configuration meet a 1 ms URLLC target? Try mini-slots and higher numerology.")
def _latency(p):
    mu, sym, bl, rt = p["mu"], p["symbols"], p["bler"], p["max_retx"]
    tr, target = p["transport_ms"], p["target_ms"]
    s = latency.latency_samples_ms(mu, bl, n=100_000, symbols=sym, max_retx=rt,
                                   transport_ms=tr, seed=p["seed"])
    ok = np.isfinite(s)
    fig = _fig(10, 4.8)
    a0, a1 = fig.subplots(1, 2)
    parts = ["alignment", "transmission", "processing", "harq", "transport"]
    bottoms = np.zeros(2)
    for part in parts:
        vals = np.array([latency.latency_breakdown_ms(mu, sym, r, transport_ms=tr)[part] for r in (0, 1)])
        a0.bar(["1st attempt", "after 1 retx"], vals, bottom=bottoms, label=part)
        bottoms += vals
    a0.axhline(target, color="red", ls="--", label="target")
    a0.set_ylabel("average one-way latency [ms]")
    a0.set_title("Latency budget")
    a0.legend(fontsize=8)
    x = np.sort(s[ok])
    if len(x):
        idx = np.linspace(0, len(x) - 1, min(len(x), 3000)).astype(int)
        a1.plot(x[idx], (idx + 1) / len(s))
    a1.axvline(target, color="red", ls="--", label=f"{target:g} ms target")
    a1.set_xlim(0, max(target * 2.5, float(np.percentile(x, 99.5)) * 1.1 if len(x) else 1))
    a1.set_ylim(0, 1.02)
    a1.set_xlabel("latency [ms]")
    a1.set_ylabel("fraction delivered by then")
    a1.set_title("Latency distribution")
    a1.legend(loc="lower right")
    a1.grid(alpha=0.3)
    within = float(np.mean(s <= target))
    pct = (lambda q: f"{np.percentile(x, q):.2f} ms") if len(x) else (lambda q: "n/a")
    verdict = "Target met (>= 99.9%)" if within >= 0.999 else (
        "Target met for most packets" if within >= 0.9 else "Target NOT met")
    return SimResult(fig, [
        ("Delivered within the retransmission limit", f"{100 * ok.mean():.4f}%"),
        (f"Delivered within {target:g} ms", f"{100 * within:.4f}%"),
        ("Verdict", verdict),
        ("Median / 99th / 99.9th percentile", f"{pct(50)} / {pct(99)} / {pct(99.9)}"),
        ("Theory: 1 - BLER^(retx+1)", f"{100 * latency.reliability_after_retx(bl, rt):.4f}%"),
    ])


# ---------------------------------------------------------------- running
def get_spec(sim_id: str) -> dict:
    return SIMS[sim_id].spec()


def run(sim_id: str, raw: dict | None) -> dict:
    """Validate parameters, run the simulation and encode the result."""
    sim = SIMS[sim_id]
    raw = raw or {}
    params = {pm.key: pm.coerce(raw.get(pm.key)) for pm in sim.params}
    result = sim.fn(params)
    buf = io.BytesIO()
    result.fig.savefig(buf, format="png", dpi=100)
    return {
        "id": sim_id,
        "params": params,
        "image": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii"),
        "metrics": [{"label": k, "value": v} for k, v in result.metrics],
        "tables": result.tables,
    }


# ============================================================ Advanced lessons
from fiveg import prach as _prach, baseband as _bb, refsig as _rs
from fiveg import pdcch as _pdcch, pdsch as _pdsch, pusch as _pusch, pucch as _pucch


# -------------------------------------------------- x19 PRACH
@_register("x19_prach", "PRACH preamble detection", [
    Param("snr_db", "Signal quality (SNR)", 5, min=-15, max=25, step=1, unit="dB"),
    Param("ncs", "Cyclic shift Ncs", 13, kind="select",
          options=((13, "13 (small cell, 64 preambles)"),
                   (22, "22 (38 preambles)"),
                   (38, "38 (22 preambles)"),
                   (76, "76 (11 preambles)"),
                   (119, "119 (7 preambles)"),
                   (419, "419 (2 preambles, rural)"))),
    SEED,
], "Cross-correlation peak vs noise floor, and preamble capacity vs Ncs.")
def _prach_sim(p):
    snr, ncs, seed = p["snr_db"], p["ncs"], p["seed"]
    n_trials = 200
    rng = np.random.default_rng(seed)
    det_pct = np.mean([_prach.detect_preamble(snr, ncs=ncs, seed=int(rng.integers(0, 9999)))["detected"]
                       for _ in range(n_trials)])
    snrs = np.arange(-15, 26, 1.0)
    det_snr = [np.mean([_prach.detect_preamble(s, ncs=ncs, seed=k)["detected"] for k in range(80)])
               for s in snrs]
    ncs_vals = [n for n in _prach.NCS_UNRESTRICTED if n > 0]
    caps = [_prach.rach_capacity(n, 839) for n in ncs_vals]
    fig = _fig(10, 4.4)
    a0, a1 = fig.subplots(1, 2)
    a0.plot(snrs, [100 * d for d in det_snr], "o-", ms=4, color="#19f5c8")
    a0.axvline(snr, color="#ff5d7a", ls="--", label=f"Current SNR {snr} dB")
    a0.set_xlabel("SNR (dB)"); a0.set_ylabel("Detection rate (%)")
    a0.set_title(f"Preamble detection (Ncs={ncs})"); a0.legend(); a0.grid(alpha=0.3)
    a0.set_ylim(-5, 105)
    bars = a1.bar([str(n) for n in ncs_vals], caps, color="#2dd4ff")
    idx = ncs_vals.index(ncs) if ncs in ncs_vals else 0
    bars[idx].set_color("#ff5d7a")
    a1.set_xlabel("Ncs"); a1.set_ylabel("Preambles per root")
    a1.set_title("Preamble capacity vs Ncs (L=839)"); a1.grid(alpha=0.3, axis="y")
    cap = _prach.rach_capacity(ncs, 839)
    return SimResult(fig, [
        ("Detection rate", f"{100 * det_pct:.1f}%"),
        ("Preambles available (selected Ncs)", str(cap)),
        ("Cell radius estimate", f"~{ncs * 0.12:.1f} km"),
    ])


# -------------------------------------------------- x20 Baseband
@_register("x20_baseband", "NR baseband chain", [
    Param("tbs", "Transport block size", 2048, min=100, max=8000, step=100, unit="bits"),
    Param("code_rate_x100", "Target code rate", 50, kind="select",
          options=((30, "0.30 – low rate"), (50, "0.50 – medium"), (75, "0.75 – high"), (93, "0.93 – very high"))),
    Param("qm", "Modulation", 6, kind="select",
          options=((2, "QPSK"), (4, "16QAM"), (6, "64QAM"), (8, "256QAM"))),
    Param("n_prb", "PRBs", 25, min=1, max=100, step=1),
], "Data flow through CRC → LDPC → rate matching → QAM → OFDM, and QAM constellation.")
def _baseband_sim(p):
    tbs = p["tbs"]; cr = p["code_rate_x100"] / 100; qm = p["qm"]; n_prb = p["n_prb"]
    bg = _bb.select_base_graph(tbs, cr)
    seg = _bb.segment_transport_block(tbs, bg)
    z = _bb.lifting_size(seg["K"], bg)
    n_re = n_prb * _pdsch.n_re_per_prb()
    rm = _bb.rate_match(n_re, 1, qm, cr)
    rng = np.random.default_rng(42)
    bits = rng.integers(0, 2, 6 * 64, dtype=np.uint8)
    syms64 = _bb.qam_symbols(bits, 6)
    stages = ["TB", "+CRC", "LDPC out", "Rate matched", "Symbols"]
    sizes = [tbs, tbs + 24, seg["K"] * seg["C"], rm["bits_per_slot"], rm["bits_per_slot"] // qm]
    fig = _fig(11, 4.4)
    a0, a1, a2 = fig.subplots(1, 3)
    colors = ["#19f5c8", "#2dd4ff", "#b06bff", "#ffd166", "#ff5d7a"]
    a0.barh(stages, sizes, color=colors)
    a0.set_xlabel("Bits (symbols for last stage)")
    a0.set_title("Production line (1 slot)")
    a0.grid(alpha=0.3, axis="x")
    bits_qm = rng.integers(0, 2, qm * 256, dtype=np.uint8)
    syms = _bb.qam_symbols(bits_qm, qm)
    a1.scatter(syms.real, syms.imag, s=4, c="#19f5c8", alpha=0.5)
    a1.set_aspect("equal"); a1.set_title(f"QAM constellation (Qm={qm})")
    a1.set_xlabel("I"); a1.set_ylabel("Q"); a1.grid(alpha=0.2)
    ofdm_sym = _bb.ofdm_modulate(np.ones(32, dtype=complex), 64, 5)
    a2.plot(np.abs(ofdm_sym)); a2.axvspan(0, 5, color="#b06bff", alpha=0.3, label="CP")
    a2.set_xlabel("Sample"); a2.set_title("OFDM symbol time domain"); a2.legend()
    a2.grid(alpha=0.3)
    return SimResult(fig, [
        ("Base graph", f"BG{bg}"), ("Code blocks C", str(seg["C"])),
        ("Lifting size Z", str(z)), ("Actual code rate", f"{rm['actual_rate']:.3f}"),
        ("Bits per slot", str(rm["bits_per_slot"])),
    ])


# -------------------------------------------------- x21 Reference signals
@_register("x21_refsig", "NR reference signals", [
    Param("n_prb", "PRBs", 25, min=1, max=100, step=1),
    Param("dmrs_type", "DM-RS type", 1, kind="select", options=((1, "Type 1 (6 RE/PRB)"), (2, "Type 2 (4 RE/PRB)"))),
    Param("num_symbols", "PDSCH symbols", 14, min=7, max=14, step=1),
    Param("show_ptrs", "Show PT-RS (high freq)", 0, kind="select",
          options=((0, "Off (FR1)"), (1, "On (FR2, 64QAM+)"))),
], "Resource element overhead per signal type, and PSS/SSS sequences.")
def _refsig_sim(p):
    n_prb = p["n_prb"]; dt = int(p["dmrs_type"]); ns = p["num_symbols"]
    show_ptrs = p["show_ptrs"] == 1
    dmrs_re_per_prb = {1: 6, 2: 4}[dt]
    dmrs_re = dmrs_re_per_prb * n_prb
    csi_re = _rs.csi_rs_re_count(1, n_prb)
    ptrs_re = (n_prb // 4) if show_ptrs else 0
    total = n_prb * 12 * ns
    data_re = max(0, total - dmrs_re - csi_re - ptrs_re)
    labels = ["Data", "DM-RS", "CSI-RS"] + (["PT-RS"] if show_ptrs else [])
    vals = [data_re, dmrs_re, csi_re] + ([ptrs_re] if show_ptrs else [])
    colors_pie = ["#19f5c8", "#b06bff", "#2dd4ff", "#ffd166"]
    fig = _fig(10, 4.4)
    a0, a1 = fig.subplots(1, 2)
    pss = _rs.pss_sequence(0)
    a0.plot(np.real(pss), ".", ms=3, label="PSS (N_ID_2=0)")
    a0.plot(np.real(_rs.sss_sequence(10, 0)), ".", ms=3, alpha=0.6, label="SSS (N_ID_1=10)")
    a0.set_xlabel("Subcarrier"); a0.set_ylabel("Re(x)")
    a0.set_title("PSS / SSS waveforms (127 RE each)"); a0.legend(); a0.grid(alpha=0.3)
    wedges, texts, autotexts = a1.pie(vals, labels=labels,
                                       colors=colors_pie[:len(vals)], autopct="%1.1f%%",
                                       startangle=90)
    a1.set_title(f"RE allocation ({n_prb} PRBs, {ns} symbols)")
    return SimResult(fig, [
        ("DM-RS REs", str(dmrs_re)), ("CSI-RS REs", str(csi_re)),
        ("PT-RS REs", str(ptrs_re)), ("Data REs", str(data_re)),
        ("Pilot overhead", f"{100 * (dmrs_re + csi_re + ptrs_re) / max(total, 1):.1f}%"),
    ])


# -------------------------------------------------- x22 PDCCH
@_register("x22_pdcch", "PDCCH blind decoding", [
    Param("snr_db", "SNR", 5, min=-15, max=25, step=1, unit="dB"),
    Param("agg_level", "Aggregation level", 4, kind="select",
          options=((1, "AL 1 (1 CCE)"), (2, "AL 2"), (4, "AL 4"), (8, "AL 8"), (16, "AL 16"))),
    Param("coreset_rb", "CORESET size", 24, min=6, max=96, step=6, unit="RBs"),
    Param("dci_fmt", "DCI format", 0, kind="select",
          options=((0, "0_0 (UL grant)"), (1, "1_0 (DL assign)"), (2, "1_1 (DL full)"), (3, "2_0 (slot fmt)"))),
], "Detection probability vs SNR for each aggregation level, and CORESET overhead.")
def _pdcch_sim(p):
    snr = p["snr_db"]; al = int(p["agg_level"]); crb = p["coreset_rb"]
    fmt_map = {0: "0_0", 1: "1_0", 2: "1_1", 3: "2_0"}
    fmt = fmt_map[int(p["dci_fmt"])]
    dci_b = _pdcch.dci_payload_bits(fmt)
    n_cce = _pdcch.cce_count(crb, 1)
    snrs = np.arange(-15, 26, 0.5)
    fig = _fig(10, 4.4)
    a0, a1 = fig.subplots(1, 2)
    for a_l, ls in zip((1, 2, 4, 8, 16), ("-", "--", ":", "-.", (0, (3, 1, 1, 1)))):
        prob = [_pdcch.decode_success_prob(s, a_l, dci_b) for s in snrs]
        a0.plot(snrs, prob, ls=ls, label=f"AL={a_l}")
    a0.axvline(snr, color="#ff5d7a", ls="--", alpha=0.6)
    a0.set_xlabel("SNR (dB)"); a0.set_ylabel("Detection probability")
    a0.set_title(f"DCI {fmt} detection (CORESET={crb} RBs)")
    a0.legend(fontsize=8); a0.grid(alpha=0.3)
    als = [1, 2, 4, 8, 16]
    cands = [_pdcch.candidates(a, n_cce) for a in als]
    bar_col = ["#ff5d7a" if a == al else "#19f5c8" for a in als]
    a1.bar([str(a) for a in als], cands, color=bar_col)
    a1.set_xlabel("Aggregation level"); a1.set_ylabel("Max candidates")
    a1.set_title(f"Candidates available ({n_cce} CCEs)")
    a1.grid(alpha=0.3, axis="y")
    p_det = _pdcch.decode_success_prob(snr, al, dci_b)
    return SimResult(fig, [
        ("CCEs in CORESET", str(n_cce)), ("DCI bits", str(dci_b)),
        ("Polar code length", str(_pdcch.polar_encoded_length(dci_b))),
        (f"P(detect) at AL={al}, SNR={snr} dB", f"{100 * p_det:.1f}%"),
        ("False alarm (all candidates)", f"{_pdcch.blind_decode_false_alarm(_pdcch.total_blind_decodes(crb, 1)):.2e}"),
    ])


# -------------------------------------------------- x23 PDSCH
@_register("x23_pdsch", "PDSCH throughput", [
    Param("mcs", "MCS index", 14, min=0, max=27, step=1),
    Param("n_prb", "PRBs", 25, min=1, max=100, step=1),
    Param("n_layers", "MIMO layers", 1, kind="select",
          options=((1, "1 layer"), (2, "2 layers"), (4, "4 layers"))),
    Param("table", "MCS table", 1, kind="select", options=((1, "Table 1 (64QAM)"), (2, "Table 2 (256QAM)"))),
    Param("mu", "Numerology μ", 1, kind="select",
          options=((0, "μ=0, 15 kHz"), (1, "μ=1, 30 kHz"), (3, "μ=3, 120 kHz"))),
], "PDSCH throughput vs MCS, PRBs, and layers.")
def _pdsch_sim(p):
    mcs = p["mcs"]; n_prb = p["n_prb"]; n_lay = int(p["n_layers"])
    table = int(p["table"]); mu = int(p["mu"])
    slot_ms = 1.0 / (2 ** mu * 2) if mu < 3 else 1.0 / (2 ** mu * 2)
    tbs = _pdsch.tbs_approximate(mcs, n_prb, n_lay, table)
    tp = _pdsch.throughput_mbps(mcs, n_prb, n_lay, slot_ms)
    mcs_r = list(range(28))
    fig = _fig(11, 4.4)
    a0, a1, a2 = fig.subplots(1, 3)
    for nl, ls in zip((1, 4), ("-o", "-s")):
        tp_mcs = [_pdsch.throughput_mbps(m, 25, nl, slot_ms) for m in mcs_r]
        a0.plot(mcs_r, tp_mcs, ls, ms=3, label=f"{nl} layer(s)")
    a0.axvline(mcs, color="#ff5d7a", ls="--", alpha=0.6, label=f"MCS={mcs}")
    a0.set_xlabel("MCS"); a0.set_ylabel("Mbit/s"); a0.set_title("Throughput vs MCS (25 PRBs)")
    a0.legend(fontsize=8); a0.grid(alpha=0.3)
    prbs = list(range(1, 101, 2))
    tp_prb = [_pdsch.throughput_mbps(mcs, pr, n_lay, slot_ms) for pr in prbs]
    a1.plot(prbs, tp_prb); a1.axvline(n_prb, color="#ff5d7a", ls="--")
    a1.set_xlabel("PRBs"); a1.set_ylabel("Mbit/s")
    a1.set_title(f"Throughput vs PRBs (MCS={mcs}, {n_lay}L)"); a1.grid(alpha=0.3)
    qms = [_pdsch.mcs_table(m, table)["qm"] for m in mcs_r]
    rates = [_pdsch.mcs_table(m, table)["target_rate"] for m in mcs_r]
    c_map = {2: "#19f5c8", 4: "#2dd4ff", 6: "#b06bff", 8: "#ffd166"}
    bar_c = [c_map.get(q, "#aaa") for q in qms]
    a2.bar(mcs_r, rates, color=bar_c)
    a2.axvline(mcs, color="#ff5d7a", ls="--")
    a2.set_xlabel("MCS"); a2.set_ylabel("Code rate")
    a2.set_title(f"MCS table {table}"); a2.grid(alpha=0.3, axis="y")
    m_info = _pdsch.mcs_table(mcs, table)
    return SimResult(fig, [
        ("TBS", f"{tbs} bits"), ("Throughput", f"{tp:.1f} Mbit/s"),
        ("Modulation", f"Qm={m_info['qm']} ({['','QPSK','','','16QAM','','64QAM','','256QAM'][m_info['qm']]})"),
        ("Code rate", f"{m_info['target_rate']:.3f}"),
        ("N_RE per PRB", str(_pdsch.n_re_per_prb())),
    ])


# -------------------------------------------------- x24 PUSCH
@_register("x24_pusch", "PUSCH power control", [
    Param("path_loss_db", "Path loss", 110, min=70, max=170, step=1, unit="dB"),
    Param("m_prb", "Allocated PRBs", 25, min=1, max=100, step=1),
    Param("p0_dbm", "P0 (base power)", -80, min=-120, max=-60, step=1, unit="dBm"),
    Param("waveform", "Waveform", 0, kind="select",
          options=((0, "CP-OFDM (~11 dB PAPR)"), (1, "DFT-s-OFDM (~7 dB PAPR)"))),
], "Transmit power vs path loss, PAPR comparison, and coverage vs bandwidth.")
def _pusch_sim(p):
    pl = p["path_loss_db"]; m_prb = p["m_prb"]
    p0 = p["p0_dbm"]; wf = "dfts_ofdm" if p["waveform"] == 1 else "cp_ofdm"
    p_tx = _pusch.pusch_power_dbm(p0, pl, m_prb)
    pl_range = np.arange(70, 175, 1.0)
    fig = _fig(11, 4.4)
    a0, a1, a2 = fig.subplots(1, 3)
    for m, ls in zip((1, 10, 25, 100), ("-", "--", ":", "-.")):
        pwr = [_pusch.pusch_power_dbm(p0, x, m) for x in pl_range]
        a0.plot(pl_range, pwr, ls=ls, label=f"{m} PRBs")
    a0.axhline(23, color="#ff5d7a", ls="--", label="P_max")
    a0.axvline(pl, color="#b06bff", ls=":", alpha=0.7)
    a0.set_xlabel("Path loss (dB)"); a0.set_ylabel("Tx power (dBm)")
    a0.set_title("Open-loop power control"); a0.legend(fontsize=8); a0.grid(alpha=0.3)
    wf_names = ["CP-OFDM", "DFT-s-OFDM"]
    paprs = [_pusch.papr_db("cp_ofdm"), _pusch.papr_db("dfts_ofdm")]
    bar_col = ["#b06bff" if i == p["waveform"] else "#19f5c8" for i in range(2)]
    a1.bar(wf_names, paprs, color=bar_col)
    a1.set_ylabel("PAPR (dB)"); a1.set_title("Waveform PAPR"); a1.grid(alpha=0.3, axis="y")
    for i, v in enumerate(paprs):
        a1.text(i, v + 0.1, f"{v:.0f} dB", ha="center")
    prbs_n = list(range(1, 51, 2))
    gain = [_pusch.coverage_gain_db(100, pr) for pr in prbs_n]
    a2.plot(prbs_n, gain); a2.axvline(m_prb, color="#ff5d7a", ls="--")
    a2.set_xlabel("Narrow allocation (PRBs)")
    a2.set_ylabel("Coverage gain vs 100 PRBs (dB)")
    a2.set_title("Power concentration gain"); a2.grid(alpha=0.3)
    return SimResult(fig, [
        ("Tx power", f"{p_tx:.1f} dBm"),
        ("Waveform", wf.replace("_", "-")),
        ("PAPR", f"{_pusch.papr_db(wf):.0f} dB"),
        ("UCI overhead (2 ACK+11 CSI, 1000 RE)", f"{_pusch.uci_overhead_re(2, 11, 1000)} RE"),
        ("Coverage gain (25 vs 100 PRBs)", f"{_pusch.coverage_gain_db(100, 25):.1f} dB"),
    ])


# -------------------------------------------------- x25 PUCCH
@_register("x25_pucch", "PUCCH formats", [
    Param("uci_bits", "UCI payload bits", 2, min=1, max=20, step=1),
    Param("n_symbols", "PUCCH symbols", 4, min=1, max=14, step=1),
    Param("snr_db", "SNR", 5, min=-15, max=25, step=1, unit="dB"),
    Param("fmt", "PUCCH format", 0, kind="select",
          options=((0, "Format 0 (1-2 bit, seq)"), (1, "Format 1 (1-2 bit, OCC)"),
                   (2, "Format 2 (3-11 bit, polar)"), (3, "Format 3 (>2 bit, DM-RS)"),
                   (4, "Format 4 (>2 bit, MUX)"))),
], "PUCCH detection probability vs SNR and UCI capacity by format.")
def _pucch_sim(p):
    uci = p["uci_bits"]; nsym = p["n_symbols"]
    snr = p["snr_db"]; fmt = int(p["fmt"])
    auto_fmt = _pucch.select_format(uci, nsym)
    snrs = np.arange(-15, 26, 0.5)
    fig = _fig(10, 4.4)
    a0, a1 = fig.subplots(1, 2)
    for f, ls in zip(range(5), ("-", "--", ":", "-.", (0, (3, 1, 1, 1)))):
        prob = [_pucch.detection_prob(s, uci, f) for s in snrs]
        a0.plot(snrs, prob, ls=ls, label=f"Fmt {f}")
    a0.axvline(snr, color="#ff5d7a", ls="--", alpha=0.6)
    a0.set_xlabel("SNR (dB)"); a0.set_ylabel("Detection probability")
    a0.set_title(f"PUCCH detection ({uci} UCI bits)")
    a0.legend(fontsize=8); a0.grid(alpha=0.3)
    syms_r = list(range(1, 15))
    for f, ls in zip((0, 1, 2, 3), ("-o", "--s", ":^", "-.x")):
        cap = [_pucch.harq_ack_capacity(f, s, 1) for s in syms_r]
        a1.plot(syms_r, cap, ls, ms=4, label=f"Fmt {f}")
    a1.set_xlabel("Symbols"); a1.set_ylabel("Max HARQ-ACK bits")
    a1.set_title("UCI capacity by format and length")
    a1.legend(fontsize=8); a1.grid(alpha=0.3)
    p_det = _pucch.detection_prob(snr, uci, fmt)
    return SimResult(fig, [
        ("Auto-selected format", f"Format {auto_fmt}"),
        ("Multiplexing capacity", f"{_pucch.multiplexing_capacity(fmt)} UEs"),
        ("Format 2 PRBs needed", str(_pucch.format2_prbs(uci))),
        (f"P(detect) Fmt{fmt} at {snr} dB", f"{100 * p_det:.1f}%"),
    ])
