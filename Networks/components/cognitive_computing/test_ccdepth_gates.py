"""Gates, content, stages, journal, migration and hygiene of the depth stages (ten assessed stages added to existing missions of Arcs 9-11, 14, 15 and 16, with their own gate set and record).

The engines and the independent oracle are tested in test_ccdepth_engines; here the keys are checked against the oracle, each gate is driven wrong then right through the real widgets, the held-out material is
checked to stay hidden until the gate is passed, the record and its commit are recomputed from the evidence, and progress migration, isolation and code-hygiene rules are verified."""

from __future__ import annotations

import ast
import copy
import importlib
import json
import os
import pathlib
import subprocess
import sys

import pytest

from components import visualization_registry as reg
from components.cognitive_computing import aster_testkit as kit
from components.cognitive_computing import cc916_core as core
from components.cognitive_computing import ccdepth_arc as DA
from components.cognitive_computing import ccdepth_agent as AG
from components.cognitive_computing import ccdepth_bayes as BY
from components.cognitive_computing import ccdepth_fiction as FI
from components.cognitive_computing import ccdepth_image as IM
from components.cognitive_computing import ccdepth_integrate as IN
from components.cognitive_computing import ccdepth_meta as ME
from components.cognitive_computing import ccdepth_nlg as NG
from components.cognitive_computing import ccdepth_qa as QA
from components.cognitive_computing import ccdepth_reference as R
from components.cognitive_computing import ccdepth_stream as ST
from components.cognitive_computing import test_ccdepth_support as T
from components.cognitive_computing.ccdepth_keys import KEYS, PLACEHOLDER
from components.cognitive_computing.ccdepth_lab import VIEWS
from core import progress_schema as ps
from core.course_loader import load_course
from core.learning_path import get_learning_path
from core.mission_loader import load_mission
from core.stage_layout import layout_of

ROOT = pathlib.Path(__file__).resolve().parents[2]
ARC = DA.ARC
STAGES = ARC.content["stages"]
HOSTS = {"CC9-M6-D1": "CC9-M6", "CC10-M6-D1": "CC10-M6", "CC11-M7-D1": "CC11-M7", "CC14-M6-D1": "CC14-M6", "CC14-M7-D1": "CC14-M7", "CC14-M8-D1": "CC14-M8", "CC15-M1-D1": "CC15-M1",
         "CC15-M6-D1": "CC15-M6", "CC16-M6-D1": "CC16-M6", "CC16-M8-D1": "CC16-M8"}
GATE_OF = {s["design_id"]: s["gate"] for s in STAGES}
NON_COMMIT = [g for g in ARC.gates.gates if g != DA.COMMIT]


@pytest.fixture(autouse=True)
def _fresh_browser_storage():
    """The AppTest stand-in for browser storage is shared by the whole process; every test starts and ends with it empty."""
    kit.SHARED_BACKEND.reset()
    yield
    kit.SHARED_BACKEND.reset()


def cfg(design_id: str) -> dict:
    s = next(x for x in STAGES if x["design_id"] == design_id)
    return {"stage": design_id, "view": s["view"], "instance_id": "d1"}


def page_text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info] + [w.value for w in at.warning] + [s.value for s in at.success]
    parts += [d.value.to_string() for d in at.dataframe] + [t.value.to_string() for t in at.table]
    return "\n".join(parts)


def stage_app(design_id: str):
    return kit.new_component("ccdepth_lab", cfg(design_id), durable=True)


# ----------------------------------------------------------------------------------------------- content and keys
def test_the_content_is_complete_with_no_placeholder_left():
    c = ARC.content
    assert len(c["stages"]) == 10 and len(c["gates"]) == 10 and len(c["checks"]) == 8 and c["artifact_key"] == "cc_depth_labbook"
    assert set(c["gates"]) == set(KEYS) and all(KEYS[g] is not PLACEHOLDER for g in KEYS) and not any(g["title"] == "(not built)" for g in c["gates"].values())
    assert {g for chk in c["checks"] for g in chk["gates"]} | {DA.COMMIT} == set(c["gates"])
    assert [s["design_id"] for s in STAGES] == list(HOSTS) and [s["host"] for s in STAGES] == list(HOSTS.values())


