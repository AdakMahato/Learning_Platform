"""Cognitive Computing Arc 2 - the versioned Associative Memory Journal (pure; no Streamlit). Stored through the platform's generic
course-artifact API under its OWN key; the Arc 0 Blueprint and Arc 1 model-card schemas are untouched.

Trust model: the journal stores only what the learner produced (validated gate answers and the experiment settings: memory set,
update order, temperature, seed, sample count). Everything derived - the Hopfield trace and energies, Hamming distances, outcome kind,
the exact Boltzmann distribution version, the sample summary, predictions/diagnoses/limitations, every completion check and the stage -
is recomputed on load/import. A stored or imported "validated" flag, check result or derived array is never read.
"""

from __future__ import annotations

import copy
import json
import math
from typing import Any

from components.cognitive_computing import cc2_boltzmann_model as bm
from components.cognitive_computing import cc2_gates as G
from components.cognitive_computing import cc2_scenarios as S

COURSE_ID = "cognitive_computing"
ARTIFACT_KEY = "cc2_associative_memory_journal"
KIND = "cc2_associative_memory_journal"
SCHEMA = 1
ARC = "CC2"
MAX_BYTES = 100_000
STAGE_IN_PROGRESS, STAGE_BASELINE = "cc2_in_progress", "arc2_associative_memory_baseline"
EXACT_VERSION = "boltzmann3_v1"
_TOP_KEYS = {"artifact_kind", "schema_version", "course_id", "arc", "current_stage", "hopfield_experiment", "boltzmann_experiment", "gate_evidence",
             "predictions", "failure_diagnoses", "limitations", "completion_evidence", "updated_at"}
Journal = dict[str, Any]

CHECK_NAMES = ("Bipolar encoding and Hebbian weights", "Local field and asynchronous update", "Energy calculation and descent", "A Hopfield failure mode diagnosed",
               "Boltzmann probability from energy and Z", "Temperature and sampling versus exact", "A supported model comparison with a limitation")
CHECK_SAVED = "A valid, saved journal"
PREDICTION_GATES = ("m1_predict", "m4_predict", "m8_predict")


def default_journal() -> Journal:
    return recompute({"artifact_kind": KIND, "schema_version": SCHEMA, "course_id": COURSE_ID, "arc": ARC, "current_stage": STAGE_IN_PROGRESS,
                      "hopfield_experiment": {"scenario_id": "hopfield_eight_unit_capstone_v1", "encoding": "bipolar", "memory_set": None, "update_schedule": None},
                      "boltzmann_experiment": {"scenario_id": "boltzmann_three_unit_v1", "temperature": None, "seed": None, "sample_count": None},
                      "gate_evidence": {}})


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


def _clean_answers(gate_id: str, answers: Any, journal: Journal | None) -> dict:
    if not isinstance(answers, dict):
        return {}
    allowed = {f.id for f in G.gate_fields(G.GATES[gate_id], journal)}
    allowed |= {"limit", "evidence"} if gate_id == "m8_limit" else set()
    out = {}
    for k, v in answers.items():
        if k in allowed:
            cv = _clean_value(v)
            if cv is not None:
                out[k] = cv
    return out


def _clean_hopfield(h: Any) -> tuple[str | None, str | None]:
    h = h if isinstance(h, dict) else {}
    ms, sc = h.get("memory_set"), h.get("update_schedule")
    return (ms if ms in S.CAPSTONE_SETS else None, sc if sc in S.CAPSTONE_SCHEDULES else None)


def _clean_bm(b: Any) -> tuple[float | None, int | None, int | None]:
    b = b if isinstance(b, dict) else {}
    T, seed, n = b.get("temperature"), b.get("seed"), b.get("sample_count")
    T = round(float(T), 2) if isinstance(T, (int, float)) and not isinstance(T, bool) and math.isfinite(T) and S.BM_T_RANGE[0] <= T <= S.BM_T_RANGE[1] else None
    seed = seed if isinstance(seed, int) and not isinstance(seed, bool) and 0 <= seed <= 9999 else None
    n = n if isinstance(n, int) and not isinstance(n, bool) and n in S.BM_SAMPLE_CHOICES else None
    return (T, seed, n) if None not in (T, seed, n) else (None, None, None)       # all three or none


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
    j = default_journal()
    unknown = set(raw) - _TOP_KEYS
    if unknown:
        warnings.append(f"ignored unknown field(s): {', '.join(sorted(str(u) for u in unknown)[:5])}")
    ms, sc = _clean_hopfield(raw.get("hopfield_experiment"))
    if (raw.get("hopfield_experiment") or {}).get("memory_set") not in (None, ms) or (raw.get("hopfield_experiment") or {}).get("update_schedule") not in (None, sc):
        warnings.append("an invalid Hopfield setting was dropped")
    j["hopfield_experiment"].update({"memory_set": ms, "update_schedule": sc})
    T, seed, n = _clean_bm(raw.get("boltzmann_experiment"))
    if T is None and any((raw.get("boltzmann_experiment") or {}).get(k) is not None for k in ("temperature", "seed", "sample_count")):
        warnings.append("invalid Boltzmann settings were dropped")
    j["boltzmann_experiment"].update({"temperature": T, "seed": seed, "sample_count": n})
    ev = raw.get("gate_evidence")
    if isinstance(ev, dict):
        for gid, rec in ev.items():
            if gid in G.GATES and isinstance(rec, dict):
                j["gate_evidence"][gid] = {"answers": _clean_answers(gid, rec.get("answers"), j)}
    return recompute(j), warnings


