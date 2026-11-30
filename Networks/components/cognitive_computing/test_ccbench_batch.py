"""Lab bench batch: quantization (CC5-M7-B2), knowledge extraction (CC5-M7-B3) and the labelled energy proxy (CC7-M6-B1).

Each engine against the independent plain-Python oracle (`ccbench_reference`, which imports neither the engines nor NumPy) and against hand-derived constants; boundary and invalid inputs; every
control moving its output; gates (right, wrong, missing, malformed; wrong -> correction -> pass; worked solution only after a pass); no answer in the page before the pass; honest labelling of estimated
energy; the shared lab bench record (persistence, reload, export/import); and migration of learners who had finished CC5-M7 or CC7-M6 before the stages existed."""

from __future__ import annotations

import json
import random
import re
from dataclasses import replace

import pytest

from components.cognitive_computing import cc916_core as core
from components.cognitive_computing import ccbench_energy as N
from components.cognitive_computing import ccbench_extract as X
from components.cognitive_computing import ccbench_prune as E
from components.cognitive_computing import ccbench_quant as Q
from components.cognitive_computing import ccbench_reference as R
from components.cognitive_computing import test_ccbench_support as kit
from components.cognitive_computing.cclab_gates import OK
from components.cognitive_computing.ccbench_arc import ARC
from components.cognitive_computing.ccbench_keys import KEYS
from core import progress_schema as ps
from core.mission_loader import load_mission
from core.stage_layout import layout_of

J, G = ARC.journal, ARC.gates
QCFG = {"stage": "CC5-M7-B2", "view": "round", "instance_id": "t_q"}
XCFG = {"stage": "CC5-M7-B3", "view": "extract", "instance_id": "t_x"}
NCFG = {"stage": "CC7-M6-B1", "view": "cost", "instance_id": "t_n"}
LABS = {"quant_round": ("ccbench_quant_lab", QCFG, "t_q"), "extract_rules": ("ccbench_extract_lab", XCFG, "t_x"), "energy_proxy": ("ccbench_energy_lab", NCFG, "t_n")}


@pytest.fixture(autouse=True)
def _fresh_storage():
    from components.cognitive_computing.aster_testkit import SHARED_BACKEND
    SHARED_BACKEND.reset()
    yield


def _text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info] + [w.value for w in at.warning] + [s.value for s in at.success] + [e.value for e in at.error]
    parts += [f"{m.label} {m.value}" for m in at.metric]
    return "\n".join(parts)


def _frames(at):
    return [d.value for d in at.dataframe]


def _metric(at, start: str) -> str:
    return next(m.value for m in at.metric if m.label.startswith(start))


# =============================================================== quantization: engine, oracle, edge cases =========================================================
@pytest.mark.parametrize("bits", Q.BITS)
@pytest.mark.parametrize("rng", Q.RANGE_SETTINGS)
@pytest.mark.parametrize("mode", Q.ROUNDING)
def test_quantization_matches_the_exact_oracle_for_every_setting(bits, rng, mode):
    p = E.teacher()
    qm = Q.quantize_model(p, bits, rng, mode)
    for name in ("W", "V"):
        s, codes, hat = R.quantize(p[name], bits, rng, mode)
        assert qm[name]["scale"] == s and qm[name]["q"] == codes and qm[name]["w_hat"] == hat, (name, bits, rng, mode)
    assert qm["params"]["bh"] == p["bh"] and qm["params"]["c"] == p["c"]                         # biases are never quantized


def test_the_hand_check_layer_reproduces_the_published_arithmetic():
    s4, q4, h4 = R.quantize(Q.layer_flat(), 4)
    assert s4 == pytest.approx(0.8 / 7, abs=1e-15) and q4 == [7, 0, 4, 0, -5, 1]
    L = Q.layer_quantized(4)
    assert L["scale"] == s4 and L["q"] == q4 and L["w_hat"][2] == pytest.approx(0.4571428571, abs=1e-9)
    assert L["y_hat"] == pytest.approx([0.3428571428, -1.2571428571], abs=1e-9) and L["y"] == pytest.approx([0.3, -1.28], abs=1e-12)
    assert Q.layer_quantized(2, 1.0, "away")["y_hat"] == pytest.approx([0.0, -1.6], abs=1e-12)
    assert Q.layer_quantized(2, 1.0, "even")["y_hat"] == pytest.approx([0.8, -1.6], abs=1e-12)    # one tie rule moves y1 by 0.8
    assert R.quantize(Q.layer_flat(), 2, 1.0, "away")[1] == [1, 0, 1, 0, -1, 0] and R.quantize(Q.layer_flat(), 2, 1.0, "even")[1] == [1, 0, 0, 0, -1, 0]


def test_an_exact_tie_is_a_true_tie_and_the_two_rules_differ_only_there():
    for bits in (4, 2):
        away, even = Q.quantize_tensor(Q.layer_flat(), bits, 1.0, "away"), Q.quantize_tensor(Q.layer_flat(), bits, 1.0, "even")
        diff = [i for i, (a, b) in enumerate(zip(away["q"], even["q"])) if a != b]
        assert diff == ([2] if bits == 2 else [])                       # at 4 bits 3.5 rounds to the even neighbour 4 under both rules
    assert Q._round_exact(__import__("fractions").Fraction(5, 2), "even") == 2 and Q._round_exact(__import__("fractions").Fraction(-5, 2), "away") == -3


