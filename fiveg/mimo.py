"""MIMO and beamforming fundamentals."""
from __future__ import annotations

import numpy as np

from .propagation import db_to_lin


def array_gain(n_elements: int, angle_deg, steer_deg: float = 0.0,
               spacing_wavelengths: float = 0.5):
    """Linear power gain of a uniform linear array relative to one element.

    Peak gain (at the steering angle) equals ``n_elements``.
    """
    th = np.radians(np.asarray(angle_deg, dtype=float))
    th0 = np.radians(steer_deg)
    psi = 2 * np.pi * spacing_wavelengths * (np.sin(th) - np.sin(th0))
    k = np.arange(n_elements)
    af = np.exp(1j * np.multiply.outer(psi, k)).sum(axis=-1)
    return np.abs(af) ** 2 / n_elements


def beam_pattern_db(n_elements: int, angle_deg, steer_deg: float = 0.0,
                    spacing_wavelengths: float = 0.5):
    """Normalised pattern (0 dB at peak) for plotting."""
    g = array_gain(n_elements, angle_deg, steer_deg, spacing_wavelengths) / n_elements
    return 10 * np.log10(np.maximum(g, 1e-6))


def half_power_beamwidth_deg(n_elements: int, spacing_wavelengths: float = 0.5) -> float:
    """Numerically measured -3 dB beamwidth at broadside."""
    angles = np.linspace(0, 90, 18001)
    pat = beam_pattern_db(n_elements, angles, 0.0, spacing_wavelengths)
    edge = angles[np.argmax(pat < -3.0)]
    return 2.0 * float(edge)


def _rayleigh_channels(trials: int, nr: int, nt: int, rng) -> np.ndarray:
    return (rng.normal(size=(trials, nr, nt)) + 1j * rng.normal(size=(trials, nr, nt))) / np.sqrt(2)


def mimo_capacity(snr_db: float, nt: int, nr: int, trials: int = 2000, rng=None) -> float:
    """Ergodic capacity [bit/s/Hz] of an i.i.d. Rayleigh nt x nr channel.

    C = E[ log2 det( I + (SNR/nt) H H^H ) ] with equal power per transmit antenna.
    """
    rng = rng or np.random.default_rng()
    h = _rayleigh_channels(trials, nr, nt, rng)
    m = np.eye(nr) + (float(db_to_lin(snr_db)) / nt) * (h @ h.conj().transpose(0, 2, 1))
    _, logdet = np.linalg.slogdet(m)
    return float(np.mean(logdet) / np.log(2.0))


def mrc_outage(nr: int, mean_snr_db: float, threshold_db: float,
               trials: int = 100_000, rng=None) -> float:
    """Outage probability with maximum-ratio combining over ``nr`` receive antennas."""
    rng = rng or np.random.default_rng()
    h = (rng.normal(size=(trials, nr)) + 1j * rng.normal(size=(trials, nr))) / np.sqrt(2)
    snr = float(db_to_lin(mean_snr_db)) * np.sum(np.abs(h) ** 2, axis=1)
    return float(np.mean(snr < float(db_to_lin(threshold_db))))


def zf_sum_rate(n_tx: int, n_users: int, snr_db: float, trials: int = 1000, rng=None) -> float:
    """Multi-user MIMO sum rate [bit/s/Hz] with zero-forcing precoding.

    Equal power split across users; each user has a single antenna. Needs
    ``n_tx >= n_users`` so the interference between users can be nulled.
    """
    if n_tx < n_users:
        raise ValueError("zero forcing needs n_tx >= n_users")
    rng = rng or np.random.default_rng()
    h = _rayleigh_channels(trials, n_users, n_tx, rng)
    gram_inv = np.linalg.inv(h @ h.conj().transpose(0, 2, 1))
    diag = np.real(np.diagonal(gram_inv, axis1=1, axis2=2))   # (trials, users)
    sinr = (float(db_to_lin(snr_db)) / n_users) / diag
    return float(np.mean(np.sum(np.log2(1.0 + sinr), axis=1)))
