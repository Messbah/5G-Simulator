"""Advanced Lesson A01 – PRACH: preamble generation and detection."""
import numpy as np
from _common import plt, save

from fiveg import prach

# --- ZC sequence basics ---------------------------------------------------
print("=== Zadoff-Chu sequence (u=1, L=839) ===")
seq = prach.zc_sequence(1, 839)
print(f"  Length: {len(seq)}, mean |x|: {np.abs(seq).mean():.4f} (should be 1.0)")

# --- Preamble capacity per Ncs -------------------------------------------
print("\n=== Preamble capacity vs Ncs (L=839, unrestricted set) ===")
print(f"{'Ncs':>6}  {'Preambles/root':>14}")
for ncs in prach.NCS_UNRESTRICTED[1:]:   # skip 0
    cap = prach.rach_capacity(ncs, 839)
    print(f"{ncs:>6}  {cap:>14}")

# --- Detection at several SNRs --------------------------------------------
print("\n=== Preamble detection (Ncs=13, 100 trials each) ===")
print(f"{'SNR (dB)':>9}  {'Detected %':>10}  {'Avg peak dB':>12}")
for snr in (-10, -5, 0, 5, 10, 20):
    results = [prach.detect_preamble(snr, ncs=13, seed=s) for s in range(100)]
    det_pct = 100 * sum(r["detected"] for r in results) / len(results)
    avg_peak = np.mean([r["peak_db"] for r in results])
    print(f"{snr:>9}  {det_pct:>10.1f}  {avg_peak:>12.1f}")

# --- Plot -----------------------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

# Panel 1 – cross-correlation peak vs noise
snrs = np.arange(-15, 25, 1.0)
peaks = [np.mean([prach.detect_preamble(s, ncs=13, seed=k)["peak_db"]
                  for k in range(30)]) for s in snrs]
axes[0].plot(snrs, peaks, "o-", markersize=3)
axes[0].set_xlabel("SNR (dB)")
axes[0].set_ylabel("Mean cross-correlation peak (dB)")
axes[0].set_title("Higher SNR → stronger detection peak")
axes[0].grid(alpha=0.3)

# Panel 2 – preamble count vs Ncs
ncs_vals = [n for n in prach.NCS_UNRESTRICTED if n > 0]
caps = [prach.rach_capacity(n, 839) for n in ncs_vals]
axes[1].bar([str(n) for n in ncs_vals], caps, color="#19f5c8", edgecolor="black", linewidth=0.5)
axes[1].set_xlabel("Ncs (cyclic shift spacing)")
axes[1].set_ylabel("Preambles per root sequence")
axes[1].set_title("Smaller Ncs → more preambles, smaller cells")
axes[1].grid(alpha=0.3, axis="y")

save(fig, "19_prach.png")
