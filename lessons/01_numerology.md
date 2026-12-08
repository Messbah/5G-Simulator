# Lesson 1 - NR numerology and peak data rate

**Level:** basic | **Run:** `python examples/01_numerology.py` | **Code:** `fiveg/nr.py`

## Concepts

4G LTE had one subcarrier spacing (SCS): 15 kHz. 5G NR makes the spacing flexible
through the **numerology index mu**:

```
SCS = 15 * 2^mu kHz        slot duration = 1 ms / 2^mu
```

| mu | SCS | slot | slots / 10 ms frame | typical use |
|----|-----|------|---------------------|-------------|
| 0 | 15 kHz | 1.0 ms | 10 | low bands, wide coverage |
| 1 | 30 kHz | 0.5 ms | 20 | mid-band (3.5 GHz), the most common |
| 2 | 60 kHz | 0.25 ms | 40 | mid-band / low-latency |
| 3 | 120 kHz | 0.125 ms | 80 | mmWave (FR2) |

A slot always has 14 OFDM symbols, so a wider SCS means *shorter symbols and shorter
slots*. That is the main tool for lower latency (Lesson 18). Wider SCS also tolerates
more Doppler and phase noise, which matters at high frequencies.

A **Physical Resource Block (PRB)** is 12 subcarriers. One PRB over one slot has
12 x 14 = 168 **resource elements (RE)**, the smallest unit that carries a modulation
symbol.

**Frequency ranges:** FR1 = 410 MHz - 7.125 GHz, FR2 = 24.25 - 52.6 GHz.

## Peak rate formula (3GPP TS 38.306)

```
rate = layers x Qm x Rmax x (N_PRB x 12 / T_symbol) x (1 - overhead)
```

* `Qm` - bits per symbol (8 for 256QAM)
* `Rmax` - max code rate, 948/1024
* `N_PRB` - PRBs for the bandwidth and numerology (looked up in a table)
* overhead - 14% for FR1 downlink (control channels, reference signals)

```python
from fiveg import nr
nr.peak_rate_mbps(1, 100, layers=4)   # 2337 Mbit/s
```

## What to observe

The script prints 584 / 1168 / 2337 Mbit/s for 1 / 2 / 4 layers at 100 MHz, 30 kHz.
In the plot:

* **Left:** slot duration halves with every step of mu.
* **Right:** peak rate follows **bandwidth and layers, not numerology.** Higher mu does
  not give more bits per second on its own; it gives *shorter slots*. mmWave reaches
  multi-Gbit/s because it has 400 MHz of bandwidth, not because of 120 kHz SCS.

## Exercises

1. What bandwidth do you need for 1 Gbit/s with 2 layers at mu=1? (Loop over
   `nr.supported_bandwidths(1)`.)
2. Why is the 15 kHz PRB (180 kHz wide) count for 20 MHz (106) bigger than the 30 kHz
   count (51)?
3. Change `qm` from 8 to 6 (64QAM). How much peak rate do you lose?
