"""Advanced Lesson A07 – PUCCH: uplink control formats and capacity."""
import numpy as np
from _common import plt, save

from fiveg import pucch

print("=== Format selection ===")
for bits in (1, 2, 5, 11, 100):
    for syms in (2, 10):
        fmt = pucch.select_format(bits, syms)
        print(f"  {bits:4d} UCI bits, {syms:2d} symbols → Format {fmt}")

print("\n=== Multiplexing capacity per format ===")
for f in range(5):
    print(f"  Format {f}: up to {pucch.multiplexing_capacity(f)} UEs")

print("\n=== Format 2 PRBs needed ===")
for bits in (1, 5, 11, 22, 44):
    print(f"  {bits:3d} UCI bits → {pucch.format2_prbs(bits)} PRBs")

fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

snrs = np.arange(-15, 25, 0.5)
for fmt, ls in zip(range(5), ("-", "--", ":", "-.", (0, (3, 1, 1, 1)))):
    prob = [pucch.detection_prob(s, 2, fmt) for s in snrs]
    axes[0].plot(snrs, prob, ls=ls, label=f"Fmt {fmt}")
axes[0].set_xlabel("SNR (dB)"); axes[0].set_ylabel("Detection probability")
axes[0].set_title("PUCCH detection vs SNR (2 UCI bits)")
axes[0].legend(); axes[0].grid(alpha=0.3)

syms_range = list(range(1, 15))
for fmt, ls in zip((0, 1, 2, 3), ("-o", "--s", ":^", "-.x")):
    cap = []
    for n_sym in syms_range:
        b = pucch.harq_ack_capacity(fmt, n_sym, 1)
        cap.append(b)
    axes[1].plot(syms_range, cap, ls, label=f"Fmt {fmt}")
axes[1].set_xlabel("PUCCH symbols"); axes[1].set_ylabel("Max HARQ-ACK bits")
axes[1].set_title("UCI capacity by format and length")
axes[1].legend(); axes[1].grid(alpha=0.3)

save(fig, "25_pucch.png")
