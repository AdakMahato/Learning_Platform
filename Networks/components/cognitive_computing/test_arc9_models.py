"""Arc 9 engine tests: every fixture number against the independent exact-fraction oracle (cc9_reference), hand-derived values from the design, properties of the engine, and
agreement between the server-side gate keys and what the engine computes (so a key can never silently drift from the instrument the learner uses)."""

from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

import pytest

from components.cognitive_computing import cc9_model as M
from components.cognitive_computing import cc9_reference as R
from components.cognitive_computing import cc9_scenarios as S
from components.cognitive_computing.cc9_keys import KEYS


def K(gid: str, fid: str):
    return next(f for f in KEYS[gid]["fields"] if f["id"] == fid)["key"]


# --- Bayes' rule ---------------------------------------------------------------------------------------------------------------------------------------------
def test_bayes_a_matches_the_exact_fraction():
    r = M.bayes(0.02, 0.95, 0.10)
    ref = R.ref_bayes("0.02", "0.95", "0.10")
    assert ref[3] == Fr(19, 117)
    assert r["posterior"] == pytest.approx(float(ref[3]), abs=1e-12) and r["evidence"] == pytest.approx(0.117) and r["j1"] == pytest.approx(0.019)
    nf = M.natural_frequencies(10_000, 0.02, 0.95, 0.10)
    assert (nf["faulty"], nf["alarm_faulty"], nf["alarm_healthy"], nf["alarms"]) == pytest.approx((200, 190, 980, 1170))


@pytest.mark.parametrize("prior,expected", [(0.01, 0.087558), (0.02, 0.162393), (0.05, 0.333333), (0.10, 0.513514), (0.20, 0.703704)])
def test_prior_sweep_values(prior, expected):
    assert M.bayes(prior, 0.95, 0.10)["posterior"] == pytest.approx(expected, abs=1e-6)


def test_bayes_properties_and_boundaries():
    rng = random.Random(9)
    for _ in range(300):
        pr, se, fp = rng.uniform(0.001, 0.99), rng.uniform(0.01, 0.99), rng.uniform(0.01, 0.99)
        r = M.bayes(pr, se, fp)
        assert 0 <= r["posterior"] <= 1 and r["j1"] + r["j0"] == pytest.approx(r["evidence"])
        assert r["posterior"] == pytest.approx(float(R.ref_bayes(Fr(pr), Fr(se), Fr(fp))[3]), abs=1e-9)
        assert M.odds_update(pr, se / fp)["posterior"] == pytest.approx(r["posterior"], abs=1e-12)               # odds form agrees with the joint form
        assert M.bayes(min(pr * 1.1, 0.999), se, fp)["posterior"] >= r["posterior"]                              # monotone in the prior
        assert M.bayes(pr, se, fp, alarm=False)["posterior"] <= r["posterior"] + 1e-12 or se <= fp                # silence never raises belief when the alarm is informative
    assert M.bayes(0.02, 0.5, 0.5)["posterior"] == pytest.approx(0.02)
    assert M.bayes(0.02, 0.9, 0.0)["posterior"] == 1.0 and M.bayes(0.0, 0.9, 0.1)["posterior"] == 0.0 and M.bayes(1.0, 0.9, 0.1)["posterior"] == 1.0
    with pytest.raises(M.EvidenceImpossible):
        M.bayes(0.02, 0.0, 0.0)
    for bad in (-0.1, 1.5, float("nan"), float("inf"), "x", None):
        with pytest.raises(ValueError):
            M.bayes(bad, 0.9, 0.1)


def test_odds_sequential_and_silence():
    assert M.odds_update(0.02, 9.5)["posterior_odds"] == pytest.approx(0.193878, abs=1e-6)
    seq = M.sequential_posterior(0.02, 0.95, 0.10, 3)
    assert seq[1:] == pytest.approx([0.162393, 0.648115, 0.945938], abs=1e-6)
    assert M.bayes(0.02, 0.95, 0.10, alarm=False)["posterior"] == pytest.approx(0.001133, abs=1e-6)
    p_a = M.bayes(0.02, 0.95, 0.10)["evidence"]
    assert p_a * 0.162393 + (1 - p_a) * 0.0011325 == pytest.approx(0.02, abs=1e-5)                                  # law of total expectation
    d = M.double_counted(0.037, 0.95, 0.10)
    assert d["naive"] == pytest.approx(0.776164, abs=1e-6) and d["correct"] == pytest.approx(0.267402, abs=1e-6) and d["overstatement"] == pytest.approx(2.90, abs=0.01)


