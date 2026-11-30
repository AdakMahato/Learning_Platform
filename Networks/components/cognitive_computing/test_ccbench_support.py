"""Test support for the lab bench (named test_*_support so the Arc 0 hygiene scan treats it as test support): answer sheets derived from the server-side keys, and AppTest drivers that set the
real widgets of a bench stage. Nothing here is imported by the learner-facing app."""

from __future__ import annotations

from components.cognitive_computing import cc916_core as core
from components.cognitive_computing.aster_testkit import new_component  # noqa: F401  (re-exported for the tests)
from components.cognitive_computing.ccbench_keys import KEYS


def content() -> dict:
    from components.cognitive_computing.ccbench_arc import ARC
    return ARC.content


def sheet(gate_id: str) -> dict:
    """The accepted answers of one gate, in the form the widgets take (numbers as floats, choices as their display text)."""
    pub = content()["gates"][gate_id]
    out = {}
    for spec in KEYS[gate_id]["fields"]:
        f = next(x for x in pub["fields"] if x["id"] == spec["id"])
        if spec["mode"] == "num":
            out[spec["id"]] = float(spec["key"])
        elif spec["mode"] == "str":
            out[spec["id"]] = next(o for o in f["options"] if core.norm_str(o) == spec["key"])
        elif spec["mode"] == "set":
            out[spec["id"]] = [o for o in f["options"] if core.parse(o) in spec["key"]]
        elif spec["mode"] == "shape":
            continue                                                   # a hidden evidence field is supplied by the page, never typed          # a set key is stored in canonical (normalised) form; the widgets show the display text
    return out


def fill_gate(at, iid: str, gate_id: str, answers: dict, submit: bool = True):
    pub = content()["gates"][gate_id]
    for fid, value in answers.items():
        kind = next(x for x in pub["fields"] if x["id"] == fid)["kind"]
        key = f"{iid}__{fid}"
        if kind == "number":
            at.number_input(key=key).set_value(float(value))
        elif kind == "choice":
            at.radio(key=key).set_value(value)
        elif kind == "multi":
            at.multiselect(key=key).set_value(list(value))
    at.run()
    if submit:
        at.button(key=f"{iid}__check").click().run()
    return at


def stage_record(stage: dict) -> dict:
    return content()["stages"][[s["design_id"] for s in content()["stages"]].index(stage["design_id"])]


REFERENCE_CHOICE = "The maintainer's reference result (analysis only; interpretation credit, not credit for running NengoDL)"


def snn_sheet(data: dict) -> dict:
    """The answers of the result-dependent gate `snn_evaluate`, computed from a result's evidence (the visible fields only; the page supplies the evidence)."""
    from components.cognitive_computing import ccbench_snn_contract as SC
    k = SC.answer_keys(data)
    spec = {s["id"]: s for s in KEYS["snn_evaluate"]["fields"]}
    pub = {f["id"]: f for f in content()["gates"]["snn_evaluate"]["fields"]}
    out = {"correct_first": k["correct_first"], "correct_second": k["correct_second"], "missed_class1_first": k["missed_class1_first"], "wilson_low_second": k["wilson_low_second"],
           "margin_better": SC.MARGIN_OPTIONS[k["margin_better"]], "spike_ratio": k["spike_ratio"]}
    out["trained"] = [o for o in pub["trained"]["options"] if core.parse(o) in spec["trained"]["key"]]
    out["limit"] = next(o for o in pub["limit"]["options"] if core.norm_str(o) == spec["limit"]["key"])
    return out


def reference_data() -> dict:
    import pathlib
    from components.cognitive_computing import ccbench_snn_contract as SC
    path = pathlib.Path(__file__).resolve().parents[2] / "labs" / "nengodl" / "reference" / "snn_temporal_order_reference.json"
    res = SC.validate_result(path.read_text(encoding="utf-8"))
    assert res["ok"], res["errors"]
    return SC.from_evidence(SC.to_evidence(res["data"]))["data"]


