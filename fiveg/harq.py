"""Error correction and HARQ (hybrid automatic repeat request).

Two ideas:

1. **Channel coding** adds extra (redundant) bits so the receiver can fix
   errors itself. The *code rate* is useful bits / sent bits. 5G uses LDPC
   codes; here a tiny Hamming(7,4) code shows the principle: 4 data bits are
   sent as 7 bits and any single flipped bit can be found and fixed.

2. **HARQ**: if a block still fails, the receiver says NACK and the sender
   sends again. The receiver does *not* throw the failed copy away; it keeps
   the "soft" information and combines it with the new copy:

   * no combining     - every attempt starts from scratch
   * Chase combining  - the same copy is resent; the signal powers add up
                        (SINRs add in linear units)
   * incremental redundancy (IR) - each retransmission sends *new* parity
                        bits; the code rate drops each time. Modelled by
                        adding up the information each attempt carried.

Block errors use the same 10%-at-threshold waterfall as fiveg.link.
"""
from __future__ import annotations

import math

import numpy as np

from .link import bler, cqi_entry, sinr_to_cqi

MODES = ("none", "chase", "ir")

# ------------------------------------------------------------- Hamming(7,4)
# Bit positions 1..7; parity bits sit at positions 1, 2 and 4.
_DATA_POS = (3, 5, 6, 7)


def hamming_encode(data4) -> list:
    d = [int(b) & 1 for b in data4]
    if len(d) != 4:
        raise ValueError("Hamming(7,4) encodes exactly 4 bits")
    c = [0] * 8                       # index 0 unused
    for pos, bit in zip(_DATA_POS, d):
        c[pos] = bit
    for p in (1, 2, 4):
        c[p] = sum(c[i] for i in range(1, 8) if i & p and i != p) % 2
    return c[1:]


def hamming_decode(code7) -> tuple:
    """Returns (4 data bits, position of the corrected bit 1..7 or 0 if none)."""
    c = [0] + [int(b) & 1 for b in code7]
    if len(c) != 8:
        raise ValueError("Hamming(7,4) decodes exactly 7 bits")
    syndrome = sum(p for p in (1, 2, 4) if sum(c[i] for i in range(1, 8) if i & p) % 2)
    if syndrome:
        c[syndrome] ^= 1
    return [c[i] for i in _DATA_POS], syndrome


def hamming_block_error(p: float) -> float:
    """Chance a 7-bit Hamming block has 2+ flipped bits (then it cannot be fixed)."""
    return 1 - (1 - p) ** 7 - 7 * p * (1 - p) ** 6


def uncoded_block_error(p: float, n_bits: int = 4) -> float:
    return 1 - (1 - p) ** n_bits


# ------------------------------------------------------------------- HARQ
def combined_sinr_db(sinrs_db, mode: str, qm: int = 6) -> float:
    """The SINR a single transmission would need to be as good as all of
    ``sinrs_db`` together, for the given combining mode."""
    s = np.atleast_1d(np.asarray(sinrs_db, dtype=float))
    if mode == "none":
        return float(s[-1])
    lin = 10 ** (s / 10)
    if mode == "chase":
        return float(10 * np.log10(lin.sum()))
    if mode == "ir":
        info = np.minimum(np.log2(1 + lin), qm).sum()     # bits per symbol gathered so far
        info = min(info, 30.0)
        return float(10 * np.log10(2 ** info - 1))
    raise ValueError(f"mode must be one of {MODES}")


def decode_prob(sinrs_db, cqi: int, mode: str) -> float:
    """Chance the block decodes after receiving all transmissions in ``sinrs_db``."""
    return float(1 - bler(combined_sinr_db(sinrs_db, mode, cqi_entry(cqi).qm), cqi))


def simulate(mean_sinr_db: float, cqi: int, mode: str = "chase", max_tx: int = 4,
             fading: bool = True, n: int = 20000, seed: int = 0) -> dict:
    """Send ``n`` blocks with up to ``max_tx`` transmissions each.

    Returns the share decoded after 1, 2, ... transmissions, the share lost,
    the average number of transmissions and the resulting efficiency in
    useful bits per resource element.
    """
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    if max_tx < 1:
        raise ValueError("max_tx must be at least 1")
    rng = np.random.default_rng(seed)
    qm = cqi_entry(cqi).qm
    if fading:
        h = (rng.normal(size=(n, max_tx)) ** 2 + rng.normal(size=(n, max_tx)) ** 2) / 2
        sinr = mean_sinr_db + 10 * np.log10(np.maximum(h, 1e-12))
    else:
        sinr = np.full((n, max_tx), float(mean_sinr_db))
    lin = 10 ** (sinr / 10)
    if mode == "none":
        eff = sinr
    elif mode == "chase":
        eff = 10 * np.log10(np.cumsum(lin, axis=1))
    else:
        info = np.minimum(np.cumsum(np.minimum(np.log2(1 + lin), qm), axis=1), 30.0)
        eff = 10 * np.log10(2 ** info - 1)
    ok = rng.random((n, max_tx)) >= bler(eff, cqi)
    first = np.where(ok.any(axis=1), ok.argmax(axis=1) + 1, 0)       # 0 = lost
    by_tx = np.array([np.mean(first == k) for k in range(1, max_tx + 1)])
    lost = float(np.mean(first == 0))
    used = np.where(first == 0, max_tx, first)
    mean_tx = float(used.mean())
    efficiency = cqi_entry(cqi).efficiency * (1 - lost) / mean_tx
    return {"by_tx": by_tx, "lost": lost, "mean_tx": mean_tx, "efficiency": efficiency,
            "first_bler": float(1 - by_tx[0])}


def stop_and_wait_share(n_processes: int, rtt_slots: int) -> float:
    """Share of slots that can carry data with ``n_processes`` HARQ processes
    when each one must wait ``rtt_slots`` for its ACK/NACK before sending again."""
    if n_processes < 1 or rtt_slots < 1:
        raise ValueError("need at least one process and a round trip of at least one slot")
    return min(1.0, n_processes / rtt_slots)


def best_cqi_for(mean_sinr_db: float) -> int:
    """The CQI the normal link adaptation (Lesson 6) would pick."""
    return max(int(sinr_to_cqi(mean_sinr_db)), 1)


def residual_after(first_bler: float, max_tx: int) -> float:
    """Loss if every attempt failed independently with the same BLER (no combining)."""
    return first_bler ** max_tx


def _check():  # pragma: no cover - quick self-check
    for bits in range(16):
        d = [(bits >> i) & 1 for i in range(4)]
        c = hamming_encode(d)
        assert hamming_decode(c) == (d, 0)
        for e in range(7):
            cc = c.copy()
            cc[e] ^= 1
            assert hamming_decode(cc) == (d, e + 1)
    assert math.isclose(hamming_block_error(0), 0)
