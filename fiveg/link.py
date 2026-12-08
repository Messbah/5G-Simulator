"""Link adaptation: SINR -> CQI -> modulation/code rate -> BLER -> throughput.

CQI table is TS 38.214 Table 5.2.2.1-2 (up to 64QAM). The SINR thresholds are
the commonly used approximations for a 10% BLER target; they are teaching
values, not a calibrated link-level simulator.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .nr import RE_PER_PRB_SLOT, Numerology, n_prb


@dataclass(frozen=True)
class CqiEntry:
    cqi: int
    modulation: str
    qm: int                # bits per symbol
    code_rate_x1024: int
    efficiency: float      # bits per resource element
    sinr_threshold_db: float


CQI_TABLE: list[CqiEntry] = [
    CqiEntry(1, "QPSK", 2, 78, 0.1523, -6.7),
    CqiEntry(2, "QPSK", 2, 120, 0.2344, -4.7),
    CqiEntry(3, "QPSK", 2, 193, 0.3770, -2.3),
    CqiEntry(4, "QPSK", 2, 308, 0.6016, 0.2),
    CqiEntry(5, "QPSK", 2, 449, 0.8770, 2.4),
    CqiEntry(6, "QPSK", 2, 602, 1.1758, 4.3),
    CqiEntry(7, "16QAM", 4, 378, 1.4766, 5.9),
    CqiEntry(8, "16QAM", 4, 490, 1.9141, 8.1),
    CqiEntry(9, "16QAM", 4, 616, 2.4063, 10.3),
    CqiEntry(10, "64QAM", 6, 466, 2.7305, 11.7),
    CqiEntry(11, "64QAM", 6, 567, 3.3223, 14.1),
    CqiEntry(12, "64QAM", 6, 666, 3.9023, 16.3),
    CqiEntry(13, "64QAM", 6, 772, 4.5234, 18.7),
    CqiEntry(14, "64QAM", 6, 873, 5.1152, 21.0),
    CqiEntry(15, "64QAM", 6, 948, 5.5547, 22.7),
]

_THRESHOLDS = np.array([e.sinr_threshold_db for e in CQI_TABLE])
_EFFICIENCY = np.array([0.0] + [e.efficiency for e in CQI_TABLE])  # index = CQI
BLER_SLOPE = 1.5  # steepness of the BLER waterfall [1/dB]
OVERHEAD = 0.14   # control/reference-signal overhead (FR1 downlink)


def sinr_to_cqi(sinr_db):
    """Highest CQI whose SINR threshold is met (0 = out of range)."""
    s = np.asarray(sinr_db, dtype=float)
    return np.searchsorted(_THRESHOLDS, s, side="right").astype(int)


def cqi_entry(cqi: int) -> CqiEntry:
    if not 1 <= cqi <= 15:
        raise ValueError("cqi must be 1..15")
    return CQI_TABLE[cqi - 1]


def spectral_efficiency(cqi):
    """Bits per resource element for a CQI (0 -> 0)."""
    return _EFFICIENCY[np.asarray(cqi, dtype=int)]


def bler(sinr_db, cqi):
    """Block error rate of a CQI at a given SINR (logistic waterfall).

    By construction BLER == 10% when SINR equals the CQI threshold.
    """
    cqi = np.asarray(cqi, dtype=int)
    thr = np.where(cqi >= 1, _THRESHOLDS[np.clip(cqi - 1, 0, 14)], np.inf)
    x0 = thr - math.log(9.0) / BLER_SLOPE
    with np.errstate(over="ignore"):
        out = 1.0 / (1.0 + np.exp(BLER_SLOPE * (np.asarray(sinr_db, dtype=float) - x0)))
    return np.where(cqi >= 1, out, 1.0)


def shannon_efficiency(sinr_db):
    """Shannon limit log2(1 + SINR) in bit/s/Hz."""
    return np.log2(1.0 + 10.0 ** (np.asarray(sinr_db, dtype=float) / 10.0))


def rate_mbps(sinr_db, mu: int, bandwidth_mhz: int, prb_share: float = 1.0,
              layers: int = 1, with_bler: bool = False):
    """Achievable downlink rate [Mbit/s] using CQI-based link adaptation.

    ``prb_share`` is the fraction of the carrier's PRBs given to this user.
    With ``with_bler`` the rate is the goodput (1 - BLER) of the chosen CQI.
    """
    cqi = sinr_to_cqi(sinr_db)
    eff = spectral_efficiency(cqi)
    slots_per_s = 1000 * 2 ** mu
    res = n_prb(mu, bandwidth_mhz) * prb_share * RE_PER_PRB_SLOT * slots_per_s
    rate = eff * res * (1.0 - OVERHEAD) * layers / 1e6
    if with_bler:
        rate = rate * (1.0 - bler(sinr_db, cqi))
    return rate


def slot_bits(sinr_db, n_prbs: int, layers: int = 1):
    """Bits delivered in one slot using ``n_prbs`` PRBs."""
    eff = spectral_efficiency(sinr_to_cqi(sinr_db))
    return eff * n_prbs * RE_PER_PRB_SLOT * (1.0 - OVERHEAD) * layers


def slot_duration_s(mu: int) -> float:
    return Numerology(mu).slot_ms / 1000.0
