"""Cognitive Computing Arc 4 - the versioned Cascade Growth Journal (pure; no Streamlit). Stored through the platform's generic course-artifact API under its OWN
key; the Arc 0-3 artifact schemas are untouched.

Trust model: the journal stores only what the learner produced - validated gate answers, which include the capstone's bounded growth settings. Everything derived -
the dataset summary, baseline fit, candidate scores and search settings, installed hidden-unit parameters with frozen status, output-coefficient snapshots,
train/validation metrics, best checkpoint, stopping reason, the chosen model, limitations, every completion check and the stage - is recomputed from the
deterministic engine on load/import. A stored or imported 'validated' flag, check result, parameter or metric is never read."""

from __future__ import annotations

import copy
import json
import math
from typing import Any

from components.cognitive_computing import cc4_cascade_model as M
from components.cognitive_computing import cc4_gates as G
from components.cognitive_computing import cc4_scenarios as S

COURSE_ID = "cognitive_computing"
ARTIFACT_KEY = "cc4_cascade_growth_journal"
KIND = "cc4_cascade_growth_journal"
SCHEMA = 1
ARC = "CC4"
MAX_BYTES = 100_000
STAGE_IN_PROGRESS, STAGE_BASELINE = "cc4_in_progress", "arc4_growth_baseline"
_TOP_KEYS = {"artifact_kind", "schema_version", "course_id", "arc", "current_stage", "dataset", "gate_evidence", "predictions", "baseline", "residual_evidence", "search_settings",
             "candidate_history", "installed_units", "growth_snapshots", "stopping", "failure_diagnosis", "capstone", "limitations", "next_experiment", "completion_evidence", "updated_at"}
Journal = dict[str, Any]

CHECK_NAMES = ("Baseline and the capacity limit", "Residuals and MSE", "Candidate covariance scoring", "Install, refit and freeze", "Cascade growth", "Stopping and validation",
               "Failure diagnosis", "Capstone evidence")
CHECK_SAVED = "A valid, saved journal"
_GROUPS = {0: ("m1_predict", "m1_split", "m1_line", "m1_b0", "m1_b1", "m1_resid", "m1_capacity"),
           1: ("m2_predict", "m2_define", "m2_worked", "m2_squares", "m2_metrics", "m2_region", "m2_altered", "m2_reasoning"),
           2: ("m3_pool", "m3_tanh", "m3_means", "m3_four", "m3_compare", "m3_audition", "m3_rank", "m3_limit"),
           3: ("m4_inspect", "m4_roles", "m4_install", "m4_refit", "m4_train", "m4_val", "m4_frozen", "m4_explain"),
           4: ("m5_signals", "m5_calc", "m5_aud2", "m5_inst2", "m5_matrix", "m5_diff", "m5_replay", "m5_cascade"),
           5: ("m6_compare", "m6_settings", "m6_patience", "m6_gap", "m6_complexity", "m6_rerun", "m6_select", "m6_claim"),
           6: ("m7_constant", "m7_duplicate", "m7_gains", "m7_frozen", "m7_noise", "m7_stopping", "m7_repair", "m7_limits"),
           7: ("m8_request", "m8_config", "m8_baseline", "m8_growth", "m8_compare", "m8_limit", "m8_justify")}
PREDICTION_GATES = (("m1_predict", "prediction"), ("m2_predict", "inside"), ("m3_rank", "pred"), ("m8_request", "hyp"))
assert {g for grp in _GROUPS.values() for g in grp} | {"m8_commit"} == set(G.GATES)


def default_journal() -> Journal:
    return recompute({"artifact_kind": KIND, "schema_version": SCHEMA, "course_id": COURSE_ID, "arc": ARC, "current_stage": STAGE_IN_PROGRESS, "gate_evidence": {}})


# --- sanitising --------------------------------------------------------------------------------------------------------------------------------------

def _clean_value(v: Any) -> Any:
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    if isinstance(v, str):
        return v[:200]
    if isinstance(v, (list, tuple)):
        out = [_clean_value(x) for x in list(v)[:20]]
        return [x for x in out if x is not None]
    return None


def _clean_answers(gate_id: str, answers: Any, jr: Journal | None) -> dict:
    if not isinstance(answers, dict):
        return {}
    allowed = {f.id for f in G.gate_fields(G.GATES[gate_id], jr)}
    out = {}
    for k, v in answers.items():
        if k in allowed:
            cv = _clean_value(v)
            if cv is not None:
                out[k] = cv
    return out


