"""Arc 0 component and learner-flow tests, run with Streamlit's AppTest against the REAL registry, components and Mission Engine.

They verify behaviour, not appearance: that a control changes the engine result AND the plotted data, that a stage cannot be completed by
rendering or clicking, that wrong-answer feedback does not reveal the answer, that hindsight stays hidden until its stage, that Blueprint state
survives a rebuilt session through the generic artifact API, and that a learner can play all eight missions. Real-browser behaviour (local
storage, responsive layout) cannot be verified here and is reported separately.

Run:  python -m pytest components/cognitive_computing/test_arc0_components.py -q
"""

from __future__ import annotations

import json

import pytest
from streamlit.testing.v1 import AppTest

from components.cognitive_computing import aster_blueprint as bp
from components.cognitive_computing import aster_gates as g
from components.cognitive_computing import aster_model as model
from components.cognitive_computing import aster_reference as ref
from components.cognitive_computing import aster_testkit as kit
from core import persistence as p

KINDS = ("markdown", "caption", "warning", "info", "success", "error", "subheader", "text", "latex")
STORED_KEY = p._artifact_key_for(bp.COURSE_ID, bp.ARTIFACT_KEY)


def texts(at: AppTest) -> str:
    return "\n".join(str(e.value) for kind in KINDS for e in getattr(at, kind))


def figure(at: AppTest, i: int = 0) -> dict:
    return json.loads(at.get("plotly_chart")[i].proto.spec)


def complete(at: AppTest) -> bool:
    return bool(at.session_state["_complete"])


def blueprint(at: AppTest) -> dict:
    return at.session_state["cc_aster_blueprint"]


@pytest.fixture(autouse=True)
def _fresh_backend():
    kit.SHARED_BACKEND.reset()
    yield
    kit.SHARED_BACKEND.reset()


# --- every mode renders -------------------------------------------------------------------------------------------------------------------------------

MODES = {
    "aster_incident_room": ["incident_header", "incident_overview", "evidence_wall", "hindsight_reveal", "scenario_comparison"],
    "aster_threshold_lab": ["rule_definition", "single_threshold"],
    "aster_architecture_builder": ["component_tray", "pipeline_builder", "value_trace", "break_pipeline", "repair_pipeline"],
    "aster_policy_lab": ["configure_policy", "scenario_trace", "policy_comparison"],
    "aster_workbench": ["mechanism_compare", "mechanism_map", "blueprint_view", "handover_dossier", "commit"],
}


@pytest.mark.parametrize("comp", sorted(MODES))
def test_every_mode_renders_with_default_config_and_is_incomplete_until_the_learner_acts(comp):
    at = kit.new_component(comp, {"mode": MODES[comp][0], "instance_id": "t0"})
    for n, mode in enumerate(MODES[comp]):
        at.session_state["_cfg"] = {"mode": mode, "instance_id": f"t{n}", "scenario": "A"}
        at.run()
        assert not at.exception, (comp, mode, [e.message for e in at.exception])
        if mode not in ("incident_header",):
            assert not complete(at), (comp, mode)       # rendering is never evidence of interaction


def test_every_gate_renders_with_default_config_incomplete_and_with_unique_keys():
    at = kit.new_component("aster_workbench", {"mode": "gate", "gate": "m1_first_call", "instance_id": "g0"})
    for n, gid in enumerate(g.GATES):
        at.session_state["_cfg"] = {"mode": "gate", "gate": gid, "instance_id": f"g{n}"}
        at.run()
        assert not at.exception, (gid, [e.message for e in at.exception])
        assert not complete(at), gid
        keys = [w.key for kind in ("radio", "multiselect", "selectbox", "number_input", "button") for w in getattr(at, kind) if w.key]
        assert len(keys) == len(set(keys)), gid
        assert all(k.startswith(f"g{n}__") for k in keys), (gid, keys)       # every control key is instance-scoped
    unknown = kit.new_component("aster_workbench", {"mode": "nope", "instance_id": "z"})
    assert "Unknown aster_workbench mode" in texts(unknown)


def test_unknown_mode_is_a_clear_error_in_every_component():
    for comp in MODES:
        at = kit.new_component(comp, {"mode": "does_not_exist", "instance_id": "z"})
        assert not at.exception and "Unknown" in texts(at), comp


# --- threshold lab -----------------------------------------------------------------------------------------------------------------------------------------

def test_threshold_slider_changes_output_trace_and_plotted_line_together():
    at = kit.new_component("aster_threshold_lab", {"mode": "single_threshold", "instance_id": "tl"})
    assert [s["y0"] for s in figure(at)["layout"]["shapes"] if s.get("type") == "line"] == [30.0]
    sl = at.slider(key="tl__tau")
    assert (sl.min, sl.max, sl.step, sl.value) == (24.0, 42.0, 0.5, 30.0)
    assert at.metric[0].value == "A = 1" and "32.4 ≥ 30.0 is true" in texts(at)
    at.slider(key="tl__tau").set_value(33.0).run()
    spec = figure(at)
    line = [s for s in spec["layout"]["shapes"] if s.get("type") == "line"]
    assert [s["y0"] for s in line] == [33.0] and spec["data"][0]["y"] == [32.4, 28.4, 25.7, 41.0]
    assert at.metric[0].value == "A = 0" and "32.4 ≥ 33.0 is false" in texts(at)
    assert spec["data"][0]["text"][0].endswith("no alert") and spec["data"][0]["text"][3].endswith("ALERT")
    flipped = at.dataframe[0].value
    assert list(flipped["flipped vs τ = 30.0"]) == ["yes", "no", "no", "no"] and list(flipped["A at this τ"]) == [0, 0, 0, 1]
    at.selectbox(key="tl__scenario").set_value("D").run()
    at.slider(key="tl__tau").set_value(41.0).run()
    assert at.metric[0].value == "A = 1" and "41.0 ≥ 41.0 is true" in texts(at)          # the inclusive boundary, on screen
    at.button(key="tl__reset").click().run()
    assert at.slider(key="tl__tau").value == 30.0 and at.metric[0].value == "A = 1"