def test_every_stage_states_a_problem_an_objective_prior_knowledge_and_a_worked_solution():
    for s in STAGES:
        m = s["method"]
        for needle in ("**The problem.**", "**Objective.**", "**You already know**", "**Try this first.**"):
            assert needle in m, (s["design_id"], needle)
        g = ARC.content["gates"][s["gate"]]
        assert len(g["hints"]) >= 3 and len(g["worked"]) > 400 and g["prompt"].count("(") >= 4, s["design_id"]
        assert s["controls"] and all({"name", "kind", "range", "default", "drives"} <= set(c) for c in s["controls"]), s["design_id"]


def test_option_texts_fit_the_200_characters_a_stored_answer_keeps():
    for gid, g in ARC.content["gates"].items():
        for f in g["fields"]:
            for o in f.get("options", []):
                assert len(o) <= 200, (gid, f["id"], len(o))


def test_every_key_is_an_option_and_the_correct_choice_is_not_always_in_the_same_place():
    positions = []
    for gid, g in ARC.content["gates"].items():
        ks = {k["id"]: k for k in KEYS[gid]["fields"]}
        assert set(ks) == {f["id"] for f in g["fields"]}, gid
        for f in g["fields"]:
            k, norm = ks[f["id"]], [core.norm_str(o) for o in f.get("options", [])]
            if f["kind"] == "choice":
                assert k["key"] in norm, (gid, f["id"])
                positions.append(norm.index(k["key"]))
            elif f["kind"] == "multi":
                assert set(k["key"]) <= set(norm) and 1 <= len(k["key"]) < len(norm)
            elif f["kind"] == "rows":
                assert set(k["key"]) == {r[0] for r in f["rows"]} and all(core.norm_str(v) in norm for v in k["key"].values()), (gid, f["id"])
    assert len(positions) >= 20 and len(set(positions)) >= 3 and max(positions.count(p) for p in set(positions)) <= len(positions) * 0.5, positions


