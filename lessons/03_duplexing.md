# Lesson 3 - TDD and FDD: sharing the radio both ways

**Level:** basic | **Run:** `python examples/03_duplexing.py` | **Code:** `fiveg/duplex.py`

**In one sentence:** a phone call needs both directions, and 5G either gives each
direction its **own band** (FDD) or lets them **take turns** on one band (TDD).

## Two directions

* **Downlink:** from the base station to your phone (videos, web pages).
* **Uplink:** from your phone to the base station (photos you upload, video calls).

A radio cannot easily send and receive on the same frequency at the same moment:
its own loud transmission would drown the weak signal it is trying to hear. So the
two directions must be kept apart. **Duplexing** is the word for how.

## FDD: two bands, both always on

**Frequency-division duplex** uses two separate bands, for example 50 MHz for the
downlink and 50 MHz for the uplink, with a gap between them.

* Both directions work all the time, so nobody waits for their turn.
* The split is fixed by the band plan: 50/50 even if almost everyone downloads.
* Common in the older, lower bands (700 MHz, 1800 MHz, 2100 MHz).

## TDD: one band, taking turns

**Time-division duplex** uses one band and switches direction over time. A short
**pattern** of slots repeats over and over:

* **D** = downlink slot, **U** = uplink slot
* **S** = special slot: it ends the downlink, stays **silent for a moment**
  (the **guard period**), then starts the uplink.

The most common pattern at 3.5 GHz is **DDDSU**: three downlink slots, one special,
one uplink. It repeats every 2.5 ms at 30 kHz.

* The operator can choose how much time each direction gets. Most traffic is
  downloads, so most time goes to the downlink.
* All the new mid bands (3.5 GHz) and mmWave use TDD.

## Results (one 100 MHz carrier, 30 kHz)

"Wait" is how long a packet that arrives at a random moment waits, on average, for
its next chance to be sent.

| pattern | downlink | uplink | downlink Mbit/s | uplink Mbit/s | downlink wait | uplink wait |
|---------|----------|--------|-----------------|---------------|---------------|-------------|
| DDDSU | 74% | 23% | 743 | 229 | 0.35 ms | 1.18 ms |
| DDDDDDDSUU | 77% | 21% | 771 | 214 | 0.40 ms | 1.99 ms |
| DDSUU | 54% | 43% | 543 | 429 | 0.55 ms | 0.79 ms |
| DSUUU | 34% | 63% | 343 | 629 | 0.85 ms | 0.51 ms |
| FDD, 2 x 50 MHz | 100% of its band | 100% of its band | 500 | 500 | 0.25 ms | 0.25 ms |

(The "Mbit/s" columns assume the carrier gives 1000 Mbit/s when it sends in one
direction all the time. About 3% of TDD time is spent on the silent guard.)

What to notice:

* TDD lets you **choose the split**. DDDSU gives the downlink about 3x the uplink.
* The price is **waiting**. In DDDSU an uplink packet waits **1.18 ms** on
  average for an uplink slot. In FDD it never waits more than one slot. This is
  one reason low-latency services (Lesson 18) prefer patterns with more uplink.
* The **uplink is often the weak spot** of a TDD cell: little time, and the phone
  sends with far less power than the base station.

## Why the guard period?

Radio waves are fast, but not instant. When the base station sends its last downlink
symbol, a phone 10 km away hears it about 33 µs later. That phone must also start
its uplink **early**, so its signal arrives on time (this is called **timing
advance**). So the silence must last at least the **round trip**, there and back.
That sets the biggest cell a TDD pattern can serve:

| subcarrier spacing | 1 guard symbol | 2 guard symbols | 4 guard symbols |
|--------------------|----------------|-----------------|-----------------|
| 15 kHz | 10.7 km | 21.4 km | 42.8 km |
| 30 kHz | 5.4 km | 10.7 km | 21.4 km |
| 120 kHz | 1.3 km | 2.7 km | 5.4 km |

Bigger cells need a longer guard, which wastes more time.

## Neighbours must agree

If one cell sends downlink while the cell next door is listening for uplink, the
neighbour's strong signal drowns the weak phones. That is why operators in one
country usually use the **same pattern, perfectly in sync**. Next to a DSUUU cell,
a DDDSU cell clashes **37%** of the time; with the same pattern, **0%**.

## Simplifications

Rates are simple time shares; real capacity also depends on control channels and
on the uplink having less power. The wait times ignore queueing and scheduling.

## Exercises

1. In the animation, switch from DDDSU to DSUUU. Which queue now grows?
2. A rural cell has a 15 km radius at 30 kHz. How many guard symbols does it need?
3. Why is FDD's wait always half a slot, whatever the traffic split?
