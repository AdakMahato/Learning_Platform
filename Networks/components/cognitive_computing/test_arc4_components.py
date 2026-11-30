"""Arc 4 figure-data, component and learner-flow tests. Figure tests assert on the numbers and labels a figure draws (compared with the engine and the independent
oracle); component tests drive real widgets through Streamlit's AppTest; the learner-flow test plays all eight missions through the real Mission Engine with
genuine widget events. This is headless testing - it is not browser QA."""

from __future__ import annotations

import json

import numpy as np
import pytest

from components.cognitive_computing import cc4_cascade_model as M
from components.cognitive_computing import cc4_figures as F
from components.cognitive_computing import cc4_gates as G
from components.cognitive_computing import cc4_journal as J
from components.cognitive_computing import cc4_reference as ref
from components.cognitive_computing import cc4_scenarios as S
from components.cognitive_computing import test_arc4_support as kit

K = G.K()
D, B = K.D, K.B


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


def comp(name, mode, view, iid="t", durable=True):
    return kit.new_component(name, {"mode": mode, "view": view, "instance_id": iid}, durable=durable)


# --- figure data: baseline and residuals ---------------------------------------------------------------------------------------------------------------------------

def test_bench_data_equals_the_engine_rows_and_hides_targets_until_revealed():
    d = F.bench_data(D, B, True)
    rows = M.rows(B, D)
    assert [p["id"] for p in d["points"]] == D["ids"] and [p["t"] for p in d["points"]] == D["t"] and [p["split"] for p in d["points"]] == D["split"]
    assert [p["score"] for p in d["points"]] == pytest.approx([r["score"] for r in rows]) and d["line"]["y"] == pytest.approx([ref.BETA0_F + ref.BETA1_F * x for x in F.GRID])
    hidden = F.bench_data(D, None, False)
    assert all(p["t"] is None for p in hidden["points"]) and hidden["line"] is None
    fig = F.bench_figure(D, B, True, show_threshold=True)
    names = [t.name for t in fig.data]
    assert any("training" in n and "target 1" in n for n in names) and any("validation" in n for n in names)
    assert {t.marker.symbol for t in fig.data if t.mode == "markers" and "·" in (t.name or "")} == {"circle", "diamond"}      # shape, not only colour, separates the splits
    assert fig.layout.shapes and any("0.5" in a.text for a in fig.layout.annotations)


def test_hidden_target_figure_never_plots_the_labels():
    fig = F.bench_figure(D, None, reveal=False)
    ys = [y for t in fig.data for y in (t.y or [])]
    assert set(ys) == {0.0} and all("target hidden" in (t.name or "") for t in fig.data)


def test_residual_stems_equal_target_minus_score_and_muting_hides_them():
    d = F.residual_data(D, B, "r04", (-0.8, -0.5))
    for r, t, i in zip(d["rows"], D["t"], range(21)):
        assert r["residual"] == pytest.approx(t - (ref.BETA0_F + ref.BETA1_F * D["x"][i]), abs=1e-12)
    assert d["in_region"] == ["r02", "r03", "r04", "r05"]
    fig = F.residual_figure(D, B, "r04")
    pts = [t for t in fig.data if t.mode == "markers" and t.name in ("training", "validation")]
    assert sorted(y for t in pts for y in t.y) == pytest.approx(sorted(r["residual"] for r in d["rows"]))
    muted = F.residual_figure(D, B, muted=True)
    assert all(y == 0 for t in muted.data if t.mode == "markers" for y in (t.y or []))


def test_squares_figure_and_mse_match_the_oracle():
    d = F.squares_data(D, B, list(G.SQ_ROWS))
    x, t, _tr, _va = ref.ref_dataset()
    want = [(t[i] - (ref.BETA0_F + ref.BETA1_F * x[i])) ** 2 for i in (x.index(-0.6), x.index(0.0), x.index(0.4), x.index(0.6))]
    assert d["squares"] == pytest.approx(want) and d["mse"] == pytest.approx(sum(want) / 4)
    assert F.squares_figure(D, B, list(G.SQ_ROWS)).layout.xaxis.type == "category"


# --- figure data: candidates ---------------------------------------------------------------------------------------------------------------------------------------

