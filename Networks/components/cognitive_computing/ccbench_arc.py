"""Lab bench assembly: the arc-style API (gates, record, state, UI) for the assessed laboratory stages that are added to existing missions of Arcs 5-8 and Arc 15.

It reuses the Arc 9-16 runtime pieces (design gate sets, the shared journal, state and UI; stage and gate rendering from `cc916_runtime`) and keeps its own artifact key
`cc_lab_bench_labbook`, so no Arc 0-16 labbook, gate set or schema is touched. The record has eight evidence checks (one per lab family) and a report gate; a check whose lab is not
built yet is backed by a gate with no fields, which can never pass, so it is reported as not complete."""

from __future__ import annotations

import dataclasses
import json
from typing import Any
from types import SimpleNamespace

from components.cognitive_computing import cc916_core as core
from components.cognitive_computing import ccbench_prune as PR
from components.cognitive_computing import ccbench_reference as _ref  # noqa: F401  (imported so the oracle is always loadable next to the engine)
from components.cognitive_computing import ccbench_edge as ED
from components.cognitive_computing import ccbench_nengo as NG
from components.cognitive_computing import ccbench_snn as SN
from components.cognitive_computing import ccbench_snn_contract as SC
from components.cognitive_computing import ccbench_speech as SP
from components.cognitive_computing.cclab_gates import MISSING, OK, WRONG
from components.cognitive_computing.cc916_runtime import NOTE as _SHARED_NOTE, _wrap_derive
from components.cognitive_computing.cclab_journal import ArcSpec, make_journal, rounded as _r
from components.cognitive_computing.cclab_state import make_state
from components.cognitive_computing.cclab_ui import make_ui as _make_base_ui
from components.cognitive_computing.ccbench_keys import KEYS

CONTENT_ID = "bench"
COMMIT = "bench_commit"
FINAL_STAGE = "lab_bench_complete"
IN_PROGRESS = "ccbench_in_progress"
DERIVED = ("scenario", "pruning_record", "snn_record", "nengodl_record", "speech_record", "edge_record", "bench_record")
SNN_GATE = "snn_evaluate"
SPEECH_GATE = "speech_judge"
SPEAKER_GATE = "speaker_judge"
EDGE_GATE = "edge_judge"
NENGO_GATES = tuple(l.gate for l in NG.LABS.values())               # snn_tune, lmu_judge, spa_judge, spatime_judge: gates whose keys come from the learner's own validated result
NOTE = ("Teaching networks and synthetic or small public data; energy figures, where they appear, are labelled proxies and times are labelled measured or estimated. "
        "Nothing here is a claim about a real device, a real plant or physical energy use.")


def _load_content() -> dict:
    """Read content/bench.json once and register it with the shared content cache, so the shared gate builder can join it with the server-side keys."""
    if CONTENT_ID not in core._CONTENT:
        path = core.CONTENT_DIR / f"{CONTENT_ID}.json"
        core._CONTENT[CONTENT_ID] = json.loads(path.read_text(encoding="utf-8"))
    return core._CONTENT[CONTENT_ID]


