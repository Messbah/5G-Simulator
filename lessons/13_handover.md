# Lesson 13 - Mobility and handover

**Level:** intermediate | **Run:** `python examples/13_handover.py` | **Code:** `fiveg/mobility.py`

## Concepts

When a UE moves, its serving cell gets weaker and a neighbour gets stronger. The network
must **hand over** the connection without dropping it. The UE measures **RSRP**
(reference signal received power) and applies the **A3 event** (3GPP TS 38.331):

> trigger when `RSRP_neighbour > RSRP_serving + hysteresis + offset` continuously for
> **time-to-trigger (TTT)**

* **Hysteresis (dB)** - how much better the neighbour must be.
* **TTT (ms)** - how long the condition must hold.
* **L3 filtering** - smoothing of RSRP measurements before the comparison.

Because RSRP fluctuates (shadowing, fading), handover settings trade off two failures:

| too sensitive | too sluggish |
|---------------|--------------|
| **ping-pong:** UE bounces A -> B -> A, wasting signalling and interrupting data | **late handover:** UE clings to a weak cell, SINR drops, link may fail |

The simulator drives a UE at 60 km/h back and forth between two cells 500 m apart, with
**spatially correlated shadowing** (Gudmundson model, 37 m decorrelation).

## Results (40 random shadowing realisations, round trip)

| setting | handovers | ping-pongs | time in outage |
|---------|-----------|------------|----------------|
| hysteresis 0 dB, TTT 0 | 11.45 | 9.25 | 0.00% |
| 2 dB, 160 ms (typical) | 4.30 | 2.20 | 0.23% |
| 5 dB, 480 ms (conservative) | 2.25 | 0.25 | 2.18% |

The ideal is exactly 2 handovers (there and back). Zero protection gives about
**11 handovers, mostly ping-pongs**; conservative settings are nearly ideal but the UE
spends **2% of the time in outage** (SINR below CQI 1) because it hangs on to the old
cell too long.

Sweeping only hysteresis (TTT 320 ms) shows the cost directly: mean SINR falls from
**15.2 dB at 2 dB hysteresis to 13.0 dB at 14 dB**.

The plot shows one run: the red dashed lines cluster where the two RSRP curves cross
and wiggle around each other, exactly where ping-pongs happen.

## Simplifications

Two cells on a line, one UE, no radio-link-failure timers, no handover execution time
or data interruption, and "outage" is a SINR threshold. Real networks also use
conditional handover and tune parameters per cell pair.

## Exercises

1. Find the setting with the fewest handovers that still has under 1% outage.
2. Increase `speed_kmh` to 120. Which setting breaks first?
3. Set `shadow_sigma_db=2`. Are hysteresis and TTT still needed?
