# Lesson 15 - LDPC: the real code behind 5G data

**Level:** intermediate | **Run:** `python examples/15_ldpc.py` | **Code:** `fiveg/ldpc.py`

**In one sentence:** 5G protects data with **LDPC** codes, which add parity bits
arranged so a message-passing decoder can repair errors and get very close to the
theoretical limit, and the same coded bits feed the HARQ retransmissions of
Lesson 14.

## From Hamming (Lesson 7) to LDPC

Lesson 7 used a tiny Hamming code to show the idea: add parity bits, and the
receiver can find a wrong bit. LDPC is the grown-up version used for all 5G data.

An LDPC code is defined by a **parity-check matrix H**. Each row is one **parity
check**: the bits it points to must XOR to zero. "Low-density" means H is mostly
zeros, so each check involves only a few bits and each bit only a few checks. That
sparsity is what makes decoding fast.

A small real example (3 checks, 7 bits):

```
check 1:  bits 1,2,4,5  must XOR to 0
check 2:  bits 1,3,4,6  must XOR to 0
check 3:  bits 2,3,4,7  must XOR to 0
```

Of the 128 possible 7-bit patterns, only **16** satisfy all three checks. Those
are the valid **codewords**. The receiver's job: given a noisy word, find the
nearest codeword.

## Decoding by passing beliefs around

LDPC decodes by **message passing** between two kinds of node:

* **bit nodes** (one per bit) and **check nodes** (one per parity check), joined
  wherever H has a 1.
* Each bit tells its checks "I think I am a 0 (or 1), this strongly".
* Each check tells its bits "given the others, you should be this".
* Repeat. The beliefs reinforce until every check passes.

With hard 0/1 values this is **bit-flipping**: flip the bit that sits in the most
failed checks, repeat. With soft values (how *sure* the receiver is about each
bit) it is **sum-product** / belief propagation, which is what 5G uses and is far
more powerful.

## Why it is a big deal: near the Shannon limit

The payoff is how close LDPC gets to the **Shannon limit**, the theoretical best
SNR for a given code rate. Below the limit no code can work; LDPC works within
about 1 dB of it. The block error rate drops like a **waterfall** once the SNR
passes threshold:

| code rate | Shannon limit | coding gain vs no coding (at 0.1% block error) |
|-----------|---------------|------------------------------------------------|
| 1/3 | -5.3 dB | +11.0 dB |
| 1/2 | -3.0 dB | +8.9 dB |
| 2/3 | -1.2 dB | +7.1 dB |
| 0.8 | +0.1 dB | +5.9 dB |
| 0.92 | +1.1 dB | +4.9 dB |

A **coding gain of 9 dB** means the link works with about 8x less power, or at a
much greater range, than without coding. A **lower code rate** (more parity) gives
more gain but carries less data: this is exactly the trade-off the CQI table in
Lesson 7 walks along.

The waterfall is also **steeper for longer blocks**. 5G blocks are up to ~8448
bits, which is why real curves fall off a cliff.

## The link to HARQ: the circular buffer

Here is how LDPC and HARQ (Lesson 14) connect. The encoder produces **more coded
bits than it first sends**. They sit in a **circular buffer**. Each transmission
sends a **window** of that buffer, chosen by the **redundancy version (RV)**:

```
RV 0 -> start of the buffer   (sent first)
RV 2 -> one quarter in
RV 3 -> half way
RV 1 -> three quarters in
```

* The **first** transmission (RV 0) carries the systematic bits plus some parity:
  high rate, works if the channel is good.
* Each **retransmission** sends a different window, so the receiver gathers **new
  parity** each time. More parity = lower effective code rate = easier to decode.
  That is **incremental redundancy** from Lesson 14, now you can see the bits it
  sends.

So LDPC is not just "the code". Its circular buffer is the machinery that makes
HARQ's clever retransmissions possible.

## Simplifications

The 7-bit matrix is a teaching code; 5G uses two large base graphs with
lifting. The waterfall and coding-gain curves are smooth models tuned to sit near
the Shannon limit, not measured link-level curves. Sum-product here is the plain
tanh rule without layered scheduling.

## Exercises

1. In the animation, flip one bit and step the bit-flipping decoder. Which bit
   does it choose to flip, and why?
2. Lower the code rate and watch the waterfall slide left toward the Shannon
   limit. How much coding gain do you buy going from rate 0.8 to 1/3?
3. Send RV 0, then RV 2. Which coded bits does the second transmission add?