NENGO_REFERENCE = {"snn_tune": "snn_tuning_reference.json", "lmu_judge": "lmu_delay_memory_reference.json", "spa_judge": "spa_retrieval_reference.json", "spatime_judge": "spa_temporal_memory_reference.json", "spatune_judge": "spa_temporal_tuning_reference.json"}


def nengo_data(gate_id: str, raw: str | None = None) -> dict:
    """The validated, evidence-round-tripped data of a selection lab's reference result (or of `raw`)."""
    import pathlib
    from components.cognitive_computing import ccbench_nengo as NG
    lab = NG.lab_by_gate(gate_id)
    if raw is None:
        raw = (pathlib.Path(__file__).resolve().parents[2] / "labs" / "nengodl" / "reference" / NENGO_REFERENCE[gate_id]).read_text(encoding="utf-8")
    res = NG.validate_result(lab, raw)
    assert res["ok"], res["errors"]
    return NG.from_evidence(lab, NG.to_evidence(lab, res["data"]))["data"]


def nengo_lines(gate_id: str, raw: str | None = None) -> list[str]:
    """The evidence lines of a selection lab's reference result (what the page hands to the gate)."""
    from components.cognitive_computing import ccbench_nengo as NG
    import pathlib
    lab = NG.lab_by_gate(gate_id)
    if raw is None:
        raw = (pathlib.Path(__file__).resolve().parents[2] / "labs" / "nengodl" / "reference" / NENGO_REFERENCE[gate_id]).read_text(encoding="utf-8")
    return NG.to_evidence(lab, NG.validate_result(lab, raw)["data"])


def nengo_answers(gate_id: str) -> dict:
    """A complete answer set for the gate as the journal takes it: the visible answers plus the evidence lines."""
    return {**nengo_sheet(gate_id), "evidence": nengo_lines(gate_id)}


def nengo_sheet(gate_id: str, data: dict | None = None) -> dict:
    """The accepted answers of a selection-lab gate for a result: static fields from the stored keys, result-dependent fields recomputed from the data (in widget form)."""
    from components.cognitive_computing import ccbench_nengo as NG
    lab = NG.lab_by_gate(gate_id)
    data = data or nengo_data(gate_id)
    keys = NG.answer_keys(lab, data)
    pub = {f["id"]: f for f in content()["gates"][gate_id]["fields"]}
    out = {}
    for spec in KEYS[gate_id]["fields"]:
        fid = spec["id"]
        if spec["mode"] == "shape":
            continue
        if fid in keys:
            mode, key, _tol = keys[fid]
            out[fid] = float(key) if mode == "num" else next(o for o in pub[fid]["options"] if core.norm_str(o) == core.norm_str(key))
        elif spec["mode"] == "str":
            out[fid] = next(o for o in pub[fid]["options"] if core.norm_str(o) == spec["key"])
        elif spec["mode"] == "set":
            out[fid] = [o for o in pub[fid]["options"] if core.parse(o) in spec["key"]]
        else:
            out[fid] = float(spec["key"])
    return out


EDGE_REFERENCE_CHOICE = "The maintainer's reference result (analysis only; interpretation credit, not credit for running the benchmark)"


def speech_sheet() -> dict:
    """The accepted answers of the spoken-digit gate, in widget form (recomputed from the recordings)."""
    from components.cognitive_computing import ccbench_speech as SP
    k = SP.answer_keys()
    pub = {f["id"]: f for f in content()["gates"]["speech_judge"]["fields"]}
    out = {"val_A": float(k["val_A"]), "val_C": float(k["val_C"]), "std_gain": float(k["std_gain"]), "best": SP.CONFIG_TEXT[k["best"]], "best_val": float(k["best_val"]), "worst_digit": float(k["worst_digit"]),
           "fixed_frames": float(k["fixed_frames"])}
    for spec in KEYS["speech_judge"]["fields"]:
        if spec["id"] in ("why_fit_only", "limit"):
            out[spec["id"]] = next(o for o in pub[spec["id"]]["options"] if core.norm_str(o) == spec["key"])
    return out


