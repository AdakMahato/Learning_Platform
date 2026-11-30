"""Arc 3 figure-data, component and learner-flow tests. Figure tests assert on the numbers and labels a figure draws (compared with the engine and the
independent oracle); component tests drive real widgets through Streamlit's AppTest; the learner-flow test plays all eight missions through the real
Mission Engine with genuine widget events. This is headless testing - it is not browser QA."""

from __future__ import annotations

import json

import pytest

from components.cognitive_computing import cc3_figures as F
from components.cognitive_computing import cc3_gates as G
from components.cognitive_computing import cc3_notebook as J
from components.cognitive_computing import cc3_reference as ref
from components.cognitive_computing import cc3_scenarios as S
from components.cognitive_computing import cc3_srn_model as M
from components.cognitive_computing import test_arc3_support as kit

SC, VC = S.SCALAR, S.VECTOR


@pytest.fixture(autouse=True)
def _fresh_backend():
    kit.SHARED_BACKEND.reset()
    yield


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


def comp(name, mode, view, iid="t", durable=True):
    return kit.new_component(name, {"mode": mode, "view": view, "instance_id": iid}, durable=durable)


# --- figure data: timeline, network, flow, lanes ---------------------------------------------------------------------------------------------------------------

def test_timeline_labels_order_and_selected_step_match_the_canonical_input():
    d = F.timeline_data(S.CANON_SEQ, selected=2, times=S.TIMES)
    assert d["symbols"] == ["RISE", "FLAT", "RISE"] and d["values"] == [1, 0, 1] and d["steps"] == ["1", "2", "3"] and d["current"] == "FLAT"
    fig = F.timeline_figure(S.CANON_SEQ, "x", 2, S.TIMES)
    assert list(fig.data[0].text) == d["symbols"] and list(fig.data[0].y) == [1, 0, 1] and fig.layout.xaxis.type == "category"
    assert fig.data[0].marker.size[1] > fig.data[0].marker.size[0]                      # the selected step is visibly larger (and the labels carry the meaning)
    assert F.timeline_figure(S.CANON_SEQ, "x", boundary_after=2).layout.shapes[0].x0 == 1.5


def test_timeline_step_labels_are_categorical_not_numbers():
    fig = F.timeline_figure(S.CANON_SEQ, "x")
    assert fig.layout.xaxis.type == "category" and list(fig.layout.xaxis.categoryarray) == ["1", "2", "3"]


def test_network_edges_and_directions_match_the_configured_matrices():
    d = F.network_data(VC)
    assert d["dims"] == (1, 2, 1) and [n["id"] for n in d["nodes"]] == ["x1", "h1", "h2", "y1"]
    rec = [e for e in d["edges"] if e["kind"].startswith("recurrent")]
    assert {(e["from"], e["to"]): e["weight"] for e in rec} == {("h1", "h1"): 0.5, ("h2", "h1"): -0.3, ("h1", "h2"): 0.4, ("h2", "h2"): 0.6}
    assert {(e["from"], e["to"]): e["weight"] for e in d["edges"] if e["kind"] == "input→hidden"} == {("x1", "h1"): 0.9, ("x1", "h2"): -0.6}
    assert {(e["from"], e["to"]): e["weight"] for e in d["edges"] if e["kind"] == "hidden→output"} == {("h1", "y1"): 1.0, ("h2", "y1"): -0.8}
    sc = F.network_data(SC)
    assert len(sc["edges"]) == 3 and {e["weight"] for e in sc["edges"]} == {0.8, 0.5, 1.2}
    assert not [e for e in F.network_data(SC, recurrent=False)["edges"] if e["kind"].startswith("recurrent")]


def test_network_figure_labels_show_the_selected_steps_values():
    tr = M.forward(SC, S.CANON_SEQ)["steps"][1]
    fig = F.network_figure(SC, "n", {"x": tr["x"], "h": tr["h"], "y": tr["y"]})
    labels = list(fig.data[0].text)
    assert any(f"{tr['h'][0]:+.3f}" in t for t in labels) and any(f"{tr['y'][0]:+.3f}" in t for t in labels)
    anns = " ".join(a.text or "" for a in fig.layout.annotations)
    assert "w_h +0.50" in anns and "+0.80" in anns and "+1.20" in anns


