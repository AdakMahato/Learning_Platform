"""Arc 4 pure-engine tests: canonical rows and split, the baseline fit, residual/MSE, the covariance score, candidate activation, deterministic bounded search,
audition isolation, installation and freezing, least-squares refit, growth and stopping, and rejection of invalid input. Expected values are literals or
come from the independent oracle (cc4_reference), never from the function under test."""

from __future__ import annotations

import copy
import math

import numpy as np
import pytest

from components.cognitive_computing import cc4_cascade_model as M
from components.cognitive_computing import cc4_reference as ref
from components.cognitive_computing import cc4_scenarios as S

D = S.build_dataset()
BASE = M.fit_baseline(D)


# --- canonical data ------------------------------------------------------------------------------------------------------------------------------------------------
def test_grid_split_and_targets_follow_the_stated_rule():
    assert D["x"] == [round(-1 + 0.1 * i, 1) for i in range(21)]
    assert D["train"] == list(range(0, 21, 2)) and D["val"] == list(range(1, 21, 2)) and len(D["train"]) == 11 and len(D["val"]) == 10
    for x, t in zip(D["x"], D["t"]):
        assert t == int((-0.8 - 1e-9 <= x <= -0.5 + 1e-9) or (0.4 - 1e-9 <= x <= 0.7 + 1e-9))
    assert sum(D["t"]) == 8 and [x for x, t, s in zip(D["x"], D["t"], D["split"]) if t and s == "train"] == list(ref.TRAIN_POSITIVE_X)


def test_variants_are_separate_datasets_and_do_not_edit_the_canonical_rows():
    cap, noise = S.build_dataset(S.CAPSTONE_ID), S.build_dataset(S.NOISE_ID)
    assert S.build_dataset()["t"] == D["t"] == ref.ref_dataset()[1]
    assert cap["t"] == ref.ref_dataset("shifted")[1] and [x for x, t in zip(cap["x"], cap["t"]) if t] == [-0.7, -0.6, -0.5, -0.4, 0.5, 0.6, 0.7, 0.8]
    diff = [i for i in range(21) if noise["t"][i] != D["t"][i]]
    assert diff == [S.NOISE_FLIP_ROW] and noise["x"][diff[0]] == 0.0 and noise["split"][diff[0]] == "train" and noise["t"][diff[0]] == 1 and D["t"][diff[0]] == 0
    assert noise["t"] == ref.ref_dataset("canonical", 10)[1]


def test_unknown_dataset_rejected():
    with pytest.raises(ValueError):
        S.build_dataset("nope")


# --- baseline, residual, MSE -----------------------------------------------------------------------------------------------------------------------------------------
def test_baseline_matches_the_hand_derivation():
    assert BASE["beta"] == pytest.approx([ref.BETA0_F, ref.BETA1_F], abs=1e-12) and BASE["beta"][0] == pytest.approx(0.36363636, abs=1e-8) and BASE["beta"][1] == pytest.approx(-0.09090909, abs=1e-8)
    terms = M.baseline_terms(D)
    assert terms["mean_x"] == pytest.approx(0, abs=1e-12) and terms["sum_xt"] == pytest.approx(float(ref.SUM_XT)) and terms["sum_xx"] == pytest.approx(float(ref.SUM_XX))
    assert terms["beta1"] == pytest.approx(-0.4 / 4.4) and terms["beta0"] == pytest.approx(4 / 11)


def test_baseline_mse_equals_the_exact_rational_values():
    m = M.metrics(BASE, D)
    assert m["train_mse"] == pytest.approx(float(ref.BASELINE_TRAIN_MSE), abs=1e-12) and m["val_mse"] == pytest.approx(float(ref.BASELINE_VAL_MSE), abs=1e-12)
    assert m["complexity"] == 2 and m["rank"] == 2 and not m["rank_deficient"]


