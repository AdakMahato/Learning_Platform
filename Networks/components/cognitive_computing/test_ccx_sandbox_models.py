"""Oracle tests of the six Cognitive Computing Sandbox models. Every expected number below is computed by hand or by an independent route (closed form, finite difference, numpy matrix algebra, the course's own cc7 engine), never by calling the function under test."""

from __future__ import annotations

import math

import numpy as np
import pytest

from components.cognitive_computing import ccx_sandbox_models as M


# --- 1. decision threshold ---------------------------------------------------------------------------------------------------------------------------------
def test_threshold_baseline_counts_match_the_hand_count():
    # series: alarms at >= 35: indices 3 (35.2, outside the fault), 10 (36.5), 11 (38.0), 12 (37.2), 13 (35.6); the fault window is 8..13
    r = M.decision_threshold(35.0, 1)
    assert r["alarms"] == [3, 10, 11, 12, 13] and (r["tp"], r["fp"], r["fn"], r["tn"]) == (4, 1, 2, 13)
    assert r["precision"] == pytest.approx(4 / 5) and r["recall"] == pytest.approx(4 / 6) and r["delay"] == 2
    assert r["tp"] + r["fp"] + r["fn"] + r["tn"] == 20


def test_each_threshold_control_changes_a_named_output():
    base = M.decision_threshold(35.0, 1)
    persist = M.decision_threshold(35.0, 2)                       # alarms only on 2 consecutive readings >= 35: indices 11, 12, 13
    assert persist["alarms"] == [11, 12, 13] and persist["fp"] == 0 and persist["delay"] == 3 and persist["recall"] == pytest.approx(3 / 6)
    assert persist["fp"] < base["fp"] and persist["delay"] > base["delay"]          # fewer false alarms, bought with a later detection
    low = M.decision_threshold(30.5, 1)                           # every reading >= 30.5: 3, 7, 8..14 -> 3 false alarms, no miss, no delay
    assert low["alarms"] == [3, 7, 8, 9, 10, 11, 12, 13, 14] and low["fp"] == 3 and low["fn"] == 0 and low["delay"] == 0
    high = M.decision_threshold(38.0, 1)                          # only 38.0 at index 11 reaches the threshold (equality fires)
    assert high["alarms"] == [11] and high["fn"] == 5 and high["delay"] == 3 and high["precision"] == 1.0
    none = M.decision_threshold(40.0, 1)
    assert none["alarms"] == [] and none["precision"] is None and none["delay"] is None and none["recall"] == 0.0


@pytest.mark.parametrize("bad", [dict(threshold=float("nan")), dict(threshold=float("inf")), dict(threshold="x"), dict(threshold=None), dict(threshold=27.9), dict(threshold=40.1),
                                 dict(threshold=35, persistence=0), dict(threshold=35, persistence=6), dict(threshold=35, persistence=1.5)])
def test_threshold_rejects_invalid_input(bad):
    with pytest.raises(ValueError):
        M.decision_threshold(**bad)


# --- 2. Hopfield memory ------------------------------------------------------------------------------------------------------------------------------------
def test_hopfield_weights_and_stored_energy_match_the_independent_algebra():
    A, B = np.array(M.HOPFIELD_PATTERNS["A"]), np.array(M.HOPFIELD_PATTERNS["B"])
    assert A @ B == 0                                              # orthogonal, so crosstalk between the memories is the only interaction
    W = (np.outer(A, A) + np.outer(B, B)) / 8.0
    np.fill_diagonal(W, 0.0)
    assert np.allclose(M.hopfield_weights(["A", "B"]), W)
    assert M.hopfield_energy(M.hopfield_weights(["A", "B"]), A) == pytest.approx(-0.5 * A @ W @ A) == pytest.approx(-3.0)     # hand value: -(1/8)(28 - 4) = -3
    Wa = np.outer(A, A) / 8.0
    np.fill_diagonal(Wa, 0.0)
    assert M.hopfield_energy(M.hopfield_weights(["A"]), A) == pytest.approx(-0.5 * A @ Wa @ A) == pytest.approx(-3.5)           # one memory: -(28/8)


def test_one_flipped_unit_is_repaired_and_the_hand_local_field_matches():
    r = M.hopfield_recall(["A", "B"], "A", [0])
    A, B = np.array(M.HOPFIELD_PATTERNS["A"]), np.array(M.HOPFIELD_PATTERNS["B"])
    W = (np.outer(A, A) + np.outer(B, B)) / 8.0
    np.fill_diagonal(W, 0.0)
    cue = A.copy(); cue[0] = -1
    assert (W @ cue)[0] == pytest.approx(0.75)                     # hand value (7 - 1)/8
    assert r["cue"] == list(cue) and r["final"] == list(A) and r["hamming_to"]["A"] == 0 and r["verdict"].startswith("a stored pattern A")
    assert r["trace"][0]["energy"] > r["trace"][-1]["energy"] == pytest.approx(-3.0)
    assert all(a["energy"] >= b["energy"] - 1e-12 for a, b in zip(r["trace"], r["trace"][1:]))            # asynchronous updates never raise the energy


