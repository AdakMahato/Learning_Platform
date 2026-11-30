"""Arc 5 engine tests: the production trainer against the independent oracle, the worked example, bounds and validation, determinism, the train/validation contract (no leakage),
gradient checking, clipping, momentum, early stopping, regularisation and the scenario builders. Properties and invariants are tested rather than one arbitrary trajectory."""

from __future__ import annotations

import copy
import math
from fractions import Fraction as Fr

import numpy as np
import pytest

from components.cognitive_computing import cc5_model as M
from components.cognitive_computing import cc5_reference as R
from components.cognitive_computing import cc5_scenarios as S

D = S.build_dataset()
N = S.build_dataset(S.NOISY_ID)


def _params(width: int, seed: int = 4) -> dict:
    return M.init_params(width, seed)


# --- scenario ---------------------------------------------------------------------------------------------------------------------------------------------
def test_the_canonical_rows_match_the_documented_rule_and_split():
    assert D["x"] == [-1.0 + 0.25 * i for i in range(9)] and D["train"] == [0, 2, 4, 6, 8] and D["val"] == [1, 3, 5, 7] and D["id"] == "wavy_signal_v1"
    for x, t, (rx, rt) in zip(D["x"], D["t"], R.ref_rows()):
        assert x == rx and t == pytest.approx(rt, abs=1e-12) and t == pytest.approx(0.5 + 0.25 * math.sin(math.pi * x) + 0.08 * math.cos(2 * math.pi * x), abs=1e-12)
    assert [D["split"][i] for i in range(9)] == ["train", "val"] * 4 + ["train"]


def test_the_noisy_variant_changes_training_targets_only_and_is_a_separate_dataset():
    assert N["id"] == S.NOISY_ID != D["id"]
    assert all(N["t"][i] == D["t"][i] for i in D["val"])                                       # validation targets are never altered
    assert all(N["t"][i] != D["t"][i] for i in D["train"])
    assert all(abs(N["t"][i] - D["t"][i]) < 0.25 for i in D["train"])                          # bounded noise
    assert S.build_dataset() == D and S.build_dataset(S.NOISY_ID) == N                         # deterministic; canonical rows are never mutated by building the variant
    with pytest.raises(ValueError, match="unknown dataset"):
        S.build_dataset("nope")


# --- worked example ---------------------------------------------------------------------------------------------------------------------------------------
def test_the_engine_reproduces_the_exact_worked_example():
    s = M.linear_step(**{k: S.WORKED[k] for k in ("w", "b", "x", "t", "eta")})
    ex = R.ref_worked()
    for key in ("yhat", "e", "loss", "w2", "b2", "yhat2", "loss2"):
        assert s[key] == pytest.approx(float(ex[key]), abs=1e-12), key
    assert (s["d_w"], s["d_b"]) == (pytest.approx(-1.0), pytest.approx(-0.5)) and s["loss2"] == pytest.approx(0.03125)


def test_a_large_rate_overshoots_and_then_diverges_with_the_closed_form_multiplier():
    p = M.sandbox_path(S.WORKED_BIG_ETA, 6)
    assert [q["e"] for q in p][:3] == pytest.approx([-0.5, 1.5, -4.5]) and abs(p[-1]["e"]) > abs(p[0]["e"])
    for eta in S.RATE_SET:
        path = M.sandbox_path(eta, 8)
        for k, q in enumerate(path):
            assert q["e"] == pytest.approx(R.ref_error_after(k, eta), rel=1e-9, abs=1e-12)
        assert (abs(path[-1]["e"]) < abs(path[0]["e"])) == (abs(M.contraction_factor(eta)) < 1)
    assert M.contraction_factor(0.2) == pytest.approx(0.0, abs=1e-12) and abs(M.sandbox_path(0.2, 3)[1]["e"]) < 1e-12        # factor 0: lands on the minimum in one step


def test_sandbox_inputs_are_bounded():
    for bad in (0.0, -0.1, float("nan"), float("inf"), 6.0):
        with pytest.raises(ValueError):
            M.sandbox_path(bad)
    with pytest.raises(ValueError):
        M.sandbox_path(0.1, 0)
    with pytest.raises(ValueError):
        M.sandbox_path(0.1, 41)


