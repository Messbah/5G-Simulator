# Advanced Lesson A06 – PUSCH

**Level:** advanced | **Run:** `python examples/24_pusch.py` | **Code:** `fiveg/pusch.py`

## Plain-language summary

The **PUSCH** (Physical Uplink Shared Channel) is the reply channel — data
the phone sends *up* to the base station. Everything you upload: messages,
photos, video calls, game state.

The uplink is harder than the downlink because the phone runs on a battery.
You cannot just crank up the transmit power. So 5G has a smart **power control**
algorithm: the phone estimates how far away the tower is and transmits just
enough power to arrive with a good signal — no more than necessary.

There is also a choice of waveform. The standard OFDM used in the downlink
creates tall signal spikes (high **PAPR**), which force the phone's power
amplifier to back off, wasting battery. An alternative called **DFT-s-OFDM**
(also known as single-carrier FDMA) spreads the signal more evenly, lowering
the spikes and letting the amplifier work more efficiently — better for phones
at the edge of the cell.

---

## Professional reference

### 1  Waveform choice (TS 38.211 §6.3.1.4)

| Waveform | PAPR | Usage |
|----------|------|-------|
| CP-OFDM | ~11 dB | Good channel conditions |
| DFT-s-OFDM | ~7 dB | Coverage-limited UEs, mandatory for PI/2-BPSK |

DFT-s-OFDM applies a DFT of size M_sc before the OFDM IFFT, which spreads
each symbol across the full bandwidth. M_sc must satisfy the constraint
M_sc = 2^α × 3^β × 5^γ (FFT-friendly factorisation).

### 2  Open-loop power control (TS 38.213 §7.1)

```
P_PUSCH = min(P_max, P_0 + 10·log10(M_PUSCH) + α·PL + ΔTF + f(i))   [dBm]
```

| Parameter | Description |
|-----------|-------------|
| P_0 | Cell-specific base power (configured by RRC, typically −80 to −60 dBm) |
| M_PUSCH | Number of PRBs allocated |
| α ∈ [0,1] | Fractional path-loss compensation (1 = full compensation) |
| PL | Downlink path-loss estimate (used for TDD reciprocity) |
| ΔTF | MCS-dependent delta (higher MCS needs more power) |
| f(i) | Closed-loop correction from TPC commands in DCI |

### 3  UCI on PUSCH (TS 38.212 §6.3.2.4)

If the UE has HARQ-ACK or CSI to report at the same time as PUSCH data, it
**multiplexes** the UCI onto the PUSCH rather than transmitting a PUCCH. The
UCI is rate-matched to steal a fraction of the data REs (up to 20 %).

### 4  Coverage extension

By restricting PUSCH to fewer PRBs, the same P_max delivers higher power
spectral density (W/Hz), improving coverage at the cost of reduced throughput:

```
Coverage gain = 10 · log10(M_full / M_narrow)   [dB]
```

This is the basis for **coverage enhancement** (repetition) in NR RedCap and IoT.

### 5  Uplink grant (TS 38.213 §8.3)

PUSCH is scheduled by a DCI 0_0 or 0_1 from the base station (unless the UE
has a configured grant). The grant carries: resource allocation, MCS, number
of layers, TPC command, HARQ process ID, and NDI.

### Exercises

1. The animation shows CP-OFDM vs DFT-s-OFDM envelopes. At the same average
   power, which one stays within the amplifier limit more often?
2. With P0 = −80 dBm, α = 1, and a path loss of 130 dB, what Tx power does the
   UE use for 1 PRB? For 25 PRBs? Why is narrower sometimes better at the edge?
3. A UE has 2 HARQ-ACK bits and 11 CSI bits to report. If PUSCH has 500 data
   REs available, how many REs are stolen for UCI?
