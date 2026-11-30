"""Arc 1 pure-engine tests: canonical network, neuron arithmetic, activations, shapes, boundary edge cases, surface, XOR.
Expected values here are hand-derived literals (or come from the independent oracle), never read back from production code."""

from __future__ import annotations

import math

import pytest

from components.cognitive_computing import cc1_ffn_figures as figs
from components.cognitive_computing import cc1_ffn_model as m
from components.cognitive_computing import cc1_ffn_reference as ref

TOL = 1e-6


# --- canonical parameters --------------------------------------------------------------------------------------------------------------------------

def test_canonical_parameters_and_shapes():
    net = m.canonical_network()
    assert net.widths == (2, 2, 1)
    assert net.layers[0].W == ((1.0, 1.0), (1.0, -1.0)) and net.layers[0].b == (-0.8, 0.2)
    assert net.layers[1].W == ((1.2, 0.5),) and net.layers[1].b == (-0.4,)
    assert (net.layers[0].activation, net.layers[1].activation) == ("relu", "sigmoid")
    assert [m.matrix_shape(layer.W) for layer in net.layers] == [(2, 2), (1, 2)]
    assert m.THRESHOLD == 0.5 and m.PARAMETER_SOURCE == "explicit_demo_parameters"
    assert set(m.ACTIVATIONS) == {"identity", "relu", "sigmoid", "tanh"}


@pytest.mark.parametrize("pid", list(ref.HAND_TRACES))
def test_p1_to_p6_match_hand_derived_traces(pid):
    x, z1, a1, z2, s, label = ref.HAND_TRACES[pid]
    assert m.CANONICAL_POINTS[pid] == x
    t = m.forward_canonical(pid)
    assert t["layers"][0]["z"] == pytest.approx(z1, abs=TOL)
    assert t["layers"][0]["a"] == pytest.approx(a1, abs=TOL)
    assert t["output_z"] == pytest.approx(z2, abs=TOL)
    assert t["score"] == pytest.approx(s, abs=TOL)
    assert t["label"] == label
    assert len(t["layers"]) == 2 and t["layers"][0]["shape_z"] == (2, 1) and t["layers"][1]["shape_z"] == (1, 1)


def test_score_label_and_trace_agree_everywhere():
    for pid in m.CANONICAL_POINTS:
        t = m.forward_canonical(pid)
        assert t["score"] == t["layers"][-1]["a"][0] == m.sigmoid(t["output_z"])
        assert t["label"] == (1 if t["score"] >= 0.5 else 0)


def test_forward_is_deterministic():
    assert m.forward(m.CANONICAL, (0.37, 0.91)) == m.forward(m.CANONICAL, (0.37, 0.91))


# --- single neuron -----------------------------------------------------------------------------------------------------------------------------------

def test_worked_neuron_example_step_by_step():
    n = m.m1_neuron()
    assert n["contributions"] == pytest.approx((1.2, -0.3), abs=1e-12)
    assert n["weighted_sum"] == pytest.approx(0.9) and n["z"] == pytest.approx(0.5) and n["a"] == pytest.approx(0.5)


@pytest.mark.parametrize("b,z,a", [(-0.4, 0.5, 0.5), (-1.0, -0.1, 0.0), (0.0, 0.9, 0.9)])
def test_bias_variants_from_the_design(b, z, a):
    n = m.m1_neuron(b=b)
    assert n["z"] == pytest.approx(z) and n["a"] == pytest.approx(a)


def test_signed_zero_and_positive_weights():
    assert m.neuron((0.5, 0.5), (2.0, 0.0), 0.0, "identity")["contributions"] == (1.0, 0.0)
    assert m.neuron((0.5, 0.5), (-2.0, 3.0), 0.0, "identity")["contributions"] == (-1.0, 1.5)
    assert m.neuron((0.0, 0.0), (5.0, 5.0), 0.25, "identity")["z"] == 0.25      # bias still acts when every input is zero


def test_bias_only_moves_z_by_the_bias_difference():
    a, b = m.m1_neuron(b=-0.4), m.m1_neuron(b=0.6)
    assert a["contributions"] == b["contributions"]
    assert b["z"] - a["z"] == pytest.approx(1.0)


# --- activations --------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("z", sorted(ref.ACTIVATION_REFERENCE))
def test_activation_reference_values(z):
    for name, expected in zip(("identity", "relu", "sigmoid", "tanh"), ref.ACTIVATION_REFERENCE[z]):
        assert m.activate(name, z) == pytest.approx(expected, abs=1e-9), (name, z)


