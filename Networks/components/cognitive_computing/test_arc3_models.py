"""Arc 3 engine tests: the scalar Elman SRN against the hand-derived canonical table, the vector model, validation, order, reset/carry and the
recurrence probe. Expected values are hand-derived literals from the independent oracle module (never produced by the function under test)."""

from __future__ import annotations

import copy
import itertools
import math

import pytest

from components.cognitive_computing import cc3_reference as ref
from components.cognitive_computing import cc3_scenarios as S
from components.cognitive_computing import cc3_srn_model as M

APPROX = dict(abs=1e-6)


# --- canonical scalar trace ---------------------------------------------------------------------------------------------------------------------------------

def test_every_canonical_step_matches_the_hand_derived_table():
    rows = M.run_scalar(S.CANON_SEQ)
    for r, (x, hp, z, h, o, y) in zip(rows, ref.CANON):
        assert r["x"] == x and r["h_prev"] == pytest.approx(hp, **APPROX) and r["z"] == pytest.approx(z, **APPROX)
        assert r["h"] == pytest.approx(h, **APPROX) and r["o"] == pytest.approx(o, **APPROX) and r["y"] == pytest.approx(y, **APPROX)


def test_full_precision_values_for_steps_one_and_two():
    r = M.run_scalar(S.CANON_SEQ)
    f = ref.CANON_FULL
    assert r[0]["h"] == pytest.approx(f["h1"], abs=1e-9) and r[0]["o"] == pytest.approx(f["o1"], abs=1e-9) and r[0]["y"] == pytest.approx(f["y1"], abs=1e-9)
    assert r[1]["z"] == pytest.approx(f["z2"], abs=1e-9) and r[1]["h"] == pytest.approx(f["h2"], abs=1e-9)
    assert r[1]["o"] == pytest.approx(f["o2"], abs=1e-9) and r[1]["y"] == pytest.approx(f["y2"], abs=1e-9)


def test_step_two_uses_the_computed_h1_not_h0_and_shows_each_term():
    r = M.run_scalar(S.CANON_SEQ)[1]
    assert r["h_prev"] == pytest.approx(r_prev := M.run_scalar(S.CANON_SEQ)[0]["h"], abs=1e-12) and r["h_prev"] != 0.0
    assert r["input_term"] == 0.0 and r["recurrent_term"] == pytest.approx(ref.STEP2_TERMS["recurrent"], **APPROX) and r["bias"] == pytest.approx(-0.1)
    assert r["z"] == pytest.approx(r["input_term"] + r["recurrent_term"] + r["bias"], abs=1e-12)
    wrong = math.tanh(0.8 * 0 + 0.5 * 0.0 - 0.1)                 # what a trace that wrongly reused h0 would give for h2
    assert abs(r["h"] - wrong) > 0.1 and r_prev == pytest.approx(0.6043677771, abs=1e-9)


def test_the_display_rounded_value_is_never_fed_back():
    exact = M.run_scalar(S.CANON_SEQ)[2]["z"]
    rounded_chain = 0.8 * 1 + 0.5 * 0.2 - 0.1                   # using h2 rounded to one decimal
    assert abs(exact - rounded_chain) > 1e-4 and exact == pytest.approx(ref.CANON[2][2], **APPROX)


def test_same_current_input_with_different_prior_state():
    c = M.context_contrast(*S.CONTEXT_PRIOR)
    assert c["a"]["x"] == c["b"]["x"] == 0
    assert c["a"]["z"] == pytest.approx(ref.CONTEXT["plus"]["z"], abs=1e-12) and c["b"]["z"] == pytest.approx(ref.CONTEXT["minus"]["z"], abs=1e-12)
    assert c["a"]["h"] == pytest.approx(ref.CONTEXT["plus"]["h"], abs=1e-9) and c["b"]["h"] == pytest.approx(ref.CONTEXT["minus"]["h"], abs=1e-9)
    assert c["a"]["y"] == pytest.approx(ref.CONTEXT["plus"]["y"], abs=1e-9) and c["b"]["y"] == pytest.approx(ref.CONTEXT["minus"]["y"], abs=1e-9)
    assert c["a"]["y"] > c["b"]["y"]


def test_a_current_only_model_cannot_tell_two_histories_apart():
    a, b = M.current_only(S.RISING_HISTORY[-1]), M.current_only(S.COOLING_HISTORY[-1])
    assert a == b
    full_a, full_b = M.run_scalar(S.RISING_HISTORY), M.run_scalar(S.COOLING_HISTORY)
    assert full_a[-1]["x"] == full_b[-1]["x"] and abs(full_a[-1]["y"] - full_b[-1]["y"]) > 0.1


