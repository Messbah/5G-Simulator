"""Lesson 2 - OFDM: many slow subcarriers, and the cyclic prefix that protects them."""
import numpy as np
from _common import plt, save

from fiveg import ofdm

rng = np.random.default_rng(2)
X = ofdm.random_symbols(40, 12, 4, rng)          # 40 symbols x 12 subcarriers, 16QAM
ECHO = 0.6 * np.exp(1j * 1.0)                    # echo at 60% strength
CP = ofdm.cp_fraction(1)                         # 5G normal CP: 7% of the symbol

print("Normal cyclic prefix per numerology (TS 38.211):")
for mu in range(4):
    cp = ofdm.nr_cp_us(mu)
    print(f"  {15 * 2 ** mu:>3} kHz: symbol {ofdm.useful_symbol_us(mu):6.2f} us + CP {cp:5.2f} us"
          f" -> covers echoes up to {ofdm.echo_path_m(cp):5.0f} m longer")
print(f"CP overhead: {100 * ofdm.cp_overhead(CP):.1f}% of air time (same in every numerology)\n")

delays = np.linspace(0, 0.3, 61)
evm_cp = [ofdm.run_link(X, CP, d, ECHO)["evm_db"] for d in delays]
evm_no = [ofdm.run_link(X, 0.0, d, ECHO)["evm_db"] for d in delays]

def show(db):
    return "  perfect" if db < -100 else f"{db:6.1f} dB"


print("Echo delay (share of symbol) -> error vector magnitude (lower is better):")
for d in (0.0, 0.03, 0.06, 0.08, 0.15, 0.3):
    r = ofdm.run_link(X, CP, d, ECHO)
    print(f"  delay {d:4.2f}: with CP {show(r['evm_db'])}, symbol errors {100 * ofdm.symbol_errors(r['Z'], r['X'], 4):4.1f}%"
          f" | without CP {show(ofdm.run_link(X, 0.0, d, ECHO)['evm_db'])}")

fig, ax = plt.subplots(1, 3, figsize=(15, 4.6))
ax[0].plot(delays, np.maximum(evm_cp, -60), label=f"with CP ({100 * CP:.0f}% of symbol)")
ax[0].plot(delays, np.maximum(evm_no, -60), label="without CP")
ax[0].axvline(CP, color="gray", ls=":", label="CP length")
ax[0].set_xlabel("echo delay (share of the symbol length)")
ax[0].set_ylabel("EVM [dB] (clipped at -60)")
ax[0].set_title("Echoes shorter than the CP do no harm")
ax[0].legend()
ax[0].grid(alpha=0.3)

for a, (d, title) in zip(ax[1:], ((0.05, "Echo inside the CP"), (0.15, "Echo longer than the CP"))):
    r = ofdm.run_link(X, CP, d, ECHO)
    a.scatter(r["Z"].real.ravel(), r["Z"].imag.ravel(), s=6, alpha=0.6, label="received")
    pts = ofdm.qam_points(4)
    a.scatter(pts.real, pts.imag, marker="+", s=80, c="k", label="ideal 16QAM")
    a.set_title(f"{title} (delay {d}): EVM {r['evm_db']:.0f} dB")
    a.set_aspect("equal")
    a.set_xlim(-1.8, 1.8)
    a.set_ylim(-1.8, 1.8)
    a.grid(alpha=0.3)
    a.legend(loc="upper right", fontsize=8)
save(fig, "02_ofdm.png")