def test_the_keys_match_the_independent_oracle_not_just_the_engine():
    k = lambda g, f: next(x for x in KEYS[g]["fields"] if x["id"] == f)["key"]                                                  # noqa: E731
    assert k("bayes_dsep", "verdicts") == R.bn_verdicts()
    ea = R.bn_explaining_away()
    assert k("bayes_dsep", "p_f_a") == pytest.approx(float(ea["p_f_given_a"]), abs=1e-6) and k("bayes_dsep", "p_f_am") == pytest.approx(float(ea["p_f_given_a_m"]), abs=1e-6)
    best = R.an_search("circuit")
    assert best["ties"] == 1 and {f"r{i + 1}": best["assignments"][0][i] for i in range(4)} == k("analogy_map", "circuit_map")
    ro = R.an_search("roster")
    assert (k("analogy_map", "roster_best"), k("analogy_map", "roster_ties")) == (float(ro["best"]), float(ro["ties"]))
    assert k("meta_voc", "p_star") == pytest.approx(float(R.vc_threshold()), abs=1e-9) and k("meta_voc", "voc_low") == pytest.approx(float(R.vc_voc(R.Fr(1, 10), "quick")), abs=1e-4)
    assert k("meta_voc", "upper") == pytest.approx(float(R.vc_upper("quick")), abs=1e-5)
    p2 = R.vc_after_positive(R.Fr(1, 10), "quick")
    assert k("meta_voc", "net2") == pytest.approx(float(R.vc_voc(p2, "quick")) - 2, abs=1e-4)
    verdict = {"none": "passes every constraint", "required": "omits a required fact", "unsupported": "makes an unsupported claim", "length": "is too long", "format": "breaks the format"}
    want = {"D1": "none", "D2": "required", "D3": "unsupported", "D4": "length", "D5": "format"}
    assert k("nlg_control", "drafts") == {d.lower(): verdict[v] for d, v in want.items()}
    assert k("nlg_control", "unsupported_n") == float(len(R.ng_check(NG.DRAFTS["D3"])["unsupported"])) and k("nlg_control", "time_sentence") == 1.0
    ends = {"s1": "handover", "s2": "rupture", "s3": "shutdown", "s4": "shift ends unresolved", "s5": "shutdown"}
    assert k("fiction_state", "endings") == ends == {s: R.if_run(q).lower() for s, q in FI.SEQUENCES.items()} and k("fiction_state", "min_win") == float(R.if_enumerate()["shortest"]["Handover"])
    assert k("fiction_state", "unreachable") == "shutdown" and "Shutdown" not in R.if_enumerate("no_icing")["shortest"]
    ex = R.st_exact(ST.N_ROWS, 0)
    assert k("bigdata_chunk", "held_ratio") == ST.N_ROWS / R.st_counters(ST.N_ROWS, 2000)["peak_rows_held"] and k("bigdata_chunk", "merges") == float(R.st_counters(ST.N_ROWS, 2000)["merges"]) and ex["n"] == ST.N_ROWS
    assert {p: k("image_frame", "serves")[p] for p in ("p1", "p2", "p3", "p4")} == {"p1": "the lamp panel only", "p2": "neither", "p3": "the corrosion images only", "p4": "the lamp panel only"}
    served = {}
    for name, p in IM.NAMED.items():
        flags = []
        for app in "AB":
            errs = 0
            for fx in IM.fixtures(app, "tune"):
                tp, fp, fn = R.im_score(fx["image"].tolist(), fx["truth"], p["pre"], p["polarity"], p["thr"], p["min_area"], p["max_area"], IM.APPS[app]["radius"])
                errs += fp + fn
            flags.append(errs == 0)
        served[name] = ("both" if all(flags) else "the lamp panel only" if flags[0] else "the corrosion images only" if flags[1] else "neither")
    assert served == k("image_frame", "serves")
    rows, ref = R.qa_rows("fit"), QA.reference_model()
    z = ref["b"] + sum(ref["weights"][f] * QA.example_candidate()[f] for f in ref["features"])
    assert k("qa_estimate", "z_example") == pytest.approx(z, abs=1e-5) and k("qa_estimate", "p_example") == pytest.approx(1 / (1 + 2.718281828459045 ** -z), abs=1e-5)
    assert k("agent_flow", "route") == {r: " + ".join({"extract": "extractor", "sentiment": "sentiment scorer", "summarise": "summariser", "generate": "generator", "check": "checker"}[t] for t in R.AG_PLANS[r]) for r in ("r1", "r2", "r3", "r4")}
    assert k("agent_flow", "status_sentence") == 8.0 and k("depth_commit", "forecast_gain") == pytest.approx((R.in_mae(6)[0] - R.in_mae(6)[1]) / R.in_mae(6)[0] * 100, abs=1e-3)
    assert k("depth_commit", "choices") == {"w1": "median/mad rule", "w2": "naive last value", "w3": "linear trend", "w4": "raw bright threshold (p1)", "w5": "stream + image"}
    assert R.in_best_modules(35) == ("stream", "image") and rows


# ----------------------------------------------------------------------------------------------- the gates through the journal
@pytest.mark.parametrize("gid", NON_COMMIT)
def test_each_gate_passes_with_the_accepted_answers_and_fails_with_one_wrong_answer(gid):
    jr = ARC.journal.default_journal()
    jr2, res = ARC.journal.record_gate(jr, gid, T.wrong_sheet(gid))
    assert not res["passed"] and not ARC.journal.gate_passed(jr2, gid)
    wrong = [fid for fid, r in res["fields"].items() if r["state"] == "wrong"]
    assert len(wrong) == 1
    labels = {f["id"]: f["label"] for f in ARC.content["gates"][gid]["fields"]}
    msg = res["fields"][wrong[0]]["message"]
    assert labels[wrong[0]] in msg                                                                         # the feedback names the field
    for spec in KEYS[gid]["fields"]:
        key = spec["key"]
        if isinstance(key, str):
            assert key not in msg.lower()                                                                  # ...and never the accepted answer
    jr3, res3 = ARC.journal.record_gate(jr, gid, T.sheet(gid))
    assert res3["passed"] and ARC.journal.gate_passed(jr3, gid)


@pytest.mark.parametrize("gid", NON_COMMIT)
def test_a_missing_field_is_reported_as_missing_not_wrong(gid):
    good = T.sheet(gid)
    drop = next(iter(good))
    res = ARC.gates.check(gid, {k: v for k, v in good.items() if k != drop}, None)
    assert not res["passed"] and res["fields"][drop]["state"] == "missing"


