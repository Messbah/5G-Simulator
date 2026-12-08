# Lesson 7 - SINR, CQI and link adaptation

**Level:** basic/intermediate | **Run:** `python examples/07_link_adaptation.py` | **Code:** `fiveg/link.py`

## Concepts

**SINR** = Signal / (Interference + Noise). It is the single number that decides how
fast a user can be served.

Because the channel changes constantly, the UE reports a **CQI** (Channel Quality
Indicator, 1-15) and the base station picks a **modulation and code rate** from the
standard table (3GPP TS 38.214):

| CQI | modulation | bits/RE (efficiency) |
|-----|-----------|---------------------|
| 1-6 | QPSK | 0.15 - 1.18 |
| 7-9 | 16QAM | 1.48 - 2.41 |
| 10-15 | 64QAM | 2.73 - 5.55 |

This is **adaptive modulation and coding (AMC)**: high SINR = dense modulation and
high code rate; low SINR = robust QPSK and strong error protection.

**BLER (block error rate):** the CQI is chosen so that BLER is about **10%**. Failed
blocks are repaired by HARQ retransmissions (Lesson 14). In the simulator, each CQI has a
logistic "waterfall" curve that crosses exactly 10% at its SINR threshold.

**Shannon limit:** `C = log2(1 + SINR)` bit/s/Hz is the theoretical upper bound. NR
stays below it (left-hand plots), but the gap is only a few dB.

## Results (1 layer, 100 MHz, 30 kHz SCS)

| SINR | CQI | modulation | rate |
|------|-----|-----------|------|
| 0 dB | 3 | QPSK | 29.7 Mbit/s |
| 10 dB | 8 | 16QAM | 151 Mbit/s |
| 20 dB | 13 | 64QAM | 357 Mbit/s |
| 25 dB | 15 | 64QAM | 438 Mbit/s |

Rate grows roughly linearly with SINR in dB (about 12-16 Mbit/s per dB here), which
means **doubling the signal power (+3 dB) buys only a modest gain**, while the table
**saturates at CQI 15** (about 22.7 dB). Beyond that no extra SINR helps; only more
**bandwidth or more layers** (Lesson 10) raise the rate. Compare Shannon in the plot:
capacity grows with log2(SINR), so each doubling of SNR adds just 1 bit/s/Hz.

```python
from fiveg import link
link.sinr_to_cqi(10.0)                 # 8
link.rate_mbps(10.0, mu=1, bandwidth_mhz=100, with_bler=True)
```

## Simplifications

The SINR thresholds are teaching approximations, and the model ignores HARQ combining
gains, outer-loop link adaptation and MCS tables with 256QAM. Treat absolute numbers as
indicative.

## Exercises

1. What SINR do you need for 100 Mbit/s with one layer on 100 MHz?
2. Why does `with_bler=True` lower the rate by roughly 10% at a threshold SINR but
   barely at +5 dB?
3. Change `OVERHEAD` in `link.py` to 0.25. How does the rate table change?
