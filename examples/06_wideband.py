"""Lesson 6 - Wideband (frequency-selective) fading: the channel is not flat."""
import numpy as np
from _common import plt, save

from fiveg import wideband as wb

NAME = "TDL-C (NLOS, 7 taps)"
BW, NSUB = 20, 600

print("Coherence bandwidth (how wide the channel stays roughly flat):")
for rms in (30, 100, 300, 1000):
    bc = wb.coherence_bandwidth_hz(rms * 1e-9)
    print(f"  rms delay spread {rms:>5} ns -> {bc / 1e3:7.0f} kHz = {wb.coherence_bandwidth_in_subcarriers(rms):5.1f} subcarriers (30 kHz)")

print("\nFrequency-diversity gain (spreading a codeword across the band vs one subcarrier):")
for rms in (30, 100, 300, 1000):
    r = wb.frequency_diversity_gain_db(NAME, rms, BW, NSUB, 400)
    print(f"  rms {rms:>5} ns: cell-edge SINR narrow {r['narrow_p10_db']:6.1f} dB, wide {r['wide_p10_db']:6.1f} dB"
          f"  -> gain {r['diversity_gain_db']:4.1f} dB")

fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
rng = np.random.default_rng(7)
for rms, c in ((30, "#2563eb"), (300, "#f59e0b"), (1000, "#ef4444")):
    f, g = wb.subcarrier_gains_db(NAME, rms, BW, NSUB, np.random.default_rng(7))
    ax[0].plot(f / 1e6, g, color=c, lw=1, label=f"rms {rms} ns ({wb.flat_fraction(g):.0%} flat)")
ax[0].axhline(0, color="gray", ls=":")
ax[0].set_xlabel("frequency across the 20 MHz band [MHz]")
ax[0].set_ylabel("channel power [dB]")
ax[0].set_title("One instant: strong and weak subcarriers at once")
ax[0].legend(fontsize=8)
ax[0].grid(alpha=0.3)

rms_axis = np.array([10, 30, 100, 300, 1000, 3000])
ax[1].loglog(rms_axis, [wb.coherence_bandwidth_hz(r * 1e-9) / 1e3 for r in rms_axis], "o-")
ax[1].set_xlabel("rms delay spread [ns]")
ax[1].set_ylabel("coherence bandwidth [kHz]")
ax[1].set_title("More echo spread = narrower flat width")
ax[1].grid(alpha=0.3, which="both")

for rms, c in ((30, "#2563eb"), (300, "#f59e0b"), (1000, "#ef4444")):
    gains = []
    for _ in range(300):
        _, g = wb.subcarrier_gains_db(NAME, rms, BW, NSUB, rng)
        gains.extend(10 ** (g / 10))
    s = np.sort(gains)
    ax[2].plot(10 * np.log10(s), np.linspace(0, 1, len(s)), color=c, label=f"rms {rms} ns")
ax[2].set_xlim(-30, 10)
ax[2].set_xlabel("subcarrier power [dB]")
ax[2].set_ylabel("CDF")
ax[2].set_title("Each subcarrier still fades like Lesson 5")
ax[2].legend(fontsize=8)
ax[2].grid(alpha=0.3)
save(fig, "06_wideband.png")
