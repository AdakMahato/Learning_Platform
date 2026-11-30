"""Cognitive Computing Arc 3 - the versioned Temporal Context Notebook (pure; no Streamlit). Stored through the platform's generic course-artifact
API under its OWN key; the Arc 0, Arc 1 and Arc 2 artifact schemas are untouched.

Trust model: the notebook stores only what the learner produced (validated gate answers and the one experiment setting: which order pair was
chosen). Everything derived - the scalar trace summary, the order comparison, the recurrence probe summary, the reset/carry comparison, the
vector summary, the capstone trace, predictions, limitations, every completion check and the stage - is recomputed on load/import. A stored
or imported 'validated' flag, check result or derived array is never read."""

from __future__ import annotations

import copy
import json
import math
from typing import Any

from components.cognitive_computing import cc3_gates as G
from components.cognitive_computing import cc3_scenarios as S
from components.cognitive_computing import cc3_srn_model as M

COURSE_ID = "cognitive_computing"
ARTIFACT_KEY = "cc3_temporal_context_notebook"
KIND = "cc3_temporal_context_notebook"
SCHEMA = 1
ARC = "CC3"
MAX_BYTES = 100_000
STAGE_IN_PROGRESS, STAGE_BASELINE = "cc3_in_progress", "arc3_temporal_context_baseline"
_TOP_KEYS = {"artifact_kind", "schema_version", "course_id", "arc", "current_stage", "model_ids", "order_experiment", "gate_evidence", "predictions",
             "scalar_trace", "order_comparison", "recurrence_probe", "boundary_comparison", "vector_trace", "capstone", "limitations", "next_experiment",
             "completion_evidence", "updated_at"}
Notebook = dict[str, Any]

CHECK_NAMES = ("Context dependence explained", "Recurrent architecture and dimensions", "Hand-calculated recurrent trace", "Order sensitivity from a trace",
               "Context persistence and fading", "Reset, carry and leak", "Hidden state read without over-interpretation", "Capstone trace, boundary, limit and experiment")
CHECK_SAVED = "A valid, saved notebook"
PREDICTION_GATES = ("m1_predict", "m4_predict", "m8_predict")


def default_notebook() -> Notebook:
    return recompute({"artifact_kind": KIND, "schema_version": SCHEMA, "course_id": COURSE_ID, "arc": ARC, "current_stage": STAGE_IN_PROGRESS,
                      "order_experiment": {"pair_id": None}, "gate_evidence": {}})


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


def _clean_answers(gate_id: str, answers: Any, nb: Notebook | None) -> dict:
    if not isinstance(answers, dict):
        return {}
    allowed = {f.id for f in G.gate_fields(G.GATES[gate_id], nb)}
    out = {}
    for k, v in answers.items():
        if k in allowed:
            cv = _clean_value(v)
            if cv is not None:
                out[k] = cv
    return out


def _clean_pair(o: Any) -> str | None:
    pid = (o or {}).get("pair_id") if isinstance(o, dict) else None
    return pid if pid in S.PAIRS else None


def normalize(raw: Any) -> tuple[Notebook, list[str]]:
    """Coerce stored/imported data into a trusted notebook; returns (notebook, warnings). Raises ValueError for fatal structure problems."""
    warnings: list[str] = []
    if not isinstance(raw, dict):
        raise ValueError("the notebook must be a JSON object")
    if raw.get("artifact_kind") != KIND:
        raise ValueError(f"wrong artifact kind: expected {KIND!r}")
    if raw.get("course_id") != COURSE_ID:
        raise ValueError("this notebook belongs to a different course")
    if raw.get("schema_version") != SCHEMA:
        raise ValueError(f"unsupported schema version {raw.get('schema_version')!r} (supported: {SCHEMA})")
    nb = default_notebook()
    unknown = set(raw) - _TOP_KEYS
    if unknown:
        warnings.append(f"ignored unknown field(s): {', '.join(sorted(str(u) for u in unknown)[:5])}")
    pid = _clean_pair(raw.get("order_experiment"))
    if isinstance(raw.get("order_experiment"), dict) and raw["order_experiment"].get("pair_id") not in (None, pid):
        warnings.append("an invalid order pair was dropped")
    nb["order_experiment"] = {"pair_id": pid}
    ev = raw.get("gate_evidence")
    if isinstance(ev, dict):
        for gid, rec in ev.items():
            if gid in G.GATES and isinstance(rec, dict):
                nb["gate_evidence"][gid] = {"answers": _clean_answers(gid, rec.get("answers"), nb)}
    return recompute(nb), warnings