def test_candidate_activation_and_residual_align_by_stable_sample_id():
    pool = K.pools[0]
    c = M.candidate_by_id(pool, pool["winner"])
    d = F.alignment_data(c, pool)
    assert d["ids"] == [f"r{i:02d}" for i in D["train"]] and len(d["v"]) == len(d["e"]) == 11
    assert d["e"] == pytest.approx([D["t"][i] - (ref.BETA0_F + ref.BETA1_F * D["x"][i]) for i in D["train"]])
    assert d["v"] == pytest.approx([c["activation"][i] for i in D["train"]])
    fig = F.alignment_figure(c, pool)
    assert fig.layout.xaxis.type == "category" and list(fig.data[0].x) == d["ids"] and list(fig.data[1].x) == d["ids"]


def test_cov_figure_shows_the_four_row_calculation():
    t = M.cov_table(S.FOUR_ROW_V, S.FOUR_ROW_E)
    d = F.cov_data(t)
    assert d["products"] == [0.5] * 4 and d["sum"] == 2.0 and d["score"] == 2.0 and d["labels"] == ["row 1", "row 2", "row 3", "row 4"]
    fig = F.cov_figure(t)
    assert list(fig.data[0].y) == [0.5] * 4 and fig.layout.xaxis.type == "category" and "S = |sum| = 2.0000" in fig.layout.annotations[0].text


def test_arena_cards_equal_the_pool_and_are_categorical_by_id_when_ranked():
    pool = K.pools[0]
    d = F.arena_data(pool)
    assert [c["id"] for c in d["cards"]] == pool["ranking"] and d["unchanged"] and len(d["cards"]) == 6
    assert [c["rank"] for c in d["cards"]] == list(range(1, 7)) and [round(c["score"], S.TIE_DECIMALS) for c in d["cards"]] == sorted((round(c["score"], S.TIE_DECIMALS) for c in d["cards"]), reverse=True)
    fig = F.arena_figure(pool, D)
    assert len(fig.data) == 6 and all("S=" in a.text for a in fig.layout.annotations)
    hidden = F.arena_figure(pool, D, hide_scores=True)
    assert [a.text for a in hidden.layout.annotations] == [f"C{i}" for i in range(1, 7)]
    bars = F.score_bars_data(pool)
    assert bars["ids"] == pool["ranking"] and [round(s, S.TIE_DECIMALS) for s in bars["scores"]] == sorted((round(s, S.TIE_DECIMALS) for s in bars["scores"]), reverse=True) and F.score_bars_figure(pool).layout.yaxis.type == "category"


def test_auditioning_does_not_change_the_cascade_graph_or_predictions():
    before = F.cascade_data(B, D)
    pool = M.audition(B, D)
    assert F.cascade_data(B, D) == before and pool["predictions_unchanged"]
    assert F.bench_data(D, B)["line"]["y"] == F.bench_data(D, B)["line"]["y"]


# --- figure data: the cascade graph --------------------------------------------------------------------------------------------------------------------------------

def test_cascade_graph_topology_equals_the_model_and_installing_adds_exactly_one_unit():
    run = M.grow(D, None, M.GrowthConfig(max_units=3, patience=6, error_target=0.0))
    prev = None
    for s in run["snapshots"]:
        m = s["model"]
        d = F.cascade_data(m, D)
        k = m["units"]
        assert [n["id"] for n in d["nodes"]] == ["x"] + [u["id"] for u in m["hidden"]] + ["output"]
        frozen = [e for e in d["edges"] if e["kind"] == "frozen_incoming"]
        assert len(frozen) == sum(len(u["w"]) for u in m["hidden"]) == k * (k + 1) // 2
        assert {e["target"] for e in frozen} == {u["id"] for u in m["hidden"]}
        outs = [e for e in d["edges"] if e["kind"] == "output_refit"]
        assert [e["source"] for e in outs] == ["x"] + [u["id"] for u in m["hidden"]] and [e["weight"] for e in outs] == m["beta"][1:]
        if prev is not None:
            assert len(d["nodes"]) == len(prev["nodes"]) + 1
        prev = d
    cand = K.win[1]
    d = F.cascade_data(K.sn[1]["model"], D, cand)
    assert [e["weight"] for e in d["edges"] if e["kind"] == "candidate_incoming"] == cand["w"] and any(n["kind"] == "candidate" for n in d["nodes"])


