"""OPTIONAL QC3-M8-S5 lab script. Run it in a SEPARATE environment that has the SDK installed:

    python -m venv .qlab && .qlab/Scripts/activate           (Windows)   # not the Streamlit app environment
    pip install -r labs/quantum_qiskit/requirements-qiskit.txt
    python labs/quantum_qiskit/run_fixture.py --fixture B --shots 2000 --seed 7 > record.json

Then paste record.json into the optional stage in the course. No cloud account, token or QPU is used: only the local Aer simulator.
Qiskit is imported lazily inside main(); the Streamlit app never imports this file."""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from components.quantum_computing.qc_qiskit_bridge import FIXTURES, analytic_probabilities  # noqa: E402  (pure Python, no Qiskit)


def build_circuit(fixture_id: str):
    from qiskit import QuantumCircuit  # lazy: only inside the optional environment

    f = FIXTURES[fixture_id]
    qc = QuantumCircuit(1, 1)
    qc.initialize([complex(*a) for a in f["init"]], 0)
    for op in f["ops"]:
        if op[0] == "h":
            qc.h(0)
        elif op[0] == "ry":
            qc.ry(op[1], 0)
    qc.measure(0, 0)
    return qc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", choices=sorted(FIXTURES), required=True)
    ap.add_argument("--shots", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--opt", type=int, default=1)
    ap.add_argument("--draw", metavar="DIR", help="also save circuit_as_built.png and histogram.png (needs matplotlib and pylatexenc in the lab environment)")
    a = ap.parse_args(argv)
    try:
        import qiskit
        import qiskit_aer
        from qiskit import transpile
        from qiskit_aer import AerSimulator
    except ImportError as e:  # the documented, expected failure when the optional environment is not configured
        print(json.dumps({"error": "Qiskit lab environment not configured", "detail": str(e)}), file=sys.stderr)
        return 2
    qc = build_circuit(a.fixture)
    backend = AerSimulator(seed_simulator=a.seed)
    tqc = transpile(qc, backend, optimization_level=a.opt, seed_transpiler=a.seed)
    counts = backend.run(tqc, shots=a.shots).result().get_counts()
    f = FIXTURES[a.fixture]
    rec = {"fixture_id": a.fixture, "state_amplitudes": [list(x) for x in f["init"]], "measurement_basis": f["basis"], "basis_change_ops": [list(o) for o in f["ops"]],
           "theory": list(analytic_probabilities(a.fixture)), "shots": a.shots, "counts": dict(counts), "backend": backend.name, "simulator_seed": a.seed,
           "qiskit_version": qiskit.__version__, "aer_version": qiskit_aer.__version__, "transpiler_seed": a.seed, "optimization_level": a.opt,
           "circuit_depth": tqc.depth(), "circuit_size": tqc.size(), "classical_bit_map": f["labels"]}
    if a.draw:
        out = pathlib.Path(a.draw)
        out.mkdir(parents=True, exist_ok=True)
        import matplotlib
        matplotlib.use("Agg")
        from qiskit.visualization import plot_histogram
        qc.draw("mpl", fold=-1).savefig(out / "circuit_as_built.png", dpi=150, bbox_inches="tight")
        plot_histogram(counts, title=f"Fixture {a.fixture}: Aer counts ({a.shots} shots)").savefig(out / "histogram.png", dpi=150, bbox_inches="tight")
    print(json.dumps(rec, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
