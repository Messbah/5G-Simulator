# Lesson 6 - Wideband fading: the channel is not the same everywhere

**Level:** basic/intermediate | **Run:** `python examples/06_wideband.py` | **Code:** `fiveg/wideband.py`

**In one sentence:** a wide 5G signal does not fade all at once like Lesson 5 said;
different parts of the band fade **differently at the same moment**, because the
echoes arrive at different delays.

## Recap, and why it was not the whole story

Lesson 5 treated fading as one number: the whole signal got stronger or weaker
together. That is true for a **narrow** signal. But 5G carriers are **wide** (20,
100, even 400 MHz), and Lesson 2 showed that echoes arrive late. Put those two
facts together and something new happens.

## Echoes at different delays tilt the band

Each echo is a delayed copy. A delay of `tau` seconds turns, as a frequency, into
a phase that **grows with frequency**: `2 pi f tau`. So the copies line up at some
frequencies and cancel at others.

The result is a channel that is **bumpy across frequency**: peaks and deep
**notches** side by side, all at the same instant. This is **frequency-selective
fading**. The notches move as the phone moves, but at any instant some
subcarriers are strong and some are in a hole.

## Two numbers describe it

* **Delay spread** (rms): how spread out the echoes are in time. A tight cluster
  (short delay spread) means a gently sloping channel; echoes spread over a long
  time mean a rapidly rippling channel. Typical values: ~30 ns indoors, ~300 ns
  in a city, over 1 µs in hilly or rural areas.
* **Coherence bandwidth:** how wide a chunk of spectrum stays roughly flat, about
  `1 / (5 x delay spread)`. The two are opposites:

| rms delay spread | coherence bandwidth | that is about... |
|------------------|---------------------|------------------|
| 30 ns | 6.7 MHz | 222 subcarriers (30 kHz) |
| 100 ns | 2.0 MHz | 67 subcarriers |
| 300 ns | 667 kHz | 22 subcarriers |
| 1000 ns | 200 kHz | 7 subcarriers |

So in a city a 100 MHz carrier might contain **a hundred separate ups and downs**
across its width.

## Why this is good news: frequency diversity

A deep notch is bad for the one subcarrier in it, but **the whole band is almost
never bad at once**. So if you spread a codeword across many subcarriers (which
5G's coding does, Lesson 15), the strong ones carry the weak ones. Spreading a
codeword across the band instead of sending it on one subcarrier lifts the
**cell-edge** (worst 10%) quality:

| rms delay spread | one subcarrier | spread across the band | gain |
|------------------|----------------|------------------------|------|
| 30 ns | -9.8 dB | -5.0 dB | +4.8 dB |
| 300 ns | -8.1 dB | -3.2 dB | +5.0 dB |
| 1000 ns | -9.8 dB | -2.6 dB | +7.3 dB |

More delay spread actually gives **more** diversity, because the subcarriers are
more independent. A frequency-selective channel is a friend, if you use the whole
band.

## What the network does with this

* **Frequency-domain scheduling:** the base station can give each user the
  subcarriers where *their* channel is strong right now. This needs the channel
  measured across frequency (Lesson 8).
* **The cyclic prefix** (Lesson 2) must still cover the delay spread, or the
  notches turn into real errors.
* **MIMO** (Lesson 10) relies on the same richness of echoes.

## Simplifications

The taps are independent Rayleigh gains from a fixed power-delay profile; real
channels also move in time (Doppler, Lesson 5) and correlate across antennas. The
coherence-bandwidth rule is the common `1/(5 sigma)` approximation.

## Exercises

1. In the animation, raise the delay spread and watch the notches get closer
   together. At what point does one notch fit inside a single scheduling block?
2. Compare "one tap" with "TDL-C". Why is one tap always flat?
3. Why does spreading a codeword across the band help more when the delay spread
   is large?