def test_cascade_edge_styles_differ_by_line_pattern_and_legend_text_not_colour_alone():
    fig = F.cascade_figure(K.sn[1]["model"], D, K.win[1])
    dashes = {t.name: t.line.dash for t in fig.data if t.name and "(" in t.name}
    assert dashes["frozen incoming (solid, thick)"] == "solid" and dashes["candidate incoming, trainable (dashed)"] == "dash" and dashes["output connection, refittable (dotted)"] == "dot"
    neutral = F.cascade_figure(K.sn[1]["model"], D, neutral=True)
    assert {t.line.dash for t in neutral.data if t.mode and "lines" in t.mode} == {"solid"}


def test_cascade_edge_weight_labels_are_legible_size():
    fig = F.cascade_figure(K.sn[1]["model"], D, K.win[1])
    sizes = [t.textfont.size for t in fig.data if t.mode and "text" in t.mode and "lines" in t.mode]
    assert sizes and min(sizes) >= 12


def test_cascade_node_values_for_a_selected_row_equal_the_engine():
    m = K.sn[2]["model"]
    d = F.cascade_data(m, D, row="r06")
    sig = M.signals(m["hidden"], np.asarray([-0.4]))[0]
    vals = {n["id"]: n["value"] for n in d["nodes"]}
    assert vals["x"] == pytest.approx(-0.4) and vals["H1"] == pytest.approx(sig[1]) and vals["H2"] == pytest.approx(sig[2])
    assert vals["output"] == pytest.approx(float(M.predict(m, [-0.4])[0]))
    e = next(e for e in d["edges"] if e["kind"] == "output_refit" and e["source"] == "H1")
    assert e["contribution"] == pytest.approx(m["beta"][2] * sig[1])


# --- figure data: growth, complexity, stopping, failures -----------------------------------------------------------------------------------------------------------

def test_growth_figure_metrics_and_snapshots_belong_together():
    run = K.run
    d = F.growth_data(run, 2)
    assert d["units"] == list(range(7)) and d["train_mse"] == [s["train_mse"] for s in run["snapshots"]] and d["val_mse"] == [s["val_mse"] for s in run["snapshots"]]
    assert d["best"] == run["best_index"] == 3 and d["complexity"] == [2, 5, 9, 14, 20, 27, 35] and d["auditions"] == [0, 1, 2, 3, 4, 5]
    for i, s in enumerate(run["snapshots"]):                                           # the metrics of snapshot i are recomputed from snapshot i's own model
        assert s["train_mse"] == pytest.approx(M.mse(s["model"], D, "train")) and s["val_mse"] == pytest.approx(M.mse(s["model"], D, "val"))
    fig = F.growth_figure(run, 2)
    names = [t.name for t in fig.data]
    assert "training MSE" in names and "validation MSE" in names and "best validation checkpoint" in names and any("stopped" in a.text for a in fig.layout.annotations)
    star = next(t for t in fig.data if t.name == "best validation checkpoint")
    assert list(star.x) == [3] and list(star.y) == [pytest.approx(run["snapshots"][3]["val_mse"])]


def test_complexity_and_coefficient_figures():
    d = F.complexity_data(K.run)
    assert d["complexity"] == [s["complexity"] for s in K.run["snapshots"]]
    c = F.coef_data([("1 unit", K.sn[1]["model"]), ("2 units", K.sn[2]["model"])])
    assert c["columns"] == ["1", "x", "H1", "H2"] and c["series"][0]["values"] == K.sn[1]["model"]["beta"] + [None] and c["series"][1]["values"] == K.sn[2]["model"]["beta"]
    assert F.coef_figure([("a", K.sn[1]["model"])]).layout.xaxis.type == "category"


