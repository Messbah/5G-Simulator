# Advanced Lesson A05 – PDSCH

**Level:** advanced | **Run:** `python examples/23_pdsch.py` | **Code:** `fiveg/pdsch.py`

## Plain-language summary

The **PDSCH** (Physical Downlink Shared Channel) is the cargo ship of 5G —
it carries the actual user data: web pages, video, files, everything. While the
PDCCH (Lesson A04) gives the schedule, the PDSCH is where the payload rides.

The base station packs your data into a **transport block**, encodes it with
LDPC, maps it onto a chosen modulation and code rate (from the **MCS table**),
and places it on the allocated resource blocks. The phone unpacks it in reverse.

The key numbers that determine how much data you get in one slot are: how many
resource blocks you are given, what modulation is chosen, the code rate, and
how many spatial layers are used (Lesson 10). These are all set by the
scheduler (Lesson 12) based on what the channel can support.

---

## Professional reference

### 1  Resource allocation (TS 38.214 §5.1.2)

**Type 0** uses an RBG (resource block group) bitmap. Each bit controls a
group of 2–16 PRBs.

**Type 1** uses an RIV (Resource Indicator Value) encoding a contiguous
allocation (start + length in one integer):
```
RIV = N_BWP × (l - 1) + s     if l ≤ ⌊N_BWP/2⌋ + 1
RIV = N_BWP × (N_BWP - l + 1) + (N_BWP - 1 - s)   otherwise
```

### 2  MCS tables (TS 38.214 Table 5.1.3.1-1 / -2)

| Table | Max modulation | Usage |
|-------|---------------|-------|
| 1 | 64QAM | General NR (most common) |
| 2 | 256QAM | High SNR, good channel |
| 3 | 64QAM, low SE | URLLC, narrow UE capability |
| 4 | 64QAM w/ red. OH | Shared channel w/ PDCCH |

Each MCS index specifies Qm (bits/symbol) and a target code rate × 1024.

### 3  TBS calculation (TS 38.214 §5.1.3.2)

```
N_info = N_PRB × N_RE_per_PRB × R × Q_m × ν
```

where N_RE = 12 × 14 − DM-RS_RE − N_oh (overhead REs).

Quantisation: if N_info ≤ 3824, round down to the nearest standard step.
Otherwise, use the rounded formula: `C × round((N_info − 24) / C) + 24`.

### 4  Multi-layer transmission (TS 38.211 §7.3.1.3)

PDSCH supports 1–8 layers (up to 4 layers on a single codeword for most UE
categories). The TBS scales linearly with the number of layers ν, so 4-layer
MIMO quadruples the theoretical peak rate.

### 5  HARQ and NDI (TS 38.212 §7.3.1)

Each PDSCH carries a 1-bit **NDI** (new data indicator) in the DCI. When the
gNB retransmits after a NACK, the NDI stays the same (soft-combining intended).
When a new transport block is sent, the NDI is toggled. This is the fundamental
handshake of the HARQ protocol (Lesson 14).

### Exercises

1. With MCS 20, 52 PRBs, 2 layers and 30 kHz SCS, what is the approximate
   throughput? How does it change if you switch to 256QAM (table 2)?
2. Why do MCS indices 28–31 appear in the DCI but have no entry in the TBS
   table? (Hint: re-transmission.)
3. Calculate the RIV for a 20-PRB allocation starting at PRB 10, BWP size 100.
