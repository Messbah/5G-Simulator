"""Lesson 18 - Latency and reliability for URLLC."""
import numpy as np
from _common import plt, save

from fiveg import latency

TARGET_MS = 1.0

fig, ax = plt.subplots(1, 3, figsize=(17, 4.8))

# 1) Where does the time go? stacked components per numerology
parts = ["alignment", "transmission", "processing", "harq", "transport"]
labels, data = [], {p: [] for p in parts}
for mu in range(4):
    for sym, tag in ((14, "slot"), (2, "mini")):
        b = latency.latency_breakdown_ms(mu, symbols=sym, retx=1)
        labels.append(f"mu{mu}\n{tag}")
        for p in parts:
            data[p].append(b[p])
bottom = np.zeros(len(labels))
for p in parts:
    ax[0].bar(labels, data[p], bottom=bottom, label=p)
    bottom += np.array(data[p])
ax[0].axhline(TARGET_MS, color="red", ls="--")
ax[0].set_ylabel("average one-way latency [ms] (1 retransmission)")
ax[0].set_title("Latency budget: higher mu + mini-slots help")
ax[0].legend(fontsize=8)

# 2) Reliability needs retransmissions
for retx in (0, 1, 2, 3):
    s = latency.latency_samples_ms(1, 0.1, n=200_000, max_retx=retx)
    delivered = np.isfinite(s)
    print(f"mu=1, BLER 10%, max retx {retx}: reliability {100 * delivered.mean():8.4f}%, "
          f"99th pct latency {np.percentile(s[delivered], 99):5.2f} ms")
    ax[1].plot(np.sort(s[delivered]), np.arange(delivered.sum()) / len(s), label=f"max retx {retx}")
ax[1].axvline(TARGET_MS, color="red", ls="--")
ax[1].set_xlabel("latency [ms]")
ax[1].set_ylabel("CDF (fraction delivered)")
ax[1].set_title("eMBB-style config (30 kHz, 14 symbols, BLER 10%)")
ax[1].legend()
ax[1].grid(alpha=0.3)

# 3) eMBB profile vs URLLC profile against the 1 ms target
configs = [
    ("eMBB: mu=1, slot, BLER 10%, 3 retx", dict(mu=1, bler=0.1, symbols=14, max_retx=3)),
    ("URLLC: mu=3, 2-symbol mini-slot, BLER 0.1%, 1 retx",
     dict(mu=3, bler=1e-3, symbols=2, max_retx=1, harq_rtt_slots=4)),
]
print(f"\nShare of packets delivered within {TARGET_MS} ms:")
for name, kw in configs:
    s = latency.latency_samples_ms(n=300_000, **kw)
    ok = np.mean(s <= TARGET_MS)
    print(f"  {name:<52} {100 * ok:9.4f}%")
    fin = np.sort(s[np.isfinite(s)])
    ax[2].plot(fin, np.arange(len(fin)) / len(s), label=name)
ax[2].axvline(TARGET_MS, color="red", ls="--", label="1 ms target")
ax[2].set_xlim(0, 4)
ax[2].set_xlabel("latency [ms]")
ax[2].set_title("Meeting a 1 ms target needs a URLLC configuration")
ax[2].legend(fontsize=8, loc="lower right")
ax[2].grid(alpha=0.3)
save(fig, "18_latency_urllc.png")