def test_boundary_and_saturation_cases():
    z = Q.quantize_tensor([0.0, 0.0, 0.0], 4)
    assert z["all_zero"] and z["scale"] == 1.0 and z["q"] == [0, 0, 0] and z["w_hat"] == [0.0, 0.0, 0.0] and R.quantize([0, 0, 0], 4) == (1.0, [0, 0, 0], [0.0, 0.0, 0.0])
    top = Q.quantize_tensor([0.8, -0.8, 0.0], 3)
    assert top["q"] == [3, -3, 0] and top["w_hat"] == pytest.approx([0.8, -0.8, 0.0], abs=1e-15) and not any(top["clipped"])       # the largest weight lands exactly on the end code
    clip = Q.quantize_tensor([1.0, 0.3, -1.0], 4, 0.5)
    assert clip["clipped"] == [True, False, True] and clip["q"][0] == 7 and clip["q"][2] == -7 and clip["w_hat"][0] == pytest.approx(0.5)        # beyond the range -> end code
    assert Q.storage_bits(4) == {"weights": 64, "scales": 64, "total": 128, "float32_weights": 512, "parameters": 16} and R.storage(4) == 128
    assert all(Q.storage_bits(b)["parameters"] == 16 for b in range(2, 17))                                                 # bit width never changes the parameter count


@pytest.mark.parametrize("bad", [1, 0, 17, -4, 4.0, "4", None, True])
def test_invalid_bit_widths_are_refused(bad):
    with pytest.raises(ValueError):
        Q.quantize_tensor([0.1, 0.2], bad)


def test_other_invalid_inputs_are_refused():
    for rng in (0.0, -0.5, 1.5):
        with pytest.raises(ValueError):
            Q.quantize_tensor([0.1], 4, rng)
    with pytest.raises(ValueError):
        Q.quantize_tensor([0.1], 4, 1.0, "up")
    with pytest.raises(ValueError):
        Q.quantize_tensor([0.1, float("nan")], 4)
    with pytest.raises(ValueError):
        Q.quantize_tensor([float("inf")], 4)


def test_the_rounding_error_never_exceeds_half_a_step_unless_a_weight_saturates():
    rnd = random.Random(5)
    for _ in range(200):
        ws = [rnd.uniform(-3, 3) for _ in range(rnd.randint(1, 12))]
        bits, rng = rnd.choice(Q.BITS), rnd.choice(Q.RANGE_SETTINGS)
        t = Q.quantize_tensor(ws, bits, rng, rnd.choice(Q.ROUNDING))
        for e, c in zip(t["error"], t["clipped"]):
            if not c:
                assert abs(e) <= t["scale"] / 2 + 1e-12
        assert all(abs(q) <= Q.q_max(bits) for q in t["q"])


def test_lower_precision_worsens_the_validation_error_but_not_at_every_step_and_that_is_reported():
    rows = {r["bits"]: r for r in Q.curve()}
    assert rows[2]["ratio"] > 30 and rows[3]["ratio"] > 4 and rows[4]["ratio"] > 1 and rows[3]["ratio"] < rows[2]["ratio"]
    assert rows[6]["ratio"] < 1.0 and rows[6]["train_mse"] < rows[32]["train_mse"] + 1e-3          # a fixture fact, kept honest: 6 bits is not worse on these four validation rows
    assert Q.min_bits() == 4
    assert rows[4]["max_abs_error"] > rows[8]["max_abs_error"] > 0 and rows[2]["rmse"] > rows[3]["rmse"] > rows[4]["rmse"]


def test_the_probe_and_the_validation_rows_are_not_training_rows():
    data, _ = E._teacher_run()
    assert set(data["train"]).isdisjoint(data["val"]) and Q.train_mse(E.teacher()) != E.validation_mse(E.teacher())
    assert R.mse(E.teacher(), E.PROBE_X, [R.target(x) for x in E.PROBE_X]) == pytest.approx(E.probe_mse(E.teacher()), abs=1e-12)


# =============================================================== extraction: engine, oracle, edge cases ===========================================================
def test_the_teacher_labels_and_the_true_rule_match_the_oracle_on_both_point_sets():
    for which, pts in (("extraction", X.EXTRACTION), ("held_out", X.HELD_OUT)):
        assert list(X.teacher_labels(which)) == [R.teacher_alarm(*p) for p in pts]
        assert list(X.true_labels(which)) == [R.true_alarm(*p) for p in pts]
    assert len(X.EXTRACTION) == 100 and len(X.HELD_OUT) == 81 and not (set(X.EXTRACTION) & set(X.HELD_OUT))
    assert R.grid(0.05, 0.1, 10) == list(X.EXTRACTION) and R.grid(0.1, 0.1, 9)[0] == (0.1, 0.1) and len(R.grid(0.1, 0.1, 9)) == 81


@pytest.mark.parametrize("res,budgets", [(0.5, (1, 2, 3, 4, 5, 6)), (0.25, (1, 2, 3, 4, 5)), (0.1, (1, 2, 3))])
def test_the_extracted_rules_reach_the_brute_force_optimum(res, budgets):
    labs = [R.teacher_alarm(*p) for p in X.EXTRACTION]
    for k in budgets:
        assert X.extract(k, res)["extraction_errors"] == R.min_extraction_errors(X.EXTRACTION, labs, X.thresholds(res), k), (res, k)