def test_number_flow_terms_equal_the_engine_and_the_oracle():
    tr = M.forward(SC, S.CANON_SEQ)
    f = F.flow_data(tr["steps"][1])
    assert f["x"] == 0 and f["h_prev"] == pytest.approx(ref.CANON[1][1], abs=1e-6) and f["input_term"] == 0.0
    assert f["recurrent_term"] == pytest.approx(ref.STEP2_TERMS["recurrent"], abs=1e-6) and f["bias"] == pytest.approx(-0.1)
    assert f["z"] == pytest.approx(f["input_term"] + f["recurrent_term"] + f["bias"], abs=1e-12) and f["h"] == pytest.approx(ref.CANON[1][3], abs=1e-6) and f["y"] == pytest.approx(ref.CANON[1][5], abs=1e-6)
    fig = F.flow_figure(tr["steps"][1], "f", upto=7)
    assert list(fig.data[0].y) == pytest.approx([f["input_term"], f["recurrent_term"], f["bias"], f["z"]]) and "sigmoid" in fig_text(fig)
    assert len(F.flow_figure(tr["steps"][1], "f", upto=3).data[0].y) == 3                  # the revealable steps show only what has been reached


def test_lane_values_match_the_trace_and_the_handoff_links_consecutive_steps():
    tr = M.forward(SC, S.CANON_SEQ)
    d = F.lanes_data(tr, selected=2)
    assert d["rows"]["h_t"][0] == f"{ref.CANON[0][3]:+.4f}" and d["rows"]["h_(t−1)"][1] == d["rows"]["h_t"][0] and d["handoff"] == [(1, 2), (2, 3)]
    assert d["rows"]["x_t"] == ["+1", "+0", "+1"] and F.lanes_figure(tr, "l", 2).layout.yaxis.type == "category"


# --- figure data: comparison, heatmap, probe, boundary ----------------------------------------------------------------------------------------------------------

def test_comparison_figure_data_equals_the_engine_and_marks_the_first_divergence():
    c = M.compare(SC, *S.TRANSFER_PAIR)
    d = F.comparison_data(c)
    assert d["h_a"] == [s["h"][0] for s in c["a"]["steps"]] and d["dh"] == c["dh"] and d["first_state_difference"] == 2 and d["seq_a"] == ["RISE", "RISE", "FALL"]
    fig = F.comparison_figure(c, "c")
    assert len(fig.data) == 5 and "first state difference: step 2" in fig_text(fig) and fig.layout.xaxis.type == "category"
    assert "not a probability" in fig_text(fig)


def test_reordering_changes_every_downstream_value_in_the_figure_data():
    base = F.comparison_data(M.compare(SC, (1, 0, -1), (1, 0, -1)))
    swap = F.comparison_data(M.compare(SC, (1, 0, -1), (1, -1, 0)))
    assert base["dh"] == [0, 0, 0] and swap["dh"][0] == 0 and swap["dh"][1] > 0 and swap["dh"][2] > 0 and swap["first_state_difference"] == 2


def test_heatmap_matrix_is_unit_by_time_and_equals_the_vector_trace():
    tr = M.forward(VC, S.VECTOR_SEQ)
    d = F.heatmap_data(tr, selected=(2, 1))
    assert len(d["z"]) == 2 and len(d["z"][0]) == 4 and d["y"] == ["unit 1", "unit 2"]
    for u in range(2):
        for t in range(4):
            assert d["z"][u][t] == tr["steps"][t]["h"][u] == d["time_unit"][t][u]
    assert d["z"][0][0] == pytest.approx(ref.VEC_H[0][0], abs=1e-6) and d["z"][1][1] == pytest.approx(ref.VEC_H[1][1], abs=1e-6)
    fig = F.heatmap_figure(tr, "h", (2, 1))
    assert [list(r) for r in fig.data[0].z] == d["z"] and fig.layout.xaxis.type == "category" and list(fig.data[0].text[0]) == d["text"][0] and fig.layout.shapes


def test_linked_views_share_one_run_and_show_raw_input_hidden_and_output():
    tr = M.forward(VC, S.VECTOR_SEQ)
    d = F.linked_data(tr)
    assert d["x"] == [1.0, 0.0, -1.0, 0.0] and d["y"] == [s["y"][0] for s in tr["steps"]] and d["run_id"] == "srn_vec2_v1:1.0.-1.0"
    assert d["run_id"] in F.linked_figure(tr, "t").layout.title.text


