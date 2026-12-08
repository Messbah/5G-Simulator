"""LDPC channel coding: the real code behind 5G data (and behind HARQ, Lesson 14).

Lesson 14 used a toy Hamming code. 5G actually uses **LDPC** (low-density
parity-check) codes for data. This module has two parts:

1. A small but real LDPC code you can watch decode. A parity-check matrix H
   says which bits must XOR to zero. The decoder passes "beliefs" back and
   forth between bit nodes and check nodes (**belief propagation**) until every
   check is satisfied. This is a faithful bit-flipping / message-passing demo,
   not a toy lookup.

2. A system-level model of how a strong code behaves: the **waterfall** (block
   error rate drops sharply once SNR passes a threshold near the Shannon
   limit), the **coding gain** over an uncoded link, and the **circular
   buffer** that produces the redundancy versions (RV 0/2/3/1) HARQ sends on
   each retransmission (Lesson 14).

Reference: 5G LDPC base graphs, TS 38.212 section 5.3.2; RV ordering 0,2,3,1.
"""
from __future__ import annotations

import math

import numpy as np

# A (7,4)-style small LDPC parity-check matrix H: 3 checks over 7 bits.
# Each row is one parity check (the bits in it must XOR to 0).
H_SMALL = np.array([
    [1, 1, 0, 1, 1, 0, 0],
    [1, 0, 1, 1, 0, 1, 0],
    [0, 1, 1, 1, 0, 0, 1],
], dtype=int)

RV_ORDER = (0, 2, 3, 1)       # 5G redundancy-version transmission order


def check_nodes(H):
    """For each parity check, the bit indices it touches."""
    return [list(np.nonzero(row)[0]) for row in np.asarray(H)]


def bit_nodes(H):
    """For each bit, the checks that touch it."""
    return [list(np.nonzero(col)[0]) for col in np.asarray(H).T]


def syndrome(H, bits):
    """Which checks fail (1 = failed) for a hard bit vector."""
    return (np.asarray(H) @ np.asarray(bits)) % 2


def is_codeword(H, bits) -> bool:
    return not syndrome(H, bits).any()


def bit_flip_decode(H, received, max_iter: int = 10):
    """Hard-decision bit-flipping decoder. Flips the bit that is in the most
    failed checks, repeat. Returns (decoded bits, iterations, success, history)."""
    H = np.asarray(H)
    bits = np.asarray(received, dtype=int).copy()
    history = [bits.copy()]
    for it in range(1, max_iter + 1):
        s = syndrome(H, bits)
        if not s.any():
            return bits, it - 1, True, history
        # count failed checks each bit participates in
        failed = np.where(s)[0]
        votes = np.zeros(len(bits), dtype=int)
        for c in failed:
            for b in np.nonzero(H[c])[0]:
                votes[b] += 1
        bits = bits.copy()
        bits[int(np.argmax(votes))] ^= 1
        history.append(bits.copy())
    return bits, max_iter, is_codeword(H, bits), history


def llr_from_channel(rx_soft, snr_lin):
    """Log-likelihood ratios from a BPSK soft value y (bit 0 -> +1, 1 -> -1)."""
    return 2.0 * snr_lin * np.asarray(rx_soft, dtype=float)


def sum_product_decode(H, llr, max_iter: int = 20):
    """Soft belief-propagation (sum-product) decoder. Returns
    (hard bits, iterations, success)."""
    H = np.asarray(H)
    m, n = H.shape
    checks = check_nodes(H)
    msg = np.zeros((m, n))                      # check -> bit messages
    for it in range(1, max_iter + 1):
        # bit -> check: total belief minus the incoming message
        total = llr + msg.sum(axis=0)
        hard = (total < 0).astype(int)
        if is_codeword(H, hard):
            return hard, it - 1, True
        for c in range(m):
            bs = checks[c]
            b2c = np.array([total[b] - msg[c, b] for b in bs])
            tanh = np.tanh(np.clip(b2c / 2.0, -30, 30))
            prod = np.prod(tanh)
            for i, b in enumerate(bs):
                others = prod / tanh[i] if abs(tanh[i]) > 1e-12 else np.prod(np.delete(tanh, i))
                msg[c, b] = 2.0 * np.arctanh(np.clip(others, -1 + 1e-12, 1 - 1e-12))
    total = llr + msg.sum(axis=0)
    hard = (total < 0).astype(int)
    return hard, max_iter, is_codeword(H, hard)


# ------------------------------------------------------------- system model
def shannon_limit_db(rate: float) -> float:
    """Minimum Es/N0 (dB) for reliable communication at a given code rate on a
    BPSK/AWGN channel: SNR where rate = 0.5*log2(1+2*SNR) ... use capacity
    C = 0.5 log2(1 + 2 Es/N0); invert for Es/N0."""
    if not 0 < rate < 1:
        raise ValueError("rate must be between 0 and 1")
    return 10 * math.log10((2 ** (2 * rate) - 1) / 2)


def waterfall_bler(snr_db, rate: float, block_bits: int = 8448, gap_db: float = 1.5):
    """Block error rate of a strong LDPC code: ~0.5 at (Shannon limit + gap),
    dropping steeply (steeper for longer blocks)."""
    thr = shannon_limit_db(rate) + gap_db
    slope = 0.9 + 0.25 * math.log10(max(block_bits, 1))
    return 1.0 / (1.0 + np.exp(slope * (np.asarray(snr_db, dtype=float) - thr)))


def coding_gain_db(rate: float, target_bler: float = 1e-3, block_bits: int = 8448) -> float:
    """SNR saved vs an uncoded BPSK link at a target block error rate."""
    from math import erfc, sqrt
    # uncoded BPSK: find Eb/N0 for the needed per-bit error so the block is ok
    info_bits = int(block_bits * rate)
    pb_target = 1 - (1 - target_bler) ** (1 / max(info_bits, 1))
    lo, hi = -5.0, 30.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        pb = 0.5 * erfc(sqrt(10 ** (mid / 10)))
        if pb > pb_target:
            lo = mid
        else:
            hi = mid
    uncoded_db = lo
    snr = np.linspace(-5, 20, 2000)
    bler = waterfall_bler(snr, rate, block_bits)
    coded_db = float(snr[np.argmin(np.abs(bler - target_bler))])
    return uncoded_db - coded_db


def circular_buffer_bits(n_coded: int, rv: int, n_sent: int):
    """Which coded-bit indices a redundancy version transmits: a window into
    the circular buffer starting at the RV's offset."""
    if rv not in RV_ORDER:
        raise ValueError(f"rv must be one of {RV_ORDER}")
    start = int(round(RV_ORDER.index(rv) / len(RV_ORDER) * n_coded))
    return [(start + i) % n_coded for i in range(n_sent)]


def combined_rate_after_rvs(info_bits: int, n_per_rv: int, n_rvs: int, n_coded: int) -> float:
    """Effective code rate after sending ``n_rvs`` redundancy versions, each
    ``n_per_rv`` coded bits (capped at the mother-code bits)."""
    sent = min(n_per_rv * n_rvs, n_coded)
    return info_bits / sent if sent else float("inf")
