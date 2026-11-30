"""Batch 1 remediation: user-visible defects found by the final browser QA (tests encode the corrected behaviour)."""
import pathlib
import re

from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_content

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _app(mid):
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('{mid}')"
    return AppTest.from_string(code, default_timeout=120).run()


def test_every_real_and_imaginary_entry_field_has_a_placeholder_and_a_label():
    at = _app("QC3-M2")
    fields = [t for t in at.text_input if t.key and (t.key.endswith("_re") or t.key.endswith("_im"))]
    assert fields
    for t in fields:
        assert t.placeholder == "e.g. 3/4" and "part" in t.label


def test_grid_entries_can_be_zero_based_and_say_so():
    at = _app("QC1-M8")
    labels = [t.label for t in at.text_input if t.key and t.key.startswith("qc_QC1-M8-S5_")]
    assert any(l.startswith("entry (0,1)") for l in labels) and not any(l.startswith("entry (2,") for l in labels)
    at3 = _app("QC3-M2")
    assert any(t.label.startswith("entry (1,1)") for t in at3.text_input)                  # the default stays one-based


def test_vector_construction_lab_does_not_print_plus_minus_signs():
    at = _app("QC1-M3")
    txt = " ".join(m.value for m in at.markdown)
    assert "e2 =" in txt and "+ -" not in txt


def test_rotated_basis_cross_term_has_a_single_sign():
    at = _app("QC3-M6")
    txt = " ".join(m.value for m in at.markdown)
    assert "+ +" not in txt and "- -" not in txt


def test_constraint_slider_shows_the_threshold_digits():
    at = _app("QC0-M6")
    sl = next(s for s in at.slider if s.key == "qc_QC0-M6-S6_lab_xt")
    assert sl.format == "%.3f" and abs(sl.value - 0.012) < 1e-12


def test_formative_state_stage_has_no_preselected_answer():
    at = _app("QC3-M1")
    assert at.radio(key="qc_QC3-M1-S1_lab_c").value is None
    assert at.radio(key="qc_QC3-M1-S1_probe_q").value is None


def test_dropdown_workload_names_fit_a_narrow_select():
    from components.quantum_computing import qc_models
    assert all(len(name) <= 30 for name, _ in qc_models.WORKLOADS.values())


def test_two_outcome_bar_charts_use_readable_category_ticks():
    at = _app("QC3-M7")
    import json
    specs = [json.loads(c.proto.spec) for c in at.get("plotly_chart")]
    bars = [sp for sp in specs if sp["data"][0].get("type") == "bar" and "basis outcome probabilities" in json.dumps(sp["layout"].get("title", {}))]
    assert bars and all(sp["layout"]["xaxis"]["tickfont"]["size"] >= 14 for sp in bars)


def test_gram_matrix_heatmap_uses_a_light_fill_so_entries_are_readable():
    at = _app("QC2-M3")
    import json
    specs = [json.loads(c.proto.spec) for c in at.get("plotly_chart")]
    hm = [s for s in specs if s["data"][0].get("type") == "heatmap"]
    assert hm and all(s["data"][0]["colorscale"][-1][1] == "#a9c8e6" for s in hm)


def test_stylesheet_aligns_input_rows_and_tightens_tables_on_phones():
    src = (ROOT / "components/quantum_computing/qc_registry_adapter.py").read_text(encoding="utf-8")
    assert "stHorizontalBlock\"]:has([data-testid=\"stTextInput\"]){align-items:flex-end}" in src and "@media (max-width:900px)" in src


def test_duplicate_preview_paragraph_removed_and_prompt_matches_the_lab():
    s6 = next(s for s in qc_content.load_mission("QC2-M6")["stages"] if s["id"] == "QC2-M6-S6")
    assert "A preview only" not in s6["teaching"]
    e2 = next(s for s in qc_content.load_mission("QC1-M2")["stages"] if s["id"] == "QC1-M2-S2")
    assert "cosine and sine values in the readout" in e2["teaching"]


def test_error_clinics_do_not_contain_the_corrected_values():
    s = next(s for s in qc_content.load_mission("QC1-M1")["stages"] if s["id"] == "QC1-M1-S6")
    shown = s["teaching"] + str(s["interaction"]["display"])
    assert "= 25" not in shown and "= 5`" not in shown and "|z| = 7" in shown                # the broken moduli no longer spell the right ones
    s4 = next(s for s in qc_content.load_mission("QC1-M4")["stages"] if s["id"] == "QC1-M4-S6")
    assert "(a, b) = (1, 3)" not in s4["teaching"] and "(6, 2)" in s4["teaching"] and s4["gate"]["parts"]["diag"]["key"] == "half"


def test_rotated_trace_lab_default_for_the_two_by_three_prompt_is_the_rectangular_matrix():
    at = _app("QC2-M7")
    assert any("Trace undefined" in e.value for e in at.error)