def normalize(raw: Any) -> tuple[Journal, list[str]]:
    """Coerce stored/imported data into a trusted journal; returns (journal, warnings). Raises ValueError for fatal structure problems."""
    warnings: list[str] = []
    if not isinstance(raw, dict):
        raise ValueError("the journal must be a JSON object")
    if raw.get("artifact_kind") != KIND:
        raise ValueError(f"wrong artifact kind: expected {KIND!r}")
    if raw.get("course_id") != COURSE_ID:
        raise ValueError("this journal belongs to a different course")
    if raw.get("schema_version") != SCHEMA:
        raise ValueError(f"unsupported schema version {raw.get('schema_version')!r} (supported: {SCHEMA})")
    jr = default_journal()
    unknown = set(raw) - _TOP_KEYS
    if unknown:
        warnings.append(f"ignored unknown field(s): {', '.join(sorted(str(u) for u in unknown)[:5])}")
    ev = raw.get("gate_evidence")
    if isinstance(ev, dict):
        for gid in G.GATES:                                    # fixed order: the capstone settings (m8_config) are read by later gates
            rec = ev.get(gid)
            if isinstance(rec, dict):
                jr["gate_evidence"][gid] = {"answers": _clean_answers(gid, rec.get("answers"), jr)}
    return recompute(jr), warnings


# --- derived state -----------------------------------------------------------------------------------------------------------------------------------

def gate_answers(jr: Journal, gate_id: str) -> dict:
    return ((jr.get("gate_evidence") or {}).get(gate_id) or {}).get("answers") or {}


def gate_passed(jr: Journal, gate_id: str) -> bool:
    rec = (jr.get("gate_evidence") or {}).get(gate_id)
    return bool(rec) and bool(G.check_gate(gate_id, rec.get("answers"), jr)["passed"])


def core_checks(jr: Journal) -> dict[str, bool]:
    """The eight evidence checks, recomputed from stored answers on every call."""
    return {CHECK_NAMES[i]: all(gate_passed(jr, g) for g in grp) for i, grp in _GROUPS.items()}


def is_valid(jr: Journal) -> bool:
    return jr.get("artifact_kind") == KIND and jr.get("schema_version") == SCHEMA and jr.get("course_id") == COURSE_ID and jr.get("arc") == ARC


def arc_checks(jr: Journal) -> dict[str, bool]:
    out = core_checks(jr)
    out[CHECK_SAVED] = gate_passed(jr, "m8_commit") and is_valid(jr)
    return out


def _r(v: float, n: int = 6) -> float:
    return round(float(v), n)


def model_summary(model: dict) -> dict:
    return {"units": model["units"], "columns": list(model["columns"]), "output_coefficients": [_r(b) for b in model["beta"]], "rank": model["rank"],
            "hidden": [{"id": u["id"], "inputs": list(u["inputs"]), "incoming_weights": [_r(w) for w in u["w"]], "bias": _r(u["b"]), "frozen": bool(u["frozen"]),
                        "candidate": u["candidate_id"], "score": _r(u["score"])} for u in model["hidden"]]}


def run_summary(run: dict) -> dict:
    return {"search": run["search"], "growth": run["growth"], "stop_reason": run["stop_reason"], "best_snapshot": run["best_index"], "train_mse_non_increasing": run["train_mse_non_increasing"],
            "snapshots": [{"index": s["index"], "units": s["units"], "installed": s["installed"], "candidate_score": None if s["candidate_score"] is None else _r(s["candidate_score"]),
                           "train_mse": _r(s["train_mse"]), "val_mse": _r(s["val_mse"]), "complexity": s["complexity"], "output_coefficients": [_r(b) for b in s["model"]["beta"]]} for s in run["snapshots"]]}


