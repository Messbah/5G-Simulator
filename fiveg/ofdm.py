"""OFDM: how 5G puts data on many subcarriers, and why it needs a cyclic prefix.

The model is continuous in time so the cyclic prefix (CP) and the echo delay
can take any value, not just whole samples:

* Each OFDM symbol carries one complex value X[k] on each subcarrier
  k = 1..K. Subcarrier k makes exactly k turns during the useful part of the
  symbol (length U = 1), which is what keeps the subcarriers from disturbing
  each other ("orthogonal").
* A symbol occupies CP + U. During the CP the transmitter simply keeps
  sending the same waves, which is the same as copying the end of the symbol
  to its front.
* The channel adds an echo: a copy of the signal that arrives ``delay``
  later with complex gain ``echo``.
* The receiver takes M samples from the useful part only, runs a DFT and
  divides each subcarrier by the channel's response (a "one-tap equaliser").

If the echo is shorter than the CP, the window only ever sees the *current*
symbol and the equaliser undoes the echo exactly. If it is longer, part of the
previous symbol leaks in (inter-symbol interference) and errors appear.

Reference values: 3GPP TS 38.211 section 5.3.1 (CP lengths).
"""
from __future__ import annotations

import numpy as np

from .nr import Numerology

# TS 38.211: Tc = 1 / (480 kHz * 4096); normal CP = 144 * 64 * Tc / 2^mu,
# extended CP (60 kHz only) = 512 * 64 * Tc / 2^mu.
TC_S = 1.0 / (480e3 * 4096)
LIGHT_M_PER_US = 299.792458    # radio waves travel about 300 m per microsecond


def useful_symbol_us(mu: int) -> float:
    """Length of the useful part of an OFDM symbol: 1 / subcarrier spacing."""
    return 1e3 / Numerology(mu).scs_khz


def nr_cp_us(mu: int, extended: bool = False) -> float:
    """Cyclic prefix length in microseconds (ignores the slightly longer CP of
    the first symbol in every half millisecond)."""
    if extended and mu != 2:
        raise ValueError("NR only allows the extended cyclic prefix with 60 kHz (mu=2)")
    n = 512 if extended else 144
    return n * 64 * TC_S / 2 ** Numerology(mu).mu * 1e6


def cp_fraction(mu: int, extended: bool = False) -> float:
    """CP length relative to the useful symbol length."""
    return nr_cp_us(mu, extended) / useful_symbol_us(mu)


def cp_overhead(cp_frac: float) -> float:
    """Share of air time spent on the cyclic prefix."""
    if cp_frac < 0:
        raise ValueError("cp_frac must be >= 0")
    return cp_frac / (1.0 + cp_frac)


def echo_path_m(delay_us: float) -> float:
    """How much farther an echo travels if it arrives ``delay_us`` later."""
    return delay_us * LIGHT_M_PER_US


