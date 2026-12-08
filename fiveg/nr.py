"""5G NR basics: numerology, frame structure, resource grid and peak rates.

Reference: 3GPP TS 38.211 (frame structure), 38.101-1/-2 (PRB tables),
38.306 (peak data-rate formula).
"""
from __future__ import annotations

from dataclasses import dataclass

C = 299_792_458.0          # speed of light [m/s]
SYMBOLS_PER_SLOT = 14      # normal cyclic prefix
SC_PER_PRB = 12            # subcarriers per physical resource block
RE_PER_PRB_SLOT = SC_PER_PRB * SYMBOLS_PER_SLOT  # 168 resource elements


@dataclass(frozen=True)
class Numerology:
    """NR numerology index mu (0..3): SCS = 15 * 2^mu kHz."""

    mu: int

    def __post_init__(self) -> None:
        if self.mu not in (0, 1, 2, 3):
            raise ValueError("mu must be 0, 1, 2 or 3 for data channels")

    @property
    def scs_khz(self) -> int:
        return 15 * 2 ** self.mu

    @property
    def slots_per_subframe(self) -> int:
        return 2 ** self.mu

    @property
    def slots_per_frame(self) -> int:
        return 10 * 2 ** self.mu

    @property
    def slot_ms(self) -> float:
        return 1.0 / 2 ** self.mu

    @property
    def symbol_us(self) -> float:
        """Average OFDM symbol duration including cyclic prefix."""
        return self.slot_ms * 1000.0 / SYMBOLS_PER_SLOT

    @property
    def prb_bandwidth_khz(self) -> int:
        return self.scs_khz * SC_PER_PRB


# Max transmission bandwidth configuration N_RB (TS 38.101-1 Table 5.3.2-1 for
# FR1 and TS 38.101-2 Table 5.3.2-1 for FR2). Key: (mu, channel BW in MHz).
_N_PRB = {
    # FR1, 15 kHz
    (0, 5): 25, (0, 10): 52, (0, 15): 79, (0, 20): 106, (0, 25): 133,
    (0, 30): 160, (0, 40): 216, (0, 50): 270,
    # FR1, 30 kHz
    (1, 5): 11, (1, 10): 24, (1, 15): 38, (1, 20): 51, (1, 25): 65,
    (1, 30): 78, (1, 40): 106, (1, 50): 133, (1, 60): 162, (1, 70): 189,
    (1, 80): 217, (1, 90): 245, (1, 100): 273,
    # FR1, 60 kHz
    (2, 10): 11, (2, 15): 18, (2, 20): 24, (2, 25): 31, (2, 30): 38,
    (2, 40): 51, (2, 50): 65, (2, 60): 79, (2, 70): 93, (2, 80): 107,
    (2, 90): 121, (2, 100): 135,
    # FR2, 60 kHz
    (2, 50): 65,
    # FR2, 120 kHz
    (3, 50): 32, (3, 100): 66, (3, 200): 132, (3, 400): 264,
}


def n_prb(mu: int, bandwidth_mhz: int) -> int:
    """Number of PRBs for a channel bandwidth and numerology."""
    try:
        return _N_PRB[(mu, bandwidth_mhz)]
    except KeyError:
        raise ValueError(
            f"No standard PRB count for mu={mu}, bandwidth={bandwidth_mhz} MHz"
        ) from None


def supported_bandwidths(mu: int) -> list[int]:
    return sorted(bw for (m, bw) in _N_PRB if m == mu)


def frequency_range(carrier_ghz: float) -> str:
    """FR1 is 410 MHz - 7.125 GHz, FR2 is 24.25 - 52.6 GHz."""
    return "FR1" if carrier_ghz < 7.125 else "FR2"


def wavelength_m(carrier_ghz: float) -> float:
    return C / (carrier_ghz * 1e9)


def peak_rate_mbps(
    mu: int,
    bandwidth_mhz: int,
    layers: int = 1,
    qm: int = 8,
    code_rate: float = 948 / 1024,
    fr: str = "FR1",
    downlink: bool = True,
) -> float:
    """Theoretical peak data rate per TS 38.306 section 4.1.2.

    rate = layers * Qm * Rmax * (N_PRB * 12 / T_s) * (1 - overhead)
    where T_s = 1ms / (14 * 2^mu) is the average OFDM symbol duration.
    """
    overhead = {("FR1", True): 0.14, ("FR1", False): 0.08,
                ("FR2", True): 0.18, ("FR2", False): 0.10}[(fr, downlink)]
    ts = 1e-3 / (SYMBOLS_PER_SLOT * 2 ** mu)
    rate = layers * qm * code_rate * (n_prb(mu, bandwidth_mhz) * SC_PER_PRB / ts)
    return rate * (1.0 - overhead) / 1e6


def resource_elements_per_second(mu: int, bandwidth_mhz: int) -> float:
    """Raw resource elements per second (before overhead)."""
    slots_per_s = 1000 * 2 ** mu
    return n_prb(mu, bandwidth_mhz) * RE_PER_PRB_SLOT * slots_per_s