@pytest.mark.parametrize("res", X.RESOLUTIONS)
@pytest.mark.parametrize("k", X.BUDGETS)
def test_every_displayed_metric_is_recomputed_from_the_displayed_rules(res, k):
    ex = X.extract(k, res)
    boxes = [(r["alarm"], r["v"], r["t"]) for r in ex["rules"]]
    assert 1 <= len(boxes) <= k and ex["n_rules"] == len(boxes)
    ev = X.evaluate(ex)
    pred = [R.rule_list_predict(boxes, p) for p in X.HELD_OUT]                                  # the rules partition the square: exactly one fires per case
    teach = [R.teacher_alarm(*p) for p in X.HELD_OUT]
    truth = [R.true_alarm(*p) for p in X.HELD_OUT]
    assert ev["fidelity_count"] == sum(a == b for a, b in zip(pred, teach)) and ev["rule_accuracy_count"] == sum(a == b for a, b in zip(pred, truth))
    assert ev["teacher_accuracy_count"] == sum(a == b for a, b in zip(teach, truth)) == 77
    assert len(ev["disagreements"]) == n_dis(pred, teach) and ev["n"] == 81
    assert sum(r["extraction_points"] for r in ex["rules"]) == 100 and sum(r["teacher_disagreements"] for r in ex["rules"]) == ex["extraction_errors"]


def n_dis(a, b) -> int:
    return sum(x != y for x, y in zip(a, b))


def test_the_published_extraction_numbers_and_the_three_different_measures():
    ev = X.evaluate(X.extract(3, 0.25))
    assert (ev["fidelity_count"], ev["rule_accuracy_count"], ev["teacher_accuracy_count"]) == (73, 69, 77) and len(ev["disagreements"]) == 8
    assert X.smallest_budget_for_fidelity(0.1) == 5 and X.smallest_budget_for_fidelity(0.25) == 3
    two = X.evaluate(X.extract(2, 0.25))
    assert two["rule_accuracy"] > two["fidelity"]                                                # fidelity and accuracy are not the same thing
    finer, coarse = X.extract(3, 0.1), X.extract(3, 0.5)
    assert finer["extraction_errors"] < coarse["extraction_errors"] and X.evaluate(finer)["fidelity"] < X.evaluate(coarse)["fidelity"]      # a better fit to the extraction points generalises worse
    assert (X.evaluate(X.extract(3, 0.25))["fidelity"] == 73 / 81) and X.evaluate(X.extract(3, 0.25))["fidelity"] < 1.0                 # never "identical"
    assert [r["rules_used"] for r in X.curve(0.5)][2:] == [3, 3, 3, 3]                           # a coarse grid cannot use a bigger budget


def test_the_constraints_bind_budget_one_is_a_single_rule_and_bad_settings_are_refused():
    ex = X.extract(1, 0.5)
    assert ex["n_rules"] == 1 and ex["rules"][0]["text"] == "IF always THEN no alarm" and ex["extraction_errors"] == 36
    assert X.evaluate(ex)["fidelity_count"] == 52
    for bad in (0, 7, -1, 2.5, True, "3", None):
        with pytest.raises(ValueError):
            X.extract(bad, 0.25)
    for bad in (0.3, 1.0, 0, None):
        with pytest.raises(ValueError):
            X.extract(3, bad)


def test_the_trace_names_the_rule_that_fires_and_agrees_with_the_oracle():
    tr = X.trace((0.4, 0.9), 3, 0.25)
    assert tr["teacher"] == R.teacher_alarm(0.4, 0.9) == 1 and tr["rule_says"] == 0 and not tr["agrees"] and tr["truth"] == R.true_alarm(0.4, 0.9)
    assert tr["rule"]["text"] == "IF v < 0.5 THEN no alarm" and tr["teacher_score"] == pytest.approx(X.teacher_score(0.4, 0.9), abs=1e-12)
    with pytest.raises(ValueError):
        X.trace((1.5, 0.2), 3, 0.25)


# =============================================================== energy proxy: engine, oracle, edge cases ==========================================================
def test_the_baseline_uses_the_approved_values_and_mapping():
    assert (N.BASELINE.e_mac32, N.BASELINE.e_mac8, N.BASELINE.e_event, N.BASELINE.spikes, N.BASELINE.pruned_fraction, N.BASELINE.skip_zeros) == (1.0, 0.25, 0.3, 30, 0.5, True)
    assert N.per_inference() == {"dense_32": 2048.0, "dense_8bit": 512.0, "pruned": 1024.0, "spiking": 288.0} and N.events() == 960
    assert N.break_even_event_cost() == pytest.approx(2048 / 960) and N.break_even_event_cost(N.BASELINE, "dense_8bit") == pytest.approx(512 / 960)
    ref = R.energy_baseline()
    assert N.per_inference() == {k: ref[k] for k in N.CONFIGS} and N.break_even_event_cost() == pytest.approx(ref["break_even_vs_dense"]) and N.cheapest() == ["spiking"]


def test_scenario_b_the_gate_scenario_is_recomputed_independently():
    b = replace(N.BASELINE, e_mac8=0.4, e_event=0.2, spikes=40, inferences=250)
    ref = R.energy_costs(0.4, 0.2, 40)
    assert N.per_inference(b) == pytest.approx(ref) and N.per_inference(b)["dense_8bit"] == pytest.approx(819.2) and N.per_inference(b)["spiking"] == pytest.approx(256.0)
    assert N.totals(b)["spiking"] == pytest.approx(64000.0) and N.break_even_event_cost(b) == pytest.approx(1.6) and N.break_even_event_cost(b, "dense_8bit") == pytest.approx(0.64)