# ------------------------------------------------------------- modulation
def qam_points(qm: int) -> np.ndarray:
    """Constellation with average power 1: 2 -> QPSK, 4 -> 16QAM, 6 -> 64QAM."""
    if qm not in (2, 4, 6):
        raise ValueError("qm must be 2, 4 or 6")
    m = 2 ** (qm // 2)
    lv = np.arange(m) * 2 - (m - 1)
    pts = (lv[:, None] + 1j * lv[None, :]).ravel()
    return pts / np.sqrt(np.mean(np.abs(pts) ** 2))


def random_symbols(n_sym: int, k: int, qm: int = 2, rng=None) -> np.ndarray:
    """Random constellation points, shape (n_sym, k)."""
    rng = rng or np.random.default_rng()
    pts = qam_points(qm)
    return pts[rng.integers(0, len(pts), size=(n_sym, k))]


# --------------------------------------------------------------- the link
def _tx_value(X: np.ndarray, sym: np.ndarray, s: np.ndarray) -> np.ndarray:
    """Transmitted signal at local time s (in units of U) inside symbol ``sym``.
    Symbols before the first one are silent."""
    k = np.arange(1, X.shape[1] + 1)
    out = np.zeros(len(s), dtype=complex)
    ok = sym >= 0
    if ok.any():
        out[ok] = np.sum(X[sym[ok]] * np.exp(2j * np.pi * np.outer(s[ok], k)), axis=1)
    return out


def receive(X: np.ndarray, cp: float, delay: float = 0.0, echo: complex = 0.0,
            cfo: float = 0.0, m: int = 64, noise_std: float = 0.0, rng=None) -> np.ndarray:
    """Run every symbol of X through the echo channel and the receiver.

    Returns the DFT output (before equalisation), shape like X.
    ``cfo`` is a frequency error as a fraction of the subcarrier spacing
    (for example Doppler); its phase restarts at the start of each window.
    """
    if m <= 2 * X.shape[1]:
        raise ValueError("m must be more than twice the number of subcarriers")
    n_sym, k_sub = X.shape
    period = 1.0 + cp
    n = np.arange(m) / m                     # sample times inside the window
    out = np.empty_like(X, dtype=complex)
    k = np.arange(1, k_sub + 1)
    dft = np.exp(-2j * np.pi * np.outer(np.arange(m), k) / m) / m      # (m, K)
    for i in range(n_sym):
        t_abs = i * period + cp + n            # absolute sample times
        y = _tx_value(X, np.full(m, i), n)     # direct path, always current symbol
        if echo != 0:
            te = t_abs - delay
            sym = np.floor(te / period).astype(int)
            s = te - sym * period - cp
            y = y + echo * _tx_value(X, sym, s)
        if cfo:
            y = y * np.exp(2j * np.pi * cfo * n)
        if noise_std:
            rng = rng or np.random.default_rng()
            y = y + noise_std * (rng.normal(size=m) + 1j * rng.normal(size=m)) / np.sqrt(2)
        out[i] = y @ dft
    return out


def channel_response(k_sub: int, delay: float, echo: complex) -> np.ndarray:
    """What the echo channel does to each subcarrier: H[k] = 1 + echo * e^(-j2pi k delay)."""
    k = np.arange(1, k_sub + 1)
    return 1.0 + echo * np.exp(-2j * np.pi * k * delay)


def equalise(Y: np.ndarray, delay: float, echo: complex, track_phase: bool = True,
             X_ref: np.ndarray | None = None) -> np.ndarray:
    """One-tap equaliser, optionally followed by removing the common phase
    error of each symbol (what real receivers do with known pilot symbols)."""
    Z = Y / channel_response(Y.shape[1], delay, echo)[None, :]
    if track_phase and X_ref is not None:
        cpe = np.angle(np.sum(Z * np.conj(X_ref), axis=1))
        Z = Z * np.exp(-1j * cpe)[:, None]
    return Z


def evm(Z: np.ndarray, X: np.ndarray) -> float:
    """Error vector magnitude: RMS error relative to RMS symbol size (0 = perfect)."""
    return float(np.sqrt(np.mean(np.abs(Z - X) ** 2) / np.mean(np.abs(X) ** 2)))


def evm_db(Z: np.ndarray, X: np.ndarray) -> float:
    return float(20 * np.log10(max(evm(Z, X), 1e-12)))


def symbol_errors(Z: np.ndarray, X: np.ndarray, qm: int = 2) -> float:
    """Share of subcarrier symbols decided wrongly (nearest constellation point)."""
    pts = qam_points(qm)
    dec = pts[np.argmin(np.abs(Z[..., None] - pts) ** 2, axis=-1)]
    return float(np.mean(~np.isclose(dec, X)))


def run_link(X: np.ndarray, cp: float, delay: float = 0.0, echo: complex = 0.0,
             cfo: float = 0.0, snr_db: float | None = None, m: int = 64, rng=None,
             skip_first: bool = True) -> dict:
    """Send X, equalise, and measure. The first symbol is skipped by default
    because it has no previous symbol that could leak into it."""
    k_sub = X.shape[1]
    noise_std = 0.0
    if snr_db is not None:
        # per-subcarrier SNR: signal power per subcarrier is 1, the DFT
        # divides the noise power by m
        noise_std = float(np.sqrt(m / 10 ** (snr_db / 10)))
    Y = receive(X, cp, delay, echo, cfo, m, noise_std, rng)
    Z = equalise(Y, delay, echo, X_ref=X)
    if skip_first:
        X, Z = X[1:], Z[1:]
    return {"Z": Z, "X": X, "evm": evm(Z, X), "evm_db": evm_db(Z, X),
            "isi": delay > cp, "k": k_sub}
