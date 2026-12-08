"""Wideband (frequency-selective) fading.

Lesson 5 faded the whole signal by one number. A wide signal is not so lucky:
echoes (Lesson 2) arrive at different delays, so the subcarriers add up
differently across the band. Some subcarriers are strong, some are in a deep
notch, at the same instant. That is **frequency-selective fading**.

A channel is a set of **taps**: each tap is a copy of the signal with a delay
and an average power. The frequency response is

    H(f) = sum_i  a_i * exp(-j 2 pi f tau_i),   a_i ~ CN(0, p_i)

The spread of the taps in time (**delay spread**) sets how fast H changes
across frequency. The **coherence bandwidth** is the width over which the
channel stays roughly flat, about 1 / (5 * rms delay spread).

Power-delay profiles follow the 3GPP TDL models (TS 38.901 Table 7.7.2); the
delays here are scaled by a chosen rms delay spread.
"""
from __future__ import annotations

import numpy as np

# 3GPP TDL profiles: (normalised delay, power in dB). Subset of TS 38.901.
TDL_PROFILES = {
    "TDL-A (NLOS, 5 taps)": [(0.0, -13.4), (0.3819, 0.0), (0.4025, -2.2),
                             (0.5868, -4.0), (0.6100, -6.0)],
    "TDL-C (NLOS, 7 taps)": [(0.0, -4.4), (0.2099, -1.2), (0.2219, -3.5), (0.2514, -5.2),
                             (0.5133, -7.0), (0.7705, -4.7), (1.0000, -6.1)],
    "Two taps (echo)": [(0.0, 0.0), (1.0, -3.0)],
    "One tap (flat)": [(0.0, 0.0)],
}


def profile(name: str):
    if name not in TDL_PROFILES:
        raise ValueError(f"profile must be one of {list(TDL_PROFILES)}")
    return TDL_PROFILES[name]


def tap_delays_powers(name: str, rms_ns: float):
    """Tap delays (seconds) and linear powers (summing to 1) for a profile
    scaled to a wanted rms delay spread in nanoseconds."""
    prof = profile(name)
    d = np.array([t for t, _ in prof])
    p = 10 ** (np.array([pw for _, pw in prof]) / 10)
    p = p / p.sum()
    mean = np.sum(p * d)
    spread = np.sqrt(np.sum(p * (d - mean) ** 2))
    scale = (rms_ns * 1e-9 / spread) if spread > 0 else 0.0
    return d * scale, p


def rms_delay_spread_ns(delays_s, powers) -> float:
    p = np.asarray(powers, dtype=float)
    p = p / p.sum()
    d = np.asarray(delays_s, dtype=float)
    mean = np.sum(p * d)
    return float(np.sqrt(np.sum(p * (d - mean) ** 2)) * 1e9)


def coherence_bandwidth_hz(rms_delay_s: float, corr: float = 0.5) -> float:
    """Width over which the channel stays correlated. corr=0.5 -> 1/(5 sigma)."""
    if rms_delay_s <= 0:
        return float("inf")
    k = 5.0 if corr >= 0.5 else 50.0
    return 1.0 / (k * rms_delay_s)


def frequency_response(delays_s, powers, freqs_hz, rng=None, gains=None):
    """H(f) for one random draw of complex tap gains (Rayleigh per tap)."""
    rng = rng or np.random.default_rng()
    p = np.asarray(powers, dtype=float)
    if gains is None:
        gains = (rng.normal(size=len(p)) + 1j * rng.normal(size=len(p))) / np.sqrt(2) * np.sqrt(p)
    f = np.asarray(freqs_hz, dtype=float)
    return gains @ np.exp(-2j * np.pi * np.outer(np.asarray(delays_s), f))


def subcarrier_gains_db(name: str, rms_ns: float, bandwidth_mhz: float, n_sub: int,
                        rng=None, gains=None):
    """|H|^2 in dB across ``n_sub`` evenly spaced subcarriers over the band."""
    delays, powers = tap_delays_powers(name, rms_ns)
    f = np.linspace(-bandwidth_mhz * 1e6 / 2, bandwidth_mhz * 1e6 / 2, n_sub)
    h = frequency_response(delays, powers, f, rng, gains)
    return f, 10 * np.log10(np.maximum(np.abs(h) ** 2, 1e-12))


def flat_fraction(gains_db, within_db: float = 3.0) -> float:
    """Share of subcarriers within ``within_db`` of the average power."""
    g = np.asarray(gains_db, dtype=float)
    avg = 10 * np.log10(np.mean(10 ** (g / 10)))
    return float(np.mean(np.abs(g - avg) <= within_db))


def frequency_diversity_gain_db(name: str, rms_ns: float, bandwidth_mhz: float,
                                n_sub: int = 600, trials: int = 400, seed: int = 0) -> dict:
    """Spreading a codeword across the whole band vs sending it on one
    subcarrier. Returns the 10th-percentile SINR (cell-edge) for each, in dB
    relative to the average, and their difference (the diversity gain)."""
    rng = np.random.default_rng(seed)
    delays, powers = tap_delays_powers(name, rms_ns)
    f = np.linspace(-bandwidth_mhz * 1e6 / 2, bandwidth_mhz * 1e6 / 2, n_sub)
    narrow, wide = [], []
    for _ in range(trials):
        g = (rng.normal(size=len(powers)) + 1j * rng.normal(size=len(powers))) / np.sqrt(2) * np.sqrt(powers)
        power = np.abs(frequency_response(delays, powers, f, gains=g)) ** 2
        narrow.append(power[rng.integers(n_sub)])      # one random subcarrier
        wide.append(power.mean())                      # averaged across the band
    n_db = 10 * np.log10(np.percentile(narrow, 10))
    w_db = 10 * np.log10(np.percentile(wide, 10))
    return {"narrow_p10_db": float(n_db), "wide_p10_db": float(w_db),
            "diversity_gain_db": float(w_db - n_db)}


def coherence_bandwidth_in_subcarriers(rms_ns: float, scs_khz: float = 30.0) -> float:
    return coherence_bandwidth_hz(rms_ns * 1e-9) / (scs_khz * 1e3)
