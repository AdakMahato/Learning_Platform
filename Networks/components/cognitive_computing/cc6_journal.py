"""Cognitive Computing Arc 6 - the versioned Sequence Memory Labbook (pure; no Streamlit). Stored through the platform's generic course-artifact API under its OWN key
(`cc6_sequence_memory_labbook`); the Arc 0-5 artifact schemas are untouched. It is a thin parametrisation of the shared `cclab_journal` engine.

Trust model: the labbook stores only what the learner produced - validated gate answers, which include the capstone's delay, hidden size, rate and epoch budget. Everything derived - the worked
product, the BPTT fixture, the recall ladder, the controlled gate diagnostics, the training record, the failure comparison, the stated claim, every completion check and the stage - is
recomputed from the deterministic engine on load/import. A stored or imported 'validated' flag, check result, parameter or metric is never read."""

from __future__ import annotations

from components.cognitive_computing import cc6_gates as G
from components.cognitive_computing import cc6_model as M
from components.cognitive_computing import cc6_scenarios as S
from components.cognitive_computing.cclab_journal import ArcSpec, make_journal, predictions, rounded as _r

ARTIFACT_KEY = "cc6_sequence_memory_labbook"
STAGE_IN_PROGRESS, STAGE_FINAL = "cc6_in_progress", "arc6_sequence_memory_baseline"
CHECK_NAMES = ("The delayed cue", "Unrolling and BPTT terms", "Gradient paths", "LSTM gates", "GRU gates", "The long-delay trial", "Failure diagnosis", "Capstone evidence")
_GROUPS = {i: tuple(g for g in G.GATES if g.startswith(f"m{i + 1}_") and g != "m8_commit") for i in range(8)}
PREDICTION_GATES = (("m8_hypothesis", "risk"),)
DERIVED = ("scenario", "worked_product", "bptt_fixture", "ladder", "gate_diagnostics", "training_record", "failure_comparison", "limitations", "predictions", "failure_diagnosis")


def _derive(jr: dict, P, A) -> dict:
    out: dict = {"scenario": {"canonical_id": S.DATASET_ID, "stress_id": S.STRESS_ID, "train_sequences": S.N_TRAIN, "validation_sequences": S.N_VAL, "validation_used_for": "evaluation only", "fidelity": S.FIDELITY,
                              "note": "synthetic and tiny; not evidence of real-world performance; gated cells are hand-set diagnostics, not trained models"},
                 "worked_product": None, "bptt_fixture": None, "ladder": None, "gate_diagnostics": None, "training_record": None, "failure_comparison": None, "limitations": [],
                 "failure_diagnosis": [g for g in G.GATES if g.startswith("m7_") and P(g)]}
    if P("m3_product"):
        f = S.WORKED["a"] * S.WORKED["local"]
        out["worked_product"] = {"factor": _r(f), "after2": _r(f ** 2), "after4": _r(f ** 4), "illustrative": True}
    if P("m2_accumulate"):
        k = G.K()
        out["bptt_fixture"] = {"givens": {key: (list(v) if isinstance(v, tuple) else v) for key, v in S.FIX.items()}, "h": [_r(v) for v in k.h], "y": _r(k.y), "loss": _r(k.loss), "delta": [_r(v) for v in k.delta], "dWh": _r(k.b["grads"]["Wh"][0][0])}
    if P("m6_ladder"):
        lad = G._ladder()
        out["ladder"] = {"config": dict(S.LADDER_CONFIG), "rows": [{"delay": r["delay"], "val_recall": _r(r["val_recall"], 4)} for r in lad], "first_drop": G.first_fail()}
    if P("m8_gates"):
        ls, gs = M.lstm_run(S.GATE_SEQ, S.PROFILES["keeper"])[-1], M.gru_run(S.GATE_SEQ, S.GRU_PROFILES["keeper"])[-1]
        out["gate_diagnostics"] = {"label": "hand-set gate schedules (not trained)", "lstm_keeper": {"c_final": _r(ls["c"]), "h_final": _r(ls["h"])}, "gru_keeper": {"h_final": _r(gs["h"])},
                                   "profile_behaviour": {n: G.profile_behaviour(n) for n in S.PROFILES} if P("m4_profiles") else None}
    if P("m8_train") and P("m8_delay"):
        r = G.cap_run(jr)
        out["training_record"] = {"dataset_id": S.DATASET_ID, "config": r["config"], "delay": r["delay"], "gradient_sequences": r["gradient_sequences"], "evaluation_sequences": r["evaluation_sequences"],
                                  "final_train_loss": _r(r["history"][-1]["train_loss"]), "final_val_loss": _r(r["history"][-1]["val_loss"]), "final_train_recall": _r(r["history"][-1]["train_recall"], 4),
                                  "final_val_recall": _r(r["history"][-1]["val_recall"], 4), "convention": "readout at the last step; recall = sign(readout) equals the cue"}
    if P("m8_failure"):
        r = G.cap_run(jr)
        p = M.final_params(r)
        va = S.build_sequences(G.cap_cfg(jr)["delay"])["val"]
        out["failure_comparison"] = {"val_recall_reset": _r(M.stream_recall(p, va, True), 4), "val_recall_carry_bug": _r(M.stream_recall(p, va, False), 4), "majority_baseline": 0.5, "persistent_cue_baseline": 1.0}
    if P("m8_limit"):
        out["limitations"] = [{"claim": G.CLAIM_TEXT[G.verdict_for(jr)], "caveats": sorted(A("m8_limit").get("caveats", []))}]
    out["predictions"] = predictions(SPEC, P, A)
    return out


SPEC = ArcSpec(arc="CC6", key=ARTIFACT_KEY, gates=G.G, groups=_GROUPS, check_names=CHECK_NAMES, commit_gate="m8_commit", in_progress_stage=STAGE_IN_PROGRESS, final_stage=STAGE_FINAL,
               saved_check="A valid, saved labbook", derived_keys=DERIVED, derive=_derive, prediction_gates=PREDICTION_GATES)
_J = make_journal(SPEC)

COURSE_ID, KIND, SCHEMA, ARC, MAX_BYTES, CHECK_SAVED = _J.COURSE_ID, _J.KIND, _J.SCHEMA, _J.ARC, _J.MAX_BYTES, _J.CHECK_SAVED
default_journal, normalize, gate_answers, gate_passed, core_checks, arc_checks, is_valid = _J.default_journal, _J.normalize, _J.gate_answers, _J.gate_passed, _J.core_checks, _J.arc_checks, _J.is_valid
recompute, record_gate, export_json, parse_import = _J.recompute, _J.record_gate, _J.export_json, _J.parse_import