def _ref_recall(stored, target, flipped):
    """Independent numpy reference: asynchronous sign updates in order 0..7, keep the unit on a zero field, sweep until nothing changes."""
    P = [np.array(M.HOPFIELD_PATTERNS[k]) for k in stored]
    W = sum(np.outer(p, p) for p in P) / 8.0
    np.fill_diagonal(W, 0.0)
    s = np.array(M.HOPFIELD_PATTERNS[target]).copy()
    for i in flipped:
        s[i] = -s[i]
    for _ in range(20):
        changed = False
        for i in range(8):
            h = W[i] @ s
            new = s[i] if h == 0 else (1 if h > 0 else -1)
            changed |= new != s[i]
            s[i] = new
        if not changed:
            break
    return list(s)


def test_the_inverse_pattern_is_a_stable_wrong_answer():
    inv = M.hopfield_recall(["A"], "A", list(range(8)))
    assert inv["final"] == [-v for v in M.HOPFIELD_PATTERNS["A"]] and "inverse" in inv["verdict"] and inv["sweeps"] == 1
    assert M.hopfield_recall(["A", "B"], "A", [])["sweeps"] == 1 and M.hopfield_recall(["A", "B"], "A", [])["hamming_to"]["A"] == 0


def test_the_model_agrees_with_the_independent_reference_for_every_flip_pattern():
    import itertools
    outcomes = set()
    for stored in (["A"], ["A", "B"]):
        for k in range(9):
            for flipped in itertools.combinations(range(8), k):
                got = M.hopfield_recall(stored, "A", list(flipped))
                assert got["final"] == _ref_recall(stored, "A", flipped), (stored, flipped)
                outcomes.add(got["verdict"].split(":")[0] if "spurious" in got["verdict"] else got["verdict"])
    assert any(o.startswith("a stored pattern") for o in outcomes) and any("inverse" in o for o in outcomes)     # both a repair and a wrong-but-stable answer occur in the range


@pytest.mark.parametrize("args", [(["A"], "B", [0]), ([], "A", [0]), (["C"], "A", [0]), (["A"], "A", [8]), (["A"], "A", [-1]), (["A"], "A", [1.5])])
def test_hopfield_rejects_invalid_input(args):
    with pytest.raises(ValueError):
        M.hopfield_recall(*args)


# --- 3. gradient descent ------------------------------------------------------------------------------------------------------------------------------------
def test_gradient_descent_matches_the_closed_form():
    r = M.gradient_descent(0.1, a=2.0, c=3.0, theta0=0.0, steps=5)
    row0, row1, row5 = r["rows"][0], r["rows"][1], r["rows"][5]
    assert row0["gradient"] == pytest.approx(-6.0) and row0["loss"] == pytest.approx(9.0) and row1["theta"] == pytest.approx(0.6)       # g = a(theta-c); theta' = theta - eta*g
    assert row5["theta"] == pytest.approx(3 - 3 * 0.8 ** 5) == pytest.approx(2.01696)                                                    # theta_t = c - (c-theta0)(1 - eta a)^t
    assert r["factor"] == pytest.approx(0.8) and r["kind"].startswith("converges monotonically") and r["stable_eta_limit"] == pytest.approx(1.0)
    losses = [x["loss"] for x in r["rows"]]
    assert all(b < a for a, b in zip(losses, losses[1:]))


def test_every_gradient_descent_control_changes_the_trajectory_as_the_formula_predicts():
    for eta, kind in ((0.75, "overshoots"), (1.0, "oscillates forever"), (1.2, "diverges")):
        r = M.gradient_descent(eta, a=2.0, c=3.0, theta0=0.0, steps=6)
        assert kind in r["kind"] and r["factor"] == pytest.approx(1 - 2 * eta)
        assert r["rows"][6]["theta"] == pytest.approx(3 - 3 * (1 - 2 * eta) ** 6)
    assert M.gradient_descent(1.2, steps=10)["rows"][10]["loss"] > M.gradient_descent(1.2, steps=2)["rows"][2]["loss"]
    assert M.gradient_descent(0.1, a=4.0)["factor"] == pytest.approx(0.6) and M.gradient_descent(0.1, theta0=-5.0)["rows"][0]["loss"] == pytest.approx(0.5 * 2 * 64)
    assert M.gradient_descent(0.1, c=-2.0, theta0=0.0)["rows"][1]["theta"] == pytest.approx(-0.4)                                       # g = 2*(0+2) = 4; theta' = -0.4