def test_residual_sign_is_target_minus_score_and_class_convention_is_separate():
    r = {row["id"]: row for row in M.rows(BASE, D)}
    row = r["r02"]                                                                    # x = -0.8, a positive training row
    assert row["x"] == -0.8 and row["t"] == 1 and row["score"] == pytest.approx(4 / 11 + 0.8 / 11) and row["residual"] == pytest.approx(ref.RESIDUAL_AT_MINUS_0_8)
    assert row["residual"] > 0 and row["class"] == 0 and row["score"] < 0.5           # the score is below target -> positive residual; class uses score >= 0.5
    assert all(rw["residual"] == pytest.approx(rw["t"] - rw["score"]) for rw in r.values())


def test_training_and_validation_mse_are_computed_separately():
    tr, va = M.mse(BASE, D, "train"), M.mse(BASE, D, "val")
    assert tr != va
    d2 = copy.deepcopy(D)
    for i in d2["val"]:
        d2["t"][i] = 1 - d2["t"][i]
    assert M.mse(M.fit_baseline(d2), d2, "train") == pytest.approx(tr) and M.fit_baseline(d2)["beta"] == pytest.approx(BASE["beta"])    # validation labels never enter the fit


# --- covariance score ---------------------------------------------------------------------------------------------------------------------------------------------------
def test_four_row_example_is_exactly_two_and_sign_reversed_is_equal():
    t = M.cov_table(S.FOUR_ROW_V, S.FOUR_ROW_E)
    assert t["v_mean"] == 0 and t["e_mean"] == 0 and t["products"] == [0.5] * 4 and t["sum"] == 2.0 and t["score"] == ref.FOUR_ROW_SCORE
    r = M.cov_table([-v for v in S.FOUR_ROW_V], S.FOUR_ROW_E)
    assert r["sum"] == -2.0 and r["score"] == 2.0                                      # the sign is lost by the absolute value
    assert M.cov_score([0.3] * 4, S.FOUR_ROW_E) == 0.0                                  # a constant candidate scores zero


def test_cov_score_is_unnormalised_not_pearson():
    v, e = [-1, -1, 1, 1], [-0.5, -0.5, 0.5, 0.5]
    assert M.cov_score(v, e) == 2.0 and M.cov_score([10 * a for a in v], e) == 20.0       # scales with the activation: a covariance sum, not a correlation in [-1, 1]


@pytest.mark.parametrize("bad", [([1.0], [1.0]), ([1, 2], [1]), ([1, float("nan")], [1, 2]), ([[1, 2]], [[1, 2]])])
def test_cov_rejects_bad_vectors(bad):
    with pytest.raises(ValueError):
        M.cov_table(*bad)


def test_activation_walk_and_signals_match_the_oracle():
    w = M.tanh_walk(0.5, 1.5, -0.2)
    assert w["contribution"] == pytest.approx(0.75) and w["pre"] == pytest.approx(0.55) and w["v"] == pytest.approx(ref.ref_tanh(0.55), abs=1e-12)
    hidden = [{"id": "H1", "w": [1.2], "b": -0.3}, {"id": "H2", "w": [-0.7, 0.9], "b": 0.2}]
    U = M.signals(hidden, np.array(D["x"]))
    for i, x in enumerate(D["x"]):
        assert U[i] == pytest.approx(ref.ref_signals(hidden, x), abs=1e-12)


def test_a_later_unit_uses_raw_input_and_every_earlier_hidden_activation():
    h1 = {"id": "H1", "w": [1.0], "b": 0.0}
    a = M.signals([h1, {"id": "H2", "w": [0.0, 2.0], "b": 0.0}], np.array([0.5]))[0]
    assert a[2] == pytest.approx(math.tanh(2.0 * math.tanh(0.5)))                      # depends on H1 only (x weight is 0)
    b = M.signals([h1, {"id": "H2", "w": [2.0, 0.0], "b": 0.0}], np.array([0.5]))[0]
    assert b[2] == pytest.approx(math.tanh(2.0 * 0.5))                                 # depends on raw x only
    with pytest.raises(ValueError):
        M.signals([h1, {"id": "H2", "w": [1.0], "b": 0.0}], np.array([0.5]))           # wrong fan-in


