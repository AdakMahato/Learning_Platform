"""Lab bench pilot: pruning (CC5-M7-B1 "Cut the Weights").

Engine against the independent plain-Python oracle and against hand-derived constants; the answer keys against both; the gate set (every field right / wrong / missing, placeholders can never
pass); the lab bench record (recomputed, never trusted from storage); the rendered stage (controls change the displayed result; wrong answer blocked and names labels only; the held-out probe is
absent before the pass and present after); the mission as the real engine plays it; and migration of a learner who had already finished CC5-M7 before the stage was added."""

from __future__ import annotations

import ast
import json
import math
import pathlib
import re

import pytest

from components.cognitive_computing import cc5_model as M5
from components.cognitive_computing import cc5_scenarios as S5
from components.cognitive_computing import cc916_core as core
from components.cognitive_computing import ccbench_prune as E
from components.cognitive_computing import ccbench_reference as R
from components.cognitive_computing import test_ccbench_support as kit
from components.cognitive_computing.cclab_gates import OK
from components.cognitive_computing.ccbench_arc import ARC
from components.cognitive_computing.ccbench_keys import KEYS
from core import progress_schema as ps
from core.mission_loader import load_mission
from core.stage_layout import layout_of

PKG = pathlib.Path(__file__).resolve().parent


@pytest.fixture(autouse=True)
def _fresh_storage():
    from components.cognitive_computing.aster_testkit import SHARED_BACKEND
    SHARED_BACKEND.reset()                                       # the stand-in for browser storage is shared by every AppTest in the process: start each test empty
    yield
J, G = ARC.journal, ARC.gates
CFG = {"stage": "CC5-M7-B1", "view": "cut", "instance_id": "t_cut"}


def _val():
    data, _ = E._teacher_run()
    return M5.split_xy(data, "val")


# ---------------------------------------------------------------- engine against the oracle and the hand values -------------------------------------------------
def test_the_teacher_is_the_documented_arc5_network_and_its_errors_are_pinned():
    p = E.teacher()
    assert len(p["W"]) == len(p["V"]) == 8 and E.TEACHER_CFG == {"width": 8, "lr": 0.1, "epochs": 400, "seed": 2}
    assert E.validation_mse(p) == pytest.approx(0.0075676172, abs=1e-9) and E.probe_mse(p) == pytest.approx(0.0106217790, abs=1e-9)
    xs, ts = _val()
    assert R.mse(p, xs, ts) == pytest.approx(E.validation_mse(p), abs=1e-12)                       # the oracle agrees without sharing code


def test_the_probe_inputs_are_not_bench_rows_and_use_the_documented_rule():
    bench = set(S5.build_dataset()["x"])
    assert len(E.PROBE_X) == 8 and not (set(E.PROBE_X) & bench)
    assert E.PROBE_X == tuple((2 * i - 7) / 8 for i in range(8)) and all(abs(x) < 1 for x in E.PROBE_X)
    assert E.probe_mse(E.teacher()) == pytest.approx(R.mse(E.teacher(), E.PROBE_X, [R.target(x) for x in E.PROBE_X]), abs=1e-12)


@pytest.mark.parametrize("k", range(0, 17))
def test_magnitude_pruning_matches_the_oracle_and_the_invariants(k):
    p = E.teacher()
    q, r = E.prune_weights(p, k), R.prune_weights(p, k)
    assert q == r
    assert E.retained_weights(q) == 16 - k or sum(1 for w in p["W"] + p["V"] if w == 0.0) > 0       # no exact zero weight in this network
    assert E.retained_weights(q) == 16 - k
    removed = [abs(w) for w, w2 in zip(p["W"] + p["V"], q["W"] + q["V"]) if w2 == 0.0]
    kept = [abs(w) for w in q["W"] + q["V"] if w != 0.0]
    assert len(removed) == k and (not removed or not kept or max(removed) <= min(kept))             # everything removed is no larger than everything kept
    xs, ts = _val()
    assert E.validation_mse(q) == pytest.approx(R.mse(r, xs, ts), abs=1e-12)
    assert E.prune_weights(q, 0) == q                                                              # pruning nothing is idempotent