def test_the_same_inputs_parameters_and_state_give_identical_traces():
    assert M.run_scalar((1, 0, -1, 1)) == M.run_scalar((1, 0, -1, 1))
    assert M.forward(S.VECTOR, S.VECTOR_SEQ) == M.forward(S.VECTOR, S.VECTOR_SEQ)


def test_the_output_activation_is_a_stable_sigmoid():
    assert M.sigmoid(0.0) == 0.5 and M.sigmoid(-800) == 0.0 and M.sigmoid(800) == 1.0
    assert M.sigmoid(2.0) == pytest.approx(1 / (1 + math.exp(-2.0))) and M.sigmoid(-2.0) == pytest.approx(1 - M.sigmoid(2.0))


# --- validation ---------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [[], (), [2], [0.5], ["RISE"], [None], [True], [1, 0, "x"], "101", None, 5])
def test_invalid_sequences_are_rejected_not_silently_accepted(bad):
    with pytest.raises(ValueError):
        M.validate_sequence(bad)


def test_sequence_length_is_bounded():
    assert len(M.validate_sequence([1] * M.MAX_STEPS)) == M.MAX_STEPS
    with pytest.raises(ValueError):
        M.validate_sequence([1] * (M.MAX_STEPS + 1))


@pytest.mark.parametrize("field,value", [("wx", float("nan")), ("wh", float("inf")), ("bh", -float("inf")), ("wy", 99.0), ("by", "0.1"), ("wx", True)])
def test_non_finite_or_out_of_range_parameters_are_rejected(field, value):
    m = dict(S.SCALAR, **{field: value})
    with pytest.raises(ValueError):
        M.forward(m, [1])


def test_initial_state_must_be_finite_and_bounded():
    for bad in (float("nan"), float("inf"), 2.0, "0"):
        with pytest.raises(ValueError):
            M.forward(S.SCALAR, [1], bad)


def test_probe_arguments_are_bounded():
    for args in ((float("nan"),), (-0.1,), (2.0,), (0.5, 2.0), (0.5, 0.5, 0), (0.5, 0.5, 21), (0.5, 0.5, 2.5)):
        with pytest.raises(ValueError):
            M.probe(*args)


# --- vector model -------------------------------------------------------------------------------------------------------------------------------------------

def test_shapes_of_the_vector_model_follow_the_dimension_rules():
    sh = M.shapes(S.VECTOR)
    assert sh == {"x_t": (1, 1), "Wx": (2, 1), "h_prev": (2, 1), "Wh": (2, 2), "bh": (2, 1), "z_t": (2, 1), "h_t": (2, 1), "Wy": (1, 2), "by": (1, 1), "o_t": (1, 1), "y_t": (1, 1)}
    assert M.shapes(S.SCALAR)["Wh"] == (1, 1)


def test_every_timestep_returns_correctly_shaped_vectors():
    tr = M.forward(S.VECTOR, S.VECTOR_SEQ)
    for s in tr["steps"]:
        assert len(s["x"]) == 1 and len(s["h_prev"]) == len(s["z"]) == len(s["h"]) == len(s["input_term"]) == len(s["recurrent_term"]) == len(s["bias"]) == 2
        assert len(s["o"]) == len(s["y"]) == 1
    assert len(tr["h_matrix"]) == len(S.VECTOR_SEQ) and all(len(r) == 2 for r in tr["h_matrix"])


@pytest.mark.parametrize("key,bad", [("Wx", [[0.9, 0.1], [-0.6, 0.2]]), ("Wx", [[0.9]]), ("Wh", [[0.5, -0.3]]), ("Wh", [[0.5], [0.4]]), ("bh", [[0.0, 0.1]]), ("bh", [[0.0]]),
                                      ("Wy", [[1.0], [-0.8]]), ("Wy", [[1.0, -0.8, 0.1]]), ("by", [[0.0, 0.0]]), ("by", [0.0])])
def test_incompatible_shapes_are_rejected_rather_than_broadcast(key, bad):
    with pytest.raises(ValueError):
        M.forward(dict(copy.deepcopy(S.VECTOR), **{key: bad}), [1])