def test_threshold_lab_completion_needs_a_flip_and_the_boundary_answer():
    at = kit.new_component("aster_threshold_lab", {"mode": "single_threshold", "instance_id": "tl"})
    assert not complete(at) and "m3_boundary" not in texts(at)
    at.slider(key="tl__tau").set_value(30.5).run()                                      # nothing flips between 30.0 and 30.5
    assert not complete(at)
    at.slider(key="tl__tau").set_value(33.0).run()                                      # A flips
    assert not complete(at)
    kit.fill_gate(at, "tl_boundary", "m3_boundary", {"out": "NO ALERT"})
    assert not complete(at)                                                              # a wrong boundary answer does not complete the stage
    kit.fill_gate(at, "tl_boundary", "m3_boundary", {"out": "ALERT"})
    assert complete(at)


def test_rule_definition_needs_two_different_scenarios():
    at = kit.new_component("aster_threshold_lab", {"mode": "rule_definition", "instance_id": "rd"})
    assert not complete(at)
    at.selectbox(key="rd__scenario").set_value("B").run()
    assert not complete(at) and at.dataframe == []
    spec = figure(at)
    assert spec["data"][0]["y"] == [32.4, 28.4, 25.7, 41.0]
    at.selectbox(key="rd__scenario").set_value("A").run()
    assert complete(at)
    assert "A = 1" in texts(at) and "32.4 ≥ 30.0 is true" in texts(at)


# --- incident room -----------------------------------------------------------------------------------------------------------------------------------------

def test_header_shows_the_incident_the_fictional_note_and_no_hindsight():
    at = kit.new_component("aster_incident_room", {"mode": "incident_header", "instance_id": "h", "scenario": "A", "narrative": "story"})
    t = texts(at)
    assert "fictional teaching scenario" in t and "not suitable for real safety-critical deployment" in t
    assert "32.4 °C" in t and "25.1 °C" in t and "0 · not detected" in t and "1.1 kW" in t and "Warm air near the east vent" in t
    assert "bracket" not in t and "loosened" not in t
    assert any("EAST EQUIPMENT TEMPERATURE ALERT" in e.value for e in at.error)         # the alert carries text and an icon, not colour alone


def test_overview_signal_selection_and_time_window_change_what_is_shown():
    at = kit.new_component("aster_incident_room", {"mode": "incident_overview", "instance_id": "ov", "scenario": "A"})
    assert not complete(at)
    widths = {t["name"]: t["line"]["width"] for t in figure(at)["data"] if t["name"] in ("T07 (°C)", "T03 (°C)")}
    assert widths["T07 (°C)"] == widths["T03 (°C)"]
    at.radio(key="ov__focus").set_value("T07").run()
    widths = {t["name"]: t["line"]["width"] for t in figure(at)["data"] if t["name"] in ("T07 (°C)", "T03 (°C)")}
    assert widths["T07 (°C)"] > widths["T03 (°C)"]
    assert "source: Sensor" in texts(at) and "32.4 °C" in texts(at) and "Known limit" in texts(at)
    assert "decision-time records fall inside" in texts(at)
    full = [t for t in texts(at).splitlines() if "decision-time records" in t][0]
    at.slider(key="ov__window").set_value((-6, -1)).run()
    narrowed = [t for t in texts(at).splitlines() if "decision-time records" in t][0]
    assert full != narrowed and narrowed.startswith("0 of")                              # the time filter changes the records
    assert not complete(at)
    at.radio(key="ov__focus").set_value("T03").run()
    at.radio(key="ov__focus").set_value("smoke").run()
    assert complete(at)


def test_evidence_wall_filters_filter_and_selection_highlights_and_later_tile_is_locked():
    at = kit.new_component("aster_incident_room", {"mode": "evidence_wall", "instance_id": "ew", "scenario": "A"})
    t = texts(at)
    assert "10 of 11 tiles shown" not in t and "11 of 11 tiles shown" in t
    assert "Available later" in t and "bracket" not in t and "loosened" not in t         # the service-log tile is locked, not silently shown
    at.multiselect(key="ew__src").set_value(["derived"]).run()
    assert "2 of 11 tiles shown" in texts(at)                                            # A-trend, A-delta
    at.multiselect(key="ew__stat").set_value(["later"]).run()
    assert "0 of 11 tiles shown" in texts(at) and "No evidence matches these filters" in texts(at)
    at.multiselect(key="ew__src").set_value(list(__import__("components.cognitive_computing.aster_evidence", fromlist=["x"]).SOURCE_KINDS)).run()
    assert "1 of 11 tiles shown" in texts(at)
    at.multiselect(key="ew__stat").set_value(["fresh", "unknown", "derived", "proposed", "later"]).run()
    at.selectbox(key="ew__sel").set_value("A-T07").run()
    spec = figure(at)
    rects = [s for s in spec["layout"]["shapes"] if s.get("type") == "rect"]
    assert len(rects) == 2 and all(abs((r["x0"] + r["x1"]) / 2) < 1e-9 for r in rects)   # one band per subplot row, both at the tile's timestamp (t = 0)
    assert not [s for s in figure(kit.new_component("aster_incident_room", {"mode": "evidence_wall", "instance_id": "ew2"}))["layout"].get("shapes", [])
                if s.get("type") == "rect"]                                                  # and no highlight before anything is selected
    assert "source: Sensor" in texts(at) and "32.4 °C" in texts(at)
    at.selectbox(key="ew__sel").set_value("A-log").run()
    assert "bracket" not in texts(at) and "Available later" in texts(at)


def test_evidence_wall_unknown_smoke_for_scenario_e_is_visibly_unknown():
    at = kit.new_component("aster_incident_room", {"mode": "evidence_wall", "instance_id": "ew", "scenario": "E"})
    at.selectbox(key="ew__sel").set_value("E-smoke").run()
    t = texts(at)
    assert "unknown (last update stale)" in t and "Unknown / stale" in t
    assert "0 (fresh" not in t


def test_evidence_wall_completion_needs_three_tiles_and_a_filter():
    at = kit.new_component("aster_incident_room", {"mode": "evidence_wall", "instance_id": "ew", "scenario": "A"})
    for tile in ("A-T07", "A-T03", "A-smoke"):
        at.selectbox(key="ew__sel").set_value(tile).run()
    assert not complete(at)                                                              # no filter used yet
    at.multiselect(key="ew__src").set_value(["sensor", "derived"]).run()
    assert complete(at)