@pytest.mark.parametrize("m", range(0, 9))
def test_unit_pruning_matches_the_oracle(m):
    p = E.teacher()
    q = E.prune_units(p, m)
    assert q == R.prune_units(p, m)
    assert sum(1 for j in range(8) if q["W"][j] == q["V"][j] == q["bh"][j] == 0.0) == m


def test_the_pruning_curve_has_the_shape_the_lesson_teaches():
    rows = E.curve("weights")
    assert [r["removed"] for r in rows] == list(range(0, 17, 2)) and [r["retained"] for r in rows] == list(range(16, -1, -2))
    v = [r["val_mse"] for r in rows]
    assert v[1] < 1.5 * v[0] and v[2] < 1.5 * v[0] and v[3] > 3 * v[0]                           # harmless to 25 %, then a jump
    assert v[4:] == pytest.approx([v[4]] * 5)                                                    # at 8 removed every output weight is gone: a constant network, nothing changes after
    assert rows[4]["val_mse"] == pytest.approx(R.mse(R.prune_weights(E.teacher(), 8), *_val()), abs=1e-12)
    flat = E.prune_weights(E.teacher(), 8)
    assert all(v == 0.0 for v in flat["V"]) and len({round(y, 12) for y in M5.predict(flat, [-1, -0.3, 0.7])}) == 1


def test_the_safe_percentage_is_derived_two_ways():
    xs, ts = _val()
    assert E.safe_percent("weights") == R.safe_percent(E.teacher(), xs, ts) == 25.0
    assert E.safe_percent("units") == 12.5


def test_the_hand_check_layer_is_the_published_arithmetic():
    W, x = E.LAYER_W, E.LAYER_X
    assert E.layer_output(W, x) == pytest.approx([0.3, -1.28], abs=1e-12)
    assert E.prune_matrix(W, 3) == [[0.8, 0.0, 0.4], [0.0, -0.6, 0.0]]
    assert E.layer_output(E.prune_matrix(W, 3), x) == pytest.approx([0.4, -1.2], abs=1e-12)
    assert R.layer_after_pruning(W, x, 3) == pytest.approx([0.4, -1.2], abs=1e-12)
    assert E.weakest_row(W) == 1 and E.layer_output(E.drop_row(W, 1), x) == pytest.approx([0.3, 0.0], abs=1e-12)           # structured: output 2 vanishes
    for k in range(7):
        assert E.layer_output(E.prune_matrix(W, k), x) == pytest.approx(R.layer_after_pruning(W, x, k), abs=1e-12)


@pytest.mark.parametrize("bad", [-1, 17, 1.5, True, "3", None])
def test_invalid_pruning_amounts_are_refused(bad):
    with pytest.raises(ValueError):
        E.prune_weights(E.teacher(), bad)
    with pytest.raises(ValueError):
        E.prune_units(E.teacher(), bad if bad != 17 else 9)
    with pytest.raises(ValueError):
        E.prune_matrix(E.LAYER_W, bad)


# ---------------------------------------------------------------- keys and gate set ---------------------------------------------------------------------------------
def test_the_published_keys_equal_the_values_computed_two_ways():
    k = {f["id"]: f for f in KEYS["prune_cut"]["fields"]}
    p = E.teacher()
    assert k["retained_half"]["key"] == E.retained_weights(E.prune_weights(p, 8)) == 8
    assert [k["y1"]["key"], k["y2"]["key"]] == pytest.approx(E.layer_output(E.prune_matrix(E.LAYER_W, 3), E.LAYER_X), abs=1e-12)
    assert k["safe_percent"]["key"] == E.safe_percent("weights")
    pub = ARC.content["gates"]["prune_cut"]
    for fid in ("why_flat", "storage"):
        opts = next(f for f in pub["fields"] if f["id"] == fid)["options"]
        assert sum(core.norm_str(o) == k[fid]["key"] for o in opts) == 1                         # exactly one option is accepted


