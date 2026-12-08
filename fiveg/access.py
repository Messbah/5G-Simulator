"""Initial access: how a phone finds a cell and gets connected.

1. **Beam sweep (SSB).** The base station sends Synchronisation Signal Blocks
   (SSB) one beam at a time, sweeping its sector. The phone measures each beam
   and remembers the strongest one. Up to 8 beams below 6 GHz, 64 in mmWave
   (TS 38.213 section 4.1). A burst repeats every 20 ms by default.
2. **Random access (RACH).** The phone sends a *preamble* (one of 64 codes)
   at the next random-access occasion, in the direction of its best beam. If
   two phones pick the same preamble at the same occasion they collide; if
   the base station does not hear the preamble the phone sends it again a bit
   louder (*power ramping*) after a random back-off.
3. After a successful preamble, three more messages (response, connection
   request, contention resolution) finish the 4-step procedure and the phone
   is CONNECTED.

The numbers are a teaching model, not a calibrated one.
"""
from __future__ import annotations

import math

import numpy as np

from .mimo import array_gain

SSB_PERIOD_MS = 20.0
SSB_SYMBOLS = 4                 # one SSB occupies 4 OFDM symbols
SSB_PER_SLOT = 2
RACH_PERIOD_MS = 10.0           # one random-access occasion every 10 ms
N_PREAMBLES = 64
STATES = ("IDLE", "INACTIVE", "CONNECTED")


# ---------------------------------------------------------------- beam sweep
def beam_directions(n_beams: int, sector_deg: float = 120.0) -> np.ndarray:
    """Beam pointing angles, evenly covering the sector."""
    if n_beams < 1:
        raise ValueError("need at least one beam")
    step = sector_deg / n_beams
    return -sector_deg / 2 + step / 2 + step * np.arange(n_beams)


def ssb_gains_db(ue_angle_deg: float, n_beams: int, n_elements: int | None = None,
                 sector_deg: float = 120.0) -> np.ndarray:
    """Gain (dBi) the phone sees from each SSB beam. By default the array is
    just big enough that neighbouring beams cross near their -3 dB points."""
    n = n_elements or max(n_beams, 1)
    return np.array([10 * math.log10(max(float(array_gain(n, ue_angle_deg, s)), 1e-6))
                     for s in beam_directions(n_beams, sector_deg)])


def best_beam(ue_angle_deg: float, n_beams: int, n_elements: int | None = None,
              sector_deg: float = 120.0) -> int:
    return int(np.argmax(ssb_gains_db(ue_angle_deg, n_beams, n_elements, sector_deg)))


def sweep_duration_ms(n_beams: int, mu: int) -> float:
    """Time to send one SSB in every beam (two SSBs per slot)."""
    return math.ceil(n_beams / SSB_PER_SLOT) * (1.0 / 2 ** mu)


def mean_sync_wait_ms(period_ms: float = SSB_PERIOD_MS) -> float:
    """A phone that switches on at a random moment waits half a period on average."""
    return period_ms / 2


# --------------------------------------------------------------- random access
def unique_preamble_prob(n_ues: int, n_preambles: int = N_PREAMBLES) -> float:
    """Chance that nobody else among ``n_ues`` picks my preamble."""
    if n_ues < 1 or n_preambles < 1:
        raise ValueError("need at least one phone and one preamble")
    return (1 - 1 / n_preambles) ** (n_ues - 1)


def expected_collisions(n_ues: int, n_preambles: int = N_PREAMBLES) -> float:
    """Expected share of phones whose preamble collides."""
    return 1 - unique_preamble_prob(n_ues, n_preambles)


def detect_prob(margin_db: float) -> float:
    """Chance the base station hears a preamble that is ``margin_db`` above
    what it needs (logistic curve, 50% at 0 dB)."""
    return 1 / (1 + math.exp(-1.2 * margin_db))


def simulate_rach(n_ues: int, n_preambles: int = N_PREAMBLES, start_margin_db: float = -2.0,
                  ramp_db: float = 2.0, max_attempts: int = 10, backoff_max: int = 3,
                  runs: int = 200, seed: int = 0) -> dict:
    """All ``n_ues`` phones try to connect at the same moment (e.g. after a
    power cut or at a stadium). Returns success rate, the share of failed
    attempts caused by collisions, average attempts and average delay."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")
    rng = np.random.default_rng(seed)
    delays, attempts_used, ok_total = [], [], 0
    collisions = misses = 0
    for _ in range(runs):
        attempt = np.ones(n_ues, dtype=int)
        next_occ = np.zeros(n_ues, dtype=int)
        state = np.zeros(n_ues, dtype=int)            # 0 trying, 1 done, -1 failed
        occ = 0
        while (state == 0).any():
            active = np.where((state == 0) & (next_occ <= occ))[0]
            if active.size:
                pre = rng.integers(0, n_preambles, active.size)
                counts = np.bincount(pre, minlength=n_preambles)
                unique = counts[pre] == 1
                margin = start_margin_db + ramp_db * (attempt[active] - 1)
                heard = rng.random(active.size) < 1 / (1 + np.exp(-1.2 * margin))
                success = unique & heard
                collisions += int((~unique).sum())
                misses += int((unique & ~heard).sum())
                for i in active[success]:
                    state[i] = 1
                    delays.append(occ * RACH_PERIOD_MS)
                    attempts_used.append(attempt[i])
                fail = active[~success]
                attempt[fail] += 1
                next_occ[fail] = occ + 1 + rng.integers(0, backoff_max + 1, fail.size)
                state[fail[attempt[fail] > max_attempts]] = -1
            occ += 1
        ok_total += int((state == 1).sum())
    tries = collisions + misses
    return {
        "success": ok_total / (runs * n_ues),
        "collision_share": collisions / tries if tries else 0.0,
        "mean_attempts": float(np.mean(attempts_used)) if attempts_used else float("nan"),
        "mean_delay_ms": float(np.mean(delays)) if delays else float("nan"),
        "p95_delay_ms": float(np.percentile(delays, 95)) if delays else float("nan"),
    }


# ------------------------------------------------------------------ RRC states
# Messages the phone and network exchange to reach CONNECTED (simplified).
STEPS_FROM = {
    "IDLE": ["RACH preamble", "Random access response", "RRC setup request", "RRC setup",
             "RRC setup complete + registration", "Security setup", "Reconfiguration"],
    "INACTIVE": ["RACH preamble", "Random access response", "RRC resume request", "RRC resume"],
    "CONNECTED": [],
}


def steps_to_connect(state: str) -> list:
    if state not in STATES:
        raise ValueError(f"state must be one of {STATES}")
    return list(STEPS_FROM[state])
