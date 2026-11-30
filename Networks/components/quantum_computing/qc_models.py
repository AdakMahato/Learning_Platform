"""Pure teaching models behind QC0 interactions (no Streamlit)."""

from __future__ import annotations

from fractions import Fraction


def classical_scan(n: int) -> dict:
    """Stop-on-hit linear scan of n candidates with a uniformly placed single target."""
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        raise ValueError("candidate count must be a positive integer")
    return {"n": n, "mean": Fraction(n + 1, 2), "worst": n, "best": 1}


def evidence_rows(card: dict, algorithm_only: list, end_to_end: list, view: str) -> list[str]:
    """Rows shown on the investigation card for the selected view; end-to-end adds the overhead rows."""
    if view not in ("algorithm_only", "end_to_end"):
        raise ValueError("view must be 'algorithm_only' or 'end_to_end'")
    rows = list(card.values()) + list(algorithm_only)
    return rows + list(end_to_end) if view == "end_to_end" else rows


# ---------------------------------------------------------------- QC0-M2 models
def bernoulli_experiment(p0: float, n: int, seed: int) -> dict:
    """Classical Bernoulli bit with P(0)=p0. Theory, expected counts, observed seeded counts and frequency are SEPARATE fields.
    Sampling is the course SplitMix64-v1 stream (non-cryptographic): outcome 0 when u < p0."""
    from components.quantum_computing import qc_math
    if not isinstance(p0, (int, float)) or isinstance(p0, bool) or not (0.0 <= p0 <= 1.0):
        raise ValueError("p0 must lie in [0, 1]")
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        raise ValueError("trial count must be a positive integer")
    k0, k1 = qc_math.sample_binary(float(p0), n, seed)
    lo, hi = qc_math.wilson_interval(k0, n)
    return {"theory": (p0, 1 - p0), "n": n, "seed": seed, "expected": (n * p0, n * (1 - p0)), "observed": (k0, k1),
            "frequency": (k0 / n, k1 / n), "wilson0": (lo, hi)}


def qubit_phase_state(p0: float, phi: float) -> list[complex]:
    """(sqrt(p0), e^{i phi} sqrt(1-p0)) - the coherent state of the three-model switcher."""
    import cmath, math
    if not (0.0 <= p0 <= 1.0):
        raise ValueError("p0 must lie in [0, 1]")
    return [complex(math.sqrt(p0)), cmath.exp(1j * phi) * math.sqrt(1 - p0)]


def three_models(p0: float, phi: float) -> dict:
    """Z-basis description of the three QC0-M2-S4 models. Only the qubit has an amplitude pair (hence a relative phase)."""
    from components.quantum_computing import qc_math
    psi = qubit_phase_state(p0, phi)
    return {"deterministic": {"z": (1.0, 0.0), "phase": None},
            "classical": {"z": (p0, 1 - p0), "phase": None},
            "qubit": {"z": tuple(qc_math.born_probabilities(psi)), "phase": phi, "amplitudes": tuple(psi)}}


# ---------------------------------------------------------------- QC0-M6 models (synthetic, illustrative)
WORKLOADS = {"chain": ("Neighbour chain (4 qubits)", [(0, 1), (1, 2), (2, 3)]),
             "dense": ("Dense, all pairs (4 qubits)", [(a, b) for a in range(4) for b in range(a + 1, 4)])}
PROFILES = {"A": {"connectivity": "line", "f2q": 0.995, "readout": 0.992, "crosstalk": 0.010},
            "B": {"connectivity": "all-to-all", "f2q": 0.990, "readout": 0.999, "crosstalk": 0.015},
            "C": {"connectivity": "line", "f2q": 0.998, "readout": 0.985, "crosstalk": 0.030}}


def routing_burden(pairs, connectivity: str) -> int:
    """Illustrative swap count with a FIXED qubit order (no compiler): on a line, a pair at distance d needs d-1 swaps; all-to-all needs none."""
    if connectivity not in ("line", "all-to-all"):
        raise ValueError("connectivity must be 'line' or 'all-to-all'")
    if connectivity == "all-to-all":
        return 0
    return sum(max(0, abs(a - b) - 1) for a, b in pairs)


def meets_workload(profile: dict, need_line: bool, min_readout: float, max_crosstalk: float) -> dict:
    """Per-criterion pass/fail. need_line means 'native nearest-neighbour edges': an all-to-all device contains them, a line device is exactly them."""
    return {"connectivity": True if not need_line else profile["connectivity"] in ("line", "all-to-all"),
            "readout": profile["readout"] >= min_readout, "crosstalk": profile["crosstalk"] <= max_crosstalk}