def test_probe_figure_changes_with_the_recurrent_weight_and_is_labelled():
    a, b = F.probe_data([0.5]), F.probe_data([1.2])
    assert a["h"][0.5] != b["h"][1.2] and a["h"][0.5][-1] < 0.01 < b["h"][1.2][-1] and len(a["t"]) == S.PROBE_STEPS + 1
    fig = F.probe_figure([0.5, 0.9], "p")
    assert [d.name for d in fig.data] == ["w_h = 0.5", "w_h = 0.9"] and "zero input" in fig.layout.xaxis.title.text
    s = F.sensitivity_data([0.5, 0.9, 1.2])
    assert s["diff"][0.9][-1] > s["diff"][1.2][-1] > s["diff"][0.5][-1] and s["diff"][0.9][0] == pytest.approx(0.1)


def test_tanh_curve_points_are_on_the_curve_with_their_slopes():
    d = F.tanh_data([0.0, 2.0])
    assert d["points"][0] == (0.0, 0.0, 1.0) and d["points"][1][2] == pytest.approx(1 - d["points"][1][1] ** 2) and d["points"][1][2] < 0.1


def test_boundary_figure_reset_and_carry_differ_only_after_the_boundary():
    r, c = M.boundary(SC, S.BOUNDARY_A, S.BOUNDARY_B, "reset"), M.boundary(SC, S.BOUNDARY_A, S.BOUNDARY_B, "carry")
    d = F.boundary_data(r, c)
    assert d["labels"] == ["A1", "A2", "A3", "B1", "B2", "B3"] and d["boundary_after"] == 3
    assert d["reset_h"][:3] == d["carry_h"][:3] and d["reset_y"][:3] == d["carry_y"][:3]                 # sequence A is identical
    assert all(a != b for a, b in zip(d["reset_h"][3:], d["carry_h"][3:])) and d["handoff"] == pytest.approx(ref.BOUNDARY_HANDOFF, abs=1e-6)
    fig = F.boundary_figure(r, c, "b")
    assert "sequence boundary" in fig_text(fig) and "state handed over" in fig_text(fig) and fig.layout.xaxis.type == "category"
    assert F.boundary_data(r)["carry_h"] is None


def test_scores_are_never_labelled_as_probabilities_in_the_figures():
    c = M.compare(SC, *S.PAIRS["flat_between"])
    for fig in (F.comparison_figure(c, "x"), F.boundary_figure(M.boundary(SC, (1,), (0,)), None, "x"), F.linked_figure(M.forward(VC, S.VECTOR_SEQ), "x")):
        text = fig_text(fig).lower()
        assert "probability" not in text or "not a probability" in text
        assert "calibrated" not in text or "not" in text


def test_display_rounding_does_not_feed_back_into_engine_values():
    tr = M.forward(SC, S.CANON_SEQ)
    F.lanes_figure(tr, "x")
    F.heatmap_figure(M.forward(VC, S.VECTOR_SEQ), "x")
    assert M.forward(SC, S.CANON_SEQ) == tr and tr["steps"][2]["z"][0] == pytest.approx(0.7997366116861735, abs=1e-12)


def test_invalid_input_never_renders_as_a_figure():
    for bad in ([], [2], [None]):
        with pytest.raises(ValueError):
            F.timeline_figure(bad, "x")
    with pytest.raises(ValueError):
        F.probe_figure([float("nan")], "x")


# --- components -------------------------------------------------------------------------------------------------------------------------------------------------

def test_every_component_shows_the_synthetic_data_banner_and_unknown_views_error():
    for name in ("cc3_sequence_lab", "cc3_state_lab", "cc3_handover_lab"):
        at = kit.new_component(name, {"mode": "nope", "view": "nope", "instance_id": "u"})
        assert "Unknown" in texts(at) and "hand-parameterised" in texts(at)


def test_the_opener_shows_both_histories_and_never_pre_reveals_the_conclusion():
    at = comp("cc3_sequence_lab", "incident", "opener")
    assert len(specs(at)) == 2 and at.session_state["_complete"] is False
    at.radio(key="t__a").set_value(3).run()
    assert at.session_state["_complete"] is False
    at.radio(key="t__b").set_value(3).run()
    assert at.session_state["_complete"] is True


