# Advanced Lesson A07 – PUCCH

**Level:** advanced | **Run:** `python examples/25_pucch.py` | **Code:** `fiveg/pucch.py`

## Plain-language summary

The **PUCCH** (Physical Uplink Control Channel) is the phone's reply postcard.
Every time the base station sends data, the phone needs to say "got it" (ACK)
or "please send again" (NACK). It also uses PUCCH to raise its hand and ask
for data (Scheduling Request, SR) or report how good the channel is (CSI).

PUCCH is small — usually just 1 or 2 bits — so it uses a completely different
approach from the PUSCH data channel. Instead of transmitting a coded block, it
picks a specific mathematical **sequence** (cyclic shift of a Zadoff-Chu
pattern) where the choice of sequence *is* the message. This is very robust in
noise.

For bigger payloads (more carriers to acknowledge in carrier aggregation, or a
full CSI report) PUCCH has longer formats that look more like miniature PUSCH
transmissions.

---

## Professional reference

### 1  PUCCH formats (TS 38.211 §6.3.2)

| Format | Symbols | Bits | Coding | Use case |
|--------|---------|------|--------|----------|
| 0 | 1–2 | 1–2 | Sequence (no DM-RS) | HARQ-ACK, SR |
| 1 | 4–14 | 1–2 | OCC × Format 0 seq | Same, better coverage |
| 2 | 1–2 | 3–11 | Polar + QPSK | Small CSI reports |
| 3 | 4–14 | >2 | Polar + QPSK + DM-RS | Large UCI, CA HARQ-ACK |
| 4 | 4–14 | >2 | Same as 3 + OCC | Multiplexing up to 4 UEs |

### 2  Format 0 / 1: sequence-based detection (TS 38.211 §6.3.2.3 / §6.3.2.4)

Format 0 transmits one of 12 cyclic shifts of a low-PAPR ZC sequence. The
gNB correlates the received signal against all 12 candidates:

```
CS ∈ {0, 2, 3, 4, 6, 8, 9, 10}  → ACK
CS ∈ {1, 5, 7, 11}              → DTX (no transmission)
```

Format 1 spreads Format 0 over 4–14 symbols using an Orthogonal Cover Code
(OCC), enabling up to 7 UEs to share the same resource.

### 3  Format 2: polar-coded UCI (TS 38.212 §6.3.1.3)

Short UCI (3–11 bits) is encoded with a **Reed-Muller** or **polar** code,
modulated as QPSK, and mapped to 1–2 symbols × 1–16 PRBs. DM-RS occupies
every third subcarrier within the allocation.

Required PRBs ≈ ⌈UCI_bits / 22⌉ (22 coded bits per PRB).

### 4  Multiplexing (TS 38.213 §9.2)

Formats 0/1/4 allow multiple UEs on the same PUCCH resource via:
- **Cyclic shifts** (Format 0/1): up to 12 UEs on the same RE set.
- **OCC** (Format 1/4): 7 (Format 1) or 4 (Format 4) orthogonal codes.

### 5  PUCCH resource indicator (PRI)

The gNB signals which PUCCH resource to use via a 3-bit **PRI** field in DCI
1_0 / 1_1. The UE maps this to one of up to 8 configured PUCCH resources.

### 6  Power control (TS 38.213 §7.2)

Similar to PUSCH but with its own P_0 and α parameters. PUCCH typically uses
a higher P_0 target than PUSCH to ensure reliable control delivery.

### Exercises

1. In the animation, increase the UCI bits slider past 2. Watch the format
   automatically switch from 0/1 to 2/3. Why does the stripe get wider?
2. With Format 1, how many UEs can share one PUCCH resource? What limits this?
3. At −5 dB SNR, which format has the highest detection probability for 2
   HARQ-ACK bits, and why?