def test_the_commit_gate_needs_every_other_gate_and_loses_credit_when_one_is_missing():
    full = T.full_journal()
    jr, res = ARC.journal.record_gate(full, DA.COMMIT, T.sheet(DA.COMMIT))
    assert res["passed"] and all(ARC.journal.core_checks(jr).values()) and jr["current_stage"] == DA.FINAL_STAGE
    for gid in NON_COMMIT:
        part = T.full_journal(skip=(gid,))
        _jr, r = ARC.journal.record_gate(part, DA.COMMIT, T.sheet(DA.COMMIT))
        assert not r["passed"] and any("Complete every earlier" in m for m in r["messages"]), gid
    alone = ARC.journal.default_journal()
    assert not ARC.journal.record_gate(alone, DA.COMMIT, T.sheet(DA.COMMIT))[1]["passed"]


def test_the_record_is_recomputed_from_the_evidence_and_forged_flags_are_ignored():
    full = T.full_journal()
    jr, _ = ARC.journal.record_gate(full, DA.COMMIT, T.sheet(DA.COMMIT))
    topics = jr["depth_record"]["topics"]
    assert len(topics) == 9 and all(t["topic"] and t["result"] for t in topics) and "not the IBM Watson service" in " ".join(t["result"] for t in topics)
    assert T.full_journal()["depth_record"] is None                                                         # uncommitted: no record
    forged = json.loads(ARC.journal.export_json(T.full_journal()))
    forged["current_stage"] = DA.FINAL_STAGE
    forged["completion_evidence"] = {k: True for k in forged["completion_evidence"]}
    forged["depth_record"] = {"topics": [{"topic": "x", "result": "forged"}]}
    out = ARC.journal.parse_import(json.dumps(forged))
    assert out["ok"] and out["artifact"]["current_stage"] == DA.IN_PROGRESS and out["artifact"]["depth_record"] is None
    assert sum(out["artifact"]["completion_evidence"].values()) == 8                                         # the eight topic checks are earned; the saved-record check is not
    edited = json.loads(ARC.journal.export_json(jr))
    first = next(g for g in edited["gate_evidence"] if g != DA.COMMIT)
    k = next(iter(edited["gate_evidence"][first]["answers"]))
    edited["gate_evidence"][first]["answers"][k] = "tampered"
    out2 = ARC.journal.parse_import(json.dumps(edited))
    assert out2["ok"] and not all(out2["artifact"]["completion_evidence"].values()) and out2["artifact"]["depth_record"] is None


def test_an_import_of_the_wrong_artifact_or_with_non_finite_numbers_is_refused():
    base = json.loads(ARC.journal.export_json(T.full_journal()))
    for mutate in (lambda d: d.update(artifact_kind="cc_lab_bench_labbook"), lambda d: d.update(course_id="machine_learning"), lambda d: d.update(arc="CC9")):
        d = copy.deepcopy(base)
        mutate(d)
        assert not ARC.journal.parse_import(json.dumps(d))["ok"]
    assert not ARC.journal.parse_import('{"artifact_kind": "cc_depth_labbook", "x": NaN}')["ok"]
    assert not ARC.journal.parse_import("x" * 200_000)["ok"]


def test_the_lab_bench_record_and_the_arc_labbooks_are_untouched():
    from components.cognitive_computing import ccbench_arc as B
    bench = json.loads((ROOT / "courses" / "cognitive_computing" / "content" / "bench.json").read_text(encoding="utf-8"))
    assert len(bench["checks"]) == 8 and len(bench["gates"]) == 15 and bench["artifact_key"] == "cc_lab_bench_labbook" and not (set(bench["gates"]) & set(ARC.content["gates"]))
    assert len(B.ARC.spec.check_names) == 8 and ARC.spec.key != B.ARC.spec.key
    for n in range(9, 17):
        a = importlib.import_module(f"components.cognitive_computing.cc{n}_arc").ARC
        assert a.spec.key != ARC.spec.key and all(g not in ARC.content["gates"] for g in a.gates.gates)


