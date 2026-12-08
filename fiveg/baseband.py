"""Baseband chain – NR downlink transport channel processing (Advanced Lesson A02).

The 'production line' that transforms a block of user data bits into the
time-domain OFDM signal transmitted over the air, and back again.

References: 3GPP TS 38.211 (physical layer), TS 38.212 (multiplexing and coding),
            TS 38.214 §5.1.3 (TBS calculation).
"""
from __future__ import annotations

import math

import numpy as np

# Lifting size set Z ∈ {2,4,8,16,24,32,40,48,56,64,72,80,96,112,128,
#                        144,160,176,192,208,224,240,256,288,320,352,384}
# TS 38.212 Table 5.3.2-1
_Z_SET = [2, 4, 8, 16, 24, 32, 40, 48, 56, 64, 72, 80, 96, 112, 128,
          144, 160, 176, 192, 208, 224, 240, 256, 288, 320, 352, 384]

# CRC-24A polynomial (TS 38.212 §5.1): x^24+x^23+x^18+x^17+x^14+x^11+x^10+x^7+x^6+x^5+x^4+x^3+x+1
_CRC24A_POLY = 0x1864CFB  # 25-bit representation

# QAM constellation sizes
_QM_VALUES = {2: "QPSK", 4: "16QAM", 6: "64QAM", 8: "256QAM"}


# ---------------------------------------------------------------- CRC

def crc24a(data_bits: np.ndarray) -> np.ndarray:
    """Compute 24-bit CRC-24A over a binary array.

    Args:
        data_bits: 1-D array of 0/1 integers.

    Returns:
        24-element array of 0/1 CRC bits (MSB first).

    Reference: TS 38.212 §5.1
    """
    data_bits = np.asarray(data_bits, dtype=np.uint8).ravel()
    reg = 0
    for bit in data_bits:
        reg = ((reg << 1) | int(bit)) ^ (_CRC24A_POLY if reg & (1 << 23) else 0)
    # flush 24 zeros
    for _ in range(24):
        reg = (reg << 1) ^ (_CRC24A_POLY if reg & (1 << 23) else 0)
    reg &= (1 << 24) - 1
    return np.array([(reg >> (23 - i)) & 1 for i in range(24)], dtype=np.uint8)


# ---------------------------------------------------------------- LDPC base graph selection

def select_base_graph(tbs: int, code_rate: float) -> int:
    """Choose LDPC base graph (1 or 2) for the given TBS and code rate.

    BG1 handles large transport blocks or high code rates;
    BG2 handles small blocks or low rates.

    Rule (TS 38.212 §6.2.2):
        BG2 if tbs <= 292 OR (tbs <= 3824 AND code_rate <= 0.67) OR code_rate <= 0.25
        else BG1.

    Args:
        tbs: Transport block size in bits.
        code_rate: Target code rate (0 < R ≤ 1).

    Returns:
        1 or 2.
    """
    if tbs <= 292:
        return 2
    if tbs <= 3824 and code_rate <= 0.67:
        return 2
    if code_rate <= 0.25:
        return 2
    return 1


# ---------------------------------------------------------------- lifting size

def lifting_size(k_prime: int, bg: int = 1) -> int:
    """Smallest valid lifting size Z such that the LDPC information length fits.

    For BG1: systematic columns = 22, so we need 22*Z >= k_prime.
    For BG2: systematic columns = 10, so we need 10*Z >= k_prime.

    Args:
        k_prime: Number of information bits (after CB segmentation + filler).
        bg: Base graph index (1 or 2).

    Returns:
        Smallest Z from the standard set that satisfies the constraint.

    Reference: TS 38.212 §5.3.2
    """
    sys_cols = 22 if bg == 1 else 10
    for z in _Z_SET:
        if sys_cols * z >= k_prime:
            return z
    return _Z_SET[-1]  # maximum


# ---------------------------------------------------------------- code block segmentation

def segment_transport_block(tbs: int, bg: int) -> dict:
    """Compute code block segmentation parameters.

    Args:
        tbs: Transport block size in bits (before CRC).
        bg: LDPC base graph (1 or 2).

    Returns:
        dict with keys:
            C  (int): Number of code blocks.
            K  (int): Code block size in bits (including CB CRC and filler).
            Kcb (int): Maximum code block size (22*Zmax for BG1, 10*Zmax for BG2).
            filler_bits (int): Filler bits added to the last code block.

    Reference: TS 38.212 §5.2.2
    """
    sys_cols = 22 if bg == 1 else 10
    K_cb_max = sys_cols * _Z_SET[-1]  # 22*384=8448 for BG1; 10*384=3840 for BG2
    B = tbs + 24  # add TB CRC
    if B <= K_cb_max:
        C = 1
        Bd = B
    else:
        C = math.ceil(B / (K_cb_max - 24))
        Bd = B + 24 * C  # add per-CB CRC
    k_prime = math.ceil(Bd / C)
    Z = lifting_size(k_prime, bg)
    K = sys_cols * Z
    filler = K * C - Bd
    return {"C": C, "K": K, "Kcb": K_cb_max, "filler_bits": filler}


# ---------------------------------------------------------------- rate matching

