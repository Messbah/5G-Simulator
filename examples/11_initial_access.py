"""Lesson 11 - Initial access: finding the cell (beam sweep) and getting in (random access)."""
import numpy as np
from _common import plt, save

from fiveg import access

print("SSB beam sweep: gain each beam gives a phone at +10 degrees (8 beams over 120 degrees)")
g = access.ssb_gains_db(10, 8)
for i, (d, v) in enumerate(zip(access.beam_directions(8), g)):
    print(f"  beam {i}: points at {d:+6.1f} deg -> {v:+6.1f} dBi{'   <- best' if i == int(np.argmax(g)) else ''}")
print(f"One sweep takes {access.sweep_duration_ms(8, 1):.1f} ms (8 beams, 30 kHz); it repeats every {access.SSB_PERIOD_MS:.0f} ms,"
      f" so a phone waits {access.mean_sync_wait_ms():.0f} ms on average to hear it.\n")

print("Chance my preamble is unique (64 preambles):")
for k in (2, 10, 30, 64, 100):
    print(f"  {k:>3} phones trying at once: {100 * access.unique_preamble_prob(k):5.1f}%")

print("\nAll phones try to connect at once (e.g. after a power cut):")
print(f"{'phones':>7}{'connected':>11}{'failures from collisions':>26}{'avg attempts':>14}{'avg delay':>11}{'95% within':>12}")
crowd = [5, 20, 50, 100, 200]
res = [access.simulate_rach(k, runs=150) for k in crowd]
for k, r in zip(crowd, res):
    print(f"{k:>7}{100 * r['success']:>10.1f}%{100 * r['collision_share']:>25.0f}%{r['mean_attempts']:>14.2f}"
          f"{r['mean_delay_ms']:>9.0f}ms{r['p95_delay_ms']:>10.0f}ms")
print("\nA weak phone (starts 4 dB too quiet), with and without power ramping:")
for ramp in (0, 2, 4):
    r = access.simulate_rach(5, start_margin_db=-4, ramp_db=ramp, runs=200)
    print(f"  ramp {ramp} dB per try: connected {100 * r['success']:5.1f}%, avg attempts {r['mean_attempts']:.2f}")

fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
ang = np.linspace(-60, 60, 241)
for i in range(8):
    ax[0].plot(ang, [access.ssb_gains_db(a, 8)[i] for a in ang], lw=1.2)
ax[0].set_ylim(-20, 11)
ax[0].set_xlabel("phone direction [deg]")
ax[0].set_ylabel("gain [dBi]")
ax[0].set_title("8 SSB beams cover the sector")
ax[0].grid(alpha=0.3)
k = np.arange(1, 201)
for n in (32, 64, 128):
    ax[1].plot(k, [100 * access.unique_preamble_prob(int(x), n) for x in k], label=f"{n} preambles")
ax[1].set_xlabel("phones trying at the same occasion")
ax[1].set_ylabel("chance of no collision [%]")
ax[1].set_title("More phones, more collisions")
ax[1].legend()
ax[1].grid(alpha=0.3)
ax[2].plot(crowd, [r["mean_delay_ms"] for r in res], "o-", label="average")
ax[2].plot(crowd, [r["p95_delay_ms"] for r in res], "s--", label="95% of phones")
ax[2].set_xlabel("phones connecting at once")
ax[2].set_ylabel("time to get a preamble through [ms]")
ax[2].set_title("A crowd slows everyone down")
ax[2].legend()
ax[2].grid(alpha=0.3)
save(fig, "11_initial_access.png")