def test_the_engine_matches_the_oracle_over_random_assumptions_and_totals_scale_with_the_workload():
    rnd = random.Random(11)
    for _ in range(200):
        a = N.Assumptions(e_mac8=rnd.choice([0.05, 0.25, 0.7, 1.0]), e_event=rnd.choice([0.05, 0.3, 1.0, 3.0]), spikes=rnd.randint(0, 128), pruned_fraction=rnd.choice([0.0, 0.3, 0.5, 0.9]),
                          skip_zeros=rnd.random() < 0.5, inferences=rnd.randint(1, 1000))
        assert N.per_inference(a) == pytest.approx(R.energy_costs(a.e_mac8, a.e_event, a.spikes, a.pruned_fraction, a.skip_zeros))
        assert N.totals(a) == pytest.approx({k: v * a.inferences for k, v in N.per_inference(a).items()})


def test_edge_cases_zero_spikes_no_zero_skipping_and_ties():
    z = replace(N.BASELINE, spikes=0)
    assert N.per_inference(z)["spiking"] == 0.0 and N.break_even_event_cost(z) == float("inf") and N.cheapest(z) == ["spiking"]
    assert N.per_inference(replace(N.BASELINE, skip_zeros=False))["pruned"] == 2048.0                    # no zero-skipping hardware: removing weights saved nothing
    tie = replace(N.BASELINE, e_mac8=0.5, e_event=0.5, spikes=64)                                  # 64 x 32 x 0.5 = 1 024 = 2 048 x 0.5: spiking, 8-bit and pruned all cost 1 024 EU
    assert N.per_inference(tie)["spiking"] == N.per_inference(tie)["dense_8bit"] == 1024.0 and set(N.cheapest(tie)) == {"spiking", "dense_8bit", "pruned"}


def test_sensitivity_sweeps_report_where_the_cheapest_configuration_flips():
    rows = N.sweep("e_event", [0.1, 0.3, 0.5, 0.55, 1.0, 3.0])
    assert [r["cheapest"] for r in rows] == [["spiking"], ["spiking"], ["spiking"], ["dense_8bit"], ["dense_8bit"], ["dense_8bit"]]
    assert [(f[0]["e_event"], f[1]["e_event"]) for f in N.flips(rows)] == [(0.5, 0.55)]                    # between the break-even 0.533 and the next grid value
    assert N.flips(N.sweep("e_event", [0.1, 0.2])) == []


@pytest.mark.parametrize("bad", [{"spikes": -1}, {"spikes": 129}, {"spikes": 2.5}, {"spikes": True}, {"e_event": 0.0}, {"e_event": 3.5}, {"e_event": float("nan")}, {"e_mac8": 0.0}, {"e_mac8": 1.5},
                                 {"pruned_fraction": 0.95}, {"pruned_fraction": -0.1}, {"inferences": 0}, {"inferences": 1001}, {"skip_zeros": "yes"}, {"e_mac32": 2.0}])
def test_invalid_energy_assumptions_are_refused(bad):
    with pytest.raises(ValueError):
        N.per_inference(replace(N.BASELINE, **bad))


# =============================================================== the rendered stages: controls move outputs ========================================================
def test_the_quantization_controls_drive_every_number():
    at = kit.new_component("ccbench_quant_lab", QCFG)
    assert not at.exception
    assert _metric(at, "Storage of the weights") == "192 bits" and _metric(at, "Parameters").startswith("16 weights")
    p = E.teacher()
    for b in (6, 4, 3, 2):
        at.selectbox(key="t_q__w_bits").set_value(b).run()
        assert not at.exception
        sb = Q.storage_bits(b)
        assert _metric(at, "Storage of the weights") == f"{sb['total']} bits" and _metric(at, "Parameters").startswith("16 weights")
        qm = Q.quantize_model(p, b)
        assert float(_metric(at, "Validation error")) == pytest.approx(Q.metrics(qm["params"], p)["val_mse"], abs=5e-6)
    at.selectbox(key="t_q__w_bits").set_value(2).run()
    hand = next(f for f in _frames(at) if "quantized" in f.columns and "output" in f.columns)
    assert list(hand["quantized"]) == pytest.approx([0.0, -1.6])
    at.radio(key="t_q__w_tie").set_value("To the nearest even integer").run()
    hand = next(f for f in _frames(at) if "quantized" in f.columns and "output" in f.columns)
    assert list(hand["quantized"]) == pytest.approx([0.8, -1.6]) and "Exact tie" in _text(at)
    at.selectbox(key="t_q__w_bits").set_value(8).run()
    at.radio(key="t_q__w_range").set_value("50 %").run()
    assert "saturated at the end code" in _text(at)                                                     # a narrower range makes some weights saturate


def test_the_quantization_page_says_when_a_smaller_error_is_not_a_better_network():
    at = kit.new_component("ccbench_quant_lab", QCFG)
    at.selectbox(key="t_q__w_bits").set_value(6).run()
    assert any("chance effect" in i.value for i in at.info)                                              # 6 bits has a lower validation error than 32-bit on this fixture
    at.selectbox(key="t_q__w_bits").set_value(2).run()
    assert not any("chance effect" in i.value for i in at.info) and "times the 32-bit error" in _text(at)


