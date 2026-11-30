"""Shared input primitives: parsing rules, rejection of unsafe/ambiguous text, per-gate tolerance behaviour, widget wiring."""
import math
import pathlib
from fractions import Fraction

import pytest
from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_gate, qc_inputs as qi

ROOT = pathlib.Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("text,want", [("0.75", 0.75), ("  .5 ", 0.5), ("-0.25", -0.25), ("3/4", 0.75), ("-1/3", -1 / 3), ("1e-3", 1e-3), ("5.", 5.0),
                                       ("sqrt(3)/2", math.sqrt(3) / 2), ("sqrt(2)", math.sqrt(2)), ("-sqrt(2)/2", -math.sqrt(2) / 2), ("+7", 7.0),
                                       ("1/sqrt(2)", 1 / math.sqrt(2)), ("-1/sqrt(2)", -1 / math.sqrt(2)), ("1/sqrt 2", 1 / math.sqrt(2)), ("(4+sqrt(3))/8", (4 + math.sqrt(3)) / 8), ("(2-sqrt(3))/4", (2 - math.sqrt(3)) / 4),
                                       ("2+3", 5.0), ("3*(1+1)/2", 3.0), ("sqrt(3)/2", math.sqrt(3) / 2), ("2*pi/3", 2 * math.pi / 3)])
def test_accepted_real_forms(text, want):
    p = qi.parse_real(text)
    assert p.ok and p.error is None and math.isclose(p.value, want, rel_tol=1e-15, abs_tol=1e-15)


@pytest.mark.parametrize("text", ["", "   ", None, "nan", "inf", "-inf", "1,5", "1 000", "1/0", "(1+1)/2*3", "sqrt(2)/0", "sqrt(-1)", "0.5i", "__import__('os')", "1/2/3", "abc", "2**3", "1/(1-1)", "sqrt(1-2)", "sqrt()", "(1+2", "1+", "x+1", "pow(2,3)", "(" * 12 + "1" + ")" * 12, "1+" * 50 + "1", "0x10", "1e999"])
def test_rejected_forms_have_a_field_specific_message(text):
    p = qi.parse_real(text, "P(0)")
    assert not p.ok and p.value is None and p.error.startswith("P(0)")


def test_exact_value_is_kept_for_decimals_and_fractions_and_nothing_is_rounded():
    assert qi.parse_real("3/4").exact == Fraction(3, 4)
    assert qi.parse_real("0.1").exact == Fraction(1, 10) and qi.parse_real("0.1").value == 0.1
    assert qi.parse_real("sqrt(3)/2").exact is None
    assert qi.parse_real("0.123456789012345678").value == 0.123456789012345678


def test_complex_requires_both_fields_and_never_implies_zero():
    c = qi.parse_complex_pair("0.5", "-1/2")
    assert c.ok and c.value == complex(0.5, -0.5)
    assert qi.parse_complex_pair("1", "").value is None and len(qi.parse_complex_pair("1", "").errors) == 1
    both = qi.parse_complex_pair("x", "y", "alpha")
    assert not both.ok and len(both.errors) == 2 and all("alpha" in e for e in both.errors)
    assert qi.parse_complex_pair("0", "0").value == 0j                      # explicit zero is fine


def test_parse_fields_reports_each_bad_field():
    vals, errs = qi.parse_fields({"a": "1/2", "b": "oops", "c": ""}, {"b": "Second", "c": "Third"})
    assert vals == {"a": 0.5} and set(errs) == {"b", "c"} and errs["b"].startswith("Second") and errs["c"].startswith("Third")


def test_decimal_answers_follow_the_per_gate_tolerance_without_normalising():
    gate = {"id": "t", "kind": "numeric", "key": {"x": 0.75}, "tol": 1e-9}
    assert qc_gate.grade(gate, {"x": qi.parse_real("3/4").value}).passed
    assert qc_gate.grade(gate, {"x": qi.parse_real("0.7500000001").value}).passed             # 1e-10 off: inside the 1e-9 tolerance
    assert qc_gate.grade(gate, {"x": 0.75 + 5e-10}).passed and not qc_gate.grade(gate, {"x": 0.75 + 5e-9}).passed
    loose = {**gate, "tol": 1e-3}
    assert qc_gate.grade(loose, {"x": 0.7504}).passed and not qc_gate.grade(loose, {"x": 0.7515}).passed
    big = {"id": "t", "kind": "numeric", "key": {"n": 750}, "tol": 1e-9}
    assert qc_gate.grade(big, {"n": 750 + 5e-7}).passed and not qc_gate.grade(big, {"n": 751}).passed   # relative tolerance for |value| > 1


def test_inequivalent_answers_are_not_accepted():
    gate = {"id": "t", "kind": "numeric", "key": {"p": 0.75}, "tol": 1e-9}
    for wrong in ("0.75^2", "0.866", "1/4", "3/5"):
        p = qi.parse_real(wrong)
        assert (not p.ok) or not qc_gate.grade(gate, {"p": p.value}).passed


def _app(body):
    return AppTest.from_string(f"import sys; sys.path.insert(0, r'{ROOT}')\nimport streamlit as st\nfrom components.quantum_computing import qc_inputs as qi\n{body}", default_timeout=30).run()


def test_real_field_widget_shows_error_only_after_text_is_entered():
    at = _app("t, p = qi.real_field('Probability', 'k')\nst.write('ok' if p.ok else 'bad')")
    assert not at.exception and not at.caption and at.markdown[-1].value == "bad"
    at.text_input(key="k").set_value("1/0").run()
    assert any("denominator" in c.value for c in at.caption)
    at.text_input(key="k").set_value("3/4").run()
    assert at.markdown[-1].value == "ok" and not at.caption


def test_complex_field_widget_two_labelled_fields_and_values():
    at = _app("c = qi.complex_field('alpha', 'a')\nst.write(repr(c.value))")
    assert at.text_input(key="a_re").label == "alpha: real part" and at.text_input(key="a_im").label == "alpha: imaginary part"
    at.text_input(key="a_re").set_value("sqrt(3)/2").run()
    assert at.markdown[-1].value == "None" and any("imaginary" in c.value for c in at.caption)
    at.text_input(key="a_im").set_value("1/2").run()
    assert at.markdown[-1].value == repr(complex(math.sqrt(3) / 2, 0.5))
