"""Visual/model synchronisation: the plotted numbers are read back from the rendered Plotly spec and compared with an independent calculation."""
import json
import math
import pathlib

import numpy as np
from streamlit.testing.v1 import AppTest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _app(mid):
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('{mid}')"
    return AppTest.from_string(code, default_timeout=120).run()


def _fig(at, key_fragment):
    for c in at.get("plotly_chart"):
        spec = json.loads(c.proto.spec)
        if key_fragment in (c.proto.id or "") or key_fragment in json.dumps(spec.get("layout", {}).get("title", {})).replace("<br>", " "):
            return spec
    raise AssertionError(f"no figure matching {key_fragment!r}")


def test_rotated_probability_curve_marker_matches_cos_sin_squared():
    at = _app("QC3-M6")
    at.select_slider(key="qc_QC3-M6-S3_lab_th").set_value("pi/3").run()
    spec = _fig(at, "Probabilities for |0> as the basis angle changes")
    marker = next(t for t in spec["data"] if t.get("name") == "selected theta")
    assert np.allclose(marker["y"], [math.cos(math.pi / 6) ** 2, math.sin(math.pi / 6) ** 2]) and np.allclose(marker["x"], [math.pi / 3] * 2)
    curve = next(t for t in spec["data"] if t.get("name", "").startswith("P(b0)"))
    assert np.allclose(curve["y"], [math.cos(x / 2) ** 2 for x in curve["x"]]) and spec["layout"]["xaxis"]["title"]["text"].startswith("theta")


def test_shot_histogram_bars_are_the_seeded_counts_and_markers_the_expectation():
    at = _app("QC3-M4")
    spec = _fig(at, "Observed counts versus expected counts")
    bar = next(t for t in spec["data"] if t["type"] == "bar")
    mark = next(t for t in spec["data"] if t["type"] == "scatter")
    assert bar["y"] == [742, 258] and np.allclose(mark["y"], [750, 250])                 # seed 105, p0 = 0.75, N = 1000 defaults


def test_tensor_register_bars_follow_the_q0_rightmost_order():
    at = _app("QC2-M6")
    spec = _fig(at, "u (x) v by register basis state")
    assert spec["data"][0]["x"] == ["|00>", "|01>", "|10>", "|11>"]
    want = np.kron([1j, 1], [1, 1j])                                                     # exploration defaults u=(i,1), v=(1,i) (not the assessed (1,2), (i,1))
    assert np.allclose(spec["data"][0]["y"], want.real) and np.allclose(spec["data"][1]["y"], want.imag)


def test_three_qubit_assembly_bars_peak_at_indices_4_and_5():
    at = _app("QC2-M8")
    spec = _fig(at, "Assembled 3-qubit register |q2 q1 q0>")
    re = np.array(spec["data"][0]["y"])
    assert spec["data"][0]["x"][4] == "|100>" and spec["data"][0]["x"][5] == "|101>"                 # exploration register |1>|0>|+>, not the assessed |0>|+>|1>
    assert np.allclose(re, np.kron(np.kron([0, 1], [1, 0]), [1, 1]) / math.sqrt(2))


def test_trace_heatmap_outlines_the_diagonal_and_prints_entries():
    at = _app("QC2-M7")
    spec = _fig(at, "Matrix entries (main diagonal outlined)")
    assert spec["data"][0]["z"] == [[2.0, 0.0], [1.0, 5.0]] and len(spec["layout"]["shapes"]) == 2          # exploration matrix C = [[2,0],[1,5]], not the assessed A and B
    assert spec["data"][0]["text"] == [["2", "0"], ["1", "5"]]


def test_born_probability_bars_sum_to_one():
    at = _app("QC3-M3")
    spec = _fig(at, "Born probabilities")
    assert abs(sum(spec["data"][0]["y"]) - 1) < 1e-12


