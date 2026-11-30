"""QC3-M8 optional Qiskit route: pure-Python bridge. This module NEVER imports qiskit / qiskit_aer / IBM runtime.
It holds the fixture circuit specs (data), the independent analytic simulation of those specs with the course engine, the bit-label
conversion, the run-record schema and the comparison against theory. The isolated script (labs/quantum_qiskit/run_fixture.py) imports
Qiskit lazily, inside its own environment, and produces a JSON record this module can validate. The built-in simulator remains the full path."""

from __future__ import annotations

import importlib.util
import json
import math

from components.quantum_computing import qc_math as qm

S2 = 1 / math.sqrt(2)
THIRD = complex(math.cos(math.pi / 3), math.sin(math.pi / 3))

FIXTURES = {
    "A": {"basis": "Z", "init": [(math.sqrt(3) / 2, 0.0), (0.0, 0.5)], "ops": [], "labels": {"0": "0", "1": "1"}, "theory": (0.75, 0.25)},
    "B": {"basis": "X", "init": [(S2, 0.0), (S2 * THIRD.real, S2 * THIRD.imag)], "ops": [("h",)], "labels": {"0": "+", "1": "-"}, "theory": (0.75, 0.25)},
    "C": {"basis": "rotated theta=pi/2", "init": [(1.0, 0.0), (0.0, 0.0)], "ops": [("ry", -math.pi / 2)], "labels": {"0": "b0", "1": "b1"}, "theory": (0.5, 0.5)},
}
REQUIRED_FIELDS = ("fixture_id", "state_amplitudes", "measurement_basis", "basis_change_ops", "theory", "shots", "counts", "backend", "simulator_seed",
                   "qiskit_version", "aer_version", "transpiler_seed", "optimization_level", "circuit_depth", "circuit_size", "classical_bit_map")


def qiskit_available() -> bool:
    """True if the optional SDK can be found. Uses find_spec so nothing is imported."""
    try:
        return importlib.util.find_spec("qiskit") is not None and importlib.util.find_spec("qiskit_aer") is not None
    except (ImportError, ValueError):
        return False


def _matrix(op):
    if op[0] == "h":
        return [[S2 + 0j, S2 + 0j], [S2 + 0j, -S2 + 0j]]
    if op[0] == "ry":
        c, s = math.cos(op[1] / 2), math.sin(op[1] / 2)
        return [[c + 0j, -s + 0j], [s + 0j, c + 0j]]
    raise ValueError(f"unknown operation {op[0]!r}")


def analytic_probabilities(fixture_id: str) -> tuple[float, float]:
    """Independent of Qiskit: apply the fixture's declared ops to its initial state with the course engine; Z-detector probabilities."""
    f = FIXTURES[fixture_id]
    psi = [complex(*a) for a in f["init"]]
    for op in f["ops"]:
        psi = qm.matvec(_matrix(op), psi)
    p = qm.born_probabilities(psi)
    return float(p[0]), float(p[1])


def qiskit_counts_to_course(counts: dict, fixture_id: str) -> dict:
    """Map measured classical-bit strings to the course outcome labels. Single measured qubit: key '0' or '1'. For multi-bit keys Qiskit
    prints the HIGHEST classical bit on the left (little-endian), so the bit for classical register index 0 is the RIGHTMOST character."""
    labels = FIXTURES[fixture_id]["labels"]
    out = {labels["0"]: 0, labels["1"]: 0}
    for key, n in counts.items():
        bit = str(key).replace(" ", "")[-1]
        if bit not in labels or int(n) < 0:
            raise ValueError(f"unexpected measurement key {key!r} or count {n!r}")
        out[labels[bit]] += int(n)
    return out


def validate_record(rec: dict) -> list[str]:
    """Return a list of problems (empty = the record has the full required metadata and consistent counts)."""
    problems = [f"missing field: {f}" for f in REQUIRED_FIELDS if f not in rec]
    if problems:
        return problems
    if rec["fixture_id"] not in FIXTURES:
        problems.append(f"unknown fixture_id {rec['fixture_id']!r}")
        return problems
    try:
        mapped = qiskit_counts_to_course(rec["counts"], rec["fixture_id"])
    except ValueError as e:
        return [str(e)]
    if sum(mapped.values()) != rec["shots"]:
        problems.append(f"counts sum to {sum(mapped.values())}, not shots = {rec['shots']}")
    if rec["classical_bit_map"] != FIXTURES[rec["fixture_id"]]["labels"]:
        problems.append("classical_bit_map does not match the declared outcome labels")
    return problems


def compare_to_theory(rec: dict) -> dict:
    """Empirical frequency, expected count and 95% Wilson interval for outcome label '0-side' versus the analytic probability."""
    probs = validate_record(rec)
    if probs:
        raise ValueError("; ".join(probs))
    fid = rec["fixture_id"]
    labels = FIXTURES[fid]["labels"]
    mapped = qiskit_counts_to_course(rec["counts"], fid)
    k0, n = mapped[labels["0"]], rec["shots"]
    p0 = analytic_probabilities(fid)[0]
    lo, hi = qm.wilson_interval(k0, n)
    return {"fixture": fid, "p0_theory": p0, "k0": k0, "shots": n, "frequency": k0 / n, "expected": n * p0, "wilson": (lo, hi), "theory_inside_interval": lo <= p0 <= hi,
            "note": "The sampled counts need not equal the built-in simulator's counts or seed stream; they are compared with the analytic probability."}


def parse_record(text: str) -> dict:
    try:
        rec = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"not valid JSON: {e}") from e
    if not isinstance(rec, dict):
        raise ValueError("a run record must be a JSON object")
    return rec