# --- networks vs the oracle ----------------------------------------------------------------------------------------------------------------------------------
def test_net1_marginals_and_posteriors_against_the_oracle():
    ref = R.ref_net1()
    for ev in ({"A": 1}, {"T": 1}, {"A": 1, "T": 1}, {"A": 1, "T": 0}, {"A": 0}, {"A": 1, "T": 1, "O": 1}, {"A": 1, "T": 1, "O": 0}, {"A": 1, "T": 0, "O": 1}, {"O": 1}, {}):
        assert M.posterior(S.NET1, "F", ev) == pytest.approx(float(ref.post("F", ev)), abs=1e-12), ev
    assert [round(M.marginal(S.NET1, v), 5) for v in "OFAT"] == [0.30, 0.037, 0.13145, 0.17405]
    assert sum(M.joint(S.NET1, a) for a in M.assignments(S.NET1)) == pytest.approx(1.0, abs=1e-12)
    assert max(rs["joint"] for rs in M.rows(S.NET1)) == pytest.approx(0.530145)


def test_worked_values_of_the_design():
    n = S.NET1
    assert M.posterior(n, "F", S.E1) == pytest.approx(0.660637, abs=1e-6)
    assert M.posterior(n, "F", S.E2) == pytest.approx(0.079091, abs=1e-6) and M.posterior(n, "F", S.E3) == pytest.approx(0.198953, abs=1e-6)
    assert M.posterior(n, "F", {"A": 1}) == pytest.approx(0.267402, abs=1e-6) and M.posterior(n, "F", {"T": 1}) == pytest.approx(0.170066, abs=1e-6)
    assert M.posterior(n, "F", {"A": 1, "T": 1, "O": 1}) == pytest.approx(0.849162, abs=1e-6) and M.posterior(n, "F", {"A": 1, "T": 1, "O": 0}) == pytest.approx(0.33853, abs=1e-5)
    assert M.posterior(n, "F", {"A": 0, "T": 1}) == pytest.approx(0.011256, abs=1e-6)
    assert M.posterior(S.NET_DEP, "F", S.E1) == pytest.approx(0.450930, abs=1e-6)
    assert [round(M.posterior(S.NET_S9, "F", e), 6) for e in ({"A": 1}, {"A": 1, "T": 1}, {"A": 1, "T": 0})] == [0.461538, 0.857143, 0.222222]
    c = {r["label"]: r["joint"] for r in M.contributions(n, S.E1)}
    assert c == pytest.approx({"0011": 0.010395, "0111": 0.00532, "1011": 0.00405, "1111": 0.0228}, abs=1e-9)
    led = {r["label"]: r["joint"] for r in M.contributions(n, S.E2)}
    assert led == pytest.approx({"0010": 0.058905, "0110": 0.00133, "1010": 0.02295, "1110": 0.0057}, abs=1e-9)
    assert M.evidence_probability(n, S.E2) == pytest.approx(0.088885, abs=1e-9)


def test_independence_collider_and_expected_posterior():
    n = S.NET1
    assert M.dependence_deviation(n, "A", "T") == pytest.approx(0.019686, abs=1e-6)
    assert M.dependence_deviation(n, "A", "T", ["F"]) < 1e-12 and M.dependence_deviation(n, "A", "T", ["F", "O"]) < 1e-12
    assert M.dependence_deviation(S.NET_DEP, "A", "T", ["F"]) > 0.01
    col = S.NET_COL
    assert M.posterior(col, "F", {"M": 1}) == pytest.approx(0.10) and M.posterior(col, "F", {"A": 1}) == pytest.approx(0.316770, abs=1e-6)
    assert M.posterior(col, "F", {"A": 1, "M": 1}) == pytest.approx(0.108911, abs=1e-6)
    assert M.dependence_deviation(col, "F", "M") < 1e-12
    e = M.expected_posterior(n, "F", {"A": 1}, "T")
    assert e["p_read_1"] == pytest.approx(0.323811, abs=1e-6) and e["expected"] == pytest.approx(e["current"], abs=1e-12)
    assert M.posterior(S.NET_ZERO1, "F", {"T": 1}) == 1.0
    with pytest.raises(M.EvidenceImpossible):
        M.posterior(S.NET_ZERO2, "F", {"T": 1})
    smoothed = S.NET1.with_cpt("T", (0,), M.smooth(0.0, 0.01))
    assert M.posterior(smoothed, "F", {"T": 1}) == pytest.approx(0.754525, abs=1e-6)


