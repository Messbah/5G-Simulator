# Lesson 10 - Beamforming and MIMO

**Level:** intermediate | **Run:** `python examples/10_mimo_beamforming.py` | **Code:** `fiveg/mimo.py`

## Concepts

Using several antennas gives three different benefits.

**1. Beamforming (array gain).** An array of N elements, with phases set to point at a
direction, adds the signals coherently there. Gain is **N** (10 log10 N dBi) and the
beam narrows as N grows:

| elements | peak gain | -3 dB beamwidth |
|----------|-----------|-----------------|
| 4 | 6.0 dBi | 26.3 deg |
| 16 | 12.0 dBi | 6.4 deg |
| 64 | 18.1 dBi | 1.6 deg |

This is how mmWave compensates for its path loss (Lesson 4): 18 dB of array gain more
than makes up the 18 dB difference between 3.5 GHz and 28 GHz at the same distance
(20 log10(28/3.5) = 18 dB). The price: narrow beams must be **tracked** as UEs move.

**2. Spatial multiplexing.** With N antennas at both ends in a rich-scattering
channel, N independent data streams (**layers**) can share the same time and frequency:

```
C = log2 det( I + (SNR / Nt) H H^H )
```

Capacity grows roughly **linearly with min(Nt, Nr)**, unlike the logarithmic growth
from raising power. This is why peak rates in Lesson 1 scale with `layers`.

**3. Diversity.** Combining several receive antennas (**maximum-ratio combining**)
makes deep fades unlikely because it is rare for all antennas to fade at once. The
outage curve gets steeper with each antenna (bottom-left plot).

**Multi-user MIMO.** A base station with many antennas can serve several users at the
same time on the same resources, using **zero-forcing precoding** to null the
interference between them. Sum rate rises with the number of users until it approaches
the antenna count (bottom-right). This is the idea behind *massive MIMO*.

## Simplifications

Channels are i.i.d. Rayleigh (an idealised, rich-scattering case), the array is a
1-D uniform linear array at half-wavelength spacing, and the ZF model assumes perfect
channel knowledge. Real systems lose a good part of the gain to calibration, feedback
and correlated channels.

## Exercises

1. Steer 16 elements to 40 degrees. What happens to the beamwidth? (Hint: it widens
   away from broadside.)
2. At 20 dB SNR, how much capacity do you gain from 2x2 to 4x4 to 8x8?
3. Why does `zf_sum_rate(8, 8, ...)` perform worse per user than `zf_sum_rate(16, 8, ...)`?