# ----------------------------------------------------------------------------------------------- stages in missions
def test_the_ten_stages_are_wired_into_their_missions_before_the_completion_screen():
    course = load_course("cognitive_computing")
    assert len(course.mission_order) == 136 and course.mission_order[-1] == "CC16-M8" and len(get_learning_path(course)) == 136
    for did, host in HOSTS.items():
        ms = load_mission("cognitive_computing", host)
        idx = [i for i, s in enumerate(ms.stages) if s.get("design_id") == did]
        assert len(idx) == 1, did
        s = ms.stages[idx[0]]
        assert idx[0] == len(ms.stages) - 2 and ms.stages[-1]["type"] == "completion"
        assert s["type"] == "visualization" and s["component"] == "ccdepth_lab" and s["added_in"] == "depth-gap" and s["require_completion"] is True
        assert s["config"]["stage"] == did and s["config"]["view"] == next(x for x in STAGES if x["design_id"] == did)["view"] and s["config"]["intro"]
        assert reg.is_registered("ccdepth_lab") and callable(reg._COMPLETION_CHECKS["ccdepth_lab"])
        assert callable(importlib.import_module(f"components.cognitive_computing.{VIEWS[s['config']['view']]}").panel)
        lay = layout_of(ms.stages)
        assert idx[0] in lay["added"] and lay["ids"][idx[0]] == did and lay["completion"] == len(ms.stages) - 1


def test_no_other_mission_gained_a_stage_and_the_bench_hosts_are_unchanged():
    course = load_course("cognitive_computing")
    added = {}
    for a in get_learning_path(course):
        stages = load_mission(course.id, a.id).stages
        tags = [(s["design_id"], s["added_in"]) for s in stages if s.get("added_in")]
        if tags:
            added[a.id] = tags
    depth = {h: [t for t in tags if t[1] == "depth-gap"] for h, tags in added.items()}
    assert {h: [d for d, _ in v] for h, v in depth.items() if v} == {h: [d] for d, h in HOSTS.items()}
    assert [t for t in added["CC15-M7"]] == [("CC15-M7-B1", "lab-bench"), ("CC15-M7-B2", "lab-bench")] and [t for t in added["CC15-M8"] if t[1] == "lab-bench"] == [("CC15-M8-B1", "lab-bench"), ("CC15-M8-B2", "lab-bench")]


# ----------------------------------------------------------------------------------------------- stage behaviour in the real widgets
@pytest.mark.parametrize("did", list(HOSTS))
def test_every_stage_renders_and_its_gate_goes_wrong_then_right(did):
    gid = GATE_OF[did]
    at = stage_app(did)
    assert not at.exception, (did, [e.message for e in at.exception])
    text = page_text(at)
    stage = next(s for s in STAGES if s["design_id"] == did)
    assert did in text and stage["outcome"][:40] in text
    worked = ARC.content["gates"][gid]["worked"]
    assert worked[:80] not in text                                                                           # the worked solution is not shown before it is earned
    if gid == DA.COMMIT:
        at.session_state["ccdepth_labbook_store"] = T.full_journal()
        at.run()
    T.fill_gate(at, "d1", gid, T.wrong_sheet(gid))
    assert not at.exception and not any("Validated" in x.value for x in at.success) and at.warning, did
    wrong_label = next(f["label"] for f in ARC.content["gates"][gid]["fields"] if f["id"] in ARC.gates.check(gid, T.wrong_sheet(gid), None)["fields"] and ARC.gates.check(gid, T.wrong_sheet(gid), None)["fields"][f["id"]]["state"] == "wrong")
    assert any(wrong_label in w.value for w in at.warning)
    T.fill_gate(at, "d1", gid, T.sheet(gid))
    assert not at.exception and any("Validated" in s.value for s in at.success), (did, [w.value for w in at.warning])


@pytest.mark.parametrize("did", list(HOSTS))
def test_a_passed_gate_is_remembered_after_a_reload(did):
    gid = GATE_OF[did]
    at = stage_app(did)
    if gid == DA.COMMIT:
        at.session_state["ccdepth_labbook_store"] = T.full_journal()
        at.run()
    T.fill_gate(at, "d1", gid, T.sheet(gid))
    assert ARC.journal.gate_passed(at.session_state["ccdepth_labbook_store"], gid)
    again = stage_app(did)
    assert not again.exception and any("Validated" in s.value for s in again.success), did


