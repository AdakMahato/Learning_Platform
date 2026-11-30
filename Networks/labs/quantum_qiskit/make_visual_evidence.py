"""OPTIONAL (isolated Qiskit environment only): executes every QC3-M8 Qiskit exercise on the LOCAL Aer simulator and saves
  * circuit diagrams drawn by Qiskit from the executed QuantumCircuit objects (as built, and as transpiled/submitted to Aer),
  * histograms plotted from the exact Aer counts (raw Qiskit keys kept; course labels |q(n-1)..q0>, q0 rightmost),
  * one JSON record per exercise (raw counts, course-normalised counts, theory, Wilson interval, metadata).

    <qlab>/Scripts/python labs/quantum_qiskit/make_visual_evidence.py OUT_DIR [--shots 4000] [--seed 7]

Needs qiskit, qiskit-aer, matplotlib, pylatexenc, numpy. No account, token, cloud backend or QPU. The Streamlit app never imports this file."""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from components.quantum_computing import qc_math as qm  # noqa: E402
from components.quantum_computing.qc_qiskit_bridge import FIXTURES, analytic_probabilities, compare_to_theory, validate_record  # noqa: E402
from run_fixture import build_circuit  # noqa: E402


def course_label(key: str) -> str:
    """Qiskit prints classical bit n-1 leftmost and bit 0 rightmost: exactly the course's |q(n-1)..q0> text, so the mapping is the identity on the bit string."""
    return key.replace(" ", "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--shots", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    import qiskit
    import qiskit_aer
    from qiskit import QuantumCircuit, transpile
    from qiskit.visualization import plot_histogram
    from qiskit_aer import AerSimulator

    backend = AerSimulator(seed_simulator=a.seed)
    meta = {"qiskit_version": qiskit.__version__, "aer_version": qiskit_aer.__version__, "matplotlib_version": matplotlib.__version__, "numpy_version": np.__version__,
            "backend": backend.name, "simulator_method": str(backend.options.method), "shots": a.shots, "simulator_seed": a.seed, "transpiler_seed": a.seed}
    index = []

    def draw(qc, path, title):
        fig = qc.draw("mpl", fold=-1, scale=1.0, style={"name": "iqp"})
        fig.suptitle(title, fontsize=10)
        fig.savefig(path, dpi=150, bbox_inches="tight")
        plt.close(fig)

    def histogram(counts, labels_for_key, theory, shots, path, title, xlabel):
        keys = sorted(counts, key=lambda k: int(k.replace(" ", ""), 2))
        labs = [labels_for_key(k) for k in keys]
        obs = [counts[k] for k in keys]
        fig, ax = plt.subplots(figsize=(max(5, 1.0 * len(keys) + 3), 3.8))
        bars = ax.bar(range(len(keys)), obs, color="#4C78A8", label="Observed count (Aer, this run)")
        if theory is not None:
            ax.scatter(range(len(keys)), [shots * t for t in theory], marker="D", s=70, color="#E45756", edgecolor="black", zorder=3, label="Expected count N p (analytic)")
        for j, (b, v) in enumerate(zip(bars, obs)):
            top = max(v, shots * theory[j] if theory is not None else v)
            ax.annotate(f"{v}\n({v / shots:.4f})", (b.get_x() + b.get_width() / 2, top + shots * 0.03), ha="center", va="bottom", fontsize=8)
        ax.set_xticks(range(len(keys)), labs, rotation=0 if len(keys) <= 4 else 45)
        ax.set_xlabel(xlabel); ax.set_ylabel("Count"); ax.set_title(f"{title}\nshots = {shots}; sum of plotted counts = {sum(obs)}", fontsize=10)
        ax.set_ylim(0, max(max(obs), shots * max(theory) if theory else 0) * 1.25)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.28 if len(keys) <= 4 else -0.35), ncol=1, fontsize=8)
        fig.savefig(path, dpi=150, bbox_inches="tight")
        plt.close(fig)
        return {"plotted_labels": labs, "plotted_counts": obs}

    # ---------------------------------------------------------------- A, B, C (the designed fixtures)
    for fid in sorted(FIXTURES):
        d = out / f"fixture_{fid}"
        d.mkdir(parents=True, exist_ok=True)
        qc = build_circuit(fid)
        tqc = transpile(qc, backend, optimization_level=1, seed_transpiler=a.seed)
        draw(qc, d / "circuit_as_built.png", f"Fixture {fid}: circuit as built (state preparation, basis change, measurement)")
        draw(tqc, d / "circuit_transpiled_for_aer.png", f"Fixture {fid}: circuit submitted to Aer (after transpile)")
        draw(qc, d / "circuit_as_built.svg", f"Fixture {fid}") if False else None
        res = backend.run(tqc, shots=a.shots).result()
        counts = dict(res.get_counts())
        f = FIXTURES[fid]
        labs = f["labels"]
        theory = analytic_probabilities(fid)
        plotted = histogram(counts, lambda k: labs[k[-1]], theory, a.shots, d / "histogram_course_labels.png",
                            f"Fixture {fid} ({f['basis']} basis): Aer counts with analytic expectation", "Outcome (course label)")
        fig = plot_histogram(counts, title=f"Fixture {fid}: official qiskit.visualization.plot_histogram of the raw Aer counts")
        fig.savefig(d / "histogram_qiskit_plot_histogram_raw.png", dpi=150, bbox_inches="tight")
        plt.close(fig)
        rec = {"fixture_id": fid, "state_amplitudes": [list(x) for x in f["init"]], "measurement_basis": f["basis"], "basis_change_ops": [list(o) for o in f["ops"]],
               "theory": list(theory), "shots": a.shots, "counts": counts, "backend": backend.name, "simulator_seed": a.seed, "qiskit_version": qiskit.__version__,
               "aer_version": qiskit_aer.__version__, "transpiler_seed": a.seed, "optimization_level": 1, "circuit_depth": tqc.depth(), "circuit_size": tqc.size(),
               "classical_bit_map": labs}
        problems = validate_record(rec)
        cmp = compare_to_theory(rec)
        rec_out = {"record": rec, "validator_problems": problems, "comparison": {k: (list(v) if isinstance(v, tuple) else v) for k, v in cmp.items()}, "raw_counts": counts,
                   "course_normalised_counts": {labs[k[-1]]: v for k, v in counts.items()}, "plotted": plotted, "circuit_text_as_built": str(qc.draw("text", fold=-1)),
                   "circuit_text_transpiled": str(tqc.draw("text", fold=-1)), "metadata": meta}
        (d / "result.json").write_text(json.dumps(rec_out, indent=1), encoding="utf-8")
        index.append({"exercise": f"fixture {fid}", "dir": d.name, "validator_ok": not problems, "theory_inside_wilson": cmp["theory_inside_interval"]})

    # ---------------------------------------------------------------- shot-count variants of the three designed fixtures (the design lets the learner change shots)
    d = out / "shot_variants"
    d.mkdir(parents=True, exist_ok=True)
    variants = []
    for fid in sorted(FIXTURES):
        for shots in (100, 1000):
            qc = build_circuit(fid)
            tqc = transpile(qc, backend, optimization_level=1, seed_transpiler=a.seed)
            counts = dict(backend.run(tqc, shots=shots).result().get_counts())
            f = FIXTURES[fid]
            labs = f["labels"]
            theory = analytic_probabilities(fid)
            plotted = histogram(counts, lambda k, labs=labs: labs[k[-1]], theory, shots, d / f"fixture_{fid}_shots_{shots}.png", f"Fixture {fid}: Aer counts, {shots} shots (finite-shot noise is expected)", "Outcome (course label)")
            rec = {"fixture_id": fid, "state_amplitudes": [list(x) for x in f["init"]], "measurement_basis": f["basis"], "basis_change_ops": [list(o) for o in f["ops"]], "theory": list(theory), "shots": shots,
                   "counts": counts, "backend": backend.name, "simulator_seed": a.seed, "qiskit_version": qiskit.__version__, "aer_version": qiskit_aer.__version__, "transpiler_seed": a.seed,
                   "optimization_level": 1, "circuit_depth": tqc.depth(), "circuit_size": tqc.size(), "classical_bit_map": labs}
            cmp = compare_to_theory(rec)
            variants.append({"fixture": fid, "shots": shots, "validator_problems": validate_record(rec), "p0_theory": cmp["p0_theory"], "frequency": cmp["frequency"], "deviation": cmp["frequency"] - cmp["p0_theory"],
                             "wilson": list(cmp["wilson"]), "theory_inside_interval": cmp["theory_inside_interval"], "record": rec, "plotted": plotted})
            (d / f"record_{fid}_{shots}.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    (d / "result.json").write_text(json.dumps({"variants": variants, "metadata": meta}, indent=1), encoding="utf-8")
    index.append({"exercise": "shot variants (A/B/C x 100, 1000 shots)", "dir": "shot_variants", "validator_ok": all(not v["validator_problems"] for v in variants),
                  "theory_inside_wilson": all(v["theory_inside_interval"] for v in variants)})

    # ---------------------------------------------------------------- supplementary parameterised rotated-basis cases (beyond the three designed fixtures; labelled as such)
    d = out / "rotated_supplementary"
    d.mkdir(parents=True, exist_ok=True)
    rot = []
    for label, th in (("pi_3", math.pi / 3), ("pi_2", math.pi / 2), ("2pi_3", 2 * math.pi / 3)):
        qc = QuantumCircuit(1, 1)
        qc.ry(-th, 0)                                  # basis change for measuring |0> in the rotated basis {R(theta)|0>, R(theta)|1>}: apply R(-theta) then Z
        qc.measure(0, 0)
        tqc = transpile(qc, backend, optimization_level=1, seed_transpiler=a.seed)
        counts = dict(backend.run(tqc, shots=a.shots).result().get_counts())
        p0 = math.cos(th / 2) ** 2                    # analytic: |<b0|0>|^2 = cos^2(theta/2)
        k0 = counts.get("0", 0)
        lo, hi = qm.wilson_interval(k0, a.shots)
        draw(qc, d / f"circuit_theta_{label}.png", f"|0> measured in the basis rotated by theta = {label.replace('_', '/')}: Ry(-theta) then Z")
        plotted = histogram(counts, lambda k: "b" + k[-1], (p0, 1 - p0), a.shots, d / f"histogram_theta_{label}.png", f"Rotated basis theta = {label.replace('_', '/')}: Aer counts", "Outcome (rotated-basis label)")
        rot.append({"theta": label, "theta_value": th, "counts": counts, "p0_analytic": p0, "frequency": k0 / a.shots, "deviation": k0 / a.shots - p0, "wilson": [lo, hi], "theory_inside_interval": lo <= p0 <= hi, "plotted": plotted,
                    "circuit_text": str(qc.draw("text", fold=-1))})
    (d / "result.json").write_text(json.dumps({"cases": rot, "metadata": meta, "note": "Supplementary; the approved design fixes exactly three fixtures (A, B, C) and C is theta = pi/2."}, indent=1), encoding="utf-8")
    index.append({"exercise": "rotated-basis supplementary (theta = pi/3, pi/2, 2pi/3)", "dir": "rotated_supplementary", "theory_inside_wilson": all(r["theory_inside_interval"] for r in rot)})

    # ---------------------------------------------------------------- register-order exercises (2 and 3 qubits)
    d = out / "bit_order"
    d.mkdir(parents=True, exist_ok=True)
    rows = []
    for n in (2, 3):
        for value in range(2 ** n):
            qc = QuantumCircuit(n, n)
            for i in range(n):
                if (value >> i) & 1:
                    qc.x(i)
            qc.barrier()
            qc.measure(range(n), range(n))
            tqc = transpile(qc, backend, seed_transpiler=1)
            counts = dict(backend.run(tqc, shots=50).result().get_counts())
            want = format(value, f"0{n}b")
            ok = list(counts) == [want]
            draw(qc, d / f"basis_{n}q_{want}.png", f"{n}-qubit basis state |{want}> (q{n - 1}..q0): X on every qubit whose label bit is 1")
            rows.append({"qubits": n, "course_label": f"|{want}>", "raw_qiskit_counts": counts, "course_normalised": {course_label(k): v for k, v in counts.items()}, "ok": ok})
    qc = QuantumCircuit(2, 2); qc.h(0); qc.cx(0, 1); qc.x(1); qc.barrier(); qc.measure([0, 1], [0, 1])
    tqc = transpile(qc, backend, seed_transpiler=1)
    counts = dict(backend.run(tqc, shots=a.shots).result().get_counts())
    draw(qc, d / "superposition_01_plus_10.png", "(|01> + |10>)/sqrt2 built as H(q0), CNOT(q0->q1), X(q1)")
    plotted = histogram(counts, course_label, (0.5, 0.5) if set(counts) == {"01", "10"} else None, a.shots, d / "histogram_superposition_01_plus_10.png",
                        "(|01>+|10>)/sqrt2: Aer counts, labels |q1 q0>", "Register state |q1 q0> (q0 rightmost)")
    rows.append({"qubits": 2, "course_label": "(|01>+|10>)/sqrt2", "raw_qiskit_counts": counts, "course_normalised": {course_label(k): v for k, v in counts.items()},
                 "ok": set(counts) == {"01", "10"} and abs(counts["01"] / a.shots - 0.5) < 0.05, "plotted": plotted})
    qc = QuantumCircuit(3, 3)
    qc.h(0); qc.x(1); qc.barrier(); qc.measure(range(3), range(3))
    tqc = transpile(qc, backend, seed_transpiler=1)
    counts = dict(backend.run(tqc, shots=a.shots).result().get_counts())
    draw(qc, d / "three_qubit_register_0_x_plus.png", "|0>(q2) (x) |1>(q1) (x) |+>(q0): X on q1, H on q0 (nonzero indices 2 and 3)")
    plotted = histogram(counts, course_label, (0.5, 0.5) if set(counts) == {"010", "011"} else None, a.shots, d / "histogram_three_qubit_register.png",
                        "3-qubit register |q2 q1 q0>: expected labels 010 and 011", "Register state |q2 q1 q0> (q0 rightmost)")
    rows.append({"qubits": 3, "course_label": "|0>(x)|1>(x)|+> (q2 q1 q0)", "raw_qiskit_counts": counts, "course_normalised": {course_label(k): v for k, v in counts.items()},
                 "ok": set(counts) == {"010", "011"} and abs(counts["011"] / a.shots - 0.5) < 0.05, "plotted": plotted})
    (d / "result.json").write_text(json.dumps({"rows": rows, "metadata": meta}, indent=1), encoding="utf-8")
    index.append({"exercise": "bit order (2q: 4 states, 3q: 8 states, Bell-like superposition, 3-qubit register)", "dir": "bit_order", "all_ok": all(r["ok"] for r in rows)})
    (out / "index.json").write_text(json.dumps({"metadata": meta, "index": index}, indent=1), encoding="utf-8")
    ok = all(i.get("validator_ok", True) and i.get("theory_inside_wilson", True) and i.get("all_ok", True) for i in index)
    print("RESULT", "PASS" if ok else "FAIL", json.dumps(index))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