def test_relu_negative_zero_positive():
    assert m.activate("relu", -2.5) == 0.0 and m.activate("relu", 0.0) == 0.0 and m.activate("relu", 3.0) == 3.0


def test_sigmoid_half_and_breakdown():
    assert m.sigmoid(0.5) == pytest.approx(ref.SIGMOID_HALF, abs=1e-9)
    bd = m.sigmoid_breakdown(0.5)
    assert bd["exp_neg_z"] == pytest.approx(math.exp(-0.5)) and bd["denominator"] == pytest.approx(1 + math.exp(-0.5))
    assert bd["sigmoid"] == pytest.approx(1 / bd["denominator"])


def test_sigmoid_bounded_stable_and_monotone():
    for z in (-700.0, -50.0, -5.0, 0.0, 5.0, 50.0, 700.0):
        assert 0.0 <= m.sigmoid(z) <= 1.0
    assert 0.0 < m.sigmoid(-30.0) < 1e-12 and 1.0 - m.sigmoid(30.0) < 1e-12        # finite z approaches, does not equal, the limits in exact arithmetic
    assert m.sigmoid(-1.0) < m.sigmoid(0.0) < m.sigmoid(1.0)
    assert m.sigmoid(-2.0) == pytest.approx(1 - m.sigmoid(2.0))


def test_tanh_odd_and_bounded():
    for z in (0.3, 1.0, 4.0):
        assert m.activate("tanh", -z) == pytest.approx(-m.activate("tanh", z))
        assert -1.0 < m.activate("tanh", z) < 1.0 or abs(m.activate("tanh", z)) == pytest.approx(1.0)


def test_unknown_activation_and_nonfinite_rejected():
    with pytest.raises(ValueError):
        m.activate("swish", 1.0)
    for bad in (float("nan"), float("inf"), -float("inf")):
        with pytest.raises(ValueError):
            m.activate("relu", bad)
        with pytest.raises(ValueError):
            m.neuron((bad, 0.0), (1.0, 1.0), 0.0)
        with pytest.raises(ValueError):
            m.forward(m.CANONICAL, (bad, 0.5))


def test_label_threshold_is_inclusive():
    assert m.class_label(0.5) == 1 and m.class_label(0.4999999) == 0 and m.class_label(0.5000001) == 1
    # a network whose logit is exactly 0 has score exactly 0.5 and must receive class 1
    net = m.make_network([[0, 0], [0, 0]], [0, 0], [[0, 0]], [0.0])
    t = m.forward(net, (0.3, 0.3))
    assert t["score"] == 0.5 and t["label"] == 1


def test_activation_curve_contains_the_reference_points():
    xs, ys = m.activation_curve("sigmoid", -4, 4, 161)
    assert len(xs) == len(ys) == 161 and xs[0] == -4 and xs[-1] == 4
    assert ys[xs.index(0.0)] == pytest.approx(0.5)


# --- shapes ---------------------------------------------------------------------------------------------------------------------------------------------

def test_matmul_shape_rules_and_no_transpose():
    assert m.matmul_shape((2, 2), (2, 1)) == (2, 1)
    assert m.matmul_shape((1, 2), (2, 1)) == (1, 1)
    with pytest.raises(m.ShapeError, match="inner dimensions"):
        m.matmul_shape((2, 3), (2, 1))
    with pytest.raises(m.ShapeError):
        m.matmul_shape((2, 1), (2, 1))                  # would work after transposing - must still be rejected


def test_network_validation_rejects_malformed_shapes():
    with pytest.raises(m.ShapeError):
        m.make_network([[1, 1, 1], [1, -1, 0]], [-0.8, 0.2], [[1.2, 0.5]], [-0.4])        # W1 has 3 columns for 2 inputs
    with pytest.raises(m.ShapeError):
        m.make_network([[1, 1], [1, -1]], [-0.8], [[1.2, 0.5]], [-0.4])                  # b1 too short
    with pytest.raises(m.ShapeError):
        m.make_network([[1, 1], [1, -1]], [-0.8, 0.2], [[1.2, 0.5, 0.1]], [-0.4])        # W2 columns != hidden width
    with pytest.raises(m.ShapeError):
        m.make_network([[1, 1], [1]], [-0.8, 0.2], [[1.2, 0.5]], [-0.4])                  # ragged
    with pytest.raises(ValueError):
        m.make_network([[1, float("nan")], [1, -1]], [-0.8, 0.2], [[1.2, 0.5]], [-0.4])
    with pytest.raises(m.ShapeError):
        m.forward(m.CANONICAL, (0.1, 0.2, 0.3))                                          # wrong input length is not broadcast


