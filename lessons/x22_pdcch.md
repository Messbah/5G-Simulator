# Advanced Lesson A04 – PDCCH and DCI

**Level:** advanced | **Run:** `python examples/22_pdcch.py` | **Code:** `fiveg/pdcch.py`

## Plain-language summary

The **PDCCH** (Physical Downlink Control Channel) is the timetable board at
the radio station. Before data can flow, the base station must tell every phone
when it gets its turn, which frequencies to use, and what modulation to expect.
Each entry on the board is a small message called a **DCI** (Downlink Control
Information).

The tricky part: the phone does not get a letter saying "your DCI is in slot 7,
position 3". Instead, the base station hides the DCI somewhere in a region of
the grid called a **CORESET** and the phone has to scan every possible hiding
spot. This is called **blind decoding** — the phone tries to decode each
candidate, and knows it found the right one when the CRC checksum passes.

A clever trick called **aggregation level** lets the base station repeat the
DCI across more resource elements for phones with weak signals, trading
capacity for coverage.

---

## Professional reference

### 1  CORESET (TS 38.211 §7.3.2)

A CORESET (Control Resource SET) is a rectangular region of the resource grid
in which PDCCH can be transmitted.

- **N_RB_CORESET**: 6–96 resource blocks (must be a multiple of 6).
- **N_symb_CORESET**: 1–3 OFDM symbols.
- CCEs available = floor(N_RB × N_symb / 6), where 1 CCE = 6 REGs = 6 RBs × 1 sym.
- Precoder-granularity: same-as-REG-bundle or all-contiguous.

### 2  Aggregation levels and candidates (TS 38.213 §10.1)

Each PDCCH candidate occupies AL contiguous CCEs (AL ∈ {1, 2, 4, 8, 16}).
Higher AL provides more coded bits for the same DCI payload → better coverage.

| AL | CCEs used | Approx. min SNR |
|----|-----------|----------------|
| 1 | 1 | >5 dB |
| 2 | 2 | >2 dB |
| 4 | 4 | >−1 dB |
| 8 | 8 | >−4 dB |
| 16 | 16 | >−7 dB |

The gNB configures the number of candidates per AL in the search space
configuration (USS and CSS). The UE blind-decodes all of them every slot.

### 3  DCI formats (TS 38.212 §7.3.1)

| Format | Used for | Approx. size |
|--------|----------|-------------|
| 0_0 | Uplink grant (fallback) | 28 bits |
| 0_1 | Uplink grant (normal) | 40+ bits |
| 1_0 | DL assignment (fallback) | 28 bits |
| 1_1 | DL assignment (normal) | 40+ bits |
| 2_0 | Slot format indication | 16 bits |
| 2_1 | Pre-emption indication | 16 bits |

### 4  Polar coding (TS 38.212 §7.3.3)

DCI bits are encoded with a **polar code** (the first polar code in a commercial
standard). The input is the DCI payload + 24-bit CRC, zero-padded to the nearest
power of 2 (capped at 512 bits). Polar codes approach the Shannon limit for
short block lengths.

### 5  False-alarm probability

With a 24-bit CRC, the probability of a false alarm (wrong candidate passes the
CRC check) is 2^-24 ≈ 6×10^-8 per candidate. With 44 candidates per slot:

```
P_FA = 1 - (1 - 2^-24)^44 ≈ 2.6 × 10^-6 per slot
```

### Exercises

1. In the animation, increase the CORESET to 48 RBs. How many CCEs and
   candidates are now available?
2. Set the SNR to −5 dB. What is the minimum aggregation level that gives
   > 90 % detection probability?
3. Why does the UE not need to know in advance which AL or search space
   position its DCI occupies?
