"""Arc 1 figure-data, component and learner-flow tests. Figure tests assert on the numbers and labels a figure draws (compared with
independent hand-derived values or a fresh engine evaluation); component tests drive the real widgets through Streamlit's AppTest;
the learner-flow test plays all eight missions through the real Mission Engine with genuine widget events."""

from __future__ import annotations

import json
import os

import pytest
from streamlit.testing.v1 import AppTest

from components.cognitive_computing import cc1_ffn_card as C
from components.cognitive_computing import cc1_ffn_figures as F
from components.cognitive_computing import cc1_ffn_model as m
from components.cognitive_computing import cc1_ffn_reference as ref
from components.cognitive_computing import cc1_testkit as kit

P1, P2 = m.CANONICAL_POINTS["FFN-P1"], m.CANONICAL_POINTS["FFN-P2"]


@pytest.fixture(autouse=True)
def _fresh_backend():
    """The stand-in browser storage is shared by every AppTest session in the process; start each test from an empty one."""
    kit.SHARED_BACKEND.reset()
    yield


# --- helpers ----------------------------------------------------------------------------------------------------------------------------------------------

def texts(at) -> str:
    parts = []
    for kind in ("markdown", "caption", "info", "warning", "error", "success", "subheader", "header", "latex"):
        parts += [str(e.value) for e in getattr(at, kind)]
    parts += [f"{e.label} {e.value}" for e in at.metric]
    return "\n".join(parts)


def specs(at) -> list[dict]:
    return [json.loads(e.proto.spec) for e in at.get("plotly_chart")]


def fig_text(fig) -> str:
    return json.dumps(fig.to_plotly_json(), default=str, ensure_ascii=False)


def metrics(at) -> dict:
    return {e.label: e.value for e in at.metric}


def table_rows(at, i=0):
    return at.dataframe[i].value


# --- figure data: neuron circuit -------------------------------------------------------------------------------------------------------------------------

def test_neuron_circuit_labels_equal_the_engine_trace():
    d = F.neuron_data(*[m.M1_INPUT, m.M1_PARAMS["w"], m.M1_PARAMS["b"], "relu"])
    labels = {n["id"]: n["label"] for n in d["nodes"]}
    assert labels["x1"] == "x₁ = 0.80" and labels["x2"] == "x₂ = 0.60"
    assert labels["p1"] == "w₁x₁ = 1.20" and labels["p2"] == "w₂x₂ = -0.30" and labels["bias"] == "b = -0.40"
    assert "z = 0.50" in labels["sum"] and "a = 0.50" in labels["act"] and "relu" in labels["act"]
    edge = {e["id"]: e for e in d["edges"]}
    assert edge["x1"]["label"] == "w₁ = 1.50" and edge["x2"]["label"] == "w₂ = -0.50"
    assert edge["x1"]["dash"] == "solid" and edge["x2"]["dash"] == "dash"                  # the sign is visible without colour
    assert d["neuron"]["contributions"] == pytest.approx((1.2, -0.3))


def test_neuron_circuit_highlight_and_hiding():
    only_x2 = {e["id"]: e["highlight"] for e in F.neuron_data(m.M1_INPUT, m.M1_PARAMS["w"], -0.4, "relu", "x2")["edges"]}
    assert only_x2["x2"] and only_x2["p2s"] and not only_x2["x1"] and not only_x2["bias"]
    hidden = F.neuron_data(m.M1_INPUT, m.M1_PARAMS["w"], -0.4, "relu", "all", hide={"p1", "p2", "z", "a"})
    text = " ".join(n["label"] for n in hidden["nodes"])
    assert "1.20" not in text and "-0.30" not in text and "0.50" not in text and text.count("?") == 4
    fig = F.neuron_figure(m.M1_INPUT, m.M1_PARAMS["w"], -0.4, "relu", "bias", hide={"w1", "w2", "b"})
    assert "w₁ = ?" in fig_text(fig) and "1.50" not in fig_text(fig)


def test_changing_an_input_changes_the_circuit():
    a = F.neuron_data((0.8, 0.6), m.M1_PARAMS["w"], -0.4, "relu")
    b = F.neuron_data((1.0, 0.6), m.M1_PARAMS["w"], -0.4, "relu")
    assert a["neuron"]["contributions"][0] == pytest.approx(1.2) and b["neuron"]["contributions"][0] == pytest.approx(1.5)
    assert a["nodes"][2]["label"] != b["nodes"][2]["label"]