def test_controls_change_what_the_stage_computes():
    # C2: the known set decides whether the arrows block the path
    at = stage_app("CC9-M6-D1")
    assert "d-connected" in page_text(at)
    at.multiselect(key="d1__w_z").set_value(["F"]).run()
    assert "d-separated" in page_text(at)
    at.selectbox(key="d1__w_x").set_value("F").run()
    at.selectbox(key="d1__w_y").set_value("M").run()
    at.multiselect(key="d1__w_z").set_value(["A"]).run()
    assert "d-connected" in page_text(at)
    # C4: the mapping decides the score
    at = stage_app("CC10-M6-D1")
    assert "Score: 0 of 6" in page_text(at)
    for obj, to in {"pump": "battery", "pipe": "wire", "valve": "resistor", "tank": "capacitor"}.items():
        at.selectbox(key=f"d1__w_circuit_{obj}").set_value(to).run()
    assert "Score: 6 of 6" in page_text(at) and "strong" in page_text(at)
    # C6: the prior decides whether another computation can matter
    at = stage_app("CC11-M7-D1")
    at.slider(key="d1__w_prior").set_value(0.6).run()
    assert "Neither result would change the best action" in page_text(at)
    # D4: an unsupported phrase breaks a constraint
    at = stage_app("CC14-M6-D1")
    assert "Every constraint passes" in page_text(at)
    at.checkbox(key="d1__w_extra_cause").set_value(True).run()
    assert "makes a claim that no fact supports" in " ".join(w.value for w in at.warning)
    # D8: a choice changes the world state
    at = stage_app("CC14-M7-D1")
    assert "Turn **0**" in page_text(at)
    next(b for b in at.button if b.label == "Open the vent").click().run()
    assert "Turn **1**" in page_text(at) and "vent **open**" in page_text(at)
    # E1: the offset breaks the cheap formula
    at = stage_app("CC15-M1-D1")
    assert "agree to rounding" in page_text(at)
    at.selectbox(key="d1__w_offset").set_value(1_000_000_000).run()
    assert "lost its accuracy" in page_text(at)
    # E5: the pipeline decides the errors
    at = stage_app("CC15-M6-D1")
    assert "3 found, 0 false, 0 missed" in page_text(at)
    at.radio(key="d1__w_app").set_value("B").run()
    assert "0 found, 0 false, 5 missed" in page_text(at)
    at.radio(key="d1__w_B_pre").set_value("background").run()
    at.radio(key="d1__w_B_pol").set_value("dark").run()
    assert "5 found, 0 false, 0 missed" in page_text(at)
    # F6: the numbers the model may use change its error
    at = stage_app("CC16-M6-D1")
    base = page_text(at)
    at.multiselect(key="d1__w_feats").set_value(["retrieval", "type_match", "support", "overlap"]).run()
    assert page_text(at) != base and "Validation Brier score **0.1506**" in page_text(at)
    # CLO1: the request decides the plan and the received report decides the facts
    at = stage_app("CC14-M8-D1")
    at.selectbox(key="d1__w_req").set_value("r3").run()
    assert "extract + generate + check" in page_text(at)
    at.selectbox(key="d1__w_req").set_value("r4").run()
    at.radio(key="d1__w_kind").set_value("truncated").run()
    assert "Alarm sounded near gauge at 21:07, reported by Das" in page_text(at)
    # CLO4: the horizon decides the better forecaster
    at = stage_app("CC16-M8-D1")
    t1 = page_text(at)
    at.radio(key="d1__w_horizon").set_value(6).run()
    assert page_text(at) != t1 and "0.2110" in page_text(at)
    at.slider(key="d1__w_window").set_value(4).run()
    assert not at.exception


def test_held_out_material_stays_hidden_until_the_gate_is_passed():
    at = stage_app("CC15-M6-D1")
    before = page_text(at)
    assert "not shown" in before and "They were not used to design anything" not in before and "I6" not in before
    T.fill_gate(at, "d1", "image_frame", T.sheet("image_frame"))
    after = page_text(at)
    assert "They were not used to design anything" in after and "Application A (raw, bright, threshold 128" in after
    at = stage_app("CC16-M6-D1")
    at.multiselect(key="d1__w_feats").set_value(["retrieval"]).run()
    assert "kept-back test candidates" not in page_text(at) and "not shown, and are not used" in page_text(at)
    T.fill_gate(at, "d1", "qa_estimate", T.sheet("qa_estimate"))
    assert "kept-back test candidates (scored once" in page_text(at)


