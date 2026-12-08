# Advanced Lesson A03 – Reference Signals

**Level:** advanced | **Run:** `python examples/21_refsig.py` | **Code:** `fiveg/refsig.py`

## Plain-language summary

The base station and your phone need to know the state of the radio channel
between them — how the signal has been distorted, delayed, and phase-shifted
by the air. They figure this out by sending **known patterns** at known
positions in the resource grid. These are called **reference signals**, or
sometimes **pilot signals**.

Think of them like tuning forks: both sides know exactly what note should
arrive. By comparing what actually arrives with what was expected, the receiver
can measure how the channel changed it, and then undo those changes on the
real data.

There are five families of reference signal in NR, each with a different job:
**DM-RS** helps decode data, **PT-RS** corrects phase drift at high
frequencies, **CSI-RS** helps the phone report channel quality back,
**SRS** lets the base station measure the uplink channel, and **SSB** helps
phones find and synchronise to the cell in the first place.

---

## Professional reference

### 1  DM-RS – Demodulation Reference Signal (TS 38.211 §7.4.1.1)

DM-RS is used by the receiver to estimate the channel and equalise the data
symbols. It is embedded in the same PDSCH/PUSCH allocation as the data, so it
sees the same channel.

| Parameter | Type 1 | Type 2 |
|-----------|--------|--------|
| Frequency density | 1 RE per 2 subcarriers | 1 RE per 3 subcarriers |
| Max antenna ports | 4 | 6 |
| RE overhead (1 sym) | 6 RE/PRB | 4 RE/PRB |

Mapping type **A** places the first DM-RS at symbol 2 or 3 within the slot
(slot-based allocation). Mapping type **B** places it at the first scheduled
symbol (mini-slot allocation, low latency). Additional DM-RS positions
(config 2 and 3) provide more channel tracking for fast-moving UEs.

### 2  PT-RS – Phase Tracking Reference Signal (TS 38.211 §7.4.1.2)

Phase noise from the oscillators at high carrier frequencies (FR2, 24.25–52.6 GHz)
causes inter-carrier interference. PT-RS is a sparse pilot (1–4 symbols, 1
subcarrier per L PRBs) that tracks and corrects this phase rotation.

Activation thresholds (TS 38.214 Table 5.1.6.3-1):
- Used when modulation ≥ 16QAM **and** scheduled BW ≥ 25 PRBs.
- Time density K_PT-RS ∈ {1, 2, 4} (every K symbols).
- Frequency density L_PT-RS ∈ {2, 4} PRBs between consecutive PT-RS REs.

### 3  CSI-RS – Channel State Information Reference Signal (TS 38.211 §7.4.1.5)

CSI-RS is transmitted by the base station to let the UE measure the channel
and report CQI, PMI (precoding matrix indicator), and RI (rank indicator).

- **Density**: 1 or 3 RE per PRB per slot per port.
- **Periodicity**: periodic (every N slots), semi-persistent, or aperiodic (triggered by DCI).
- Up to 32 antenna ports for massive MIMO beam management.
- Zero-Power CSI-RS (ZP-CSI-RS): mutes REs to measure interference.

### 4  SRS – Sounding Reference Signal (TS 38.211 §6.4.1.4)

SRS is transmitted on the uplink to allow the gNB to estimate the UL channel.
In TDD systems it also enables DL/UL channel reciprocity for DL beamforming.

- Comb-2 (every 2 subcarriers) or comb-4 (every 4): reduces overhead.
- Up to 4 antenna ports, 12 cyclic shifts for orthogonality.
- Triggered by DCI 2_3 or RRC semi-persistently.

### 5  SSB – Synchronisation Signal Block (TS 38.211 §7.4.2 / §7.4.3)

The SSB is the first thing a phone hears when it turns on. It contains:

| Component | Length | Purpose |
|-----------|--------|---------|
| PSS (Primary Sync Signal) | 127 RE | Coarse timing, N_ID_2 (0–2) |
| SSS (Secondary Sync Signal) | 127 RE | Cell identity N_ID_1 (0–335) |
| PBCH DM-RS | 144 RE | PBCH channel estimation |
| PBCH | 576 RE | Master information block (MIB) |

Physical cell identity: N_cell_ID = 3 × N_ID_1 + N_ID_2 ∈ {0…1007}.

L_max SSB positions per half-frame: 4 (FR1 ≤ 3 GHz), 8 (FR1 > 3 GHz), 64 (FR2).

### Exercises

1. In the animation, switch DM-RS from mapping type A to B. How do the pilot
   positions change? Why does type B suit low-latency transmissions?
2. At 28 GHz with 256QAM and 50 allocated PRBs, would PT-RS be active?
   What overhead does it add?
3. How many unique cell identities does the PSS/SSS scheme support, and
   why is 1008 a convenient number?
