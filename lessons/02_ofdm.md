# Lesson 2 - OFDM and the cyclic prefix

**Level:** basic | **Run:** `python examples/02_ofdm.py` | **Code:** `fiveg/ofdm.py`

**In one sentence:** 5G splits its data over thousands of slow, narrow
**subcarriers**, and puts a short **cyclic prefix** in front of every symbol so
that echoes cannot mix one symbol into the next.

## The problem: echoes

A radio signal does not take just one path to your phone. It also bounces off
buildings, hills and cars. The bounced copies arrive a little **later**. We call
them **echoes**.

If data were sent as one fast stream, each echo would land on top of the *next*
piece of data and smear them together. The faster the stream, the worse it gets.

## The idea: many slow streams side by side

OFDM (Orthogonal Frequency-Division Multiplexing) sends the data as many slow
streams at once, each on its own **subcarrier** (a narrow frequency):

* At 30 kHz spacing a 100 MHz carrier has 273 x 12 = **3276 subcarriers**.
* Each subcarrier carries one **symbol** at a time, for example one 16QAM point
  (4 bits).
* One OFDM symbol lasts a long time compared with an echo: **33 µs** at 30 kHz,
  while city echoes are usually under about 2 µs.

**"Orthogonal"** means the subcarriers do not disturb each other, even though
their spectra overlap. Each subcarrier makes a **whole number of turns** during
the symbol, so when the receiver "listens" for one subcarrier, all the others
add up to exactly zero. (Lesson 1 shows the overlapping peaks.)

## The cyclic prefix (CP)

There is still a small problem. At the start of each symbol, the echo of the
*previous* symbol is still arriving. The fix is simple:

> Copy the **last bit** of each symbol and paste it in **front** of the symbol.
> This copy is the **cyclic prefix**.

The receiver throws the CP away and only listens to the part after it. As long as
the echo is **shorter than the CP**, the leftover of the previous symbol falls
inside the CP and is thrown away with it. What is left is just the current symbol
plus a delayed copy of *itself*, which the receiver can undo with one simple
multiplication per subcarrier (an **equaliser**).

In 5G the normal CP is about **7% of the symbol** in every numerology:

| subcarrier spacing | symbol | CP | echo it can absorb (extra path length) |
|--------------------|--------|----|----------------------------------------|
| 15 kHz | 66.7 µs | 4.69 µs | up to 1405 m |
| 30 kHz | 33.3 µs | 2.34 µs | up to 703 m |
| 60 kHz | 16.7 µs | 1.17 µs | up to 351 m |
| 120 kHz | 8.3 µs | 0.59 µs | up to 176 m |

The price is air time: **6.6%** of the time is spent sending the copy. That is why
wider subcarriers (short symbols, short CP) suit small cells and mmWave, where
echoes are short, and narrow subcarriers suit big rural cells. There is also an
**extended CP** (4.17 µs at 60 kHz) for very long echoes.

## Results

16QAM, an echo at 60% strength, CP = 7% of the symbol. **EVM** (error vector
magnitude) measures how far the received points are from the ideal ones; lower is
better. 3GPP asks for 12.5% (about -18 dB) or better before 16QAM is used.

| echo delay (share of symbol) | with CP | symbol errors | without CP |
|------------------------------|---------|---------------|------------|
| 0 | perfect | 0% | perfect |
| 0.03 (inside the CP) | perfect | 0% | -23.1 dB |
| 0.06 (inside the CP) | perfect | 0% | -12.6 dB |
| 0.08 (just past the CP) | -23.9 dB | 0% | -10.0 dB |
| 0.15 | -11.0 dB | 12.8% | -7.6 dB |
| 0.30 | -6.7 dB | 33.3% | -4.8 dB |

Two things to notice:

* Inside the CP the echo is removed **completely**, not just a little.
* Without a CP even a tiny echo does damage.

## Another enemy: frequency errors

If the phone's frequency is a little off (for example because of the Doppler
shift from Lesson 5), the subcarriers no longer make a whole number of turns.
They stop being orthogonal and leak into each other: **inter-carrier
interference**. This is one more reason wider subcarrier spacing is used at high
frequencies, where Doppler shifts are larger.

## Simplifications

The model uses 12 subcarriers instead of thousands, one echo instead of many,
and assumes the receiver knows the channel perfectly. Real receivers estimate it
from known **reference signals**.

## Exercises

1. In the "Watch it work" tab, slowly increase the echo delay. At what point do the
   received points start to spread?
2. Set the CP to 0. How small must the echo be before the constellation looks clean?
3. An echo travels 1 km farther than the direct signal. With the normal CP, which
   subcarrier spacings can still absorb it?