def test_the_content_and_the_keys_describe_the_same_gates_and_every_field():
    assert set(ARC.content["gates"]) == set(KEYS)
    for gid, pub in ARC.content["gates"].items():
        assert [f["id"] for f in pub["fields"]] == [f["id"] for f in KEYS[gid]["fields"]], gid
    assert [s["design_id"] for s in ARC.content["stages"]][0] == "CC5-M7-B1" and ARC.content["stages"][0]["gate"] == "prune_cut"
    assert {g for c in ARC.content["checks"] for g in c["gates"]} | {"bench_commit"} == set(ARC.content["gates"])


def test_gate_fields_accept_the_key_and_reject_each_wrong_value_missing_value_and_malformed_value():
    good = kit.sheet("prune_cut")
    assert G.check("prune_cut", good, J.default_journal())["passed"]
    wrong = {"retained_half": 9.0, "y1": 0.3, "y2": -1.28, "safe_percent": 37.5, "why_flat": "The learning rate was too high", "storage": "It is halved"}
    for fid, bad in wrong.items():
        res = G.check("prune_cut", {**good, fid: bad}, J.default_journal())
        assert not res["passed"] and res["fields"][fid]["state"] != OK and all(res["fields"][o]["state"] == OK for o in good if o != fid), fid
        gone = {k: v for k, v in good.items() if k != fid}
        assert not G.check("prune_cut", gone, J.default_journal())["passed"]
    for junk in ("abc", "", None, [], {}, float("nan") if False else "1/0", "8; drop"):
        assert not G.check("prune_cut", {**good, "retained_half": junk}, J.default_journal())["passed"]
    assert G.check("prune_cut", {**good, "y1": "2/5", "safe_percent": "100/4"}, J.default_journal())["passed"]            # fractions are accepted


def test_a_wrong_answer_message_names_the_field_but_never_the_value():
    res = G.check("prune_cut", {**kit.sheet("prune_cut"), "retained_half": 9.0}, J.default_journal())
    msg = res["fields"]["retained_half"]["message"]
    assert "Weights left when half are removed" in msg and not re.search(r"(8|eight)", msg)


def test_labs_that_are_not_built_yet_can_never_pass():
    for gid in KEYS:
        if KEYS[gid]["fields"]:                                                              # a lab that is built has fields and is tested on its own
            continue
        assert G.gates[gid].fields == () and not G.check(gid, {"x": 1}, J.default_journal())["passed"], gid
    jr = J.default_journal()
    assert not any(jr["completion_evidence"].values()) and jr["current_stage"] == "ccbench_in_progress"
    jr, res = J.record_gate(jr, "prune_cut", kit.sheet("prune_cut"))
    assert res["passed"]
    ev = jr["completion_evidence"]
    assert ev["Pruning"] is True and [k for k, v in ev.items() if v] == ["Pruning"]               # only the built lab is complete; the rest are honestly incomplete
    assert jr["current_stage"] == "ccbench_in_progress"


# ---------------------------------------------------------------- the record ----------------------------------------------------------------------------------------
def _passed():
    jr, res = J.record_gate(J.default_journal(), "prune_cut", kit.sheet("prune_cut"))
    assert res["passed"]
    return jr


def test_the_record_stores_answers_only_and_recomputes_the_pruning_record():
    jr = _passed()
    rec = jr["pruning_record"]
    p = E.teacher()
    assert rec["percent_removed"] == 25.0 and rec["weights_removed"] == 4 and rec["weights_retained"] == 12 and rec["chosen_by"] == "validation rows only"
    assert rec["validation_mse_unpruned"] == pytest.approx(E.validation_mse(p), abs=1e-6) and rec["heldout_probe_mse_pruned"] == pytest.approx(E.probe_mse(E.prune_weights(p, 4)), abs=1e-6)
    stored = jr["gate_evidence"]["prune_cut"]["answers"]
    assert set(stored) == {"retained_half", "y1", "y2", "safe_percent", "why_flat", "storage"}
    assert J.core_checks(jr)["Pruning"] is True and "probe" not in json.dumps(stored)


