# Lesson 9 - Cellular networks: coverage, interference, capacity

**Level:** intermediate | **Run:** `python examples/09_network.py` | **Code:** `fiveg/network.py`

## Concepts

A network is many base stations reusing the same frequency. A UE **attaches to the cell
with the strongest signal**, and every other cell becomes **interference**, so
performance is *interference-limited*, not noise-limited:

```
SINR = P_serving / (sum of P_other_cells + noise)
```

The simulator builds a **hexagonal layout** (`hex_sites(rings, isd)`; 2 rings = 19
sites), drops UEs uniformly, applies UMa path loss with shadowing (Lesson 4), and
computes SINR and throughput with each cell's PRBs **shared equally** among its users.

## What to observe

**SINR map** (left): dark green near each site, orange/red at cell edges where
neighbours are equally strong. The grain in the map comes from drawing LOS/NLOS and
shadowing independently for every pixel; real shadowing is spatially correlated
(Lesson 13 uses a correlated model).

**CDFs** (middle, right) for 300 UEs over 19 sites at 500 m inter-site distance (ISD):

* SINR median **9.0 dB**, 5th percentile **-2.0 dB**: cell-edge users sit near the
  bottom of the CQI table.
* Throughput median **5.4 Mbit/s**, cell edge **0.7 Mbit/s**. These are low because
  about 16 users share each 100 MHz cell on average (busiest cell: 46). *Capacity is
  shared; a fast link is not a fast experience under load.*

## Densification

Same 300 UEs and area, different ISD:

| ISD | median | cell edge (5th pct) |
|-----|--------|----------------------|
| 250 m | 9.0 Mbit/s | 1.7 Mbit/s |
| 500 m | 6.2 Mbit/s | 0.7 Mbit/s |
| 1000 m | 1.5 Mbit/s | 0.2 Mbit/s |

(The 500 m row differs slightly from the 5.4 Mbit/s above because it uses a fresh
random-number stream for shadowing; that is normal Monte-Carlo variation, and a good
reminder that single runs carry a few tens of percent of noise.)

More cells = fewer users per cell, which is the main source of capacity growth in 5G
(small cells), though interference between closely spaced cells rises too.

## Caveats

All cells are fully loaded (worst-case interference), antennas are modelled as simple
15 dBi sectors with no pattern, and edge sites see less interference than central
ones. Those effects are why UEs are dropped only in the central region.

## Exercises

1. Set `carrier_ghz=28`. What happens to coverage and SINR? (Hint: the SINR map.)
2. Raise `tx_power_dbm` by 6 dB. Does the cell-edge improve? Why (not)?
3. Find the ISD that gives a 5th percentile throughput above 2 Mbit/s for this load.
