"""Duplexing: how the downlink and the uplink share the radio.

* FDD (frequency-division duplex): two separate bands, one for each
  direction. Both directions are on all the time.
* TDD (time-division duplex): one band, used in turns. A repeating pattern
  of slots says who may talk: D = downlink (base station -> phone),
  U = uplink (phone -> base station), S = special slot that switches from
  downlink to uplink. The special slot has some downlink symbols, a silent
  guard period, and some uplink symbols.

Why the guard period: the base station's last downlink symbol reaches a
far-away phone d/c later, and that phone must start its uplink d/c early so
it arrives on time (timing advance). The silence must cover the whole round
trip 2d/c, which sets the largest cell radius.

Reference: 3GPP TS 38.213 section 11.1 (slot formats), TS 38.211 (timing advance).
"""
from __future__ import annotations

from .nr import C, SYMBOLS_PER_SLOT, Numerology

SPECIAL_DEFAULT = (10, 2, 2)      # downlink symbols, guard symbols, uplink symbols

PATTERNS = {
    "DDDSU": "3 downlink, 1 special, 1 uplink (common at 3.5 GHz)",
    "DDDDDDDSUU": "7 downlink, 1 special, 2 uplink (5 ms period)",
    "DDSUU": "2 downlink, 1 special, 2 uplink (more uplink)",
    "DSUUU": "1 downlink, 1 special, 3 uplink (uplink heavy)",
}


def parse_pattern(pattern: str) -> str:
    pattern = pattern.strip().upper()
    if not pattern or any(c not in "DSU" for c in pattern):
        raise ValueError("a TDD pattern uses only the letters D, S and U")
    return pattern


def check_special(special) -> tuple:
    dl, gp, ul = special
    if min(dl, gp, ul) < 0 or dl + gp + ul != SYMBOLS_PER_SLOT:
        raise ValueError("special slot must split 14 symbols into downlink, guard and uplink")
    return int(dl), int(gp), int(ul)


def symbol_directions(pattern: str, special=SPECIAL_DEFAULT) -> str:
    """One letter per OFDM symbol over one pattern period: D, U or G (guard)."""
    dl, gp, ul = check_special(special)
    out = []
    for c in parse_pattern(pattern):
        out.append({"D": "D" * 14, "U": "U" * 14, "S": "D" * dl + "G" * gp + "U" * ul}[c])
    return "".join(out)


def symbol_split(pattern: str, special=SPECIAL_DEFAULT) -> dict:
    """Share of time for downlink, uplink and guard."""
    s = symbol_directions(pattern, special)
    n = len(s)
    return {"dl": s.count("D") / n, "ul": s.count("U") / n, "guard": s.count("G") / n}


def period_ms(pattern: str, mu: int) -> float:
    return len(parse_pattern(pattern)) * Numerology(mu).slot_ms


def tdd_rates(full_rate_mbps: float, pattern: str, special=SPECIAL_DEFAULT) -> tuple:
    """Downlink and uplink rate when one carrier is shared in time.
    ``full_rate_mbps`` is what the carrier gives if it sends in one direction all the time."""
    sp = symbol_split(pattern, special)
    return full_rate_mbps * sp["dl"], full_rate_mbps * sp["ul"]


def guard_radius_km(mu: int, guard_symbols: int, switch_us: float = 0.0) -> float:
    """Largest cell radius whose round trip fits in the guard period.
    ``switch_us`` is time the radios need to switch between sending and receiving."""
    guard_us = guard_symbols * Numerology(mu).symbol_us - switch_us
    return max(guard_us, 0.0) * 1e-6 * C / 2 / 1000


def round_trip_us(radius_km: float) -> float:
    return 2 * radius_km * 1000 / C * 1e6


def _opportunities(pattern: str, mu: int, special, direction: str) -> list:
    """Start times (ms, within one period) when a transmission in ``direction`` can begin."""
    dl, gp, ul = check_special(special)
    sym = Numerology(mu).slot_ms / SYMBOLS_PER_SLOT
    starts = []
    for i, c in enumerate(parse_pattern(pattern)):
        t0 = i * Numerology(mu).slot_ms
        if c == direction:
            starts.append(t0)
        elif c == "S":
            if direction == "D" and dl > 0:
                starts.append(t0)
            if direction == "U" and ul > 0:
                starts.append(t0 + (dl + gp) * sym)
    return starts


def mean_wait_ms(pattern: str, mu: int, direction: str, special=SPECIAL_DEFAULT) -> float:
    """Average time a packet that arrives at a random moment waits for the next
    chance to send in ``direction`` ("D" or "U")."""
    if direction not in ("D", "U"):
        raise ValueError("direction must be 'D' or 'U'")
    per = period_ms(pattern, mu)
    starts = _opportunities(pattern, mu, special, direction)
    if not starts:
        return float("inf")
    gaps = [b - a for a, b in zip(starts, starts[1:] + [starts[0] + per])]
    return sum(g * g / 2 for g in gaps) / per


def fdd_mean_wait_ms(mu: int) -> float:
    """FDD can send in both directions in every slot: wait half a slot on average."""
    return Numerology(mu).slot_ms / 2


def conflict_fraction(a: str, b: str, special=SPECIAL_DEFAULT) -> float:
    """Share of time where one cell sends downlink while its neighbour receives
    uplink (cross-link interference). Patterns are repeated to a common length."""
    sa, sb = symbol_directions(a, special), symbol_directions(b, special)
    from math import gcd
    n = len(sa) * len(sb) // gcd(len(sa), len(sb))
    sa, sb = sa * (n // len(sa)), sb * (n // len(sb))
    bad = sum(1 for x, y in zip(sa, sb) if {x, y} == {"D", "U"})
    return bad / n
