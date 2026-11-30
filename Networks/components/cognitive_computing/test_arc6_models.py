"""Arc 6 engine tests: the production Elman/BPTT trainer against the independent oracle, the worked product, bounds and validation, determinism, the train/validation contract, truncation and
clipping, the delay ladder, state leakage, and the controlled LSTM/GRU diagnostics. Properties and invariants are tested rather than one arbitrary trajectory."""

from __future__ import annotations

import copy
import math

import numpy as np
import pytest

from components.cognitive_computing import cc6_model as M
from components.cognitive_computing import cc6_reference as R
from components.cognitive_computing import cc6_scenarios as S


def _p(hidden: int, seed: int = 4) -> dict:
    return M.init_params(hidden, seed)


def close(a, b, tol: float = 1e-12) -> bool:
    return bool(np.allclose(np.asarray(a, float), np.asarray(b, float), atol=tol, rtol=0))


def _args(p: dict) -> tuple:
    return p["Wx"], p["Wh"], p["bh"], p["Wy"], p["by"]


# --- scenario ----------------------------------------------------------------------------------------------------------------------------------------------
def test_the_bench_is_balanced_fixed_and_a_longer_delay_only_appends_distractors():
    d = S.build_sequences(6)
    assert [s["cue"] for s in d["train"]] == [1.0, -1.0] * 4 and [s["cue"] for s in d["val"]] == [1.0, -1.0] * 4 and len(d["train"]) == len(d["val"]) == 8
    assert all(s["x"][0] == s["cue"] == s["target"] and len(s["x"]) == 7 and all(abs(v) <= S.DISTRACTOR_AMP for v in s["x"][1:]) for s in d["train"] + d["val"])
    assert [s["id"] for s in d["train"]] == [f"s{i}" for i in range(8)] and [s["id"] for s in d["val"]] == [f"v{i}" for i in range(8)]
    short, long_ = S.build_sequences(3), S.build_sequences(9)
    for a, b in zip(short["train"] + short["val"], long_["train"] + long_["val"]):
        assert b["x"][:4] == a["x"] and (a["cue"], a["target"]) == (b["cue"], b["target"])    # the delay sweep changes the delay and nothing else
    assert S.build_sequences(6) == d
    for bad in (0, 12, 2.5, "6", True, None):
        with pytest.raises(ValueError):
            S.build_sequences(bad)
    with pytest.raises(ValueError, match="unknown dataset"):
        S.build_sequences(4, "nope")
    assert S.build_sequences(11)["train"][0]["x"].__len__() == 12 == S.DELAY_RANGE[1] + 1


# --- the Elman cell against the oracle ----------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("hidden", [1, 2, 3])
def test_forward_loss_and_bptt_agree_with_the_oracle(hidden):
    p = _p(hidden)
    for s in S.build_sequences(5)["train"][:3]:
        hs, y = R.ref_forward(*_args(p), s["x"])
        f = M.forward(p, s["x"])
        assert f["y"] == pytest.approx(y, abs=1e-12) and np.allclose([list(h) for h in f["h"]], hs, atol=1e-12)
        assert M.loss(p, s["x"], s["target"]) == pytest.approx(R.ref_loss(*_args(p), s["x"], s["target"]), abs=1e-12)
        for w in (None, 3, 1):
            g, r = M.bptt(p, s["x"], s["target"], w), R.ref_bptt(*_args(p), s["x"], s["target"], w)
            for k in ("Wx", "Wh", "bh", "Wy"):
                assert close(g["grads"][k], r[k]), (k, w)
            assert g["grads"]["by"] == pytest.approx(r["by"], abs=1e-12) and g["horizon"] == pytest.approx(r["horizon"], abs=1e-12) and [d[0] for d in g["delta"]][-1] == pytest.approx(r["delta"][-1][0])