# --- figure data: boundary --------------------------------------------------------------------------------------------------------------------------------

def test_boundary_uses_the_actual_weights_and_bias():
    d = F.boundary_data(1.5, -0.5, -0.4)
    (xa, ya), (xb, yb) = d["line"]
    for x, y in ((xa, ya), (xb, yb)):
        assert y == pytest.approx(3 * x - 0.8) and 0 <= x <= 1 and 0 <= y <= 1                 # x2 = 3 x1 - 0.8 from the design
    axis = d["axis"]
    for j, x2 in enumerate(axis):
        for i, x1 in enumerate(axis):
            assert d["region"][j][i] == (1 if 1.5 * x1 - 0.5 * x2 - 0.4 >= 0 else 0)
    pts = {p["id"]: p for p in d["points"]}
    assert pts["FFN-P1"]["z"] == pytest.approx(0.5) and pts["FFN-P1"]["class"] == 1 and pts["FFN-P5"]["class"] == 0


def test_boundary_moves_with_the_bias_and_keeps_its_slope():
    segs = {b: F.boundary_data(1.5, -0.5, b)["descriptor"] for b in (-1.0, -0.4, 0.4)}
    assert [round(s["intercept"], 6) for s in segs.values()] == [-2.0, -0.8, 0.8] and {round(s["slope"], 6) for s in segs.values()} == {3.0}


@pytest.mark.parametrize("w1,w2,b", [(2.0, 0.0, -1.0), (0.0, 1.0, -0.5), (0.0, 0.0, 0.3), (0.0, 0.0, -0.3), (1.5, -0.5, 5.0)])
def test_degenerate_boundaries_build_figures(w1, w2, b):
    fig = F.boundary_figure(w1, w2, b)
    assert fig_text(fig) and F.boundary_data(w1, w2, b)["descriptor"]["kind"] in ("sloped", "vertical", "none")


# --- figure data: activations ----------------------------------------------------------------------------------------------------------------------------------

def test_activation_switchboard_curves_and_marker():
    d = F.activation_data(0.5)
    assert set(d["curves"]) == set(m.ACTIVATIONS) and d["values"]["sigmoid"] == pytest.approx(ref.SIGMOID_HALF, abs=1e-9)
    for name, (xs, ys) in d["curves"].items():
        k = xs.index(0.0)
        assert ys[k] == pytest.approx(ref.ACTIVATION_REFERENCE[0.0][m.ACTIVATIONS.index(name)], abs=1e-9)
    fig = F.activation_figure(0.5)
    marker = [t for t in fig.data if t.mode == "markers+text"][0]
    assert list(marker.x) == [0.5] * 4 and list(marker.y) == pytest.approx([0.5, 0.5, ref.SIGMOID_HALF, ref.ref_activation("tanh", 0.5)])
    moved = [t for t in F.activation_figure(-1.0).data if t.mode == "markers+text"][0]
    assert list(moved.x) == [-1.0] * 4 and list(moved.y) == pytest.approx([ref.ACTIVATION_REFERENCE[-1.0][i] for i in range(4)], abs=1e-9)
    assert {t.name for t in fig.data if t.mode == "lines"} == set(m.ACTIVATIONS) and len({t.line.dash for t in fig.data if t.mode == "lines"}) == 4


# --- figure data: network ---------------------------------------------------------------------------------------------------------------------------------

def test_network_nodes_edges_and_values_match_the_engine():
    t = m.forward(m.CANONICAL, P1)
    d = F.network_data(m.CANONICAL, t)
    labels = {n["id"]: n["label"] for n in d["nodes"]}
    assert labels[(1, 0)] == "z = 0.60<br>a1 = 0.60" and labels[(1, 1)] == "z = 0.40<br>a2 = 0.40" and labels[(2, 0)] == "z = 0.52<br>s = 0.627"
    assert labels[(0, 0)] == "x1 = 0.80" and labels[(0, 1)] == "x2 = 0.60"
    edges = {e["id"]: e for e in d["edges"]}
    assert {k: v["weight"] for k, v in edges.items()} == {(1, 0, 0): 1.0, (1, 0, 1): 1.0, (1, 1, 0): 1.0, (1, 1, 1): -1.0, (2, 0, 0): 1.2, (2, 0, 1): 0.5}
    assert edges[(1, 1, 1)]["dash"] == "dash" and edges[(1, 0, 0)]["dash"] == "solid"
    assert edges[(2, 0, 0)]["width"] > edges[(1, 0, 0)]["width"]                              # thickness follows |weight|


