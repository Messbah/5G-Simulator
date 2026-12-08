"""Radio propagation: free-space, 3GPP UMa-style path loss, noise, link budget.

The urban-macro model follows TS 38.901 Table 7.4.1-1 (UMa), simplified for a
UE height <= 13 m (so the LOS-probability height factor is 0).
"""
from __future__ import annotations

import math

import numpy as np

from .nr import C


def db_to_lin(db):
    return 10.0 ** (np.asarray(db, dtype=float) / 10.0)


def lin_to_db(lin):
    return 10.0 * np.log10(np.maximum(np.asarray(lin, dtype=float), 1e-300))


def dbm_to_mw(dbm):
    return db_to_lin(dbm)


def mw_to_dbm(mw):
    return lin_to_db(mw)


def fspl_db(distance_m, carrier_ghz: float):
    """Free-space path loss: 32.45 + 20log10(f_MHz) + 20log10(d_km)."""
    d_km = np.maximum(np.asarray(distance_m, dtype=float), 1.0) / 1000.0
    return 32.45 + 20.0 * np.log10(carrier_ghz * 1000.0) + 20.0 * np.log10(d_km)


def los_probability_uma(distance_2d_m):
    """UMa LOS probability (TS 38.901) for UE height <= 13 m."""
    d = np.maximum(np.asarray(distance_2d_m, dtype=float), 1e-3)
    p = (18.0 / d + np.exp(-d / 63.0) * (1.0 - 18.0 / d))
    return np.where(d <= 18.0, 1.0, np.clip(p, 0.0, 1.0))


def uma_path_loss_db(
    distance_2d_m,
    carrier_ghz: float,
    los: bool,
    h_bs: float = 25.0,
    h_ut: float = 1.5,
):
    """3GPP UMa path loss (LOS or NLOS) in dB."""
    d2d = np.maximum(np.asarray(distance_2d_m, dtype=float), 10.0)
    d3d = np.sqrt(d2d ** 2 + (h_bs - h_ut) ** 2)
    fc = carrier_ghz
    d_bp = 4.0 * (h_bs - 1.0) * (h_ut - 1.0) * fc * 1e9 / C
    d_bp = max(d_bp, 1.0)
    pl_los = np.where(
        d2d <= d_bp,
        28.0 + 22.0 * np.log10(d3d) + 20.0 * np.log10(fc),
        28.0 + 40.0 * np.log10(d3d) + 20.0 * np.log10(fc)
        - 9.0 * np.log10(d_bp ** 2 + (h_bs - h_ut) ** 2),
    )
    if los:
        return pl_los
    pl_nlos = (13.54 + 39.08 * np.log10(d3d) + 20.0 * np.log10(fc)
               - 0.6 * (h_ut - 1.5))
    return np.maximum(pl_los, pl_nlos)


def uma_path_loss_mixed_db(distance_2d_m, carrier_ghz: float, rng=None,
                           h_bs: float = 25.0, h_ut: float = 1.5,
                           shadowing: bool = True):
    """Path loss with random LOS/NLOS draw and optional log-normal shadowing."""
    rng = rng or np.random.default_rng()
    d = np.atleast_1d(np.asarray(distance_2d_m, dtype=float))
    is_los = rng.random(d.shape) < los_probability_uma(d)
    pl = np.where(is_los,
                  uma_path_loss_db(d, carrier_ghz, True, h_bs, h_ut),
                  uma_path_loss_db(d, carrier_ghz, False, h_bs, h_ut))
    if shadowing:
        sigma = np.where(is_los, 4.0, 6.0)
        pl = pl + rng.normal(0.0, 1.0, d.shape) * sigma
    return pl


def thermal_noise_dbm(bandwidth_hz: float, noise_figure_db: float = 7.0) -> float:
    """Receiver noise power: -174 dBm/Hz + 10log10(B) + NF."""
    return -174.0 + 10.0 * math.log10(bandwidth_hz) + noise_figure_db


def received_power_dbm(tx_power_dbm: float, path_loss_db, tx_gain_dbi: float = 0.0,
                       rx_gain_dbi: float = 0.0, other_losses_db: float = 0.0):
    return tx_power_dbm + tx_gain_dbi + rx_gain_dbi - np.asarray(path_loss_db) - other_losses_db


def max_range_m(
    tx_power_dbm: float,
    min_rx_dbm: float,
    carrier_ghz: float,
    model: str = "fspl",
    **kwargs,
) -> float:
    """Largest distance where received power >= min_rx_dbm (bisection)."""
    max_pl = tx_power_dbm + kwargs.pop("gains_db", 0.0) - min_rx_dbm

    def pl(d: float) -> float:
        if model == "fspl":
            return float(fspl_db(d, carrier_ghz))
        if model == "uma_los":
            return float(uma_path_loss_db(d, carrier_ghz, True))
        if model == "uma_nlos":
            return float(uma_path_loss_db(d, carrier_ghz, False))
        raise ValueError(f"unknown model {model!r}")

    lo, hi = 10.0, 1e6
    if pl(lo) > max_pl:
        return 0.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if pl(mid) <= max_pl:
            lo = mid
        else:
            hi = mid
    return lo
