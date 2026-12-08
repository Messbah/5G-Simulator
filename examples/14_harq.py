"""Lesson 14 - Error correction and HARQ: fixing errors, and asking again cleverly."""
import numpy as np
from _common import plt, save

from fiveg import harq

print("Hamming(7,4): 4 data bits become 7 sent bits (code rate 4/7).")
d = [1, 0, 1, 1]
c = harq.hamming_encode(d)
bad = c.copy()
bad[4] ^= 1
fixed, pos = harq.hamming_decode(bad)
print(f"  data {d} -> sent {c} -> received {bad} (bit 5 flipped) -> decoded {fixed}, fixed bit {pos}")
print("\nChance a 4-bit block is wrong:")
for p in (0.01, 0.05, 0.1):
    print(f"  bit error {100 * p:>4.0f}%: without coding {100 * harq.uncoded_block_error(p):5.1f}%"
          f" | with Hamming {100 * harq.hamming_block_error(p):5.1f}%")

CQI = 8   # 16QAM, needs 8.1 dB for 10% block errors
print(f"\nHARQ with CQI {CQI} (16QAM), up to 4 transmissions, no fading:")
print(f"{'SINR':>6} {'combining':<12}{'1st try':>8}{'2nd':>7}{'3rd':>7}{'4th':>7}{'lost':>8}{'avg tries':>10}")
for s in (8.1, 5.0, 2.0):
    for m in harq.MODES:
        r = harq.simulate(s, CQI, m, 4, fading=False, n=40000)
        b = r["by_tx"]
        print(f"{s:>5}dB {m:<12}{100 * b[0]:>7.1f}%{100 * b[1]:>6.1f}%{100 * b[2]:>6.1f}%{100 * b[3]:>6.1f}%"
              f"{100 * r['lost']:>7.2f}%{r['mean_tx']:>10.2f}")

sinr = np.arange(-2, 14, 0.5)
fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
p = np.linspace(0, 0.2, 100)
ax[0].plot(100 * p, 100 * harq.uncoded_block_error(p), label="4 bits, no coding")
ax[0].plot(100 * p, 100 * harq.hamming_block_error(p), label="Hamming(7,4)")
ax[0].set_xlabel("chance one bit is flipped [%]")
ax[0].set_ylabel("chance the block is wrong [%]")
ax[0].set_title("Extra bits let the receiver fix errors")
ax[0].legend()
ax[0].grid(alpha=0.3)
for m, ls in zip(harq.MODES, ("-", "--", ":")):
    res = [harq.simulate(s, CQI, m, 4, fading=False, n=8000) for s in sinr]
    ax[1].semilogy(sinr, [max(r["lost"], 1e-4) for r in res], ls, label=m)
    ax[2].plot(sinr, [r["efficiency"] for r in res], ls, label=m)
ax[1].set_xlabel("SINR [dB]")
ax[1].set_ylabel("blocks lost after 4 tries")
ax[1].set_title("Combining rescues weak links")
ax[1].legend()
ax[1].grid(alpha=0.3, which="both")
ax[2].set_xlabel("SINR [dB]")
ax[2].set_ylabel("useful bits per resource element")
ax[2].set_title("Data delivered, counting the retries")
ax[2].legend()
ax[2].grid(alpha=0.3)
save(fig, "14_harq.png")
