"""Generates courses/quantum_computing/missions/QCa-Mm.yaml (32 files) and course.yaml from the course-owned content files.
Each learner stage becomes a platform 'visualization' stage that renders through the single registered component id `qc_stage`;
assessed gates carry require_completion: true, other stages do not. A final 'completion' stage closes each mission.
Run:  python tools/qc_build_missions.py          (idempotent; rewrites the generated files)"""

import pathlib
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from components.quantum_computing import qc_content  # noqa: E402

ARCS = {0: ("The Quantum Briefing: Beyond the Bit", "beginner"), 1: ("The Complex-Amplitude Workshop", "beginner"),
        2: ("The Hilbert-Space Observatory", "intermediate"), 3: ("The Measurement Studio", "intermediate")}
# Mission type is chosen per MISSION from its approved signature interaction (never from the arc). Taxonomy = the platform's TYPE_LABELS.
# (an earlier version of this generator used ONE type per arc: that was the root cause of the uniform-type defect)
MISSION_TYPES = {
    "QC0-M1": ("story", "Briefing-room claim: the logistics claim is the narrative frame (signature: system map)."),
    "QC0-M2": ("lab", "Seeded Bernoulli lab and three-model switcher."),
    "QC0-M3": ("workshop", "Amplitude/magnitude/normalization calculations with phasors."),
    "QC0-M4": ("puzzle", "Two-path interference board: predict reinforce or cancel."),
    "QC0-M5": ("lab", "Measurement replay lab (shots, post-measurement state)."),
    "QC0-M6": ("investigation", "Hardware landscape explorer: compare platforms against stated constraints."),
    "QC0-M7": ("investigation", "Claim-investigation board: audit workload, baseline, metric and evidence."),
    "QC0-M8": ("capstone", "Readiness check and myth-buster synthesis of Arc 0."),
    "QC1-M1": ("workshop", "Complex-plane arithmetic by hand."),
    "QC1-M2": ("lab", "Euler/phasor rotator: phase as rotation."),
    "QC1-M3": ("workshop", "Vector builder: addition, scaling, norms."),
    "QC1-M4": ("puzzle", "Span/basis canvas: solve for coordinates, decide independence."),
    "QC1-M5": ("workshop", "Inner-product meter and term-by-term calculation."),
    "QC1-M6": ("lab", "Outer-product matrix builder and projector tests."),
    "QC1-M7": ("puzzle", "Normalization repair bench: find and fix the state."),
    "QC1-M8": ("capstone", "Mathematical calibration: repair a broken state report (integration)."),
    "QC2-M1": ("investigation", "Observatory survey: which collections are vector spaces over which field."),
    "QC2-M2": ("workshop", "Fields, linear combinations, subspaces, complex vs real dimension."),
    "QC2-M3": ("workshop", "Inner-product axioms, Gram matrices, finite Hilbert spaces."),
    "QC2-M4": ("puzzle", "Dirac-notation translation challenge (ket, bra, bracket, outer product)."),
    "QC2-M5": ("lab", "Basis converter: c_new = U-dagger v versus physical evolution."),
    "QC2-M6": ("lab", "Tensor register builder with the |q(n-1)..q0> ordering."),
    "QC2-M7": ("investigation", "Trace inspector: counterexamples and what trace 1 cannot prove."),
    "QC2-M8": ("capstone", "Register assembly studio: build, validate, debug, report."),
    "QC3-M1": ("workshop", "State postulate: validate and classify states and records."),
    "QC3-M2": ("workshop", "Unitary evolution: apply, test, compose operators."),
    "QC3-M3": ("workshop", "Observables and the Born rule, step by step."),
    "QC3-M4": ("lab", "Projective measurement, shot sampling and Wilson intervals."),
    "QC3-M5": ("lab", "X-basis measurement via H then Z."),
    "QC3-M6": ("lab", "Rotated-basis measurement and the sign of the basis change."),
    "QC3-M7": ("investigation", "Probability courtroom: coherent state versus classical ensemble."),
    "QC3-M8": ("capstone", "Predict-run-explain measurement challenge and report."),
}
OUT = ROOT / "courses" / "quantum_computing"
COMPLETE = {0: "You can explain a qubit operationally, without the myths.", 1: "You can calculate with complex amplitudes and vectors correctly.",
            2: "You can work in finite-dimensional Hilbert spaces and assemble registers.", 3: "You can predict, run and explain a quantum measurement."}


def main():
    (OUT / "missions").mkdir(parents=True, exist_ok=True)
    order = []
    for a in range(4):
        title, diff = ARCS[a]
        for m in range(1, 9):
            mid = f"QC{a}-M{m}"
            data = qc_content.load_mission(mid)
            mtype = MISSION_TYPES[mid][0]
            stages = []
            for s in data["stages"]:
                st = {"type": "visualization", "design_id": s["id"].split("-", 1)[1], "title": f"{s['id'].split('-', 2)[2]}: {s['title']}", "component": "qc_stage", "config": {"stage_id": s["id"]}}
                if s["cls"] == "G":
                    st["require_completion"] = True
                stages.append(st)
            gates = sum(1 for s in data["stages"] if s["cls"] == "G")
            stages.append({"type": "completion", "title": f"{mid} complete",
                           "content": f"You passed the {gates} assessed gate(s) of this mission. {COMPLETE[a] if m == 8 else data['mission']['exit']}"})
            doc = {"id": mid, "type": mtype, "arc": f"Arc {a} {chr(0x2014)} {title}", "experience_number": f"{a}.{m}", "experience_index_in_arc": m, "experience_count_in_arc": 8,
                   "title": data["mission"]["title"], "short_description": " ".join(str(data["mission"]["entry"]).split()), "difficulty": diff,
                   "estimated_time": 10 + 2 * len(data["stages"]), "objectives": [" ".join(str(data["mission"]["exit"]).split())], "stages": stages}
            (OUT / "missions" / f"{mid}.yaml").write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
            order.append(mid)
    course = {"id": "quantum_computing", "title": "Quantum Computing", "short_title": "Quantum",
              "description": "What is a qubit actually describing, and what can a quantum experiment legitimately tell us? Start from the claim and the evidence, learn the complex-vector mathematics by hand, and end by predicting, running and explaining measurements. (UCS619 Quantum Computing, Arcs 0-3.)",
              "icon": "⚛️", "level": "undergraduate", "version": "0.1.0", "activity_noun": "missions", "features": {"missions": True, "concepts": False, "sandbox": False},
              "walkthrough": {"unit_group": "Arcs", "example_line": "For example, Arc 0 (\"The Quantum Briefing\") is a run of missions that build correct intuitions about qubits, measurement and quantum-advantage claims before Arc 1 turns to the mathematics."},
              "mission_order": order}
    (OUT / "course.yaml").write_text(yaml.safe_dump(course, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
    print("wrote", len(order), "missions and course.yaml")


if __name__ == "__main__":
    main()