class BenchGateSet(core.DesignGateSet):
    """The shared design gate set, plus one gate whose answer keys depend on the learner's own validated NengoDL result (the CLO3 spiking lab, gate `snn_evaluate`).

    The result itself is never stored: the gate stores compact evidence lines (`ccbench_snn_contract.to_evidence`). Every time the gate is checked, the lines are parsed and validated again, the
    held-out metrics are recomputed from the stored predictions and the course's own labels, and the accepted answers are derived from that recomputation."""

    TOL = {"correct_first": 0.0, "correct_second": 0.0, "missed_class1_first": 0.0, "wilson_low_second": 0.002, "spike_ratio": 0.05}

    def _field_results(self, g, answers: dict, card: dict | None = None) -> dict:
        if g.id in NENGO_GATES:
            return self._nengo_results(g, answers, card)
        if g.id == SPEECH_GATE:
            return self._speech_results(g, answers, card)
        if g.id == EDGE_GATE:
            return self._edge_results(g, answers, card)
        if g.id == SPEAKER_GATE:
            return self._speaker_results(g, answers, card)
        if g.id == COMMIT:
            return self._commit_results(g, answers, card)
        if g.id != SNN_GATE:
            return super()._field_results(g, answers, card)
        raw = answers.get("evidence")
        if raw in (None, "", [], {}):
            parsed = None
            res = {"evidence": {"state": MISSING, "message": ""}}
        else:
            parsed = SC.from_evidence(raw)
            res = {"evidence": {"state": OK, "message": ""} if parsed["ok"] else {"state": WRONG, "message": "The result evidence is not valid: " + "; ".join(parsed["errors"][:3])}}
        data = parsed["data"] if parsed and parsed["ok"] else None
        if data is None:
            for f in g.fields:
                if f.id != "evidence":
                    res[f.id] = {"state": MISSING, "message": ""}
            return res
        keys = SC.answer_keys(data)
        fields = []
        for f in g.fields:
            if f.id == "evidence":
                continue
            if f.id == "margin_better":
                f = dataclasses.replace(f, key=core.norm_str(SC.MARGIN_OPTIONS[keys["margin_better"]]))
            elif f.id in self.TOL:
                if keys[f.id] is None:
                    res[f.id] = {"state": WRONG, "message": "Configuration A produced no spikes on the held-out cases, so a spike ratio is undefined. Rerun the lab with a drive that makes the neurons fire."}
                    continue
                f = dataclasses.replace(f, key=float(keys[f.id]), tol=self.TOL[f.id])
            fields.append(f)
        sub = dataclasses.replace(g, fields=tuple(fields))
        res.update(super()._field_results(sub, {k: v for k, v in answers.items() if k != "evidence"}, card))
        return res


    def _speech_results(self, g, answers: dict, card: dict | None) -> dict:
        """The spoken-digit gate: every result-dependent key is recomputed from the recordings (each checked against its SHA-256) and uses VALIDATION clips only. If the recordings cannot be read, nothing can pass."""
        try:
            keys = SP.answer_keys()
        except SP.SpeechDataError as e:
            return {f.id: {"state": WRONG, "message": f"The recordings cannot be used: {e}"} for f in g.fields}
        dyn = {"val_A": float(keys["val_A"]), "val_C": float(keys["val_C"]), "std_gain": float(keys["std_gain"]), "best_val": float(keys["best_val"]), "worst_digit": float(keys["worst_digit"]),
               "fixed_frames": float(keys["fixed_frames"])}
        fields = []
        for f in g.fields:
            if f.id in dyn:
                f = dataclasses.replace(f, key=dyn[f.id], tol=0.0)
            elif f.id == "best":
                f = dataclasses.replace(f, key=core.norm_str(SP.CONFIG_TEXT[keys["best"]]))
            fields.append(f)
        return super()._field_results(dataclasses.replace(g, fields=tuple(fields)), answers, card)

    def _speaker_results(self, g, answers: dict, card: dict | None) -> dict:
        """The speaker-comparison gate: its numeric keys are facts of the split read from the verified manifest (speaker overlap, clip counts). No key reads a recognition result of any clip."""
        try:
            keys = SP.speaker_answer_keys()
        except SP.SpeechDataError as e:
            return {f.id: {"state": WRONG, "message": f"The recordings cannot be used: {e}"} for f in g.fields}
        fields = [dataclasses.replace(f, key=float(keys[f.id]), tol=0.0) if f.id in keys else f for f in g.fields]
        return super()._field_results(dataclasses.replace(g, fields=tuple(fields)), answers, card)

    def _edge_results(self, g, answers: dict, card: dict | None) -> dict:
        """The measured-latency gate: the learner's file must be accepted (the evidence lines are validated again), but no key reads a timing - the keys are a fixed scenario and facts of the fixed network."""
        raw = answers.get("evidence")
        if raw in (None, "", [], {}):
            res = {"evidence": {"state": MISSING, "message": ""}}
            ok = False
        else:
            parsed = ED.from_evidence(raw)
            ok = parsed["ok"]
            res = {"evidence": {"state": OK, "message": ""} if ok else {"state": WRONG, "message": "The result evidence is not valid: " + "; ".join(parsed["errors"][:3])}}
        if not ok:
            for f in g.fields:
                if f.id != "evidence":
                    res[f.id] = {"state": MISSING, "message": ""}
            return res
        sub = dataclasses.replace(g, fields=tuple(f for f in g.fields if f.id != "evidence"))
        res.update(super()._field_results(sub, {k: v for k, v in answers.items() if k != "evidence"}, card))
        return res

    def _commit_results(self, g, answers: dict, card: dict | None) -> dict:
        """The commit gate: its keys are recomputed from the learner's RECORDED, re-validated lab evidence (never from a flag), so an unrecorded, edited or foreign result leaves the keys undefined and the answers wrong."""
        prov = evidence_provenance(card) if card is not None else None
        keys: dict[str, Any] = {}
        if prov is not None and all(prov[gid]["ok"] for gid in RESULT_GATES):
            keys["own_runs"] = float(sum(1 for gid in RESULT_GATES if prov[gid]["own"]))
            lmu = prov["lmu_judge"]["data"]
            keys["lmu_theta"] = float(next(c for c in lmu["candidates"] if c["name"] == lmu["selected"])["params"]["theta"])
            keys["tune_verdict"] = core.norm_str(NG.answer_keys(NG.LABS["tune"], prov["snn_tune"]["data"])["verdict"][1])
        fields = []
        for f in g.fields:
            if f.id in ("own_runs", "lmu_theta"):
                f = dataclasses.replace(f, key=keys.get(f.id), tol=0.0)
            elif f.id == "tune_verdict":
                f = dataclasses.replace(f, key=keys.get(f.id))
            fields.append(f)
        res = {}
        for f in fields:
            if f.id in ("own_runs", "lmu_theta", "tune_verdict") and f.key is None:
                v = answers.get(f.id)
                res[f.id] = {"state": MISSING if v in (None, "", [], {}) else WRONG, "message": "" if v in (None, "", [], {}) else "That cannot be checked until the lab results it refers to are recorded and valid."}
        rest = dataclasses.replace(g, fields=tuple(f for f in fields if f.id not in res))
        res.update(super()._field_results(rest, answers, card))
        return res

    def _nengo_results(self, g, answers: dict, card: dict | None) -> dict:
        """Gates of the selection labs (G1 tuning, G2 LMU, G3 SPA, G4 SPA with time): the evidence lines are parsed and validated again, the keys are recomputed from the validation predictions in them
        and the course's own labels, and the fields without a stored key (marked by key None) are given those recomputed keys. Only VALIDATION quantities are asked; the test outcome never feeds a key."""
        lab = NG.lab_by_gate(g.id)
        raw = answers.get("evidence")
        if raw in (None, "", [], {}):
            parsed = None
            res = {"evidence": {"state": MISSING, "message": ""}}
        else:
            parsed = NG.from_evidence(lab, raw)
            res = {"evidence": {"state": OK, "message": ""} if parsed["ok"] else {"state": WRONG, "message": "The result evidence is not valid: " + "; ".join(parsed["errors"][:3])}}
        data = parsed["data"] if parsed and parsed["ok"] else None
        if data is None:
            for f in g.fields:
                if f.id != "evidence":
                    res[f.id] = {"state": MISSING, "message": ""}
            return res
        keys = NG.answer_keys(lab, data)
        fields = []
        for f in g.fields:
            if f.id == "evidence":
                continue
            if f.id in keys:
                mode, key, tol = keys[f.id]
                f = dataclasses.replace(f, key=core.norm_str(key) if mode == "str" else float(key), tol=tol)
            fields.append(f)
        sub = dataclasses.replace(g, fields=tuple(fields))
        res.update(super()._field_results(sub, {k: v for k, v in answers.items() if k != "evidence"}, card))
        return res