def test_the_extraction_controls_drive_the_rules_and_every_metric():
    at = kit.new_component("ccbench_extract_lab", XCFG)
    assert not at.exception and _metric(at, "Fidelity") == "52 of 81" and _metric(at, "Rules used").startswith("1") and _metric(at, "Rule complexity") == "1 box"
    at.selectbox(key="t_x__w_budget").set_value(3).run()
    assert _metric(at, "Fidelity") == "73 of 81" and _metric(at, "Rule accuracy") == "69 of 81" and _metric(at, "Teacher accuracy") == "77 of 81"
    assert any("v >= 0.5 and t >= 0.5" in str(f.to_dict()) for f in _frames(at))
    at.radio(key="t_x__w_resolution").set_value("0.5").run()
    assert _metric(at, "Teacher disagreements") == "11" and _metric(at, "Fidelity") == "73 of 81"
    at.radio(key="t_x__w_resolution").set_value("0.1").run()
    assert _metric(at, "Fidelity") == f"{X.evaluate(X.extract(3, 0.1))['fidelity_count']} of 81" and _metric(at, "Teacher disagreements") == "8"
    at.selectbox(key="t_x__w_case").set_value("(0.9, 0.1)").run()
    tr = X.trace((0.9, 0.1), 3, 0.1)
    assert f"{tr['teacher_score']:+.4f}" in _text(at) and tr["rule"]["text"] in _text(at)
    assert len(at.get("plotly_chart")) == 2


def test_the_extraction_page_lists_a_real_disagreement_and_never_claims_identity():
    at = kit.new_component("ccbench_extract_lab", XCFG)
    at.selectbox(key="t_x__w_budget").set_value(3).run()
    at.radio(key="t_x__w_resolution").set_value("0.25").run()
    dis = next(f for f in _frames(at) if "teacher says" in f.columns)
    assert len(dis) == 8 and ((dis["vibration v"] == 0.4) & (dis["temperature t"] == 0.9)).any()
    text = _text(at)
    assert "never 'the same model'" in text and "identical" not in text.lower().replace("never 'the same model'", "")


def test_the_energy_controls_drive_costs_winner_and_break_even_and_reset_restores_the_baseline():
    at = kit.new_component("ccbench_energy_lab", NCFG)
    assert not at.exception and "Baseline values in use" in _text(at) and "Spiking" in _text(at)
    assert float(_metric(at, "Break-even event cost against the 32-bit").split()[0]) == pytest.approx(2048 / 960, abs=5e-4)
    at.slider(key="t_n__w_e_event").set_value(1.0).run()
    assert "Cheapest under these assumptions:** Dense, 8-bit weights" in _text(at) and "Sensitivity parameters changed" in _text(at) and "synaptic event cost" in _text(at) and "e_event" not in _text(at)
    at.slider(key="t_n__w_spikes").set_value(40).run()
    assert float(_metric(at, "Break-even event cost against the 32-bit").split()[0]) == pytest.approx(2048 / 1280, abs=5e-4)
    at.slider(key="t_n__w_inferences").set_value(250).run()
    tbl = next(f for f in _frames(at) if "configuration" in f.columns)
    assert tbl.iloc[3, 2] == pytest.approx(N.totals(replace(N.BASELINE, e_event=1.0, spikes=40, inferences=250))["spiking"])
    at.checkbox(key="t_n__w_skip").set_value(False).run()
    assert "removing weights saved nothing" in _text(at)
    at.button(key="t_n__w_reset").click().run()
    assert "Baseline values in use" in _text(at) and not at.exception
    at.selectbox(key="t_n__w_sweep").set_value("Spikes per inference").run()
    assert not at.exception and len(at.get("plotly_chart")) == 2


def test_the_energy_page_is_labelled_as_an_estimate_in_every_state():
    at = kit.new_component("ccbench_energy_lab", NCFG)
    for setter in (lambda a: a, lambda a: a.slider(key="t_n__w_e_event").set_value(2.0), lambda a: a.slider(key="t_n__w_spikes").set_value(0)):
        setter(at).run()
        t = _text(at)
        assert N.DISCLAIMER in t and "does not establish" in t and "estimated" in t.lower()
        for m in re.finditer(r"[^.\n]*\b(joules?|watts?|mW)\b[^.\n]*", t, flags=re.I):
            assert re.search(r"\bnot\b", m.group(0), flags=re.I), m.group(0)             # a physical unit is only ever named to deny it


# =============================================================== gates: contract, leakage, wrong -> right, worked solution =========================================
@pytest.mark.parametrize("gate", list(LABS))
def test_every_field_accepts_the_key_and_rejects_wrong_missing_and_malformed_values(gate):
    good = kit.sheet(gate)
    assert G.check(gate, good, J.default_journal())["passed"]
    for fid in good:
        gone = {k: v for k, v in good.items() if k != fid}
        res = G.check(gate, gone, J.default_journal())
        assert not res["passed"] and res["fields"][fid]["state"] != OK
        for junk in ("abc", "", None, [], {}, "1/0"):
            r2 = G.check(gate, {**good, fid: junk}, J.default_journal())
            assert not r2["passed"], (gate, fid, junk)


