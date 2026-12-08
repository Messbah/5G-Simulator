# Lesson 12 - MAC scheduling

**Level:** intermediate | **Run:** `python examples/12_scheduling.py` | **Code:** `fiveg/scheduler.py`

## Concepts

Every slot (0.5 ms at 30 kHz) the base station decides **which user gets the radio
resources**. The channel of each user fades independently (Lesson 5), so the scheduler
can pick users while their channel is good. This is **multi-user diversity**.

Three classic policies:

| policy | rule | effect |
|--------|------|--------|
| **Round robin** | take turns | perfectly equal airtime, ignores channel |
| **Max C/I** | serve the user with the best instantaneous rate | highest total throughput, starves the cell edge |
| **Proportional fair (PF)** | serve the max of `r_inst / r_avg` | balances throughput and fairness |

PF's metric asks "how good is this user *right now* compared with *their own* average?"
A cell-edge user is served on their relative peaks, not never. `r_avg` is an
exponential moving average with time constant `tc_slots`.

**Jain's fairness index** is `(sum x)^2 / (n * sum x^2)`: 1.0 = everyone equal,
1/n = one user takes everything.

## Results

Three UEs at mean SINR 22 / 14 / 5 dB (near, mid, edge), 10,000 slots:

| policy | UE0 | UE1 | UE2 | total | fairness |
|--------|-----|-----|-----|-------|----------|
| round robin | 115.1 | 67.4 | 24.9 | 207.4 | 0.779 |
| max C/I | 325.2 | 30.6 | 0.4 | 356.2 | 0.396 |
| proportional fair | 148.1 | 92.3 | 38.0 | 278.4 | 0.810 |

(Mbit/s.) Max C/I has the highest total but UE2 gets **0.4 Mbit/s**; PF has +34% total
throughput over round robin **and** a better fairness index, because it exploits
fading gain while still serving everyone. That is why PF (and variants) are the
default in real networks.

Note that "fair" here means fair in *time/opportunity*, not equal throughput: the cell
edge still gets less because its radio link is worse.

## Simplifications

One user per slot gets the entire carrier (time-domain scheduling only), fading is
independent per slot, and traffic is always available (full buffer). Real schedulers
also work in frequency (per PRB), per beam, and consider QoS and latency.

## Exercises

1. Make all three UEs 14 dB. Which policy now wins on total throughput, and why is the
   gap smaller?
2. Increase `tc_slots` to 1000. How does PF change?
3. Add a fourth, very weak UE at -2 dB. What does max C/I do to it?
