# 5G Simulator - learn how 5G works by running it

A small, readable Python simulator of the 5G NR radio and network, with **25 lessons**
across two sections — 18 foundation lessons (basic to intermediate) and 7 advanced lessons
for professionals covering the physical channel details. Every lesson has a runnable script
that prints key numbers and saves a plot, so you can change a parameter and see what happens.

It is a **teaching tool**, not a standards-compliant link/system-level simulator:
models are simplified and noted as such in each lesson.

## Setup

Requires Python 3.10+.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Run

### In the browser (read the lessons and run the simulations)

```powershell
python serve.py --open                # opens http://127.0.0.1:8000
```

Pick a lesson on the left. The lesson text is on the left of the page; the **Try it**
panel next to it has two tabs:

- **Watch it work** - an animation of the mechanism in that lesson, running in your
  browser: slots ticking past, symbols with echoes, waves adding up, a beam swinging towards a user, the
  scheduler picking a phone each slot, a car handing over between cells, slices
  sharing a pipe, a packet travelling to the phone, phones fighting for a random-access slot. Use Play/Pause, Step and Speed,
  change the settings while it runs, and read **What is happening** for a plain-language
  explanation of the current moment. Many animations can be dragged (phones, users).
- **Detailed results** - the full simulation from the Python package: plots, headline
  numbers and tables for the settings you choose.

*Wide view* gives the simulation the full page width. The animations use a JavaScript
copy of the same formulas as the `fiveg` package, and the test suite checks that both
give the same numbers. Works offline (no CDN files) and on a phone-sized screen.

The server listens on `127.0.0.1` only. It has no login and each request runs a real
simulation, so do not expose it with `--host 0.0.0.0` on an untrusted network.

### From the command line

```powershell
python examples\01_numerology.py      # one lesson
python examples\run_all.py            # all lessons; plots go to outputs\
python -m pytest                      # test suite (physics, web API, animations)
```

