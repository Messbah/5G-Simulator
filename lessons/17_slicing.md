# Lesson 17 - Network slicing

**Level:** intermediate | **Run:** `python examples/17_slicing.py` | **Code:** `fiveg/slicing.py`

## Concepts

5G serves very different services over one network. 3GPP defines three standard
categories:

| slice | needs | examples |
|-------|-------|----------|
| **eMBB** (enhanced mobile broadband) | high throughput | video, AR, cloud gaming |
| **URLLC** (ultra-reliable low-latency) | reliability and latency, small data | industrial control, remote surgery, V2X |
| **mMTC** (massive machine-type) | huge numbers of devices, small bursts | meters, sensors |

A **slice** is a logically isolated virtual network with its own guarantees, running on
shared infrastructure. In the radio network this means reserving a share of PRBs.

Two ways of reserving:

* **Static partitioning:** each slice gets a fixed share. Simple and isolated, but
  unused capacity in one slice is wasted while another is starved.
* **Dynamic sharing:** each slice is guaranteed its minimum, and **unused capacity is
  lent** to slices with unmet demand in priority order. Isolation holds, efficiency is
  better.

## Simulation

A 1000 Mbit/s carrier over 24 hours: eMBB follows an evening peak with a **flash
crowd** (1400 Mbit/s at 21:00-22:00, more than the whole carrier), URLLC is small and
steady (~70-85 Mbit/s), mMTC is small with periodic bursts. Guarantees: eMBB 45%,
URLLC 20%, mMTC 10%. URLLC has top priority.

| mode | capacity utilisation | eMBB satisfied (avg) | URLLC satisfied (worst) | mMTC satisfied (avg) |
|------|----------------------|----------------------|-------------------------|----------------------|
| static | 45.2% | 92.1% | 100% | 100% |
| dynamic | 50.4% | 98.5% | 100% | 100% |

Dynamic sharing raises utilisation and eMBB satisfaction, while URLLC is **never**
harmed: that is the point of the guarantee. Static partitioning leaves over half the
carrier idle (45% utilisation) while eMBB is capped at its 450 Mbit/s share.

During the flash crowd demand exceeds capacity, so eMBB is rightly *not* fully served;
the guarantee ensures that URLLC and mMTC are unaffected.

## Simplifications

Capacity is a single number (Mbit/s). A real slice also involves the core network,
transport, QoS flows, and radio capacity that varies with each user's channel.

## Exercises

1. Raise the URLLC `min_share` to 0.5. Who loses, and by how much?
2. Swap eMBB and mMTC priorities. Does anything change? Why (not)?
3. Add a fourth slice (for example "V2X", 100 Mbit/s demand, 15% guarantee).
