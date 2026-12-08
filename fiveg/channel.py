"""Small-scale fading, Doppler and SINR computation."""
from __future__ import annotations

import numpy as np

from .nr import C
from .propagation import db_to_lin, lin_to_db


def doppler_hz(speed_kmh: float, carrier_ghz: float) -> float:
    """Maximum Doppler shift f_d = v * f_c / c."""
    return (speed_kmh / 3.6) * carrier_ghz * 1e9 / C


def coherence_time_ms(doppler: float) -> float:
    """Rule-of-thumb coherence time ~ 0.423 / f_d."""
    return float("inf") if doppler <= 0 else 0.423 / doppler * 1000.0


def rayleigh_power(n: int, rng=None) -> np.ndarray:
    """Independent Rayleigh fading *power* gains (exponential, mean 1)."""
    rng = rng or np.random.default_rng()
    h = (rng.normal(size=n) + 1j * rng.normal(size=n)) / np.sqrt(2.0)
    return np.abs(h) ** 2


def rician_power(n: int, k_db: float, rng=None) -> np.ndarray:
    """Rician fading power gains (mean 1) with K-factor in dB (LOS dominance)."""
    rng = rng or np.random.default_rng()
    k = float(db_to_lin(k_db))
    los = np.sqrt(k / (k + 1.0))
    nlos = np.sqrt(1.0 / (k + 1.0)) * (rng.normal(size=n) + 1j * rng.normal(size=n)) / np.sqrt(2.0)
    return np.abs(los + nlos) ** 2


def clarke_fading_power(n: int, doppler: float, dt_s: float, rng=None,
                        n_paths: int = 32) -> np.ndarray:
    """Time-correlated Rayleigh fading (sum of sinusoids, Clarke/Jakes model).

    Consecutive samples are correlated according to the Doppler frequency, so a
    fast-moving UE sees fast fading while a pedestrian sees slow fading.
    """
    rng = rng or np.random.default_rng()
    t = np.arange(n) * dt_s
    angles = rng.uniform(0, 2 * np.pi, n_paths)
    phases = rng.uniform(0, 2 * np.pi, n_paths)
    h = np.exp(1j * (2 * np.pi * doppler * np.outer(t, np.cos(angles)) + phases)).sum(axis=1)
    h /= np.sqrt(n_paths)
    return np.abs(h) ** 2


def sinr_db(signal_dbm, interference_dbm=None, noise_dbm: float = -100.0):
    """SINR in dB given signal, a list of interferer powers (dBm) and noise."""
    s = db_to_lin(signal_dbm)
    i = 0.0
    if interference_dbm is not None and len(np.atleast_1d(interference_dbm)) > 0:
        i = db_to_lin(np.atleast_1d(interference_dbm)).sum(axis=0)
    n = db_to_lin(noise_dbm)
    return lin_to_db(s / (i + n))