# --- derived state -----------------------------------------------------------------------------------------------------------------------------------

def gate_answers(j: Journal, gate_id: str) -> dict:
    return ((j.get("gate_evidence") or {}).get(gate_id) or {}).get("answers") or {}


def gate_passed(j: Journal, gate_id: str) -> bool:
    rec = (j.get("gate_evidence") or {}).get(gate_id)
    return bool(rec) and bool(G.check_gate(gate_id, rec.get("answers"), j)["passed"])


def core_checks(j: Journal) -> dict[str, bool]:
    """The seven evidence checks, recomputed from stored answers and settings on every call."""
    P = lambda *ids: all(gate_passed(j, g) for g in ids)          # noqa: E731
    hop, bmx = G._config(j) is not None, G._bm_config(j) is not None
    return {
        CHECK_NAMES[0]: P("m1_hamming", "m2_encode", "m2_hebb", "m2_matrix"),
        CHECK_NAMES[1]: P("m3_predict", "m3_tie", "m3_trace"),
        CHECK_NAMES[2]: P("m4_target", "m4_corrupt", "m4_calc"),
        CHECK_NAMES[3]: P("m5_blame", "m5_spurious", "m5_inverse", "m5_sync", "m5_diagnose"),
        CHECK_NAMES[4]: P("m6_energy", "m6_norm", "m6_table"),
        CHECK_NAMES[5]: P("m7_cond", "m7_interpret") and bmx,
        CHECK_NAMES[6]: P("m8_run", "m8_compare", "m8_limit") and hop and bmx,
    }


def is_valid(j: Journal) -> bool:
    return (j.get("artifact_kind") == KIND and j.get("schema_version") == SCHEMA and j.get("course_id") == COURSE_ID and j.get("arc") == ARC)


def arc_checks(j: Journal) -> dict[str, bool]:
    out = core_checks(j)
    out[CHECK_SAVED] = gate_passed(j, "m8_dossier") and is_valid(j)
    return out


def hopfield_summary(j: Journal) -> dict | None:
    cfg = G._config(j)
    if cfg is None:
        return None
    o = G.hopfield_outcome(*cfg)
    return {"memory_set": cfg[0], "update_schedule": cfg[1], "initial_state": list(o["cue"]), "final_state": list(o["final"]), "update_units": list(o["run"]["schedule"]),
            "energy_trace": [round(e, 6) for e in o["run"]["energies"]], "initial_hamming_distance": o["d_before"], "final_hamming_distance": o["d_after"], "outcome": o["kind"],
            "converged": o["run"]["converged"]}


def boltzmann_summary(j: Journal) -> dict | None:
    cfg = G._bm_config(j)
    if cfg is None:
        return None
    T, seed, n = cfg
    d = bm.distribution(S.BM_W, S.BM_B, T)
    run = bm.gibbs_sample(S.BM_W, S.BM_B, T, seed, n)
    s = bm.sampling_summary(run["samples"], d)
    return {"temperature": T, "seed": seed, "sample_count": n, "Z": d["Z"], "exact_probabilities_version": EXACT_VERSION,
            "exact": {k: round(v, 6) for k, v in s["exact"].items()}, "sample_counts": s["counts"], "max_abs_diff": round(s["max_abs_diff"], 6)}


