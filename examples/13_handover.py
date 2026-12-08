"""Lesson 13 - Mobility: A3 handover, hysteresis and time-to-trigger."""
import numpy as np
from _common import plt, save

from fiveg import mobility

settings = [
    ("No protection (hys 0 dB, TTT 0)", dict(hysteresis_db=0.0, ttt_s=0.0)),
    ("Typical (hys 2 dB, TTT 160 ms)", dict(hysteresis_db=2.0, ttt_s=0.16)),
    ("Conservative (hys 5 dB, TTT 480 ms)", dict(hysteresis_db=5.0, ttt_s=0.48)),
]
common = dict(round_trip=True, speed_kmh=60.0, seed=11)

fig, ax = plt.subplots(len(settings), 1, figsize=(11, 9), sharex=True)
for a, (name, kw) in zip(ax, settings):
    r = mobility.simulate_handover(**common, **kw)
    a.plot(r.time_s, r.rsrp_dbm[0], label="cell A RSRP", alpha=0.8)
    a.plot(r.time_s, r.rsrp_dbm[1], label="cell B RSRP", alpha=0.8)
    for t_ho, _, _ in r.handovers:
        a.axvline(t_ho, color="red", ls="--", alpha=0.6)
    a.set_ylabel("RSRP [dBm]")
    a.set_title(f"{name}: {r.n_handovers} handovers, {r.ping_pongs} ping-pongs (red = handover)")
    a.legend(loc="upper right")
    a.grid(alpha=0.3)
ax[-1].set_xlabel("time [s]  (UE drives A -> B -> A)")
save(fig, "13_handover.png")

print("Average over 40 random shadowing realisations (round trip, 60 km/h):")
print(f"{'setting':<38}{'handovers':>10}{'ping-pongs':>12}{'outage %':>10}")
for name, kw in settings:
    runs = [mobility.simulate_handover(round_trip=True, speed_kmh=60.0, seed=s, **kw)
            for s in range(40)]
    print(f"{name:<38}{np.mean([r.n_handovers for r in runs]):>10.2f}"
          f"{np.mean([r.ping_pongs for r in runs]):>12.2f}"
          f"{100 * np.mean([r.outage_fraction for r in runs]):>10.2f}")

print("\nToo much hysteresis is also bad: the UE clings to a weak cell (late handover).")
for hys in (2, 6, 10, 14):
    runs = [mobility.simulate_handover(round_trip=True, speed_kmh=60.0, seed=s,
                                       hysteresis_db=hys, ttt_s=0.32) for s in range(40)]
    print(f"  hysteresis {hys:>2} dB: mean SINR {np.mean([r.sinr_db.mean() for r in runs]):5.2f} dB, "
          f"{np.mean([r.n_handovers for r in runs]):.2f} handovers")