# --- least squares -------------------------------------------------------------------------------------------------------------------------------------------------------
def test_lstsq_matches_a_tiny_literal_example_and_the_oracle():
    phi = np.array([[1, 0], [1, 1], [1, 2]], float)
    t = np.array([1, 2, 4], float)                                                   # hand solution: beta = (5/6, 3/2)
    beta, rank = M.lstsq_fit(phi, t)
    assert beta == pytest.approx([5 / 6, 3 / 2]) and rank == 2 and ref.ref_lstsq(phi.tolist(), t.tolist()) == pytest.approx([5 / 6, 3 / 2])


def test_refit_after_installation_matches_the_independent_evaluation():
    pool = M.audition(BASE, D)
    m1 = M.install(BASE, D, M.candidate_by_id(pool, pool["winner"]))
    e = ref.ref_evaluate(m1["hidden"])
    assert m1["beta"] == pytest.approx(e["beta"], abs=1e-9)
    mm = M.metrics(m1, D)
    assert mm["train_mse"] == pytest.approx(e["train_mse"], abs=1e-12) and mm["val_mse"] == pytest.approx(e["val_mse"], abs=1e-12)


def test_rank_deficiency_is_reported_not_hidden():
    hidden = [{"id": "H1", "w": [0.0], "b": 0.5, "frozen": True}]                       # a constant feature duplicates the intercept
    m = M.make_model(D, hidden)
    assert m["rank_deficient"] and m["rank"] < m["n_columns"]


# --- candidate search -----------------------------------------------------------------------------------------------------------------------------------------------------
def test_audition_is_deterministic_and_uses_a_local_generator():
    np.random.seed(123)
    before = np.random.get_state()[1].copy()
    a, b = M.audition(BASE, D), M.audition(BASE, D)
    assert np.array_equal(before, np.random.get_state()[1])                            # the global RNG state is untouched
    assert [(c["id"], c["w"], c["b"], c["score"], c["rank"]) for c in a["candidates"]] == [(c["id"], c["w"], c["b"], c["score"], c["rank"]) for c in b["candidates"]]
    assert a["ranking"] == b["ranking"] and a["winner"] == b["winner"]


def test_search_agrees_with_the_independent_reimplementation_from_the_same_start():
    pool = M.audition(BASE, D)
    for c in pool["candidates"]:
        p, score = ref.ref_search([], c["start"])
        assert list(p) == pytest.approx(c["w"] + [c["b"]], abs=1e-9) and score == pytest.approx(c["score"], abs=1e-9), c["id"]
        assert ref.ref_candidate_score([], ref.ref_evaluate([]), c["w"], c["b"]) == pytest.approx(c["score"], abs=1e-9)


def test_search_is_bounded_and_scores_never_fall_below_the_start():
    cfg = M.SearchConfig(bound=2.0, start_range=1.0, max_evals=200)
    pool = M.audition(BASE, D, cfg)
    for c in pool["candidates"]:
        assert all(abs(v) <= 2.0 for v in c["w"] + [c["b"]]) and c["evals"] <= 200 and c["search_stop"] in ("min_step", "max_evals")
        start_score = M.make_candidate(BASE, D, c["start"][:-1], c["start"][-1])["score"] if all(abs(v) <= 2 for v in c["start"]) else None
        if start_score is not None:
            assert c["score"] >= start_score - 1e-12
    tiny = M.audition(BASE, D, M.SearchConfig(max_evals=3))
    assert all(c["evals"] <= 3 and c["search_stop"] == "max_evals" for c in tiny["candidates"])


def test_ranking_is_sorted_with_stable_tie_breaks():
    pool = M.audition(BASE, D)
    by_id = {c["id"]: c for c in pool["candidates"]}
    keys = [(-round(by_id[i]["score"], S.TIE_DECIMALS), i) for i in pool["ranking"]]
    assert keys == sorted(keys) and [by_id[i]["rank"] for i in pool["ranking"]] == list(range(1, len(keys) + 1)) and pool["winner"] == pool["ranking"][0]