def recompute(j: Journal) -> Journal:
    """Rebuild every derived field from the evidence (summaries, predictions, diagnoses, limitations, checks, stage)."""
    j = dict(j)
    h, b = dict(j.get("hopfield_experiment") or {}), dict(j.get("boltzmann_experiment") or {})
    hs, bs = hopfield_summary(j), boltzmann_summary(j)
    for k in ("trace_summary", "energy_trace", "initial_hamming_distance", "final_hamming_distance", "outcome", "initial_state", "final_state", "update_units"):
        h.pop(k, None)
    h.update({k: v for k, v in (hs or {}).items() if k not in ("memory_set", "update_schedule")})
    for k in ("exact_probabilities_version", "sample_summary", "Z", "learner_interpretation"):
        b.pop(k, None)
    if bs:
        b.update({"exact_probabilities_version": bs["exact_probabilities_version"], "sample_summary": {"counts": bs["sample_counts"], "max_abs_diff": bs["max_abs_diff"]}, "Z": bs["Z"]})
    j["hopfield_experiment"], j["boltzmann_experiment"] = h, b
    j["predictions"] = [{"gate": g, "value": gate_answers(j, g).get("prediction")} for g in PREDICTION_GATES if gate_passed(j, g)]
    j["failure_diagnoses"] = [{"cause": gate_answers(j, "m5_diagnose").get("cause"), "evidence": gate_answers(j, "m5_diagnose").get("evidence"),
                               "change": gate_answers(j, "m5_diagnose").get("change")}] if gate_passed(j, "m5_diagnose") else []
    j["limitations"] = [{"limitation": gate_answers(j, "m8_limit").get("limit"), "evidence": gate_answers(j, "m8_limit").get("evidence")}] if gate_passed(j, "m8_limit") else []
    checks = arc_checks(j)
    j["completion_evidence"] = {k: bool(v) for k, v in checks.items()}
    j["current_stage"] = STAGE_BASELINE if (gate_passed(j, "m8_defend") and all(checks.values())) else STAGE_IN_PROGRESS
    j.pop("updated_at", None)
    return j


# --- updates (pure: journal in, journal out) -----------------------------------------------------------------------------------------------------------

def record_gate(j: Journal, gate_id: str, answers: dict) -> tuple[Journal, dict]:
    """Validate; store the learner's answers only when the gate passes. The result is always returned for feedback."""
    result = G.check_gate(gate_id, answers, j)
    if not result["passed"]:
        return j, result
    new = copy.deepcopy(j)
    new.setdefault("gate_evidence", {})[gate_id] = {"answers": _clean_answers(gate_id, answers, j)}
    new = recompute(new)
    return new, G.check_gate(gate_id, new["gate_evidence"][gate_id]["answers"], new)


def record_hopfield(j: Journal, memory_set: str, schedule_id: str) -> tuple[Journal, str | None]:
    ms, sc = _clean_hopfield({"memory_set": memory_set, "update_schedule": schedule_id})
    if ms is None or sc is None:
        return j, "Choose one of the offered memory sets and update orders."
    new = copy.deepcopy(j)
    new["hopfield_experiment"].update({"memory_set": ms, "update_schedule": sc})
    return recompute(new), None


def record_boltzmann(j: Journal, temperature: float, seed: int, sample_count: int) -> tuple[Journal, str | None]:
    T, sd, n = _clean_bm({"temperature": temperature, "seed": seed, "sample_count": sample_count})
    if T is None:
        return j, "Choose a temperature in range, a seed from 0 to 9999 and one of the offered sample counts."
    new = copy.deepcopy(j)
    new["boltzmann_experiment"].update({"temperature": T, "seed": sd, "sample_count": n})
    return recompute(new), None


# --- export / import ---------------------------------------------------------------------------------------------------------------------------------------

def export_json(j: Journal) -> str:
    return json.dumps(j, indent=2, sort_keys=True)


def parse_import(raw: bytes | str) -> dict[str, Any]:
    """Validate an uploaded journal WITHOUT touching saved work. Returns {ok, artifact, errors, warnings, preview}."""
    try:
        data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
        if len(data) > MAX_BYTES:
            return {"ok": False, "errors": [f"file is too large (limit {MAX_BYTES // 1000} KB)"], "warnings": [], "artifact": None, "preview": None}
        parsed = json.loads(data.decode("utf-8"), parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"non-finite number {c}")))
        j, warnings = normalize(parsed)
    except (ValueError, UnicodeDecodeError, RecursionError) as e:
        return {"ok": False, "errors": [str(e)], "warnings": [], "artifact": None, "preview": None}
    checks = arc_checks(j)
    return {"ok": True, "errors": [], "warnings": warnings, "artifact": j,
            "preview": {"gates_validated": sum(1 for g in G.GATES if gate_passed(j, g)), "gates_total": len(G.GATES), "checks_passed": sum(checks.values()),
                        "checks_total": len(checks), "stage": j["current_stage"]}}
