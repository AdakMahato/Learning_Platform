"""Arc 6 oracle tests: the independent reference imports only `math` and `fractions`, reproduces the hand-derived worked product and the gate arithmetic exactly, and its loop BPTT agrees
with its own secondary finite-difference diagnostic. The production engine is compared with this oracle in test_arc6_models.py - never with itself."""

from __future__ import annotations

import ast
import math
import pathlib
from fractions import Fraction as Fr

import pytest

from components.cognitive_computing import cc6_reference as R

PKG = pathlib.Path(__file__).resolve().parent
P1 = dict(Wx=[0.9], Wh=[[0.6]], bh=[0.1], Wy=[1.2], by=-0.1)
XS = [1.0, 0.3, -0.2]


def test_the_oracle_imports_only_math_and_fractions():
    tree = ast.parse((PKG / "cc6_reference.py").read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add((node.module or "").split(".")[0])
    assert mods <= {"__future__", "math", "fractions"}, mods


def test_the_worked_vanishing_product_is_exact_in_rationals():
    assert R.WORKED_FACTOR == Fr(2, 5) and R.WORKED_AFTER == {1: Fr(2, 5), 2: Fr(4, 25), 4: Fr(16, 625)}
    assert float(R.WORKED_AFTER[4]) == 0.0256 and R.WORKED_AFTER[4] == R.WORKED_FACTOR ** 4 and R.ref_path_product(0.4, 4) == pytest.approx(0.0256)
    assert R.ref_path_product(1.536, 6) > 13 > R.ref_path_product(0.4, 6)                       # a factor above 1 grows, below 1 shrinks


def test_the_three_step_fixture_matches_hand_arithmetic():
    hs, y = R.ref_forward(**P1, xs=XS)
    h = [r[0] for r in hs]
    assert h[0] == pytest.approx(R.H0_FIXTURE) and h[0] == pytest.approx(0.7615941559557649)
    assert h[1] == pytest.approx(math.tanh(0.9 * 0.3 + 0.6 * h[0] + 0.1)) and h[2] == pytest.approx(math.tanh(0.9 * -0.2 + 0.6 * h[1] + 0.1))
    assert y == pytest.approx(1.2 * h[2] - 0.1) and R.ref_loss(**P1, xs=XS, target=1.0) == pytest.approx(0.5 * (y - 1.0) ** 2)
    assert (round(h[1], 4), round(h[2], 4), round(y, 4)) == (0.6788, 0.3161, 0.2793)


@pytest.mark.parametrize("hidden", [1, 2, 3])
@pytest.mark.parametrize("window", [None, 2])
def test_loop_bptt_matches_central_differences_when_the_window_is_full(hidden, window):
    Wx = [0.9, -0.4, 0.5][:hidden]
    Wh = [[0.5 * (-1) ** (i + j) * 0.8 / (1 + i + j) for j in range(hidden)] for i in range(hidden)]
    bh, Wy, by = [0.05 * i for i in range(hidden)], [0.7, -0.3, 0.4][:hidden], 0.1
    xs = [1.0, 0.2, -0.3, 0.25]
    g = R.ref_bptt(Wx, Wh, bh, Wy, by, xs, 1.0, window)
    if window is not None:                                                                      # a truncated gradient is NOT the true gradient (that is the point of truncation)
        full = R.ref_bptt(Wx, Wh, bh, Wy, by, xs, 1.0)
        assert any(abs(a - b) > 1e-6 for a, b in zip(g["Wx"], full["Wx"]))
        assert g["delta"][0] == [0.0] * hidden and g["delta"][-1] == full["delta"][-1]
        return
    for i in range(hidden):
        for name, vec in (("Wx", Wx), ("bh", bh), ("Wy", Wy)):
            def f(v, name=name, vec=vec, i=i):
                p = {"Wx": Wx, "bh": bh, "Wy": Wy}
                q = list(vec)
                q[i] = v
                p[name] = q
                return R.ref_loss(p["Wx"], Wh, p["bh"], p["Wy"], by, xs, 1.0)
            assert g[name][i] == pytest.approx(R.ref_central_difference(f, vec[i]), abs=1e-7), (name, i)
        for j in range(hidden):
            def f(v, i=i, j=j):
                W = [list(r) for r in Wh]
                W[i][j] = v
                return R.ref_loss(Wx, W, bh, Wy, by, xs, 1.0)
            assert g["Wh"][i][j] == pytest.approx(R.ref_central_difference(f, Wh[i][j]), abs=1e-7), (i, j)


def test_the_gradient_horizon_shrinks_toward_the_cue_for_a_contracting_cell():
    g = R.ref_bptt([0.9], [[0.4]], [0.0], [1.0], 0.0, [1.0, 0.1, 0.1, 0.1, 0.1, 0.1], 1.0)
    h = g["horizon"]
    assert all(h[t] < h[t + 1] for t in range(len(h) - 1))                                      # earlier steps carry less gradient


def test_lstm_and_gru_single_steps_match_hand_values():
    s = R.ref_lstm_step(0.0, 0.0, 0.5, math.log(9), math.log(3 / 7), math.log(7 / 3), wg=0.0, bg=math.atanh(0.8))        # f = 0.9, i = 0.3, o = 0.7, g = 0.8
    assert (s["f"], s["i"], s["o"], s["g"]) == pytest.approx((0.9, 0.3, 0.7, 0.8)) and s["c"] == pytest.approx(R.LSTM_EXAMPLE["c"]) and s["c"] == pytest.approx(0.69) and s["h"] == pytest.approx(0.7 * math.tanh(0.69))
    z, r = math.log(7 / 3), math.log(4 / 6)                                                      # z = 0.7, r = 0.4
    g = R.ref_gru_step(0.4, 0.8, z, r, wn=1.5, un=0.5, bn=0.0)
    assert (g["z"], g["r"]) == pytest.approx((0.7, 0.4)) and g["n"] == pytest.approx(math.tanh(1.5 * 0.4 + 0.5 * 0.4 * 0.8)) and g["h"] == pytest.approx(0.3 * g["n"] + 0.7 * 0.8)
    assert R.GRU_EXAMPLE["reset_h"] == pytest.approx(0.32) and R.GRU_EXAMPLE["pre"] == pytest.approx(0.76) and R.GRU_EXAMPLE["keep"] == pytest.approx(0.56)


def test_gated_runs_follow_their_schedules():
    keeper = R.ref_lstm_run([1.0, 0.3, -0.25], (4.0, 4.0, 4.0), (2.0, -3.0, -3.0), (2.0, 2.0, 2.0))
    assert keeper[0]["c"] == pytest.approx(R.sigmoid(2.0) * math.tanh(1.5)) and abs(keeper[2]["c"] - keeper[0]["c"]) < 0.1
    forget = R.ref_lstm_run([1.0, 0.3, -0.25], (-4.0,) * 3, (2.0,) * 3, (2.0,) * 3)
    assert abs(forget[0]["c"]) > 0.5 > abs(forget[1]["c"]) or abs(forget[2]["c"]) < abs(forget[0]["c"])
    closed = R.ref_gru_run([1.0, 0.3], (3.0, 3.0), (2.0, 2.0))
    assert abs(closed[-1]["h"]) < 0.1                                                              # z near 1 from the start never writes the cue (h starts at 0)


def test_inventory_clip_and_recall_helpers():
    assert R.ref_inventory(1) == {"elman": 3, "gru": 9, "lstm": 12} and R.ref_inventory(3) == {"elman": 15, "gru": 45, "lstm": 60}
    clipped, norm = R.ref_clip([6.0, 8.0], 5.0)
    assert norm == pytest.approx(10.0) and clipped == pytest.approx([3.0, 4.0]) and clipped == pytest.approx(list(R.CLIP_EXAMPLE["clipped"]))
    assert R.ref_clip([0.3, 0.4], 5.0) == ([0.3, 0.4], pytest.approx(0.5))
    seqs = [([1.0, 0.1], 1.0), ([-1.0, 0.1], -1.0)]
    perfect = ([5.0], [[1.0]], [0.0], [1.0], 0.0)
    assert R.ref_recall(perfect, seqs) == 1.0 and R.ref_stream_recall(perfect, seqs, True) == 1.0


def test_the_oracle_trainer_lowers_the_loss():
    seqs = [([1.0, 0.1, -0.2], 1.0), ([-1.0, 0.3, 0.2], -1.0)]
    traj = R.ref_train(dict(Wx=[0.8], Wh=[[0.3]], bh=[0.0], Wy=[0.5], by=0.0), seqs, 0.1, 40)
    losses = [sum(R.ref_loss(*p, xs, t) for xs, t in seqs) / 2 for p in traj]
    assert losses[-1] < 0.5 * losses[0] and all(b <= a + 1e-9 for a, b in zip(losses, losses[1:]))