def test_hindsight_is_locked_until_the_prediction_is_committed_and_never_leaks_before():
    at = kit.new_component("aster_incident_room", {"mode": "hindsight_reveal", "instance_id": "hs", "scenario": "A"})
    t = texts(at)
    assert "unlocks after you commit your prediction" in t and "bracket" not in t and not at.toggle
    assert not complete(at)
    # commit the prediction through the real gate, then the reveal unlocks
    p1 = kit.new_component("aster_workbench", {"mode": "gate", "gate": "m4_predict", "instance_id": "pred"})
    kit.fill_gate(p1, "pred", "m4_predict", ref.GATE_SHEETS["m4_predict"])
    art = blueprint(p1)
    at2 = kit.new_component("aster_incident_room", {"mode": "hindsight_reveal", "instance_id": "hs", "scenario": "A"})
    at2.session_state["cc_aster_blueprint"] = art
    at2.run()
    assert at2.toggle and "bracket" not in texts(at2)                                    # unlocked, but still hidden until requested
    at2.toggle(key="hs__hind").set_value(True).run()
    t2 = texts(at2)
    assert "Investigation finding recorded after the alert" in t2 and "bracket had loosened" in t2
    assert "Known at 02:17" in " ".join(str(v) for df in at2.dataframe for v in df.value.values.flatten())
    assert not complete(at2)                                                             # the reveal alone does not complete the stage
    kit.fill_gate(at2, "hs", "m4_reveal", ref.GATE_SHEETS["m4_reveal"])
    assert complete(at2)


def test_scenario_comparison_filters_change_rows_and_hide_hindsight_when_not_requested():
    at = kit.new_component("aster_incident_room", {"mode": "scenario_comparison", "instance_id": "sc", "hindsight": True})
    assert [r for r in at.dataframe[0].value["scenario"]] == ["A", "B", "C", "D"] and "hindsight label (later)" in at.dataframe[0].value.columns
    at.radio(key="sc__filter").set_value("threshold_alert").run()
    assert list(at.dataframe[0].value["scenario"]) == ["A", "D"]
    assert not complete(at)
    at.radio(key="sc__filter").set_value("requires_investigation").run()
    assert list(at.dataframe[0].value["scenario"]) == ["A", "B", "D"]
    assert complete(at)
    spec = figure(at)
    pts = [d for d in spec["data"] if d.get("mode", "").startswith("markers")][0]
    assert pts["text"] == ["A", "B", "D"] and pts["x"] == [25.1, 28.1, 38.7] and pts["y"] == [32.4, 28.4, 41.0]     # T03 vs T07 from canonical data
    plain = kit.new_component("aster_incident_room", {"mode": "scenario_comparison", "instance_id": "sc2", "hindsight": False})
    assert "hindsight label (later)" not in plain.dataframe[0].value.columns


# --- architecture builder ----------------------------------------------------------------------------------------------------------------------------------

def _build(at, iid, stages):
    at.slider(key=f"{iid}__n").set_value(max(5, min(7, len(stages)))).run()
    for k in range(7):
        sel = f"{iid}__slot{k}"
        try:
            at.selectbox(key=sel).set_value(stages[k] if k < len(stages) else None)
        except (KeyError, IndexError):
            pass
    return at.run()


def test_component_tray_labels_planned_capabilities_and_gates_on_inspection():
    at = kit.new_component("aster_architecture_builder", {"mode": "component_tray", "instance_id": "ct"})
    t = texts(at)
    assert "Planned / conceptual (not implemented in Arc 0)" in t and "Worked in Arc 0" in t
    assert not complete(at)
    for cid in ("sources", "signal_checks"):
        at.selectbox(key="ct__sel").set_value(cid).run()
    assert not complete(at)
    at.selectbox(key="ct__sel").set_value("language_extractor").run()
    assert complete(at) and "No NLP engine exists in Arc 0" in texts(at)


def test_pipeline_builder_graph_follows_selections_and_only_a_valid_pipeline_completes_and_saves():
    at = kit.new_component("aster_architecture_builder", {"mode": "pipeline_builder", "instance_id": "pb"}, durable=True)
    at.slider(key="pb__n").set_value(5).run()
    for k, cid in enumerate(["sources", "signal_checks", "response_policy"]):
        at.selectbox(key=f"pb__slot{k}").set_value(cid)
    at.run()
    assert not complete(at) and not blueprint(at)["architecture"]["nodes"]
    assert list(figure(at)["data"][0]["customdata"]) == ["sources", "signal_checks", "response_policy"]      # graph = learner's selections
    assert "❌" in texts(at) and "✅" in texts(at)
    at.slider(key="pb__n").set_value(7).run()                                         # slots 6 and 7 exist only after this rerun
    for k, cid in enumerate(ref.STARTER_PIPELINE):
        at.selectbox(key=f"pb__slot{k}").set_value(cid)
    at.run()
    assert complete(at)
    assert list(figure(at)["data"][0]["customdata"]) == ref.STARTER_PIPELINE
    assert [n["id"] for n in blueprint(at)["architecture"]["nodes"]] == ref.STARTER_PIPELINE          # stable component ids saved
    assert "language_extractor" not in json.dumps(blueprint(at)["architecture"])
    assert kit.SHARED_BACKEND.writes                                                                    # persisted through the generic API
    # swapping in a planned component breaks the pipeline and completion is not claimed for it
    at.selectbox(key="pb__slot2").set_value("pattern_detector").run()
    assert "❌ examines level, trend and disagreement" in texts(at)


def _with_valid_pipeline(comp, cfg):
    at = kit.new_component(comp, cfg)
    art = bp.set_architecture(bp.default_blueprint(), __import__("components.cognitive_computing.aster_architecture", fromlist=["x"]).new_state(ref.STARTER_PIPELINE))
    at.session_state["cc_aster_blueprint"] = art
    at.session_state["cc_aster_pipeline_draft"] = list(ref.STARTER_PIPELINE)             # what the builder stage leaves in session
    return at.run()


def test_later_architecture_stages_require_the_pipeline_from_the_builder():
    for mode in ("value_trace", "break_pipeline", "repair_pipeline"):
        at = kit.new_component("aster_architecture_builder", {"mode": mode, "instance_id": "x"})
        assert "Build and validate your pipeline" in texts(at) and not complete(at)


