"""Lesson 7 - Link adaptation: SINR -> CQI -> modulation -> throughput."""
import numpy as np
from _common import plt, save

from fiveg import link

sinr = np.linspace(-10, 30, 400)
cqi = link.sinr_to_cqi(sinr)

fig, ax = plt.subplots(2, 2, figsize=(12, 8))

ax[0, 0].step(sinr, cqi, where="post")
ax[0, 0].set_title("CQI reported by the UE")
ax[0, 0].set_xlabel("SINR [dB]")
ax[0, 0].set_ylabel("CQI (0 = out of range)")
ax[0, 0].grid(alpha=0.3)

ax[0, 1].plot(sinr, link.shannon_efficiency(sinr), "k--", label="Shannon limit")
ax[0, 1].step(sinr, link.spectral_efficiency(cqi), where="post", label="5G NR CQI table")
ax[0, 1].set_title("Spectral efficiency vs the theoretical limit")
ax[0, 1].set_xlabel("SINR [dB]")
ax[0, 1].set_ylabel("bit/s/Hz")
ax[0, 1].legend()
ax[0, 1].grid(alpha=0.3)

for c in (1, 5, 8, 12, 15):
    ax[1, 0].semilogy(sinr, np.maximum(link.bler(sinr, c), 1e-5), label=f"CQI {c}")
ax[1, 0].axhline(0.1, color="gray", ls=":")
ax[1, 0].set_ylim(1e-4, 1)
ax[1, 0].set_title("BLER waterfall: each CQI is 10% BLER at its threshold")
ax[1, 0].set_xlabel("SINR [dB]")
ax[1, 0].set_ylabel("BLER")
ax[1, 0].legend()
ax[1, 0].grid(alpha=0.3, which="both")

ax[1, 1].plot(sinr, link.rate_mbps(sinr, 1, 100), label="rate (CQI chosen)")
ax[1, 1].plot(sinr, link.rate_mbps(sinr, 1, 100, with_bler=True), label="goodput (after BLER)")
ax[1, 1].set_title("1 layer, 100 MHz, 30 kHz SCS")
ax[1, 1].set_xlabel("SINR [dB]")
ax[1, 1].set_ylabel("Mbit/s")
ax[1, 1].legend()
ax[1, 1].grid(alpha=0.3)
save(fig, "07_link_adaptation.png")

print("SINR [dB] -> CQI, modulation, rate (1 layer, 100 MHz)")
for s in (-5, 0, 5, 10, 15, 20, 25):
    c = int(link.sinr_to_cqi(s))
    mod = link.cqi_entry(c).modulation if c else "none"
    print(f"  {s:>4} dB -> CQI {c:>2}  {mod:>5}  {float(link.rate_mbps(s, 1, 100)):7.1f} Mbit/s")