def test_network_withholds_values_the_learner_has_not_earned():
    t = m.forward(m.CANONICAL, P1)
    none = " ".join(n["label"] for n in F.network_data(m.CANONICAL, t, known=())["nodes"][2:])
    assert "0.60" not in none and "0.52" not in none and "0.627" not in none and none.count("?") == 6
    one = {n["id"]: n["label"] for n in F.network_data(m.CANONICAL, t, known=(("z", 1, 0),))["nodes"]}
    assert "z = 0.60" in one[(1, 0)] and "z = ?" in one[(1, 1)]


def test_network_figure_reflects_edited_parameters():
    edited = m.set_parameter(m.CANONICAL, "W1[1,1]", 1.6)
    fig = F.network_figure(edited, m.forward(edited, P1), selected_edge=(1, 0, 0))
    text = fig_text(fig)
    assert "+1.6" in text and "z = 1.08" in text                                             # 1.6*0.8 + 0.6 - 0.8
    assert "z = 0.60<br>a1 = 0.60" not in text


def test_forward_table_matches_the_trace():
    rows = F.forward_table(m.CANONICAL, m.forward(m.CANONICAL, P1))
    by = {r["unit"]: r for r in rows}
    assert by["1.1"]["z"] == pytest.approx(0.6) and by["1.2"]["a"] == pytest.approx(0.4) and by["2.1"]["z"] == pytest.approx(0.52) and by["2.1"]["a"] == pytest.approx(0.6271477663)


def test_comparison_rows_flag_exactly_the_changed_quantities():
    edited = m.set_parameter(m.CANONICAL, "b1[1]", -0.3)
    rows = {r["quantity"]: r for r in F.comparison_rows(m.forward(m.CANONICAL, P1), m.forward(edited, P1))}
    assert rows["z1.1"]["changed"] and rows["a1.1"]["changed"] and not rows["z1.2"]["changed"] and rows["z2.1"]["changed"]


# --- figure data: surface -----------------------------------------------------------------------------------------------------------------------------------

def test_surface_matches_a_fresh_engine_evaluation_and_follows_parameters():
    d = F.surface_data(m.CANONICAL, P1, 21)
    assert len(d["z"]) == 21 and d["point_score"] == pytest.approx(0.6271477663)
    for j in (0, 7, 20):
        for i in (0, 13, 20):
            assert d["z"][j][i] == pytest.approx(ref.ref_canonical(d["axis"][i], d["axis"][j])["score"], abs=1e-12)
    fig = F.surface_figure(m.CANONICAL, P1, 21)
    heat = [t for t in fig.data if t.type == "heatmap"][0]
    assert [list(r) for r in heat.z] == [list(r) for r in d["z"]]
    contour = [t for t in fig.data if t.type == "contour"][0]
    assert contour.contours.start == 0.5 == contour.contours.end
    edited = m.set_parameter(m.CANONICAL, "W2[1,1]", 0.2)
    assert F.surface_data(edited, P1, 21)["z"] != d["z"]
    fresh = F.surface_data(edited, P1, 21)["z"]
    assert fresh[10][10] == pytest.approx(ref.ref_forward(ref.CANON["W1"], ref.CANON["b1"], [[0.2, 0.5]], ref.CANON["b2"], 0.5, 0.5)["score"])


# --- figure data: XOR ----------------------------------------------------------------------------------------------------------------------------------------