def test_missing_matrices_and_non_finite_entries_are_rejected():
    m = copy.deepcopy(S.VECTOR)
    del m["Wh"]
    with pytest.raises(ValueError):
        M.forward(m, [1])
    m = copy.deepcopy(S.VECTOR)
    m["Wx"][0][0] = float("nan")
    with pytest.raises(ValueError):
        M.forward(m, [1])


def test_the_vector_trace_matches_the_hand_computed_values():
    steps = M.forward(S.VECTOR, S.VECTOR_SEQ)["steps"]
    assert steps[0]["h"] == pytest.approx(list(ref.VEC_H[0]), abs=1e-6) and steps[1]["h"] == pytest.approx(list(ref.VEC_H[1]), abs=1e-6)
    for got, want in zip(steps, ref.ref_vec2(S.VECTOR_SEQ)):
        assert got["h"] == pytest.approx(list(want["h"]), abs=1e-12) and got["y"][0] == pytest.approx(want["y"], abs=1e-12)


def test_the_scalar_model_is_the_one_unit_special_case_of_the_vector_model():
    one_unit = {"id": "x", "kind": "vector", "Wx": [[0.8]], "Wh": [[0.5]], "bh": [[-0.1]], "Wy": [[1.2]], "by": [[0.05]]}
    a, b = M.forward(S.SCALAR, S.CANON_SEQ), M.forward(one_unit, S.CANON_SEQ)
    assert [s["h"] for s in a["steps"]] == [s["h"] for s in b["steps"]] and [s["y"] for s in a["steps"]] == [s["y"] for s in b["steps"]]
    assert S.SCALAR_ID != S.VECTOR_ID


def test_hidden_state_values_stay_bounded_by_tanh():
    for seq in itertools.product(S.SYMBOL_CHOICES, repeat=4):
        for s in M.forward(S.VECTOR, seq)["steps"]:
            assert all(-1.0 < v < 1.0 for v in s["h"]) and 0.0 < s["y"][0] < 1.0


# --- order --------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_same_symbols_in_another_order_give_different_traces():
    c = M.compare(S.SCALAR, *S.PAIRS["flat_between"])
    assert c["same_multiset"] and c["first_input_difference"] == 1 and c["first_state_difference"] == 1
    assert all(d > 0.1 for d in c["dh"])
    assert c["a"]["steps"][2]["y"][0] != pytest.approx(c["b"]["steps"][2]["y"][0], abs=0.01)


def test_the_first_divergence_is_found_where_the_first_symbols_agree():
    c = M.compare(S.SCALAR, *S.TRANSFER_PAIR)
    assert c["first_input_difference"] == 2 and c["first_state_difference"] == 2 and c["dh"][0] == 0.0
    assert c["dh"][2] > 0


def test_identical_sequences_never_diverge_and_lengths_must_match():
    c = M.compare(S.SCALAR, (1, 0, 1), (1, 0, 1))
    assert c["first_state_difference"] is None and not any(c["dh"])
    with pytest.raises(ValueError):
        M.compare(S.SCALAR, (1, 0), (1, 0, 1))


def test_permuting_the_input_recomputes_the_downstream_trace():
    base = M.run_scalar((1, 0, -1))
    for perm in set(itertools.permutations((1, 0, -1))):
        tr = M.run_scalar(perm)
        for t, r in enumerate(tr):
            expected = math.tanh(0.8 * perm[t] + 0.5 * (tr[t - 1]["h"] if t else 0.0) - 0.1)
            assert r["h"] == pytest.approx(expected, abs=1e-12)
        if perm != (1, 0, -1):
            assert tr[-1]["h"] != pytest.approx(base[-1]["h"], abs=1e-9) or perm == (1, 0, -1)


def test_parameters_are_identical_across_compared_runs():
    before = copy.deepcopy(S.SCALAR)
    M.compare(S.SCALAR, *S.PAIRS["fall_last"])
    assert S.SCALAR == before


# --- reset and carry ----------------------------------------------------------------------------------------------------------------------------------------

def test_reset_starts_b_from_the_initial_state_and_is_the_default_semantics():
    r = M.boundary(S.SCALAR, S.BOUNDARY_A, S.BOUNDARY_B, "reset")
    assert r["b_initial_h"] == [0.0] and r["handoff"] is None
    assert [s["y"] for s in r["b"]["steps"]] == [s["y"] for s in M.forward(S.SCALAR, S.BOUNDARY_B)["steps"]]


