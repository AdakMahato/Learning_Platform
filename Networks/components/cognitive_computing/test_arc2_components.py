"""Arc 2 figure-data, component and learner-flow tests. Figure tests assert on the numbers and labels a figure draws (compared with the
engines and the independent oracle); component tests drive real widgets through Streamlit's AppTest; the learner-flow test plays all eight
missions through the real Mission Engine with genuine widget events. This is headless testing - it is not browser QA."""

from __future__ import annotations

import json

import pytest

from components.cognitive_computing import cc2_boltzmann_model as bm
from components.cognitive_computing import cc2_figures as F
from components.cognitive_computing import cc2_gates as G
from components.cognitive_computing import cc2_hopfield_model as hm
from components.cognitive_computing import cc2_journal as J
from components.cognitive_computing import cc2_reference as ref
from components.cognitive_computing import cc2_scenarios as S
from components.cognitive_computing import test_arc2_support as kit

W4 = hm.hebbian_weights([S.XI4])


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


def metrics(at) -> dict:
    return {e.label: e.value for e in at.metric}


def comp(name, mode, view, iid="t", **kw):
    return kit.new_component(name, {"mode": mode, "view": view, "instance_id": iid}, durable=kw.get("durable", True))


# --- figure data: grid, matrix, graph ------------------------------------------------------------------------------------------------------------------------

def test_matrix_figure_values_and_labels_equal_the_engine_matrix():
    d = F.matrix_data(W4, selected=(1, 3))
    assert d["z"] == [list(r) for r in W4] and d["partner"] == (3, 1)
    assert d["text"][0][1] == "+0.25" and d["text"][0][2] == "-0.25" and d["text"][0][0] == "0"
    fig = F.matrix_figure(W4, selected=(1, 3))
    assert [list(r) for r in fig.data[0].z] == [list(r) for r in W4] and list(fig.data[0].x) == [1, 2, 3, 4]
    assert "symmetric partner" in fig.layout.title.text and "unit i" in fig.layout.yaxis.title.text and "unit j" in fig.layout.xaxis.title.text
    assert [list(r) for r in F.matrix_figure(W4).data[0].text] == d["text"]


def test_glyph_grid_shows_the_current_state_and_never_leaks_the_target():
    cue = S.GLYPH_CUE_BIPOLAR
    d = F.glyph_data(cue, 5)
    assert d["damaged"] is None and not any(c["damaged"] for c in d["cells"]) and len(d["cells"]) == 25
    fig = F.glyph_figure(cue, 5, "x")
    assert "✱" not in fig_text(fig) and not fig.layout.shapes
    assert [c["text"] for c in d["cells"]] == ["+1" if v > 0 else "−1" for v in cue]
    shown = F.glyph_data(cue, 5, S.GLYPH_TARGET_BIPOLAR)
    assert shown["damaged"] == len(S.GLYPH_FLIPS) == sum(c["damaged"] for c in shown["cells"])
    for (r, c) in S.GLYPH_FLIPS:
        assert next(x for x in shown["cells"] if (x["row"], x["col"]) == (r, c))["damaged"]
    assert "✱" in fig_text(F.glyph_figure(cue, 5, "x", S.GLYPH_TARGET_BIPOLAR)) and len(F.glyph_figure(cue, 5, "x", S.GLYPH_TARGET_BIPOLAR).layout.shapes) == 4
    with pytest.raises(ValueError):
        F.glyph_data(cue, 4)


def test_unit_graph_contributions_equal_the_local_field():
    d = F.unit_graph_data(W4, S.CUE4, 2)
    assert d["field"] == pytest.approx(0.75) == pytest.approx(sum(t["product"] for t in d["terms"]))
    assert [t["product"] for t in d["terms"]] == [0.25, 0.25, 0.25] and sum(e["active"] for e in d["edges"]) == 3 and len(d["edges"]) == 6
    assert F.unit_graph_data(W4, S.CUE4)["field"] is None
    assert "−1" in fig_text(F.unit_graph_figure(W4, S.CUE4, 2))


