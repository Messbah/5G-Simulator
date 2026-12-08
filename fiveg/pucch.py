"""PUCCH – Physical Uplink Control Channel (Advanced Lesson A07).

The PUCCH carries uplink control information (UCI): HARQ-ACK, Scheduling
Request (SR), and CSI reports. It has five formats to match the UCI payload
size and coverage requirement.

References: 3GPP TS 38.211 §6.3.2 (PUCCH formats),
            TS 38.212 §6.3.1 (UCI encoding),
            TS 38.213 §9 (PUCCH procedures).
"""
from __future__ import annotations

import math

import numpy as np
from .link import bler as _bler

# Maximum UE transmit power (dBm)
_P_MAX = 23.0

# Multiplexing capacity: max UEs per PUCCH resource by format
_MUX = {0: 12, 1: 7, 2: 1, 3: 1, 4: 4}

# Max HARQ-ACK bits by format (approximate, single-PRB)
_MAX_ACK = {0: 2, 1: 2, 2: 11, 3: 1706, 4: 1706}


def select_format(uci_bits: int, n_symbols: int) -> int:
    """Select the most appropriate PUCCH format for the given UCI payload.

    Rules (TS 38.213 §9.2):
        Format 0: 1–2 bits, 1–2 symbols, sequence-based (no DM-RS).
        Format 1: 1–2 bits, 4–14 symbols (OCC spreading over long burst).
        Format 2: 3–11 bits, 1–2 symbols (small polar-coded payload, needs PRBs).
        Format 3: >2 bits, 4–14 symbols (DM-RS, no OCC).
        Format 4: >2 bits, 4–14 symbols, up to 4 UEs multiplexed (OCC).

    Args:
        uci_bits: Total UCI payload bits.
        n_symbols: Number of PUCCH symbols in the resource.

    Returns:
        Format index 0–4.
    """
    uci_bits = max(1, int(uci_bits))
    n_symbols = max(1, int(n_symbols))
    if uci_bits <= 2:
        if n_symbols <= 2:
            return 0  # short, sequence-based
        else:
            return 1  # long, OCC-spread
    else:
        if n_symbols <= 2:
            return 2  # short, polar-coded
        else:
            return 3  # long, DM-RS-based


def format0_sequences(n_cs: int) -> int:
    """Number of orthogonal cyclic-shift sequences for Format 0.

    For Format 0, 12 cyclic shifts (CS 0…11) are available. The number
    actually usable per UE depends on the CS spacing delta_shift = max(1, floor(12/n_cs)).

    When n_cs = 0 (no restriction), all 12 shifts are available.

    Args:
        n_cs: Number of cyclic shifts reserved (0 means unrestricted).

    Returns:
        Number of available orthogonal sequences.

    Reference: TS 38.211 §6.3.2.3
    """
    if n_cs == 0:
        return 12
    return 12 // max(1, n_cs)


def format2_prbs(uci_bits: int) -> int:
    """Number of PRBs needed for PUCCH Format 2.

    Format 2 uses polar coding and QPSK. Each PRB provides 22 coded bits
    (10 DM-RS + 2 reserved → 12 × 2 = 24 bits minus 2 for DM-RS pilot).
    Approximate: ceil(uci_bits / 22).

    Args:
        uci_bits: UCI payload bits.

    Returns:
        Number of PRBs (1–16).

    Reference: TS 38.211 §6.3.2.5
    """
    bits_per_prb = 22  # approximately: 24 data bits/PRB - coding overhead
    return max(1, math.ceil(uci_bits / bits_per_prb))


def multiplexing_capacity(fmt: int) -> int:
    """Maximum number of UEs that can share one PUCCH resource.

    Args:
        fmt: PUCCH format (0–4).

    Returns:
        Multiplexing capacity.

    Reference: TS 38.211 §6.3.2
    """
    if fmt not in _MUX:
        raise ValueError(f"fmt must be 0–4, got {fmt}")
    return _MUX[fmt]


def pucch_power_dbm(snr_target_db: float, path_loss_db: float,
                    n_prb: int = 1) -> float:
    """PUCCH transmit power from simplified closed-loop power control.

    P_PUCCH = min(P_max, P_0_PUCCH + PL + 10·log10(M_CRB))
    where P_0 is set to achieve snr_target at the gNB.

    Args:
        snr_target_db: Target received SNR at the gNB (dB).
        path_loss_db: Path loss in dB.
        n_prb: Number of PRBs (bandwidth scaling).

    Returns:
        Transmit power in dBm, clamped to 23 dBm.

    Reference: TS 38.213 §7.2
    """
    # Noise figure assumed 7 dB; thermal noise –174 + 10*log10(180e3) ~= –121.5 dBm/PRB
    noise_dbm = -121.5 + 10 * math.log10(max(n_prb, 1))
    p0 = snr_target_db + noise_dbm - path_loss_db
    return min(_P_MAX, p0 + 10 * math.log10(max(n_prb, 1)))


def harq_ack_capacity(fmt: int, n_symbols: int, n_prb: int) -> int:
    """Maximum HARQ-ACK bits that can be carried by one PUCCH resource.

    Format 0/1: 2 bits (1 or 2 component carriers).
    Format 2: approximately n_prb × 22 bits.
    Format 3/4: large payload – bounded by codebook size (simplified 1706).

    Reference: TS 38.212 §6.3.1
    """
    if fmt not in _MAX_ACK:
        raise ValueError(f"fmt must be 0–4, got {fmt}")
    if fmt == 2:
        return n_prb * 22
    return _MAX_ACK[fmt]


def detection_prob(snr_db: float, uci_bits: int, fmt: int) -> float:
    """Probability of correctly detecting the PUCCH at the given SNR.

    Uses the same BLER waterfall as for PDSCH but with the PUCCH code rate.

    Args:
        snr_db: Received SNR in dB.
        uci_bits: UCI payload bits.
        fmt: PUCCH format.

    Returns:
        Detection probability ∈ [0, 1].
    """
    # Bits available per format (approximate):
    bits_avail = {0: 24, 1: 168, 2: 44, 3: 1200, 4: 1200}
    b = bits_avail.get(fmt, 24)
    code_rate = max(0.05, min(uci_bits / b, 1.0))
    # Map to CQI-equivalent threshold
    cqi = max(1, min(int(code_rate * 15 + 0.5), 15))
    return float(1 - _bler(snr_db, cqi))