def test_shape_tiles_match_the_convention():
    tiles = {t["object"]: t["shape"] for t in figs.shape_tiles()}
    assert tiles["x"] == "(2, 1)" and tiles["W⁽1⁾"] == "(2, 2)" and tiles["b⁽1⁾"] == "(2, 1)" and tiles["W⁽2⁾"] == "(1, 2)" and tiles["b⁽2⁾"] == "(1, 1)"


# --- parameter edits and baseline ---------------------------------------------------------------------------------------------------------------------

def test_set_parameter_is_immutable_and_reset_is_exact():
    before = m.CANONICAL
    edited = m.set_parameter(before, "W1[1,1]", 1.6)
    assert edited != before and before == m.canonical_network()                          # the baseline object is untouched
    assert m.get_parameter(edited, "W1[1,1]") == 1.6 and m.get_parameter(before, "W1[1,1]") == 1.0
    assert m.set_parameter(edited, "W1[1,1]", 1.0) == before                              # reset to the canonical value restores it exactly
    assert m.is_canonical(m.canonical_network())


def test_set_parameter_bounds_and_ids():
    with pytest.raises(ValueError):
        m.set_parameter(m.CANONICAL, "W1[1,1]", 2.5)
    with pytest.raises(ValueError):
        m.set_parameter(m.CANONICAL, "W1[1,1]", float("nan"))
    with pytest.raises(ValueError):
        m.set_parameter(m.CANONICAL, "W9[1,1]x", 1.0)
    assert len(m.parameter_ids()) == 9


def test_weight_change_propagates_only_where_expected():
    p1 = m.CANONICAL_POINTS["FFN-P1"]
    base, edit = m.forward(m.CANONICAL, p1), m.forward(m.set_parameter(m.CANONICAL, "W1[2,1]", 0.2), p1)
    assert edit["layers"][0]["z"][0] == base["layers"][0]["z"][0]                         # hidden unit 1 does not use W1[2,1]
    assert edit["layers"][0]["z"][1] != base["layers"][0]["z"][1] and edit["score"] != base["score"]


def test_relu_silenced_unit_hides_a_parameter_change():
    p2 = m.CANONICAL_POINTS["FFN-P2"]                                                    # hidden unit 1 has z = -0.5 here
    edit = m.set_parameter(m.CANONICAL, "W1[1,1]", 1.6)
    assert m.forward(edit, p2)["layers"][0]["z"][0] == pytest.approx(-0.38)
    assert m.forward(edit, p2)["score"] == m.forward(m.CANONICAL, p2)["score"]


def test_activation_edit_changes_the_hidden_values():
    t = m.forward(m.set_activation(m.CANONICAL, 1, "identity"), m.CANONICAL_POINTS["FFN-P2"])
    assert t["layers"][0]["a"] == pytest.approx((-0.5, 0.3))


# --- boundary ---------------------------------------------------------------------------------------------------------------------------------------------

def test_boundary_matches_the_design_derivation():
    d = m.boundary(1.5, -0.5, -0.4)
    assert d["kind"] == "sloped" and d["slope"] == pytest.approx(3.0) and d["intercept"] == pytest.approx(-0.8)
    for b in (-1.0, -0.4, 0.0, 0.7):
        assert m.boundary(1.5, -0.5, b)["intercept"] == pytest.approx(2 * b)               # x2 = 3 x1 + 2 b
        assert m.boundary(1.5, -0.5, b)["slope"] == pytest.approx(3.0)                       # bias never changes the slope
    assert ref.ref_boundary_intercept(1.5, -0.5, -0.4) == pytest.approx(-0.8)


