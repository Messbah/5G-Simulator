"""Channel estimation from pilots (DMRS).

Lessons 6 and 7 assumed the receiver already knew the channel H. It does not;
it has to *measure* it. The transmitter inserts known symbols called
**DMRS** (demodulation reference signals, "pilots") at fixed places in the
resource grid. The receiver, which knows what was sent, divides what it got by
what it expected to get the channel at those places, then **interpolates** to
fill in the data subcarriers in between.

    estimate at a pilot:  H_hat = Y / X  = H + noise/X        (least squares)
    between pilots:       linear (or spline) interpolation

Two things make the estimate wrong:

* **Noise** on each pilot (less pilots -> noisier, but averaging neighbours helps).
* **The channel changing between pilots** -- across frequency if pilots are
  spaced too far apart for the delay spread (Lesson 6), or across time if the
  phone moves fast (Doppler, Lesson 5). This is *aliasing*: the pilots are a
  sampled version of the channel and must sample it often enough.

Nyquist for the frequency axis: pilot spacing df must satisfy
df < 1 / delay_spread to capture the ripple.
"""
from __future__ import annotations

import numpy as np

from .wideband import frequency_response, tap_delays_powers


def pilot_positions(n_sub: int, spacing: int, offset: int = 0):
    """Indices of the pilot subcarriers (every ``spacing`` subcarriers)."""
    if spacing < 1:
        raise ValueError("spacing must be >= 1")
    return np.arange(offset % spacing, n_sub, spacing)


def ls_estimate(rx_pilots, tx_pilots):
    """Least-squares channel at the pilots: divide received by known transmitted."""
    return np.asarray(rx_pilots) / np.asarray(tx_pilots)


def interpolate(pilot_idx, pilot_h, n_sub: int, kind: str = "linear"):
    """Fill the whole band from the pilot estimates."""
    idx = np.asarray(pilot_idx, dtype=float)
    x = np.arange(n_sub)
    if kind == "nearest":
        nearest = np.clip(np.searchsorted(idx, x), 0, len(idx) - 1)
        return pilot_h[nearest]
    re = np.interp(x, idx, np.real(pilot_h))
    im = np.interp(x, idx, np.imag(pilot_h))
    return re + 1j * im


def true_channel(profile: str, rms_ns: float, n_sub: int, bandwidth_mhz: float,
                 rng=None, gains=None):
    """A frequency-selective channel realisation across the band (Lesson 6)."""
    delays, powers = tap_delays_powers(profile, rms_ns)
    f = np.linspace(-bandwidth_mhz * 1e6 / 2, bandwidth_mhz * 1e6 / 2, n_sub)
    return frequency_response(delays, powers, f, rng=rng, gains=gains)


def estimate_channel(h_true, spacing: int, snr_db: float, kind: str = "linear",
                     avg: int = 1, rng=None):
    """Full pipeline: insert pilots, add noise, LS-estimate, interpolate.

    ``avg`` averages this many neighbouring pilots (a crude noise filter).
    Returns the estimate across all subcarriers.
    """
    rng = rng or np.random.default_rng()
    n = len(h_true)
    idx = pilot_positions(n, spacing)
    noise_std = np.sqrt(10 ** (-snr_db / 10) / 2)
    tx = np.ones(len(idx))                       # DMRS are known unit symbols
    noise = noise_std * (rng.normal(size=len(idx)) + 1j * rng.normal(size=len(idx)))
    rx = h_true[idx] * tx + noise
    h_pilot = ls_estimate(rx, tx)
    if avg > 1:
        k = np.ones(avg) / avg
        h_pilot = np.convolve(h_pilot, k, mode="same")
    return idx, interpolate(idx, h_pilot, n, kind)


def nmse_db(h_hat, h_true) -> float:
    """Normalised mean-square error of the estimate, in dB (lower = better)."""
    err = np.mean(np.abs(h_hat - h_true) ** 2)
    return float(10 * np.log10(err / np.mean(np.abs(h_true) ** 2)))


def max_pilot_spacing(rms_ns: float, bandwidth_mhz: float, n_sub: int) -> float:
    """Largest pilot spacing (in subcarriers) that still samples the frequency
    ripple finely enough (Nyquist: df < 1 / delay_spread)."""
    df = (bandwidth_mhz * 1e6) / n_sub
    nyquist_hz = 1.0 / (rms_ns * 1e-9) if rms_ns > 0 else float("inf")
    return nyquist_hz / df


def time_correlation(doppler_hz: float, dmrs_period_ms: float) -> float:
    """How alike the channel is one DMRS period later (Jakes): J0(2 pi fd T).
    Near 1 = safe to interpolate in time; near 0 = the pilots are stale."""
    import numpy as np
    x = 2 * np.pi * doppler_hz * dmrs_period_ms * 1e-3
    return float(np.i0(0) if x == 0 else _j0(x))


def _j0(x: float) -> float:
    # Bessel J0 via a short series / asymptotic split (good to ~1e-6 for our range).
    import math
    if abs(x) < 8:
        y = x * x
        p = (57568490574.0 + y * (-13362590354.0 + y * (651619640.7 + y * (-11214424.18
             + y * (77392.33017 + y * (-184.9052456))))))
        q = (57568490411.0 + y * (1029532985.0 + y * (9494680.718 + y * (59272.64853
             + y * (267.8532712 + y * 1.0)))))
        return p / q
    z = 8.0 / abs(x)
    y = z * z
    xx = abs(x) - 0.785398164
    p0 = (1.0 + y * (-0.1098628627e-2 + y * (0.2734510407e-4 + y * (-0.2073370639e-5 + y * 0.2093887211e-6))))
    p1 = (-0.1562499995e-1 + y * (0.1430488765e-3 + y * (-0.6911147651e-5 + y * (0.7621095161e-6 + y * (-0.934935152e-7)))))
    import math
    return math.sqrt(0.636619772 / abs(x)) * (math.cos(xx) * p0 - z * math.sin(xx) * p1)