def test_stopping_figure_compares_two_real_runs():
    strict, perm = M.grow(D, None, M.GrowthConfig(**S.STRICT)), M.grow(D, None, M.GrowthConfig(**S.PERMISSIVE))
    d = F.stopping_data({"strict": strict, "permissive": perm})
    assert d["strict"]["stop_reason"] == "patience" and d["permissive"]["stop_reason"] == "max_units" and len(d["strict"]["units"]) == 3 and len(d["permissive"]["units"]) == 7
    assert len(F.stopping_figure({"strict": strict, "permissive": perm}).data) == 6


def test_score_gain_and_validation_change_are_plotted_as_three_separate_panels():
    m1 = K.sn[1]["model"]
    trials = [M.trial_install(m1, D, c) for c in sorted(K.pools[1]["candidates"], key=lambda c: c["rank"])[:3]]
    d = F.gains_data(trials)
    assert d["score"] == [t["score"] for t in trials] and d["train_improvement"] == [t["train_improvement"] for t in trials] and d["val_change"] == [t["val_change"] for t in trials]
    fig = F.gains_figure(trials)
    assert len(fig.data) == 3 and fig.layout.xaxis.type == "category" and len({tuple(t.y) for t in fig.data}) == 3


def test_fixed_layer_figure_is_a_different_topology_from_the_cascade():
    d = F.fixed_layer_data(3)
    assert d["fan_in"] == {"U1": 1, "U2": 1, "U3": 1} and len(d["edges"]) == 7
    assert not any(e["source"].startswith("U") and e["target"].startswith("U") for e in d["edges"])


def test_final_figure_overlays_the_baseline_and_the_chosen_model():
    d = F.final_data(D, B, K.sn[3]["model"])
    assert d["baseline"] == pytest.approx(M.predict(B, D["x"]).tolist()) and d["final"] == pytest.approx(M.predict(K.sn[3]["model"], D["x"]).tolist()) and d["units"] == 3


# --- components: controls cause genuine engine changes ---------------------------------------------------------------------------------------------------------

def test_pool_size_control_changes_the_pool_only_after_run_and_never_the_active_model():
    at = comp("cc4_candidate_lab", "audition", "run", "t_run")
    assert not [t for t in specs(at) if t["data"]] and "Press **Run audition**" in texts(at)
    at.slider(key="t_run__n").set_value(3).run()
    assert not specs(at)                                                               # moving the slider alone shows nothing: no stale or premature result
    at.button(key="t_run__run").click().run()
    assert "Active predictions unchanged" in texts(at) and "Last run: **3** candidates" in texts(at)
    arena = specs(at)[0]
    assert len([t for t in arena["data"] if t["type"] == "scatter"]) == 3
    at.slider(key="t_run__n").set_value(8).run()
    assert "Last run: **3** candidates" in texts(at)                                   # unchanged until the button is pressed again
    at.button(key="t_run__run").click().run()
    assert len([t for t in specs(at)[0]["data"] if t["type"] == "scatter"]) == 8


def test_rank_view_hides_scores_until_a_prediction_is_made():
    at = comp("cc4_candidate_lab", "audition", "rank", "t_rank")
    assert "S=" not in json.dumps(specs(at)[0]) and "Commit your prediction first" in texts(at)
    at.radio(key="t_rank__pred").set_value("C3").run()
    assert "You predicted **C3**" in texts(at) and "#1" in json.dumps(specs(at))


def test_install_is_an_explicit_action_adds_one_unit_and_freezes_it():
    at = comp("cc4_candidate_lab", "install", "install", "t_inst")
    assert "t_inst__check" not in [b.key for b in at.button] and "Install the winner" in [b.label for b in at.button]        # no gate to answer before the install action
    at.button(key="t_inst__do").click().run()
    assert "Installed H1" in texts(at) and "['1', 'x', 'H1']" in texts(at)
    kit.fill_gate(at, "t_inst", "m4_install", kit.sheet("m4_install"))
    assert at.session_state["_complete"] is True


def test_editing_a_frozen_weight_is_rejected_and_a_clone_leaves_the_original_unchanged():
    at = comp("cc4_candidate_lab", "install", "frozen", "t_fr")
    assert "Do both" in texts(at)
    at.number_input(key="t_fr__val").set_value(2.5)
    at.button(key="t_fr__try").click().run()
    assert "Rejected" in texts(at) and "frozen after installation" in texts(at)
    at.button(key="t_fr__clone").click().run()
    w = K.sn[1]["model"]["hidden"][0]["w"][0]
    assert "the original H1 still has" in texts(at) and f"{w:+.4f}" in texts(at)
    kit.fill_gate(at, "t_fr", "m4_frozen", kit.sheet("m4_frozen"))
    assert at.session_state["_complete"] is True


