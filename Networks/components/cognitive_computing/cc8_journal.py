"""Cognitive Computing Arc 8 - the versioned Time-Window Labbook (pure; no Streamlit). Stored through the platform's generic course-artifact API under its OWN key
(`cc8_time_window_labbook`); the Arc 0-7 artifact schemas are untouched. It is a thin parametrisation of the shared `cclab_journal` engine.

Trust model: the labbook stores only what the learner produced - validated gate answers, which include the benchmark signal, theta, dt and d of the capstone. Everything derived - the worked
Euler trace, basis values, the recurrence fixture, the reconstruction fixture, the trade-off record, the stress record, the capstone metrics, the stated claim, every completion check and
the stage - is recomputed from the deterministic engine on load/import. A stored or imported 'validated' flag, check result, state or metric is never read. Unsafe diagnostic settings
(a step ratio above 0.05) are refused by the settings gate and the diagnostic run itself is never stored: the artifact holds only the learner's conclusion about it."""

from __future__ import annotations

from components.cognitive_computing import cc8_gates as G
from components.cognitive_computing import cc8_model as M
from components.cognitive_computing import cc8_scenarios as S
from components.cognitive_computing.cclab_journal import ArcSpec, make_journal, predictions, rounded as _r

ARTIFACT_KEY = "cc8_time_window_labbook"
STAGE_IN_PROGRESS, STAGE_FINAL = "cc8_in_progress", "arc8_time_window_baseline"
CHECK_NAMES = ("Window and sampling", "State-space update", "Legendre basis", "Matrices and recurrence", "Reconstruction", "Trade-offs", "Stress and failure", "Window-defence evidence")
_GROUPS = {i: tuple(g for g in G.GATES if g.startswith(f"m{i + 1}_") and g != "m8_commit") for i in range(8)}
PREDICTION_GATES = (("m7_case", "stress"), ("m8_hypothesis", "claim"))
DERIVED = ("scenario", "euler_worked", "basis_values", "recurrence_fixture", "reconstruction_fixture", "tradeoff_record", "stress_record", "capstone_record", "limitations", "predictions")


