"""Lesson 4 - Path loss, link budget and why mmWave needs small cells."""
import numpy as np
from _common import plt, save

from fiveg import propagation as pr

d = np.logspace(1, 3.5, 200)  # 10 m .. ~3 km

fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
for f in (0.7, 3.5, 28.0):
    ax[0].semilogx(d, pr.fspl_db(d, f), label=f"free space {f} GHz")
ax[0].set_title("Free-space path loss: +20 dB per decade, +frequency = +loss")
ax[0].set_xlabel("distance [m]")
ax[0].set_ylabel("path loss [dB]")
ax[0].legend()
ax[0].grid(alpha=0.3, which="both")

ax[1].semilogx(d, pr.uma_path_loss_db(d, 3.5, True), label="UMa LOS")
ax[1].semilogx(d, pr.uma_path_loss_db(d, 3.5, False), label="UMa NLOS")
ax[1].semilogx(d, pr.fspl_db(d, 3.5), "--", color="gray", label="free space")
ax2 = ax[1].twinx()
ax2.plot(d, pr.los_probability_uma(d), color="green", alpha=0.5, label="P(LOS)")
ax2.set_ylabel("LOS probability")
ax[1].set_title("3.5 GHz urban macro (3GPP 38.901)")
ax[1].set_xlabel("distance [m]")
ax[1].set_ylabel("path loss [dB]")
ax[1].legend(loc="upper left")
ax[1].grid(alpha=0.3, which="both")
save(fig, "04_path_loss.png")

# Link budget: how far can a 43 dBm / 15 dBi base station reach?
noise = pr.thermal_noise_dbm(100e6, 7.0)
print(f"Noise floor over 100 MHz (NF 7 dB): {noise:.1f} dBm")
min_rx = noise + 10.0  # need 10 dB SNR for a decent modulation
print(f"Required received power for 10 dB SNR: {min_rx:.1f} dBm\n")
print("Maximum range (43 dBm + 15 dBi gain), urban NLOS model:")
for f in (0.7, 3.5, 28.0):
    r = pr.max_range_m(43.0, min_rx, f, model="uma_nlos", gains_db=15.0)
    print(f"  {f:>5} GHz: {r:7.0f} m")