def recompute(jr: Journal) -> Journal:
    """Rebuild every derived field from the evidence (summaries, predictions, limitations, checks, stage)."""
    jr = dict(jr)
    P = lambda g: gate_passed(jr, g)                                # noqa: E731
    k = G.K()
    jr["dataset"] = {"id": S.DATASET_ID, "capstone_id": S.CAPSTONE_ID, "label_noise_id": S.NOISE_ID, "train_rows": len(S.TRAIN_IDX), "validation_rows": len(S.VAL_IDX), "validation_used_for": "evaluation and stopping only",
                     "fidelity": S.FIDELITY, "note": "synthetic and tiny; not evidence of real-world performance"}
    jr["baseline"] = {"beta0": _r(k.B["beta"][0]), "beta1": _r(k.B["beta"][1]), "train_mse": _r(k.sn[0]["train_mse"]), "val_mse": _r(k.sn[0]["val_mse"])} if P("m1_b1") else None
    jr["residual_evidence"] = {"worked_row": "r04", "score": _r(k.rows["r04"]["score"]), "residual": _r(k.rows["r04"]["residual"]), "convention": "e = target - score"} if P("m2_worked") else None
    jr["search_settings"] = M.SearchConfig().to_dict() if P("m3_audition") else None
    jr["candidate_history"] = [{"stage": p["stage"], "ranking": p["ranking"], "winner": p["winner"], "scores": {c["id"]: _r(c["score"]) for c in p["candidates"]}} for p in k.pools[:2]] if P("m3_rank") else []
    jr["installed_units"] = model_summary(k.sn[1]["model"]) if P("m4_install") else None
    jr["growth_snapshots"] = run_summary(k.run) if P("m5_replay") else None
    jr["stopping"] = {"selected_snapshot": gate_answers(jr, "m6_select").get("pick"), "limit": G.SELECT_LIMIT, "rule": "lowest complexity among snapshots with validation MSE <= limit"} if P("m6_select") else None
    jr["failure_diagnosis"] = [g for g in ("m7_constant", "m7_duplicate", "m7_gains", "m7_frozen", "m7_noise", "m7_stopping", "m7_repair") if P(g)]
    jr["predictions"] = [{"gate": g, "value": gate_answers(jr, g).get(f)} for g, f in PREDICTION_GATES if P(g)]
    jr["capstone"] = None
    jr["limitations"] = []
    jr["next_experiment"] = None
    if P("m8_growth"):
        run = G.cap_for(jr)
        jr["capstone"] = {"dataset_id": S.CAPSTONE_ID, "config": G.cap_cfg(jr), **run_summary(run), "baseline_beta": [_r(b) for b in G.cap_base()["beta"]],
                          "installed": [model_summary(s["model"]) for s in run["snapshots"]][-1], "selected": gate_answers(jr, "m8_justify") if P("m8_justify") else None}
    if P("m8_limit"):
        jr["limitations"] = [{"row": G._climit_row(jr), "caveat": gate_answers(jr, "m8_limit").get("caveat")}]
    if P("m8_justify"):
        jr["next_experiment"] = {"decision": gate_answers(jr, "m8_justify").get("decision"), "checkpoint": gate_answers(jr, "m8_justify").get("snap")}
    checks = arc_checks(jr)
    jr["completion_evidence"] = {kk: bool(v) for kk, v in checks.items()}
    jr["current_stage"] = STAGE_BASELINE if all(checks.values()) else STAGE_IN_PROGRESS
    jr.pop("updated_at", None)
    return jr


# --- updates (pure: journal in, journal out) ----------------------------------------------------------------------------------------------------------

def record_gate(jr: Journal, gate_id: str, answers: dict) -> tuple[Journal, dict]:
    """Validate; store the learner's answers only when the gate passes. The result is always returned for feedback."""
    result = G.check_gate(gate_id, answers, jr)
    if not result["passed"]:
        return jr, result
    new = copy.deepcopy(jr)
    new.setdefault("gate_evidence", {})[gate_id] = {"answers": _clean_answers(gate_id, answers, jr)}
    new = recompute(new)
    return new, G.check_gate(gate_id, new["gate_evidence"][gate_id]["answers"], new)


# --- export / import ---------------------------------------------------------------------------------------------------------------------------------

def export_json(jr: Journal) -> str:
    return json.dumps(jr, indent=2, sort_keys=True)


def parse_import(raw: bytes | str) -> dict[str, Any]:
    """Validate an uploaded journal WITHOUT touching saved work. Returns {ok, artifact, errors, warnings, preview}."""
    try:
        data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
        if len(data) > MAX_BYTES:
            return {"ok": False, "errors": [f"file is too large (limit {MAX_BYTES // 1000} KB)"], "warnings": [], "artifact": None, "preview": None}
        parsed = json.loads(data.decode("utf-8"), parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"non-finite number {c}")))
        jr, warnings = normalize(parsed)
    except (ValueError, UnicodeDecodeError, RecursionError) as e:
        return {"ok": False, "errors": [str(e)], "warnings": [], "artifact": None, "preview": None}
    checks = arc_checks(jr)
    return {"ok": True, "errors": [], "warnings": warnings, "artifact": jr,
            "preview": {"gates_validated": sum(1 for g in G.GATES if gate_passed(jr, g)), "gates_total": len(G.GATES), "checks_passed": sum(checks.values()), "checks_total": len(checks), "stage": jr["current_stage"]}}