def test_truncated_bptt_zeroes_the_omitted_steps_and_changes_the_gradient():
    p = _p(2)
    s = S.build_sequences(6)["train"][0]
    full, trunc = M.bptt(p, s["x"], s["target"]), M.bptt(p, s["x"], s["target"], window=3)
    assert trunc["window"] == 3 and trunc["delta"][:4] == [[0.0, 0.0]] * 4 and trunc["delta"][4:] == full["delta"][4:] and trunc["horizon"][:4] == [0.0] * 4
    assert trunc["grads"]["Wx"] != full["grads"]["Wx"] and M.bptt(p, s["x"], s["target"], window=7)["grads"] == full["grads"]
    for bad in (0, 8):
        with pytest.raises(ValueError):
            M.bptt(p, s["x"], s["target"], window=bad)


def test_the_bptt_gradient_passes_a_central_difference_check_and_a_bad_step_shows_up():
    p = _p(2)
    s = S.build_sequences(4)["train"][1]
    good = M.gradient_check(p, s["x"], s["target"], 1e-5)
    assert len(good) == 2 + 4 + 2 + 2 + 1 and max(r["abs_error"] for r in good) < 1e-7
    assert max(r["abs_error"] for r in M.gradient_check(p, s["x"], s["target"], 0.1)) > max(r["abs_error"] for r in good)
    for bad in (0.0, -1e-3, 0.5, float("nan")):
        with pytest.raises(ValueError):
            M.gradient_check(p, s["x"], s["target"], bad)


def test_the_gradient_horizon_shrinks_toward_the_cue_for_a_contracting_cell():
    p = {"Wx": [0.9], "Wh": [[0.4]], "bh": [0.0], "Wy": [1.0], "by": 0.0}
    hz = M.horizon(p, [1.0, 0.1, 0.1, 0.1, 0.1, 0.1], 1.0)
    assert all(a < b for a, b in zip(hz, hz[1:])) and hz[-1] / hz[0] > 100
    assert M.path_factor(0.8, 0.6) == pytest.approx(0.512) and M.path_product(0.4, 4) == pytest.approx(0.0256) == pytest.approx(float(R.WORKED_AFTER[4]))
    assert M.path_series(1.6 * 0.96, 8)[-1] > 1 and M.path_series(1e3, 12)[-1] == 1e6 and all(math.isfinite(v) for v in M.path_series(1e3, 40, cap=1e6))
    with pytest.raises(ValueError):
        M.path_product(0.4, 41)
    with pytest.raises(ValueError):
        M.path_series(0.4, 0)


# --- trainer ------------------------------------------------------------------------------------------------------------------------------------------------
def test_training_is_deterministic_and_matches_the_oracle_trainer():
    data = S.build_sequences(4)
    cfg = {"hidden": 2, "lr": 0.1, "epochs": 8, "seed": 3}
    a, b = M.train(data, cfg), M.train(data, cfg)
    assert a == b and a["gradient_sequences"] == [f"s{i}" for i in range(8)] and a["evaluation_sequences"] == [f"v{i}" for i in range(8)]
    p0 = M.init_params(2, 3)
    traj = R.ref_train(p0, [(s["x"], s["target"]) for s in data["train"]], 0.1, 8)
    for k in (0, 4, 8):
        Wx, Wh, bh, Wy, by = traj[k]
        got = a["params_by_epoch"][k]
        assert close(got["Wx"], Wx, 1e-10) and close(got["Wh"], Wh, 1e-10) and close(got["bh"], bh, 1e-10) and close(got["Wy"], Wy, 1e-10) and got["by"] == pytest.approx(by, abs=1e-10)
    assert a["history"][8]["train_loss"] == pytest.approx(sum(R.ref_loss(*traj[8], s["x"], s["target"]) for s in data["train"]) / 8, abs=1e-10)
    assert a["history"][8]["train_recall"] == R.ref_recall(traj[8], [(s["x"], s["target"]) for s in data["train"]])


