"""Advanced Lesson A02 – NR baseband chain: from bits to OFDM symbols."""
import numpy as np
from _common import plt, save

from fiveg import baseband

# --- CRC ------------------------------------------------------------------
print("=== CRC-24A ===")
bits = np.array([1, 0, 1, 1, 0, 0, 1, 0] * 10, dtype=np.uint8)
crc = baseband.crc24a(bits)
print(f"  Input: {len(bits)} bits, CRC: {crc.tolist()}")

# --- Base graph selection ------------------------------------------------
print("\n=== Base graph selection ===")
for tbs, r in [(100, 0.3), (500, 0.5), (1000, 0.75), (5000, 0.9)]:
    bg = baseband.select_base_graph(tbs, r)
    seg = baseband.segment_transport_block(tbs, bg)
    z = baseband.lifting_size(seg["K"], bg)
    print(f"  TBS={tbs:5d} bits, R={r}: BG{bg}, C={seg['C']}, K={seg['K']}, Z={z}")

# --- QAM power check -----------------------------------------------------
print("\n=== QAM mean symbol power (should ≈ 1.0) ===")
rng = np.random.default_rng(42)
for qm in (2, 4, 6, 8):
    bits = rng.integers(0, 2, 6000, dtype=np.uint8)
    syms = baseband.qam_symbols(bits[:len(bits) - len(bits) % qm], qm)
    pwr = np.mean(np.abs(syms) ** 2)
    print(f"  {baseband._QM_VALUES[qm]:8s} (Qm={qm}): mean power = {pwr:.4f}")

# --- OFDM modulation -----------------------------------------------------
print("\n=== OFDM (N_FFT=128, CP=9) ===")
syms = rng.standard_normal(64) + 1j * rng.standard_normal(64)
ofdm = baseband.ofdm_modulate(syms, 128, 9)
print(f"  Input symbols: {len(syms)}, time-domain samples: {len(ofdm)}")

# --- Plot ----------------------------------------------------------------
fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))

# Panel 1: "production line" bytes through each stage
tbs = 2048
bg = baseband.select_base_graph(tbs, 0.5)
seg = baseband.segment_transport_block(tbs, bg)
qm = 6
n_re = 25 * 12 * 12  # 25 PRBs, 12 subcarriers, 12 data symbols
rm = baseband.rate_match(n_re, 1, qm, 0.5)
stages = ["TB", "TB+CRC", "LDPC out", "Rate matched", "QAM symbols"]
sizes = [tbs, tbs + 24, seg["K"] * seg["C"], rm["bits_per_slot"], rm["bits_per_slot"] // qm]
colors = ["#19f5c8", "#2dd4ff", "#b06bff", "#ffd166", "#ff5d7a"]
axes[0].barh(stages, sizes, color=colors)
axes[0].set_xlabel("Bits (symbols for last stage)")
axes[0].set_title("Production line: data grows then shrinks")
axes[0].grid(alpha=0.3, axis="x")

# Panel 2: QAM constellation (64QAM)
bits64 = rng.integers(0, 2, 6 * 64, dtype=np.uint8)
syms64 = baseband.qam_symbols(bits64, 6)
axes[1].scatter(syms64.real, syms64.imag, s=6, c="#19f5c8", alpha=0.6)
axes[1].set_aspect("equal")
axes[1].set_title("64QAM constellation")
axes[1].set_xlabel("I"); axes[1].set_ylabel("Q")
axes[1].grid(alpha=0.2)

# Panel 3: OFDM time-domain magnitude
t = np.arange(len(ofdm))
axes[2].plot(t, np.abs(ofdm))
axes[2].axvspan(0, 9, color="#b06bff", alpha=0.3, label="Cyclic prefix")
axes[2].set_xlabel("Sample")
axes[2].set_title("OFDM symbol time domain")
axes[2].legend()
axes[2].grid(alpha=0.3)

save(fig, "20_baseband.png")
