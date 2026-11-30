"""QC0-M6 specific tests: synthetic-profile arithmetic (independent), routing illustration, lab widgets, content hygiene."""
import pathlib
import re

import pytest
from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_content, qc_models

ROOT = pathlib.Path(__file__).resolve().parents[2]
M = qc_content.load_mission("QC0-M6")
S = {s["id"]: s for s in M["stages"]}


def test_ids_and_classes():
    assert [(k, v["cls"]) for k, v in S.items()] == [(f"QC0-M6-S{i}", c) for i, c in zip(range(1, 7), "GGGGOG")]
    assert "gate" not in S["QC0-M6-S5"]


def test_profiles_match_the_contract_and_only_a_meets_w1():
    P = qc_models.PROFILES
    assert P["A"] == {"connectivity": "line", "f2q": 0.995, "readout": 0.992, "crosstalk": 0.010}
    assert P["B"]["f2q"] == 0.990 and P["B"]["readout"] == 0.999 and P["B"]["crosstalk"] == 0.015
    assert P["C"]["f2q"] == 0.998 and P["C"]["readout"] == 0.985 and P["C"]["crosstalk"] == 0.030
    ok = {n: all(qc_models.meets_workload(p, True, 0.990, 0.012).values()) for n, p in P.items()}
    assert ok == {"A": True, "B": False, "C": False}
    # independent hand check of the failures
    assert 0.015 > 0.012 and 0.985 < 0.990 and 0.030 > 0.012
    assert S["QC0-M6-S6"]["gate"]["parts"]["device"]["key"] == "A"


def test_hard_constraints_not_a_score():
    P = qc_models.PROFILES
    assert max(P, key=lambda n: P[n]["f2q"]) == "C" and max(P, key=lambda n: P[n]["readout"]) == "B"      # single-metric winners are not A
    assert not all(qc_models.meets_workload(P["C"], True, 0.990, 0.012).values())
    loose = {n: all(qc_models.meets_workload(p, True, 0.980, 0.050).values()) for n, p in P.items()}
    assert loose == {"A": True, "B": True, "C": True}


def test_routing_burden_independent_counts():
    chain, dense = qc_models.WORKLOADS["chain"][1], qc_models.WORKLOADS["dense"][1]
    assert qc_models.routing_burden(chain, "line") == 0 and qc_models.routing_burden(chain, "all-to-all") == 0
    assert qc_models.routing_burden(dense, "line") == 0 + 1 + 2 + 0 + 1 + 0 == 4
    assert qc_models.routing_burden(dense, "all-to-all") == 0
    with pytest.raises(ValueError):
        qc_models.routing_burden(dense, "ring")


def test_no_real_world_vendor_or_current_claims_in_mission():
    text = (ROOT / "courses" / "quantum_computing" / "content" / "qc0_m6.yaml").read_text(encoding="utf-8").lower()
    for bad in ("ibm", "google", "ionq", "rigetti", "quantinuum", "psiquantum", "atom computing", "currently leading", "state of the art", "latest", "supremacy"):
        assert bad not in text, bad
    assert not re.search(r"\b20[12]\d\b", text)                                    # no dated real-world claims


def _app():
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('QC0-M6')"
    return AppTest.from_string(code, default_timeout=90).run()


def test_routing_lab_widgets_change_the_estimate():
    at = _app()
    sid = "QC0-M6-S3"
    val = lambda: next(m.value for m in at.metric if m.label.startswith("Estimated extra swaps"))
    assert val() == "0"
    at.selectbox(key=f"qc_{sid}_lab_w").set_value("dense").run()
    assert val() == "4"
    at.radio(key=f"qc_{sid}_lab_c").set_value("all-to-all").run()
    assert val() == "0"


def test_constraints_lab_widgets_change_the_verdicts():
    at = _app()
    sid = "QC0-M6-S6"
    verdicts = lambda: list(at.table[-1].value["Meets all?"])
    v = verdicts()
    assert v[0] == "PASS" and v[1] == "FAIL: xtalk" and v[2] == "FAIL: readout, xtalk"
    at.slider(key=f"qc_{sid}_lab_xt").set_value(0.05).run()
    at.slider(key=f"qc_{sid}_lab_ro").set_value(0.95).run()
    assert verdicts() == ["PASS", "PASS", "PASS"]


def test_s5_optional_stage_never_records_credit():
    at = _app()
    for c in ("c1", "c2", "c3"):
        at.radio(key=f"qc_QC0-M6-S5_probe_{c}").set_value("fact").run()
    assert not (at.session_state["qc_evidence"] if "qc_evidence" in at.session_state else {})


def test_wrong_feedback_for_each_s6_device():
    at = _app()
    sid = "QC0-M6-S6"
    at.radio(key=f"qc_{sid}_device").set_value("B").run()
    for oid in ("conn", "readout", "xtalk"):
        at.checkbox(key=f"qc_{sid}_reasons_{oid}").set_value(True)
    at.run()
    next(b for b in at.button if b.key == f"qc_{sid}_submit").click().run()
    assert any("crosstalk ceiling" in w.value for w in at.warning)
