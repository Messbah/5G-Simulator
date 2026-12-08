"""fiveg - a small, readable 5G NR simulator for learning.

Modules, in lesson (reading) order:
    nr          numerology, frame structure, peak rate       (Lesson 1)
    ofdm        OFDM subcarriers and the cyclic prefix        (Lesson 2)
    duplex      TDD vs FDD, slot patterns, the guard period   (Lesson 3)
    propagation path loss, noise, the link budget             (Lesson 4)
    channel     fading and Doppler                            (Lesson 5)
    wideband    frequency-selective (wideband) fading         (Lesson 6)
    link        SINR -> CQI -> modulation -> throughput       (Lesson 7)
    chanest     channel estimation from pilots (DMRS)         (Lesson 8)
    network     multi-cell layout, interference, capacity     (Lesson 9)
    mimo        beamforming and spatial multiplexing          (Lesson 10)
    access      initial access: beam sweep and random access  (Lesson 11)
    scheduler   MAC scheduling policies                       (Lesson 12)
    mobility    handover between cells                         (Lesson 13)
    harq        error-correcting codes and HARQ combining     (Lesson 14)
    ldpc        LDPC coding, the waterfall, the HARQ buffer    (Lesson 15)
    corenet     the 5G core network and QoS                   (Lesson 16)
    slicing     network slicing                               (Lesson 17)
    latency     latency budget and URLLC reliability          (Lesson 18)
"""
from . import (access, chanest, channel, corenet, duplex, harq, latency, ldpc, link,
               mimo, mobility, network, nr, ofdm, propagation, scheduler, slicing, wideband)
# Advanced lessons
from . import prach, baseband, refsig, pdcch, pdsch, pusch, pucch

__all__ = ["access", "chanest", "channel", "corenet", "duplex", "harq", "latency",
           "ldpc", "link", "mimo", "mobility", "network", "nr", "ofdm", "propagation",
           "scheduler", "slicing", "wideband",
           "prach", "baseband", "refsig", "pdcch", "pdsch", "pusch", "pucch"]
__version__ = "0.3.0"