def _snn_record(data: dict) -> dict:
    a, b = SC.config_summary(data, 0), SC.config_summary(data, 1)
    rows = []
    for k, summ in enumerate((a, b)):
        c = data["configs"][k]
        rows.append({"name": c["name"], "neurons_per_channel": c["neurons"], "epochs": c["epochs"], "heldout_correct": summ["correct"], "heldout_of": summ["n"], "confusion": summ["confusion"],
                     "balanced_accuracy": _r(summ["balanced_accuracy"]), "mean_margin": _r(summ["mean_margin"]), "wilson95": [_r(summ["wilson"][0]), _r(summ["wilson"][1])], "mean_test_spikes": c["spikes"]})
    local = data["mode"] == "local_nengodl"
    return {"execution_mode": data["mode"], "credit": "run reported by the learner (self-reported, not verified by the course)" if local else "analysis of the maintainer's reference result (interpretation credit, not credit for running NengoDL)",
            "versions": data["versions"], "run_seconds_reported": data["seconds"], "configs": rows,
            "limitation": "24 held-out cases from one synthetic split give a wide uncertainty; the result says nothing about real stations or other tasks"}


def _nengodl_record(P, A) -> dict | None:
    """One entry per selection lab whose gate has passed: what was selected (by validation), the final test outcome, the complexity and the credit wording. Recomputed from the stored evidence lines."""
    out = {}
    for lab in NG.LABS.values():
        if not P(lab.gate):
            continue
        parsed = NG.from_evidence(lab, A(lab.gate).get("evidence"))
        if not parsed["ok"]:
            continue
        d = parsed["data"]
        sel = next(c for c in d["candidates"] if c["name"] == d["selected"])
        local = d["mode"] == "local_nengodl"
        out[lab.key] = {"lab": lab.lab_id, "execution_mode": d["mode"],
                        "credit": "run reported by the learner (self-reported, not verified by the course)" if local else "analysis of the maintainer's reference result (interpretation credit, not credit for running NengoDL)",
                        "selected": d["selected"], "selected_params": sel["params"], "selection_rule": NG.OBJECTIVE[lab.kind], "tie_break": NG.TIE_BREAK, "complexity": sel["complexity"],
                        "validation_score": _r(sel["val_score"]), "final_test_score": _r(d["final"]["score"]), "candidates": [c["name"] for c in d["candidates"]],
                        "versions": d["versions"], "run_seconds_reported": d["seconds"]}
    return out or None


