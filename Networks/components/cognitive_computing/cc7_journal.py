"""Cognitive Computing Arc 7 - the versioned Spike Signal Labbook (pure; no Streamlit). Stored through the platform's generic course-artifact API under its OWN key
(`cc7_spike_signal_labbook`); the Arc 0-6 artifact schemas are untouched. It is a thin parametrisation of the shared `cclab_journal` engine.

Trust model: the labbook stores only what the learner produced - validated gate answers, which include the sweep range, the chosen recording and the decoder threshold. Everything derived -
the worked trace, the event and refractory summaries, the coding record, the tuning curve, the decoder evaluation, the stress record, the stated claim, every completion check and the stage -
is recomputed from the deterministic engine on load/import. A stored or imported 'validated' flag, check result, spike train or metric is never read."""

from __future__ import annotations

from components.cognitive_computing import cc7_gates as G
from components.cognitive_computing import cc7_model as M
from components.cognitive_computing import cc7_scenarios as S
from components.cognitive_computing.cclab_journal import ArcSpec, make_journal, predictions, rounded as _r

ARTIFACT_KEY = "cc7_spike_signal_labbook"
STAGE_IN_PROGRESS, STAGE_FINAL = "cc7_in_progress", "arc7_spike_signal_baseline"
CHECK_NAMES = ("Membrane and threshold", "Leak and voltage updates", "Spike events", "Reset and refractory", "Rate codes", "Timing codes", "Tuning and decoding", "Pulse forensics evidence")
_GROUPS = {i: tuple(g for g in G.GATES if g.startswith(f"m{i + 1}_") and g != "m8_commit") for i in range(8)}
PREDICTION_GATES = (("m8_hypothesis", "code"),)
DERIVED = ("scenario", "worked_trace", "event_summary", "refractory_summary", "code_summary", "tuning_record", "decoder_record", "stress_record", "limitations", "predictions")


def _derive(jr: dict, P, A) -> dict:
    out: dict = {"scenario": {"canonical_id": S.DATASET_ID, "convention": dict(S.CONVENTION), "refractory_policy": S.REFRACTORY_POLICY, "heldout_used_for": "evaluation only", "fidelity": S.FIDELITY,
                              "note": "deterministic teaching simulation in normalised units; not a biological, hardware or energy model"},
                 "worked_trace": None, "event_summary": None, "refractory_summary": None, "code_summary": None, "tuning_record": None, "decoder_record": None, "stress_record": None, "limitations": []}
    if P("m2_carry"):
        w = S.WORKED
        run = G.const_run(w["I"], w["steps"], w["alpha"], w["v_th"])
        out["worked_trace"] = {"alpha": w["alpha"], "threshold": w["v_th"], "current": w["I"], "v": [_r(s["v_pre"]) for s in run["steps"]], "spike_steps": list(run["spikes"])}
    if P("m3_multi"):
        s = G.K().spikes
        out["event_summary"] = {"spike_steps": list(s), "count": len(s), "window_9_27": {"count": M.window_count(s, 9, 27), "duration": M.window_duration(9, 27)}, "equality_fires_at": 1 if P("m3_edge") else None}
    if P("m4_compare"):
        out["refractory_summary"] = {"spikes_in_60_steps": {str(R): G.const_run(1.0, 60, refractory=R)["n"] for R in (0, 1, 2, 4)}, "convention": S.CONVENTION["refractory"]}
    if P("m6_latency") and P("m6_isi"):
        sp = G._lat_run(0.9)["run"]["spikes"]
        out["code_summary"] = {"latency_i09": M.latency(sp, S.ONSET), "isi": M.isis(sp), "no_spike_latency": None}
    if P("m7_sweep") and P("m7_peak"):
        rows = G.cap_rows(jr)
        best = max(r["n"] for r in rows)
        out["tuning_record"] = {"sweep": G.sweep_cfg(jr), "rows": [{"s": r["s"], "count": r["n"], "rate": _r(r["n"] / G.HERE, 4)} for r in rows], "peak": next(r["s"] for r in rows if r["n"] == best), "peak_rate": _r(best / G.HERE, 4),
                                "steps": G.HERE, "refractory": S.TUNING["refractory"]}
    if P("m8_calibrate"):
        cfg = G.forensics_cfg(jr)
        rec = {"isi_threshold": cfg["isi_thr"], "calibration_interval": list(M.calibration_interval(G.DEC_CFG)), "calibrated_on": "calibration cases only", "case": cfg["case"] if P("m8_raster") else None}
        if P("m8_heldout"):
            e = G.held_eval(jr)
            rec["heldout"] = {"correct": e["correct"], "of": e["n"], "accuracy": _r(e["accuracy"], 4), "confusion": e["confusion"]}
        out["decoder_record"] = rec
    if P("m8_stress"):
        out["stress_record"] = {"rows": G.stress_rows(jr), "fail_scale": G.fail_scale(jr)}
    if P("m8_evidence"):
        out["limitations"] = [{"claim": G.claim_options(jr)["good"], "caveats": sorted(A("m8_evidence").get("caveats", []))}]
    out["predictions"] = predictions(SPEC, P, A)
    return out


SPEC = ArcSpec(arc="CC7", key=ARTIFACT_KEY, gates=G.G, groups=_GROUPS, check_names=CHECK_NAMES, commit_gate="m8_commit", in_progress_stage=STAGE_IN_PROGRESS, final_stage=STAGE_FINAL,
               saved_check="A valid, saved labbook", derived_keys=DERIVED, derive=_derive, prediction_gates=PREDICTION_GATES)
_J = make_journal(SPEC)

COURSE_ID, KIND, SCHEMA, ARC, MAX_BYTES, CHECK_SAVED = _J.COURSE_ID, _J.KIND, _J.SCHEMA, _J.ARC, _J.MAX_BYTES, _J.CHECK_SAVED
default_journal, normalize, gate_answers, gate_passed, core_checks, arc_checks, is_valid = _J.default_journal, _J.normalize, _J.gate_answers, _J.gate_passed, _J.core_checks, _J.arc_checks, _J.is_valid
recompute, record_gate, export_json, parse_import = _J.recompute, _J.record_gate, _J.export_json, _J.parse_import