# --- figure data: trace, terms, state space -------------------------------------------------------------------------------------------------------------------

def test_trace_figure_points_equal_the_engine_trace_step_by_step():
    run = hm.run_trace(W4, S.CUE4, S.SCHEDULE4)
    d = F.trace_data(run)
    assert [r["step"] for r in d["rows"]] == [0, 1, 2, 3, 4] and d["energies"] == pytest.approx(list(ref.ENERGY_CHAIN))
    for row, (unit, h, new, after) in zip(d["rows"][1:], ref.HAND_ASYNC_TRACE):
        assert row["unit"] == unit and row["field"] == pytest.approx(h) and row["state"] == after
    assert d["rows"][1]["changed"] is True and not any(r["changed"] for r in d["rows"][2:])
    fig = F.trace_figure(run)
    assert list(fig.data[0].y) == pytest.approx(list(ref.ENERGY_CHAIN)) and "flipped" in fig.data[0].text[1] and "unchanged" in fig.data[0].text[2]
    assert "energy" in fig.layout.yaxis.title.text.lower() and "update" in fig.layout.xaxis.title.text.lower()


def test_trace_figure_marks_a_held_tie():
    run = hm.run_trace(S.TIE_W, S.TIE_STATE, [1])
    assert "held (h = 0)" in F.trace_figure(run).data[0].text[1] and F.trace_data(run)["rows"][1]["tie"] is True


def test_energy_terms_figure_values_sum_to_minus_the_energy():
    for s in (S.XI4, S.CUE4):
        d = F.terms_data(W4, s)
        assert d["sum"] == pytest.approx(-d["energy"]) == pytest.approx(-ref.ref_energy(ref.W4, s)) and len(d["values"]) == 6
    assert F.terms_data(W4, S.XI4)["values"] == [0.25] * 6 and sum(F.terms_data(W4, S.CUE4)["values"]) == pytest.approx(0.0)
    assert list(F.terms_figure(W4, S.XI4).data[0].y) == [0.25] * 6


def test_state_space_view_has_all_16_states_with_engine_energies_and_marked_attractors():
    d = F.state_space_data(W4, [S.XI4])
    assert d["n_states"] == 16 and len({r["state"] for r in d["rows"]}) == 16
    for r in d["rows"]:
        assert r["energy"] == pytest.approx(ref.ref_four_energy(r["state"])) and r["stable"] == (r["state"] in (S.XI4, tuple(-v for v in S.XI4)))
    assert {r["kind"] for r in d["rows"] if r["stable"]} == {"stored pattern", "inverse of a stored pattern"}
    fig = F.state_space_figure(W4, [S.XI4], selected=S.XI4)
    assert len(fig.data[0].x) == 16 and sorted(fig.data[0].y) == sorted(ref.ref_four_energy(s) for s in hm.enumerate_states(4))
    assert sum(1 for t in fig.data[0].text if "stable" in t) == 2 and "stable" in fig.layout.title.text and fig.data[0].marker.pattern.shape.count("/") == 2


def test_endpoint_figure_counts_match_the_engine():
    W, pats = S.memory_weights("alpha_beta_gamma"), S.memory_patterns("alpha_beta_gamma")
    cues = [(f"{n}-{u}", S.corrupt(S.PATTERNS8[n], (u,))) for n in S.MEMORY_SETS["alpha_beta_gamma"] for u in range(1, 9)]
    d = F.endpoint_data(W, pats, S.SCHEDULES8["forward"], cues)
    assert sum(d["counts"].values()) == len(cues) == 24 and d["counts"] == {k: sum(1 for r in d["rows"] if r["kind"] == k) for k in ("stored", "inverse", "other")}
    assert list(F.endpoint_figure(d["counts"]).data[0].y) == [d["counts"]["stored"], d["counts"]["inverse"], d["counts"]["other"]]


# --- figure data: Boltzmann -----------------------------------------------------------------------------------------------------------------------------------

