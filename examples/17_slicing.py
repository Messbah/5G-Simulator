"""Lesson 17 - Network slicing: eMBB, URLLC and mMTC sharing one carrier."""
import numpy as np
from _common import plt, save

from fiveg import slicing
from fiveg.slicing import Slice

CAPACITY = 1000.0  # Mbit/s carrier capacity
rng = np.random.default_rng(5)
hours = np.arange(0, 24, 0.25)

# Demand profiles over one day
embb = 250 + 450 * np.exp(-((hours - 20.5) ** 2) / 8) + 80 * rng.random(len(hours))
embb[(hours >= 21) & (hours < 22)] = 1400            # flash crowd: stadium event
urllc = 70 + 15 * rng.random(len(hours))             # steady, critical
mmtc = 30 + 40 * (np.sin(hours * 2 * np.pi / 6) > 0.9) + 5 * rng.random(len(hours))  # bursty

def slices_at(i):
    return [Slice("eMBB", embb[i], min_share=0.45, priority=3),
            Slice("URLLC", urllc[i], min_share=0.20, priority=1),
            Slice("mMTC", mmtc[i], min_share=0.10, priority=2)]

names = ["eMBB", "URLLC", "mMTC"]
res = {}
for mode, fn in (("static", slicing.allocate_static), ("dynamic", slicing.allocate_dynamic)):
    allocs = [fn(CAPACITY, slices_at(i)) for i in range(len(hours))]
    res[mode] = {
        "alloc": {n: np.array([a.allocated[n] for a in allocs]) for n in names},
        "sat": {n: np.array([a.satisfaction[n] for a in allocs]) for n in names},
        "util": np.array([a.utilisation for a in allocs]),
    }

print(f"{'mode':<9}{'utilisation':>12}{'eMBB sat.':>11}{'URLLC sat.':>12}{'mMTC sat.':>11}")
for mode in ("static", "dynamic"):
    r = res[mode]
    print(f"{mode:<9}{100 * r['util'].mean():>11.1f}%"
          f"{100 * r['sat']['eMBB'].mean():>10.1f}%"
          f"{100 * r['sat']['URLLC'].min():>11.1f}%"   # worst case for URLLC
          f"{100 * r['sat']['mMTC'].mean():>10.1f}%")
print("(URLLC column is the WORST-case satisfaction; eMBB/mMTC are averages)")

fig, ax = plt.subplots(2, 2, figsize=(13, 8), sharex=True)
for col, mode in enumerate(("static", "dynamic")):
    ax[0, col].stackplot(hours, *[res[mode]["alloc"][n] for n in names], labels=names)
    ax[0, col].plot(hours, embb + urllc + mmtc, "k--", lw=1, label="total demand")
    ax[0, col].axhline(CAPACITY, color="red", lw=1)
    ax[0, col].set_title(f"{mode.capitalize()} slicing: allocated capacity")
    ax[0, col].set_ylabel("Mbit/s")
    ax[0, col].legend(loc="upper left", fontsize=8)
    for n in names:
        ax[1, col].plot(hours, res[mode]["sat"][n], label=n)
    ax[1, col].set_ylim(0, 1.05)
    ax[1, col].set_ylabel("demand satisfied")
    ax[1, col].set_xlabel("hour of day")
    ax[1, col].legend(fontsize=8)
    ax[1, col].grid(alpha=0.3)
save(fig, "17_slicing.png")