def test_audition_does_not_change_the_active_model_or_predictions():
    snap = copy.deepcopy(BASE)
    pool = M.audition(BASE, D)
    assert BASE == snap and pool["predictions_unchanged"] and pool["active_before"] == pool["active_after"]
    m1 = M.install(BASE, D, M.candidate_by_id(pool, pool["winner"]))
    snap1 = copy.deepcopy(m1)
    assert M.audition(m1, D)["predictions_unchanged"] and m1 == snap1


def test_candidates_and_scores_use_training_rows_only():
    d2 = copy.deepcopy(D)
    rng = np.random.default_rng(0)
    for i in d2["val"]:
        d2["t"][i] = int(rng.integers(0, 2))                                          # scramble every validation label
    a, b = M.audition(BASE, D), M.audition(M.fit_baseline(d2), d2)
    assert [(c["w"], c["b"], c["score"]) for c in a["candidates"]] == [(c["w"], c["b"], c["score"]) for c in b["candidates"]]
    g1, g2 = M.grow(D), M.grow(d2)
    assert [s["model"]["beta"] for s in g1["snapshots"]] == [s["model"]["beta"] for s in g2["snapshots"]] and g1["snapshots"][-1]["train_mse"] == g2["snapshots"][-1]["train_mse"]


def test_degenerate_and_low_score_candidates_are_flagged_and_can_be_declined():
    flat = M.constant_candidate(BASE, D)
    assert flat["flat"] and flat["score"] == 0.0
    with pytest.raises(ValueError):
        M.install(BASE, D, flat)
    assert M.install(BASE, D, flat, allow_degenerate=True)["rank_deficient"]
    strict = M.audition(BASE, D, M.SearchConfig(score_threshold=5.0))                  # no candidate can reach the threshold
    assert strict["winner"] is None and not strict["viable"]
    run = M.grow(D, M.SearchConfig(score_threshold=5.0), M.GrowthConfig(max_units=3))
    assert run["stop_reason"] == "no_viable_candidate" and len(run["snapshots"]) == 1


def test_sign_reversed_candidate_has_equal_score_and_an_opposite_sign_output_weight():
    win = M.candidate_by_id(M.audition(BASE, D), M.audition(BASE, D)["winner"])
    rev = M.sign_reversed(win, BASE, D)
    assert rev["score"] == pytest.approx(win["score"], abs=1e-12) and rev["activation"] == pytest.approx([-v for v in win["activation"]], abs=1e-12)
    a, b = M.trial_install(BASE, D, win), M.trial_install(BASE, D, rev)
    assert b["model"]["beta"][2] == pytest.approx(-a["model"]["beta"][2], abs=1e-9) and b["train_after"] == pytest.approx(a["train_after"], abs=1e-12)


# --- install and freeze ---------------------------------------------------------------------------------------------------------------------------------------------------
def test_install_adds_exactly_one_frozen_unit_and_leaves_the_original_model_alone():
    pool = M.audition(BASE, D)
    win = M.candidate_by_id(pool, pool["winner"])
    m1 = M.install(BASE, D, win)
    assert BASE["units"] == 0 and m1["units"] == 1 and len(m1["hidden"]) == 1 and m1["hidden"][0]["frozen"] and m1["hidden"][0]["w"] == win["w"] and m1["hidden"][0]["b"] == win["b"]
    assert m1["columns"] == ["1", "x", "H1"] and len(m1["beta"]) == 3 and m1["hidden"][0]["inputs"] == ["x"]