def test_distribution_figure_uses_exact_probabilities_and_reports_z_and_normalisation():
    for T in (0.5, 1.0, 2.0):
        d = bm.distribution(S.BM_W, S.BM_B, T)
        v = F.distribution_data(d)
        assert v["P"] == pytest.approx(list(ref.BM_P[T]), abs=1e-10) and v["sum_P"] == pytest.approx(1.0) and v["Z"] == pytest.approx(ref.BM_Z[T], rel=1e-10)
        fig = F.distribution_figure(d)
        assert list(fig.data[1].y) == pytest.approx(list(ref.BM_P[T]), abs=1e-10) and list(fig.data[0].y) == pytest.approx([ref.BM_ENERGY[l] for l in ref.BM_LABELS])
        assert f"T = {T:g}" in fig_text(fig) and f"{v['Z']:.4f}" in fig.layout.title.text


def test_changing_the_temperature_changes_probabilities_but_not_energies_in_the_figures():
    a, b = F.distribution_figure(bm.distribution(T=0.5)), F.distribution_figure(bm.distribution(T=2.0))
    assert list(a.data[0].y) == list(b.data[0].y) and list(a.data[1].y) != list(b.data[1].y)
    t = F.temperature_data({T: bm.distribution(T=T) for T in S.BM_TEMPS})
    assert t["T"] == [0.5, 1.0, 2.0] and all(sum(p) == pytest.approx(1.0) for p in t["P"].values()) and t["P"][0.5][7] > t["P"][1.0][7] > t["P"][2.0][7]
    fig = F.temperature_figure({T: bm.distribution(T=T) for T in S.BM_TEMPS})
    assert [tr.name for tr in fig.data] == ["T = 0.5", "T = 1", "T = 2"] and len({tr.marker.pattern.shape for tr in fig.data}) == 3


def test_sample_histogram_matches_the_sample_counts_and_is_labelled_as_a_sample():
    d = bm.distribution()
    run = bm.gibbs_sample(n_samples=250, seed=5)
    sm = bm.sampling_summary(run["samples"], d)
    v = F.sample_data(sm)
    assert sum(v["counts"]) == 250 and v["freq"] == pytest.approx([c / 250 for c in v["counts"]]) and v["exact"] == pytest.approx(d["P"])
    fig = F.sample_figure(sm)
    assert "exact" in fig.data[0].name and "sample" in fig.data[1].name and "n = 250" in fig.data[1].name
    assert list(fig.data[1].y) == pytest.approx(v["freq"]) and list(fig.data[0].y) == pytest.approx(d["P"])
    assert F.sample_trace_data(run)["states"][:3] == ["".join(map(str, s)) for s in run["samples"][:3]]


def test_display_rounding_does_not_feed_back_into_engine_values():
    d = bm.distribution()
    before = list(d["P"])
    F.distribution_figure(d)
    F.temperature_figure({1.0: d})
    assert d["P"] == before and any(abs(p - round(p, 4)) > 1e-7 for p in d["P"])           # the engine keeps full precision


def test_invalid_input_never_renders_as_zero():
    with pytest.raises(Exception):
        F.glyph_data((1, 0, -1, 1), 2)
    with pytest.raises(Exception):
        F.matrix_data(((0, 1), (2, 0)))


# --- component interactions ---------------------------------------------------------------------------------------------------------------------------------------

def test_every_component_shows_the_synthetic_data_banner_and_unknown_views_error():
    for name, mode, view in (("cc2_memory_lab", "weight_matrix", "matrix"), ("cc2_energy_lab", "energy_calculation", "define"), ("cc2_boltzmann_lab", "distribution", "explorer"),
                             ("cc2_handover_lab", "comparison", "configure")):
        at = comp(name, mode, view)
        assert not at.exception and "synthetic" in texts(at)
    bad = comp("cc2_memory_lab", "weight_matrix", "nope")
    assert [e.value for e in bad.error] and "Unknown cc2_memory_lab" in bad.error[0].value


