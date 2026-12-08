"""Radio latency: numerology, mini-slots and HARQ retransmissions (URLLC)."""
from __future__ import annotations

import numpy as np

from .nr import SYMBOLS_PER_SLOT, Numerology


def latency_breakdown_ms(mu: int, symbols: int = SYMBOLS_PER_SLOT, retx: int = 0,
                         processing_slots: float = 1.0, harq_rtt_slots: float = 4.0,
                         transport_ms: float = 0.5) -> dict:
    """Average one-way user-plane latency components in milliseconds.

    * alignment  - waiting for the next transmission opportunity (avg half a slot,
                   or half the transmission length for mini-slots)
    * transmission - the OFDM symbols carrying the packet
    * processing - encode/decode at both ends
    * harq       - extra round trips for each retransmission
    * transport  - fixed backhaul/edge-core time
    """
    num = Numerology(mu)
    sym_ms = num.slot_ms / SYMBOLS_PER_SLOT
    tx_ms = symbols * sym_ms
    out = {
        "alignment": 0.5 * max(tx_ms, sym_ms),
        "transmission": tx_ms,
        "processing": processing_slots * num.slot_ms,
        "harq": retx * harq_rtt_slots * num.slot_ms,
        "transport": transport_ms,
    }
    out["total"] = sum(out.values())
    return out


def reliability_after_retx(bler: float, max_retx: int) -> float:
    """Probability a packet is delivered within 1 + max_retx attempts."""
    return 1.0 - bler ** (max_retx + 1)


def latency_samples_ms(mu: int, bler: float, n: int = 100_000, symbols: int = SYMBOLS_PER_SLOT,
                       max_retx: int = 3, processing_slots: float = 1.0,
                       harq_rtt_slots: float = 4.0, transport_ms: float = 0.5,
                       seed: int = 0) -> np.ndarray:
    """Monte-Carlo one-way latency; ``inf`` marks a packet lost after max_retx."""
    rng = np.random.default_rng(seed)
    num = Numerology(mu)
    sym_ms = num.slot_ms / SYMBOLS_PER_SLOT
    tx_ms = symbols * sym_ms
    align_span = max(tx_ms, sym_ms)
    align = rng.uniform(0.0, align_span, n)

    # number of failed attempts before the first success
    attempts = rng.random((n, max_retx + 1)) >= bler        # True = success
    first_ok = np.where(attempts.any(axis=1), attempts.argmax(axis=1), -1)
    retx = np.where(first_ok >= 0, first_ok, 0)
    total = (align + tx_ms + processing_slots * num.slot_ms
             + retx * harq_rtt_slots * num.slot_ms + transport_ms)
    return np.where(first_ok >= 0, total, np.inf)