def test_stopping_controls_rerun_the_engine_and_change_the_stop_reason():
    at = comp("cc4_growth_lab", "stopping", "settings", "t_set")
    assert "stopped because" in texts(at).lower()
    base = texts(at)
    at.slider(key="t_set__mu").set_value(2).run()
    assert "maximum number of hidden units was reached" in texts(at) and texts(at) != base
    at.slider(key="t_set__mu").set_value(6).run()
    at.slider(key="t_set__pa").set_value(1).run()
    assert "had not improved" in texts(at)
    at.slider(key="t_set__pa").set_value(6).run()
    at.slider(key="t_set__et").set_value(0.1).run()
    assert "target was reached" in texts(at)


def test_rerun_shows_nothing_until_pressed_and_each_rerun_is_computed_for_its_settings():
    at = comp("cc4_growth_lab", "stopping", "rerun", "t_rr")
    assert "Last rerun" not in texts(at)
    at.slider(key="t_rr__mu").set_value(2).run()
    assert "Last rerun" not in texts(at)
    at.button(key="t_rr__go").click().run()
    assert "Last rerun: max 2" in texts(at) and "maximum number of hidden units was reached" in texts(at)


def test_replay_snapshot_slider_shows_that_snapshots_model():
    at = comp("cc4_growth_lab", "cascade", "replay", "t_rp")
    at.slider(key="t_rp__mx").set_value(5).run()
    at.slider(key="t_rp__snap").set_value(4).run()
    run = M.grow(D, None, M.GrowthConfig(max_units=5, patience=6, error_target=0.0))
    s = run["snapshots"][4]
    assert f"{s['train_mse']:.4f}" in texts(at) and f"{s['val_mse']:.4f}" in texts(at) and "Snapshot 4: 4 hidden units" in json.dumps(specs(at)[0])


def test_repair_gate_runs_the_engine_on_the_chosen_settings():
    at = comp("cc4_growth_lab", "failure", "repair", "t_rep")
    at.button(key="t_rep__check").click().run()
    assert at.session_state["_complete"] is False and "the flawed configuration is not repaired" in texts(at)
    kit.fill_gate(at, "t_rep", "m7_repair", {"max_units": 3, "patience": 3, "error_target": 0.0})
    assert at.session_state["_complete"] is True


def test_label_noise_view_leaves_the_canonical_dataset_unchanged():
    before = S.build_dataset()["t"]
    at = comp("cc4_growth_lab", "failure", "noise", "t_nz")
    assert not at.exception and S.build_dataset()["t"] == before == D["t"]
    assert S.build_dataset(S.NOISE_ID)["t"][10] == 1 and D["t"][10] == 0


def test_calculation_views_show_no_computed_result_before_the_gate_passes():
    for mode, view, cmp_, needles in (("bench", "beta0", "cc4_baseline_lab", ("4/11", "0.3636")), ("bench", "beta1", "cc4_baseline_lab", ("-0.0909", "−0.0909", "-1/11")),
                                      ("residual", "worked", "cc4_baseline_lab", ("0.4182", "0.5818")), ("audition", "four", "cc4_candidate_lab", ()), ("audition", "tanh", "cc4_candidate_lab", ("0.5005", "0.55"))):
        if mode == "audition" and view == "four":
            view = "four_row"
        at = comp(cmp_, mode, view, "t_x")
        assert not at.exception
        blob = texts(at)
        for n in needles:
            assert n not in blob, (view, n)
    at = comp("cc4_candidate_lab", "audition", "four_row", "t_f")
    assert "S = 2.0" not in texts(at) and not any("S = |sum|" in json.dumps(s) for s in specs(at))


