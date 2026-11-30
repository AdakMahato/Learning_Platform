"""Lab bench, energy consumption as a labelled proxy (syllabus Model Optimization, item "lowering energy consumption"). Pure engine (no Streamlit).

EVERYTHING HERE IS AN ESTIMATE IN NORMALIZED ENERGY UNITS (EU): assumed relative costs for teaching comparisons. They are not joules, not measured power and not measured energy use, and no
conclusion drawn from them says what real hardware would do.

The approved baseline (owner decision O8, recorded in SYLLABUS_GAP_CLOSURE_PLAN.md section D1, B4): one multiply-accumulate in 32-bit floating point costs 1.0 EU, one multiply-accumulate on an
8-bit integer weight costs 0.25 EU, and one synaptic event (a spike delivered to one target) costs 0.3 EU. The workload is one inference of a dense layer with 64 inputs and 32 outputs
(2 048 multiply-accumulates); the spiking version receives 30 spikes, each delivered to the 32 outputs (960 synaptic events). The four configurations:
  * dense, 32-bit floating point:       MACs x E_MAC32
  * dense, 8-bit integer weights:        MACs x E_MAC8
  * pruned (half of the weights removed), on hardware that skips zero weights:  MACs x (1 - pruned fraction) x E_MAC32      (without zero-skipping hardware: MACs x E_MAC32, i.e. no saving)
  * spiking:                             spikes x fan-out x E_EVENT
The learner may vary the sensitivity parameters (relative costs, spike count, pruned fraction, zero-skipping, number of inferences); the baseline values stay fixed and visible."""

from __future__ import annotations

from dataclasses import dataclass, replace

N_IN, N_OUT = 64, 32
MACS = N_IN * N_OUT                                     # 2 048
FAN_OUT = N_OUT
CONFIGS = ("dense_32", "dense_8bit", "pruned", "spiking")
NAMES = {"dense_32": "Dense, 32-bit float", "dense_8bit": "Dense, 8-bit weights", "pruned": "Pruned (zero weights skipped)", "spiking": "Spiking"}
DISCLAIMER = ("These are estimated normalized energy units (EU): assumptions for teaching comparisons. They are not joules, not measured power and not measured physical energy consumption. "
              "Real energy depends on the chip, memory traffic, data movement, clock and utilisation, none of which is modelled here.")
NOT_ESTABLISHED = ("This proxy does not establish how much energy any real device would use, that a smaller model uses less energy, that spikes are cheaper than multiplications, "
                   "or that the ranking would survive a measurement.")


@dataclass(frozen=True)
class Assumptions:
    e_mac32: float = 1.0
    e_mac8: float = 0.25
    e_event: float = 0.3
    spikes: int = 30
    pruned_fraction: float = 0.5
    skip_zeros: bool = True
    inferences: int = 1


BASELINE = Assumptions()
RANGES = {"e_mac8": (0.05, 1.0), "e_event": (0.05, 3.0), "spikes": (0, 128), "pruned_fraction": (0.0, 0.9), "inferences": (1, 1000)}


def validate(a: Assumptions) -> Assumptions:
    for name, (lo, hi) in RANGES.items():
        v = getattr(a, name)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or not lo <= v <= hi:
            raise ValueError(f"{name} must be a number from {lo} to {hi}, got {v!r}")
    if a.e_mac32 != BASELINE.e_mac32:
        raise ValueError("the 32-bit multiply-accumulate cost is the unit of this proxy (1.0 EU) and is not varied")
    if not isinstance(a.skip_zeros, bool):
        raise ValueError("skip_zeros must be true or false")
    if not isinstance(a.spikes, int) or not isinstance(a.inferences, int):
        raise ValueError("spikes and inferences must be whole numbers")
    return a


def per_inference(a: Assumptions = BASELINE) -> dict[str, float]:
    validate(a)
    kept = MACS * (1.0 - a.pruned_fraction) if a.skip_zeros else float(MACS)
    return {"dense_32": MACS * a.e_mac32, "dense_8bit": MACS * a.e_mac8, "pruned": kept * a.e_mac32, "spiking": a.spikes * FAN_OUT * a.e_event}


def totals(a: Assumptions = BASELINE) -> dict[str, float]:
    return {k: v * a.inferences for k, v in per_inference(a).items()}


def events(a: Assumptions = BASELINE) -> int:
    return a.spikes * FAN_OUT


def break_even_event_cost(a: Assumptions = BASELINE, against: str = "dense_32") -> float:
    """The cost per synaptic event at which the spiking layer costs exactly as much as `against`; infinite if there are no events."""
    cost = per_inference(a)[against]
    ev = events(a)
    return float("inf") if ev == 0 else cost / ev


def cheapest(a: Assumptions = BASELINE) -> list[str]:
    c = per_inference(a)
    low = min(c.values())
    return [k for k in CONFIGS if abs(c[k] - low) < 1e-12]


def sweep(name: str, values, base: Assumptions = BASELINE) -> list[dict]:
    """Vary one sensitivity parameter and report the cheapest configuration at each value."""
    rows = []
    for v in values:
        a = replace(base, **{name: v})
        c = per_inference(a)
        rows.append({name: v, **c, "cheapest": cheapest(a)})
    return rows


def flips(rows: list[dict]) -> list[tuple]:
    """Adjacent sweep values between which the cheapest configuration changes."""
    return [(r0, r1) for r0, r1 in zip(rows, rows[1:]) if r0["cheapest"] != r1["cheapest"]]