# --- derived state -----------------------------------------------------------------------------------------------------------------------------------

def gate_answers(nb: Notebook, gate_id: str) -> dict:
    return ((nb.get("gate_evidence") or {}).get(gate_id) or {}).get("answers") or {}


def gate_passed(nb: Notebook, gate_id: str) -> bool:
    rec = (nb.get("gate_evidence") or {}).get(gate_id)
    return bool(rec) and bool(G.check_gate(gate_id, rec.get("answers"), nb)["passed"])


def core_checks(nb: Notebook) -> dict[str, bool]:
    """The eight evidence checks, recomputed from stored answers on every call."""
    P = lambda *ids: all(gate_passed(nb, g) for g in ids)          # noqa: E731
    return {
        CHECK_NAMES[0]: P("m1_why", "m1_context", "m1_loop"),
        CHECK_NAMES[1]: P("m2_build", "m2_handoff", "m2_terms", "m2_dims"),
        CHECK_NAMES[2]: P("m3_step1_z", "m3_step1_h", "m3_step2_rec", "m3_step2_h", "m3_out", "m3_trace"),
        CHECK_NAMES[3]: P("m4_compare", "m4_cause", "m4_transfer"),
        CHECK_NAMES[4]: P("m5_step", "m5_sens", "m5_claim"),
        CHECK_NAMES[5]: P("m6_reset", "m6_compare", "m6_policy", "m6_leak", "m6_repair"),
        CHECK_NAMES[6]: P("m7_step", "m7_contrast", "m7_limits", "m7_claims"),
        CHECK_NAMES[7]: P("m8_trace", "m8_boundary", "m8_limit", "m8_next"),
    }


def is_valid(nb: Notebook) -> bool:
    return nb.get("artifact_kind") == KIND and nb.get("schema_version") == SCHEMA and nb.get("course_id") == COURSE_ID and nb.get("arc") == ARC


def arc_checks(nb: Notebook) -> dict[str, bool]:
    out = core_checks(nb)
    out[CHECK_SAVED] = gate_passed(nb, "m8_commit") and is_valid(nb)
    return out


def _r(v: float) -> float:
    return round(float(v), 6)


def scalar_summary() -> dict:
    t = M.run_scalar(S.CANON_SEQ)
    return {"model_id": S.SCALAR_ID, "sequence": list(S.CANON_SEQ), "h0": 0.0, "h": [_r(r["h"]) for r in t], "y": [_r(r["y"]) for r in t]}


def order_summary(nb: Notebook) -> dict:
    pid = G.current_pair(nb)
    c = M.compare(S.SCALAR, *S.PAIRS[pid])
    return {"pair_id": pid, "sequences": [list(c["a"]["sequence"]), list(c["b"]["sequence"])], "h0": 0.0, "first_state_difference": c["first_state_difference"],
            "dh": [_r(d) for d in c["dh"]], "dy": [_r(d) for d in c["dy"]]}


def probe_summary() -> dict:
    return {"h0": S.PROBE_H0, "h0_near": S.PROBE_H0_NEAR, "steps": S.PROBE_STEPS,
            "final_state_diff_by_w_h": {f"{w:g}": _r(M.probe_sensitivity(w)["diff"][-1]) for w in S.PROBE_WH_CHOICES}}


def boundary_summary() -> dict:
    r, c = G.BND_RESET, G.BND_CARRY
    return {"a": list(S.BOUNDARY_A), "b": list(S.BOUNDARY_B), "handoff_h": _r(c["handoff"][0]), "reset_y": [_r(s["y"][0]) for s in r["b"]["steps"]],
            "carry_y": [_r(s["y"][0]) for s in c["b"]["steps"]], "parameters_unchanged": True}


def vector_summary() -> dict:
    v = G.VEC
    return {"model_id": S.VECTOR_ID, "sequence": list(S.VECTOR_SEQ), "h": [[_r(a) for a in s["h"]] for s in v["steps"]], "y": [_r(s["y"][0]) for s in v["steps"]]}