# --- the network against the oracle -----------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("width", [1, 2, 3, 5, 8])
@pytest.mark.parametrize("l2", [0.0, 0.03])
def test_forward_loss_and_gradients_agree_with_the_oracle(width, l2):
    p = _params(width)
    xs, ts = M.split_xy(N, "train")
    W, bh, V, c = p["W"], p["bh"], p["V"], p["c"]
    assert M.predict(p, xs) == pytest.approx([R.ref_forward(W, bh, V, c, x)[2] for x in xs], abs=1e-12)
    assert M.total_loss(p, xs, ts, l2) == pytest.approx(R.ref_loss(W, bh, V, c, xs, ts, l2), abs=1e-12)
    g = M.gradients(p, xs, ts, l2)
    rW, rb, rV, rc = R.ref_gradients(W, bh, V, c, xs, ts, l2)
    assert g["W"] == pytest.approx(rW, abs=1e-12) and g["bh"] == pytest.approx(rb, abs=1e-12) and g["V"] == pytest.approx(rV, abs=1e-12) and g["c"] == pytest.approx(rc, abs=1e-12)


def test_the_analytic_gradient_passes_a_central_difference_check():
    p = _params(3)
    xs, ts = M.split_xy(N, "train")
    table = M.gradient_check(p, xs, ts, 1e-5)
    assert len(table) == 3 * 3 + 1 and max(r["abs_error"] for r in table) < 1e-7
    assert max(r["abs_error"] for r in M.gradient_check(p, xs, ts, 0.3)) > max(r["abs_error"] for r in table)         # a bad h shows up as a worse check
    with pytest.raises(ValueError):
        M.central_difference(lambda v: v, 0.0, 0.0)


def test_backprop_trace_matches_the_oracle_fixtures():
    for fx in (S.BP, S.BP2):
        tr = M.backprop_trace({"W": [fx["W"]], "bh": [fx["bh"]], "V": [fx["V"]], "c": fx["c"]}, fx["x"], fx["t"])
        ref = R.ref_backprop_fixture(fx["x"], fx["t"], fx["W"], fx["bh"], fx["V"], fx["c"])
        for key, val in ref.items():
            assert tr[key] == pytest.approx(val, abs=1e-12), (fx, key)


def test_a_saturated_unit_passes_back_almost_no_gradient():
    mags = M.gradient_magnitudes(M.sat_params(), S.SATURATED["x"], S.SATURATED["t"])
    assert mags["hidden layer (W, bh)"] < 1e-5 < 0.1 < mags["output layer (V, c)"]


def test_corrupting_the_gradient_makes_the_step_climb_the_loss():
    fx = S.BP2
    p = {"W": [fx["W"]], "bh": [fx["bh"]], "V": [fx["V"]], "c": fx["c"]}
    g = M.gradients(p, [fx["x"]], [fx["t"]])
    before = M.data_loss(p, [fx["x"]], [fx["t"]])
    assert M.data_loss(M.apply_step(p, g, 0.1), [fx["x"]], [fx["t"]]) < before < M.data_loss(M.apply_step(p, M.corrupt_gradient(g), 0.1), [fx["x"]], [fx["t"]])


# --- trainer: determinism, bounds, contract ---------------------------------------------------------------------------------------------------------------
def test_training_is_deterministic_and_matches_the_oracle_trainer():
    cfg = {"width": 2, "lr": 0.1, "epochs": 12, "seed": 3}
    a, b = M.train(D, cfg), M.train(D, cfg)
    assert a == b
    p0 = M.init_params(2, 3)
    xs, ts = M.split_xy(D, "train")
    traj = R.ref_train(p0["W"], p0["bh"], p0["V"], p0["c"], xs, ts, 0.1, 12)
    for k in (0, 5, 12):
        W, bh, V, c = traj[k]
        got = a["params_by_epoch"][k]
        assert got["W"] == pytest.approx(W, abs=1e-10) and got["bh"] == pytest.approx(bh, abs=1e-10) and got["V"] == pytest.approx(V, abs=1e-10) and got["c"] == pytest.approx(c, abs=1e-10)
    assert a["history"][12]["train_loss"] == pytest.approx(R.ref_loss(*traj[12], xs, ts), abs=1e-10)


def test_a_different_seed_changes_the_run_but_the_same_seed_never_does():
    base = {"width": 3, "lr": 0.1, "epochs": 30}
    assert M.train(D, {**base, "seed": 1})["history"][-1]["val_loss"] != M.train(D, {**base, "seed": 2})["history"][-1]["val_loss"]
    assert M.train(D, {**base, "seed": 1})["history"] == M.train(D, {**base, "seed": 1})["history"]


@pytest.mark.parametrize("bad", [{"width": 0}, {"width": 9}, {"width": 2.5}, {"width": "3"}, {"lr": 0.0005}, {"lr": 0.21}, {"lr": float("nan")}, {"lr": float("inf")}, {"epochs": 0}, {"epochs": 401},
                                 {"epochs": 10.5}, {"seed": -1}, {"seed": 10_001}, {"l2": -0.01}, {"l2": 0.06}, {"clip": 0.0}, {"clip": -1.0}, {"clip": float("nan")}, {"clip": 1000.0}, {"patience": 0}, {"patience": 401}])
