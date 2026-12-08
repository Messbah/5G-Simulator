"""Advanced Lesson A03 – Reference signals: how the radio measures itself."""
import numpy as np
from _common import plt, save

from fiveg import refsig

# --- PSS / SSS ------------------------------------------------------------
print("=== Synchronisation sequences ===")
pss0 = refsig.pss_sequence(0)
print(f"  PSS(N_ID_2=0): length={len(pss0)}, |x|_mean={np.abs(pss0).mean():.4f}")
for n2 in (0, 1, 2):
    for n1 in (0, 10):
        cid = refsig.cell_id(n1, n2)
        print(f"  cell_id(N_ID_1={n1}, N_ID_2={n2}) = {cid}")

# --- DM-RS positions ------------------------------------------------------
print("\n=== DM-RS symbol positions ===")
for mt in ("A", "B"):
    for ns in (7, 14):
        pos = refsig.dmrs_positions(mt, ns)
        print(f"  Mapping {mt}, {ns} symbols: DM-RS at {pos}")

# --- CSI-RS overhead ------------------------------------------------------
print("\n=== CSI-RS RE overhead ===")
for density in (1, 3):
    for n_prb in (25, 52, 100):
        re = refsig.csi_rs_re_count(density, n_prb)
        print(f"  density={density}, {n_prb} PRBs: {re} REs ({100*re/(n_prb*168):.1f}% overhead)")

# --- PT-RS thresholds -----------------------------------------------------
print("\n=== PT-RS decision ===")
for qm in (2, 4, 6, 8):
    for bw in (12, 25, 52):
        r = refsig.ptrs_threshold(qm, bw)
        print(f"  Qm={qm}, {bw} PRBs: use_ptrs={r['use_ptrs']}, K={r['K_ptrs']}, L={r['L_ptrs']}")

# --- Plot -----------------------------------------------------------------
fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))

# Panel 1: PSS/SSS in frequency (magnitude)
axes[0].stem(np.abs(refsig.pss_sequence(0)), markerfmt="C0.", basefmt=" ", linefmt="C0-")
axes[0].set_title("PSS magnitude (N_ID_2=0)")
axes[0].set_xlabel("Subcarrier index")
axes[0].set_ylabel("|x|")
axes[0].set_ylim(0, 1.5)

# Panel 2: Resource grid showing DM-RS / data RE counts
prb_counts = [1, 10, 25, 52, 100]
dmrs_re = [refsig.csi_rs_re_count(1, p) for p in prb_counts]
data_re = [p * (168 - 6) for p in prb_counts]  # 6 DM-RS REs per PRB (type1 mapA)
x = np.arange(len(prb_counts))
axes[1].bar(x, data_re, label="Data REs", color="#19f5c8")
axes[1].bar(x, [6 * p for p in prb_counts], bottom=data_re, label="DM-RS REs", color="#b06bff")
axes[1].set_xticks(x); axes[1].set_xticklabels([str(p) for p in prb_counts])
axes[1].set_xlabel("PRBs"); axes[1].set_ylabel("REs per slot")
axes[1].set_title("DM-RS vs data RE split (Type 1, mapping A)")
axes[1].legend()

# Panel 3: CSI-RS density comparison
axes[2].plot(prb_counts, [refsig.csi_rs_re_count(1, p) / (p * 168) * 100 for p in prb_counts],
             "o-", label="density=1")
axes[2].plot(prb_counts, [refsig.csi_rs_re_count(3, p) / (p * 168) * 100 for p in prb_counts],
             "s-", label="density=3")
axes[2].set_xlabel("PRBs"); axes[2].set_ylabel("Overhead %")
axes[2].set_title("CSI-RS overhead (constant fraction)"); axes[2].legend()
axes[2].grid(alpha=0.3)

save(fig, "21_refsig.png")