def test_the_capstone_commit_is_blocked_until_the_evidence_exists():
    at = comp("cc4_handover_lab", "capstone", "commit", "k")
    kit.fill_gate(at, "k", "m8_commit", kit.sheet("m8_commit"))
    assert at.session_state["_complete"] is False and "Complete every earlier piece" in texts(at)


def test_capstone_dossier_and_export_after_a_committed_journal():
    jr = kit.build_complete_journal()
    from core import persistence as p
    p.save_course_artifact(kit.SHARED_BACKEND, "cognitive_computing", J.ARTIFACT_KEY, jr)
    at = comp("cc4_handover_lab", "capstone", "commit", "k")
    assert at.session_state["_complete"] is True and "Cascade growth dossier" in texts(at) and "arc4_growth_baseline" in texts(at)
    assert "Chosen model" in texts(at) and "Output coefficients of the best checkpoint" in texts(at)


def test_capstone_config_controls_change_the_recomputed_run():
    at = comp("cc4_handover_lab", "capstone", "config", "t_cfg")
    kit.fill_gate(at, "t_cfg", "m8_config", {"max_units": 2, "patience": 2, "error_target": 0.02, "why": "budget"})
    assert at.session_state["_complete"] is True
    stored = next(json.loads(v)["data"] for k, v in kit.SHARED_BACKEND._data.items() if "cc4_cascade_growth_journal" in k)
    assert stored["gate_evidence"]["m8_config"]["answers"]["max_units"] == 2.0
    at2 = comp("cc4_handover_lab", "capstone", "growth", "t_gr")
    assert "maximum 2 units" in texts(at2)
    assert len(G.cap_for(stored)["snapshots"]) == 3


# --- the whole arc through the real Mission Engine ------------------------------------------------------------------------------------------------------------------

def test_all_eight_missions_play_through_the_real_mission_engine_and_commit_the_journal():
    at = kit.new_mission("CC4-M1", durable=True)
    for i in range(1, 9):
        mid = f"CC4-M{i}"
        if i > 1:
            kit.goto(at, mid)
        played = kit.play_mission(at, mid)
        assert played[-1]["type"] == "completion" and not at.exception, mid
    keys = [k for k in kit.SHARED_BACKEND._data if "cc4_cascade_growth_journal" in k]
    assert len(keys) == 1
    stored = json.loads(kit.SHARED_BACKEND._data[keys[0]])["data"]
    assert stored["gate_evidence"].keys() == G.GATES.keys()
    jr, _ = J.normalize(stored)
    assert jr["current_stage"] == J.STAGE_BASELINE and all(J.arc_checks(jr).values())
    assert not [k for k in kit.SHARED_BACKEND._data if "cc3_temporal" in k or "cc2_associative" in k or "cc1_feedforward" in k or "aster_cognitive" in k]


def test_next_is_blocked_on_every_interactive_stage_until_it_is_completed():
    at = kit.new_mission("CC4-M3")
    for idx in range(0, 3):
        assert kit.next_is_disabled(at, "CC4-M3")
        kit.solve_current_stage(at, "CC4-M3")
        kit.click_next(at, "CC4-M3")


def test_course_isolation_a_b_a_b():
    from core import persistence as p
    from core.course_context import set_active_course
    from core.course_loader import discover_courses, load_course
    from core.learning_path import get_learning_path
    jr = kit.build_complete_journal()
    p.save_course_artifact(kit.SHARED_BACKEND, "cognitive_computing", J.ARTIFACT_KEY, jr)
    cc, other = load_course("cognitive_computing"), [c for c in discover_courses() if c.id != "cognitive_computing"]
    sizes = {c.id: len(get_learning_path(c)) for c in discover_courses()}
    assert sizes["cognitive_computing"] >= 40
    for _ in range(2):
        for course in (cc, other[0], cc, other[1]):
            set_active_course(course)
            path = [a.id for a in get_learning_path(course)]
            assert (course.id == "cognitive_computing") == any(i.startswith("CC4-") for i in path)
            assert len(path) == sizes[course.id]
    for c in other:
        assert p.load_course_artifact(kit.SHARED_BACKEND, c.id, J.ARTIFACT_KEY) is None
    assert p.load_course_artifact(kit.SHARED_BACKEND, "cognitive_computing", "cc3_temporal_context_notebook") is None