@pytest.mark.parametrize("bad", [dict(eta=0.0), dict(eta=1.6), dict(eta=float("nan")), dict(eta=0.1, a=0.0), dict(eta=0.1, steps=0), dict(eta=0.1, steps=41), dict(eta=0.1, theta0=11)])
def test_gradient_descent_rejects_invalid_input(bad):
    with pytest.raises(ValueError):
        M.gradient_descent(**bad)


# --- 4. recurrent gradient ---------------------------------------------------------------------------------------------------------------------------------
def _last_state_from_first(w, h1, T):
    h = h1
    for _ in range(2, T + 1):
        h = math.tanh(w * h)
    return h


@pytest.mark.parametrize("w,u,T", [(0.5, 1.0, 8), (1.0, 1.0, 12), (1.4, 0.5, 10), (-0.9, 1.5, 7), (0.2, 2.0, 20)])
def test_backward_product_equals_a_finite_difference_of_the_forward_run(w, u, T):
    r = M.recurrent_gradient(w, u, T)
    h1 = math.tanh(u)
    assert r["h"][1] == pytest.approx(h1)
    eps = 1e-6
    fd = (_last_state_from_first(w, h1 + eps, T) - _last_state_from_first(w, h1 - eps, T)) / (2 * eps)
    assert r["product"] == pytest.approx(fd, rel=1e-5, abs=1e-9)


def test_recurrent_gradient_regimes_and_controls():
    assert M.recurrent_gradient(0.0, 1.0, 10)["product"] == 0.0                        # w = 0: nothing is carried, the first input cannot matter
    assert M.recurrent_gradient(0.5, 1.0, 20)["kind"].startswith("vanishes") and M.recurrent_gradient(0.5, 1.0, 3)["magnitude"] > M.recurrent_gradient(0.5, 1.0, 20)["magnitude"]
    assert M.recurrent_gradient(1.5, 0.2, 30)["magnitude"] < M.recurrent_gradient(1.5, 0.2, 3)["magnitude"] * 100        # saturation (1 - h^2 small) keeps tanh from exploding
    h = M.recurrent_gradient(0.5, 1.0, 3)["h"]
    assert h[2] == pytest.approx(math.tanh(0.5 * math.tanh(1.0))) and M.recurrent_gradient(0.5, 1.0, 3)["factors"][0] == pytest.approx(0.5 * (1 - h[2] ** 2))
    assert M.recurrent_gradient(0.9, 1.0, 5)["h"][5] != M.recurrent_gradient(0.4, 1.0, 5)["h"][5]


@pytest.mark.parametrize("bad", [dict(w=1.6), dict(w=float("inf")), dict(w=0.5, u=0.0), dict(w=0.5, steps=1), dict(w=0.5, steps=31), dict(w="a")])
def test_recurrent_gradient_rejects_invalid_input(bad):
    with pytest.raises(ValueError):
        M.recurrent_gradient(**bad)


# --- 5. LIF neuron -----------------------------------------------------------------------------------------------------------------------------------------
def _first_spike_closed_form(alpha, th, current):
    # v_t = I (1 - alpha^t) from rest; it first reaches th at t = ceil(ln(1 - th/I) / ln(alpha))
    return math.ceil(math.log(1 - th / current) / math.log(alpha))


def test_lif_matches_the_closed_form_and_the_course_engine():
    r = M.lif_neuron(0.9, 0.6, 1.0, steps=40)
    assert r["first_spike"] == _first_spike_closed_form(0.9, 0.6, 1.0) == 9
    assert r["spikes"] == [9, 18, 27, 36] and r["intervals"] == [9, 9, 9] and r["rate"] == pytest.approx(0.1)
    assert r["voltage"][0] == pytest.approx(0.1) and r["voltage"][1] == pytest.approx(0.19) and r["voltage"][7] == pytest.approx(1 - 0.9 ** 8)
    from components.cognitive_computing import cc7_model as E
    for ref in (0, 2, 4):
        mine = M.lif_neuron(0.9, 0.6, 1.0, steps=40, refractory=ref)
        theirs = E.lif_run([1.0] * 40, E.LIFConfig(alpha=0.9, v_th=0.6, refractory=ref))
        assert mine["spikes"] == list(theirs["spikes"]), ref
    assert M.lif_neuron(0.9, 0.6, 1.0, 40, 2)["spikes"] == [9, 20, 31]


