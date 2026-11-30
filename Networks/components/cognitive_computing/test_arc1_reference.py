"""Arc 1 oracle tests: the oracle is genuinely independent of production; production is compared with it over P1-P6, corner points,
activation boundaries, a deterministic grid, parameter variations and XOR; gate answer keys match hand-written sheets; and wrong answers
never leak the correct value in their feedback."""

from __future__ import annotations

import ast
import itertools
import pathlib
import re

import pytest

from components.cognitive_computing import cc1_ffn_gates as G
from components.cognitive_computing import cc1_ffn_model as m
from components.cognitive_computing import cc1_ffn_reference as ref

HERE = pathlib.Path(__file__).parent
TOL = 1e-9


def test_oracle_imports_nothing_from_the_project():
    tree = ast.parse((HERE / "cc1_ffn_reference.py").read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add((node.module or "").split(".")[0])
    assert mods <= {"__future__", "math"}, mods


def test_pure_engine_has_no_streamlit_or_ui_imports():
    for name in ("cc1_ffn_model.py", "cc1_ffn_gates.py", "cc1_ffn_card.py"):
        src = (HERE / name).read_text(encoding="utf-8")
        assert not re.search(r"^\s*(import|from)\s+(streamlit|plotly)", src, re.M), name
    for name in ("cc1_ffn_model.py", "cc1_ffn_figures.py", "cc1_neuron_lab.py", "cc1_network_lab.py", "cc1_xor_lab.py", "cc1_handover_lab.py", "cc1_ffn_state.py", "cc1_ui.py"):
        src = (HERE / name).read_text(encoding="utf-8")
        assert not re.search(r"\b(eval|exec|subprocess)\s*\(|import\s+subprocess", src), name


def _same(prod, oracle):
    assert prod["layers"][0]["z"] == pytest.approx(oracle["z1"], abs=TOL)
    assert prod["layers"][0]["a"] == pytest.approx(oracle["a1"], abs=TOL)
    assert prod["output_z"] == pytest.approx(oracle["z2"], abs=TOL)
    assert prod["score"] == pytest.approx(oracle["score"], abs=TOL)
    assert prod["label"] == oracle["label"]


def test_canonical_points_corners_and_activation_boundaries():
    pts = list(m.CANONICAL_POINTS.values()) + [(0.0, 1.0), (1.0, 0.0), (0.4, 0.4), (0.8, 0.0)]
    # points where a hidden pre-activation is exactly 0 (the ReLU kink): x1+x2 = 0.8 and x1-x2 = -0.2
    pts += [(0.4, 0.4), (0.3, 0.5), (0.5, 0.3), (0.0, 0.2), (0.6, 0.8)]
    for x in pts:
        _same(m.forward(m.CANONICAL, x), ref.ref_canonical(*x))


def test_deterministic_grid_matches_oracle():
    ax = [i / 10 for i in range(11)]
    for x1, x2 in itertools.product(ax, ax):
        _same(m.forward(m.CANONICAL, (x1, x2)), ref.ref_canonical(x1, x2))


def test_parameter_variations_match_oracle():
    variants = [("W1[1,1]", 1.6), ("W1[1,2]", -0.4), ("W1[2,1]", 0.0), ("W1[2,2]", 2.0), ("b1[1]", -0.3), ("b1[2]", 1.2), ("W2[1,1]", -1.0), ("W2[1,2]", 1.7), ("b2[1]", 0.9)]
    pts = list(m.CANONICAL_POINTS.values())
    for pid, value in variants:
        net = m.set_parameter(m.CANONICAL, pid, value)
        W1, b1 = [list(r) for r in net.layers[0].W], list(net.layers[0].b)
        W2, b2 = [list(r) for r in net.layers[1].W], list(net.layers[1].b)
        for x in pts:
            o = ref.ref_forward(W1, b1, W2, b2, *x)
            _same(m.forward(net, x), o)
    # a different hidden activation
    net = m.set_activation(m.CANONICAL, 1, "tanh")
    for x in pts:
        _same(m.forward(net, x), ref.ref_forward(ref.CANON["W1"], ref.CANON["b1"], ref.CANON["W2"], ref.CANON["b2"], *x, hidden="tanh"))


def test_neuron_matches_oracle_over_a_small_sweep():
    for x1, x2, w1, w2, b, act in itertools.product((0.0, 0.3, 1.0), (0.2, 0.9), (-1.5, 0.0, 1.5), (-0.5, 2.0), (-0.4, 0.0, 0.7), m.ACTIVATIONS):
        p, o = m.neuron((x1, x2), (w1, w2), b, act), ref.ref_neuron(x1, x2, w1, w2, b, act)
        assert p["contributions"] == pytest.approx(o["c"]) and p["z"] == pytest.approx(o["z"]) and p["a"] == pytest.approx(o["a"], abs=TOL)


def test_activations_match_oracle_on_a_dense_grid():
    for i in range(-80, 81):
        z = i / 10
        for name in m.ACTIVATIONS:
            assert m.activate(name, z) == pytest.approx(ref.ref_activation(name, z), abs=TOL)


def test_xor_rows_match_oracle():
    for x1, x2 in itertools.product((0, 1), repeat=2):
        o, r = ref.ref_xor_net(x1, x2), next(r for r in m.xor_rows() if r["input"] == (x1, x2))
        assert r["h"] == pytest.approx(o["h"]) and r["z_out"] == pytest.approx(o["z"]) and r["score"] == pytest.approx(o["score"], abs=TOL) and r["label"] == o["label"]


# --- gate answer keys -------------------------------------------------------------------------------------------------------------------------------------

from components.cognitive_computing import cc1_ffn_card as C  # noqa: E402
from components.cognitive_computing.cc1_testkit import build_complete_card  # noqa: E402

FULL = build_complete_card()


def test_every_gate_has_a_hand_written_sheet():
    assert set(G.GATES) == set(ref.GATE_SHEETS), set(G.GATES) ^ set(ref.GATE_SHEETS)


@pytest.mark.parametrize("gid", sorted(G.GATES))
def test_hand_written_sheet_passes_its_gate(gid):
    assert G.check_gate(gid, ref.GATE_SHEETS[gid], FULL)["passed"], G.check_gate(gid, ref.GATE_SHEETS[gid], FULL)


def _tokens(value: float) -> set[str]:
    return {f"{value:g}", f"{value:.2f}", f"{value:.3f}", f"{value:.4f}"}


def _has(text: str, token: str) -> bool:
    return re.search(r"(?<![\d.])" + re.escape(token) + r"(?![\d])", text) is not None


# 0.5 is the constant term of the formula displayed with this gate (h1 - 2 h2 - 0.5), not a revealed result
_GIVEN_IN_FORMULA = {("m7_transfer", "0.5")}


def _wrong_variants(gid: str, fld):
    sheet = ref.GATE_SHEETS[gid]
    if fld.kind == "number":
        yield {**sheet, fld.id: float(fld.answer) + 0.37}
        yield {**sheet, fld.id: float(fld.answer) - 0.61}
    elif fld.kind == "single":
        for v, _ in fld.options:
            if v not in (fld.answer if isinstance(fld.answer, (set, frozenset)) else {fld.answer}):
                yield {**sheet, fld.id: v}
    elif fld.kind == "multi" and not fld.any_of:
        for v, _ in fld.options:
            if v not in fld.answer:
                yield {**sheet, fld.id: sorted(set(fld.answer) | {v})}


@pytest.mark.parametrize("gid", sorted(G.GATES))
def test_wrong_answers_fail_and_feedback_never_leaks_the_answer(gid):
    gate = G.GATES[gid]
    fields = G.gate_fields(gate, FULL)
    assert fields, gid
    for fld in fields:
        for answers in _wrong_variants(gid, fld):
            res = G.check_gate(gid, answers, FULL)
            assert not res["passed"], (gid, fld.id, answers[fld.id])
            msgs = " ".join([r.get("message", "") for r in res["fields"].values()] + res["messages"])
            if fld.kind == "number":
                for tok in _tokens(float(fld.answer)):
                    given = _has(gate.prompt, tok) or (gid, tok) in _GIVEN_IN_FORMULA
                    assert not _has(msgs, tok) or given, (gid, fld.id, tok, msgs)
            elif fld.kind in ("single",):
                correct = fld.answer if not isinstance(fld.answer, (set, frozenset)) else sorted(fld.answer)[0]
                label = dict(fld.options)[correct]
                assert label not in msgs, (gid, fld.id, msgs)


@pytest.mark.parametrize("gid", sorted(G.GATES))
def test_missing_and_empty_answers_never_pass(gid):
    assert not G.check_gate(gid, {}, FULL)["passed"]
    assert not G.check_gate(gid, None, FULL)["passed"]
    assert not G.check_gate(gid, {k: None for k in ref.GATE_SHEETS[gid]}, FULL)["passed"]


def test_first_hint_does_not_reveal_a_numeric_answer():
    for gid, gate in G.GATES.items():
        if not gate.hints:
            continue
        for fld in G.gate_fields(gate, FULL):
            if fld.kind == "number" and float(fld.answer) not in (0.0, 1.0, 2.0):
                for tok in _tokens(float(fld.answer)):
                    assert not _has(gate.hints[0], tok) or _has(gate.prompt, tok), (gid, fld.id, tok)


def test_numeric_tolerances_accept_reasonable_rounding():
    ok = G.check_gate("m5_sigmoid", {"exp": 0.595, "den": 1.595, "s": 0.627}, FULL)
    assert ok["passed"]
    assert G.check_gate("m5_indep", {**ref.GATE_SHEETS["m5_indep"], "s": 0.61}, FULL)["passed"]
    assert not G.check_gate("m5_indep", {**ref.GATE_SHEETS["m5_indep"], "s": 0.7}, FULL)["passed"]


def test_gate_answers_are_derived_from_the_engine_not_copied_literals():
    # hand sheet (independent literals) and engine-derived keys agree for the unfamiliar inputs the gates use
    for x, exp in ref.HAND_EXTRA.items():
        t = m.forward(m.CANONICAL, x)
        assert t["layers"][0]["z"] == pytest.approx(exp["z1"]) and t["layers"][0]["a"] == pytest.approx(exp["a1"]) and t["output_z"] == pytest.approx(exp["z2"])
        assert t["label"] == exp["label"]