def test_graph_audits_agree_with_the_oracle():
    for name, edges in S.GRAPHS.items():
        cyc = M.find_cycle("OFAT", edges)
        assert (cyc is not None) == R.ref_has_cycle(edges), name
    assert M.find_cycle("OFAT", S.GRAPHS["G2"]) == ["A", "F"] and M.find_cycle("OFAT", S.GRAPHS["G3"]) == ["F", "O"]
    res = M.topological_order("OFAT", S.NET1.edges())
    assert res["order"] == ["O", "F", "A", "T"] and res["trace"][2] == {"available": ["A", "T"], "emit": "A"}
    rng = random.Random(90)
    for _ in range(100):
        nodes = list("ABCDE")
        edges = [(a, b) for a in nodes for b in nodes if a < b and rng.random() < 0.4]
        assert M.find_cycle(nodes, edges) is None
        o = M.topological_order(nodes, edges)["order"]
        assert all(o.index(u) < o.index(v) for u, v in edges)
        if edges:
            back = edges + [(edges[0][1], edges[0][0])]
            assert M.find_cycle(nodes, back) is not None and R.ref_has_cycle(back)
    a = M.audit(S.NET1)
    assert (a["edges"], a["free_parameters"], a["cpt_rows"], a["invalid_rows"], a["acyclic"]) == (3, 7, 7, 0, True)
    assert M.cpt_row_valid(0.9, 0.2)["excess"] == pytest.approx(0.1) and not M.cpt_row_valid(-0.1, 1.1)["valid"] and not M.cpt_row_valid(float("nan"), 0.5)["valid"]


def test_tornado_threshold_and_cost():
    t = M.tornado(S.NET1, "F", S.E1)
    assert t[0]["parameter"] == "P(T=1|F=1)" and t[0]["swing"] == pytest.approx(0.091272, abs=1e-5)
    assert all(r["low"] <= 1 and r["high"] <= 1 for r in t)
    assert t[-1]["parameter"] == "P(F=1|O=0)"
    assert M.decision_threshold(40, 500) == 0.08 and M.decision_threshold(40, 400) == 0.10
    assert [M.decide(M.posterior(S.NET1, "F", e), 40, 500) for e in S.EVIDENCE.values()] == ["inspect", "monitor", "inspect"]
    assert M.decide(0.08, 40, 500) == "monitor"                                                                       # exactly at the threshold monitors
    assert (M.modelling_cost(4), M.modelling_cost(4, 2), M.modelling_cost(4, 3), M.modelling_cost(20)) == (16, 4, 2, 1_048_576)
    with pytest.raises(ValueError):
        M.modelling_cost(3, 4)


# --- gate keys agree with the engine ------------------------------------------------------------------------------------------------------------------------
def test_gate_keys_reproduce_the_engine():
    n = S.NET1
    assert K("m1_counts", "total_alarms") == 1170 and K("m1_posterior", "posterior") == pytest.approx(M.bayes(0.02, 0.95, 0.10)["posterior"], abs=1e-6)
    assert K("m1_prior", "posterior_at_10pct") == pytest.approx(M.bayes(0.10, 0.95, 0.10)["posterior"], abs=1e-6)
    assert K("m1_sensor", "posterior_b") == pytest.approx(M.bayes(0.02, 0.95, 0.05)["posterior"], abs=1e-6)
    assert K("m4_rule", "posterior") == pytest.approx(M.bayes(0.05, 0.95, 0.10)["posterior"], abs=1e-6)
    assert K("m4_sequential", "posterior_two") == pytest.approx(M.sequential_posterior(0.02, 0.95, 0.10, 2)[2], abs=1e-6)
    assert K("m4_s9", "posterior") == pytest.approx(M.bayes(0.125, 0.90, 0.15)["posterior"], abs=1e-6)
    assert K("m5_posterior", "posterior") == pytest.approx(M.posterior(n, "F", S.E1), abs=1e-6)
    assert K("m5_overload", "posterior_o1") == pytest.approx(M.posterior(n, "F", {"A": 1, "T": 1, "O": 1}), abs=1e-6)
    assert K("m6_dependent", "posterior_dep") == pytest.approx(M.posterior(S.NET_DEP, "F", S.E1), abs=1e-6)
    assert K("m6_next", "expected_posterior") == pytest.approx(M.posterior(n, "F", {"A": 1}), abs=1e-6)
    assert [K("m8_posteriors", k) for k in ("e1", "e2", "e3")] == pytest.approx([M.posterior(n, "F", e) for e in S.EVIDENCE.values()], abs=1e-6)
    assert [K("m8_s9", k) for k in ("a", "at", "at0")] == pytest.approx([M.posterior(S.NET_S9, "F", e) for e in ({"A": 1}, {"A": 1, "T": 1}, {"A": 1, "T": 0})], abs=1e-6)
    assert K("m7_sensitivity", "swing") == pytest.approx(M.tornado(n, "F", S.E1)[0]["swing"], abs=1e-4)
    assert K("m8_threshold", "e2_flip_miss_cost") == pytest.approx(40 / M.posterior(n, "F", S.E2), abs=0.5)
    assert K("m7_sensitivity", "most_sensitive") == M.tornado(n, "F", S.E1)[0]["parameter"].lower()
