"""Regression tests for defects found by the final per-screen visual inspection (2026-11-20). Each would fail on the previous code."""
import json
import pathlib
import re

from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_amplitudes as qa
from components.quantum_computing import qc_content, qc_figures as qf

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _stage_app(sid, extra=""):
    mid = sid.rsplit("-S", 1)[0]
    code = (f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing import qc_content\nfrom components.quantum_computing.qc_stage_ui import render_stage\n"
            f"st_=[x for x in qc_content.load_mission('{mid}')['stages'] if x['id']=='{sid}'][0]\n{extra}render_stage(st_)")
    return AppTest.from_string(code, default_timeout=90).run()


def _texts(at):
    return [e.value for e in at.markdown] + [e.value for e in at.caption] + [str(e.value) for e in at.text]


def _specs(at):
    return [json.loads(c.proto.spec) for c in at.get("plotly_chart")]


def test_float_noise_is_not_printed_as_a_value():
    assert qa.format_complex(complex(0.5, 4.33e-17)) == "0.5"
    assert qa.format_complex(complex(4.33e-17, -0.5)) == "-0.5i"
    assert qa.format_complex(complex(1e-12, 0)) != "0" and qa.format_complex(complex(0.3, 0.3)) == "0.3+0.3i"      # a genuinely tiny lone value is kept


def test_show_makes_string_categories_categorical_and_titles_wrap_without_a_modebar():
    code = (f"import sys; sys.path.insert(0, r'{ROOT}')\nimport plotly.graph_objects as go\nfrom components.quantum_computing.qc_figures import show\n"
            "fig = go.Figure(go.Bar(x=['0','1'], y=[0.75,0.25]))\nfig.update_layout(title='A very long chart title that would be clipped on a phone width chart area')\nshow(fig, key='t')")
    at = AppTest.from_string(code, default_timeout=60).run()
    spec = _specs(at)[0]
    assert spec["layout"]["xaxis"]["type"] == "category"                       # no -0.5 / 0.5 / 1.5 ticks for a two-outcome axis
    assert "<br>" in spec["layout"]["title"]["text"] and spec["layout"]["title"]["x"] == 0
    assert json.loads(at.get("plotly_chart")[0].proto.config)["displayModeBar"] is False


def test_equal_scale_figures_shrink_the_plot_area_instead_of_stretching_one_axis():
    fig = qf.sum_fig(0.3, 0.3j)
    assert fig.layout.yaxis.scaleanchor == "x" and fig.layout.yaxis.constrain == "domain" and fig.layout.xaxis.constrain == "domain"
    fig = qf.phasor_fig({"a": 0.5 + 0.2j})
    assert fig.layout.yaxis.constrain == "domain"


def test_real_plane_sum_figure_is_labelled_as_a_real_plane_with_its_own_names():
    fig = qf.sum_fig(1 + 1j, 1 - 1j, title="Linear combination a b1 + b b2 in the real plane", names=("a b1", "b b2", "v"), real_plane=True)
    assert fig.layout.xaxis.title.text.startswith("x") and fig.layout.yaxis.title.text.startswith("y")
    assert any(t.name.startswith("a b1") for t in fig.data) and "Imaginary" not in fig.layout.yaxis.title.text


def test_model_switcher_draws_a_z_histogram_for_every_model():
    at = _stage_app("QC0-M2-S4")
    for model in ("deterministic", "classical", "qubit"):
        keys = [r.key for r in at.radio if r.key and r.key.endswith("_model")]
        at.radio(key=keys[0]).set_value(model).run()
        titles = [s["layout"].get("title", {}).get("text", "") for s in _specs(at)]
        assert any("Z-basis outcome probabilities" in t.replace("<br>", " ") for t in titles), (model, titles)


def test_routing_chart_starts_at_zero_and_labels_zero_swaps():
    at = _stage_app("QC0-M6-S3")
    bar = next(t for s in _specs(at) for t in s["data"] if t["type"] == "bar")
    spec = next(s for s in _specs(at) if any(t["type"] == "bar" for t in s["data"]))
    assert spec["layout"]["yaxis"]["range"][0] == 0 and bar.get("text") is not None


def test_no_python_repr_leaks_in_lab_text():
    pat = re.compile(r"\['|\('[\w+\-.]|\[\['")
    for sid in ("QC2-M2-S4", "QC3-M4-S1", "QC3-M8-S1", "QC3-M8-S2", "QC3-M8-S3"):
        at = _stage_app(sid)
        for t in _texts(at):
            assert not pat.search(t), (sid, t[:120])


def test_no_raw_latex_style_braces_in_teaching_text():
    for a in range(4):
        for m in range(1, 9):
            for s in qc_content.load_mission(f"QC{a}-M{m}")["stages"]:
                assert "e^{" not in json.dumps(s["interaction"]) and "e^{" not in s["teaching"], s["id"]


def test_arc_summary_counts_gates_persisted_in_mission_states_not_only_session_evidence():
    mid = "QC0-M1"
    stages = qc_content.load_mission(mid)["stages"]
    gate_idx = [i for i, s in enumerate(stages) if s["cls"] == "G"]
    extra = f"import streamlit as st\nst.session_state['mission_states'] = {{'{mid}': {{'completed_stages': {gate_idx!r}}}}}\n"
    at = _stage_app("QC0-M8-S8", extra)
    tbl = next(t for t in at.table)
    rows = dict(zip(tbl.value["Mission"], tbl.value["Gates passed"]))
    assert rows[mid] == f"{len(gate_idx)} of {len(gate_idx)}"                  # previously "0 of N" after a reload


def test_assessed_gate_labs_state_that_the_lab_example_may_differ_from_the_task():
    at = _stage_app("QC1-M5-S6")
    assert any("The lab above is for exploring" in t for t in _texts(at))


def test_qc1_m7_s6_prompt_no_longer_prints_the_answer_ledger():
    s = next(x for x in qc_content.load_mission("QC1-M7")["stages"] if x["id"] == "QC1-M7-S6")
    assert "factor `1/2`" not in s["teaching"] and "||v||^2 = 4" not in s["teaching"]


def test_phasor_figures_carry_values_in_the_legend_not_as_overprinting_in_plot_text():
    fig = qf.phasor_fig({"a": 0.5 + 0.2j, "b": 0.5 + 0.2j})
    assert all("text" not in (t.mode or "") for t in fig.data)
    assert any("a:" in (t.name or "") for t in fig.data)


def test_real_plane_legend_uses_coordinate_tuples_not_complex_numbers():
    fig = qf.sum_fig(2, -1j, title="x", names=("a e1", "b e2", "v"), real_plane=True)
    names = [t.name for t in fig.data]
    assert any("(2, 0)" in n for n in names) and any("(0, -1)" in n for n in names) and not any(n.endswith("-i") or "-i " in n for n in names)


def test_numeric_placeholder_is_short_enough_for_narrow_fields_and_the_authoring_note_is_gone():
    from components.quantum_computing import qc_inputs
    import inspect
    ph = inspect.signature(qc_inputs.real_field).parameters["placeholder"].default
    assert len(ph) <= 24
    s = next(x for x in qc_content.load_mission("QC3-M1")["stages"] if x["id"] == "QC3-M1-S1")
    assert "no gate initially" not in json.dumps(s["interaction"])


def test_course_stylesheet_lets_tables_scroll_and_metrics_wrap_on_narrow_screens():
    src = (ROOT / "components/quantum_computing/qc_registry_adapter.py").read_text(encoding="utf-8")
    assert 'stTable"],[data-testid="stTable"]>div' in src and "overflow-x:auto" in src and "stMetricLabel" in src
