"""PUSCH – Physical Uplink Shared Channel (Advanced Lesson A06).

The PUSCH carries user data and UCI (uplink control information) from the UE
to the gNB. Key challenges: limited UE transmit power, multipath, and the need
to keep peak-to-average power ratio (PAPR) low to extend battery life.

References: 3GPP TS 38.211 §6.3.1 (PUSCH), TS 38.213 §7.1 (power control),
            TS 38.212 §6.3 (UCI on PUSCH).
"""
from __future__ import annotations

import math

import numpy as np

# Maximum UE transmit power (class 3, FR1)
P_MAX_DBM = 23.0


def is_dfts_ofdm_valid(m_sc: int) -> bool:
    """Check if a subcarrier count is valid for DFT-s-OFDM (transform precoding).

    DFT-s-OFDM requires M_sc = 2^α × 3^β × 5^γ, α,β,γ ≥ 0.
    This keeps the DFT size to an FFT-friendly product of small primes.

    Reference: TS 38.211 §6.3.1.4
    """
    if m_sc < 1:
        return False
    n = int(m_sc)
    for p in (2, 3, 5):
        while n % p == 0:
            n //= p
    return n == 1


def papr_db(waveform: str) -> float:
    """Typical peak-to-average power ratio for the given waveform.

    CP-OFDM has high PAPR (~11 dB) because many subcarriers can add
    constructively.  DFT-s-OFDM (single carrier) has lower PAPR (~7 dB)
    because the DFT spreads each symbol across the whole bandwidth.

    Args:
        waveform: 'cp_ofdm' or 'dfts_ofdm'.

    Returns:
        Typical PAPR in dB.
    """
    if waveform == "cp_ofdm":
        return 11.0
    if waveform == "dfts_ofdm":
        return 7.0
    raise ValueError(f"waveform must be 'cp_ofdm' or 'dfts_ofdm', got '{waveform}'")


def pusch_power_dbm(p0_dbm: float, path_loss_db: float, m_prb: int,
                    alpha: float = 1.0, delta_tf: float = 0.0) -> float:
    """PUSCH transmit power from the open-loop power control formula.

    P_PUSCH = min(P_max, P_0 + 10·log10(M_PUSCH) + α·PL + ΔTF)

    Args:
        p0_dbm: Cell-specific power offset P_0 (dBm, configured by RRC).
        path_loss_db: Downlink path loss estimate PL (dB).
        m_prb: Number of allocated PRBs.
        alpha: Fractional path-loss compensation factor (0–1; 1 = full).
        delta_tf: MCS-dependent power adjustment ΔTF (dB).

    Returns:
        Transmit power in dBm, clamped to P_max = 23 dBm.

    Reference: TS 38.213 §7.1 eq. (7.1.1-1)
    """
    bw_term = 10 * math.log10(max(m_prb, 1))
    p_tx = p0_dbm + bw_term + alpha * path_loss_db + delta_tf
    return min(P_MAX_DBM, p_tx)


def coverage_gain_db(m_prb_full: int, m_prb_narrow: int) -> float:
    """Coverage gain from concentrating power on fewer PRBs.

    By allocating fewer PRBs the UE can send at the same P_max while
    achieving higher spectral density, improving cell-edge coverage.

    Returns:
        Gain in dB: 10·log10(m_prb_full / m_prb_narrow).
    """
    if m_prb_narrow <= 0 or m_prb_full <= 0:
        raise ValueError("m_prb values must be positive")
    return 10 * math.log10(m_prb_full / m_prb_narrow)


def uci_overhead_re(harq_bits: int, csi_bits: int, n_re_pusch: int) -> int:
    """Resource elements allocated to UCI (HARQ-ACK + CSI) on PUSCH.

    UCI is rate-matched onto the PUSCH, stealing some data REs.
    Limited to 20 % of total PUSCH REs to protect throughput.

    Args:
        harq_bits: Number of HARQ-ACK bits (1-2 for HARQ, more for CA).
        csi_bits: CSI part 1 bits.
        n_re_pusch: Total PUSCH resource elements.

    Returns:
        REs allocated to UCI.

    Reference: TS 38.212 §6.3.2.4
    """
    total_uci_bits = harq_bits + csi_bits
    if total_uci_bits <= 0:
        return 0
    # Each RE carries 2 bits (QPSK); cap at 20 % of total
    re_needed = math.ceil(total_uci_bits / 2)
    return min(re_needed, int(0.20 * n_re_pusch))


def effective_code_rate(tbs: int, n_re: int, uci_re: int, qm: int) -> float:
    """Effective code rate after UCI overhead is removed.

    Args:
        tbs: Transport block size in bits.
        n_re: Total resource elements in the PUSCH allocation.
        uci_re: REs stolen for UCI.
        qm: Bits per symbol.

    Returns:
        Code rate ∈ (0, 1].
    """
    data_re = max(1, n_re - uci_re)
    return min(1.0, tbs / (data_re * qm))
