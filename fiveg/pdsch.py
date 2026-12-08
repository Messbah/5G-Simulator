"""PDSCH – Physical Downlink Shared Channel (Advanced Lesson A05).

The PDSCH carries user data (DL traffic) and some system information.
It uses the full flexibility of the NR resource grid: variable bandwidth,
modulation, code rate, and number of spatial layers.

References: 3GPP TS 38.214 §5.1 (PDSCH resource allocation and TBS),
            TS 38.211 §7.3 (PDSCH mapping).
"""
from __future__ import annotations

import math

import numpy as np

# MCS table 1 (64QAM max, TS 38.214 Table 5.1.3.1-1)
_MCS_TABLE_1 = [
    # (Qm, target_rate×1024, spectral_efficiency)
    (2,  120, 0.2344), (2,  157, 0.3066), (2,  193, 0.3770), (2,  251, 0.4902),
    (2,  308, 0.6016), (2,  379, 0.7402), (2,  449, 0.8770), (2,  526, 1.0273),
    (2,  602, 1.1758), (2,  679, 1.3262), (4,  340, 1.3281), (4,  378, 1.4766),
    (4,  434, 1.6953), (4,  490, 1.9141), (4,  553, 2.1602), (4,  616, 2.4063),
    (4,  658, 2.5703), (6,  438, 2.5664), (6,  466, 2.7305), (6,  517, 3.0293),
    (6,  567, 3.3223), (6,  616, 3.6094), (6,  666, 3.9023), (6,  719, 4.2129),
    (6,  772, 4.5234), (6,  822, 4.8164), (6,  873, 5.1152), (6,  948, 5.5547),
]
# MCS table 2 (256QAM max, TS 38.214 Table 5.1.3.1-2)
_MCS_TABLE_2 = _MCS_TABLE_1[:20] + [
    (8,  516, 4.0313), (8,  567, 4.4297), (8,  616, 4.8125), (8,  666, 5.2031),
    (8,  719, 5.6172), (8,  772, 6.0313), (8,  822, 6.4219), (8,  873, 6.8281),
    (8,  946, 7.4063), (8,  948, 7.4063),
]

_TABLES = {1: _MCS_TABLE_1, 2: _MCS_TABLE_2}

# DM-RS overhead per PRB per slot (type 1 mapping A, single-symbol): 6 out of 168 REs
_DMRS_RE = {(1, "A"): 6, (1, "B"): 6, (2, "A"): 4, (2, "B"): 4}


def mcs_table(mcs_index: int, table: int = 1) -> dict:
    """Return MCS parameters for the given index and table.

    Args:
        mcs_index: MCS index 0–27.
        table: 1 (64QAM) or 2 (256QAM).

    Returns:
        dict with qm (int), target_rate (float), efficiency (float, bits/RE).

    Reference: TS 38.214 Table 5.1.3.1-1 / -2
    """
    if table not in _TABLES:
        raise ValueError(f"table must be 1 or 2, got {table}")
    t = _TABLES[table]
    if not (0 <= mcs_index < len(t)):
        raise ValueError(f"mcs_index must be 0..{len(t) - 1}, got {mcs_index}")
    qm, r1024, eff = t[mcs_index]
    return {"qm": qm, "target_rate": r1024 / 1024, "efficiency": eff}


def n_re_per_prb(dmrs_type: int = 1, mapping: str = "A", n_oh: int = 0) -> int:
    """Resource elements per PRB per slot available for data.

    Total REs per PRB per slot = 12 × 14 = 168.
    Subtract DM-RS REs and overhead N_oh (PDCCH / CSI-RS, configured by RRC).

    Args:
        dmrs_type: DM-RS type (1 or 2).
        mapping: Mapping type ('A' or 'B').
        n_oh: Overhead REs (0, 6, 12, or 18).

    Returns:
        Data REs per PRB per slot.

    Reference: TS 38.214 §5.1.3.2
    """
    key = (dmrs_type, mapping)
    dmrs = _DMRS_RE.get(key, 6)
    return max(0, 168 - dmrs - n_oh)


def tbs_approximate(mcs: int, n_prb: int, n_layers: int = 1, table: int = 1,
                    dmrs_type: int = 1) -> int:
    """Approximate Transport Block Size in bits.

    Implements the TS 38.214 §5.1.3.2 formula:
        N_info = N_RE × R × Qm × ν
    where N_RE = N_PRB × n_re_per_prb.

    Args:
        mcs: MCS index.
        n_prb: Number of allocated PRBs.
        n_layers: Number of spatial layers.
        table: MCS table (1 or 2).
        dmrs_type: DM-RS type (1 or 2) for overhead calculation.

    Returns:
        Transport block size in bits.
    """
    m = mcs_table(mcs, table)
    n_re = n_prb * n_re_per_prb(dmrs_type, "A")
    n_info = n_re * m["target_rate"] * m["qm"] * n_layers
    if n_info <= 0:
        return 24
    # Quantise per TS 38.214 §5.1.3.2
    if n_info <= 3824:
        step = max(8, int(2 ** math.floor(math.log2(n_info) - 6)))
        return max(24, step * math.floor(n_info / step))
    else:
        n_exp = int(math.floor(math.log2(n_info - 24)) - 5)
        c = max(1, 2 ** n_exp)
        return int(c * round((n_info - 24) / c) + 24)


def riv(start_prb: int, length_prb: int, n_bwp: int) -> int:
    """Resource Indicator Value for type 1 resource allocation.

    Args:
        start_prb: First PRB of the allocation.
        length_prb: Number of contiguous PRBs.
        n_bwp: BWP size in PRBs.

    Returns:
        RIV value (TS 38.214 §5.1.2.2.2).
    """
    if length_prb <= n_bwp // 2 + 1:
        return n_bwp * (length_prb - 1) + start_prb
    else:
        return n_bwp * (n_bwp - length_prb + 1) + (n_bwp - 1 - start_prb)


def riv_decode(riv_val: int, n_bwp: int) -> tuple:
    """Decode a Resource Indicator Value into (start_prb, length_prb).

    Reference: TS 38.214 §5.1.2.2.2
    """
    l_candidate = riv_val // n_bwp + 1
    s_candidate = riv_val % n_bwp
    if l_candidate <= n_bwp // 2 + 1 and riv(s_candidate, l_candidate, n_bwp) == riv_val:
        return s_candidate, l_candidate
    l_alt = n_bwp - (riv_val // n_bwp) + 1
    s_alt = n_bwp - 1 - (riv_val % n_bwp)
    return s_alt, l_alt


def throughput_mbps(mcs: int, n_prb: int, n_layers: int,
                    slot_ms: float, harq_efficiency: float = 1.0) -> float:
    """PDSCH throughput in Mbit/s.

    Args:
        mcs: MCS index.
        n_prb: Allocated PRBs.
        n_layers: Spatial layers.
        slot_ms: Slot duration in ms (0.5 for μ=1, 1.0 for μ=0, etc.).
        harq_efficiency: Fraction accounting for retransmissions (≤ 1).

    Returns:
        Throughput in Mbit/s.
    """
    tbs = tbs_approximate(mcs, n_prb, n_layers)
    return tbs * harq_efficiency / slot_ms / 1e3
