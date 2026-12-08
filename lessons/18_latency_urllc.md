# Lesson 18 - Latency and URLLC reliability

**Level:** intermediate | **Run:** `python examples/18_latency_urllc.py` | **Code:** `fiveg/latency.py`

## Concepts

URLLC targets for example **1 ms** one-way latency with **99.999%** reliability. Those
two goals pull in opposite directions: reliability needs retransmissions (HARQ, Lesson 14), and
every retransmission costs time.

**Where latency comes from** (`latency_breakdown_ms`):

| component | what it is | how 5G reduces it |
|-----------|-----------|--------------------|
| alignment | waiting for the next transmission slot | shorter slots (higher mu), mini-slots |
| transmission | time on air | fewer symbols (**mini-slots** of 2, 4 or 7 symbols) |
| processing | encode/decode at both ends | faster hardware, shorter slots |
| HARQ | each retransmission adds a round trip | lower BLER, fewer retransmissions |
| transport | backhaul and core | **edge computing**, a local user plane |

**Reliability with retransmissions:** with block error rate `p`, the chance a packet is
delivered within `1 + k` attempts is `1 - p^(k+1)`.

## Results

**Reliability buys latency** (mu=1, BLER 10%, 14-symbol slots):

| max retransmissions | reliability | 99th-percentile latency |
|---------------------|-------------|-------------------------|
| 0 | 89.99% | 2.00 ms |
| 1 | 99.04% | 3.94 ms |
| 2 | 99.90% | 3.99 ms |
| 3 | 99.989% | 4.00 ms |

**Share delivered within 1 ms:**

| configuration | within 1 ms |
|---------------|-------------|
| eMBB-style: mu=1, 14-symbol slot, BLER 10%, 3 retx | **0.0000%** |
| URLLC: mu=3, 2-symbol mini-slot, BLER 0.1%, 1 retx | **99.905%** |

The first configuration cannot meet 1 ms even with no errors: its fixed costs
(transport 0.5 ms, processing 0.5 ms, plus alignment and transmission) already exceed
the budget. URLLC combines **high numerology + mini-slots + a very robust MCS
(BLER 0.1%) + a nearby (edge) user plane**.

Even then, 99.905% is not "five nines": about 1 packet in 1000 still misses the
deadline, because it needs the one retransmission and its extra round trip. Pushing
further needs more repetitions or lower BLER, at the cost of spectral efficiency, so
**URLLC capacity is expensive**, and that is the reason it is its own slice (Lesson 17).

## Simplifications

Queueing delay, scheduling-request/grant latency, and UE processing differences are
not modelled; one-way downlink latency with a fixed HARQ round-trip time.

## Exercises

1. What is the lowest total latency you can reach by changing only `transport_ms`?
2. Keep the URLLC settings but raise the BLER to 10%. What happens to the share
   delivered within 1 ms?
3. Find the smallest `max_retx` that reaches 99.999% for BLER 10%. (Use
   `reliability_after_retx`.)