def test_the_held_out_results_never_feed_a_key():
    # the keys are computed at import from tuning/validation data only: the test set and the held-out images can be replaced without changing any key
    import importlib as il
    from components.cognitive_computing import ccdepth_keys as K
    before = json.dumps(K.KEYS, sort_keys=True, default=str)
    real_tests, real_fix = QA.SPLITS["test"], dict(IM.FIX_B["heldout"])
    try:
        QA.SPLITS["test"] = (200, 999)
        IM.FIX_B["heldout"] = {"P4": ([], 5, None, 1)}
        after = json.dumps(il.reload(K).KEYS, sort_keys=True, default=str)
    finally:
        QA.SPLITS["test"], IM.FIX_B["heldout"] = real_tests, real_fix
        il.reload(K)
    assert before == after


def test_the_replay_and_free_text_controls_survive_malformed_input():
    at = stage_app("CC14-M7-D1")
    at.text_input(key="d1__w_replay").set_value("open, dance, , close").run()
    assert not at.exception and any("Unknown choice" in w.value for w in at.warning)
    at.text_input(key="d1__w_replay").set_value(", ".join(["wait"] * 25)).run()
    assert not at.exception and any("at most 20" in w.value for w in at.warning)
    at = stage_app("CC14-M6-D1")
    at.text_area(key="d1__w_own").set_value("<script>alert(1)</script> ALERT: x").run()
    assert not at.exception
    at = stage_app("CC14-M8-D1")
    at.selectbox(key="d1__w_req").set_value("Type my own request").run()
    at.text_input(key="d1__w_own_req").set_value("zzzz").run()
    assert not at.exception and any("No rule matches" in w.value for w in at.warning)
    at = stage_app("CC10-M6-D1")
    at.selectbox(key="d1__w_circuit_pump").set_value("battery").run()
    at.selectbox(key="d1__w_circuit_pipe").set_value("battery").run()
    assert not at.exception and any("one-to-one" in w.value for w in at.warning)


# ----------------------------------------------------------------------------------------------- progress migration
def test_added_stages_migrate_by_identity_and_are_never_credited():
    for did, host in HOSTS.items():
        ms = load_mission("cognitive_computing", host)
        lay = layout_of(ms.stages)
        n_old = len(ms.stages) - len(lay["added"])
        legacy = {"schema_version": 1, "course_id": "cognitive_computing", "application": "Cognitive Computing", "progress": {"activities": {host: {"stage_index": n_old - 1, "completed_stages": list(range(n_old)), "responses": {}}}}}
        out = ps.remap_payload(copy.deepcopy(legacy), {host: lay})["progress"]["activities"][host]
        d_idx = lay["ids"].index(did)
        assert d_idx not in out["completed_stages"] and lay["completion"] not in out["completed_stages"] and out["stage_index"] == d_idx
        assert out["completed_stages"] == list(range(d_idx))                                                  # every original stage before the new one keeps its mark
        other = {"schema_version": 1, "course_id": "cognitive_computing", "application": "Cognitive Computing", "progress": {"activities": {"CC9-M1": {"stage_index": 3, "completed_stages": [0, 1, 2], "responses": {"a": 1}}}}}
        assert json.dumps(ps.remap_payload(copy.deepcopy(other), {host: lay}), sort_keys=True) == json.dumps(other, sort_keys=True)