def test_step_gates_wait_for_valid_numbers_and_wrong_feedback_is_diagnostic_only():
    at = comp("cc3_sequence_lab", "calculation", "step1_z", "z")
    assert at.session_state["_complete"] is False and not specs(at)                     # nothing computed is drawn before the gate passes
    kit.fill_gate(at, "z", "m3_step1_z", {"z1": 0.2})
    assert at.session_state["_complete"] is False and "0.7" not in texts(at).split("Given")[-1].split("Check")[-1]
    kit.fill_gate(at, "z", "m3_step1_z", {"z1": 0.7})
    assert at.session_state["_complete"] is True and specs(at)


def test_the_step_two_gate_refuses_the_h0_shortcut():
    at = comp("cc3_sequence_lab", "calculation", "step2_rec", "r")
    kit.fill_gate(at, "r", "m3_step2_rec", {"which": "h0", "rec2": 0.0})
    assert at.session_state["_complete"] is False and "h₀ was only the starting value" in texts(at)
    kit.fill_gate(at, "r", "m3_step2_rec", ref.GATE_SHEETS["m3_step2_rec"])
    assert at.session_state["_complete"] is True


def test_hints_arrive_in_stages_and_a_worked_path_only_after_repeated_attempts():
    at = comp("cc3_sequence_lab", "calculation", "step1_z", "h")
    kit.fill_gate(at, "h", "m3_step1_z", {"z1": 0.1})
    assert "0.8 × 1" not in texts(at)
    at.button(key="h__check").click().run()
    assert "0.8 × 1 = ?" in texts(at) and not at.toggle
    at.button(key="h__check").click().run()
    assert at.toggle


def test_order_views_follow_the_chosen_pair_and_the_engine():
    at = comp("cc3_sequence_lab", "order", "pair", "p")
    at.selectbox(key="p__pid").set_value("fall_last").run()
    at.button(key="p__use").click().run()
    cmp_at = comp("cc3_sequence_lab", "order", "compare", "q")
    assert len(specs(cmp_at)) == 1 and "FLAT" in json.dumps(specs(cmp_at)[0])
    kit.fill_gate(cmp_at, "q", "m4_compare", ref.GATE_SHEETS["m4_compare"])
    assert cmp_at.session_state["_complete"] is False                                  # the sheet is for the default pair; the learner chose fall_last
    j = J.record_order_pair(J.default_notebook(), "fall_last")[0]
    c = G.pair_compare("fall_last")
    ok = {"first": c["first_state_difference"], "dy_last": c["dy"][2], "changed": "order"}
    assert G.check_gate("m4_compare", ok, j)["passed"]


def test_permuting_updates_the_comparison_and_completion_needs_three_orders():
    at = comp("cc3_sequence_lab", "order", "permute", "m")
    assert at.session_state["_complete"] is False
    for i in (1, 2, 3):
        at.selectbox(key="m__perm").select_index(i).run()
    assert at.session_state["_complete"] is True and "first differ" in texts(at)


def test_recurrence_slider_changes_the_probe_not_an_unrelated_plot():
    at = comp("cc3_state_lab", "recurrence", "vary", "w")
    at.slider(key="w__w").set_value(0.5).run()
    a = specs(at)[0]["data"][0]["y"]
    at.slider(key="w__w").set_value(1.2).run()
    b = specs(at)[0]["data"][0]["y"]
    assert a != b and b[-1] == pytest.approx(M.probe(1.2)[-1]) and a[-1] == pytest.approx(M.probe(0.5)[-1])


def test_the_carry_view_warns_it_is_a_diagnostic_and_shows_unchanged_parameters():
    at = comp("cc3_state_lab", "boundary", "carry", "c")
    assert "NOT the recommended" in " ".join(str(w.value) for w in at.warning)
    at.checkbox(key="c__show").set_value(True).run()
    assert at.session_state["_complete"] is True and len(at.dataframe) >= 2


def test_the_leak_view_gate_blocks_until_diagnosed():
    at = comp("cc3_state_lab", "boundary", "leak", "l")
    assert at.session_state["_complete"] is False and "Simulated bug" in " ".join(str(e.value) for e in at.error)
    kit.fill_gate(at, "l", "m6_leak", {"cause": "weights", "first_gap": 0.0})
    assert at.session_state["_complete"] is False and "identical in both runs" in texts(at)
    kit.fill_gate(at, "l", "m6_leak", ref.GATE_SHEETS["m6_leak"])
    assert at.session_state["_complete"] is True


