"""Multi-cell network: hexagonal layout, UE drop, SINR, coverage and throughput."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .link import rate_mbps, sinr_to_cqi
from .propagation import (db_to_lin, lin_to_db, thermal_noise_dbm,
                          uma_path_loss_mixed_db)


def hex_sites(rings: int, isd_m: float) -> np.ndarray:
    """Hexagonal site layout; site 0 is the centre. rings=2 -> 19 sites."""
    pts = [(0.0, 0.0)]
    for q in range(-rings, rings + 1):
        for r in range(max(-rings, -q - rings), min(rings, -q + rings) + 1):
            if q == 0 and r == 0:
                continue
            pts.append((isd_m * (q + r / 2.0), isd_m * (math.sqrt(3) / 2.0 * r)))
    return np.array(pts)


@dataclass
class Network:
    sites: np.ndarray
    carrier_ghz: float = 3.5
    tx_power_dbm: float = 46.0
    antenna_gain_dbi: float = 15.0   # sector-antenna gain assumed on all sites
    bandwidth_mhz: int = 100
    mu: int = 1
    noise_figure_db: float = 7.0
    h_bs: float = 25.0

    @property
    def noise_dbm(self) -> float:
        return thermal_noise_dbm(self.bandwidth_mhz * 1e6, self.noise_figure_db)

    @property
    def n_sites(self) -> int:
        return len(self.sites)


def drop_ues(n: int, radius_m: float, rng=None) -> np.ndarray:
    """Uniformly distribute UEs in a disc centred on the origin."""
    rng = rng or np.random.default_rng()
    r = radius_m * np.sqrt(rng.random(n))
    a = rng.uniform(0, 2 * np.pi, n)
    return np.column_stack([r * np.cos(a), r * np.sin(a)])


def rx_power_matrix_dbm(net: Network, ue_xy: np.ndarray, rng=None,
                        shadowing: bool = True) -> np.ndarray:
    """Received power from every site at every UE, shape (n_ues, n_sites)."""
    rng = rng or np.random.default_rng()
    d = np.linalg.norm(ue_xy[:, None, :] - net.sites[None, :, :], axis=2)
    pl = uma_path_loss_mixed_db(d, net.carrier_ghz, rng, h_bs=net.h_bs, shadowing=shadowing)
    return net.tx_power_dbm + net.antenna_gain_dbi - pl


def evaluate(net: Network, ue_xy: np.ndarray, rng=None, shadowing: bool = True) -> dict:
    """Attach each UE to its strongest cell and compute SINR and throughput.

    Interference comes from every other (fully loaded) site. A cell's PRBs are
    shared equally between the UEs attached to it (round-robin).
    """
    rx = rx_power_matrix_dbm(net, ue_xy, rng, shadowing)
    serving = np.argmax(rx, axis=1)
    idx = np.arange(len(ue_xy))
    sig = db_to_lin(rx[idx, serving])
    interf = db_to_lin(rx).sum(axis=1) - sig
    sinr = lin_to_db(sig / (interf + db_to_lin(net.noise_dbm)))

    load = np.bincount(serving, minlength=net.n_sites)
    share = 1.0 / load[serving]
    rate = rate_mbps(sinr, net.mu, net.bandwidth_mhz, prb_share=share)
    return {
        "serving": serving,
        "rsrp_dbm": rx[idx, serving],
        "sinr_db": sinr,
        "cqi": sinr_to_cqi(sinr),
        "rate_mbps": rate,
        "cell_load": load,
    }


def sinr_map(net: Network, half_extent_m: float, resolution: int = 120, seed: int = 0):
    """Best-server SINR on a square grid. Returns (xs, ys, sinr_db[ys, xs])."""
    rng = np.random.default_rng(seed)
    xs = np.linspace(-half_extent_m, half_extent_m, resolution)
    ys = np.linspace(-half_extent_m, half_extent_m, resolution)
    gx, gy = np.meshgrid(xs, ys)
    pts = np.column_stack([gx.ravel(), gy.ravel()])
    res = evaluate(net, pts, rng)
    return xs, ys, res["sinr_db"].reshape(resolution, resolution)