def test_boundary_degenerate_cases_never_divide_by_zero():
    v = m.boundary(2.0, 0.0, -1.0)
    assert v["kind"] == "vertical" and v["x1"] == pytest.approx(0.5)
    assert m.boundary_segment(2.0, 0.0, -1.0) == ((0.5, 0.0), (0.5, 1.0))
    h = m.boundary(0.0, 1.0, -0.25)
    assert h["kind"] == "sloped" and h["slope"] == 0.0 and h["intercept"] == pytest.approx(0.25)
    n = m.boundary(0.0, 0.0, 0.3)
    assert n["kind"] == "none" and n["constant_class"] == 1 and m.boundary_segment(0.0, 0.0, 0.3) == ()
    assert m.boundary(0.0, 0.0, -0.3)["constant_class"] == 0
    assert m.boundary_segment(1.0, 0.0, -5.0) == ()                                         # vertical line outside the square


def test_boundary_segment_points_satisfy_the_equation():
    for w1, w2, b in ((1.5, -0.5, -0.4), (1.0, 1.0, -1.0), (-1.0, 2.0, 0.2)):
        seg = m.boundary_segment(w1, w2, b)
        assert len(seg) == 2
        for x1, x2 in seg:
            assert 0 <= x1 <= 1 and 0 <= x2 <= 1 and w1 * x1 + w2 * x2 + b == pytest.approx(0, abs=1e-9)


# --- surface and scaling ------------------------------------------------------------------------------------------------------------------------------

def test_surface_is_bounded_reproducible_and_fresh_for_each_parameter_set():
    z, axis = m.score_surface(m.CANONICAL, 11)
    assert len(z) == 11 and all(len(r) == 11 for r in z) and axis[0] == 0 and axis[-1] == 1
    assert z == m.score_surface(m.CANONICAL, 11)[0]
    for j in (0, 3, 10):
        for i in (0, 5, 10):
            exp = ref.ref_canonical(axis[i], axis[j])["score"]
            assert z[j][i] == pytest.approx(exp, abs=1e-12)
    edited, _ = m.score_surface(m.set_parameter(m.CANONICAL, "b2[1]", 1.0), 11)
    assert edited != z
    with pytest.raises(ValueError):
        m.grid_axis(1000)


def test_min_max_scale_example():
    assert m.min_max_scale(3, 0, 6) == 0.5 and m.min_max_scale(1.5, 0, 6) == 0.25
    with pytest.raises(ValueError):
        m.min_max_scale(1, 5, 5)


# --- XOR ----------------------------------------------------------------------------------------------------------------------------------------------------

def test_xor_network_matches_hand_table():
    for r in m.xor_rows():
        h1, h2, z, s, label = ref.XOR_HAND_ROWS[r["input"]]
        assert r["h"] == pytest.approx((h1, h2)) and r["z_out"] == pytest.approx(z) and r["score"] == pytest.approx(s, abs=1e-9) and r["label"] == label
        assert r["correct"] and label == r["target"]


def test_xor_linear_unit_errors_and_confusion():
    e = m.linear_xor_errors(1.0, 1.0, -0.5)
    assert e["wrong"] == [(1, 1)] and e["correct"] == 3 and e["confusion"] == {"tp": 2, "fp": 1, "fn": 0, "tn": 1}
    assert m.linear_xor_errors(0.0, 0.0, 0.5)["correct"] == 2


def test_no_linear_unit_reaches_four_correct_and_conditions_contradict():
    assert m.best_linear_xor_accuracy(step=0.5, bound=3.0) <= 3
    assert ref.ref_linear_xor_best() == 3
    for w1 in (-2, -0.5, 0, 0.7, 3):
        for w2 in (-2, -0.5, 0, 0.7, 3):
            for b in (-3, -1, -0.1, 0, 0.5):
                conds = m.xor_linear_conditions(w1, w2, b)
                assert not all(c["ok"] for c in conds)                                   # never all four at once
                assert ref.ref_xor_contradiction(w1, w2, b) == (conds[0]["ok"] and conds[1]["ok"] and conds[2]["ok"])


def test_xor_fix_attempt_loses_the_symmetric_positives():
    f = m.xor_fix_attempt()
    assert f["start_wrong"] == [(1, 1)] and set(f["positives_lost"]) == {(0, 1), (1, 0)}


def test_hidden_space_separates_xor_with_one_line():
    pts = m.hidden_space_points()
    assert {p["input"]: p["h"] for p in pts} == {(0, 0): (0, 0), (0, 1): (1, 0), (1, 0): (1, 0), (1, 1): (2, 1)}
    # the output unit's z = h1 - 2 h2 - 0.5 is a single line in (h1, h2) space that separates the targets
    assert all((h[0] - 2 * h[1] - 0.5 >= 0) == bool(p["target"]) for p in pts for h in [p["h"]])
