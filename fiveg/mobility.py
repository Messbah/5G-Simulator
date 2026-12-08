"""Mobility: a UE moving between cells with A3-event handover."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .propagation import db_to_lin, lin_to_db, thermal_noise_dbm, uma_path_loss_db


@dataclass
class HandoverResult:
    time_s: np.ndarray
    position_m: np.ndarray
    rsrp_dbm: np.ndarray          # (cells, steps) L3-filtered RSRP
    serving: np.ndarray           # serving cell index per step
    sinr_db: np.ndarray           # SINR w.r.t. the serving cell
    handovers: list = field(default_factory=list)   # (time, from, to)
    ping_pongs: int = 0
    outage_fraction: float = 0.0  # time with SINR below CQI-1 threshold

    @property
    def n_handovers(self) -> int:
        return len(self.handovers)


def simulate_handover(
    cell_x_m=(0.0, 500.0),
    start_m: float = 30.0,
    end_m: float = 470.0,
    street_offset_m: float = 35.0,
    speed_kmh: float = 60.0,
    hysteresis_db: float = 2.0,
    ttt_s: float = 0.16,
    a3_offset_db: float = 0.0,
    carrier_ghz: float = 3.5,
    tx_power_dbm: float = 43.0,
    bandwidth_mhz: float = 100.0,
    shadow_sigma_db: float = 6.0,
    decorrelation_m: float = 37.0,
    l3_alpha: float = 0.3,
    round_trip: bool = False,
    dt_s: float = 0.04,
    ping_pong_window_s: float = 5.0,
    seed: int = 0,
) -> HandoverResult:
    """Simulate a UE driving along a street past several base stations.

    A3 event: a neighbour must be better than the serving cell by
    ``hysteresis_db + a3_offset_db`` continuously for ``ttt_s`` seconds
    (time-to-trigger) before a handover is executed. RSRP is L3-filtered with
    a first-order filter (coefficient ``l3_alpha``). Shadowing is spatially
    correlated (Gudmundson model).
    """
    rng = np.random.default_rng(seed)
    cells = np.asarray(cell_x_m, dtype=float)
    n_cells = len(cells)
    v = speed_kmh / 3.6

    one_way = abs(end_m - start_m)
    duration = (2 if round_trip else 1) * one_way / v
    n = int(duration / dt_s)
    t = np.arange(n) * dt_s
    dist_travelled = v * t
    if round_trip:
        leg = np.where(dist_travelled <= one_way, dist_travelled, 2 * one_way - dist_travelled)
    else:
        leg = dist_travelled
    x = start_m + np.sign(end_m - start_m) * leg

    # Spatially-correlated shadowing per cell (AR(1) in travelled distance).
    rho = np.exp(-v * dt_s / decorrelation_m)
    shadow = np.zeros((n_cells, n))
    shadow[:, 0] = rng.normal(0, shadow_sigma_db, n_cells)
    for k in range(1, n):
        shadow[:, k] = rho * shadow[:, k - 1] + np.sqrt(1 - rho ** 2) * rng.normal(
            0, shadow_sigma_db, n_cells)

    dist = np.sqrt((x[None, :] - cells[:, None]) ** 2 + street_offset_m ** 2)
    pl = np.vstack([uma_path_loss_db(dist[c], carrier_ghz, los=False) for c in range(n_cells)])
    raw = tx_power_dbm - pl + shadow

    # L3 filtering
    filt = np.empty_like(raw)
    filt[:, 0] = raw[:, 0]
    for k in range(1, n):
        filt[:, k] = (1 - l3_alpha) * filt[:, k - 1] + l3_alpha * raw[:, k]

    serving_idx = int(np.argmax(filt[:, 0]))
    serving = np.empty(n, dtype=int)
    handovers: list = []
    pending, timer = None, 0.0
    for k in range(n):
        s = serving_idx
        others = [c for c in range(n_cells) if c != s]
        best = others[int(np.argmax(filt[others, k]))]
        if filt[best, k] > filt[s, k] + hysteresis_db + a3_offset_db:
            if pending == best:
                timer += dt_s
            else:
                pending, timer = best, dt_s
            if timer >= ttt_s:
                handovers.append((float(t[k]), s, best))
                serving_idx, pending, timer = best, None, 0.0
        else:
            pending, timer = None, 0.0
        serving[k] = serving_idx

    # SINR using the true (unfiltered) signal and all other cells as interference
    noise = float(db_to_lin(thermal_noise_dbm(bandwidth_mhz * 1e6)))
    lin = db_to_lin(raw)
    sig = lin[serving, np.arange(n)]
    interf = lin.sum(axis=0) - sig
    sinr = lin_to_db(sig / (interf + noise))

    pp = 0
    for i in range(1, len(handovers)):
        t0, f0, to0 = handovers[i - 1]
        t1, f1, to1 = handovers[i]
        if f1 == to0 and to1 == f0 and (t1 - t0) <= ping_pong_window_s:
            pp += 1

    return HandoverResult(t, x, filt, serving, sinr, handovers, pp,
                          float(np.mean(sinr < -6.7)))