def test_xor_line_figure_errors_follow_the_learners_line():
    d = F.xor_line_data(1.0, 1.0, -0.5)
    assert d["correct"] == 3 and d["wrong"] == [(1, 1)] and "3 of 4" in F.xor_line_figure(1.0, 1.0, -0.5).layout.title.text
    fig = F.xor_line_figure(1.0, 1.0, -0.5)
    marks = {tuple(zip(t.x, t.y))[i]: t.text[i] for t in fig.data if t.mode == "markers+text" for i in range(len(t.x))}
    assert marks[(1, 1)].startswith("✗") and marks[(0, 1)].startswith("✓")
    assert F.xor_line_data(0.0, 0.0, 0.5)["correct"] == 2


def test_xor_hidden_space_and_regions_come_from_the_engine():
    pts = {p["input"]: p["h"] for p in F.xor_hidden_data()}
    assert pts == {(0, 0): (0, 0), (0, 1): (1, 0), (1, 0): (1, 0), (1, 1): (2, 1)}
    fig = F.xor_regions_figure(None, 21)
    heat = [t for t in fig.data if t.type == "heatmap"][0]
    z, _ = m.score_surface(m.xor_network(), 21)
    assert [list(r) for r in heat.z] == [list(r) for r in z]
    assert heat.z[0][0] == pytest.approx(0.3775406688, abs=1e-9) and heat.z[0][20] == pytest.approx(0.6224593312, abs=1e-9)        # corners (0,0) and (1,0)


def test_scaling_figure_matches_the_formula():
    d = F.scaling_data(3.0)
    assert d["scaled"] == 0.5 and "x' = 0.50" in fig_text(F.scaling_figure(3.0))


# --- components: every view renders, with instance-scoped widgets ------------------------------------------------------------------------------------------------

def _all_stage_configs():
    from core.mission_loader import load_mission
    out = []
    for n in range(1, 9):
        for s in load_mission("cognitive_computing", f"CC1-M{n}").stages:
            if s["type"] == "visualization":
                out.append((s["component"], s["config"], s["design_id"]))
    return out


@pytest.mark.parametrize("comp,cfg,did", _all_stage_configs(), ids=lambda v: v if isinstance(v, str) else "")
def test_every_view_renders_with_its_defaults_and_is_not_complete_untouched(comp, cfg, did):
    at = kit.new_component(comp, {**cfg, "instance_id": f"{did}_x"}, durable=False)
    assert not at.exception, [e.message for e in at.exception]
    assert at.session_state["_complete"] is False, f"{did} must not complete without a real interaction"
    keys = [w.key for kind in ("radio", "slider", "selectbox", "number_input", "button", "multiselect", "select_slider", "toggle") for w in getattr(at, kind) if w.key]
    assert keys and all(k.startswith(f"{did}_x") for k in keys), keys


def test_unknown_view_shows_a_clear_error_not_a_crash():
    at = kit.new_component("cc1_neuron_lab", {"mode": "single_neuron", "view": "nope", "instance_id": "u"}, durable=False)
    assert not at.exception and "Unknown cc1_neuron_lab" in texts(at)


def test_same_view_in_two_instances_does_not_collide():
    a = kit.new_component("cc1_neuron_lab", {"mode": "single_neuron", "view": "change_input", "instance_id": "A"}, durable=False)
    a.slider(key="A__x1").set_value(0.5).run()
    b = kit.new_component("cc1_neuron_lab", {"mode": "single_neuron", "view": "change_input", "instance_id": "B"}, durable=False)
    assert b.slider(key="B__x1").value == 0.8 and a.slider(key="A__x1").value == 0.5


# --- interactions: changing A changes B ---------------------------------------------------------------------------------------------------------------------------

def test_neuron_input_slider_changes_the_trace_and_the_circuit():
    at = kit.new_component("cc1_neuron_lab", {"mode": "single_neuron", "view": "change_input", "instance_id": "ci"}, durable=False)
    before = json.dumps(specs(at)[0])
    at.slider(key="ci__x1").set_value(1.0).run()
    rows = {r["quantity"]: r for r in table_rows(at).to_dict("records")}
    assert rows["w₁ × x₁"]["now"] == pytest.approx(1.5) and rows["z"]["now"] == pytest.approx(0.8) and rows["a = ReLU(z)"]["now"] == pytest.approx(0.8)
    assert rows["z"]["baseline (x₁ = 0.8)"] == pytest.approx(0.5) and json.dumps(specs(at)[0]) != before
    at.button(key="ci__reset_x1").click().run()
    assert at.slider(key="ci__x1").value == 0.8


