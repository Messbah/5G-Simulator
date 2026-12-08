"""Lesson 10 - Beamforming and MIMO (massive MIMO basics)."""
import numpy as np
from _common import plt, save

from fiveg import mimo

rng = np.random.default_rng(0)
fig, ax = plt.subplots(2, 2, figsize=(12, 9))

# 1) Beam patterns steered to 20 degrees
angles = np.linspace(-90, 90, 1801)
for n in (4, 16, 64):
    ax[0, 0].plot(angles, mimo.beam_pattern_db(n, angles, steer_deg=20), label=f"{n} elements")
    print(f"{n:>3} elements: peak gain {10 * np.log10(n):4.1f} dBi, "
          f"-3 dB beamwidth {mimo.half_power_beamwidth_deg(n):5.1f} deg")
ax[0, 0].set_ylim(-40, 3)
ax[0, 0].set_xlabel("angle [deg]")
ax[0, 0].set_ylabel("normalised gain [dB]")
ax[0, 0].set_title("Beam steered to 20 deg: more antennas = narrower, stronger beam")
ax[0, 0].legend()
ax[0, 0].grid(alpha=0.3)

# 2) Spatial multiplexing capacity
snr = np.arange(0, 31, 3)
for n in (1, 2, 4, 8):
    cap = [mimo.mimo_capacity(s, n, n, 1000, rng) for s in snr]
    ax[0, 1].plot(snr, cap, "o-", label=f"{n}x{n}")
ax[0, 1].set_xlabel("SNR [dB]")
ax[0, 1].set_ylabel("ergodic capacity [bit/s/Hz]")
ax[0, 1].set_title("Spatial multiplexing: capacity scales with min(Nt, Nr)")
ax[0, 1].legend()
ax[0, 1].grid(alpha=0.3)

# 3) Diversity (MRC) reduces outage
snr2 = np.arange(0, 31, 2)
for nr_ in (1, 2, 4):
    out = [mimo.mrc_outage(nr_, s, 0.0, 200_000, rng) for s in snr2]
    ax[1, 0].semilogy(snr2, np.maximum(out, 1e-6), "o-", label=f"{nr_} RX antenna(s)")
ax[1, 0].set_xlabel("mean SNR [dB]")
ax[1, 0].set_ylabel("outage probability (SNR < 0 dB)")
ax[1, 0].set_title("Receive diversity: steeper outage slope")
ax[1, 0].legend()
ax[1, 0].grid(alpha=0.3, which="both")

# 4) Multi-user MIMO with zero forcing
users = np.arange(1, 9)
for n_tx in (8, 16):
    rate = [mimo.zf_sum_rate(n_tx, int(k), 15, 800, rng) for k in users]
    ax[1, 1].plot(users, rate, "o-", label=f"{n_tx} TX antennas")
ax[1, 1].set_xlabel("simultaneously served users")
ax[1, 1].set_ylabel("sum rate [bit/s/Hz]")
ax[1, 1].set_title("Multi-user MIMO (zero forcing, 15 dB)")
ax[1, 1].legend()
ax[1, 1].grid(alpha=0.3)
save(fig, "10_mimo_beamforming.png")