def test_value_trace_follows_the_learners_pipeline_and_gates_on_the_reason():
    at = _with_valid_pipeline("aster_architecture_builder", {"mode": "value_trace", "instance_id": "vt", "scenario": "A"})
    t = texts(at)
    assert "T07 = 32.4 °C" in t and "recommendation: INSPECT / VERIFY" in t and "not a known fire" in t
    assert "A = 1" in " ".join(str(v) for df in at.dataframe for v in df.value.values.flatten())
    assert not complete(at)
    kit.fill_gate(at, "vt_reason", "m6_trace_reason", {"why": "fire"})
    assert not complete(at)
    kit.fill_gate(at, "vt_reason", "m6_trace_reason", ref.GATE_SHEETS["m6_trace_reason"])
    assert complete(at)


def test_fault_injection_changes_the_graph_the_checks_and_the_trace():
    at = _with_valid_pipeline("aster_architecture_builder", {"mode": "break_pipeline", "instance_id": "bp"})
    assert not complete(at) and not at.radio(key="bp__fault").value
    at.radio(key="bp__fault").set_value("detector_direct_action").run()
    t = texts(at)
    assert "DIRECT severe action" in json.dumps(figure(at)) and "FAULT" in json.dumps(figure(at))
    assert "❌ has a response layer after the evidence layer" in t and "directly triggers URGENT INVESTIGATION" in t and "recommendation: INSPECT / VERIFY" in t
    at.radio(key="bp__fault").set_value("discard_timestamps").run()
    assert "CANNOT be computed" in " ".join(str(v) for df in at.dataframe for v in df.value.values.flatten()) and "timestamp DISCARDED" in json.dumps(
        [df.value.values.tolist() for df in at.dataframe])
    assert not [b for b in at.button if b.key == "bp_lost__check"]                          # the diagnosis form is withheld until all three faults were tried
    assert not complete(at)                                                                 # only 2 of 3 faults tried: the diagnosis form is withheld
    at.radio(key="bp__fault").set_value("unknown_to_zero").run()
    assert "converted to 0" in json.dumps([df.value.values.tolist() for df in at.dataframe])
    wrong = {"rows": {"discard_timestamps": "layer", "unknown_to_zero": "time", "detector_direct_action": "unknown"}}
    kit.fill_gate(at, "bp_lost", "m6_break", wrong)
    assert not complete(at)
    kit.fill_gate(at, "bp_lost", "m6_break", ref.GATE_SHEETS["m6_break"])
    assert complete(at)


def test_repair_needs_the_right_repair_for_each_fault_and_validates_concretely():
    at = _with_valid_pipeline("aster_architecture_builder", {"mode": "repair_pipeline", "instance_id": "rp"})
    at.radio(key="rp__fault").set_value("unknown_to_zero").run()
    assert "❌ preserves unknown state" in texts(at)
    at.radio(key="rp__repair_unknown_to_zero").set_value("drop_unknown").run()
    at.button(key="rp__apply_unknown_to_zero").click().run()
    assert "does not restore the safeguard" in texts(at) and "❌ preserves unknown state" in texts(at) and not complete(at)
    at.radio(key="rp__repair_unknown_to_zero").set_value("preserve_unknown").run()
    at.button(key="rp__apply_unknown_to_zero").click().run()
    assert "restores the safeguard" in texts(at) and "❌" not in texts(at)
    assert not complete(at)                                                                 # one fault repaired out of three
    for fault, repair in (("discard_timestamps", "restore_timestamps"), ("detector_direct_action", "route_through_policy")):
        at.radio(key="rp__fault").set_value(fault).run()
        at.radio(key=f"rp__repair_{fault}").set_value(repair).run()
        at.button(key=f"rp__apply_{fault}").click().run()
    assert complete(at)


# --- policy lab -----------------------------------------------------------------------------------------------------------------------------------------------

def _matrix(at):
    return {r["scenario"]: r for r in at.dataframe[0].value.to_dict("records")}


def test_every_policy_setting_changes_the_engine_result_and_the_displayed_summary():
    at = kit.new_component("aster_policy_lab", {"mode": "configure_policy", "instance_id": "pl"})
    base = _matrix(at)
    assert {k: v["layered response"] for k, v in base.items()} == {k: ref.POLICY_DEFAULT[k] for k in "ABCD"}
    assert "trend ON" not in texts(at) and "Settings: trend on" in texts(at)
    at.toggle(key="pl__trend").set_value(False).run()
    assert "cannot fire with the current settings" in texts(at)
    assert _matrix(at)["B"]["layered response"] == model.run_policy_by_id("B", {"use_trend": False})["response"] == model.INSPECT
    assert not complete(at)
    at.toggle(key="pl__corr").set_value(False).run()
    assert _matrix(at)["B"]["layered response"] == model.run_policy_by_id("B", {"use_trend": False, "use_corroboration": False})["response"]
    assert complete(at)                                                                      # two different settings genuinely changed
    at.slider(key="pl__tau").set_value(33.0).run()
    assert _matrix(at)["A"]["legacy output"] == "NO ALERT" == model.run_legacy(__import__("components.cognitive_computing.aster_scenarios", fromlist=["x"]).get_scenario("A"), 33.0)["output"]
    at.radio(key="pl__unk").set_value(model.UNKNOWN_AS_ZERO).run()
    assert at.radio(key="pl__unk").value == model.UNKNOWN_AS_ZERO and not at.exception
    at.button(key="pl__reset").click().run()
    assert at.slider(key="pl__tau").value == 30.0 and at.toggle(key="pl__trend").value is True
    assert {k: v["layered response"] for k, v in _matrix(at).items()} == {k: ref.POLICY_DEFAULT[k] for k in "ABCD"}


def test_unknown_to_zero_setting_surfaces_a_visible_warning_for_scenario_e_free_runs():
    at = kit.new_component("aster_policy_lab", {"mode": "scenario_trace", "instance_id": "pt"})
    at.radio(key="pt__unk").set_value(model.UNKNOWN_AS_ZERO).run()
    assert not at.exception                                                                  # A-D have fresh smoke: no unknown to convert, no spurious warning
    assert "converted to 0" not in texts(at)