def speaker_sheet() -> dict:
    """The accepted answers of the unseen-speaker gate in widget form (facts of the split, from the manifest)."""
    from components.cognitive_computing import ccbench_speech as SP
    k = SP.speaker_answer_keys()
    pub = {f["id"]: f for f in content()["gates"]["speaker_judge"]["fields"]}
    out = {"overlap_record": k["overlap_record"], "overlap_new": k["overlap_new"], "new_clips": k["new_clips"], "new_per_digit": k["new_per_digit"]}
    for spec in KEYS["speaker_judge"]["fields"]:
        if spec["mode"] == "str":
            out[spec["id"]] = next(o for o in pub[spec["id"]]["options"] if core.norm_str(o) == spec["key"])
    return out


def edge_sheet() -> dict:
    """The accepted answers of the measured-latency gate (a fixed scenario; no timing of any host)."""
    pub = {f["id"]: f for f in content()["gates"]["edge_judge"]["fields"]}
    out = {}
    for spec in KEYS["edge_judge"]["fields"]:
        if spec["mode"] == "shape":
            continue
        if spec["mode"] == "num":
            out[spec["id"]] = float(spec["key"])
        elif spec["mode"] == "str":
            out[spec["id"]] = next(o for o in pub[spec["id"]]["options"] if core.norm_str(o) == spec["key"])
        else:
            out[spec["id"]] = [o for o in pub[spec["id"]]["options"] if core.parse(o) in spec["key"]]
    return out


def snn_answers() -> dict:
    from components.cognitive_computing import ccbench_snn_contract as SC
    import pathlib
    path = pathlib.Path(__file__).resolve().parents[2] / "labs" / "nengodl" / "reference" / "snn_temporal_order_reference.json"
    return {**snn_sheet(reference_data()), "evidence": SC.to_evidence(SC.validate_result(path.read_text(encoding="utf-8"))["data"])}


def edge_answers(raw: str | None = None) -> dict:
    import json
    import pathlib
    from components.cognitive_computing import ccbench_edge as ED
    path = pathlib.Path(__file__).resolve().parents[2] / "labs" / "edge_ai" / "reference" / "latency_reference.json"
    res = ED.validate_result(raw if raw is not None else path.read_text(encoding="utf-8"))
    assert res["ok"], res["errors"]
    return {**edge_sheet(), "evidence": ED.to_evidence(res["data"])}


def full_bench_journal(skip: tuple[str, ...] = ()):
    """A journal in which every gate except the commit gate (and `skip`) has been passed from real accepted evidence (the maintainer's reference results)."""
    from components.cognitive_computing.ccbench_arc import ARC, COMMIT
    jr = ARC.journal.default_journal()
    answers = {"prune_cut": sheet("prune_cut"), "quant_round": sheet("quant_round"), "extract_rules": sheet("extract_rules"), "energy_proxy": sheet("energy_proxy"), "snn_encode": sheet("snn_encode"),
               "snn_evaluate": snn_answers(), "snn_tune": nengo_answers("snn_tune"), "lmu_judge": nengo_answers("lmu_judge"), "spa_judge": nengo_answers("spa_judge"), "spatime_judge": nengo_answers("spatime_judge"),
               "spatune_judge": nengo_answers("spatune_judge"), "speech_judge": speech_sheet(), "speaker_judge": speaker_sheet(), "edge_judge": edge_answers()}
    for gid in ARC.gates.gates:
        if gid == COMMIT or gid in skip:
            continue
        jr, res = ARC.journal.record_gate(jr, gid, answers[gid])
        assert res["passed"] or skip, (gid, res)                       # with `skip`, gates that build on a skipped one simply stay unrecorded
    return jr