def test_temperature_slider_changes_the_exact_probabilities_shown():
    at = comp("cc2_boltzmann_lab", "distribution", "explorer")
    assert metrics(at)["P(111)"] == f"{bm.probability_of((1, 1, 1), T=1.0):.4f}"
    for T in (0.5, 2.0, 3.0):
        at.slider(key="t__T").set_value(T).run()
        m = metrics(at)
        d = bm.distribution(S.BM_W, S.BM_B, T)
        assert m["P(111)"] == f"{d['P'][7]:.4f}" and m["Z"] == f"{d['Z']:.4f}"
        assert specs(at) and [round(y, 6) for y in specs(at)[0]["data"][1]["y"]] == [round(p, 6) for p in d["P"]]
        assert specs(at)[0]["data"][0]["y"] == pytest.approx([bm.energy(s) for s in bm.enumerate_states(3)])          # energies do not depend on T
    assert at.session_state["_complete"] is True


def test_conditional_probability_explorer_follows_the_engine():
    at = comp("cc2_boltzmann_lab", "conditional_probability", "explore")
    at.radio(key="t__o2").set_value(1).run()
    at.radio(key="t__o3").set_value(1).run()
    for T in (1.0, 0.5, 2.0):
        at.slider(key="t__T").set_value(T).run()
        want = bm.conditional_one(1, (0, 1, 1), T=T)["p_one"]
        assert f"{want:.4f}" in texts(at)


def test_sampling_is_explicit_and_reproducible_and_exact_is_independent_of_the_seed():
    at = comp("cc2_boltzmann_lab", "sampling", "compare")
    assert not specs(at) and at.session_state["_complete"] is False                       # nothing runs until the button is pressed
    at.button(key="t__run").click().run()
    first = specs(at)[0]["data"][1]["y"]
    exact = specs(at)[0]["data"][0]["y"]
    at.button(key="t__run").click().run()
    assert specs(at)[0]["data"][1]["y"] == first                                          # same seed and settings: identical sample
    at.number_input(key="t__seed").set_value(7).run()
    at.button(key="t__run").click().run()
    assert specs(at)[0]["data"][0]["y"] == exact and specs(at)[0]["data"][1]["y"] != first
    run = bm.gibbs_sample(S.BM_W, S.BM_B, 1.0, 7, 500)
    assert specs(at)[0]["data"][1]["y"] == pytest.approx([c / 500 for c in bm.sampling_summary(run["samples"], bm.distribution())["counts"].values()])
    assert "repeatable" in texts(at) and at.session_state["_complete"] is True


def test_matrix_selection_highlights_the_symmetric_partner_and_changing_the_pattern_changes_the_matrix():
    at = comp("cc2_memory_lab", "weight_matrix", "matrix")
    at.selectbox(key="t__i").set_value(1).run()
    at.selectbox(key="t__j").set_value(3).run()
    assert "w13 = -0.25" in texts(at) and "w31 = -0.25" in texts(at)
    ed = comp("cc2_memory_lab", "weight_matrix", "edit")
    base = specs(ed)[0]["data"][0]["z"]
    assert base == [list(r) for r in W4]
    ed.checkbox(key="t__u1").set_value(False).run()
    flipped = hm.hebbian_weights([(-1, 1, -1, -1)])
    assert specs(ed)[0]["data"][0]["z"] == [list(r) for r in flipped] and "of the 6 distinct weights differ" in texts(ed)
    ed.button(key="t__reset").click().run()
    assert specs(ed)[0]["data"][0]["z"] == base


def test_update_order_changes_the_trace_and_each_step_agrees_with_the_engine():
    at = comp("cc2_memory_lab", "hopfield_trace", "order")
    for key in ("2134", "1234", "4321"):
        at.radio(key="t__sched").set_value(key).run()
        run = hm.run_trace(W4, S.CUE4, S.SCHEDULES4[key])
        ys = specs(at)[0]["data"][0]["y"]
        assert ys == pytest.approx(run["energies"]) and f"{run['steps'][0]['unit']}" in str(at.dataframe[0].value["unit"].tolist()[0])
        assert at.dataframe[0].value["state after"].tolist() == [" ".join("+1" if v > 0 else "−1" for v in r["state_after"]) for r in run["steps"]]
    assert at.session_state["_complete"] is True