@pytest.mark.parametrize("bad", [{"hidden": 0}, {"hidden": 4}, {"hidden": 1.5}, {"lr": 0.0005}, {"lr": 0.25}, {"lr": float("nan")}, {"lr": float("inf")}, {"epochs": 0}, {"epochs": 301}, {"epochs": 2.5}, {"seed": -1}, {"seed": 10_001},
                                 {"clip": 0.0}, {"clip": -1.0}, {"clip": float("nan")}, {"clip": 1000.0}, {"window": 0}, {"window": 13}])
def test_out_of_range_or_non_finite_settings_are_refused_before_any_computation(bad):
    cfg = {"hidden": 1, "lr": 0.1, "epochs": 5, "seed": 1, **bad}
    with pytest.raises(ValueError):
        M.train(S.build_sequences(4), cfg)
    assert M.validate_setting(next(iter(bad)), bad[next(iter(bad))]) is not None
    with pytest.raises(ValueError, match="longer than the sequence"):
        M.train(S.build_sequences(2), {"hidden": 1, "lr": 0.1, "epochs": 2, "seed": 1, "window": 6})


def test_boundary_settings_are_accepted_and_the_message_helper_covers_the_delay():
    for cfg in ({"hidden": 1, "lr": 0.001, "epochs": 1}, {"hidden": 3, "lr": 0.2, "epochs": 12, "clip": 100.0, "window": 12}):
        r = M.train(S.build_sequences(11), cfg)
        assert all(math.isfinite(v) for h in r["history"] for v in (h["train_loss"], h["val_loss"]))
    assert M.validate_setting("lr", 0.1) is None and M.validate_setting("hidden", 3) is None and M.validate_setting("delay", 10) is None
    assert "delay must be" in M.validate_setting("delay", 0) and "learning rate" in M.validate_setting("lr", float("nan"))


def test_gradients_use_the_training_sequences_only():
    data = S.build_sequences(4)
    r = M.train(data, {"hidden": 1, "lr": 0.1, "epochs": 30, "seed": 5})
    other = copy.deepcopy(data)
    for s in other["val"]:
        s["target"] = -s["target"]                                                              # corrupt every validation label
    r2 = M.train(other, {"hidden": 1, "lr": 0.1, "epochs": 30, "seed": 5})
    assert r2["params_by_epoch"] == r["params_by_epoch"] and [h["train_loss"] for h in r2["history"]] == [h["train_loss"] for h in r["history"]]
    assert [h["val_loss"] for h in r2["history"]] != [h["val_loss"] for h in r["history"]]


def test_clipping_bounds_the_global_norm_and_keeps_the_direction():
    p = _p(2)
    g = M.batch_grads(p, S.build_sequences(4)["train"])
    c, norm, was = M.clip_gradient(g, 1e-3)
    assert was and norm > 1e-3 and M.grad_norm(c) == pytest.approx(1e-3)
    a, b = np.asarray(M.flatten(g)), np.asarray(M.flatten(c))
    assert np.allclose(b / np.linalg.norm(b), a / np.linalg.norm(a))
    same, _n, w2 = M.clip_gradient(g, 1e6)
    assert not w2 and same == g
    r = M.train(S.build_sequences(4), {"hidden": 2, "lr": 0.1, "epochs": 5, "seed": 5, "clip": 1e-3})
    assert all(h["clipped"] for h in r["history"][1:])
    for a_, b_ in zip(r["params_by_epoch"], r["params_by_epoch"][1:]):
        assert math.dist(M.flatten(a_), M.flatten(b_)) <= 0.1 * 1e-3 + 1e-12
    assert M.clip_norm([6.0, 8.0], 5.0) == ([3.0, 4.0], 10.0) and M.clip_norm([0.3, 0.4], 5.0)[0] == [0.3, 0.4]


