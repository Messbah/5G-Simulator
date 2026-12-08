"""Advanced Lesson A05 – PDSCH: data channel throughput and TBS."""
import numpy as np
from _common import plt, save

from fiveg import pdsch

print("=== MCS table 1 (selected entries) ===")
print(f"{'MCS':>4} {'Qm':>4} {'Rate':>8} {'Eff (bits/RE)':>14}")
for i in (0, 5, 10, 14, 20, 27):
    m = pdsch.mcs_table(i, 1)
    print(f"{i:>4} {m['qm']:>4} {m['target_rate']:>8.4f} {m['efficiency']:>14.4f}")

print("\n=== TBS for 25 PRBs, 1 layer ===")
for mcs in (0, 7, 14, 20, 27):
    tbs = pdsch.tbs_approximate(mcs, 25, 1)
    tp = pdsch.throughput_mbps(mcs, 25, 1, 0.5)
    print(f"  MCS {mcs:2d}: TBS={tbs:6d} bits, throughput≈{tp:.1f} Mbit/s (30 kHz SCS)")

print("\n=== RIV round-trip check ===")
for start, length in ((0, 10), (5, 20), (0, 100)):
    r = pdsch.riv(start, length, 100)
    s, l = pdsch.riv_decode(r, 100)
    print(f"  ({start},{length}) → RIV={r} → decoded ({s},{l}) {'✓' if s==start and l==length else '✗'}")

fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))

mcs_range = list(range(28))
t1_1lay = [pdsch.throughput_mbps(m, 25, 1, 0.5) for m in mcs_range]
t1_4lay = [pdsch.throughput_mbps(m, 25, 4, 0.5) for m in mcs_range]
axes[0].plot(mcs_range, t1_1lay, "o-", label="1 layer")
axes[0].plot(mcs_range, t1_4lay, "s--", label="4 layers")
axes[0].set_xlabel("MCS index"); axes[0].set_ylabel("Throughput (Mbit/s)")
axes[0].set_title("PDSCH throughput vs MCS (25 PRBs, 30 kHz)")
axes[0].legend(); axes[0].grid(alpha=0.3)

prbs = list(range(1, 101, 2))
tp_prb = [pdsch.throughput_mbps(14, p, 2, 0.5) for p in prbs]
axes[1].plot(prbs, tp_prb)
axes[1].set_xlabel("PRBs"); axes[1].set_ylabel("Throughput (Mbit/s)")
axes[1].set_title("Throughput vs allocated PRBs (MCS=14, 2 layers)")
axes[1].grid(alpha=0.3)

qm_vals = [pdsch.mcs_table(m, 1)["qm"] for m in mcs_range]
rates = [pdsch.mcs_table(m, 1)["target_rate"] for m in mcs_range]
colors = {2: "#19f5c8", 4: "#2dd4ff", 6: "#b06bff"}
bar_colors = [colors[q] for q in qm_vals]
axes[2].bar(mcs_range, rates, color=bar_colors)
axes[2].set_xlabel("MCS"); axes[2].set_ylabel("Target code rate")
axes[2].set_title("MCS table 1: code rate and modulation")
from matplotlib.patches import Patch
axes[2].legend(handles=[Patch(color=c, label=l) for c, l in
                         [("#19f5c8","QPSK"),("#2dd4ff","16QAM"),("#b06bff","64QAM")]])
axes[2].grid(alpha=0.3, axis="y")

save(fig, "23_pdsch.png")