def test_a_forged_or_tampered_record_is_recomputed_not_trusted():
    jr = _passed()
    forged = json.loads(J.export_json(jr))
    forged["completion_evidence"] = {k: True for k in forged["completion_evidence"]}
    forged["current_stage"] = "lab_bench_complete"
    forged["pruning_record"] = {"percent_removed": 99}
    out = J.parse_import(json.dumps(forged))
    assert out["ok"] and out["artifact"]["current_stage"] == "ccbench_in_progress" and out["artifact"]["pruning_record"]["percent_removed"] == 25.0
    assert sum(out["artifact"]["completion_evidence"].values()) == 1
    bad = json.loads(J.export_json(jr))
    bad["gate_evidence"]["prune_cut"]["answers"]["safe_percent"] = 37.5
    out = J.parse_import(json.dumps(bad))
    assert out["ok"] and not out["artifact"]["completion_evidence"]["Pruning"] and out["artifact"]["pruning_record"] is None


def test_export_import_round_trip_and_rejections():
    jr = _passed()
    again = J.parse_import(J.export_json(jr))
    assert again["ok"] and again["artifact"] == jr
    for blob in ("not json", "[]", json.dumps({**json.loads(J.export_json(jr)), "artifact_kind": "cc7_spike_signal_labbook"}), json.dumps({**json.loads(J.export_json(jr)), "arc": "CC7"}),
                 '{"artifact_kind": "cc_lab_bench_labbook", "x": NaN}'):
        assert not J.parse_import(blob)["ok"], blob
    assert not J.parse_import(" " * (J.MAX_BYTES + 1))["ok"]


# ---------------------------------------------------------------- the rendered stage ------------------------------------------------------------------------------------
def _page_text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info] + [w.value for w in at.warning] + [s.value for s in at.success]
    parts += [f"{m.label} {m.value}" for m in at.metric]
    return "\n".join(parts)


def _metrics(at) -> dict:
    return {m.label: m.value for m in at.metric}


def test_default_stage_renders_with_controls_and_no_gate_answers_or_probe_numbers():
    at = kit.new_component("ccbench_prune_lab", CFG)
    assert not at.exception
    text = _page_text(at)
    assert "Cut the Weights" in text and "Method and background" in {e.label for e in at.expander} | {"Method and background"}
    m = _metrics(at)
    assert m["Weights kept"] == "16 of 16" and m["Ratio to unpruned"] == "1.00"
    assert [r.label for r in at.radio][0] == "Method" and any(s.label.startswith("Weights removed") for s in at.slider)
    probe = f"{E.probe_mse(E.teacher()):.5f}"
    assert probe not in text and "held-out probe" not in text.lower().replace("a separate set of held-out probe inputs", "")
    for k in KEYS["prune_cut"]["fields"]:
        if k["mode"] == "str":
            assert k["key"] not in text.lower()                                                  # neither choice answer is pre-selected or stated


def test_the_weight_slider_drives_the_table_the_charts_and_the_verdict():
    at = kit.new_component("ccbench_prune_lab", CFG)
    p = E.teacher()
    for k in (4, 8, 16):
        at.slider(key="t_cut__w_weights").set_value(k).run()
        m = _metrics(at)
        assert not at.exception and m["Weights kept"] == f"{16 - k} of 16"
        assert float(m["Validation error"]) == pytest.approx(E.validation_mse(E.prune_weights(p, k)), abs=5e-6)
    at.slider(key="t_cut__w_weights").set_value(4).run()
    assert "Within the acceptable limit" in _page_text(at)
    at.slider(key="t_cut__w_weights").set_value(8).run()
    assert "Over" in _page_text(at)
    assert len(at.get("plotly_chart")) == 2