def test_the_tiny_cell_learns_a_short_delay_and_the_ladder_shows_where_it_stops():
    short = M.train(S.build_sequences(3), S.LADDER_CONFIG)
    assert short["history"][-1]["train_loss"] < 0.01 and short["history"][-1]["val_recall"] == 1.0 and short["history"][0]["train_loss"] > 0.4
    lad = M.ladder()
    assert [r["delay"] for r in lad] == list(range(1, 11)) and all(r["val_recall"] == 1.0 for r in lad[:4]) and all(r["val_recall"] <= 0.75 for r in lad[4:])
    assert lad == M.ladder() and M.ladder((2,))[0]["val_recall"] == 1.0
    wide = M.train(S.build_sequences(8), {**S.LADDER_CONFIG, "hidden": 3})
    assert wide["history"][-1]["val_recall"] > M.train(S.build_sequences(8), S.LADDER_CONFIG)["history"][-1]["val_recall"]            # capacity can bridge a delay


def test_state_carried_across_sequences_is_a_boundary_bug_with_a_measurable_cost():
    p = M.final_params(M.train(S.build_sequences(4), S.LADDER_CONFIG))
    va = S.build_sequences(4)["val"]
    assert M.stream_recall(p, va, True) == 1.0 and M.stream_recall(p, va, False) < 1.0
    ref = (p["Wx"], p["Wh"], p["bh"], p["Wy"], p["by"])
    pairs = [(s["x"], s["target"]) for s in va]
    assert M.stream_recall(p, va, True) == R.ref_stream_recall(ref, pairs, True) and M.stream_recall(p, va, False) == R.ref_stream_recall(ref, pairs, False)
    f0 = M.forward(p, va[0]["x"])
    assert M.forward(p, va[0]["x"], f0["h"][-1])["y"] != f0["y"]                                # a carried state changes the readout


def test_with_distractor_preserves_the_cue_and_target_and_validates_the_position():
    s = S.build_sequences(4)["val"][1]
    m = M.with_distractor(s, 2, 0.7)
    assert m["x"][2] == 0.7 and m["x"][0] == s["x"][0] and m["target"] == s["target"] and s["x"][2] != 0.7
    for pos in (0, 5):
        with pytest.raises(ValueError):
            M.with_distractor(s, pos, 0.1)
    with pytest.raises(ValueError):
        M.with_distractor(s, 1, float("nan"))
    assert M.hidden_trace(_p(1), s["x"]) == [float(h[0]) for h in M.forward(_p(1), s["x"])["h"]]


def test_malformed_parameters_and_sequences_are_rejected():
    p = _p(2)
    with pytest.raises(ValueError):
        M.forward({**p, "Wh": [[0.0]]}, [1.0])
    with pytest.raises(ValueError):
        M.forward({**p, "Wx": [float("nan"), 0.0]}, [1.0])
    with pytest.raises(ValueError):
        M.forward(p, [])
    with pytest.raises(ValueError):
        M.forward(p, [1.0] * 13)
    with pytest.raises(ValueError):
        M.forward(p, [1.0, float("inf")])
    with pytest.raises(ValueError):
        M.init_params(0, 1)
    assert M.saturation_row(3.0)["tanh_prime"] == pytest.approx(1 - math.tanh(3.0) ** 2) and M.saturation_row(0.0)["tanh_prime"] == 1.0


