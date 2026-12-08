"""Lesson 3 - TDD vs FDD: how the downlink and the uplink share the radio."""
import numpy as np
from _common import plt, save

from fiveg import duplex

FULL = 1000.0     # Mbit/s if the carrier only ever sent in one direction

print("TDD patterns on one 100 MHz carrier (30 kHz, special slot 10 D + 2 guard + 2 U):")
print(f"{'pattern':<12}{'downlink':>9}{'uplink':>8}{'guard':>7}{'DL Mbit/s':>11}{'UL Mbit/s':>11}{'DL wait':>9}{'UL wait':>9}")
rows = []
for p in duplex.PATTERNS:
    sp = duplex.symbol_split(p)
    dl, ul = duplex.tdd_rates(FULL, p)
    wd, wu = duplex.mean_wait_ms(p, 1, "D"), duplex.mean_wait_ms(p, 1, "U")
    rows.append((p, sp, dl, ul, wd, wu))
    print(f"{p:<12}{100 * sp['dl']:>8.1f}%{100 * sp['ul']:>7.1f}%{100 * sp['guard']:>6.1f}%{dl:>11.0f}{ul:>11.0f}{wd:>7.2f}ms{wu:>7.2f}ms")
print(f"FDD (two 50 MHz bands): {FULL / 2:.0f} Mbit/s each way, wait {duplex.fdd_mean_wait_ms(1):.2f} ms both ways\n")

print("Largest cell the guard period allows (round trip must fit in the silence):")
for mu in (0, 1, 3):
    for g in (1, 2, 4):
        print(f"  {15 * 2 ** mu:>3} kHz, {g} guard symbol(s): {duplex.guard_radius_km(mu, g):6.1f} km")
print("\nNeighbour cells with different patterns: share of time one sends while the other listens")
for b in ("DDDSU", "DDDDDDDSUU", "DDSUU", "DSUUU"):
    print(f"  DDDSU next to {b:<11}: {100 * duplex.conflict_fraction('DDDSU', b):5.1f}%")

fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
names = [r[0] for r in rows] + ["FDD"]
dl = [r[2] for r in rows] + [FULL / 2]
ul = [r[3] for r in rows] + [FULL / 2]
x = np.arange(len(names))
ax[0].bar(x - 0.2, dl, 0.4, label="downlink")
ax[0].bar(x + 0.2, ul, 0.4, label="uplink")
ax[0].set_xticks(x, names, rotation=15)
ax[0].set_ylabel("Mbit/s")
ax[0].set_title("Same spectrum, different splits")
ax[0].legend()
ax[0].grid(alpha=0.3, axis="y")

wd = [r[4] for r in rows] + [duplex.fdd_mean_wait_ms(1)]
wu = [r[5] for r in rows] + [duplex.fdd_mean_wait_ms(1)]
ax[1].bar(x - 0.2, wd, 0.4, label="downlink")
ax[1].bar(x + 0.2, wu, 0.4, label="uplink")
ax[1].set_xticks(x, names, rotation=15)
ax[1].set_ylabel("average wait for a chance to send [ms]")
ax[1].set_title("TDD makes packets wait for their turn")
ax[1].legend()
ax[1].grid(alpha=0.3, axis="y")

g = np.arange(1, 9)
for mu in (0, 1, 2, 3):
    ax[2].plot(g, [duplex.guard_radius_km(mu, k) for k in g], "o-", label=f"{15 * 2 ** mu} kHz")
ax[2].set_xlabel("guard symbols in the special slot")
ax[2].set_ylabel("largest cell radius [km]")
ax[2].set_title("A longer guard allows bigger cells")
ax[2].legend()
ax[2].grid(alpha=0.3)
save(fig, "03_duplexing.png")
