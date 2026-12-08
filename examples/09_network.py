"""Lesson 9 - A multi-cell network: coverage, interference and user throughput."""
import numpy as np
from _common import plt, save

from fiveg import network

rng = np.random.default_rng(3)
net = network.Network(network.hex_sites(2, 500), carrier_ghz=3.5, bandwidth_mhz=100)
print(f"{net.n_sites} sites, 500 m inter-site distance, noise floor {net.noise_dbm:.1f} dBm")

xs, ys, grid = network.sinr_map(net, 1300, 160)
ues = network.drop_ues(300, 600, rng)  # only the inner area, avoids edge effects
res = network.evaluate(net, ues, rng)

fig, ax = plt.subplots(1, 3, figsize=(16, 4.8))
im = ax[0].imshow(grid, extent=(xs[0], xs[-1], ys[0], ys[-1]), origin="lower",
                  cmap="RdYlGn", vmin=-10, vmax=30)
ax[0].scatter(net.sites[:, 0], net.sites[:, 1], c="k", marker="^", s=40)
fig.colorbar(im, ax=ax[0], label="SINR [dB]")
ax[0].set_title("Best-server SINR map (black = base stations)")

s = np.sort(res["sinr_db"])
ax[1].plot(s, np.linspace(0, 1, len(s)))
ax[1].set_xlabel("UE SINR [dB]")
ax[1].set_ylabel("CDF")
ax[1].set_title("SINR distribution of 300 UEs")
ax[1].grid(alpha=0.3)

r = np.sort(res["rate_mbps"])
ax[2].plot(r, np.linspace(0, 1, len(r)))
ax[2].set_xlabel("UE throughput [Mbit/s]")
ax[2].set_title("Throughput (cell PRBs shared equally)")
ax[2].grid(alpha=0.3)
save(fig, "09_network.png")

print(f"SINR      : median {np.median(res['sinr_db']):5.1f} dB, 5th pct {np.percentile(res['sinr_db'], 5):5.1f} dB")
print(f"Throughput: median {np.median(res['rate_mbps']):6.1f} Mbit/s, "
      f"cell-edge (5th pct) {np.percentile(res['rate_mbps'], 5):6.1f} Mbit/s")
print(f"Users per cell: max {res['cell_load'].max()}, mean {res['cell_load'][res['cell_load'] > 0].mean():.1f}")

print("\nEffect of network density (same 300 UEs, same area):")
for isd in (250, 500, 1000):
    n2 = network.Network(network.hex_sites(2, isd))
    r2 = network.evaluate(n2, ues, np.random.default_rng(3))
    print(f"  ISD {isd:>4} m: median {np.median(r2['rate_mbps']):7.1f} Mbit/s, "
          f"5th pct {np.percentile(r2['rate_mbps'], 5):6.1f} Mbit/s")