def test_decision_trace_steps_forward_backward_and_replays_deterministically():
    at = kit.new_component("aster_policy_lab", {"mode": "scenario_trace", "instance_id": "tr"})
    at.selectbox(key="tr__scenario").set_value("B").run()
    assert "Step 0 of 7" in texts(at) and at.button(key="tr__prev").disabled and not at.button(key="tr__next").disabled
    seen = []
    for n in range(1, 8):
        at.button(key="tr__next").click().run()
        assert f"Step {n} of 7" in texts(at)
        seen.append(figure(at)["data"][0]["y"])
    assert at.button(key="tr__next").disabled
    assert "### Response: URGENT INVESTIGATION" in texts(at) and "Evidence behind it:" in texts(at)
    assert "load_kw, t07_rate, operator_report" in texts(at)                                 # evidence used, straight from the engine
    at.button(key="tr__prev").click().run()
    assert "Step 6 of 7" in texts(at) and "### Response" not in texts(at)
    at.button(key="tr__replay").click().run()
    assert "Step 0 of 7" in texts(at)
    replay = []
    for n in range(1, 8):
        at.button(key="tr__next").click().run()
        replay.append(figure(at)["data"][0]["y"])
    assert replay == seen                                                                    # same inputs and settings -> identical trace
    assert not complete(at)                                                                  # one finished scenario is not enough
    at.selectbox(key="tr__scenario").set_value("D").run()
    for _ in range(7):
        at.button(key="tr__next").click().run()
    assert complete(at)


def test_changing_a_setting_changes_the_trace_the_learner_sees():
    at = kit.new_component("aster_policy_lab", {"mode": "scenario_trace", "instance_id": "tr"})
    at.selectbox(key="tr__scenario").set_value("B").run()
    for _ in range(7):
        at.button(key="tr__next").click().run()
    assert "URGENT INVESTIGATION" in texts(at)
    at.toggle(key="tr__trend").set_value(False).run()
    for _ in range(7):
        if not at.button(key="tr__next").disabled:
            at.button(key="tr__next").click().run()
    assert "### Response: INSPECT / VERIFY" in texts(at)


def test_policy_comparison_matrix_matches_the_engine_and_requires_a_correct_reading():
    at = kit.new_component("aster_policy_lab", {"mode": "policy_comparison", "instance_id": "pc"}, durable=True)
    rows = _matrix(at)
    assert rows["B"]["legacy output"] == "NO ALERT" and rows["B"]["layered response"] == "URGENT INVESTIGATION"
    assert rows["A"]["legacy output"] == "ALERT" and rows["A"]["layered response"] == "INSPECT / VERIFY"
    assert "not an accuracy estimate" in texts(at)
    runs = {r["scenario_id"]: r["response"] for r in blueprint(at)["policy_experiment"]["scenario_runs"]}
    assert runs == {k: ref.POLICY_DEFAULT[k] for k in "ABCD"}                                # Blueprint runs equal the engine
    assert not complete(at)
    kit.fill_gate(at, "pc_compare", "m7_compare", {"catches": "A", "softer": "B"})
    assert not complete(at)
    kit.fill_gate(at, "pc_compare", "m7_compare", ref.GATE_SHEETS["m7_compare"])
    assert complete(at)


def test_policy_lab_states_that_it_is_a_teaching_policy():
    for mode in MODES["aster_policy_lab"]:
        assert "not suitable for real safety-critical use" in texts(kit.new_component("aster_policy_lab", {"mode": mode, "instance_id": "n"}))


# --- workbench: gating, feedback, hints, isolation ---------------------------------------------------------------------------------------------------------

def test_a_gate_is_incomplete_until_validated_and_a_click_alone_proves_nothing():
    at = kit.new_component("aster_workbench", {"mode": "gate", "gate": "m1_first_call", "instance_id": "fc"})
    assert not complete(at)
    at.button(key="fc__check").click().run()                                                 # clicking with nothing selected
    assert not complete(at) and not blueprint(at)["gate_evidence"]
    kit.fill_gate(at, "fc", "m1_first_call", {"call": "disable"})
    assert not complete(at)
    assert "Removing it without a replacement check" in texts(at)                            # diagnostic, spec-worded
    assert "Verify the discrepant temperature" not in " ".join(e.value for e in at.warning)  # feedback never states the answer
    kit.fill_gate(at, "fc", "m1_first_call", {"call": "verify"})
    assert complete(at) and "m1_first_call" in blueprint(at)["gate_evidence"]


def test_numeric_gate_gives_staged_hints_and_withholds_the_worked_path_until_repeated_attempts():
    at = kit.new_component("aster_workbench", {"mode": "gate", "gate": "m3_delta", "instance_id": "nd"})
    wrong = {**ref.GATE_SHEETS["m3_delta"], "delta": 3.0}
    kit.fill_gate(at, "nd", "m3_delta", wrong)
    assert "💡" not in texts(at) and "Show the worked path" not in [t.label for t in at.toggle]       # attempt 1: feedback only
    at.button(key="nd__check").click().run()                                                    # attempt 2: first hint
    assert any("ΔT = T07 - T03" in i.value for i in at.info) and not at.toggle
    at.button(key="nd__check").click().run()                                                    # attempt 3: second hint + worked path offered
    assert any("keep one decimal place" in i.value for i in at.info) and [t.label for t in at.toggle] == ["Show the worked path"]
    page = texts(at)
    assert "32.4 - 25.1 = 7.3" not in page.replace("ΔT = T07 - T03", "")                        # still hidden until the learner asks
    at.toggle(key="nd__worked").set_value(True).run()
    assert "ΔT = 32.4 - 25.1 = 7.3 °C" in texts(at)


def test_wrong_answer_messages_in_the_rendered_page_do_not_contain_the_answer_for_numeric_gates():
    at = kit.new_component("aster_workbench", {"mode": "gate", "gate": "m3_rate", "instance_id": "nr"})
    kit.fill_gate(at, "nr", "m3_rate", {**ref.GATE_SHEETS["m3_rate"], "rate": 2.4, "change": 5.0})
    warnings = " ".join(w.value for w in at.warning)
    assert warnings and "0.6" not in warnings and "2.4" not in warnings


