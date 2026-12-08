"""Network slicing: sharing one carrier between eMBB, URLLC and mMTC slices."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Slice:
    name: str
    demand_mbps: float
    min_share: float = 0.0      # guaranteed fraction of capacity (0..1)
    priority: int = 1           # lower number = served first when borrowing


@dataclass
class SliceResult:
    allocated: dict
    satisfaction: dict          # allocated / demand (1.0 = fully served)
    utilisation: float          # used capacity / total capacity

    def unmet(self, slices) -> dict:
        return {s.name: max(0.0, s.demand_mbps - self.allocated[s.name]) for s in slices}


def _validate(capacity_mbps: float, slices) -> None:
    if capacity_mbps <= 0:
        raise ValueError("capacity must be positive")
    if sum(s.min_share for s in slices) > 1.0 + 1e-9:
        raise ValueError("sum of min_share must be <= 1")


def _result(capacity_mbps, slices, alloc) -> SliceResult:
    sat = {s.name: (1.0 if s.demand_mbps <= 0 else min(1.0, alloc[s.name] / s.demand_mbps))
           for s in slices}
    return SliceResult(alloc, sat, sum(alloc.values()) / capacity_mbps)


def allocate_static(capacity_mbps: float, slices) -> SliceResult:
    """Hard partitioning: each slice only ever gets its reserved share."""
    _validate(capacity_mbps, slices)
    alloc = {s.name: min(s.demand_mbps, s.min_share * capacity_mbps) for s in slices}
    return _result(capacity_mbps, slices, alloc)


def allocate_dynamic(capacity_mbps: float, slices) -> SliceResult:
    """Guarantee each slice its reserved share, then lend unused capacity.

    Step 1: every slice gets min(demand, guaranteed share).
    Step 2: leftover capacity goes to slices with unmet demand in priority order.
    """
    _validate(capacity_mbps, slices)
    alloc = {s.name: min(s.demand_mbps, s.min_share * capacity_mbps) for s in slices}
    leftover = capacity_mbps - sum(alloc.values())
    for s in sorted(slices, key=lambda s: s.priority):
        if leftover <= 0:
            break
        extra = min(leftover, s.demand_mbps - alloc[s.name])
        if extra > 0:
            alloc[s.name] += extra
            leftover -= extra
    return _result(capacity_mbps, slices, alloc)