def test_frozen_weights_reject_mutation_and_survive_later_growth():
    run = M.grow(D, None, M.GrowthConfig(max_units=3, patience=6, error_target=0.0))
    m1, m3 = run["snapshots"][1]["model"], run["snapshots"][3]["model"]
    with pytest.raises(M.FrozenWeightError):
        M.set_incoming(m3, "H1", 0, 9.0)
    assert m3["hidden"][0] == m1["hidden"][0] and m3["hidden"][1] == run["snapshots"][2]["model"]["hidden"][1]     # incoming parameters identical after later installs
    assert m3["beta"][:3] != pytest.approx(m1["beta"]) and M.frozen_ok(m3, run["snapshots"][2]["model"])             # outputs refit, inputs frozen
    assert [len(u["w"]) for u in m3["hidden"]] == [1, 2, 3] and m3["hidden"][2]["inputs"] == ["x", "H1", "H2"]


def test_edit_in_clone_is_isolated_and_repair_restores():
    run = M.grow(D, None, M.GrowthConfig(max_units=2, patience=6, error_target=0.0))
    stored = run["snapshots"][2]["model"]
    keep = copy.deepcopy(stored)
    clone = M.edit_in_clone(stored, D, "H1", 0, 0.5)
    assert stored == keep and clone["hidden"][0]["w"][0] == 0.5 and clone["clone_of_snapshot"] == 2
    diff = M.frozen_diff(clone, stored)
    assert diff == [{"unit": "H1", "param": "w[0]", "stored": stored["hidden"][0]["w"][0], "current": 0.5}] and not M.frozen_ok(clone, stored)
    fixed = M.repair(clone, stored, D)
    assert M.frozen_ok(fixed, stored) and fixed["beta"] == pytest.approx(stored["beta"])
    with pytest.raises(KeyError):
        M.edit_in_clone(stored, D, "H9", 0, 1.0)


# --- growth and invariants ------------------------------------------------------------------------------------------------------------------------------------------------
def test_training_mse_never_increases_after_adding_a_feature_but_validation_may():
    for did in S.DATASET_IDS:
        d = S.build_dataset(did)
        run = M.grow(d, None, M.GrowthConfig(max_units=6, patience=6, error_target=0.0))
        tr = [s["train_mse"] for s in run["snapshots"]]
        assert all(b <= a + S.TOL for a, b in zip(tr, tr[1:])) and run["train_mse_non_increasing"], did
    canon = M.grow(D, None, M.GrowthConfig(max_units=6, patience=6, error_target=0.0))
    va = [s["val_mse"] for s in canon["snapshots"]]
    assert any(b > a for a, b in zip(va, va[1:]))                                      # a genuine train-down / validation-up step exists in this run
    assert canon["snapshots"][-1]["train_mse"] < 0.003 and canon["best_index"] == 3 and canon["snapshots"][3]["val_mse"] < canon["snapshots"][-1]["val_mse"]


def test_score_gain_and_validation_change_are_three_different_quantities():
    m1 = M.grow(D, None, M.GrowthConfig(max_units=1, patience=6, error_target=0.0))["snapshots"][1]["model"]
    pool = M.audition(m1, D)
    t = M.trial_install(m1, D, M.candidate_by_id(pool, pool["winner"]))
    assert t["score"] > 0.5 and 0 < t["train_improvement"] < 0.1 and t["val_change"] > 0                          # a high score, a small training gain, and validation got worse
    assert len({round(t["score"], 6), round(t["train_improvement"], 6), round(t["val_change"], 6)}) == 3


def test_stopping_reasons_are_bounded_and_deterministic():
    r1 = M.grow(D, None, M.GrowthConfig(max_units=3))
    assert r1["stop_reason"] == "max_units" and len(r1["snapshots"]) == 4
    r2 = M.grow(D, None, M.GrowthConfig(max_units=6, patience=2, error_target=0.0))
    assert r2["stop_reason"] == "patience" and r2["best_index"] == 3 and len(r2["snapshots"]) == 6
    r3 = M.grow(D, None, M.GrowthConfig(max_units=6, patience=6, error_target=0.1))
    assert r3["stop_reason"] == "error_target" and r3["snapshots"][-1]["val_mse"] <= 0.1 and r3["snapshots"][-1]["units"] == 3
    r0 = M.grow(D, None, M.GrowthConfig(max_units=0))
    assert r0["stop_reason"] == "max_units" and len(r0["snapshots"]) == 1 and r0["best_index"] == 0
    assert M.grow(D, None, M.GrowthConfig(max_units=6, patience=2, error_target=0.0))["best_index"] == r2["best_index"]
    strict, perm = M.grow(D, None, M.GrowthConfig(**S.STRICT)), M.grow(D, None, M.GrowthConfig(**S.PERMISSIVE))
    assert strict["stop_reason"] == "patience" and len(strict["snapshots"]) == 3 and strict["best_index"] == 1 and perm["stop_reason"] == "max_units" and len(perm["snapshots"]) == 7