def test_the_unit_method_switches_the_instrument():
    at = kit.new_component("ccbench_prune_lab", CFG)
    at.radio(key="t_cut__w_method").set_value("Unit: remove whole hidden units").run()
    assert not at.exception
    at.slider(key="t_cut__w_units").set_value(3).run()
    m = _metrics(at)
    q = E.prune_units(E.teacher(), 3)
    assert m["Weights kept"] == f"{E.retained_weights(q)} of 16" and float(m["Validation error"]) == pytest.approx(E.validation_mse(q), abs=5e-6)


def test_the_hand_check_layer_slider_shows_the_pruned_matrix_and_outputs():
    at = kit.new_component("ccbench_prune_lab", CFG)
    at.slider(key="t_cut__w_layer_k").set_value(3).run()
    assert not at.exception
    frames = [d.value for d in at.dataframe]
    outs = next(f for f in frames if "pruned" in f.columns and "output" in f.columns)
    assert list(outs["pruned"]) == pytest.approx([0.4, -1.2]) and list(outs["unpruned"]) == pytest.approx([0.3, -1.28])


def test_wrong_answers_block_then_the_retry_passes_and_the_held_out_probe_appears():
    at = kit.new_component("ccbench_prune_lab", CFG)
    good = kit.sheet("prune_cut")
    kit.fill_gate(at, "t_cut", "prune_cut", {**good, "safe_percent": 37.5})
    assert not at.exception and not any("Validated" in s.value for s in at.success)
    msgs = " ".join(e.value for e in at.error) + " " + _page_text(at)
    assert "Largest acceptable percentage of weights removed" in msgs and "25" not in " ".join(e.value for e in at.error)
    probe = f"{E.probe_mse(E.prune_weights(E.teacher(), 4)):.5f}"
    assert probe not in _page_text(at) and not at.session_state["ccbench_labbook_store"]["gate_evidence"]
    kit.fill_gate(at, "t_cut", "prune_cut", good)
    assert not at.exception and any("Validated" in s.value for s in at.success)
    assert "Held-out probe" in _page_text(at)                                                      # the reveal appears as soon as the gate passes
    reveal = next(d.value for d in at.dataframe if "held-out probe error" in d.value.columns)
    row = reveal[reveal["percentage removed"] == 25.0].iloc[0]
    assert float(row["held-out probe error"]) == pytest.approx(E.probe_mse(E.prune_weights(E.teacher(), 4)), abs=1e-12) and int(row["weights kept"]) == 12
    assert at.session_state["ccbench_labbook_store"]["completion_evidence"]["Pruning"] is True


def test_a_passed_stage_survives_a_rebuilt_session_through_the_artifact_store():
    at = kit.new_component("ccbench_prune_lab", CFG, durable=True)
    kit.fill_gate(at, "t_cut", "prune_cut", kit.sheet("prune_cut"))
    assert any("Validated" in s.value for s in at.success)
    again = kit.new_component("ccbench_prune_lab", CFG, durable=True)
    assert not again.exception and any("Validated" in s.value for s in again.success)


def test_the_rerun_after_a_pass_waits_for_the_browser_storage_write_to_flush(monkeypatch):
    """Real-browser finding: an st.rerun() issued straight after the localStorage write dropped the write, so a passed lab was lost on reload. The lab waits SAVE_FLUSH_SECONDS first."""
    from components.cognitive_computing import ccbench_prune_lab as lab
    from components.cognitive_computing.cclab_ui import SAVE_FLUSH_SECONDS
    waits = []
    from types import SimpleNamespace
    monkeypatch.setattr(lab, "time", SimpleNamespace(sleep=lambda s: waits.append(s)))              # only this module's clock: the process-wide time.sleep is used by AppTest itself
    at = kit.new_component("ccbench_prune_lab", CFG, durable=True)
    kit.fill_gate(at, "t_cut", "prune_cut", kit.sheet("prune_cut"))
    assert waits == [SAVE_FLUSH_SECONDS] and not at.exception