def test_bias_slider_changes_z_and_relu_zero_is_not_a_universal_negative():
    at = kit.new_component("cc1_neuron_lab", {"mode": "bias_explorer", "view": "slider", "instance_id": "bs"}, durable=False)
    at.slider(key="bs__b").set_value(-1.0).run()
    assert "= **-0.10**" in texts(at) and "**0.00**" in texts(at) and "not, by itself, a universal 'negative class'" in texts(at)
    at.slider(key="bs__b").set_value(0.0).run()
    assert "= **0.90**" in texts(at) and "universal" not in texts(at)


def test_boundary_view_reports_z_and_class_for_the_selected_point():
    at = kit.new_component("cc1_neuron_lab", {"mode": "bias_explorer", "view": "line", "instance_id": "ln"}, durable=False)
    at.selectbox(key="ln__pt").set_value("FFN-P1").run()
    assert "= <b>0.50</b>" in " ".join(e.value for e in at.markdown) and "class <b>1</b>" in " ".join(e.value for e in at.markdown)
    at.slider(key="ln__b").set_value(-1.0).run()
    md = " ".join(e.value for e in at.markdown)
    assert "= <b>-0.10</b>" in md and "class <b>0</b>" in md


def test_activation_slider_updates_all_four_values():
    at = kit.new_component("cc1_neuron_lab", {"mode": "activation_switchboard", "view": "same_z", "instance_id": "sz"}, durable=False)
    at.slider(key="sz__z").set_value(-1.0).run()
    vals = {e.label: e.value for e in at.metric}
    assert vals == {"identity": "-1.0000", "relu": "0.0000", "sigmoid": "0.2689", "tanh": "-0.7616"}


def test_playground_experiment_recomputes_and_baseline_never_moves():
    at = kit.new_component("cc1_network_lab", {"mode": "parameter_playground", "view": "weight", "instance_id": "pw"}, durable=False)
    base = metrics(at)
    assert base["Baseline score"] == base["Experiment score"] == "0.6271"
    at.slider(key="pw__val_W1[1,1]").set_value(1.6).run()
    exp = metrics(at)
    want = ref.ref_forward([[1.6, 1], [1, -1]], ref.CANON["b1"], ref.CANON["W2"], ref.CANON["b2"], 0.8, 0.6)["score"]
    assert exp["Baseline score"] == "0.6271" and exp["Experiment score"] == f"{want:.4f}" != "0.6271"
    at.button(key="pw__reset").click().run()
    assert metrics(at)["Experiment score"] == "0.6271" and at.slider(key="pw__val_W1[1,1]").value == 1.0           # exact return to canonical
    at.slider(key="pw__x1").set_value(0.2).run()
    at.slider(key="pw__x2").set_value(0.1).run()
    assert metrics(at)["Baseline score"] == "0.4378" and "Demo label" in " ".join(metrics(at))


def test_playground_surface_is_recomputed_for_the_edited_parameters():
    at = kit.new_component("cc1_network_lab", {"mode": "parameter_playground", "view": "surface", "instance_id": "ps"}, durable=False)
    a, b = [s for s in specs(at) if s["data"][0]["type"] == "heatmap"][:2]
    assert a["data"][0]["z"] == b["data"][0]["z"]
    at.slider(key="ps__val_W1[1,1]").set_value(1.6).run()
    a2, b2 = [s for s in specs(at) if s["data"][0]["type"] == "heatmap"][:2]
    assert a2["data"][0]["z"] == a["data"][0]["z"] and b2["data"][0]["z"] != a["data"][0]["z"]
    expected, _ = m.score_surface(m.set_parameter(m.CANONICAL, "W1[1,1]", 1.6))
    got = b2["data"][0]["z"]
    assert got[20][30] == pytest.approx(expected[20][30]) and len(got) == m.GRID_N