def rate_match(n_re: int, layers: int, qm: int, target_rate: float) -> dict:
    """Compute rate matching parameters for one code block group.

    Args:
        n_re: Total resource elements available in the slot.
        layers: Number of spatial MIMO layers.
        qm: Bits per symbol (2/4/6/8).
        target_rate: Target code rate (0 < R ≤ 1).

    Returns:
        dict with:
            bits_per_slot (int): Total coded bits that can be sent.
            info_bits (int): Approximate useful bits (before LDPC overhead).
            actual_rate (float): Resulting code rate.
    """
    bits_per_slot = n_re * layers * qm
    info_bits = int(bits_per_slot * target_rate)
    actual_rate = info_bits / max(bits_per_slot, 1)
    return {"bits_per_slot": bits_per_slot,
            "info_bits": info_bits,
            "actual_rate": actual_rate}


# ---------------------------------------------------------------- QAM mapping

# Gray-coded QPSK/16QAM/64QAM/256QAM constellations (normalised)
def _qam_map(qm: int) -> np.ndarray:
    """Return the full normalised Gray-coded QAM constellation."""
    n = 1 << qm  # 4, 16, 64, 256
    # Build bit-to-symbol map via Gray code
    pts = np.arange(n, dtype=np.uint32)
    gray = pts ^ (pts >> 1)
    # I/Q from upper/lower halves of the Gray code
    half = qm // 2
    mask = (1 << half) - 1
    I = ((gray >> half) & mask).astype(float)
    Q = (gray & mask).astype(float)
    # Shift to centred odd integers
    I = 2 * I - (mask)
    Q = 2 * Q - (mask)
    # Normalise to unit average power
    syms = I + 1j * Q
    syms /= np.sqrt(np.mean(np.abs(syms) ** 2))
    return syms


def qam_symbols(bits: np.ndarray, qm: int) -> np.ndarray:
    """Map a bit sequence to QAM symbols using Gray coding.

    Args:
        bits: 1-D array of 0/1 integers; length must be a multiple of qm.
        qm: Bits per symbol (2=QPSK, 4=16QAM, 6=64QAM, 8=256QAM).

    Returns:
        Complex symbol array of length len(bits)//qm.

    Reference: TS 38.211 §7.3.1.2
    """
    bits = np.asarray(bits, dtype=np.uint8).ravel()
    if len(bits) % qm:
        raise ValueError(f"len(bits)={len(bits)} must be a multiple of qm={qm}")
    n_syms = len(bits) // qm
    table = _qam_map(qm)
    # Pack each group of qm bits into an integer index
    idx = np.packbits(
        np.reshape(bits, (n_syms, qm)), axis=1, bitorder="big"
    ).ravel()
    # packbits pads to full byte; mask to qm bits
    idx = idx >> (8 - qm) if qm <= 8 else idx
    idx = idx & ((1 << qm) - 1)
    return table[idx]


# ---------------------------------------------------------------- OFDM modulation

def ofdm_modulate(symbols: np.ndarray, n_fft: int, cp_len: int) -> np.ndarray:
    """OFDM modulate: IFFT + cyclic prefix insertion.

    Maps symbols onto the centre sub-carriers (DC excluded), applies IFFT, and
    prepends the cyclic prefix.  Produces one OFDM symbol in the time domain.

    Args:
        symbols: Array of complex frequency-domain symbols (length ≤ n_fft//2).
                 If len < n_fft, symbols are zero-padded (guard subcarriers).
        n_fft: IFFT size.
        cp_len: Cyclic prefix length in samples.

    Returns:
        Time-domain array of length n_fft + cp_len.

    Reference: TS 38.211 §5.3
    """
    symbols = np.asarray(symbols, dtype=complex)
    freq = np.zeros(n_fft, dtype=complex)
    n = min(len(symbols), n_fft // 2)
    # Place symbols symmetrically around DC (DC=0 excluded)
    freq[1:n + 1] = symbols[:n]
    time = np.fft.ifft(freq) * n_fft
    return np.concatenate([time[-cp_len:], time])


# ---------------------------------------------------------------- TBS approximation

def tbs_from_ninfo(n_info: float, code_rate: float, qm: int) -> int:
    """Approximate Transport Block Size from N_info.

    Implements the TS 38.214 §5.1.3.2 quantisation steps:
    1. If N_info <= 3824: round down to nearest value in Table 5.1.3.2-1.
    2. Otherwise: round to nearest (2^n * C) formula.

    Args:
        n_info: Raw information bits = S * R * Qm * v * N_PRB * 12.
        code_rate: Effective code rate.
        qm: Bits per symbol.

    Returns:
        Transport block size in bits (> 0).
    """
    n_info = max(n_info, 1.0)
    if n_info <= 3824:
        # Quantise to nearest value from a fixed table (simplified: round to multiple of 8)
        n_step = max(8, int(2 ** math.floor(math.log2(n_info) - 6)))
        return max(24, int(n_step * math.floor(n_info / n_step)))
    else:
        n = int(math.floor(math.log2(n_info - 24)) - 5)
        c = max(2 ** n, 1)
        return int(c * round((n_info - 24) / c) + 24)
