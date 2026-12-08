"""Lesson 1 - NR numerology, frame structure and peak data rate."""
from _common import plt, save

from fiveg import nr

print("mu | SCS kHz | slot ms | slots/frame | PRB width kHz")
for mu in range(4):
    n = nr.Numerology(mu)
    print(f"{mu:>2} | {n.scs_khz:>7} | {n.slot_ms:>7.4f} | {n.slots_per_frame:>11} | {n.prb_bandwidth_khz:>6}")

print("\nPeak downlink rate, 100 MHz, 30 kHz SCS, 256QAM:")
for layers in (1, 2, 4):
    print(f"  {layers} layer(s): {nr.peak_rate_mbps(1, 100, layers=layers):8.1f} Mbit/s")

fig, ax = plt.subplots(1, 2, figsize=(11, 4))

mus = range(4)
ax[0].bar([f"mu={m}\n{15 * 2 ** m} kHz" for m in mus], [nr.Numerology(m).slot_ms for m in mus],
          color="#3b82f6")
ax[0].set_ylabel("slot duration [ms]")
ax[0].set_title("Higher numerology = shorter slots")
ax[0].set_yscale("log")

for mu, fr, label in [(0, "FR1", "FR1 15 kHz"), (1, "FR1", "FR1 30 kHz"),
                      (2, "FR1", "FR1 60 kHz"), (3, "FR2", "FR2 120 kHz")]:
    bws = nr.supported_bandwidths(mu)
    ax[1].plot(bws, [nr.peak_rate_mbps(mu, b, layers=4, fr=fr) for b in bws], "o-", label=label)
ax[1].set_xlabel("channel bandwidth [MHz]")
ax[1].set_ylabel("peak rate [Mbit/s], 4 layers")
ax[1].set_title("Peak rate grows with bandwidth, not numerology")
ax[1].legend()
ax[1].grid(alpha=0.3)
save(fig, "01_numerology.png")