def test_qiskit_record_view_plots_the_pasted_counts_with_course_labels_and_analytic_markers():
    import json as _j
    rec = _j.loads((ROOT / "docs/course_design/quantum_computing/implementation/batch1/qiskit_visual_evidence/fixture_B/result.json").read_text(encoding="utf-8"))["record"]
    at = _app("QC3-M8")
    # go to the optional stage by rendering it directly
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_labs_qc3 import lab_qiskit\nlab_qiskit(None, lambda n: 'qk_'+n)"
    at = AppTest.from_string(code, default_timeout=60).run()
    at.text_area(key="qk_lab_rec").set_value(_j.dumps(rec)).run()
    spec = _fig(at, "counts from your Qiskit/Aer record")
    bar = next(t for t in spec["data"] if t["type"] == "bar")
    assert bar["x"] == ["|+>", "|->"] and sum(bar["y"]) == rec["shots"] and bar["y"] == [rec["counts"]["0"], rec["counts"]["1"]]
    mark = next(t for t in spec["data"] if t["type"] == "scatter")
    assert np.allclose(mark["y"], [rec["shots"] * 0.75, rec["shots"] * 0.25])


def test_qiskit_record_table_never_shows_a_bare_plus_or_minus_that_markdown_would_turn_into_a_bullet():
    import json as _j
    rec = _j.loads((ROOT / "docs/course_design/quantum_computing/implementation/batch1/qiskit_visual_evidence/fixture_B/result.json").read_text(encoding="utf-8"))["record"]
    code = "import sys; sys.path.insert(0, r'%s')\nfrom components.quantum_computing.qc_labs_qc3 import lab_qiskit\nlab_qiskit(None, lambda n: 'qk_'+n)" % ROOT
    at = AppTest.from_string(code, default_timeout=60).run()
    at.text_area(key="qk_lab_rec").set_value(_j.dumps(rec)).run()
    cells = [str(v) for t in at.table for v in t.value["Outcome"]]
    assert cells == ["|+>", "|->"]


def test_span_figure_dots_are_the_real_combinations_and_collapse_to_a_line_when_dependent():
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_labs_qc1 import lab_span\nlab_span({{'interaction': {{'lab_args': {{'op': 'span'}}}}}}, lambda n: 'sp_'+n)"
    at = AppTest.from_string(code, default_timeout=60).run()
    at.radio(key="sp_lab_mode").set_value("custom").run()
    at.slider(key="sp_lab_b2x").set_value(-1.0).run()
    spec = _fig(at, "Reachable combinations: plane")
    dots = next(t for t in spec["data"] if t["type"] == "scatter" and t.get("mode") == "markers" and t["name"].startswith("a b1"))
    grid = [i * 0.5 for i in range(-6, 7)]
    want = [(a * 1 + c * -1, a * 1 + c * 1) for a in grid for c in grid]                    # b1=(1,1), b2=(-1,1)
    assert np.allclose(dots["x"], [w[0] for w in want]) and np.allclose(dots["y"], [w[1] for w in want])
    at.slider(key="sp_lab_b2x").set_value(1.0).run()                                        # b2 = (1, 1) = b1: dependent
    spec = _fig(at, "Reachable combinations: line")
    dots = next(t for t in spec["data"] if t["type"] == "scatter" and t.get("mode") == "markers" and t["name"].startswith("a b1"))
    assert np.allclose(np.array(dots["x"]) - np.array(dots["y"]), 0)                        # every dot lies on y = x


def _lab(fn_module, fn, args, key_prefix="lb_"):
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.{fn_module} import {fn}\n{fn}({args!r}, lambda n: '{key_prefix}'+n)"
    return AppTest.from_string(code, default_timeout=60).run()


def test_gram_heatmap_colours_follow_entry_moduli_and_text_shows_the_exact_complex_entries():
    at = _lab("qc_labs_qc2", "lab_hilbert", {"interaction": {"lab_args": {"op": "gram"}}})
    at.radio(key="lb_lab_g").set_value("B").run()
    spec = _fig(at, "Gram matrix G_ij")
    v1, v2 = np.array([1, 1j]), np.array([1j, 1])
    G = np.array([[np.vdot(a, b) for b in (v1, v2)] for a in (v1, v2)])                 # independent: conjugate-first
    assert np.allclose(spec["data"][0]["z"], np.abs(G))
    assert spec["data"][0]["text"][0][1] == "0" and spec["data"][0]["text"][0][0] == "2"


def test_unitarity_heatmap_for_diag_1_2_is_not_the_identity():
    at = _lab("qc_labs_qc2", "lab_basis", {"interaction": {"lab_args": {"op": "unitary"}}})
    at.selectbox(key="lb_lab_u").set_value("D = diag(1,2)").run()
    spec = _fig(at, "U-dagger U")
    assert np.allclose(spec["data"][0]["z"], [[1, 0], [0, 4]])