The animation tests need [Node.js](https://nodejs.org) on the PATH; without it they
are skipped and everything else still runs.

## Lessons

The lessons are numbered in **reading order**: read 1 to 18 for the full foundation picture,
then A1 to A7 for the advanced physical-channel detail.

### Foundation lessons

| # | lesson | level | you will learn |
|---|--------|-------|----------------|
| 1 | [Numerology and peak rate](lessons/01_numerology.md) | basic | subcarrier spacing, slots, PRBs, 3GPP peak-rate formula |
| 2 | [OFDM and the cyclic prefix](lessons/02_ofdm.md) | basic | subcarriers, echoes, why every symbol starts with a copy of its end |
| 3 | [TDD and FDD](lessons/03_duplexing.md) | basic | downlink and uplink sharing the radio, slot patterns, the guard period |
| 4 | [Path loss and link budget](lessons/04_path_loss.md) | basic | free space vs urban models, noise, why mmWave has short range |
| 5 | [Fading and Doppler](lessons/05_fading.md) | basic | Rayleigh/Rician fading, UE speed, coherence time |
| 6 | [Wideband fading](lessons/06_wideband.md) | basic/inter. | frequency-selective fading, delay spread, coherence bandwidth, frequency diversity |
| 7 | [SINR, CQI and link adaptation](lessons/07_link_adaptation.md) | basic/inter. | CQI table, modulation, BLER, Shannon limit |
| 8 | [Channel estimation (DMRS)](lessons/08_channel_estimation.md) | intermediate | pilots, least-squares + interpolation, aliasing, noise averaging |
| 9 | [Cellular networks](lessons/09_network.md) | intermediate | hex layouts, interference, coverage, densification |
| 10 | [Beamforming and MIMO](lessons/10_mimo_beamforming.md) | intermediate | array gain, spatial multiplexing, diversity, MU-MIMO |
| 11 | [Initial access](lessons/11_initial_access.md) | intermediate | SSB beam sweep, random access, collisions, power ramping |
| 12 | [MAC scheduling](lessons/12_scheduling.md) | intermediate | round robin, max C/I, proportional fair, fairness |
| 13 | [Mobility and handover](lessons/13_handover.md) | intermediate | A3 event, hysteresis, TTT, ping-pong |
| 14 | [Error correction and HARQ](lessons/14_harq.md) | basic/inter. | extra bits that fix errors, retransmissions, soft combining |
| 15 | [LDPC channel coding](lessons/15_ldpc.md) | intermediate | parity-check matrix, belief propagation, the waterfall, the HARQ buffer |
| 16 | [The 5G core network](lessons/16_core_network.md) | intermediate | network functions, registration, data sessions, QoS, edge computing |
| 17 | [Network slicing](lessons/17_slicing.md) | intermediate | eMBB/URLLC/mMTC, static vs dynamic sharing |
| 18 | [Latency and URLLC](lessons/18_latency_urllc.md) | intermediate | latency budget, mini-slots, HARQ, reliability |

### Advanced lessons (for professionals)

| # | lesson | 3GPP refs | you will learn |
|---|--------|-----------|----------------|
| A1 | [PRACH – Random Access](lessons/x19_prach.md) | TS 38.211 §6.3.3, TS 38.213 §8 | ZC sequences, Ncs, preamble detection, RACH procedure |
| A2 | [Baseband chain](lessons/x20_baseband.md) | TS 38.212, TS 38.214 §5.1.3 | CRC, LDPC base graphs, rate matching, QAM, OFDM, TBS |
| A3 | [Reference signals](lessons/x21_refsig.md) | TS 38.211 §7.4 | DM-RS, PT-RS, CSI-RS, SRS, PSS/SSS/SSB |
| A4 | [PDCCH and DCI](lessons/x22_pdcch.md) | TS 38.211 §7.3.2, TS 38.212 §7.3.1, TS 38.213 §10 | CORESET, aggregation levels, polar coding, blind decoding |
| A5 | [PDSCH](lessons/x23_pdsch.md) | TS 38.214 §5.1 | MCS tables, TBS calculation, RIV, multi-layer |
| A6 | [PUSCH](lessons/x24_pusch.md) | TS 38.213 §7.1, TS 38.212 §6.3 | DFT-s-OFDM, PAPR, power control, UCI multiplexing |
| A7 | [PUCCH](lessons/x25_pucch.md) | TS 38.211 §6.3.2 | formats 0–4, HARQ-ACK, SR, CSI, multiplexing |

How the lessons fit together:

* **1-3, the signal:** how data is laid out in time and frequency, and how the two directions share it.
* **4-6, the channel:** what happens to the signal on the way, including real wideband fading.
* **7-8, the link:** choosing a modulation, and measuring the channel to do it.
* **9-10, the network and antennas:** many cells, interference, and beams.
* **11-13, the phone in the network:** getting connected, sharing the cell, moving between cells.
* **14-15, coding and retransmission:** fixing errors, and the LDPC code behind it.
* **16-18, the services:** the core network, slices, and low latency.

The advanced lessons each start with a plain-language summary, then go into professional
depth with 3GPP spec references, formulas, and exercises.
## Project layout

```
fiveg/        the simulator library (one module per topic)
webapp/       the web UI: FastAPI app, parameterised simulations, static frontend
              (webapp/static/anim/ holds the in-browser animations, one per lesson)
serve.py      starts the web UI
examples/     one runnable script per lesson + run_all.py
lessons/      the teaching text (the web UI renders these files)
tests/        pytest suite (checks the physics against known values + the web API)
outputs/      generated plots (created on first run)
```

Using the library directly:

```python
from fiveg import nr, link, network
nr.peak_rate_mbps(mu=1, bandwidth_mhz=100, layers=4)    # 2337 Mbit/s
link.rate_mbps(sinr_db=15, mu=1, bandwidth_mhz=100)     # 262 Mbit/s, 1 layer
```

## Reproducibility

Results that depend on random numbers (fading, shadowing, UE drops) can vary a little
between runs unless the script fixes a seed. Numbers quoted in the lessons come from
the scripts as shipped.

## Standards referenced

3GPP TS 38.211 (frame structure), 38.214 (CQI table), 38.306 (peak rates), 38.331
(measurement events), 38.101 (PRB tables), 38.901 (channel model).
