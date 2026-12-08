"""Advanced Lesson A04 – PDCCH: blind decoding and DCI formats."""
import numpy as np
from _common import plt, save

from fiveg import pdcch

print("=== CORESET size and CCE count ===")
for rb in (6, 24, 48, 96):
    for sym in (1, 2, 3):
        n = pdcch.cce_count(rb, sym)
        bd = pdcch.total_blind_decodes(rb, sym)
        print(f"  {rb} RBs × {sym} sym → {n} CCEs, {bd} blind decodes/slot")

print("\n=== DCI sizes and polar codeword lengths ===")
for fmt in ("0_0", "1_0", "1_1", "2_0"):
    bits = pdcch.dci_payload_bits(fmt)
    enc = pdcch.polar_encoded_length(bits)
    print(f"  DCI {fmt}: {bits} bits → polar code length {enc} bits")

print("\n=== False-alarm probability ===")
for n_cand in (8, 44, 88):
    fa = pdcch.blind_decode_false_alarm(n_cand)
    print(f"  {n_cand} candidates: P_FA = {fa:.2e}")

# Plot
fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

snrs = np.arange(-15, 25, 0.5)
for al, ls in zip((1, 2, 4, 8, 16), ("-", "--", ":", "-.", (0, (3, 1, 1, 1)))):
    prob = [pdcch.decode_success_prob(s, al) for s in snrs]
    axes[0].plot(snrs, prob, ls=ls, label=f"AL={al}")
axes[0].set_xlabel("SNR (dB)"); axes[0].set_ylabel("Detection probability")
axes[0].set_title("Higher AL → better coverage (more CCEs used)")
axes[0].legend(); axes[0].grid(alpha=0.3)

coreset_rbs = [6, 12, 24, 48, 96]
cces = [pdcch.cce_count(r, 1) for r in coreset_rbs]
axes[1].bar([str(r) for r in coreset_rbs], cces, color="#19f5c8")
axes[1].set_xlabel("CORESET size (RBs, 1 symbol)")
axes[1].set_ylabel("Available CCEs")
axes[1].set_title("Larger CORESET → more DCI candidates")
axes[1].grid(alpha=0.3, axis="y")

save(fig, "22_pdcch.png")