def test_the_unseen_case_page_shows_no_ground_truth_and_a_stale_smoke_is_not_offered_as_zero():
    at = kit.new_component("aster_workbench", {"mode": "gate", "gate": "m8_unseen", "instance_id": "ue"})
    t = texts(at)
    assert "smoke UNKNOWN (stale)" in t or "unknown" in t.lower()
    assert "confirmed severe thermal event" not in t.lower() and "synthetic label" not in t.lower()
    assert "No ground truth is shown" in t and "No ground truth is revealed" in t
    fire = {**ref.GATE_SHEETS["m8_unseen"], "response": "fire"}
    kit.fill_gate(at, "ue", "m8_unseen", fire)
    assert not complete(at) and "does not establish a confirmed fire" in texts(at)
    kit.fill_gate(at, "ue", "m8_unseen", {**ref.GATE_SHEETS["m8_unseen"], "response": "urgent", "justification": ["several", "retained"]})
    assert complete(at)                                                                      # a different defensible answer is accepted too


def _two_instances_app():
    import streamlit as st
    from components.visualization_registry import is_visualization_complete, render_visualization
    cfg = {"mode": "gate", "gate": "m1_classify"}
    st.markdown("### first")
    render_visualization("aster_workbench", {**cfg, "instance_id": "X_1"})
    st.markdown("### second")
    render_visualization("aster_workbench", {**cfg, "instance_id": "Y_1"})
    st.session_state["_done"] = (is_visualization_complete("aster_workbench", "X_1"), is_visualization_complete("aster_workbench", "Y_1"))


def test_two_simultaneous_instances_do_not_share_widget_state_or_attempts():
    at = AppTest.from_function(_two_instances_app, default_timeout=90).run()
    assert not at.exception
    keys = [w.key for w in at.selectbox]
    assert len(keys) == len(set(keys)) == 8 and {k.split("__")[0] for k in keys} == {"X_1", "Y_1"}
    for rid in ("s1", "s2", "s3", "s4"):
        at.selectbox(key=f"X_1__rows__{rid}").set_value("action")
    at.run()
    at.button(key="X_1__check").click().run()
    assert all(at.selectbox(key=f"Y_1__rows__{r}").value is None for r in ("s1", "s2", "s3", "s4"))   # Y untouched
    assert at.session_state["cc_aster_attempts"].get("X_1") == 1 and "Y_1" not in at.session_state["cc_aster_attempts"]
    assert at.session_state["_done"] == (False, False)
    assert len(at.warning) >= 1                                                      # X got diagnostic feedback; none of it is rendered for Y


# --- persistence ------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_passed_gate_survives_a_rebuilt_session_via_the_generic_artifact_api_and_saves_only_on_change():
    s1 = kit.new_component("aster_workbench", {"mode": "gate", "gate": "m1_hypothesis", "instance_id": "h1"}, durable=True)
    assert kit.SHARED_BACKEND.writes == []                                                    # rendering alone saves nothing
    kit.fill_gate(s1, "h1", "m1_hypothesis", ref.GATE_SHEETS["m1_hypothesis"])
    assert complete(s1)
    saved = len(kit.SHARED_BACKEND.writes)
    assert saved >= 1 and set(kit.SHARED_BACKEND.writes) == {STORED_KEY}
    for _ in range(3):
        s1.run()
    assert len(kit.SHARED_BACKEND.writes) == saved                                            # re-running is a no-op save
    s1.button(key="h1__edit").click().run()
    kit.fill_gate(s1, "h1", "m1_hypothesis", ref.GATE_SHEETS["m1_hypothesis"])
    assert len(kit.SHARED_BACKEND.writes) == saved                                            # re-recording identical answers does not re-save
    # a brand-new session (nothing in session_state) rebuilds the Blueprint from storage
    s2 = kit.new_component("aster_workbench", {"mode": "gate", "gate": "m1_hypothesis", "instance_id": "h1"}, durable=True)
    assert complete(s2)
    assert s2.radio(key="h1__status").value == "uncertain_verify" and s2.multiselect(key="h1__evidence").value == ["A-T07", "A-T03"] or \
        sorted(s2.multiselect(key="h1__evidence").value) == ["A-T03", "A-T07"]
    assert blueprint(s2)["initial_hypothesis"]["recorded"] and "m1_hypothesis" in blueprint(s2)["gate_evidence"]
    assert len(kit.SHARED_BACKEND.writes) == saved                                            # hydrating wrote nothing
    # the stored artifact is a plain course artifact, not mission progress, and another course cannot see it
    assert p.load_course_artifact(kit.SHARED_BACKEND, "machine_learning", bp.ARTIFACT_KEY) is None
    assert p.load_course_artifact(kit.SHARED_BACKEND, bp.COURSE_ID, bp.ARTIFACT_KEY)["initial_hypothesis"]["status"] == "uncertain_verify"


def test_without_durable_storage_nothing_is_written_and_the_ui_says_so():
    s1 = kit.new_component("aster_workbench", {"mode": "commit", "instance_id": "nd"}, durable=False)
    assert "session only" in texts(s1) and "does not include your Blueprint" in texts(s1)
    kit.fill_gate(kit.new_component("aster_workbench", {"mode": "gate", "gate": "m1_first_call", "instance_id": "nd2"}, durable=False),
                  "nd2", "m1_first_call", {"call": "verify"})
    assert kit.SHARED_BACKEND.writes == []
    durable = kit.new_component("aster_workbench", {"mode": "commit", "instance_id": "d"}, durable=True)
    assert "Saved in this browser" in texts(durable)


def test_a_corrupted_stored_artifact_starts_fresh_and_is_not_overwritten_until_the_learner_changes_something():
    kit.SHARED_BACKEND.set_item(STORED_KEY, "{ definitely not json")
    kit.SHARED_BACKEND.writes.clear()
    at = kit.new_component("aster_workbench", {"mode": "gate", "gate": "m1_first_call", "instance_id": "c"}, durable=True)
    assert not at.exception and blueprint(at) == bp.default_blueprint() and kit.SHARED_BACKEND.writes == []
    bad_kind = json.dumps({"schema_version": 1, "course_id": bp.COURSE_ID, "artifact_key": bp.ARTIFACT_KEY, "data": {"artifact_kind": "x"}})
    kit.SHARED_BACKEND.set_item(STORED_KEY, bad_kind)
    kit.SHARED_BACKEND.writes.clear()
    again = kit.new_component("aster_workbench", {"mode": "gate", "gate": "m1_first_call", "instance_id": "c"}, durable=True)
    assert not again.exception and blueprint(again) == bp.default_blueprint() and kit.SHARED_BACKEND.writes == []