def test_heatmap_selection_links_the_cell_to_the_trace():
    at = comp("cc3_state_lab", "vector", "heatmap", "h")
    at.select_slider(key="h__t").set_value(2).run()
    at.select_slider(key="h__u").set_value(2).run()
    s = M.forward(VC, S.VECTOR_SEQ)["steps"][1]
    assert f"{s['h'][1]:+.4f}" in texts(at) and "FLAT" in texts(at)
    shapes = specs(at)[0]["layout"]["shapes"]
    assert shapes and shapes[0]["x0"] == 0.5 and shapes[0]["y0"] == 0.5


def test_the_capstone_commit_is_blocked_until_the_evidence_exists():
    at = comp("cc3_handover_lab", "capstone", "commit", "k")
    kit.fill_gate(at, "k", "m8_commit", ref.GATE_SHEETS["m8_commit"])
    assert at.session_state["_complete"] is False and "Complete every earlier piece" in texts(at)


# --- the whole arc through the real Mission Engine ---------------------------------------------------------------------------------------------------------------

def test_all_eight_missions_play_through_the_real_mission_engine_and_commit_the_notebook():
    at = kit.new_mission("CC3-M1")
    for i in range(1, 9):
        mid = f"CC3-M{i}"
        if i > 1:
            kit.goto(at, mid)
        played = kit.play_mission(at, mid)
        assert played[-1]["type"] == "completion" and not at.exception, mid
    keys = [k for k in kit.SHARED_BACKEND._data if "cc3_temporal_context_notebook" in k]
    assert len(keys) == 1
    stored = json.loads(kit.SHARED_BACKEND._data[keys[0]])["data"]
    assert stored["gate_evidence"].keys() == G.GATES.keys()
    nb, _ = J.normalize(stored)
    assert nb["current_stage"] == J.STAGE_BASELINE and all(J.arc_checks(nb).values())
    assert not [k for k in kit.SHARED_BACKEND._data if "cc2_associative" in k or "cc1_feedforward" in k or "aster_cognitive" in k]


def test_next_is_blocked_on_every_interactive_stage_until_it_is_completed():
    at = kit.new_mission("CC3-M3")
    for idx in range(0, 3):
        assert kit.next_is_disabled(at, "CC3-M3")
        kit.solve_current_stage(at, "CC3-M3")
        kit.click_next(at, "CC3-M3")


def test_course_isolation_a_b_a_b():
    from core import persistence as p
    from core.course_context import set_active_course
    from core.course_loader import discover_courses, load_course
    from core.learning_path import get_learning_path
    nb = kit.build_complete_notebook()
    p.save_course_artifact(kit.SHARED_BACKEND, "cognitive_computing", J.ARTIFACT_KEY, nb)
    cc, other = load_course("cognitive_computing"), [c for c in discover_courses() if c.id != "cognitive_computing"]
    sizes = {c.id: len(get_learning_path(c)) for c in discover_courses()}
    assert sizes["cognitive_computing"] >= 32                                                         # Arcs 0-3 are 32 missions; later arcs only append
    assert [a.id for a in get_learning_path(cc)][:32] == [f"CC{a}-M{m}" for a in range(4) for m in range(1, 9)]   # Arc 0-3 IDs and order pinned
    for _ in range(2):
        for course in (cc, other[0], cc, other[1]):
            set_active_course(course)
            path = [a.id for a in get_learning_path(course)]
            assert (course.id == "cognitive_computing") == any(i.startswith("CC3-") for i in path)
            assert len(path) == sizes[course.id]
    for c in other:
        assert p.load_course_artifact(kit.SHARED_BACKEND, c.id, J.ARTIFACT_KEY) is None
    assert p.load_course_artifact(kit.SHARED_BACKEND, "cognitive_computing", "cc2_associative_memory_journal") is None


def test_figure_axes_with_numeric_looking_labels_stay_categorical():
    """The Arc 2 browser defect (numeric-looking labels parsed as numbers) must not recur: step labels '1','2','3' stay categories."""
    for fig in (F.comparison_figure(M.compare(SC, *S.TRANSFER_PAIR), "c"), F.linked_figure(M.forward(VC, S.VECTOR_SEQ), "l"), F.lanes_figure(M.forward(SC, S.CANON_SEQ), "x")):
        axes = [a for a in fig.select_xaxes()]
        assert axes and all(a.type == "category" for a in axes)
