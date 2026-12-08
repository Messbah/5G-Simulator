"""Lesson 16 - The 5G core network: signalling, data sessions and edge computing."""
from _common import plt, save

from fiveg import corenet

print("Network functions:")
for k, v in corenet.FUNCTIONS.items():
    print(f"  {k:<5} {v}")

print("\nSignalling procedures (core 300 km away, radio hop 2 ms, 1 ms processing per core hop):")
for name in corenet.PROCEDURES:
    print(f"  {name:<16} {len(corenet.procedure_steps(name)):>2} messages, {corenet.procedure_time_ms(name):5.1f} ms")
print("\nRegistration, step by step:")
for i, (a, b, m) in enumerate(corenet.procedure_steps("registration"), 1):
    print(f"  {i:>2}. {a:>4} -> {b:<4} {m}")

print("\nPing time (phone -> server -> phone) by where the UPF and the server are:")
places = [("edge, next to the base station", 5), ("regional data centre", 100),
          ("national data centre", 600), ("another country", 1500)]
for label, km in places:
    print(f"  {label:<32} {km:>5} km: {corenet.user_plane_rtt_ms(km):5.1f} ms")
print(f"Moving the UPF from 600 km to the edge saves {corenet.edge_saving_ms(600):.1f} ms per round trip.")

print("\nQuality of service classes (5QI):")
for q in corenet.QOS:
    print(f"  5QI {q['5qi']:>3}: {q['type']:<20} delay budget {q['delay_ms']:>4} ms, errors < {q['error_rate']:.0e}  ({q['use']})")

fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
names = list(corenet.PROCEDURES)
for km, ls in ((50, "-"), (300, "--"), (1000, ":")):
    ax[0].plot(names, [corenet.procedure_time_ms(n, km) for n in names], "o" + ls, label=f"core {km} km away")
ax[0].set_ylabel("time [ms]")
ax[0].set_title("Signalling takes many round trips")
ax[0].legend()
ax[0].grid(alpha=0.3)
km = list(range(0, 1601, 50))
ax[1].plot(km, [corenet.user_plane_rtt_ms(k) for k in km])
ax[1].axhline(10, color="red", ls=":", label="10 ms (factory automation budget)")
ax[1].set_xlabel("fibre distance to the UPF / server [km]")
ax[1].set_ylabel("ping time [ms]")
ax[1].set_title("Distance adds latency: edge computing helps")
ax[1].legend()
ax[1].grid(alpha=0.3)
q = sorted(corenet.QOS, key=lambda x: x["delay_ms"])
ax[2].barh([f"5QI {x['5qi']}: {x['use']}" for x in q], [x["delay_ms"] for x in q])
ax[2].set_xscale("log")
ax[2].set_xlabel("delay budget [ms]")
ax[2].set_title("Different flows, different promises")
save(fig, "16_core_network.png")
