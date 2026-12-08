"""Reference signals – NR pilot sequences for channel estimation (Advanced Lesson A03).

Reference signals are known sequences embedded in the resource grid.
Receivers use them to measure the channel (DM-RS), track phase noise (PT-RS),
estimate channel state (CSI-RS), sound the uplink (SRS), and synchronise (SSB).

References: 3GPP TS 38.211 §7.4 (DL reference signals), §6.4 (UL reference signals).
"""
from __future__ import annotations

import math

import numpy as np

# ---------------------------------------------------------------- PSS (TS 38.211 §7.4.2.2)
# PSS is an m-sequence of length 127 mapped to BPSK.
# Three roots for N_ID_2 ∈ {0,1,2}: defined in TS 38.211 Table 7.4.2.2-1

_PSS_SEEDS = {0: 0x7F, 1: 0x3E, 2: 0x5F}  # simplified initial states


def _mseq127(init: int) -> np.ndarray:
    """Generate a 127-bit maximal-length sequence (degree-7 poly x^7+x^4+1)."""
    reg = int(init) & 0x7F
    if reg == 0:
        reg = 1
    out = np.empty(127, dtype=np.uint8)
    for i in range(127):
        bit = ((reg >> 6) ^ (reg >> 3)) & 1
        out[i] = (reg >> 6) & 1
        reg = ((reg << 1) | bit) & 0x7F
    return out


def pss_sequence(n_id_2: int) -> np.ndarray:
    """Generate the PSS sequence for a given N_ID_2 ∈ {0,1,2}.

    Returns a 127-element complex BPSK array (±1 mapped from the m-sequence).

    Reference: TS 38.211 §7.4.2.2
    """
    if n_id_2 not in (0, 1, 2):
        raise ValueError(f"n_id_2 must be 0, 1 or 2, got {n_id_2}")
    # The 3GPP PSS uses a specific m-sequence with start index d_PSS(n_id_2)
    # Simplified: shift the base m-sequence by n_id_2 * 43 (approximate)
    base = _mseq127(_PSS_SEEDS[n_id_2])
    return (1.0 - 2.0 * base.astype(float)).astype(complex)