RESULT_GATES = ("snn_evaluate", "snn_tune", "lmu_judge", "spa_judge", "spatime_judge", "spatune_judge", "edge_judge")       # the gates that rest on a result file: own run or maintainer's reference
FIXED_GATES = ("prune_cut", "quant_round", "extract_rules", "energy_proxy", "speech_judge", "speaker_judge")               # computed in the app from fixed fixtures or recordings: no learner-run model
LAB_NAMES = {"prune_cut": "Pruning", "quant_round": "Quantisation", "extract_rules": "Knowledge extraction", "energy_proxy": "Energy proxy", "snn_encode": "Spiking encoding", "snn_evaluate": "Spiking classifier (NengoDL)",
             "snn_tune": "Spiking tuning (NengoDL)", "lmu_judge": "Legendre memory (NengoDL)", "spa_judge": "Semantic-pointer retrieval (NengoDL)", "spatime_judge": "Semantic-pointer memory through time (NengoDL)",
             "speech_judge": "Spoken digits", "speaker_judge": "Spoken digits: unseen speakers", "spatune_judge": "Semantic-pointer memory: effect of training data (NengoDL)", "edge_judge": "Measured latency"}


def evidence_provenance(jr: dict) -> dict[str, dict]:
    """For every result-file lab: whether its STORED evidence still validates under the current contract, whether it is an own self-reported run, and the validated data. Nothing is read from a flag."""
    out: dict[str, dict] = {}
    gates = (jr.get("gate_evidence") or {}) if isinstance(jr, dict) else {}
    for gid in RESULT_GATES:
        ev = ((gates.get(gid) or {}).get("answers") or {}).get("evidence")
        if gid == SNN_GATE:
            parsed = SC.from_evidence(ev) if ev else {"ok": False, "data": None}
            own = parsed["ok"] and parsed["data"]["mode"] == "local_nengodl"
        elif gid == EDGE_GATE:
            parsed = ED.from_evidence(ev) if ev else {"ok": False, "data": None}
            own = parsed["ok"] and parsed["data"]["mode"] == "local_benchmark"
        else:
            lab = NG.lab_by_gate(gid)
            parsed = NG.from_evidence(lab, ev) if ev else {"ok": False, "data": None}
            own = parsed["ok"] and parsed["data"]["mode"] == "local_nengodl"
        out[gid] = {"ok": bool(parsed["ok"]), "own": bool(own), "data": parsed["data"] if parsed["ok"] else None}
    return out