def capstone_summary() -> dict:
    return {"model_id": S.CAP_MODEL, "p": list(S.CAP_P), "q": list(S.CAP_Q), "h0": 0.0, "policy": "reset",
            "p_h": [_r(r["h"]) for r in G.CAP_P], "q_h": [_r(r["h"]) for r in G.CAP_Q], "p_y": [_r(r["y"]) for r in G.CAP_P], "q_y": [_r(r["y"]) for r in G.CAP_Q],
            "carry_first_y": _r(G.CAP_CARRY["b"]["steps"][0]["y"][0]), "reset_first_y": _r(G.CAP_RESET["b"]["steps"][0]["y"][0])}


def recompute(nb: Notebook) -> Notebook:
    """Rebuild every derived field from the evidence (summaries, predictions, limitations, checks, stage)."""
    nb = dict(nb)
    P = lambda g: gate_passed(nb, g)                                # noqa: E731
    nb["model_ids"] = list(S.MODEL_IDS)
    nb["scalar_trace"] = scalar_summary() if P("m3_trace") else None
    nb["order_comparison"] = order_summary(nb) if P("m4_compare") else None
    nb["recurrence_probe"] = probe_summary() if P("m5_sens") else None
    nb["boundary_comparison"] = boundary_summary() if P("m6_compare") else None
    nb["vector_trace"] = vector_summary() if P("m7_step") else None
    nb["capstone"] = capstone_summary() if P("m8_trace") else None
    nb["predictions"] = [{"gate": g, "value": gate_answers(nb, g).get("prediction", gate_answers(nb, g).get("first"))} for g in PREDICTION_GATES if P(g)]
    nb["limitations"] = [{"limitation": gate_answers(nb, "m8_limit").get("limit"), "evidence": gate_answers(nb, "m8_limit").get("evidence"),
                          "caveat": gate_answers(nb, "m8_limit").get("caveat")}] if P("m8_limit") else []
    nb["next_experiment"] = {"design": gate_answers(nb, "m8_next").get("design"), "variable": gate_answers(nb, "m8_next").get("variable")} if P("m8_next") else None
    checks = arc_checks(nb)
    nb["completion_evidence"] = {k: bool(v) for k, v in checks.items()}
    nb["current_stage"] = STAGE_BASELINE if all(checks.values()) else STAGE_IN_PROGRESS
    nb.pop("updated_at", None)
    return nb


# --- updates (pure: notebook in, notebook out) ---------------------------------------------------------------------------------------------------------

def record_gate(nb: Notebook, gate_id: str, answers: dict) -> tuple[Notebook, dict]:
    """Validate; store the learner's answers only when the gate passes. The result is always returned for feedback."""
    result = G.check_gate(gate_id, answers, nb)
    if not result["passed"]:
        return nb, result
    new = copy.deepcopy(nb)
    new.setdefault("gate_evidence", {})[gate_id] = {"answers": _clean_answers(gate_id, answers, nb)}
    new = recompute(new)
    return new, G.check_gate(gate_id, new["gate_evidence"][gate_id]["answers"], new)


def record_order_pair(nb: Notebook, pair_id: str) -> tuple[Notebook, str | None]:
    if pair_id not in S.PAIRS:
        return nb, "Choose one of the offered sequence pairs."
    new = copy.deepcopy(nb)
    new["order_experiment"] = {"pair_id": pair_id}
    return recompute(new), None


# --- export / import ---------------------------------------------------------------------------------------------------------------------------------------

def export_json(nb: Notebook) -> str:
    return json.dumps(nb, indent=2, sort_keys=True)


def parse_import(raw: bytes | str) -> dict[str, Any]:
    """Validate an uploaded notebook WITHOUT touching saved work. Returns {ok, artifact, errors, warnings, preview}."""
    try:
        data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
        if len(data) > MAX_BYTES:
            return {"ok": False, "errors": [f"file is too large (limit {MAX_BYTES // 1000} KB)"], "warnings": [], "artifact": None, "preview": None}
        parsed = json.loads(data.decode("utf-8"), parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"non-finite number {c}")))
        nb, warnings = normalize(parsed)
    except (ValueError, UnicodeDecodeError, RecursionError) as e:
        return {"ok": False, "errors": [str(e)], "warnings": [], "artifact": None, "preview": None}
    checks = arc_checks(nb)
    return {"ok": True, "errors": [], "warnings": warnings, "artifact": nb,
            "preview": {"gates_validated": sum(1 for g in G.GATES if gate_passed(nb, g)), "gates_total": len(G.GATES), "checks_passed": sum(checks.values()),
                        "checks_total": len(checks), "stage": nb["current_stage"]}}
