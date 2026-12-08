# Lesson 4 - Path loss and the link budget

**Level:** basic | **Run:** `python examples/04_path_loss.py` | **Code:** `fiveg/propagation.py`

## Concepts

**Path loss** is how much a signal weakens between transmitter and receiver. Received
power in dBm is simple arithmetic:

```
P_rx = P_tx + G_tx + G_rx - PathLoss
```

**Free space (FSPL)** is the best case, with nothing in the way:

```
FSPL [dB] = 32.45 + 20 log10(f_MHz) + 20 log10(d_km)
```

* Doubling the distance costs **6 dB**; 10x the distance costs **20 dB**.
* Raising the frequency 10x also costs 20 dB. This is why **mmWave (28 GHz) has much
  shorter range than low-band (700 MHz)**.

**Urban macro (UMa, 3GPP TS 38.901)** is more realistic. It has a **LOS** case (clear
line of sight) and a steeper **NLOS** case (buildings in the way). The probability of
LOS falls quickly with distance (`los_probability_uma`), and **shadow fading** (4 dB
standard deviation in LOS, 6 dB in NLOS) adds random variation.

**Noise floor:** `N = -174 dBm/Hz + 10 log10(B) + NF`. Over 100 MHz with a 7 dB noise
figure that is **-87 dBm**. A wider carrier collects more noise, so wideband 5G needs
more received power.

## Link budget example

Base station 43 dBm, 15 dBi antenna, 100 MHz carrier. For 10 dB SNR the UE needs
-87 + 10 = **-77 dBm**. Maximum range with the urban NLOS model:

| carrier | range |
|---------|-------|
| 0.7 GHz | 1539 m |
| 3.5 GHz | 675 m |
| 28 GHz | 232 m |

```python
from fiveg import propagation as pr
pr.max_range_m(43, -77, 3.5, model="uma_nlos", gains_db=15)
```

## Takeaways

* Low bands = coverage. Mid-band (3.5 GHz) = the capacity/coverage balance. mmWave =
  huge bandwidth but needs dense small cells and beamforming (Lesson 10).
* Real networks are limited by **NLOS**, not free space. Compare the dashed grey
  (free space) and solid (UMa) curves in the right plot.

## Exercises

1. At what distance does 3.5 GHz NLOS path loss reach 130 dB?
2. Raise the transmit power by 10 dB. How much does range grow at 3.5 GHz? Why isn't it
   10x?
3. Compute the noise floor for a 20 MHz carrier and compare with 100 MHz.
