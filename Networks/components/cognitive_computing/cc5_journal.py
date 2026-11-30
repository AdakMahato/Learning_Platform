"""Cognitive Computing Arc 5 - the versioned Error Trail Labbook (pure; no Streamlit). Stored through the platform's generic course-artifact API under its OWN key
(`cc5_error_trail_labbook`); the Arc 0-4 artifact schemas are untouched. It is a thin parametrisation of the shared `cclab_journal` engine.

Trust model: the labbook stores only what the learner produced - validated gate answers, which include the capstone's width, rate and epoch budget. Everything derived - the worked
update, the backprop fixture, the training record (every loss, the best checkpoint), the baseline comparison, the stated claim, every completion check and the stage - is recomputed from
the deterministic engine on load/import. A stored or imported 'validated' flag, check result, parameter or metric is never read."""

from __future__ import annotations

from components.cognitive_computing import cc5_gates as G
from components.cognitive_computing import cc5_scenarios as S
from components.cognitive_computing.cclab_journal import ArcSpec, make_journal, predictions, rounded as _r

ARTIFACT_KEY = "cc5_error_trail_labbook"
STAGE_IN_PROGRESS, STAGE_FINAL = "cc5_in_progress", "arc5_error_trail_baseline"
CHECK_NAMES = ("Error, residual and loss", "Derivatives as local slope", "The chain rule", "The update step", "Backpropagation", "Training curves and checkpoints", "Failure diagnosis", "Capstone evidence")
_GROUPS = {i: tuple(g for g in G.GATES if g.startswith(f"m{i + 1}_") and g != "m8_commit") for i in range(8)}
PREDICTION_GATES = (("m8_hypothesis", "claim"),)
DERIVED = ("scenario", "worked_update", "backprop_fixture", "training_record", "baseline_comparison", "limitations", "predictions", "failure_diagnosis")


def _derive(jr: dict, P, A) -> dict:
    out: dict = {"scenario": {"canonical_id": S.DATASET_ID, "noisy_id": S.NOISY_ID, "train_rows": len(S.TRAIN_IDX), "validation_rows": len(S.VAL_IDX), "validation_used_for": "evaluation and checkpoint choice only",
                              "fidelity": S.FIDELITY, "note": "synthetic and tiny; not evidence of real-world performance; the output is not a probability"},
                 "worked_update": None, "backprop_fixture": None, "training_record": None, "baseline_comparison": None, "limitations": [], "failure_diagnosis": [g for g in G.GATES if g.startswith("m7_") and P(g)]}
    if P("m4_worked"):
        s = G.K().worked
        out["worked_update"] = {"givens": dict(S.WORKED), **{k: _r(v) for k, v in s.items()}}
    if P("m5_update"):
        b = G.bp2()
        out["backprop_fixture"] = {"givens": dict(S.BP2), "z": _r(b["z"]), "h": _r(b["h"]), "yhat": _r(b["yhat"]), "delta": _r(b["delta"]),
                                   "gradients": {k: ([_r(x) for x in v] if isinstance(v, list) else _r(v)) for k, v in b["g"].items()}, "loss_before": _r(b["loss"]), "loss_after": _r(b["loss_new"])}
    if P("m8_checkpoint"):
        r = G.cap_for(jr)
        be = r["best_epoch"]
        out["training_record"] = {"dataset_id": S.NOISY_ID, "config": r["config"], "gradient_rows": [S.ROW_IDS[i] for i in r["gradient_rows"]], "evaluation_rows": [S.ROW_IDS[i] for i in r["evaluation_rows"]],
                                  "best_epoch": be, "best_train_loss": _r(r["history"][be]["train_loss"]), "best_val_loss": _r(r["history"][be]["val_loss"]), "final_epoch": r["final_epoch"],
                                  "final_train_loss": _r(r["history"][-1]["train_loss"]), "final_val_loss": _r(r["history"][-1]["val_loss"]), "convention": "mean half-squared error; residual e = yhat - t"}
    if P("m8_compare"):
        b, r = G.cap_baseline(), G.cap_for(jr)
        out["baseline_comparison"] = {"baseline": {"w": _r(b["w"]), "b": _r(b["b"]), "train_loss": _r(b["train_loss"]), "val_loss": _r(b["val_loss"])}, "network_val_loss": _r(r["history"][r["best_epoch"]]["val_loss"]),
                                      "verdict": G.verdict_for(jr), "same_split": True}
    if P("m8_limit"):
        out["limitations"] = [{"claim": G.CLAIM_TEXT[G.verdict_for(jr)], "caveats": sorted(A("m8_limit").get("caveats", []))}]
    out["predictions"] = predictions(SPEC, P, A)
    return out


SPEC = ArcSpec(arc="CC5", key=ARTIFACT_KEY, gates=G.G, groups=_GROUPS, check_names=CHECK_NAMES, commit_gate="m8_commit", in_progress_stage=STAGE_IN_PROGRESS, final_stage=STAGE_FINAL,
               saved_check="A valid, saved labbook", derived_keys=DERIVED, derive=_derive, prediction_gates=PREDICTION_GATES)
_J = make_journal(SPEC)

COURSE_ID, KIND, SCHEMA, ARC, MAX_BYTES, CHECK_SAVED = _J.COURSE_ID, _J.KIND, _J.SCHEMA, _J.ARC, _J.MAX_BYTES, _J.CHECK_SAVED
default_journal, normalize, gate_answers, gate_passed, core_checks, arc_checks, is_valid = _J.default_journal, _J.normalize, _J.gate_answers, _J.gate_passed, _J.core_checks, _J.arc_checks, _J.is_valid
recompute, record_gate, export_json, parse_import = _J.recompute, _J.record_gate, _J.export_json, _J.parse_import
