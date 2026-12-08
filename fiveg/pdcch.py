"""PDCCH – Physical Downlink Control Channel (Advanced Lesson A04).

The PDCCH carries scheduling decisions (Downlink Control Information, DCI)
from the base station to the UE. The UE must 'blind decode' every potential
DCI location because it does not know in advance which one is addressed to it.

References: 3GPP TS 38.211 §7.3.2 (CORESET), TS 38.212 §7.3.1 (DCI),
            TS 38.213 §10 (search spaces and blind decoding).
"""
from __future__ import annotations

import math

import numpy as np
from .link import bler as _bler

# CCE = Control Channel Element; each CCE = 6 REGs; each REG = 1 RB × 1 symbol
_REGS_PER_CCE = 6
_RES_PER_REG = 12  # 12 subcarriers per RB (minus DM-RS leaves ~9, but TS counts 12 for CCE count)

# DCI format approximate payload sizes (TS 38.212 §7.3.1)
_DCI_BITS = {"0_0": 28, "1_0": 28, "1_1": 40, "2_0": 16, "2_1": 16, "2_2": 16, "2_3": 16}

# Max candidates per aggregation level in USS and CSS (TS 38.213 Table 10.1-2)
_MAX_CANDIDATES = {1: 6, 2: 6, 4: 2, 8: 2, 16: 1}


def cce_count(n_rb_coreset: int, n_symb_coreset: int) -> int:
    """Number of CCEs in a CORESET.

    CCEs = floor(N_RB_CORESET × N_symb_CORESET / 6)

    Args:
        n_rb_coreset: Number of resource blocks in the CORESET (1–96).
        n_symb_coreset: Number of symbols in the CORESET (1–3).

    Returns:
        Number of CCEs available for PDCCH candidates.

    Reference: TS 38.211 §7.3.2.2
    """
    n_regs = n_rb_coreset * n_symb_coreset
    return max(1, n_regs // _REGS_PER_CCE)


def candidates(agg_level: int, n_cce: int) -> int:
    """Maximum number of PDCCH candidates at a given aggregation level.

    Limited by both the CORESET size and the TS 38.213 candidate count table.

    Args:
        agg_level: Aggregation level (1, 2, 4, 8, or 16).
        n_cce: Total CCEs in the CORESET.

    Returns:
        Maximum candidates that can fit.
    """
    if agg_level not in _MAX_CANDIDATES:
        raise ValueError(f"agg_level must be one of {list(_MAX_CANDIDATES)}")
    max_by_spec = _MAX_CANDIDATES[agg_level]
    max_by_size = n_cce // agg_level
    return min(max_by_spec, max_by_size)


def total_blind_decodes(coreset_rb: int, coreset_sym: int) -> int:
    """Total blind decodes a UE must perform across all aggregation levels.

    Summed over AL ∈ {1,2,4,8,16} for a common search space + USS.

    Reference: TS 38.213 §10.1
    """
    n_cce = cce_count(coreset_rb, coreset_sym)
    return sum(candidates(al, n_cce) for al in (1, 2, 4, 8, 16))


def dci_payload_bits(format_id: str) -> int:
    """Approximate DCI payload size in bits for a given format.

    Reference: TS 38.212 §7.3.1
    """
    if format_id not in _DCI_BITS:
        raise ValueError(f"Unknown DCI format '{format_id}'. Known: {list(_DCI_BITS)}")
    return _DCI_BITS[format_id]


def polar_encoded_length(k_info: int) -> int:
    """Length of the polar-coded DCI codeword.

    E = smallest power of 2 ≥ (k_info + 24), capped at 512.
    (CRC-24 is attached before polar encoding.)

    Args:
        k_info: Number of information bits (DCI payload).

    Returns:
        Polar codeword length in bits.

    Reference: TS 38.212 §7.3.3
    """
    n_total = k_info + 24  # add CRC-24
    # Find smallest power of 2 >= n_total
    n = 1
    while n < n_total:
        n <<= 1
    return min(n, 512)


def decode_success_prob(snr_db: float, agg_level: int,
                        dci_bits: int = 28) -> float:
    """Probability of successfully decoding a DCI at the given SNR.

    Uses the same BLER waterfall model as the PDSCH (Lessons 7/14) adapted to
    PDCCH: each CCE contributes 6 REGs × 12 subcarriers × 2 bits (QPSK).
    The effective code rate is dci_bits / (agg_level × 72 bits/CCE × 2).

    Args:
        snr_db: Received SNR in dB.
        agg_level: Aggregation level (1, 2, 4, 8, or 16).
        dci_bits: DCI payload size in bits.

    Returns:
        Decoding success probability ∈ [0, 1].
    """
    # Bits available: each CCE has 6 REGs × 9 data subcarriers (DM-RS excluded) × 2 bits/QPSK
    bits_available = agg_level * 6 * 9 * 2
    code_rate = max(dci_bits / bits_available, 0.05)
    # Map code rate to approximate required SINR via Shannon (QPSK: 2 bits/sym)
    sinr_needed = 10 * math.log10(max(2 ** (code_rate * 2) - 1, 1e-6)) - 2
    cqi = max(1, min(int(sinr_needed) + 8, 15))
    return float(1 - _bler(snr_db, cqi))


def blind_decode_false_alarm(n_candidates: int, crc_bits: int = 24) -> float:
    """Probability of at least one false alarm across all blind decode attempts.

    P_FA = 1 - (1 - 2^-crc_bits)^n_candidates

    Reference: TS 38.213 §10.1 (CRC false alarm analysis)
    """
    p_single = 2 ** (-crc_bits)
    return 1 - (1 - p_single) ** n_candidates