def test_each_numeric_field_rejects_a_plausible_wrong_value():
    wrong = {"quant_round": {"scale_4": 0.8 / 8, "q_04": 3.0, "w_hat_04": 0.4, "y1_away": 0.8, "y1_even": 0.0, "bits_total": 64.0, "min_bits": 6.0},
             "extract_rules": {"fidelity_count": 77.0, "rule_accuracy_count": 73.0, "teacher_minus_rules": 4.0, "min_budget": 3.0},
             "energy_proxy": {"e_8bit_b": 512.0, "e_spiking_b": 288.0, "total_spiking_b": 256.0, "break_even_32_b": 2.1333, "break_even_8_b": 0.5333}}
    for gate, bad in wrong.items():
        good = kit.sheet(gate)
        for fid, v in bad.items():
            res = G.check(gate, {**good, fid: v}, J.default_journal())
            assert not res["passed"] and res["fields"][fid]["state"] != OK and all(res["fields"][o]["state"] == OK for o in good if o != fid), (gate, fid)
    good = kit.sheet("energy_proxy")
    assert not G.check("energy_proxy", {**good, "not_established": good["not_established"][:2]}, J.default_journal())["passed"]
    assert not G.check("energy_proxy", {**good, "not_established": good["not_established"] + [ARC.content["gates"]["energy_proxy"]["fields"][5]["options"][1]]}, J.default_journal())["passed"]


def test_accepted_formats_fractions_and_rounded_values():
    q = kit.sheet("quant_round")
    assert G.check("quant_round", {**q, "scale_4": "0.8/7", "w_hat_04": "0.457143", "y1_away": "0"}, J.default_journal())["passed"]
    n = kit.sheet("energy_proxy")
    assert G.check("energy_proxy", {**n, "break_even_32_b": "1.6", "break_even_8_b": "0.64", "total_spiking_b": "64000", "e_8bit_b": "819.2"}, J.default_journal())["passed"]


def test_wrong_answer_messages_name_the_field_not_the_value():
    for gate, fid, bad in (("quant_round", "scale_4", 0.1), ("extract_rules", "fidelity_count", 70.0), ("energy_proxy", "e_spiking_b", 100.0)):
        res = G.check(gate, {**kit.sheet(gate), fid: bad}, J.default_journal())
        msg = res["fields"][fid]["message"]
        label = next(f["label"] for f in ARC.content["gates"][gate]["fields"] if f["id"] == fid)
        assert label in msg and not re.search(r"\b(0\.114286|73|256)\b", msg)


@pytest.mark.parametrize("gate", list(LABS))
def test_default_state_shows_no_answer_and_no_worked_solution_and_no_probe(gate):
    comp, cfg, iid = LABS[gate]
    at = kit.new_component(comp, cfg)
    assert not at.exception
    text = _text(at)
    spec = KEYS[gate]["fields"]
    for f in spec:
        if f["mode"] in ("str", "set"):
            for k in (f["key"] if isinstance(f["key"], list) else [f["key"]]):
                assert k not in text.lower().replace("’", "'")                                          # no choice answer is stated
    worked = ARC.content["gates"][gate]["worked"]
    assert worked[:60] not in text and "Worked solution" not in " ".join(e.label for e in at.expander)
    forbidden = {"quant_round": ("0.114286", "0.457143", "128 bits"), "extract_rules": ("73 of 81", "69 of 81"), "energy_proxy": ("819.2", "64,000", "64000", "1.6 EU", "0.64 EU")}[gate]
    for token in forbidden:
        assert token not in text, (gate, token)
    assert "Held-out probe" not in text


@pytest.mark.parametrize("gate", list(LABS))
def test_wrong_then_corrected_then_passed_and_the_worked_solution_appears_only_after(gate):
    comp, cfg, iid = LABS[gate]
    at = kit.new_component(comp, cfg)
    good = kit.sheet(gate)
    first = next(k for k in good)
    bad = {**good, first: 12345.0}
    kit.fill_gate(at, iid, gate, bad)
    assert not at.exception and not any("Validated" in s.value for s in at.success)
    t = _text(at)
    label = next(f["label"] for f in ARC.content["gates"][gate]["fields"] if f["id"] == first)
    assert label in t and "12345" not in " ".join(e.value for e in at.error)
    assert not at.session_state["ccbench_labbook_store"]["gate_evidence"]                           # a failed gate stores nothing
    assert ARC.content["gates"][gate]["worked"][:50] not in t                                         # no worked solution after one failure
    kit.fill_gate(at, iid, gate, good)
    assert not at.exception and any("Validated" in s.value for s in at.success)
    assert any("Worked solution" in e.label for e in at.expander) and gate in at.session_state["ccbench_labbook_store"]["gate_evidence"]


def test_the_quantization_and_extraction_held_out_probe_appears_only_after_the_pass():
    at = kit.new_component("ccbench_quant_lab", QCFG)
    probe = f"{R.mse(E.teacher(), E.PROBE_X, [R.target(x) for x in E.PROBE_X]):.5f}"
    assert "probe" not in " ".join(str(d) for d in _frames(at)).lower()
    kit.fill_gate(at, "t_q", "quant_round", kit.sheet("quant_round"))
    reveal = next(f for f in _frames(at) if "held-out probe error" in f.columns)
    assert len(reveal) == 6 and float(reveal.iloc[0]["held-out probe error"]) == pytest.approx(float(probe), abs=5e-6)


# =============================================================== content checks: specificity, named quantities, no author notes =====================================
BENCH_GATES = ("prune_cut", "quant_round", "extract_rules", "energy_proxy")