def test_complexity_counts_outputs_plus_frozen_incoming_parameters():
    run = M.grow(D, None, M.GrowthConfig(max_units=3, patience=6, error_target=0.0))
    assert [s["complexity"] for s in run["snapshots"]] == [2, 5, 9, 14]


def test_label_noise_variant_changes_the_fit_and_leaves_the_canonical_model_alone():
    nz = S.build_dataset(S.NOISE_ID)
    b = M.fit_baseline(nz)
    assert b["beta"][0] == pytest.approx(5 / 11) and b["beta"] != pytest.approx(BASE["beta"]) and M.fit_baseline(D)["beta"] == pytest.approx(BASE["beta"])
    run = M.grow(nz, None, M.GrowthConfig(max_units=6, patience=6, error_target=0.0))
    assert run["snapshots"][-1]["train_mse"] < 0.01 and run["snapshots"][-1]["val_mse"] > run["snapshots"][run["best_index"]]["val_mse"] + 0.05


def test_capstone_variant_baseline_slope_flips_sign():
    cap = S.build_dataset(S.CAPSTONE_ID)
    assert M.fit_baseline(cap)["beta"] == pytest.approx([4 / 11, 1 / 11])


# --- rejection of invalid input ---------------------------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("kw", [dict(pool_size=1), dict(pool_size=9), dict(pool_size=2.5), dict(bound=0), dict(bound=9.0), dict(bound=float("nan")), dict(start_range=5.0),
                                dict(step0=0.001), dict(min_step=0.0), dict(max_evals=0), dict(max_evals=10 ** 7), dict(score_threshold=-1), dict(seed="a")])
def test_bad_search_settings_rejected(kw):
    with pytest.raises(ValueError):
        M.audition(BASE, D, M.SearchConfig(**kw))


@pytest.mark.parametrize("kw", [dict(max_units=-1), dict(max_units=7), dict(patience=0), dict(patience=9), dict(error_target=-0.1), dict(error_target=1.0), dict(error_target=float("inf")),
                                dict(max_units=2.5), dict(min_improvement=-1)])
def test_bad_growth_settings_rejected(kw):
    with pytest.raises(ValueError):
        M.grow(D, None, M.GrowthConfig(**kw))


def test_bad_datasets_rejected():
    for mutate in (lambda d: d["x"].pop(), lambda d: d["x"].__setitem__(0, float("nan")), lambda d: d["t"].__setitem__(0, 2), lambda d: d["val"].pop(), lambda d: d["train"].append(1),
                   lambda d: d["split"].__setitem__(0, "val"), lambda d: d.pop("ids")):
        d = copy.deepcopy(D)
        mutate(d)
        with pytest.raises(ValueError):
            M.fit_baseline(d)


def test_candidate_must_match_topology_and_be_finite():
    with pytest.raises(ValueError):
        M.make_candidate(BASE, D, [1.0, 2.0], 0.0)
    with pytest.raises(ValueError):
        M.make_candidate(BASE, D, [float("inf")], 0.0)
    with pytest.raises(ValueError):
        M.make_candidate(BASE, D, [1.0], float("nan"))
    pool = M.audition(BASE, D)
    m1 = M.install(BASE, D, M.candidate_by_id(pool, pool["winner"]))
    with pytest.raises(ValueError):
        M.install(m1, D, M.candidate_by_id(pool, pool["winner"]))                       # a candidate built for the old topology