def test_shapes_view_rejects_incompatible_shapes_and_never_transposes():
    at = kit.new_component("cc1_network_lab", {"mode": "architecture_inspector", "view": "shapes", "instance_id": "sh"}, durable=False)
    assert "→ 2×1" in texts(at)
    at.selectbox(key="sh__r2").set_value(3).run()
    assert "cannot multiply 2x2 by 3x1" in " ".join(e.value for e in at.error)
    at.selectbox(key="sh__r1").set_value(1).run()
    at.selectbox(key="sh__c1").set_value(1).run()
    at.selectbox(key="sh__r2").set_value(1).run()
    assert "→ 1×1" in texts(at)


def test_xor_line_view_updates_errors_with_the_sliders():
    at = kit.new_component("cc1_xor_lab", {"mode": "linear_separation", "view": "line", "instance_id": "xl"}, durable=False)
    assert metrics(at)["Correct rows"] == "3 / 4"
    at.slider(key="xl__b").set_value(0.5).run()
    assert metrics(at)["Correct rows"] == "2 / 4"
    at.slider(key="xl__w1").set_value(-1.0).run()
    at.slider(key="xl__w2").set_value(-1.0).run()
    at.slider(key="xl__b").set_value(1.0).run()
    assert metrics(at)["Correct rows"] == "3 / 4"                         # (1,1) -> z = -1 -> class 0 ok; 01,10 -> z = 0 -> class 1 ok; 00 -> z = 1 -> wrongly 1


def test_xor_network_execute_reveals_the_full_table_only_after_the_gate():
    iid = "xe"
    at = kit.new_component("cc1_xor_lab", {"mode": "xor_network", "view": "execute", "instance_id": iid}, durable=False)
    assert len(at.dataframe) == 1 and "z_out" not in str(at.dataframe[0].value.columns)
    kit.fill_gate(at, iid, "m7_exec", {**ref.GATE_SHEETS["m7_exec"], "z11": 0.5})
    assert not at.session_state["_complete"] and len(at.dataframe) == 1
    kit.fill_gate(at, iid, "m7_exec", ref.GATE_SHEETS["m7_exec"])
    assert at.session_state["_complete"] and "z_out" in list(at.dataframe[-1].value.columns) and "hand-specified" in texts(at)


# --- gate UX: hints escalate; the worked path is offered late ----------------------------------------------------------------------------------------------------------------

def test_hints_escalate_and_the_worked_path_is_offered_only_after_repeated_attempts():
    iid = "hu"
    at = kit.new_component("cc1_neuron_lab", {"mode": "single_neuron", "view": "hand", "instance_id": iid}, durable=False)
    wrong = {**ref.GATE_SHEETS["m1_hand"], "z": 0.9}
    kit.fill_gate(at, iid, "m1_hand", wrong)
    assert not at.info and "bias has to be added" in texts(at) and len(at.toggle) == 0               # first miss: only a diagnosis, no hint, no worked path
    assert "0.5" not in " ".join(e.value for e in at.warning)
    at.button(key=f"{iid}__check").click().run()
    assert len(at.info) == 1 and len(at.toggle) == 0                                                   # second miss: a hint
    at.button(key=f"{iid}__check").click().run()
    assert len(at.toggle) == 1 and "1.5 × 0.8 = 1.2" not in texts(at)                                   # third miss: worked path available but not yet shown
    at.toggle(key=f"{iid}__worked").set_value(True).run()
    assert "1.5 × 0.8 = 1.2" in texts(at) and not at.session_state["_complete"]


def test_button_alone_never_completes_a_gate():
    at = kit.new_component("cc1_handover_lab", {"mode": "model_card", "view": "claims", "instance_id": "bc"}, durable=False)
    at.button(key="bc__check").click().run()
    assert not at.session_state["_complete"] and "still unanswered" in texts(at)


# --- model-card gates need real earlier evidence ---------------------------------------------------------------------------------------------------------------------

def test_save_gate_is_blocked_without_earlier_evidence_and_passes_with_it():
    at = kit.new_component("cc1_handover_lab", {"mode": "model_card", "view": "save", "instance_id": "sv"}, durable=False)
    kit.fill_gate(at, "sv", "m8_save", ref.GATE_SHEETS["m8_save"])
    assert not at.session_state["_complete"] and "earlier evidence" in texts(at)
    at2 = kit.new_component("cc1_handover_lab", {"mode": "model_card", "view": "save", "instance_id": "sv2"}, durable=False)
    at2.session_state["cc1_card"] = {**kit.build_complete_card(), "gate_evidence": {k: v for k, v in kit.build_complete_card()["gate_evidence"].items() if k != "m8_save"}}
    at2.run()
    kit.fill_gate(at2, "sv2", "m8_save", ref.GATE_SHEETS["m8_save"])
    assert at2.session_state["_complete"]