@pytest.mark.parametrize("gate", BENCH_GATES)
def test_gate_prompts_are_specific_numbered_and_name_their_quantities(gate):
    g = ARC.content["gates"][gate]
    assert not g["prompt"].startswith("Answer from the panel") and len(g["prompt"]) > 250 and "(1)" in g["prompt"]
    numbered = len(re.findall(r"\(\d\)", g["prompt"]))
    assert numbered >= len(g["fields"]) - 1                                                          # every answer is asked for explicitly (one question may take two fields)
    for f in g["fields"]:
        assert f["label"] and "_" not in re.sub(r"w_hat|y_hat", "", f["label"]) and len(f["label"].split()) >= 3 and f["label"][0].isupper()
        if f["kind"] == "number":
            assert re.search(r"\(|\bof\b|\bat\b|\bfor\b|\bwhen\b|\bagainst\b|\bwith\b|\bwithin\b|\bheld\b|\bcases\b|\bbits\b|\bspiking\b|\bproxy\b", f["label"]), f["label"]
        if f["kind"] in ("choice", "multi"):
            assert len(f["options"]) >= 4 and len(set(f["options"])) == len(f["options"])
    assert len(g["hints"]) >= 3 and all(len(h) > 40 for h in g["hints"])


@pytest.mark.parametrize("stage", [s["design_id"] for s in ARC.content["stages"]])
def test_stage_text_has_no_author_notes_raw_ids_or_design_spec_voice(stage):
    s = next(x for x in ARC.content["stages"] if x["design_id"] == stage)
    g = ARC.content["gates"][s["gate"]]
    blob = " ".join([s["method"], s["outcome"], g["prompt"], g["worked"], g["wrong"], " ".join(g["hints"]), " ".join(f["label"] for f in g["fields"])])
    for pat in (r"\bthe learner\b", r"\bthe student\b", r"\bTODO\b", r"\bTBD\b", r"\bgate id\b", r"\bdesign spec", r"\bm\d_\w+", r"\bplaceholder\b", r"Answer from the panel"):
        assert not re.search(pat, blob, flags=re.I), (stage, pat)
    stripped = re.sub(r"`[^`]*`|w_hat|q_max|y_hat|e_event|e_mac8", "", blob)
    assert not re.search(r"\b[a-z]+_[a-z0-9]+\b", stripped), re.findall(r"\b[a-z]+_[a-z0-9]+\b", stripped)        # no raw internal identifier reaches the learner


@pytest.mark.parametrize("gate", ("quant_round", "extract_rules", "energy_proxy"))
def test_the_method_text_and_prompt_do_not_state_a_numeric_answer(gate):
    st = next(x for x in ARC.content["stages"] if x["gate"] == gate)
    shown = re.sub(r"\(\d\)", "", st["method"] + " " + ARC.content["gates"][gate]["prompt"])                 # question numbers are not quantities
    allowed_givens = {"quant_round": {4.0, 2.0, 0.8, 0.0, 1.5, 100.0}, "extract_rules": {3.0, 0.25, 0.1, 0.5, 81.0, 100.0}, "energy_proxy": {0.4, 0.2, 40.0, 250.0, 1.0, 0.25, 0.3, 30.0, 64.0, 32.0}}[gate]
    numbers = {float(x) for x in re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])", shown)}
    for f in KEYS[gate]["fields"]:
        if f["mode"] == "num" and f["key"] not in allowed_givens:
            assert float(f["key"]) not in numbers, (gate, f["id"], f["key"])


# =============================================================== the lab bench record: persistence, reload, export/import ==========================================
def test_each_new_stage_survives_a_rebuilt_session():
    for gate, (comp, cfg, iid) in LABS.items():
        at = kit.new_component(comp, cfg, durable=True)
        kit.fill_gate(at, iid, gate, kit.sheet(gate))
        assert any("Validated" in s.value for s in at.success), gate
        again = kit.new_component(comp, cfg, durable=True)
        assert not again.exception and any("Validated" in s.value for s in again.success), gate


def test_the_record_holds_all_four_labs_exports_and_imports_unchanged_and_recomputes_derived_data():
    jr = J.default_journal()
    for gate in BENCH_GATES:
        jr, res = J.record_gate(jr, gate, kit.sheet(gate))
        assert res["passed"], gate
    assert [k for k, v in jr["completion_evidence"].items() if v] == ["Pruning", "Quantisation", "Knowledge extraction", "Energy proxy"]
    assert jr["current_stage"] == "ccbench_in_progress"                                              # four labs of eight are built: the record is honestly unfinished
    back = J.parse_import(J.export_json(jr))
    assert back["ok"] and back["artifact"] == jr
    forged = json.loads(J.export_json(jr))
    forged["completion_evidence"] = {k: True for k in forged["completion_evidence"]}
    forged["current_stage"] = "lab_bench_complete"
    out = J.parse_import(json.dumps(forged))
    assert out["ok"] and out["artifact"]["current_stage"] == "ccbench_in_progress" and sum(out["artifact"]["completion_evidence"].values()) == 4
    tampered = json.loads(J.export_json(jr))
    tampered["gate_evidence"]["quant_round"]["answers"]["min_bits"] = 6.0
    out = J.parse_import(json.dumps(tampered))
    assert out["ok"] and not out["artifact"]["completion_evidence"]["Quantisation"] and sum(out["artifact"]["completion_evidence"].values()) == 3


