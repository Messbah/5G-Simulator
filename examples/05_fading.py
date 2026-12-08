"""Lesson 5 - Small-scale fading and Doppler."""
import numpy as np
from _common import plt, save

from fiveg import channel as ch
from fiveg.propagation import lin_to_db

fc = 3.5
dt = 1e-4  # 0.1 ms
n = 1500   # 150 ms
fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))

for label, speed in (("pedestrian 3 km/h", 3), ("car 120 km/h", 120)):
    fd = ch.doppler_hz(speed, fc)
    print(f"{label:>18}: Doppler {fd:6.1f} Hz, coherence time {ch.coherence_time_ms(fd):7.2f} ms")
    h = ch.clarke_fading_power(n, fd, dt, np.random.default_rng(7))
    ax[0].plot(np.arange(n) * dt * 1000, lin_to_db(h), label=f"{label} (fd={fd:.0f} Hz)")
ax[0].set_xlabel("time [ms]")
ax[0].set_ylabel("channel power [dB]")
ax[0].set_title("Faster UE = faster fading (deep fades every ~half wavelength)")
ax[0].set_ylim(-35, 10)
ax[0].legend()
ax[0].grid(alpha=0.3)

rng = np.random.default_rng(1)
for name, samples in (("Rayleigh (no LOS)", ch.rayleigh_power(100_000, rng)),
                      ("Rician K=6 dB", ch.rician_power(100_000, 6, rng)),
                      ("Rician K=12 dB", ch.rician_power(100_000, 12, rng))):
    s = np.sort(lin_to_db(samples))
    ax[1].plot(s, np.linspace(0, 1, len(s)), label=name)
    print(f"{name:>18}: 1% of the time the channel is {np.percentile(s, 1):6.1f} dB below average")
ax[1].set_xlim(-30, 8)
ax[1].set_xlabel("fading power [dB]")
ax[1].set_ylabel("CDF")
ax[1].set_title("A strong line-of-sight path removes deep fades")
ax[1].legend()
ax[1].grid(alpha=0.3)
save(fig, "05_fading.png")