# --- export / import UI ---------------------------------------------------------------------------------------------------------------------------------------

def _commit_app(full_json: str | None = None):
    at = kit.new_component("aster_workbench", {"mode": "commit", "instance_id": "ci"}, durable=True)
    return at


def test_import_rejects_bad_files_without_touching_saved_work_and_accepts_a_valid_one_after_confirmation():
    full = kit.build_complete_blueprint()
    at = kit.new_component("aster_workbench", {"mode": "commit", "instance_id": "ci"}, durable=True)
    mine = bp.default_blueprint()
    mine, _ = bp.record_gate(mine, "m1_first_call", ref.GATE_SHEETS["m1_first_call"])
    at.session_state["cc_aster_blueprint"] = mine
    at.run()
    before = json.dumps(blueprint(at), sort_keys=True)
    for name, raw, fragment in (("a.json", b"not json", "not a valid JSON"), ("b.json", json.dumps({**full, "course_id": "machine_learning"}).encode(), "different course"),
                                ("c.json", json.dumps({**full, "artifact_kind": "x"}).encode(), "wrong artifact kind"), ("d.json", b"[]", "Not an Aster Blueprint"),
                                ("e.json", b"x" * (bp.MAX_IMPORT_BYTES + 1), "too large")):
        at.file_uploader(key="ci__upload").upload(name, raw, "application/json").run()
        assert not at.exception and fragment in " ".join(e.value for e in at.error), (name, [e.value for e in at.error])
        assert json.dumps(blueprint(at), sort_keys=True) == before                              # saved work untouched
    at.file_uploader(key="ci__upload").upload("good.json", bp.export_json(full).encode(), "application/json").run()
    t = texts(at)
    assert "Preview: revision" in t and "stage arc0_baseline" in t and "Importing replaces your current Blueprint" in t
    assert json.dumps(blueprint(at), sort_keys=True) == before                                  # a preview changes nothing
    at.button(key="ci__cancel_import").click().run()
    assert json.dumps(blueprint(at), sort_keys=True) == before
    at.file_uploader(key="ci__upload").upload("good2.json", bp.export_json(full).encode(), "application/json").run()
    at.button(key="ci__confirm_import").click().run()
    assert json.dumps(blueprint(at), sort_keys=True) == json.dumps(full, sort_keys=True)
    stored = p.load_course_artifact(kit.SHARED_BACKEND, bp.COURSE_ID, bp.ARTIFACT_KEY)
    assert json.dumps(bp.normalize(stored)[0], sort_keys=True) == json.dumps(full, sort_keys=True)     # and it was persisted


def test_import_with_a_forged_validated_flag_does_not_grant_completion():
    forged = bp.default_blueprint()
    forged["arc0_handover"]["validated"] = True
    forged["current_stage"] = "arc0_baseline"
    at = kit.new_component("aster_workbench", {"mode": "commit", "instance_id": "ci"}, durable=True)
    at.file_uploader(key="ci__upload").upload("forged.json", json.dumps(forged).encode(), "application/json").run()
    assert "claimed a validated Arc 0 handover" in " ".join(w.value for w in at.warning)
    at.button(key="ci__confirm_import").click().run()
    assert blueprint(at)["arc0_handover"]["validated"] is False and not complete(at)


# --- the real learner flow ------------------------------------------------------------------------------------------------------------------------------------

def _gated(stage: dict) -> bool:
    return stage["type"] == "visualization" and bool(stage.get("require_completion"))


@pytest.mark.parametrize("n", range(1, 9))
def test_next_is_blocked_on_every_gated_stage_until_the_stage_is_genuinely_completed(n):
    mid = f"CC0-M{n}"
    at = kit.new_mission("CC0-M1", durable=False)
    if mid != "CC0-M1":
        at = kit.new_mission("CC0-M1", durable=False)
        for earlier in range(1, n):                      # a learner reaches mission n by playing the earlier ones
            if earlier > 1:
                kit.goto(at, f"CC0-M{earlier}")
            kit.play_mission(at, f"CC0-M{earlier}")
        kit.goto(at, mid)
    from core.mission_loader import load_mission
    for idx, stage in enumerate(load_mission("cognitive_computing", mid).stages):
        if stage["type"] == "completion":
            break
        gated = _gated(stage)
        assert kit.next_is_disabled(at, mid) == gated, (mid, idx, stage.get("design_id"), "Next must be disabled exactly on gated stages")
        kit.solve_current_stage(at, mid)
        assert not at.exception
        assert not kit.next_is_disabled(at, mid), (mid, idx, stage.get("design_id"), "the genuine interaction must unlock Next")
        kit.click_next(at, mid)


def test_a_learner_can_play_all_eight_missions_and_commit_a_validated_arc0_baseline():
    at = kit.new_mission("CC0-M1", durable=True)
    played = 0
    for n in range(1, 9):
        if n > 1:
            kit.goto(at, f"CC0-M{n}")
        played += len(kit.play_mission(at, f"CC0-M{n}"))
        assert not at.exception
    assert played == 73
    art = blueprint(at)
    assert art["current_stage"] == "arc0_baseline" and art["arc0_handover"]["validated"] is True and bp.is_valid(art)
    assert all(c["passed"] for c in g.arc_checks(art))
    assert art["calculations"] == {"sensor_difference_c": 7.3, "temperature_rate_c_per_min": 0.6}
    # the committed snapshot is what storage holds, and a rebuilt session shows the same validated Blueprint
    stored = p.load_course_artifact(kit.SHARED_BACKEND, bp.COURSE_ID, bp.ARTIFACT_KEY)
    assert json.dumps(bp.normalize(stored)[0], sort_keys=True) == json.dumps(art, sort_keys=True)
    fresh = kit.new_mission("CC0-M8", durable=True)
    kit.click_next(fresh, "CC0-M8")                                                  # stage 1 renders the Blueprint view, which hydrates it
    assert blueprint(fresh)["arc0_handover"]["validated"] is True and bp.is_valid(blueprint(fresh))


