# Lesson 14 - Error correction and HARQ

**Level:** basic/intermediate | **Run:** `python examples/14_harq.py` | **Code:** `fiveg/harq.py`

**In one sentence:** 5G adds extra bits so the phone can **fix** most errors
itself, and when that is not enough it **asks again**, keeping the broken copy to
combine with the new one.

## Errors happen all the time

Noise and fading (Lessons 5 and 6) flip some bits. On purpose, link adaptation
picks a modulation that fails about **1 block in 10**: aiming for zero errors
would mean always using slow, safe settings. So 5G needs a good way to repair
failed blocks.

## Step 1: error correction (channel coding)

The sender adds **extra bits** that are calculated from the data. The receiver
checks them, and if something does not add up it can work out which bit is wrong.

A tiny example is the **Hamming(7,4)** code: 4 data bits are sent as 7 bits.

```
data      1 0 1 1
sent      0 1 1 0 0 1 1
received  0 1 1 0 1 1 1      <- bit 5 flipped by noise
decoded   1 0 1 1            <- the receiver found and fixed bit 5
```

The **code rate** is useful bits ÷ sent bits, here 4/7. A lower code rate means
more protection but less data per symbol. That is exactly what the CQI table in
Lesson 7 varies (from 78/1024 to 948/1024).

| bit error rate | 4 bits, no coding | 4 bits with Hamming |
|----------------|-------------------|---------------------|
| 1% | 3.9% blocks wrong | 0.2% blocks wrong |
| 5% | 18.5% | 4.4% |
| 10% | 34.4% | 15.0% |

5G uses much stronger codes: **LDPC** for data and **polar codes** for control
messages. The idea is the same.

## Step 2: HARQ, asking again

Each block also carries a **checksum** (CRC). If the block still fails after
error correction, the phone replies **NACK** ("not OK"). On success it replies
**ACK**. After a NACK the base station sends the block again. This is
**HARQ** (hybrid automatic repeat request).

The clever part: the phone **keeps the failed copy**. A failed copy is not
worthless; it is just not quite good enough. 5G can combine it with the new one:

* **No combining:** throw the old copy away and try again from scratch.
* **Chase combining:** send the **same** copy again and add the two together.
  The signal adds up but the random noise does not, so two weak copies make one
  stronger copy (twice the power = +3 dB).
* **Incremental redundancy (IR):** send **different** extra bits each time. Each
  retry lowers the code rate, making the block easier to decode. This is what 5G
  normally uses.

## Results (16QAM, needs 8.1 dB, up to 4 tries, no fading)

| SINR | combining | decoded on 1st try | on 2nd | lost after 4 tries | average tries |
|------|-----------|--------------------|--------|--------------------|---------------|
| 8.1 dB | any | 89.8% | ~10% | ~0% | 1.10 |
| 5.0 dB | none | 7.9% | 7.2% | **72%** | 3.55 |
| 5.0 dB | chase | 7.9% | 81.8% | **0%** | 2.03 |
| 5.0 dB | IR | 7.9% | 92.1% | **0%** | 1.92 |
| 2.0 dB | none | 0.1% | 0.1% | **99.6%** | 3.99 |
| 2.0 dB | chase | 0.1% | 7.9% | 4.6% | 3.33 |
| 2.0 dB | IR | 0.1% | 79.6% | **0%** | 2.20 |

At 5 dB a single try almost always fails. Without combining, trying again does
not help: each try is just as bad. **With combining, the second try nearly always
works**, because the two copies together are strong enough.

## The cost: time

Each retry waits for the ACK/NACK to come back, about **4 slots** in this
simulator. To keep the radio busy in the meantime, the base station runs several
**HARQ processes** in parallel, like several delivery vans on the road at once.
5G allows up to 16. Lesson 18 shows how retries add up to latency.

## Simplifications

The Hamming code is a teaching example. The HARQ model uses the same BLER curve
as Lesson 7 and models IR by adding up the information each copy carried, which
is an idealisation. Lost ACK/NACK messages are not modelled.

## Exercises

1. In the animation, set the SINR to 4 dB. Watch the bar fill up over several
   tries with Chase combining. How many tries does it usually need?
2. Switch to "no combining" at the same SINR. Why does it almost never succeed?
3. Flip two bits in the Hamming box. Can the receiver still fix the data?