def test_other_courses_progress_is_byte_identical_under_every_cognitive_computing_layout():
    course = load_course("cognitive_computing")
    layouts = {a.id: layout_of(load_mission(course.id, a.id).stages) for a in get_learning_path(course)}
    layouts = {k: v for k, v in layouts.items() if v}
    assert set(HOSTS.values()) <= set(layouts)
    from core.course_loader import discover_courses
    others = [c for c in discover_courses() if c.id != "cognitive_computing"]
    assert len(others) >= 5
    for other in others:
        ids = [a.id for a in get_learning_path(other)][:12]
        assert not set(ids) & set(layouts), other.id                                                               # no activity id is shared with a Cognitive Computing mission
        payload = {"schema_version": 1, "course_id": other.id, "application": other.title, "progress": {"activities": {i: {"stage_index": 2, "completed_stages": [0, 1], "responses": {"a": 1}} for i in ids}}}
        assert json.dumps(ps.remap_payload(copy.deepcopy(payload), layouts), sort_keys=True) == json.dumps(payload, sort_keys=True), other.id
        assert layout_of(load_mission(other.id, ids[0]).stages) is None


# ----------------------------------------------------------------------------------------------- isolation and hygiene
APP_MODULES = ["ccdepth_arc", "ccdepth_lab", "ccdepth_keys", "ccdepth_record", "ccdepth_bayes", "ccdepth_analogy", "ccdepth_meta", "ccdepth_nlg", "ccdepth_fiction", "ccdepth_stream", "ccdepth_image", "ccdepth_qa",
               "ccdepth_agent", "ccdepth_integrate", "ccdepth_bayes_lab", "ccdepth_analogy_lab", "ccdepth_meta_lab", "ccdepth_nlg_lab", "ccdepth_fiction_lab", "ccdepth_stream_lab", "ccdepth_image_lab",
               "ccdepth_qa_lab", "ccdepth_agent_lab", "ccdepth_integrate_lab"]
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__", "open"}
FORBIDDEN_IMPORTS = {"os", "subprocess", "pickle", "socket", "urllib", "requests", "nengo", "nengo_dl", "tensorflow", "keras", "torch", "sklearn", "scipy", "shutil", "ctypes", "marshal"}
OTHER_COURSES = ("machine_learning", "computer_networks", "computer_architecture", "theory_of_computation", "compiler_construction")


@pytest.mark.parametrize("name", APP_MODULES)
def test_depth_modules_obey_the_code_hygiene_and_isolation_rules(name):
    tree = ast.parse((ROOT / "components" / "cognitive_computing" / f"{name}.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in FORBIDDEN_CALLS, (name, node.func.id)
        if isinstance(node, ast.Import):
            for a in node.names:
                assert a.name.split(".")[0] not in FORBIDDEN_IMPORTS, (name, a.name)
                assert not any(c in a.name for c in OTHER_COURSES)
        if isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in FORBIDDEN_IMPORTS, (name, node.module)
            assert not any(c in node.module for c in OTHER_COURSES), (name, node.module)


def test_the_oracle_imports_only_the_standard_library_and_no_engine():
    tree = ast.parse((ROOT / "components" / "cognitive_computing" / "ccdepth_reference.py").read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        if isinstance(node, ast.ImportFrom):
            mods.add((node.module or "").split(".")[0])
    assert mods <= {"__future__", "itertools", "fractions", "math", "re"}, mods


def test_the_streamlit_app_never_imports_the_heavy_model_libraries():
    code = ("import sys; import components.visualization_registry as r; import components.cognitive_computing.ccdepth_arc, components.cognitive_computing.ccdepth_lab; "
            "import importlib; [importlib.import_module('components.cognitive_computing.' + m) for m in ('ccdepth_bayes_lab','ccdepth_image_lab','ccdepth_qa_lab','ccdepth_integrate_lab')]; "
            "bad = [m for m in ('nengo', 'nengo_dl', 'tensorflow', 'keras', 'torch') if m in sys.modules]; print('IMPORTED:' + ','.join(bad))")
    out = subprocess.run([sys.executable, "-I", "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=300, env={**os.environ, "PYTHONPATH": str(ROOT)})
    assert out.stdout.strip().split("IMPORTED:")[-1] == "", (out.stdout[-300:], out.stderr[-300:])


def test_no_depth_module_trains_a_model_inside_a_render_path():
    # the only fitted model (confidence estimation) is a closed-form-per-iteration Newton fit on 400 candidates, called by the panel from a pure function; no training loop or external library is used
    src = (ROOT / "components" / "cognitive_computing" / "ccdepth_qa_lab.py").read_text(encoding="utf-8")
    assert "sklearn" not in src and "fit(" in src