# --- controlled LSTM / GRU diagnostics ----------------------------------------------------------------------------------------------------------------------
def test_lstm_and_gru_runs_match_the_oracle_and_the_hand_examples():
    for name, prof in S.PROFILES.items():
        mine, ref = M.lstm_run(S.GATE_SEQ, prof), R.ref_lstm_run(S.GATE_SEQ, prof["f"], prof["i"], prof["o"])
        assert [s["c"] for s in mine] == pytest.approx([s["c"] for s in ref], abs=1e-12) and [s["h"] for s in mine] == pytest.approx([s["h"] for s in ref], abs=1e-12), name
    for name, prof in S.GRU_PROFILES.items():
        mine, ref = M.gru_run(S.GATE_SEQ, prof), R.ref_gru_run(S.GATE_SEQ, prof["z"], prof["r"])
        assert [s["h"] for s in mine] == pytest.approx([s["h"] for s in ref], abs=1e-12), name
    s = M.lstm_step(0.0, 0.0, S.LSTM_STEP["c_prev"], math.log(9), math.log(3 / 7), math.log(7 / 3), wg=0.0, bg=math.atanh(0.8))
    assert (s["keep"], s["write"], s["c"]) == pytest.approx((0.45, 0.24, 0.69)) and s["h"] == pytest.approx(0.7 * math.tanh(0.69)) and (s["f"], s["i"], s["o"]) == pytest.approx((0.9, 0.3, 0.7))
    g = M.gru_step(0.4, 0.8, math.log(7 / 3), math.log(4 / 6), wn=1.5)
    assert g["reset_h"] == pytest.approx(0.32) and g["keep"] == pytest.approx(0.56) and g["h"] == pytest.approx(g["keep"] + g["write"])
    assert M.gru_step_without_reset(0.4, 0.8, math.log(7 / 3), wn=1.5)["n"] != g["n"]


def test_the_gate_schedules_show_the_documented_behaviours_and_they_are_not_trained_models():
    stats = {n: M.lstm_run(S.GATE_SEQ, p) for n, p in S.PROFILES.items()}
    assert abs(stats["forgetful"][-1]["c"]) < 0.3 * abs(stats["forgetful"][0]["c"]) and abs(stats["keeper"][-1]["c"]) > 0.7 * abs(stats["keeper"][0]["c"])
    assert sum(abs(s["write"]) for s in stats["open_all"][1:]) > 0.5 * abs(stats["open_all"][0]["c"]) > sum(abs(s["write"]) for s in stats["keeper"][1:])
    closed = M.gru_run(S.GATE_SEQ, S.GRU_PROFILES["closed"])
    assert max(abs(s["h"]) for s in closed) < 0.1                                               # a closed update gate never writes the cue into a zero state
    for bad in ({"f": (0.0,), "i": (0.0,) * 6, "o": (0.0,) * 6}, ):
        with pytest.raises(ValueError):
            M.lstm_run(S.GATE_SEQ, bad)
    with pytest.raises(ValueError):
        M.gru_run([1.0] * 13, S.GRU_PROFILES["keeper"])
    with pytest.raises(ValueError):
        M.lstm_run([float("nan")], {"f": (0.0,), "i": (0.0,), "o": (0.0,)})


def test_the_inventory_counts_blocks_and_multiply_adds():
    for h in (1, 3, 8):
        inv, ref = M.inventory(h), R.ref_inventory(h)
        assert {k: v["params"] for k, v in inv.items()} == ref and inv["lstm"]["gates"] == 4 and inv["gru"]["gates"] == 3 and inv["elman"]["gates"] == 0
    assert M.inventory(1)["lstm"]["params"] == 12 and M.inventory(3)["lstm"]["params"] / M.inventory(3)["gru"]["params"] == pytest.approx(4 / 3)
    for bad in (0, 17, 2.5):
        with pytest.raises(ValueError):
            M.inventory(bad)


def test_every_scenario_constant_the_trainer_exposes_is_inside_its_own_bounds():
    assert S.HIDDEN_RANGE[0] <= S.HIDDEN_DEFAULT <= S.HIDDEN_RANGE[1] and S.LR_RANGE[0] <= S.LR_DEFAULT <= S.LR_RANGE[1] and 1 <= S.EPOCHS_DEFAULT <= S.EPOCH_MAX
    M.TrainConfig(**S.LADDER_CONFIG).validate()
    assert M.TrainConfig().validate().to_dict()["epochs"] == S.EPOCHS_DEFAULT and S.DELAY_RANGE == (1, 11) and max(S.LADDER) == 10 <= S.DELAY_RANGE[1]
