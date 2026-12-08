"""Lesson 12 - MAC scheduling: round robin vs max C/I vs proportional fair."""
import numpy as np
from _common import plt, save

from fiveg import scheduler

# UE 0 is near the base station, UE 2 is at the cell edge
mean_sinr = [22, 14, 5]
labels = ["UE0 (near, 22 dB)", "UE1 (mid, 14 dB)", "UE2 (edge, 5 dB)"]

results = [scheduler.simulate(p, mean_sinr, n_slots=10_000) for p in scheduler.POLICIES]

print(f"{'policy':<19}{'UE0':>9}{'UE1':>9}{'UE2':>9}{'total':>9}  Jain fairness")
for r in results:
    t = r.throughput_mbps
    print(f"{r.policy:<19}{t[0]:>9.1f}{t[1]:>9.1f}{t[2]:>9.1f}{r.total_mbps:>9.1f}  {r.fairness:.3f}")

fig, ax = plt.subplots(1, 3, figsize=(15, 4.5))
x = np.arange(len(results))
w = 0.25
for i, lab in enumerate(labels):
    ax[0].bar(x + (i - 1) * w, [r.throughput_mbps[i] for r in results], w, label=lab)
ax[0].set_xticks(x, [r.policy for r in results])
ax[0].set_ylabel("throughput [Mbit/s]")
ax[0].set_title("Per-user throughput")
ax[0].legend()

for i, lab in enumerate(labels):
    ax[1].bar(x + (i - 1) * w, [r.slot_share[i] for r in results], w, label=lab)
ax[1].set_xticks(x, [r.policy for r in results])
ax[1].set_ylabel("fraction of slots served")
ax[1].set_title("Airtime share")

ax[2].bar([r.policy for r in results], [r.total_mbps for r in results], color="#3b82f6",
          label="total throughput")
ax[2].set_ylabel("cell throughput [Mbit/s]")
ax3 = ax[2].twinx()
ax3.plot([r.policy for r in results], [r.fairness for r in results], "ro-", label="Jain fairness")
ax3.set_ylim(0, 1.05)
ax3.set_ylabel("Jain fairness")
ax[2].set_title("Efficiency vs fairness trade-off")
save(fig, "12_scheduling.png")