def test_each_lif_control_changes_the_spike_train_in_the_predicted_direction():
    base = M.lif_neuron(0.9, 0.6, 1.0, 40)
    assert M.lif_neuron(0.8, 0.6, 1.0, 40)["first_spike"] < base["first_spike"] == 9                       # a faster leak towards I = 1 does not slow it: v_t = 1 - 0.8^t crosses 0.6 at t = 5
    assert M.lif_neuron(0.8, 0.6, 1.0, 40)["first_spike"] == _first_spike_closed_form(0.8, 0.6, 1.0) == 5
    assert M.lif_neuron(0.9, 0.8, 1.0, 40)["first_spike"] == _first_spike_closed_form(0.9, 0.8, 1.0) == 16       # a higher threshold needs longer
    assert M.lif_neuron(0.9, 0.6, 2.0, 40)["first_spike"] == _first_spike_closed_form(0.9, 0.6, 2.0) == 4         # stronger input is faster
    assert M.lif_neuron(0.9, 0.6, 1.0, 40, 3)["rate"] < base["rate"]
    quiet = M.lif_neuron(0.9, 0.6, 0.5, 40)                                                                       # asymptote 0.5 < threshold: no spike ever
    assert quiet["spikes"] == [] and quiet["can_fire"] is False and quiet["first_spike"] is None and max(quiet["voltage"]) < 0.5
    assert M.lif_neuron(0.9, 0.5, 0.5, 40)["can_fire"] is True                                                    # equality fires when the asymptote equals the threshold... only in the limit
    assert M.lif_neuron(0.0, 0.6, 1.0, 5)["spikes"] == [1, 2, 3, 4, 5]                                            # no memory at all: the input itself crosses every step


@pytest.mark.parametrize("bad", [dict(alpha=1.0), dict(alpha=-0.1), dict(v_th=0.0), dict(current=-1), dict(steps=4), dict(refractory=11), dict(alpha=float("nan")), dict(current="x")])
def test_lif_rejects_invalid_input(bad):
    ok = dict(alpha=0.9, v_th=0.6, current=1.0, steps=40, refractory=0)
    with pytest.raises(ValueError):
        M.lif_neuron(**{**ok, **bad})


# --- 6. evidence fusion ------------------------------------------------------------------------------------------------------------------------------------
def test_fusion_matches_hand_odds_arithmetic():
    r = M.evidence_fusion(0.05, ["vibration", "heat", "report"])
    odds = (0.05 / 0.95) * 4.0 * 3.0 * 2.5                          # 0.0526316 * 30 = 1.578947
    assert r["posterior_odds"] == pytest.approx(odds) == pytest.approx(1.5789473684) and r["posterior"] == pytest.approx(odds / (1 + odds)) == pytest.approx(0.612245, abs=1e-6)
    assert r["decision_threshold"] == pytest.approx(0.1) and r["act"] is True
    assert r["expected_cost_act"] == pytest.approx((1 - r["posterior"]) * 1.0) and r["expected_cost_ignore"] == pytest.approx(r["posterior"] * 9.0)
    assert [s["item"] for s in r["steps"]] == ["vibration", "heat", "report"] and r["steps"][0]["odds_before"] == pytest.approx(0.05 / 0.95)


def test_each_fusion_control_changes_the_posterior_as_predicted():
    none = M.evidence_fusion(0.05, [])
    assert none["posterior"] == pytest.approx(0.05) and none["act"] is False                       # no evidence: the posterior is the prior and 0.05 < 0.1
    one = M.evidence_fusion(0.05, ["vibration"])
    assert one["posterior"] == pytest.approx((0.05 / 0.95 * 4) / (1 + 0.05 / 0.95 * 4)) == pytest.approx(0.173913, abs=1e-6) and one["act"] is True
    dbl = M.evidence_fusion(0.05, ["vibration", "heat", "report"], double_count=["vibration"])      # counting the same alarm twice: LR 4 applied twice
    assert dbl["posterior_odds"] == pytest.approx(0.05 / 0.95 * 4 * 4 * 3 * 2.5) and dbl["posterior"] == pytest.approx(6.3157894737 / 7.3157894737, abs=1e-9) == pytest.approx(0.863309, abs=1e-6) and dbl["posterior"] > M.evidence_fusion(0.05, ["vibration", "heat", "report"])["posterior"]
    assert M.evidence_fusion(0.2, ["heat"])["posterior"] > M.evidence_fusion(0.05, ["heat"])["posterior"]                                     # prior control
    assert M.evidence_fusion(0.05, ["vibration"], cost_miss=1.0)["act"] is False                       # threshold 1/(1+1) = 0.5 > 0.1739: the same posterior now says do not act
    assert M.evidence_fusion(0.05, ["heat"], double_count=["vibration"])["double_counted"] == []         # double counting something absent changes nothing


@pytest.mark.parametrize("bad", [dict(prior=0.0), dict(prior=0.6), dict(prior=float("nan")), dict(prior="x"), dict(prior=0.05, cost_miss=0), dict(prior=0.05, cost_false_alarm=-1)])
def test_fusion_rejects_invalid_input(bad):
    with pytest.raises(ValueError):
        M.evidence_fusion(present=["heat"], **bad)
