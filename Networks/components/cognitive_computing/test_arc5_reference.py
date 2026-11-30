"""Arc 5 oracle tests: the independent reference imports only `math` and `fractions`, reproduces the hand-derived worked example exactly, and its chain-rule gradients agree with its own
secondary finite-difference diagnostic. The production engine is compared with this oracle in test_arc5_models.py - never with itself."""

from __future__ import annotations

import ast
import math
import pathlib
from fractions import Fraction as Fr

import pytest

from components.cognitive_computing import cc5_reference as R

PKG = pathlib.Path(__file__).resolve().parent


def test_the_oracle_imports_only_math_and_fractions():
    tree = ast.parse((PKG / "cc5_reference.py").read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add((node.module or "").split(".")[0])
    assert mods <= {"__future__", "math", "fractions"}, mods


def test_the_worked_example_is_exact_in_rationals():
    w = R.ref_worked()
    assert (w["yhat"], w["e"], w["loss"]) == (R.WORKED_YHAT, R.WORKED_E, R.WORKED_LOSS) == (Fr(1, 2), Fr(-1, 2), Fr(1, 8))
    assert (w["dw"], w["db"], w["w2"], w["b2"]) == (R.WORKED_DW, R.WORKED_DB, R.WORKED_W2, R.WORKED_B2) == (Fr(-1), Fr(-1, 2), Fr(3, 10), Fr(3, 20))
    assert (w["yhat2"], w["loss2"]) == (R.WORKED_YHAT2, R.WORKED_LOSS2) == (Fr(3, 4), Fr(1, 32))
    assert float(w["loss2"]) == 0.03125 and w["loss2"] < w["loss"]


def test_the_large_rate_what_if_overshoots_exactly():
    big = R.ref_worked(eta=Fr(4, 5))
    assert (big["w2"], big["b2"], big["yhat2"], big["e2"], big["loss2"]) == (R.WORKED_ETA_08["w"], R.WORKED_ETA_08["b"], R.WORKED_ETA_08["yhat"], R.WORKED_ETA_08["e"], R.WORKED_ETA_08["loss"])
    assert big["loss2"] > big["loss"]                                                          # the step made the loss worse


@pytest.mark.parametrize("eta", [0.01, 0.1, 0.2, 0.35, 0.8])
def test_the_error_contracts_by_the_closed_form_factor_each_step(eta):
    x, t, w, b = 2.0, 1.0, 0.2, 0.1
    e = w * x + b - t
    for k in range(1, 7):
        gw, gb = e * x, e
        w, b = w - eta * gw, b - eta * gb
        e = w * x + b - t
        assert e == pytest.approx(R.ref_error_after(k, eta), rel=1e-9, abs=1e-12)
    assert R.ref_contraction(0.1) == pytest.approx(0.5) and R.ref_contraction(0.2) == pytest.approx(0.0, abs=1e-12) and R.ref_contraction(0.8) == pytest.approx(-3.0)


def test_the_one_hidden_unit_fixture_matches_hand_arithmetic():
    b = R.ref_backprop_fixture()
    assert b["z"] == pytest.approx(0.85) and b["h"] == pytest.approx(math.tanh(0.85)) and b["h"] == pytest.approx(0.69107, abs=1e-5)
    assert b["yhat"] == pytest.approx(0.8 * math.tanh(0.85) + 0.2) and b["e"] == pytest.approx(b["yhat"] - 0.1)
    assert b["d_W"] == pytest.approx(b["e"] * 0.8 * (1 - b["h"] ** 2) * 1.5) and b["d_bh"] == pytest.approx(b["delta"]) and b["d_V"] == pytest.approx(b["e"] * b["h"])
    assert b["d_W"] == pytest.approx(0.40928, abs=1e-4) and b["tanh_prime"] == pytest.approx(0.52242, abs=1e-4)
    b2 = R.ref_backprop_fixture(-1.0, 0.5, 0.7, -0.2, -0.6, 0.3)
    assert b2["z"] == pytest.approx(-0.9) and b2["d_V"] < 0 < b2["d_c"] and b2["d_W"] == pytest.approx(-b2["delta"])          # x = -1 flips the sign of dW relative to delta


@pytest.mark.parametrize("width,l2", [(1, 0.0), (3, 0.0), (3, 0.02), (5, 0.05)])
def test_chain_rule_gradients_agree_with_central_differences(width, l2):
    W = [0.3 * (j + 1) * (-1) ** j for j in range(width)]
    bh = [0.1 * j - 0.2 for j in range(width)]
    V = [0.4 - 0.15 * j for j in range(width)]
    c = 0.05
    xs, ts = [-1.0, -0.4, 0.2, 0.9], [0.58, 0.2, 0.5, 0.6]
    gW, gb, gV, gc = R.ref_gradients(W, bh, V, c, xs, ts, l2)
    for j in range(width):
        for name, vec, g in (("W", W, gW), ("b", bh, gb), ("V", V, gV)):
            def f(v, name=name, vec=vec, j=j):
                p = list(vec)
                p[j] = v
                args = {"W": W, "b": bh, "V": V}
                args[name] = p
                return R.ref_loss(args["W"], args["b"], args["V"], c, xs, ts, l2)
            assert g[j] == pytest.approx(R.ref_central_difference(f, vec[j]), abs=1e-7), (name, j)
    assert gc == pytest.approx(R.ref_central_difference(lambda v: R.ref_loss(W, bh, V, v, xs, ts, l2), c), abs=1e-7)


def test_the_oracle_trainer_lowers_the_loss_and_clipping_bounds_the_step():
    xs, ts = [-1.0, -0.5, 0.0, 0.5, 1.0], [0.58, 0.17, 0.58, 0.67, 0.58]
    traj = R.ref_train([1.0, -1.0], [0.1, 0.2], [0.3, -0.3], 0.0, xs, ts, 0.1, 30)
    losses = [R.ref_loss(W, b, V, c, xs, ts) for W, b, V, c in traj]
    assert all(b <= a + 1e-12 for a, b in zip(losses, losses[1:])) and losses[-1] < losses[0]
    clipped = R.ref_train([1.0, -1.0], [0.1, 0.2], [0.3, -0.3], 0.0, xs, ts, 0.1, 1, clip=0.01)
    step = math.sqrt(sum((a - b) ** 2 for a, b in zip(clipped[1][0] + clipped[1][1] + clipped[1][2], traj[0][0] + traj[0][1] + traj[0][2])))
    assert step <= 0.1 * 0.01 + 1e-12                                                          # lr * clip threshold bounds the move


def test_clipping_and_momentum_helpers():
    clipped, norm = R.ref_clip([3.0, 4.0], 2.0)
    assert norm == pytest.approx(5.0) and clipped == pytest.approx([1.2, 1.6]) and math.hypot(*clipped) == pytest.approx(2.0)
    untouched, n2 = R.ref_clip([0.3, 0.4], 2.0)
    assert untouched == [0.3, 0.4] and n2 == pytest.approx(0.5)
    xs, ts = [-1.0, -0.5, 0.0, 0.5, 1.0], [0.58, 0.17, 0.58, 0.67, 0.58]
    plain = R.ref_momentum(0.8, -0.5, 0.05, 0.0, 1, xs, ts)
    gw, gb = R.ref_linear_gradient(0.8, -0.5, xs, ts)
    assert plain[1] == pytest.approx((0.8 - 0.05 * gw, -0.5 - 0.05 * gb))                      # mu = 0 is plain descent


def test_a_node_feeding_two_paths_sums_the_contributions():
    s = R.ref_shared_node()
    assert s["ds_du"] == pytest.approx(1.5) and s["paths"] == (2.0, -0.5) and s["s"] == pytest.approx(2.25)


def test_the_oracle_data_rebuild_has_the_documented_split():
    rows = R.ref_rows()
    assert len(rows) == 9 and rows[0] == (-1.0, pytest.approx(0.58)) and R.REF_TRAIN == [0, 2, 4, 6, 8] and R.REF_VAL == [1, 3, 5, 7]
    assert rows[4][1] == pytest.approx(0.58) and rows[2][1] == pytest.approx(0.17)