def _derive(jr: dict, P, A) -> dict:
    out: dict = {"scenario": {"canonical_id": S.DATASET_ID, "gap_id": S.GAP_ID, "noise_id": S.NOISE_ID, "tuning_signals": list(S.TUNING_IDS), "evaluation_signals": list(S.EVAL_IDS), "evaluation_used_for": "reporting only",
                              "convention": dict(S.CONVENTION), "fidelity": S.FIDELITY, "diagnostics": {"committable": False, "note": "instability diagnostics are never stored"},
                              "note": "bounded educational LMU-style memory; reconstruction is approximate; not a reproduction of published LMU results"},
                 "euler_worked": None, "basis_values": None, "recurrence_fixture": None, "reconstruction_fixture": None, "tradeoff_record": None, "stress_record": None, "capstone_record": None, "limitations": []}
    if P("m2_carry"):
        out["euler_worked"] = {"d": 1, "theta": 1.0, "dt": 0.05, "rho": S.WORKED["rho"], "u": 1.0, "m": [_r(x, 6) for x in G.K().worked]}
    if P("m3_zoo"):
        out["basis_values"] = {"r": 0.25, "P": [_r(x, 6) for x in M.legendre_bank(3, 0.25)], "convention": S.CONVENTION["basis"]}
    if P("m4_euler"):
        out["recurrence_fixture"] = {"A_d2": M.a_matrix(2), "B_d2": M.b_vector(2), "m_prev": list(S.FIX["d2_m"]), "u": S.FIX["d2_u"], "rho": 0.05, "m_new": [_r(x, 6) for x in M.step(list(S.FIX["d2_m"]), 0.05, S.FIX["d2_u"], 2)]}
    if P("m5_rule"):
        m = G.fix5_state(3)
        out["reconstruction_fixture"] = {"signal": G.FIX5["sig"], "t": G.FIX5["t"], "theta": G.FIX5["theta"], "dt": G.FIX5["dt"], "d": 3, "state": [_r(x, 6) for x in m], "lag": 0.25, "estimate": _r(M.reconstruct(m, 0.25), 6)}
    if P("m6_dimension") and P("m6_window") and P("m6_step"):
        out["tradeoff_record"] = {"signal": "two_tone", "mae_by_d": {str(d): _r(G.E("two_tone", 1.0, 0.01, d)["mae"], 5) for d in range(1, 7)}, "mae_by_theta": {str(t): _r(G.E("two_tone", t, 0.01, 4)["mae"], 5) for t in (1.0, 2.0)},
                                  "mae_by_dt": {str(t): _r(G.E("two_tone", 1.0, t, 4)["mae"], 5) for t in (0.05, 0.01)}, "chosen_on": list(S.TUNING_IDS)}
    if P("m7_missing") or P("m7_noise") or P("m7_oversized"):
        rec: dict = {}
        if P("m7_missing"):
            r = G.gap_runs()
            rec["gap"] = {"declared": list(S.GAP), "missing_samples": r["mask"]["missing_samples"], "mae_hold": _r(r["hold"]["mae"], 5), "mae_mask": _r(r["mask"]["mae"], 5), "mask_excluded_cells": r["mask"]["excluded"]}
        if P("m7_noise"):
            rec["noise"] = {"sigma": 0.2, "mae_vs_clean": _r(G.E("two_tone", 1.0, 0.01, 4, 0.2, None, "hold", "truth")["mae"], 5), "mae_vs_record": _r(G.E("two_tone", 1.0, 0.01, 4, 0.2, None, "hold", "record")["mae"], 5)}
        if P("m7_oversized"):
            d = G.diag_fixture()
            rec["oversized_step"] = {"fixture": dict(S.OVERSIZED), "diverged": d["diverged"], "committable": False, "stored_states": None}
        out["stress_record"] = rec
    if P("m8_params") and P("m8_dimension") and P("m8_hypothesis"):
        c = G.cap_cfg(jr)
        e = G.cap_exp(jr)
        rec = {"config": c, "rho": _r(e["rho"], 6), "indicator": _r(e["indicator"], 6), "window_samples": e["window_samples"], "state_values": c["d"], "steps": e["steps"], "ops": e["ops"], "evaluation_cells": e["cells"], "mae": _r(e["mae"], 6), "rmse": _r(e["rmse"], 6)}
        if P("m8_baseline"):
            lk = M.leaky_baseline(c["bench"], c["theta"], c["dt"])
            rec["baselines"] = {"leaky_d1_mae": _r(lk["mae"], 6), "buffer": M.buffer_baseline(c["bench"], c["theta"], c["dt"]), "buffer_to_state_ratio": _r(e["window_samples"] / c["d"], 6)}
        out["capstone_record"] = rec
    if P("m8_defend"):
        out["limitations"] = [{"claim": G.claim_options(jr)["good"], "caveats": sorted(A("m8_defend").get("caveats", []))}]
    out["predictions"] = predictions(SPEC, P, A)
    return out


SPEC = ArcSpec(arc="CC8", key=ARTIFACT_KEY, gates=G.G, groups=_GROUPS, check_names=CHECK_NAMES, commit_gate="m8_commit", in_progress_stage=STAGE_IN_PROGRESS, final_stage=STAGE_FINAL,
               saved_check="A valid, saved labbook", derived_keys=DERIVED, derive=_derive, prediction_gates=PREDICTION_GATES)
_J = make_journal(SPEC)

COURSE_ID, KIND, SCHEMA, ARC, MAX_BYTES, CHECK_SAVED = _J.COURSE_ID, _J.KIND, _J.SCHEMA, _J.ARC, _J.MAX_BYTES, _J.CHECK_SAVED
default_journal, normalize, gate_answers, gate_passed, core_checks, arc_checks, is_valid = _J.default_journal, _J.normalize, _J.gate_answers, _J.gate_passed, _J.core_checks, _J.arc_checks, _J.is_valid
recompute, record_gate, export_json, parse_import = _J.recompute, _J.record_gate, _J.export_json, _J.parse_import