def test_out_of_range_or_non_finite_settings_are_refused_before_any_computation(bad):
    cfg = {"width": 3, "lr": 0.1, "epochs": 5, "seed": 1, **bad}
    if isinstance(bad.get("width"), str):
        cfg["width"] = "three"
        bad = {"width": "three"}
    with pytest.raises(ValueError):
        M.train(D, cfg)
    assert M.validate_setting(next(iter(bad)), bad[next(iter(bad))]) is not None


def test_boundary_settings_are_accepted():
    for cfg in ({"width": 1, "lr": 0.001, "epochs": 1}, {"width": 8, "lr": 0.2, "epochs": 400, "l2": 0.05, "clip": 100.0, "patience": 400}):
        r = M.train(N, cfg)
        assert r["final_epoch"] >= 1 and all(math.isfinite(v) for h in r["history"] for v in (h["train_loss"], h["val_loss"]))
    assert M.validate_setting("lr", 0.1) is None and M.validate_setting("width", 8) is None


def test_gradients_use_the_training_rows_only_and_validation_targets_cannot_change_the_trajectory():
    r = M.train(N, {"width": 5, "lr": 0.1, "epochs": 40, "seed": 2})
    assert r["gradient_rows"] == list(S.TRAIN_IDX) and set(r["gradient_rows"]).isdisjoint(r["evaluation_rows"]) and r["evaluation_rows"] == list(S.VAL_IDX)
    other = copy.deepcopy(N)
    for i in other["val"]:
        other["t"][i] += 0.37                                                                   # corrupt every validation label
    r2 = M.train(other, {"width": 5, "lr": 0.1, "epochs": 40, "seed": 2})
    assert r2["params_by_epoch"] == r["params_by_epoch"]                                       # the parameters never saw the validation labels
    assert [h["train_loss"] for h in r2["history"]] == [h["train_loss"] for h in r["history"]]
    assert [h["val_loss"] for h in r2["history"]] != [h["val_loss"] for h in r["history"]]     # only the evaluation changed


def test_best_epoch_is_the_first_epoch_with_the_lowest_validation_loss_and_patience_stops_late():
    r = M.train(N, {"width": 8, "lr": 0.2, "epochs": 400, "seed": 2})
    vals = [h["val_loss"] for h in r["history"]]
    eligible = vals[1:]
    best = 1 + min(range(len(eligible)), key=lambda i: (eligible[i], i))
    assert r["best_epoch"] == best and r["best_epoch"] < 100 and vals[-1] > 2 * vals[r["best_epoch"]]       # a memoriser: the last epoch is much worse than the best
    p = M.train(N, {"width": 8, "lr": 0.2, "epochs": 400, "seed": 2, "patience": 20})
    assert p["stop_reason"] == "patience" and p["stop_epoch"] == p["best_epoch"] + 20 and p["best_epoch"] == r["best_epoch"] and p["final_epoch"] == p["stop_epoch"]
    full = M.train(N, {"width": 3, "lr": 0.1, "epochs": 6, "seed": 2, "patience": 400})
    assert full["stop_reason"] == "max_epochs" and full["stop_epoch"] == 6


def test_regularisation_shrinks_the_weights_and_reports_the_penalty_separately():
    plain = M.train(N, {"width": 8, "lr": 0.2, "epochs": 400, "seed": 2})
    reg = M.train(N, {"width": 8, "lr": 0.2, "epochs": 400, "seed": 2, "l2": 0.01})
    norm = lambda p: sum(v * v for v in p["W"] + p["V"])                                       # noqa: E731
    assert norm(reg["params_by_epoch"][-1]) < norm(plain["params_by_epoch"][-1])
    h = reg["history"][-1]
    assert h["total_loss"] == pytest.approx(h["train_loss"] + M.penalty(reg["params_by_epoch"][-1], 0.01)) and h["total_loss"] > h["train_loss"]
    assert plain["history"][-1]["total_loss"] == pytest.approx(plain["history"][-1]["train_loss"])
    assert reg["history"][-1]["val_loss"] < plain["history"][-1]["val_loss"]


def test_a_learning_rate_that_is_too_small_is_slower_than_a_good_one():
    slow = M.train(D, {"width": 3, "lr": 0.001, "epochs": 100, "seed": 2})
    fast = M.train(D, {"width": 3, "lr": 0.1, "epochs": 100, "seed": 2})
    assert fast["history"][-1]["train_loss"] < slow["history"][-1]["train_loss"]
    assert all(b["train_loss"] <= a["train_loss"] + 1e-12 for a, b in zip(slow["history"], slow["history"][1:]))      # small steps never climb


