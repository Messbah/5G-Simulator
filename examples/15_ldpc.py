"""Lesson 15 - LDPC channel coding: the real code behind 5G data and HARQ."""
import numpy as np
from _common import plt, save

from fiveg import ldpc as L

print("A small real LDPC code: 3 parity checks over 7 bits.")
print("Parity-check matrix H (each row = bits that must XOR to 0):")
for row in L.H_SMALL:
    print("  " + " ".join(str(b) for b in row))
cws = [np.array([(b >> i) & 1 for i in range(7)]) for b in range(128)
       if L.is_codeword(L.H_SMALL, [(b >> i) & 1 for i in range(7)])]
print(f"{len(cws)} valid codewords out of 128 bit patterns.\n")

cw = cws[5]
print(f"Send codeword {cw}. Flip one bit and let the bit-flipping decoder repair it:")
for e in range(4):
    r = cw.copy(); r[e] ^= 1
    dec, iters, ok, _ = L.bit_flip_decode(L.H_SMALL, r)
    print(f"  bit {e} flipped -> fixed in {iters} step(s): {'yes' if np.array_equal(dec, cw) else 'no'}")

print("\nShannon limit and coding gain by code rate (what the real 5G LDPC gets near):")
print(f"{'rate':>6}{'Shannon limit':>16}{'coding gain at BLER 1e-3':>26}")
for r in (1 / 3, 1 / 2, 2 / 3, 0.8, 0.92):
    print(f"{r:>6.2f}{L.shannon_limit_db(r):>13.1f} dB{L.coding_gain_db(r):>22.1f} dB")

print("\nRedundancy versions (HARQ, Lesson 14) are windows of the circular buffer:")
for rv in L.RV_ORDER:
    print(f"  RV {rv}: starts at buffer position {L.circular_buffer_bits(12, rv, 1)[0]} of 12")

fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
snr = np.linspace(-6, 14, 400)
for r, c in ((1 / 3, "#16a34a"), (1 / 2, "#2563eb"), (0.8, "#ef4444")):
    ax[0].semilogy(snr, np.maximum(L.waterfall_bler(snr, r), 1e-6), color=c, label=f"rate {r:.2f}")
    ax[0].axvline(L.shannon_limit_db(r), color=c, ls=":", lw=1)
ax[0].set_ylim(1e-5, 1)
ax[0].set_xlabel("SNR [dB]")
ax[0].set_ylabel("block error rate")
ax[0].set_title("The waterfall (dotted = Shannon limit)")
ax[0].legend(fontsize=8)
ax[0].grid(alpha=0.3, which="both")

rates = np.linspace(0.1, 0.95, 40)
ax[1].plot(rates, [L.shannon_limit_db(r) for r in rates], label="Shannon limit")
ax[1].plot(rates, [L.coding_gain_db(r) for r in rates], label="coding gain vs uncoded")
ax[1].set_xlabel("code rate")
ax[1].set_ylabel("dB")
ax[1].set_title("Lower rate = more protection")
ax[1].legend(fontsize=8)
ax[1].grid(alpha=0.3)

# redundancy versions filling the circular buffer
n = 24
ax[2].set_xlim(0, n)
ax[2].set_ylim(0, 4)
for k, rv in enumerate(L.RV_ORDER):
    bits = L.circular_buffer_bits(n, rv, n // 2)
    for b in bits:
        ax[2].add_patch(plt.Rectangle((b, 3 - k), 0.9, 0.8, color=["#16a34a", "#2563eb", "#f59e0b", "#ef4444"][k]))
    ax[2].text(-0.5, 3.4 - k, f"RV {rv}", ha="right", va="center", fontsize=9)
ax[2].set_xlabel("position in the coded-bit circular buffer")
ax[2].set_yticks([])
ax[2].set_title("Each retransmission sends a different window")
save(fig, "15_ldpc.png")