def _bench_record(P, jr: dict) -> dict:
    """The committed record's provenance table: what each lab rests on. A reference analysis stays interpretation credit and a lab computed from fixed data is never presented as a learner run."""
    prov = evidence_provenance(jr)
    rows = []
    for gid in ("prune_cut", "quant_round", "extract_rules", "energy_proxy", "snn_evaluate", "snn_tune", "lmu_judge", "spa_judge", "spatime_judge", "spatune_judge", "speech_judge", "speaker_judge", "edge_judge"):
        if not P(gid):
            continue
        if gid in FIXED_GATES:
            how = "computed in the app from fixed teaching data (no learner-run model or benchmark)"
        elif prov[gid]["own"]:
            how = "own run reported by the learner (self-reported, not verified by the course)"
        else:
            how = "maintainer's reference result analysed (interpretation credit only; no execution credit)"
        rows.append({"lab": LAB_NAMES[gid], "basis": how})
    own = sum(1 for g in RESULT_GATES if prov[g]["own"])
    return {"labs": rows, "own_self_reported_runs": own, "reference_analyses": len(RESULT_GATES) - own, "execution_verified": False,
            "limitation": "small synthetic or small-sample fixtures; self-reported or maintainer-run evidence the course cannot verify; no measured energy; no real plant or device"}


def _speaker_summary() -> dict:
    """The unseen-speaker comparison of the frozen selected configuration, recomputed from the recordings (reporting only; it never feeds a key)."""
    cmp_ = SP.compare_modes()
    return {"configuration": SP.CONFIG_TEXT[cmp_["name"]], "recording_split_correct": cmp_["record"]["correct"], "recording_split_of": cmp_["record"]["n"], "unseen_speakers_correct": cmp_["speaker"]["correct"],
            "unseen_speakers_of": cmp_["speaker"]["n"], "unseen_speakers": sorted(SP.speaker_sets()[SP.SPEAKER_ROLE]),
            "note": "three unseen speakers, all male, clean isolated digits: not evidence about other voices, noise or continuous speech"}


def _speech_record() -> dict:
    k = SP.answer_keys()
    m = SP.manifest()
    best = k["best"]
    test = SP.evaluate(SP.CONFIGS[best], "test")
    return {"dataset": m["dataset"], "upstream_tag": m["upstream_tag"], "license": m["license"], "recordings": m["counts"], "selected_configuration": SP.CONFIG_TEXT[best], "selection_rule": SP.SELECT_RULE,
            "validation_correct": k["best_val"], "validation_of": 60, "test_correct": test["correct"], "test_of": test["n"],
            "limitation": "three speakers appear in the fitting, validation and test clips; ten isolated digits; not speech recognition and not a test on a new voice"}


def _edge_record(data: dict) -> dict:
    local = data["mode"] == "local_benchmark"
    e = data["env"]
    return {"execution_mode": data["mode"], "credit": "run reported by the learner (self-reported, not verified by the course)" if local else "analysis of the maintainer's reference result (interpretation credit, not credit for running the benchmark)",
            "target": e["target"], "target_label": e["target_label"] if e["target"] == "edge" else "general host", "host": f"{e['system']} {e['machine']}, Python {e['python']}, NumPy {e['numpy']}", "blocks": data["blocks"], "warmup": data["warmup"],
            "implementations": [{"id": v["id"], "median_block_us": _r(v["summary"]["median_ns"] / 1000), "p95_block_us": _r(v["summary"]["p95_ns"] / 1000), "average_per_example_ns": _r(v["summary"]["per_example_median_ns"])} for v in data["variants"]],
            "limitation": "timings of one tiny network on one machine; the course cannot verify the run; not an energy measurement and not a statement about any other device"}