def test_gradient_clipping_bounds_the_global_norm_and_keeps_the_direction():
    g = M.gradients(_params(3), *M.split_xy(N, "train"))
    clipped, norm, was = M.clip_gradient(g, 0.01)
    assert was and norm > 0.01 and M.grad_norm(clipped) == pytest.approx(0.01)
    a, b = M.flatten(g), M.flatten(clipped)
    assert np.allclose(np.asarray(b) / np.linalg.norm(b), np.asarray(a) / np.linalg.norm(a))
    same, _n, was2 = M.clip_gradient(g, 1e6)
    assert not was2 and same == g
    r = M.train(N, {"width": 3, "lr": 0.1, "epochs": 5, "seed": 2, "clip": 0.01})
    assert all(h["clipped"] for h in r["history"][1:]) and all(h["grad_norm"] > 0.01 for h in r["history"][1:])
    for a_, b_ in zip(r["params_by_epoch"], r["params_by_epoch"][1:]):
        assert math.dist(M.flatten(a_), M.flatten(b_)) <= 0.1 * 0.01 + 1e-12


def test_momentum_and_descent_helpers_match_the_oracle():
    xs, ts = M.split_xy(D, "train")
    m = M.momentum_path(0.8, -0.5, 0.05, 0.9, 5, xs, ts)
    ref = R.ref_momentum(0.8, -0.5, 0.05, 0.9, 5, xs, ts)
    assert [(p["w"], p["b"]) for p in m] == pytest.approx(ref)
    d = M.descent_path(0.8, -0.5, 0.2, 3, xs, ts)
    gw, gb = R.ref_linear_gradient(0.8, -0.5, xs, ts)
    assert (d[0]["gw"], d[0]["gb"]) == pytest.approx((gw, gb)) and d[1]["w"] == pytest.approx(0.8 - 0.2 * gw)
    assert M.linear_loss(0.6, 0.9, xs, ts) == pytest.approx(R.ref_linear_loss(0.6, 0.9, xs, ts))
    assert M.loss_grid(xs, ts)["loss"][0][0] == pytest.approx(R.ref_linear_loss(-1.0, -0.5, xs, ts))


def test_finite_differences_converge_then_degrade_for_tiny_steps():
    fx = S.BP
    f = lambda W: M.total_loss({"W": [W], "bh": [fx["bh"]], "V": [fx["V"]], "c": fx["c"]}, [fx["x"]], [fx["t"]])        # noqa: E731
    exact = M.backprop_trace(M.bp_params(), fx["x"], fx["t"])["d_W"]
    err = {h: abs(M.central_difference(f, fx["W"], h) - exact) for h in (1e-1, 1e-3, 1e-5, 1e-13)}
    assert err[1e-3] < err[1e-1] and err[1e-5] < err[1e-3] and err[1e-13] > err[1e-5]          # truncation error falls, then rounding error takes over
    fwd = M.forward_difference(f, fx["W"], 1e-3)
    assert abs(fwd - exact) > abs(M.central_difference(f, fx["W"], 1e-3) - exact)


def test_malformed_parameters_are_rejected():
    xs = [0.0, 1.0]
    with pytest.raises(ValueError):
        M.forward({"W": [1.0, 2.0], "bh": [0.0], "V": [1.0, 1.0], "c": 0.0}, xs)
    with pytest.raises(ValueError):
        M.forward({"W": [float("nan")], "bh": [0.0], "V": [1.0], "c": 0.0}, xs)
    with pytest.raises(ValueError):
        M.forward(_params(2), [float("inf")])
    with pytest.raises(ValueError):
        M.data_loss(_params(2), [0.0, 1.0], [0.5])
    with pytest.raises(ValueError):
        M.init_params(0, 1)


def test_every_scenario_constant_the_trainer_exposes_is_inside_its_own_bounds():
    assert S.WIDTH_RANGE[0] <= S.WIDTH_DEFAULT <= S.WIDTH_RANGE[1] and S.LR_RANGE[0] <= S.LR_DEFAULT <= S.LR_RANGE[1] and 1 <= S.EPOCHS_DEFAULT <= S.EPOCH_MAX
    for name, r in S.RUNS.items():
        M.TrainConfig(**{k: r[k] for k in ("width", "lr", "epochs", "seed")}).validate()
    assert M.TrainConfig().validate().to_dict()["epochs"] == S.EPOCHS_DEFAULT