def test_field_view_shows_every_contribution_and_the_tie_rule_is_stated():
    at = comp("cc2_memory_lab", "hopfield_trace", "field")
    t = texts(at)
    assert "h2" in t and "+0.75" in t and "not a probability" in t
    tie = comp("cc2_memory_lab", "hopfield_trace", "tie")
    assert "keep the current state if h = 0" in texts(tie)


def test_commit_applies_one_unit_only():
    at = comp("cc2_memory_lab", "hopfield_trace", "commit")
    assert at.session_state["_complete"] is False
    at.button(key="t__apply").click().run()
    flat = {r["quantity"]: r["value"] for r in at.dataframe[0].value.to_dict("records")}
    assert flat["selected unit"] == "2" or flat["selected unit"] == 2
    assert flat["before"] == "+1 −1 −1 −1" and flat["after"] == "+1 +1 −1 −1" and at.session_state["_complete"] is True


def test_the_reveal_waits_for_a_committed_prediction_and_shows_the_real_outcome():
    at = comp("cc2_memory_lab", "pattern_recovery", "reveal")
    assert "Commit your prediction" in texts(at) and at.session_state["_complete"] is False and not specs(at)
    p = comp("cc2_memory_lab", "pattern_recovery", "predict", iid="p")
    kit.fill_gate(p, "p", "m1_predict", {"prediction": "other"})
    again = comp("cc2_memory_lab", "pattern_recovery", "reveal")
    assert "You predicted" in texts(again) and "recovered the original exactly" in texts(again) and specs(again)
    again.select_slider(key="t__n").set_value(4).run()
    assert "distance to the original: 0" in str(specs(again)[0]["layout"]["title"]) and again.session_state["_complete"] is True


def test_the_cue_views_never_reveal_which_cells_are_damaged():
    for view in ("archive", "inspect", "predict"):
        at = comp("cc2_memory_lab", "pattern_recovery", view)
        assert "✱" not in json.dumps(specs(at)) and not any(s["layout"].get("shapes") for s in specs(at) if view != "inspect"), view


def test_gates_stay_blocked_until_valid_evidence_is_submitted():
    at = comp("cc2_energy_lab", "energy_calculation", "target")
    assert at.session_state["_complete"] is False
    at.button(key="t__check").click().run()
    assert at.session_state["_complete"] is False
    kit.fill_gate(at, "t", "m4_target", dict(ref.GATE_SHEETS["m4_target"], E=1.5))
    assert at.session_state["_complete"] is False and any("NEGATIVE" in w.value for w in at.warning)
    kit.fill_gate(at, "t", "m4_target", ref.GATE_SHEETS["m4_target"])
    assert at.session_state["_complete"] is True and specs(at)                               # the term figure appears only after the gate passes


def test_the_energy_gate_does_not_show_its_answer_before_it_is_passed():
    at = comp("cc2_energy_lab", "energy_calculation", "target")
    assert not specs(at) and "-1.50" not in texts(at) and "1.5" not in " ".join(str(r) for r in at.dataframe[0].value.to_dict("records"))


def test_wrong_feedback_in_the_ui_does_not_reveal_the_answer_and_hints_arrive_in_steps():
    at = comp("cc2_boltzmann_lab", "distribution", "normalize")
    for attempt in (1, 2, 3):
        kit.fill_gate(at, "t", "m6_norm", {"q": 1.0, "Z": 5.0, "P": 0.5, "sumP": 2.0})
        shown = " ".join(w.value for w in at.warning)
        assert "13.98" not in shown and "4.05" not in shown and "0.29" not in shown
        assert len([i for i in at.info if "💡" in str(i.icon) or "energies are" in i.value]) == (0 if attempt == 1 else 1)
    assert at.toggle(key="t__worked") is not None