def sss_sequence(n_id_1: int, n_id_2: int) -> np.ndarray:
    """Generate the SSS sequence for a given (N_ID_1, N_ID_2).

    Returns a 127-element complex BPSK array.

    Reference: TS 38.211 §7.4.2.3 – Gold sequence of length 127.
    """
    if not (0 <= n_id_1 <= 335):
        raise ValueError(f"n_id_1 must be in [0,335], got {n_id_1}")
    if n_id_2 not in (0, 1, 2):
        raise ValueError(f"n_id_2 must be 0,1,2, got {n_id_2}")
    m0 = 15 * (n_id_1 // 112) + 5 * n_id_2
    m1 = n_id_1 % 112
    s0 = _mseq127(1)
    s1 = _mseq127(1)
    xs = np.roll(s0, -int(m0 % 127))
    ys = np.roll(s1, -int(m1 % 127))
    return (1.0 - 2.0 * ((xs + ys) % 2).astype(float)).astype(complex)


def cell_id(n_id_1: int, n_id_2: int) -> int:
    """Physical cell identity: N_cell_ID = 3 * N_ID_1 + N_ID_2.

    Range: 0 … 1007.  Reference: TS 38.211 §7.4.2.1
    """
    return 3 * n_id_1 + n_id_2


# ---------------------------------------------------------------- DM-RS positions (TS 38.211 §7.4.1.1)

_DMRS_TYPE_A = {7: [2], 8: [2], 9: [2], 10: [2], 11: [2], 12: [2], 13: [2], 14: [2]}
_DMRS_TYPE_B = {7: [0, 4], 8: [0, 4], 9: [0, 4], 10: [0, 4],
                11: [0, 4], 12: [0, 4], 13: [0, 4], 14: [0, 4]}


def dmrs_positions(mapping_type: str, num_symbols: int) -> list:
    """Return the OFDM symbol indices carrying DM-RS for a PDSCH allocation.

    Mapping type A: DM-RS starts at symbol 2 or 3 within the slot.
    Mapping type B: DM-RS starts at the first allocated symbol.

    Single-symbol DM-RS positions only (additional DM-RS excluded for clarity).

    Args:
        mapping_type: 'A' or 'B'.
        num_symbols: Number of PDSCH symbols in the allocation (7–14).

    Returns:
        List of symbol indices (0-based within the allocated region).

    Reference: TS 38.211 Table 7.4.1.1.2-3 / -4
    """
    if mapping_type not in ("A", "B"):
        raise ValueError("mapping_type must be 'A' or 'B'")
    if not (1 <= num_symbols <= 14):
        raise ValueError(f"num_symbols must be 1..14, got {num_symbols}")
    if mapping_type == "A":
        return list(_DMRS_TYPE_A.get(num_symbols, [2]))
    else:
        return list(_DMRS_TYPE_B.get(num_symbols, [0]))


# ---------------------------------------------------------------- CSI-RS (TS 38.211 §7.4.1.5)

def csi_rs_re_count(density: int, n_prb: int) -> int:
    """Resource elements per port per slot for a CSI-RS configuration.

    Density 1: one RE per PRB per slot.
    Density 3: three REs per PRB per slot.

    Args:
        density: CSI-RS density (1 or 3).
        n_prb: Number of PRBs in the allocation.

    Returns:
        Total RE count for the given density and bandwidth.

    Reference: TS 38.211 §7.4.1.5.3
    """
    if density not in (1, 3):
        raise ValueError("density must be 1 or 3")
    return density * n_prb


# ---------------------------------------------------------------- SRS sequence (TS 38.211 §6.4.1.4)

def srs_sequence(u: int, v: int, n_cs: int, length: int = 36) -> np.ndarray:
    """Generate an SRS base sequence using a low-PAPR Zadoff-Chu root.

    Args:
        u: Sequence group (0–29).
        v: Sequence number within the group (0 or 1).
        n_cs: Cyclic shift index (0–11).
        length: Sequence length in sub-carriers (must be ≥ 6, multiple of 4).

    Returns:
        Complex array of the given length with magnitude 1.

    Reference: TS 38.211 §6.4.1.4.2
    """
    if length < 6:
        raise ValueError("length must be >= 6")
    n = np.arange(length, dtype=float)
    # Simplified ZC-based generation (exact initialisation is table-driven in the spec)
    u_eff = (u + v + 1) % length + 1
    if math.gcd(u_eff, length) != 1:
        u_eff = u_eff % (length - 1) + 1
    phase = -1j * math.pi * u_eff * n * (n + 1) / length
    seq = np.exp(phase)
    cs = 2 * math.pi * n_cs / 12
    return seq * np.exp(1j * cs * n)


# ---------------------------------------------------------------- PT-RS threshold (TS 38.214 §5.1.6.3)

def ptrs_threshold(qm: int, scheduled_bw_prb: int) -> dict:
    """Determine whether PT-RS should be used and its density parameters.

    PT-RS compensates for phase noise at high carrier frequencies (FR2).
    It is used when the modulation order and scheduled bandwidth cross the
    thresholds defined in the RRC configuration.

    Simplified rules (Table 5.1.6.3-1):
        PT-RS used if qm >= 4 AND scheduled_bw_prb >= 25.

    Args:
        qm: Modulation order (bits/symbol): 2, 4, 6, or 8.
        scheduled_bw_prb: Number of scheduled PRBs.

    Returns:
        dict with:
            use_ptrs (bool): Whether PT-RS is active.
            K_ptrs (int): PT-RS time density (every K_ptrs OFDM symbols).
            L_ptrs (int): PT-RS frequency density (1 RE per L_ptrs PRBs).

    Reference: TS 38.214 Table 5.1.6.3-1
    """
    use = qm >= 4 and scheduled_bw_prb >= 25
    if not use:
        return {"use_ptrs": False, "K_ptrs": 0, "L_ptrs": 0}
    # Time density: 1 (every symbol) for high modulation
    k_ptrs = 1 if qm >= 6 else 2
    # Frequency density: 2 or 4 PRBs
    l_ptrs = 2 if scheduled_bw_prb >= 50 else 4
    return {"use_ptrs": True, "K_ptrs": k_ptrs, "L_ptrs": l_ptrs}
