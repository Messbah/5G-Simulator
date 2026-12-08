"""MAC schedulers: round robin, max C/I, proportional fair."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .channel import rayleigh_power
from .link import slot_bits, slot_duration_s
from .nr import n_prb

POLICIES = ("round_robin", "max_ci", "proportional_fair")


@dataclass
class SchedulerResult:
    policy: str
    throughput_mbps: np.ndarray   # per UE
    slot_share: np.ndarray        # fraction of slots each UE was served
    fairness: float               # Jain's index (1.0 = perfectly fair)

    @property
    def total_mbps(self) -> float:
        return float(self.throughput_mbps.sum())


def jain_fairness(x) -> float:
    x = np.asarray(x, dtype=float)
    if x.sum() == 0:
        return 1.0
    return float(x.sum() ** 2 / (len(x) * np.sum(x ** 2)))


def simulate(policy: str, mean_sinr_db, n_slots: int = 5000, mu: int = 1,
             bandwidth_mhz: int = 100, tc_slots: float = 100.0, seed: int = 0
             ) -> SchedulerResult:
    """Time-domain scheduling of one UE per slot over a fading channel.

    Each UE has a mean SINR (path loss/position) plus independent Rayleigh
    fading per slot. The scheduler sees the instantaneous achievable bits and
    picks one UE to receive the whole carrier in that slot.
    """
    if policy not in POLICIES:
        raise ValueError(f"policy must be one of {POLICIES}")
    mean = np.asarray(mean_sinr_db, dtype=float)
    n_ues = len(mean)
    rng = np.random.default_rng(seed)
    fade = np.stack([rayleigh_power(n_slots, rng) for _ in range(n_ues)], axis=1)
    inst_sinr = mean[None, :] + 10 * np.log10(np.maximum(fade, 1e-9))
    bits = slot_bits(inst_sinr, n_prb(mu, bandwidth_mhz))        # (slots, ues)

    served_bits = np.zeros(n_ues)
    served_slots = np.zeros(n_ues)
    avg = np.full(n_ues, 1.0)  # PF running average rate (bits/slot)
    for t in range(n_slots):
        if policy == "round_robin":
            ue = t % n_ues
        elif policy == "max_ci":
            ue = int(np.argmax(bits[t]))
        else:
            ue = int(np.argmax(bits[t] / avg))
        got = np.zeros(n_ues)
        got[ue] = bits[t, ue]
        avg = (1 - 1 / tc_slots) * avg + (1 / tc_slots) * got
        served_bits[ue] += bits[t, ue]
        served_slots[ue] += 1

    seconds = n_slots * slot_duration_s(mu)
    thr = served_bits / seconds / 1e6
    return SchedulerResult(policy, thr, served_slots / n_slots, jain_fairness(thr))
