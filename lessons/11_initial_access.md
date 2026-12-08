# Lesson 11 - Initial access: finding the cell and getting in

**Level:** intermediate | **Run:** `python examples/11_initial_access.py` | **Code:** `fiveg/access.py`

**In one sentence:** when you switch your phone on, it first **listens** for the
base station's beams to find the best one, then **knocks on the door** with a
short random code, and only then can it send and receive data.

## Step 1: listening for the beam sweep (SSB)

The base station does not know where the phones are. So every 20 ms it sends a
short **Synchronisation Signal Block (SSB)** in each direction, one beam after
another, like a lighthouse sweeping its light. Each SSB says "I am cell number
X, and this is the time".

The phone measures every beam and remembers the **strongest** one. That tells
both sides which direction to use next.

* Below 6 GHz there are up to **8** beams; in mmWave up to **64**, because mmWave
  needs narrow beams (Lesson 10).
* One sweep of 8 beams takes **2 ms**. A phone that just switched on waits
  **10 ms** on average for the next sweep.

A phone at +10° hears beam 4 (pointing at +7.5°) at **+8.6 dBi**, while the
other beams are 14 to 25 dB weaker.

## Step 2: knocking on the door (random access, RACH)

The phone now knows the cell but the cell does not know the phone. The phone sends
a **preamble**: one of **64** codes, picked at random, at the next
**random-access occasion** (here every 10 ms). The base station answers "I heard
code 17, here is a temporary ID and permission to send".

Two things can go wrong:

* **Collision:** two phones pick the **same code** at the same occasion. The
  base station cannot tell them apart. Both must try again.
* **Not heard:** the phone did not know how loud to be, and the preamble was too
  quiet.

To recover, each phone waits a **random back-off** (so the colliding phones do not
collide again) and tries again a bit **louder** (**power ramping**).

| phones trying at once | chance my code is unique |
|-----------------------|--------------------------|
| 2 | 98.4% |
| 10 | 86.8% |
| 30 | 63.3% |
| 64 | 37.1% |
| 100 | 21.0% |

## Results: everyone at once

Imagine power returns after a blackout, or a stadium full of phones. All phones
try at the same moment:

| phones | connected | failed tries caused by collisions | average tries | average delay | 95% within |
|--------|-----------|-----------------------------------|---------------|---------------|-----------|
| 5 | 100% | 5% | 2.4 | 35 ms | 70 ms |
| 20 | 100% | 22% | 2.5 | 37 ms | 70 ms |
| 50 | 100% | 48% | 2.7 | 42 ms | 80 ms |
| 100 | 100% | 73% | 3.0 | 49 ms | 90 ms |
| 200 | 100% | 90% | 3.6 | 66 ms | 120 ms |

Everyone gets in eventually, but in a crowd **collisions become the main
problem** and connecting takes longer. Power ramping is just as important: a phone
that starts 4 dB too quiet gets in only **7%** of the time without ramping, and
**100%** with 2 dB more per try.

## Step 3: the rest of the handshake, and states

After the preamble, three more messages finish the job (connection request, setup,
and "yes, you are the one I meant"). The phone is now in the **CONNECTED** state.

To save battery a phone does not stay connected. It has three states:

| state | what it means | to send data again |
|-------|---------------|--------------------|
| CONNECTED | the network knows exactly which cell you are in; data can flow | nothing to do |
| INACTIVE | asleep, but the network remembers your settings | short **resume** (4 messages) |
| IDLE | asleep and forgotten by the radio network | full setup (about 7 messages) |

That is why the first message after your phone has been idle feels a little slower.
Lesson 16 shows what the core network does in the full setup.

## Simplifications

All phones see the same random-access occasions and the same back-off rule.
Preamble detection is a simple curve, and real networks also use beam-specific
occasions, contention-free access for handovers, and a 2-step RACH.

## Exercises

1. In the animation, press "Stadium" and count how many phones collide on the
   first occasion. Compare with the table above.
2. Set the power ramp to 0 dB and make the phones start quiet. What happens?
3. Why does picking the code at random work better than every phone using code 1?
