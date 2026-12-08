# Advanced Lesson A02 – The NR Baseband Chain

**Level:** advanced | **Run:** `python examples/20_baseband.py` | **Code:** `fiveg/baseband.py`

## Plain-language summary

Before 5G can send your data over the air it has to pass through a production
line of seven stages, each with one job. Think of it like packing a fragile
parcel: you wrap the item, put it in a padded box, label it, and hand it to
the courier. Each step protects and prepares the data for the next one.

The stages are:

1. **CRC** – attach a checksum so the receiver can spot errors.
2. **Code block segmentation** – split large blocks into manageable chunks.
3. **LDPC coding** – add extra "repair bits" so the receiver can fix errors.
4. **Rate matching** – choose how many coded bits to actually send based on the channel quality and how many resource elements are available.
5. **Scrambling** – XOR the bits with a pseudorandom sequence so errors look random to the decoder.
6. **QAM mapping** – turn groups of bits into complex symbols (the "dots" in a constellation diagram).
7. **OFDM modulation** – place each symbol on a different subcarrier using an IFFT, add a guard interval (cyclic prefix), and transmit.

The receiver does all of this in reverse.

---

## Professional reference

### 1  Transport block CRC (TS 38.212 §5.1)

A 24-bit CRC (CRC-24A, polynomial 0x1864CFB) is appended to the transport
block before coding. If the TB is split into multiple code blocks, each code
block also gets its own 24-bit CRC (CRC-24B). The receiver checks the CRC
after decoding and signals ACK or NACK via HARQ (Lesson 14).

### 2  LDPC base graphs (TS 38.212 §5.2 / §6.2)

5G NR uses two LDPC base graphs:

| Base Graph | For | Systematic columns | Max code block |
|------------|-----|--------------------|----------------|
| BG1 | TBS > 3824 bits or R > 0.67 | 22 | 8448 bits |
| BG2 | Small TBs or low code rates | 10 | 3840 bits |

Each base graph is *lifted* by a factor Z (from the standard set 2…384) to
match the actual code block size. The minimum Z satisfying
`sys_cols × Z ≥ K'` (where K' is the number of information bits per CB) is
chosen (TS 38.212 Table 5.3.2-1).

### 3  Rate matching and circular buffer (TS 38.212 §5.4.2)

The LDPC encoder outputs a mother codeword of length
`N = (22 + 68) × Z` (BG1) or `(10 + 52) × Z` (BG2). The coded bits are
placed in a circular buffer. The rate matcher reads out exactly
`E = N_RE × Q_m × ν × R_target` bits by wrapping around if necessary,
producing repetition (R < 1 of the buffer) or puncturing (R > 1). Each HARQ
retransmission starts at a different redundancy version (RV) offset
(RV ∈ {0, 2, 3, 1} in that order).

### 4  Scrambling (TS 38.211 §7.3.1.1)

The coded bits are XOR-ed with a length-231−1 Gold sequence initialised from
the cell ID and RNTI. Scrambling randomises burst errors, improving LDPC
performance, and prevents one cell from decoding another cell's data.

### 5  QAM modulation (TS 38.211 §7.3.1.2)

| Modulation | Qm | Bits/symbol | Approx. min SINR |
|------------|-----|-------------|-----------------|
| QPSK | 2 | 2 | −3 dB |
| 16QAM | 4 | 4 | 7 dB |
| 64QAM | 6 | 6 | 15 dB |
| 256QAM | 8 | 8 | 22 dB |

Symbols use Gray coding: adjacent constellation points differ by exactly one
bit, so a small noise excursion causes at most one bit error.

### 6  OFDM and the cyclic prefix (TS 38.211 §5.3)

The IFFT maps frequency-domain symbols to time. The cyclic prefix (CP) —
the last CP samples prepended to the symbol — absorbs multipath echoes up to
length TCP, preventing inter-symbol interference. Normal CP: 144 samples at
15 kHz (μ=0), 72 samples at 30 kHz (μ=1). The first symbol in each
half-frame is longer by 512κ samples.

### 7  TBS calculation (TS 38.214 §5.1.3.2)

```
N_info = S × R × Q_m × ν × N_PRB × 12
```
where S is the scaling factor (usually 1), R is the target code rate from
the MCS table, ν is the number of layers, and N_PRB is the allocated PRBs.
N_info is then quantised to the nearest standard TBS using a two-step
rounding procedure (above/below 3824 bits).

### Exercises

1. In the animation, increase the code rate to 0.95. What happens to the
   packet size as it passes through the LDPC stage?
2. Switch to QPSK vs 256QAM. How does the symbol count change for the same
   number of bits? Why does 256QAM need a much cleaner channel?
3. With N_PRB = 25, 1 layer, 64QAM and R = 0.49, what is the approximate TBS?