def test_carry_hands_a_final_state_to_b_only_when_chosen():
    c = M.boundary(S.SCALAR, S.BOUNDARY_A, S.BOUNDARY_B, "carry")
    assert c["handoff"] == pytest.approx([ref.BOUNDARY_HANDOFF], abs=1e-6) and c["b_initial_h"] == c["a"]["final_h"]
    r = M.boundary(S.SCALAR, S.BOUNDARY_A, S.BOUNDARY_B, "reset")
    assert c["b"]["steps"][0]["y"][0] != pytest.approx(r["b"]["steps"][0]["y"][0], abs=1e-3)
    assert c["a"] == r["a"]                                                       # A itself is unaffected by the policy for B


def test_the_effect_of_a_carry_fades_over_the_following_steps():
    r, c = M.boundary(S.SCALAR, S.BOUNDARY_A, S.BOUNDARY_B, "reset"), M.boundary(S.SCALAR, S.BOUNDARY_A, S.BOUNDARY_B, "carry")
    gaps = [abs(a["y"][0] - b["y"][0]) for a, b in zip(r["b"]["steps"], c["b"]["steps"])]
    assert gaps[0] > gaps[1] > gaps[2] > 0


def test_resetting_state_does_not_change_any_parameter():
    before = copy.deepcopy(S.SCALAR)
    for pol in S.POLICIES:
        M.boundary(S.SCALAR, S.BOUNDARY_A, S.BOUNDARY_B, pol)
    M.stale_state_run(S.SCALAR, S.BOUNDARY_A, S.BOUNDARY_B)
    assert S.SCALAR == before and M.as_vector_model(S.SCALAR)["Wh"] == [[0.5]]


def test_the_stale_state_bug_is_the_carry_computation_and_is_labelled():
    bug, carry = M.stale_state_run(S.SCALAR, S.BOUNDARY_A, S.BOUNDARY_B), M.boundary(S.SCALAR, S.BOUNDARY_A, S.BOUNDARY_B, "carry")
    assert bug["bug"] == "stale_state" and bug["b"] == carry["b"]


def test_an_unknown_policy_is_rejected_and_unrelated_runs_do_not_share_state():
    with pytest.raises(ValueError):
        M.boundary(S.SCALAR, S.BOUNDARY_A, S.BOUNDARY_B, "maybe")
    first = M.forward(S.SCALAR, S.BOUNDARY_B)
    M.forward(S.SCALAR, S.BOUNDARY_A)
    assert M.forward(S.SCALAR, S.BOUNDARY_B) == first                             # no hidden global state


# --- recurrence probe ---------------------------------------------------------------------------------------------------------------------------------------

def test_probe_matches_hand_calculation_and_the_oracle():
    p = M.probe(0.5)
    assert p[0] == 0.8 and p[1] == pytest.approx(ref.PROBE_05[1], abs=1e-9) and p[2] == pytest.approx(ref.PROBE_05[2], abs=1e-6)  # tanh(0.5*h1) by series: 0.189974 - 0.002285 + 0.000033
    for w in S.PROBE_WH_CHOICES:
        assert M.probe(w) == pytest.approx(ref.ref_probe(w, 0.8, 8), abs=1e-12)


def test_probe_is_bounded_and_zero_recurrence_erases_the_state_in_one_step():
    for w in (0.0, 0.5, 0.9, 1.2, 1.5):
        assert all(0.0 <= v < 1.0 for v in M.probe(w, 0.8, 20))
    assert M.probe(0.0)[1] == 0.0


def test_probe_trends_for_the_documented_values():
    assert M.probe(0.5)[-1] < 0.01 and M.probe(0.9)[-1] > M.probe(0.5)[-1] and M.probe(1.2)[-1] > 0.6
    assert all(b < a for a, b in zip(M.probe(0.5), M.probe(0.5)[1:]))


def test_larger_recurrence_does_not_always_keep_nearby_starts_apart():
    d = {w: M.probe_sensitivity(w)["diff"][-1] for w in (0.5, 0.9, 1.2)}
    assert d[0.9] > d[1.2] > d[0.5]                                              # the counterexample used by the claim gate
    assert M.probe(1.2)[-1] > M.probe(0.9)[-1]                                    # yet 1.2 keeps the larger state


def test_tanh_slope_flattens_for_large_pre_activations():
    assert M.tanh_slope(0.0) == 1.0 and M.tanh_slope(3.0) < 0.02 and M.tanh_slope(-3.0) == pytest.approx(M.tanh_slope(3.0))