# --- learner flow: all eight missions through the real Mission Engine -----------------------------------------------------------------------------------------------

def test_full_learner_flow_gates_every_interactive_stage_and_ends_in_a_validated_handover():
    kit.SHARED_BACKEND.reset()
    at = kit.new_mission("CC1-M1", durable=True)
    gated = []

    def observe(a, mid, idx, stage):
        assert not a.exception, (mid, idx, [e.message for e in a.exception])
        if stage["type"] == "visualization":
            assert kit.next_is_disabled(a, mid), f"{mid} stage {idx} ({stage['design_id']}) allowed Next before the interaction"
            gated.append(stage["design_id"])
        if stage["design_id"] == "CC1-M5-S2":                                              # the answer must not be on screen before the learner earns it
            blob = json.dumps(specs(a))
            assert "z = ?" in blob and "z = 0.60" not in blob and "0.627" not in blob
        if stage["design_id"] == "CC1-M7-S6":
            assert "-0.5" not in " ".join(str(df.value.values.tolist()) for df in a.dataframe)

    for n in range(1, 9):
        mid = f"CC1-M{n}"
        if n > 1:
            kit.goto(at, mid)
        played = kit.play_mission(at, mid, observe=observe)
        assert played[-1]["type"] == "completion"
        assert kit.stage_index(at, mid) == len(played) - 1
    assert len(gated) == 63 and len(set(gated)) == 63                                        # 64 designed stages, one of them a plain text stage
    key = [k for k in kit.SHARED_BACKEND._data if "cc1_feedforward_model_card" in k]
    assert len(key) == 1 and not [k for k in kit.SHARED_BACKEND._data if "aster_cognitive_system" in k]
    card = json.loads(kit.SHARED_BACKEND._data[key[0]])["data"]
    normalized, warnings = C.normalize(card)
    assert normalized["current_stage"] == "cc1_handover" and all(C.arc_checks(normalized).values()) and not warnings
    assert set(card["gate_evidence"]) == set(ref.GATE_SHEETS)


# --- course isolation ---------------------------------------------------------------------------------------------------------------------------------------------------------

def _isolation_app():
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core.mission_engine import render_mission
    from core.mission_loader import load_mission
    course = load_course(st.session_state["_course"])
    set_active_course(course)
    render_mission(load_mission(course.id, st.session_state["_mission"]), course)


def test_switching_courses_A_B_A_B_never_mixes_arc1_content():
    at = AppTest.from_function(_isolation_app, default_timeout=120)
    seq = [("cognitive_computing", "CC1-M1"), ("computer_networks", None), ("cognitive_computing", "CC1-M5"), ("machine_learning", None), ("cognitive_computing", "CC1-M7"), ("computer_networks", None)]
    for course, mission in seq:
        from core.course_loader import load_course
        at.session_state["_course"] = course
        at.session_state["_mission"] = mission or load_course(course).mission_order[0]
        at.run()
        assert not at.exception, (course, [e.message for e in at.exception])
        page = texts(at) + " " + json.dumps(specs(at))
        cc1 = any(w in page for w in ("neuron", "XOR", "forward", "weight", "hidden"))
        assert cc1 == (course == "cognitive_computing"), (course, mission)
    assert {"CC1-M1", "CC1-M5", "CC1-M7"} <= set(at.session_state["mission_states"])


def test_app_shell_lists_arc1_in_the_cognitive_course_only():
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    seen = {}
    for course in ("cognitive_computing", "computer_networks"):
        os.environ["ACTIVE_COURSE_ID"] = course
        try:
            at = AppTest.from_file(str(root / "app.py"), default_timeout=120).run()
        finally:
            os.environ.pop("ACTIVE_COURSE_ID", None)
        assert not at.exception, (course, [e.message for e in at.exception])
        seen[course] = texts(at)
    assert "From Signal to Decision" not in seen["computer_networks"]