def commit_sheet(jr: dict) -> dict:
    """The accepted commit answers for a journal, in widget form. The numbers are recomputed here from the stored evidence by a second route (the generic evidence parsers), not by the gate."""
    from components.cognitive_computing import ccbench_nengo as NG
    from components.cognitive_computing import ccbench_edge as ED
    from components.cognitive_computing import ccbench_snn_contract as SC
    pub = {f["id"]: f for f in content()["gates"]["bench_commit"]["fields"]}
    ev = lambda g: jr["gate_evidence"][g]["answers"]["evidence"]  # noqa: E731
    own = int(SC.from_evidence(ev("snn_evaluate"))["data"]["mode"] == "local_nengodl") + int(ED.from_evidence(ev("edge_judge"))["data"]["mode"] == "local_benchmark")
    data = {}
    for gid in ("snn_tune", "lmu_judge", "spa_judge", "spatime_judge", "spatune_judge"):
        data[gid] = NG.from_evidence(NG.lab_by_gate(gid), ev(gid))["data"]
        own += int(data[gid]["mode"] == "local_nengodl")
    lmu = data["lmu_judge"]
    theta = next(c for c in lmu["candidates"] if c["name"] == lmu["selected"])["params"]["theta"]
    verdict = NG.answer_keys(NG.LABS["tune"], data["snn_tune"])["verdict"][1]
    out = {"own_runs": float(own), "lmu_theta": float(theta), "tune_verdict": next(o for o in pub["tune_verdict"]["options"] if core.norm_str(o) == core.norm_str(verdict)), "bytes_saved": 96.0}
    for spec in KEYS["bench_commit"]["fields"]:
        if spec["id"] in ("credit_meaning", "bench_limit"):
            out[spec["id"]] = next(o for o in pub[spec["id"]]["options"] if core.norm_str(o) == spec["key"])
    return out


def solve_bench_stage(at, iid: str, stage: dict) -> None:
    """Solve a mission-YAML lab-bench stage through its real widgets."""
    gid = stage_record(stage)["gate"]
    if gid == "snn_evaluate":
        at.radio(key=f"{iid}__w_source").set_value(REFERENCE_CHOICE).run()
        fill_gate(at, iid, gid, snn_sheet(reference_data()))
        return
    if gid == "bench_commit":
        jr = full_bench_journal()                                      # the other labs were passed in their own missions; seed a record in which they all have (real reference evidence)
        at.session_state["ccbench_labbook_store"] = jr
        at.run()
        fill_gate(at, iid, gid, commit_sheet(jr))
        return
    if gid == "speech_judge":
        fill_gate(at, iid, gid, speech_sheet())
        return
    if gid == "speaker_judge":
        fill_gate(at, iid, gid, speaker_sheet())
        return
    if gid == "edge_judge":
        at.radio(key=f"{iid}__w_source").set_value(EDGE_REFERENCE_CHOICE).run()
        fill_gate(at, iid, gid, edge_sheet())
        return
    if gid in NENGO_REFERENCE:
        at.radio(key=f"{iid}__w_source").set_value(REFERENCE_CHOICE).run()
        fill_gate(at, iid, gid, nengo_sheet(gid))
        return
    fill_gate(at, iid, gid, sheet(gid))


def play_mission_with_bench(arc_kit, at, mid: str) -> list[dict]:
    """`arc_kit.play_mission` (an arc's own test support), except that a lab-bench stage (`added_in`) is solved by this support instead of the arc's gate sheets."""
    from core.mission_loader import load_mission

    stages = load_mission("cognitive_computing", mid).stages
    played = []
    for idx, stage in enumerate(stages):
        assert arc_kit.stage_index(at, mid) == idx, (mid, idx, arc_kit.stage_index(at, mid))
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        if stage["type"] == "completion":
            played.append(stage)
            break
        if stage.get("added_in"):
            solve_bench_stage(at, f"{mid}_{idx}", stage)
        else:
            arc_kit.solve_current_stage(at, mid)
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        arc_kit.click_next(at, mid)
        played.append(stage)
    return played