def _derive(jr: dict, P, A) -> dict:
    out: dict = {"scenario": {"canonical_id": "Arc 5 wavy-signal network (8 hidden units) / held-out probe x = -7/8 ... 7/8", "teacher": PR.TEACHER_CFG, "note": PR.UNIVERSAL_NOTE,
                              "snn_task": SN.TASK_ID, "snn_note": SN.UNIVERSAL_NOTE},
                 "pruning_record": None, "snn_record": None, "nengodl_record": None}
    if P("snn_encode") and P(SNN_GATE):
        parsed = SC.from_evidence(A(SNN_GATE).get("evidence"))
        if parsed["ok"]:
            out["snn_record"] = _snn_record(parsed["data"])
    out["nengodl_record"] = _nengodl_record(P, A)
    out["speech_record"] = None
    out["edge_record"] = None
    out["bench_record"] = _bench_record(P, jr) if P(COMMIT) else None
    if P(SPEECH_GATE):
        try:
            out["speech_record"] = _speech_record()
            if P(SPEAKER_GATE):
                out["speech_record"]["speaker_comparison"] = _speaker_summary()
        except SP.SpeechDataError:
            out["speech_record"] = None
    if P(EDGE_GATE):
        parsed = ED.from_evidence(A(EDGE_GATE).get("evidence"))
        if parsed["ok"]:
            out["edge_record"] = _edge_record(parsed["data"])
    if P("prune_cut"):
        base = PR.teacher()
        pct = PR.safe_percent("weights")
        k = int(round(pct * PR.N_WEIGHTS / 100.0))
        pruned = PR.prune_weights(base, k)
        out["pruning_record"] = {"method": "magnitude", "percent_removed": _r(pct), "weights_removed": k, "weights_retained": PR.retained_weights(pruned),
                                 "validation_mse_unpruned": _r(PR.validation_mse(base)), "validation_mse_pruned": _r(PR.validation_mse(pruned)),
                                 "heldout_probe_mse_unpruned": _r(PR.probe_mse(base)), "heldout_probe_mse_pruned": _r(PR.probe_mse(pruned)),
                                 "chosen_by": "validation rows only", "limitation": "one tiny teaching network; biases not pruned; ranking across layers by magnitude is a poor importance proxy"}
    return out


def make_bench():
    content = _load_content()
    base = core.build_gateset(CONTENT_ID, KEYS)
    gates = BenchGateSet(base.arc, base.gates, base._titles, base.dynamic)
    groups = {i: tuple(c["gates"]) for i, c in enumerate(content["checks"])}
    check_names = tuple(c["name"] for c in content["checks"])
    pred = tuple((gid, g.fields[0].id) for gid, g in gates.gates.items() if g.prediction)
    spec = ArcSpec(arc="BENCH", key=content["artifact_key"], gates=gates, groups=groups, check_names=check_names, commit_gate=COMMIT, in_progress_stage=IN_PROGRESS, final_stage=FINAL_STAGE,
                   saved_check="A valid, saved lab bench record", derived_keys=DERIVED + ("predictions",), derive=_wrap_derive(_derive, spec_pred=pred, n="bench"), prediction_gates=pred)
    journal = make_journal(spec)
    state = make_state(journal, "ccbench", {})
    base = _make_base_ui(gates, journal, state, NOTE, COMMIT)
    stage_index = {s["design_id"]: s for s in content["stages"]}
    api = SimpleNamespace(n="bench", content=content, gates=gates, journal=journal, state=state, base=base, spec=spec, note=NOTE, stage_index=stage_index)
    api.is_complete = lambda iid: state.is_explored(iid) or state.is_gate_instance_complete(iid)
    return api


ARC = make_bench()