# =============================================================== migration for learners who finished the missions earlier ==========================================
def _legacy(mid, stage_index, completed):
    return {"schema_version": 1, "course_id": "cognitive_computing", "application": "Cognitive Computing", "progress": {"activities": {mid: {"stage_index": stage_index, "completed_stages": completed, "responses": {}}}}}


def test_cc5_m7_has_three_added_stages_and_cc7_m6_has_one_each_before_the_completion_screen():
    m5, m7 = load_mission("cognitive_computing", "CC5-M7"), load_mission("cognitive_computing", "CC7-M6")
    l5, l7 = layout_of(m5.stages), layout_of(m7.stages)
    assert l5["added"] == [8, 9, 10] and l5["completion"] == 11 and l5["ids"][8:11] == ["CC5-M7-B1", "CC5-M7-B2", "CC5-M7-B3"] and len(m5.stages) == 12
    assert l7["added"] == [8] and l7["completion"] == 9 and l7["ids"][8] == "CC7-M6-B1" and len(m7.stages) == 10
    for s in m5.stages[8:11] + m7.stages[8:9]:
        assert s["added_in"] == "lab-bench" and s["require_completion"] is True and s["component"].startswith("ccbench_") and s["config"]["stage"] == s["design_id"]
    assert all(layout_of(load_mission("cognitive_computing", f"CC7-M{i}").stages) is None for i in (1, 2, 3, 4, 5, 8))


def test_a_learner_who_finished_cc7_m6_keeps_the_original_stages_and_must_do_the_new_one():
    lay = layout_of(load_mission("cognitive_computing", "CC7-M6").stages)
    out = ps.remap_payload(_legacy("CC7-M6", 8, list(range(9))), {"CC7-M6": lay})["progress"]["activities"]["CC7-M6"]
    assert out["completed_stages"] == list(range(8)) and out["stage_index"] == 8 and 9 not in out["completed_stages"]
    done = ps.remap_payload(_legacy("CC7-M6", 8, list(range(9))), {"CC7-M6": lay})
    again = ps.remap_payload(done, {"CC7-M6": lay})["progress"]["activities"]["CC7-M6"]
    assert again["completed_stages"] == out["completed_stages"]                                    # idempotent


def test_a_learner_who_had_only_the_pruning_stage_keeps_it_and_must_do_the_two_new_ones():
    lay = layout_of(load_mission("cognitive_computing", "CC5-M7").stages)
    pilot_ids = lay["ids"][:9] + ["@completion"]                                                    # the layout when only B1 had been added
    saved = _legacy("CC5-M7", 9, list(range(10)))
    saved["progress"]["activities"]["CC5-M7"]["stage_ids"] = pilot_ids
    out = ps.remap_payload(saved, {"CC5-M7": lay})["progress"]["activities"]["CC5-M7"]
    assert out["completed_stages"] == list(range(9))                                               # S1-S8 and B1 stay complete
    assert 9 not in out["completed_stages"] and 10 not in out["completed_stages"] and 11 not in out["completed_stages"]
    assert out["stage_index"] == 9 and out["stage_ids"] == lay["ids"]
    fresh = ps.remap_payload(_legacy("CC5-M7", 8, list(range(9))), {"CC5-M7": lay})["progress"]["activities"]["CC5-M7"]
    assert fresh["completed_stages"] == list(range(8)) and fresh["stage_index"] == 8                # a pre-bench learner: all three are pending


def test_the_mission_engine_tells_the_returning_learner_which_stages_are_new():
    from components.cognitive_computing import aster_testkit as tk
    at = tk.new_mission("CC5-M7", durable=True)
    states = at.session_state["mission_states"]
    states["CC5-M7"] = {"stage_index": 8, "responses": {}, "completed_stages": set(range(8))}
    at.run()
    assert not at.exception
    info = " ".join(i.value for i in at.info)
    assert "New required lab stage" in info and "Cut the Weights" in info and "Round the Weights" in info and "Extract the Rules" in info
    assert 11 not in states["CC5-M7"]["completed_stages"]


def test_no_raw_internal_identifier_reaches_the_rendered_pages_in_any_state():
    """Real-browser finding: a changed-controls line printed the parameter name `e_event`. Scan the visible text of every lab in its default and in a changed state."""
    allowed = re.compile(r"w_hat|q_max|y_hat")
    def check(at, where):
        assert not at.exception, where
        text = allowed.sub("", _text(at) + " " + " ".join(str(f.to_dict()) for f in _frames(at)))
        bad = re.findall(r"\b[a-z]+_[a-z0-9]+\b", text)
        assert not bad, (where, sorted(set(bad))[:6])
    q = kit.new_component("ccbench_quant_lab", QCFG)
    check(q, "quant default")
    q.selectbox(key="t_q__w_bits").set_value(3).run()
    q.radio(key="t_q__w_range").set_value("75 %").run()
    check(q, "quant changed")
    x = kit.new_component("ccbench_extract_lab", XCFG)
    check(x, "extract default")
    x.selectbox(key="t_x__w_budget").set_value(4).run()
    x.radio(key="t_x__w_resolution").set_value("0.1").run()
    check(x, "extract changed")
    n = kit.new_component("ccbench_energy_lab", NCFG)
    check(n, "energy default")
    n.slider(key="t_n__w_e_event").set_value(1.5).run()
    n.slider(key="t_n__w_pruned").set_value(70).run()
    n.checkbox(key="t_n__w_skip").set_value(False).run()
    check(n, "energy changed")
