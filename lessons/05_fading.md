# Lesson 5 - Fading and Doppler

**Level:** basic | **Run:** `python examples/05_fading.py` | **Code:** `fiveg/channel.py`

## Concepts

Path loss (Lesson 4) is the *average* signal level. On top of it, signals bounce off
buildings and arrive as several copies that add up constructively or destructively.
This is **small-scale fading**: the signal can swing by 20-30 dB over a few centimetres.

* **Rayleigh fading** - no line of sight; power is exponentially distributed (mean 1).
  Deep fades are common.
* **Rician fading** - a dominant LOS path plus scattered paths. The **K-factor** is the
  ratio of LOS to scattered power. Higher K = milder fading.

**Doppler shift** `f_d = v * f_c / c` describes how quickly the channel changes with UE
speed. **Coherence time** (about `0.423 / f_d`) is how long the channel stays roughly
constant.

| UE | Doppler at 3.5 GHz | coherence time |
|----|-------------------|----------------|
| 3 km/h walking | 9.7 Hz | 43 ms |
| 120 km/h car | 389 Hz | 1.1 ms |

At 120 km/h the channel changes within about two 30 kHz slots (0.5 ms each). Channel
feedback (CQI) is then stale by the time it is used, one reason high-speed mobility is
hard.

## What to observe

* **Left plot:** the pedestrian curve is slow and smooth; the car curve oscillates
  rapidly with deep dips. `clarke_fading_power` produces time-correlated fading.
* **Right plot:** in 1% of the time Rayleigh fades **20 dB** below average, Rician K=6 dB
  only 11.6 dB, and Rician K=12 dB just 4.6 dB. Fading margin is expensive, which is why
  link adaptation (Lesson 7) and diversity (Lesson 10) exist.

## Exercises

1. At 28 GHz and 30 km/h, what is the Doppler shift? How does it compare with 3.5 GHz?
2. Why does `Numerology(3)` (120 kHz) cope better with Doppler than `Numerology(0)`?
3. Plot the CDF for K = 0 dB, 3 dB and 20 dB. What does K -> infinity look like?