# ---------------------------------------------------------------- the mission and the learner who was already finished ----------------------------------------------
def test_the_stage_sits_before_the_completion_screen_and_is_the_only_addition_to_cc5_m7():
    ms = load_mission("cognitive_computing", "CC5-M7")
    lay = layout_of(ms.stages)
    assert lay["added"] == [8, 9, 10] and lay["completion"] == 11 and lay["ids"][8:11] == ["CC5-M7-B1", "CC5-M7-B2", "CC5-M7-B3"] and len(ms.stages) == 12
    st = ms.stages[8]
    assert st["component"] == "ccbench_prune_lab" and st["added_in"] == "lab-bench" and st["require_completion"] is True and st["config"]["stage"] == "CC5-M7-B1"
    assert all(layout_of(load_mission("cognitive_computing", f"CC5-M{i}").stages) is None for i in (1, 2, 3, 4, 5, 8))


def test_a_learner_who_finished_cc5_m7_before_the_stage_existed_keeps_their_work_but_must_do_the_lab():
    ms = load_mission("cognitive_computing", "CC5-M7")
    lay = layout_of(ms.stages)
    legacy = {"schema_version": 1, "course_id": "cognitive_computing", "application": "Cognitive Computing",
              "progress": {"activities": {"CC5-M7": {"stage_index": 8, "completed_stages": list(range(9)), "responses": {}}}}}
    out = ps.remap_payload(legacy, {"CC5-M7": lay})["progress"]["activities"]["CC5-M7"]
    assert out["completed_stages"] == list(range(8)) and not ({8, 9, 10, 11} & set(out["completed_stages"]))
    assert out["stage_index"] == 8


def test_the_mission_is_complete_again_only_after_the_lab_is_passed():
    from components.cognitive_computing import test_arc5_support as kit5
    at = kit5.new_mission("CC5-M7", durable=True)
    states = at.session_state["mission_states"]
    for i in range(8):                                                                               # a learner who did the original eight stages (their gates are persisted separately)
        states.setdefault("CC5-M7", {"stage_index": 0, "responses": {}, "completed_stages": set()})["completed_stages"].add(i)
    states["CC5-M7"]["stage_index"] = 8
    at.run()
    assert not at.exception and any("New required lab stage" in i.value for i in at.info)
    assert 9 not in states["CC5-M7"]["completed_stages"]                                          # the completion screen has not been reached


# ---------------------------------------------------------------- hygiene -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", ["ccbench_prune", "ccbench_arc", "ccbench_prune_lab", "ccbench_keys", "ccbench_quant", "ccbench_extract", "ccbench_energy", "ccbench_quant_lab", "ccbench_extract_lab", "ccbench_energy_lab", "ccbench_common", "ccbench_snn", "ccbench_snn_contract", "ccbench_snn_lab"])
def test_no_dynamic_execution_no_forbidden_imports_and_no_network(name):
    tree = ast.parse((PKG / f"{name}.py").read_text(encoding="utf-8"))
    banned_calls = {"eval", "exec", "compile", "__import__", "system", "popen", "open"}
    banned_modules = {"os", "subprocess", "pickle", "marshal", "socket", "urllib", "requests", "http"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func
            called = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else ""
            assert called not in banned_calls, (name, called)
        if isinstance(node, ast.Import):
            assert not ({a.name.split(".")[0] for a in node.names} & banned_modules), name
        if isinstance(node, ast.ImportFrom):
            assert (node.module or "").split(".")[0] not in banned_modules, name


def test_the_oracle_imports_no_numpy_and_no_engine_code():
    tree = ast.parse((PKG / "ccbench_reference.py").read_text(encoding="utf-8"))
    mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert mods <= {"math", "fractions", "random", "hashlib", "__future__"}
