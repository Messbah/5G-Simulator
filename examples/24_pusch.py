"""Advanced Lesson A06 – PUSCH: uplink power control and waveform choice."""
import numpy as np
from _common import plt, save

from fiveg import pusch

print("=== DFT-s-OFDM validity ===")
for m in (12, 24, 36, 48, 72, 96, 11, 13, 100):
    print(f"  M_sc={m:4d}: DFT-s-OFDM valid={pusch.is_dfts_ofdm_valid(m)}")

print("\n=== PAPR comparison ===")
for wf in ("cp_ofdm", "dfts_ofdm"):
    print(f"  {wf}: PAPR = {pusch.papr_db(wf):.1f} dB")

print("\n=== Power control (P0=−80 dBm, 25 PRBs) ===")
print(f"{'PL (dB)':>8} {'P_tx (dBm)':>12}")
for pl in range(80, 180, 10):
    p = pusch.pusch_power_dbm(-80.0, pl, 25)
    print(f"{pl:>8} {p:>12.1f}")

fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))

pl_range = np.arange(70, 175, 1.0)
for m_prb, ls in zip((1, 10, 25, 100), ("-", "--", ":", "-.")):
    p = [pusch.pusch_power_dbm(-80.0, pl, m_prb) for pl in pl_range]
    axes[0].plot(pl_range, p, ls=ls, label=f"{m_prb} PRBs")
axes[0].axhline(23, color="red", ls="--", label="P_max=23 dBm")
axes[0].set_xlabel("Path loss (dB)"); axes[0].set_ylabel("Tx power (dBm)")
axes[0].set_title("PUSCH open-loop power control"); axes[0].legend(); axes[0].grid(alpha=0.3)

wf = ["CP-OFDM", "DFT-s-OFDM"]
papr = [pusch.papr_db("cp_ofdm"), pusch.papr_db("dfts_ofdm")]
axes[1].bar(wf, papr, color=["#b06bff", "#19f5c8"])
axes[1].set_ylabel("Typical PAPR (dB)"); axes[1].set_title("Waveform PAPR comparison")
axes[1].grid(alpha=0.3, axis="y")
for i, v in enumerate(papr):
    axes[1].text(i, v + 0.1, f"{v:.0f} dB", ha="center")

prbs_narrow = list(range(1, 51, 2))
gain = [pusch.coverage_gain_db(100, p) for p in prbs_narrow]
axes[2].plot(prbs_narrow, gain)
axes[2].axhline(0, color="gray", ls="--")
axes[2].set_xlabel("Narrow allocation (PRBs)")
axes[2].set_ylabel("Coverage gain vs 100 PRBs (dB)")
axes[2].set_title("Narrower BW → higher power density")
axes[2].grid(alpha=0.3)

save(fig, "24_pusch.png")
