"""Lesson 8 - Channel estimation: measuring the channel from pilots (DMRS)."""
import numpy as np
from _common import plt, save

from fiveg import chanest as ce

NAME, N, BW = "TDL-C (NLOS, 7 taps)", 600, 20


def sweep(spacing, rms, snr, avg=1, trials=80):
    rng = np.random.default_rng(1)
    errs = []
    for _ in range(trials):
        h = ce.true_channel(NAME, rms, N, BW, rng)
        _, hh = ce.estimate_channel(h, spacing, snr, "linear", avg, rng)
        errs.append(ce.nmse_db(hh, h))
    return np.mean(errs)

print("Pilot spacing vs channel (NMSE in dB, lower is better):")
print(f"{'spacing':>8}{'city (300 ns)':>16}{'rural (1500 ns)':>17}  (max useful spacing shown)")
for sp in (2, 4, 8, 16, 32):
    print(f"{sp:>8}{sweep(sp, 300, 25):>13.1f} dB{sweep(sp, 1500, 25):>14.1f} dB"
          f"   300ns:{ce.max_pilot_spacing(300, BW, N):5.0f}  1500ns:{ce.max_pilot_spacing(1500, BW, N):4.0f}")

print("\nNoise: more SNR, and averaging neighbouring pilots, both help:")
for snr in (0, 10, 20, 30):
    print(f"  SNR {snr:>3} dB (spacing 4): no averaging {sweep(4, 300, snr):6.1f} dB, average 5 {sweep(4, 300, snr, 5):6.1f} dB")

print("\nStale in time: channel correlation one DMRS period (0.5 ms) later, by Doppler:")
for fd in (0, 50, 200, 500, 1000):
    print(f"  Doppler {fd:>4} Hz: {ce.time_correlation(fd, 0.5):.3f}")

fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
rng = np.random.default_rng(7)
h = ce.true_channel(NAME, 300, N, BW, rng)
for sp, c in ((4, "#16a34a"), (32, "#ef4444")):
    idx, hh = ce.estimate_channel(h, sp, 25, "linear", 1, rng)
    ax[0].plot(10 * np.log10(np.abs(hh) ** 2), color=c, lw=1, label=f"estimate, spacing {sp}")
    ax[0].plot(idx, 10 * np.log10(np.abs(h[idx]) ** 2), ".", color=c, ms=4)
ax[0].plot(10 * np.log10(np.abs(h) ** 2), "k", lw=1.2, alpha=0.6, label="true channel")
ax[0].set_xlabel("subcarrier")
ax[0].set_ylabel("channel power [dB]")
ax[0].set_title("Dots = pilots; lines = interpolation")
ax[0].legend(fontsize=8)
ax[0].grid(alpha=0.3)

sp_axis = [2, 4, 8, 16, 32, 64]
for rms, c in ((100, "#2563eb"), (300, "#f59e0b"), (1500, "#ef4444")):
    ax[1].plot(sp_axis, [sweep(s, rms, 25) for s in sp_axis], "o-", color=c, label=f"{rms} ns")
ax[1].set_xscale("log", base=2)
ax[1].set_xlabel("pilot spacing [subcarriers]")
ax[1].set_ylabel("estimate error NMSE [dB]")
ax[1].set_title("Too few pilots: the estimate breaks")
ax[1].legend(fontsize=8, title="delay spread")
ax[1].grid(alpha=0.3, which="both")

fd = np.linspace(0, 1500, 200)
ax[2].plot(fd, [ce.time_correlation(f, 0.5) for f in fd])
ax[2].axhline(0, color="gray", ls=":")
ax[2].set_xlabel("Doppler [Hz]")
ax[2].set_ylabel("channel correlation after 0.5 ms")
ax[2].set_title("Fast phone: pilots go stale in time")
ax[2].grid(alpha=0.3)
save(fig, "08_channel_estimation.png")
