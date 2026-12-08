"""PRACH – Physical Random Access Channel (Advanced Lesson A01).

Random access lets a phone that has never spoken to a base station establish
timing synchronisation and get an uplink grant. The phone sends a *preamble*
built from a Zadoff-Chu (ZC) sequence; the base station detects which preamble
was sent and estimates the round-trip delay so it can tell the phone when to
transmit.

References: 3GPP TS 38.211 sec 6.3.3 (preamble generation),
            3GPP TS 38.213 sec 8 (RACH procedure).
"""
from __future__ import annotations

import math

import numpy as np

# Preamble sequence lengths defined in TS 38.211 Table 6.3.3.1-1/2
# Long formats (mu=0,1): L=839; Short formats (mu=2,3): L=139
_LENGTHS = {839, 139}

# Standard Ncs (cyclic shift) values for unrestricted set, L=839
# TS 38.211 Table 6.3.3.1-5
NCS_UNRESTRICTED = (0, 13, 15, 18, 22, 26, 32, 38, 46, 59, 76, 93,
                    119, 167, 279, 419)


# ---------------------------------------------------------------- ZC sequences

def zc_sequence(u: int, length: int = 839) -> np.ndarray:
    """Generate a Zadoff-Chu root sequence of the given length.

    The ZC sequence has constant magnitude 1 and ideal cyclic
    autocorrelation (zero outside the main peak).

    Args:
        u: Root index, 1 <= u <= length-1, gcd(u, length) must be 1.
        length: Sequence length (839 for long preambles, 139 for short).

    Returns:
        Complex array of shape (length,), all entries magnitude 1.

    Reference: TS 38.211 eq. (6.3.3.1-2)
    """
    if length not in _LENGTHS:
        raise ValueError(f"length must be one of {_LENGTHS}, got {length}")
    if not (1 <= u <= length - 1):
        raise ValueError(f"u must be in [1, {length - 1}], got {u}")
    if math.gcd(u, length) != 1:
        raise ValueError(f"gcd(u={u}, length={length}) must be 1")
    n = np.arange(length, dtype=float)
    exp = -1j * math.pi * u * n * (n + 1) / length
    return np.exp(exp)


def cyclic_shift(seq: np.ndarray, ncs: int) -> np.ndarray:
    """Return a cyclic shift of *seq* by *ncs* samples.

    Each distinct cyclic shift of a ZC root produces an orthogonal preamble.
    The number of usable shifts is floor(length / ncs) when ncs > 0.

    Args:
        seq: Base ZC sequence of length L.
        ncs: Number of samples to shift (0 means no shift).

    Returns:
        Array of the same length as *seq*.
    """
    ncs = int(ncs) % len(seq)
    if ncs == 0:
        return seq.copy()
    return np.roll(seq, ncs)


def preamble(root_idx: int, shift_idx: int, ncs: int,
             length: int = 839) -> np.ndarray:
    """Build a PRACH preamble from a root and a cyclic shift index.

    The preamble is the ZC root sequence derived from *root_idx* (which maps
    to the ZC root u via the logical-to-physical root mapping in TS 38.211
    Table 6.3.3.1-3), cyclically shifted by *shift_idx * ncs* samples.

    For simplicity the logical-to-physical mapping is the identity here
    (u = root_idx + 1, so root_idx 0 -> u=1).

    Args:
        root_idx: Logical root sequence index (0-based).
        shift_idx: Cyclic shift index (0-based).
        ncs: Cyclic shift step in samples (from NCS_UNRESTRICTED).
        length: Sequence length (839 or 139).

    Returns:
        Complex preamble array of the given length.
    """
    u = (root_idx % (length - 1)) + 1
    while math.gcd(u, length) != 1:
        u = (u % (length - 1)) + 1
    base = zc_sequence(u, length)
    shift = shift_idx * ncs
    return cyclic_shift(base, shift)


# ---------------------------------------------------------------- detection

def xcorr_peak(rx_preamble: np.ndarray,
               candidates: list[np.ndarray]) -> tuple[int, float]:
    """Find the best-matching candidate preamble via cross-correlation.

    Uses FFT-based circular cross-correlation.  For preambles derived from the
    same ZC root, all candidates have the same peak power, so the correct
    candidate is identified by the **delay** of the peak: the cyclic-shifted
    candidate whose peak falls at sample 0 (zero delay) is the transmitted one.

    Args:
        rx_preamble: Received (possibly noisy) preamble array.
        candidates: List of reference preamble arrays.

    Returns:
        (best_index, peak_power_dB)
    """
    rx_f = np.fft.fft(rx_preamble)
    best_idx, best_pwr = 0, -np.inf
    for i, cand in enumerate(candidates):
        c_f = np.fft.fft(cand)
        xcorr = np.fft.ifft(rx_f * c_f.conj())
        xcorr_abs = np.abs(xcorr)
        peak_pos = int(np.argmax(xcorr_abs))
        # For the correct candidate the main peak sits near sample 0
        # Weight by how close the peak is to the origin
        pwr_at_zero = float(xcorr_abs[0] ** 2)
        if pwr_at_zero > best_pwr:
            best_pwr = pwr_at_zero
            best_idx = i
    peak_db = 10 * math.log10(max(best_pwr, 1e-20))
    return best_idx, peak_db


def detect_preamble(snr_db: float, ncs: int = 13, length: int = 839,
                    seed: int = 0) -> dict:
    """Simulate preamble detection at a given SNR.

    Transmits preamble (root_idx=0, shift_idx=0) through AWGN and attempts
    to detect it against all rach_capacity(ncs, length) candidates.

    Args:
        snr_db: Signal-to-noise ratio in dB.
        ncs: Cyclic shift spacing.
        length: Preamble sequence length.
        seed: RNG seed for repeatability.

    Returns:
        dict with keys:
            detected (bool): True if the correct preamble was identified.
            peak_db (float): Cross-correlation peak power in dB.
            delay_samples (int): Estimated timing offset (0 if flat AWGN).
    """
    rng = np.random.default_rng(seed)
    n_preambles = max(rach_capacity(ncs, length), 1)
    tx = preamble(0, 0, ncs, length)
    snr_lin = 10 ** (snr_db / 10)
    noise_sigma = 1.0 / math.sqrt(2 * snr_lin)
    noise = noise_sigma * (rng.standard_normal(length) +
                           1j * rng.standard_normal(length))
    rx = tx + noise
    candidates_list = [preamble(0, s, ncs, length)
                       for s in range(n_preambles)]
    best_idx, peak_db = xcorr_peak(rx, candidates_list)
    detected = best_idx == 0
    # In flat AWGN the delay is always 0
    return {"detected": detected, "peak_db": peak_db, "delay_samples": 0}


# ---------------------------------------------------------------- capacity

def rach_capacity(ncs: int, length: int = 839) -> int:
    """Number of orthogonal preambles available from a single ZC root.

    With ncs=0 each root gives exactly 1 preamble (no shifts).  Otherwise
    the number of usable cyclic shifts is floor(length / ncs).

    TS 38.211 sec 6.3.3.1 – larger Ncs values give fewer preambles but more
    delay-estimation range (useful in large cells).

    Args:
        ncs: Cyclic shift spacing in samples.
        length: Preamble length (839 or 139).

    Returns:
        Number of distinct preambles from one root.
    """
    if ncs <= 0:
        return 1
    return length // ncs
