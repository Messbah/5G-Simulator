# Advanced Lesson A01 – PRACH: Random Access

**Level:** advanced | **Run:** `python examples/19_prach.py` | **Code:** `fiveg/prach.py`

## Plain-language summary

Imagine a new phone turning on for the first time near a 5G tower. The phone
does not yet have a slot booked in the uplink schedule — it cannot just start
transmitting, because it would clash with other phones. So it uses a special
"knock on the door" procedure called **random access**.

The phone picks a short musical pattern called a **preamble** and fires it at
the tower. The tower listens, recognises the pattern, and figures out how far
away the phone is from the timing of the echo. It then replies with a timing
correction and an uplink grant, so the phone can join the normal data flow.

The preamble is built from a mathematical pattern called a **Zadoff-Chu
sequence**. It has a handy property: even if two phones send different
variants of the same pattern at the same time, the tower can tell them apart.
The number of variants is controlled by a parameter called **Ncs** — think of
it as the gap between filing slots. A smaller gap means more phones can try
at once, but the tower cannot tell far-away phones from close ones as easily.

---

## Professional reference

### 1  Preamble generation (TS 38.211 §6.3.3)

The base sequence is a **Zadoff-Chu (ZC)** sequence of length *L*:

```
x_u(n) = exp( -j π u n(n+1) / L ),   0 ≤ n < L
```

where *u* is the **root index** (1 ≤ u ≤ L−1, gcd(u, L) = 1).

| Format | Waveform | L | Δf (kHz) | Supported μ |
|--------|----------|---|-----------|-------------|
| 0 | Long CP-OFDM | 839 | 1.25 | 0 |
| 1 | Long CP-OFDM | 839 | 1.25 | 0 |
| 2 | Long CP-OFDM | 839 | 5 | 0,1 |
| 3 | Long CP-OFDM | 839 | 5 | 0,1 |
| A1–C2 | Short | 139 | 15–60 | 0–3 |

A **preamble** is a cyclic shift of a ZC root by *v·Ncs* samples, where
*v* = 0, 1, …, floor(L/Ncs)−1.  Each shift is orthogonal to all others from
the same root.

### 2  Root Sequence Index (RSI)

The **logical root sequence index** (0–837 for L=839) maps to the physical ZC
root *u* via TS 38.211 Table 6.3.3.1-3. The RSI is configured by the network
in `prach-RootSequenceIndex` (SIB1). Sequential roots are used until 64
preambles are populated.

### 3  Ncs and cell radius

For the **unrestricted set** (cells with low Doppler spread), valid Ncs values
are listed in TS 38.211 Table 6.3.3.1-5:

| Ncs | Preambles/root | Max cell radius (approx.) |
|-----|---------------|--------------------------|
| 13 | 64 | 1.6 km |
| 22 | 38 | 2.7 km |
| 38 | 22 | 4.7 km |
| 76 | 11 | 9.3 km |
| 419 | 2 | >50 km (rural) |

Ncs = 0 means only one preamble per root (no cyclic shifts allowed; maximum
delay tolerance).

### 4  RACH procedure (TS 38.213 §8)

```
UE                          gNB
 |---- Msg1: preamble ------->|   PRACH occasion (time+freq fixed by SIB1)
 |<--- Msg2: RAR (RA-RNTI) ---|   Random Access Response: TA command + UL grant
 |---- Msg3: RRC request ----->|   First uplink data on PUSCH (Lesson A06)
 |<--- Msg4: contention res.--|   RRC connection / contention resolution HARQ
```

**RA-RNTI** is derived from the PRACH occasion's slot, symbol and frequency
index (TS 38.321 §5.1.3), so each occasion has a unique address.

**Back-off**: if two UEs pick the same preamble (collision), neither gets an
RAR and both wait a random back-off interval (0–960 ms) before retrying.

### 5  Detection threshold

The gNB computes the peak-to-noise ratio of the received cross-correlation.
If it exceeds a threshold η (configured by `preambleReceivedTargetPower` +
path-gain estimate), the preamble is declared detected. The timing advance
(TA) is read from the sample offset of the peak:

```
TA_samples = argmax |XCORR(rx, candidate)|²
TA_command = round( TA_samples * T_s * 16 · 2^μ )   (TS 38.213 eq. 4.2-1)
```

### Exercises

1. In the animation, increase Ncs to 76. How does the number of available
   preambles change? What does that mean for a crowded cell?
2. Set the SNR slider to −5 dB. Does the detection still succeed? Why does
   the cross-correlation technique help in noise?
3. How many simultaneous random-access attempts can a cell support in one
   PRACH occasion with Ncs=13 and three PRACH occasions per subframe?