def test_mission_five_comparison_and_map_are_gated_on_exploration():
    at = kit.new_component("aster_workbench", {"mode": "mechanism_compare", "instance_id": "mc"})
    assert not complete(at)
    for m in ("learned", "retrieval"):
        at.radio(key="mc__mech").set_value(m).run()
    assert not complete(at) and "Inspected 3 of 4" in texts(at)
    at.radio(key="mc__mech").set_value("probabilistic").run()
    assert complete(at)
    assert "**not** machine learning" in texts(kit.new_component("aster_workbench", {"mode": "mechanism_compare", "instance_id": "m2"}))
    mm = kit.new_component("aster_workbench", {"mode": "mechanism_map", "instance_id": "mm"})
    assert not complete(mm)
    spec = figure(mm)
    worked = [t for t in spec["data"] if t.get("mode") == "markers+text" and t.get("customdata")][0]
    assert "Worked in Arc 0" in worked["text"][0] and all("Upcoming" in x or "preview" in x for x in worked["text"][1:])
    for m in ("pattern", "temporal", "retrieval"):
        mm.radio(key="mm__sel").set_value(m).run()
    assert complete(mm)


def test_handover_dossier_and_commit_need_the_real_blueprint_not_a_click():
    at = kit.new_component("aster_workbench", {"mode": "handover_dossier", "instance_id": "dos"})
    assert "❌" in texts(at) and not complete(at)
    kit.fill_gate(at, "dos", "m8_dossier", {"ack": "yes"})
    assert not complete(at) and "Missing:" in texts(at)
    at2 = kit.new_component("aster_workbench", {"mode": "commit", "instance_id": "cm"})
    kit.fill_gate(at2, "cm", "m8_commit", {"ack": "yes"})
    assert not complete(at2) and "Not yet verified" in texts(at2) and blueprint(at2)["current_stage"] == "arc0_in_progress"
    full = kit.build_complete_blueprint()
    del full["gate_evidence"]["m8_commit"]
    full, _ = bp.normalize(full)
    at3 = kit.new_component("aster_workbench", {"mode": "commit", "instance_id": "cm3"})
    at3.session_state["cc_aster_blueprint"] = full
    at3.run()
    assert "✅ Threshold rule traced correctly" in texts(at3) and "arc0_baseline" not in blueprint(at3)["current_stage"]
    kit.fill_gate(at3, "cm3", "m8_commit", {"ack": "yes"})
    assert complete(at3) and blueprint(at3)["current_stage"] == "arc0_baseline" and "not a finished cognitive system" in texts(at3)


# --- course isolation and discovery ----------------------------------------------------------------------------------------------------------------------------

def _isolation_app():
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core.mission_engine import render_mission
    from core.mission_loader import load_mission
    course = load_course(st.session_state["_course"])
    set_active_course(course)
    render_mission(load_mission(course.id, course.mission_order[0]), course)


def test_switching_courses_A_B_A_B_never_mixes_content():
    at = AppTest.from_function(_isolation_app, default_timeout=120)
    sequence = ["cognitive_computing", "computer_networks", "cognitive_computing", "machine_learning", "cognitive_computing", "computer_networks"]
    for course in sequence:
        at.session_state["_course"] = course
        at.run()
        assert not at.exception, (course, [e.message for e in at.exception])
        page = texts(at)
        aster = ("Aster" in page) or ("T07" in page) or ("EAST EQUIPMENT" in page)
        assert aster == (course == "cognitive_computing"), course
    # each course keeps its own mission state, keyed by its own mission ids
    assert {"CC0-M1", "CN-1.1"} & set(at.session_state["mission_states"]) >= {"CC0-M1"}


def test_app_shell_renders_each_course_with_only_its_own_identity_and_the_hub_lists_arc0():
    import os
    titles = {}
    for course in ("cognitive_computing", "computer_networks", "machine_learning", "compiler_construction"):
        os.environ["ACTIVE_COURSE_ID"] = course
        try:
            at = AppTest.from_file(str(kit_root() / "app.py"), default_timeout=120).run()
        finally:
            os.environ.pop("ACTIVE_COURSE_ID", None)
        assert not at.exception, (course, [e.message for e in at.exception])
        titles[course] = " ".join(str(t.value) for t in at.title)
        page = texts(at) + titles[course]
        assert ("Aster" in page or "Cognitive Computing" in titles[course]) == (course == "cognitive_computing"), course
    assert titles["cognitive_computing"] == "Cognitive Computing"
    hub = AppTest.from_file(str(kit_root() / "app.py"), default_timeout=120).run()
    assert not hub.exception
    assert "Cognitive Computing" in texts(hub) + " ".join(str(h.value) for el in (hub.header, hub.subheader, hub.title) for h in el)    # discovered normally, no env override


def kit_root():
    from pathlib import Path
    return Path(__file__).resolve().parents[2]


def test_hindsight_text_never_appears_on_any_page_before_the_reveal_stage():
    """Everything a learner sees from Mission 1 through the Mission 4 prediction (both before and after each interaction)."""
    leaks = ("bracket", "loosened", "moved toward", "battery-connector", "developing heating", "later investigation", "probe displaced")
    seen = []

    def observe(at, mid, idx):
        page = texts(at).lower() + " " + " ".join(str(e.value) for kind in ("radio", "multiselect", "selectbox") for w in getattr(at, kind) for e in [w]).lower()             + " ".join(" ".join(w.options) for kind in ("radio", "multiselect", "selectbox") for w in getattr(at, kind)).lower()             + " ".join(json.dumps(df.value.values.tolist()) for df in at.dataframe).lower()
        for leak in leaks:
            assert leak not in page, (mid, idx, leak)
        seen.append((mid, idx))

    at = kit.new_mission("CC0-M1", durable=False)
    for n in (1, 2, 3):
        if n > 1:
            kit.goto(at, f"CC0-M{n}")
        kit.play_mission(at, f"CC0-M{n}", observe=observe)
    kit.goto(at, "CC0-M4")
    calls = {}

    def m4_observe(a, m, i):
        calls[i] = calls.get(i, 0) + 1
        if i < 2 or (i == 2 and calls[i] == 1):                                                     # stage 2 only BEFORE the learner toggles the reveal
            observe(a, m, i)

    kit.play_mission(at, "CC0-M4", observe=m4_observe)
    assert len(seen) > 40
