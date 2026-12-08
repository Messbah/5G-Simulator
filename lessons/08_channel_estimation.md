# Lesson 8 - Channel estimation: measuring the channel from pilots

**Level:** intermediate | **Run:** `python examples/08_channel_estimation.py` | **Code:** `fiveg/chanest.py`

**In one sentence:** the receiver does not magically know the channel from Lessons 6
and 7; it **measures** it from known symbols (pilots), then **fills in the gaps**
by interpolation, and that measurement is never perfect.

## The receiver is guessing

To undo the channel (the equaliser in Lesson 2, the CQI in Lesson 7), the receiver
needs to know H: how much each subcarrier was twisted and shrunk. But H changes all
the time and the receiver has never seen it.

The trick: sprinkle **known** symbols through the grid. In 5G these are called
**DMRS** (demodulation reference signals), or just **pilots**. Both ends agree on
exactly what the pilots are. So where a pilot was sent, the receiver computes:

```
H_hat = (what I received) / (what I know was sent)
```

That is a **least-squares** estimate: it gives H at the pilot, plus a bit of noise.
Between the pilots, it **interpolates** (draws a smooth line through the measured
points) to guess H on the data subcarriers.

## Two ways it goes wrong

**1. Noise.** Each pilot measurement has noise on it. More SNR gives a cleaner
estimate, about 1 dB better per dB of SNR:

| SNR | estimate error (NMSE) |
|-----|------------------------|
| 0 dB | -1.5 dB (barely usable) |
| 10 dB | -11 dB |
| 20 dB | -21 dB |
| 30 dB | -28 dB |

You can fight noise by **averaging neighbouring pilots** (they see almost the same
channel). At 5 dB SNR, averaging 5 pilots improves the estimate by about 7 dB.

**2. Not enough pilots for how fast the channel changes.** Pilots are *samples* of
the channel. If the channel ripples across frequency (Lesson 6) faster than the
pilots sample it, the interpolation misses the notches. This is **aliasing**, the
same idea as a camera making wheels spin backwards.

The rule (Nyquist): pilot spacing must be finer than `1 / delay_spread`.

| pilot spacing | city (300 ns) | rural (1500 ns) |
|---------------|---------------|-----------------|
| 2 subcarriers | -22 dB | -20 dB |
| 8 subcarriers | -21 dB | -8 dB |
| 32 subcarriers | -14 dB | **+2 dB (worse than useless)** |

In a city, pilots every 4-ish subcarriers are fine. In the rural channel, the same
spacing is far too coarse and the estimate is garbage. More echo spread needs
**more** pilots, so 5G lets the pilot density be configured.

## Also stale in time

The phone moves (Lesson 5), so the channel at a pilot is a little old by the time
it is used on later symbols. The **channel correlation** one DMRS period (0.5 ms)
later drops with Doppler:

| Doppler | correlation 0.5 ms later |
|---------|--------------------------|
| 0 Hz (still) | 1.00 |
| 50 Hz | 0.99 |
| 200 Hz | 0.90 |
| 500 Hz | 0.47 |
| 1000 Hz | mostly gone |

A fast car needs **more pilots in time** too, which is why 5G has "additional DMRS"
positions for high mobility.

## Why this matters for everything before it

* The CQI the phone reports (Lesson 7) is only as good as its channel estimate.
* Frequency-domain scheduling (Lesson 6) needs the channel measured *across* the
  band, which is exactly what the pilots give.
* MIMO (Lesson 10) needs an estimate per antenna, so pilots cost more there.

The pilots are pure overhead: every resource element spent on a pilot is one not
spent on data. The whole game is **just enough pilots** for the channel you have.

## Simplifications

Least-squares plus linear interpolation (real receivers use smarter MMSE filters),
pilots on a regular grid, one antenna, and the channel frozen within a symbol.

## Exercises

1. In the animation, widen the pilot spacing until the estimate (dashed) stops
   following the true channel. How does that point change with the delay spread?
2. Drop the SNR to 0 dB, then switch on pilot averaging. What does it trade away?
3. Why does a rural channel need more pilots than a city one?
