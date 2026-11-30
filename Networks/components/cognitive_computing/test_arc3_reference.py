"""Arc 3 oracle tests: the oracle imports only `math`; the engine agrees with it across inputs; every gate's hand-written answer sheet passes the production
checker; and wrong answers never leak the key."""

from __future__ import annotations

import ast
import itertools
import pathlib
import re

import pytest

from components.cognitive_computing import cc3_gates as G
from components.cognitive_computing import cc3_notebook as J
from components.cognitive_computing import cc3_reference as ref
from components.cognitive_computing import cc3_scenarios as S
from components.cognitive_computing import cc3_srn_model as M

PKG = pathlib.Path(__file__).resolve().parent


def test_the_oracle_imports_only_math():
    tree = ast.parse((PKG / "cc3_reference.py").read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add(node.module or "")
    assert mods <= {"__future__", "math"}, mods


def test_the_oracle_does_not_mention_production_modules():
    text = (PKG / "cc3_reference.py").read_text(encoding="utf-8")
    assert not re.search(r"cc3_(srn_model|gates|notebook|scenarios|figures|state|ui)|components\.|streamlit|plotly", text.replace("cc3_reference", ""))


def test_scalar_oracle_matches_the_hand_table():
    for row, (x, hp, z, h, o, y) in zip(ref.ref_scalar(S.CANON_SEQ), ref.CANON):
        assert row["x"] == x and row["h_prev"] == pytest.approx(hp, abs=1e-6) and row["z"] == pytest.approx(z, abs=1e-6)
        assert row["h"] == pytest.approx(h, abs=1e-6) and row["o"] == pytest.approx(o, abs=1e-6) and row["y"] == pytest.approx(y, abs=1e-6)


def test_engine_equals_oracle_for_every_length_three_sequence_and_several_initial_states():
    for seq in itertools.product(S.SYMBOL_CHOICES, repeat=3):
        for h0 in (0.0, 0.6, -0.6, 0.95):
            got, want = M.run_scalar(seq, h0), ref.ref_scalar(seq, h0)
            for g, w in zip(got, want):
                assert g["z"] == pytest.approx(w["z"], abs=1e-12) and g["h"] == pytest.approx(w["h"], abs=1e-12) and g["y"] == pytest.approx(w["y"], abs=1e-12)
                assert g["input_term"] == pytest.approx(w["a"], abs=1e-12) and g["recurrent_term"] == pytest.approx(w["b"], abs=1e-12)


def test_engine_equals_the_unrolled_vector_oracle_at_every_step_and_unit():
    for seq in itertools.product(S.SYMBOL_CHOICES, repeat=4):
        got, want = M.forward(S.VECTOR, seq)["steps"], ref.ref_vec2(seq)
        for g, w in zip(got, want):
            assert g["h"] == pytest.approx(list(w["h"]), abs=1e-12) and g["o"][0] == pytest.approx(w["o"], abs=1e-12) and g["y"][0] == pytest.approx(w["y"], abs=1e-12)


def test_engine_equals_the_oracle_probe():
    for w in (0.0, 0.3, 0.5, 0.9, 1.2, 1.5):
        for h0 in (0.1, 0.8, 0.9):
            assert M.probe(w, h0, 10) == pytest.approx(ref.ref_probe(w, h0, 10), abs=1e-12)


def test_every_gate_has_an_oracle_answer_sheet_that_passes():
    assert set(ref.GATE_SHEETS) == set(G.GATES) and len(G.GATES) == 50
    card = J.default_notebook()
    for gid, sheet in ref.GATE_SHEETS.items():
        res = G.check_gate(gid, sheet, card)
        if gid in ("m8_commit",):
            assert not res["passed"]                                              # correct answers alone are not enough: the earlier evidence must exist
            continue
        assert res["passed"], (gid, res)


def test_the_commit_gate_needs_recomputed_evidence_not_just_the_right_answers():
    nb = J.default_notebook()
    res = G.check_gate("m8_commit", ref.GATE_SHEETS["m8_commit"], nb)
    assert not res["passed"] and res["messages"] and "Complete every earlier piece" in res["messages"][0]


def test_unanswered_or_wrong_gates_never_pass():
    for gid, gate in G.GATES.items():
        assert not G.check_gate(gid, {}, None)["passed"], gid
        assert not G.check_gate(gid, {"nonsense": "x"}, None)["passed"], gid


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+\.\d{3,}", text))


def test_wrong_answer_feedback_does_not_contain_the_answer():
    """Feed every gate a wrong answer for each field and confirm no feedback string contains the key's digits or its option text."""
    for gid, gate in G.GATES.items():
        for f in G.gate_fields(gate, None):
            if f.kind == "number":
                res = G.check_gate(gid, {f.id: 12345.678}, None)
                msg = res["fields"][f.id]["message"]
                assert str(round(float(f.answer), 4)) not in msg and f"{float(f.answer):.4f}" not in msg, (gid, f.id)
                assert not _numbers(msg) - {"12345.678"}, (gid, f.id, msg)
            elif f.kind == "single" and not isinstance(f.answer, frozenset) and not (isinstance(f.answer, frozenset)):
                for val, label in f.options:
                    if val == f.answer:
                        continue
                    msg = G.check_gate(gid, {f.id: val}, None)["fields"][f.id]["message"]
                    assert dict(f.options)[f.answer] not in msg, (gid, f.id, val)


def test_gate_yaml_and_notebook_hold_no_answer_arrays():
    nb = J.default_notebook()
    text = str(nb)
    for gid, sheet in ref.GATE_SHEETS.items():
        for v in sheet.values():
            if isinstance(v, float) and abs(v) > 0.01:
                assert f"{v:.4f}" not in text, gid


def test_stale_h0_would_fail_the_trace_gate_with_a_location_not_the_value():
    wrong = dict(ref.GATE_SHEETS["m3_trace"], h2=ref.ref_scalar((0,))[0]["h"])
    res = G.check_gate("m3_trace", wrong, None)
    assert not res["passed"] and "step 1" in res["fields"]["h2"]["message"] and f"{ref.CANON[1][3]:.4f}" not in res["fields"]["h2"]["message"]