def test_the_capstone_requires_a_recorded_configuration_before_the_gates_can_pass():
    at = comp("cc2_handover_lab", "comparison", "execute")
    assert "Record a configuration" in texts(at)
    lim = comp("cc2_handover_lab", "comparison", "limit")
    assert "Record a configuration" in texts(lim)
    cmp_ = comp("cc2_handover_lab", "comparison", "compare")
    assert not [s for s in specs(cmp_)] and "Record your sampling settings" in texts(cmp_)


def test_configure_records_into_the_journal_and_survives_a_new_session():
    at = comp("cc2_handover_lab", "comparison", "configure", iid="cfg")
    kit._solve_handover(at, "cfg", "comparison", "configure")
    assert at.session_state["_complete"] is True
    fresh = comp("cc2_handover_lab", "comparison", "execute", iid="x")
    assert specs(fresh) and "Your run" in str(specs(fresh)[0]["layout"]["title"])


# --- learner flow, isolation and persistence ---------------------------------------------------------------------------------------------------------------------

def test_all_eight_missions_play_through_the_real_mission_engine_and_commit_the_journal():
    at = kit.new_mission("CC2-M1")
    for i in range(1, 9):
        mid = f"CC2-M{i}"
        if i > 1:
            kit.goto(at, mid)
        played = kit.play_mission(at, mid)
        assert played[-1]["type"] == "completion" and not at.exception, mid
    keys = [k for k in kit.SHARED_BACKEND._data if "cc2_associative_memory_journal" in k]
    assert len(keys) == 1
    stored = json.loads(kit.SHARED_BACKEND._data[keys[0]])["data"]
    assert stored["gate_evidence"].keys() == G.GATES.keys()
    j, _ = J.normalize(stored)
    assert j["current_stage"] == J.STAGE_BASELINE and all(J.arc_checks(j).values())


def test_next_is_blocked_on_every_interactive_stage_until_it_is_completed():
    at = kit.new_mission("CC2-M3")
    for idx in range(0, 3):                                               # first stages: load (needs a choice), field (needs 2 units), predict (needs the gate)
        assert kit.next_is_disabled(at, "CC2-M3")
        kit.solve_current_stage(at, "CC2-M3")
        kit.click_next(at, "CC2-M3")


def test_course_isolation_a_b_a_b():
    from core import persistence as p
    from core.course_context import set_active_course
    from core.course_loader import discover_courses, load_course
    from core.learning_path import get_learning_path
    j = kit.build_complete_journal()
    p.save_course_artifact(kit.SHARED_BACKEND, "cognitive_computing", J.ARTIFACT_KEY, j)
    cc, other = load_course("cognitive_computing"), [c for c in discover_courses() if c.id != "cognitive_computing"]
    sizes = {c.id: len(get_learning_path(c)) for c in discover_courses()}
    for _ in range(2):
        for course in (cc, other[0], cc, other[1]):
            set_active_course(course)
            path = [a.id for a in get_learning_path(course)]
            assert (course.id == "cognitive_computing") == any(i.startswith("CC2-") for i in path)
            assert len(path) == sizes[course.id]
    for c in other:
        assert p.load_course_artifact(kit.SHARED_BACKEND, c.id, J.ARTIFACT_KEY) is None
    assert p.load_course_artifact(kit.SHARED_BACKEND, "cognitive_computing", "cc1_feedforward_model_card") is None


def test_state_labels_are_drawn_on_a_categorical_axis_not_parsed_as_numbers():
    """Regression for a defect found in the real browser: "000".."111" were read as integers and plotted at x = 0, 1, 10, 11, 100, ..."""
    d = bm.distribution()
    run = bm.gibbs_sample(n_samples=50, seed=1)
    for fig in (F.distribution_figure(d), F.temperature_figure({1.0: d}), F.sample_figure(bm.sampling_summary(run["samples"], d))):
        axes = list(fig.select_xaxes())
        assert all(a.type == "category" and list(a.categoryarray) == list(ref.BM_LABELS) for a in axes)
