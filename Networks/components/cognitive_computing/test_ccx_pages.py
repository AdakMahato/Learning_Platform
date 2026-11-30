"""Page-level tests (Streamlit AppTest) of the Cognitive Computing Concepts and Sandbox renderers: search/filters/detail, malformed data, every Sandbox control, presets, reset, validation, and the integrity rules
(no mission, labbook or other non-`ccx_` state is ever written; nothing imports Nengo/TensorFlow; other courses and the unmodified generic pages are unaffected)."""

from __future__ import annotations

import pathlib
import subprocess
import sys

import pytest
from streamlit.testing.v1 import AppTest

ROOT = pathlib.Path(__file__).resolve().parents[2]
BOOT = f"""
import sys
sys.path.insert(0, r"{ROOT}")
import streamlit as st
from core.course_loader import load_course
from core.course_context import set_active_course
course = load_course("cognitive_computing"); set_active_course(course)
"""


def page(kind: str, extra: str = "", pre: str = "") -> AppTest:
    return AppTest.from_string(BOOT + pre + f"\nfrom courses.cognitive_computing.page_adapters import render_{kind}\nrender_{kind}(course)\n" + extra, default_timeout=120)


def rows(at):
    return [b for b in at.button if b.key and b.key.startswith("ccx_open_")]


def metric(at, label):
    return next(m.value for m in at.metric if m.label == label)


# --- Concepts -------------------------------------------------------------------------------------------------------------------------------------------
def test_concepts_page_default_lists_all_47_concepts_without_error():
    at = page("concepts").run()
    assert not at.exception and not at.error and len(rows(at)) == 47
    assert any("47 concepts" in m.value for m in at.markdown) and any("Partial at teaching scale" in m.value for m in at.markdown)
    assert any("Neural basics" in m.value for m in at.markdown)


def test_search_filters_compose_and_clear():
    at = page("concepts").run()
    at.text_input(key="ccx_q").set_value("learning rate").run()
    assert "ccx_open_gradient_step" in [b.key for b in rows(at)] and len(rows(at)) < 10
    at.text_input(key="ccx_q").set_value("zzzzqq").run()
    assert not rows(at) and any("No concepts match" in i.value for i in at.info)
    at.button(key="ccx_clear").click().run()
    assert at.text_input(key="ccx_q").value == "" and len(rows(at)) == 47
    at.selectbox(key="ccx_family").set_value("Spiking neurons").run()
    assert sorted(b.key for b in rows(at)) == ["ccx_open_lif_neuron", "ccx_open_rate_vs_timing"]
    at.selectbox(key="ccx_depth").set_value("Partial at teaching scale").run()
    assert not rows(at)                                                                         # spiking x partial = nothing: composes as an intersection
    at.selectbox(key="ccx_depth").set_value("All").run(); at.selectbox(key="ccx_arc").set_value("Arc 7").run()
    assert len(rows(at)) >= 2 and "ccx_open_lif_neuron" in [b.key for b in rows(at)]
    at.button(key="ccx_clear").click().run()
    assert len(rows(at)) == 47


def test_arc_and_depth_filters_each_work_alone():
    at = page("concepts").run()
    at.selectbox(key="ccx_depth").set_value("Partial at teaching scale").run()
    n_partial = len(rows(at)); assert 7 <= n_partial < 47
    at.selectbox(key="ccx_depth").set_value("All").run(); at.selectbox(key="ccx_arc").set_value("Arc 1").run()
    assert len(rows(at)) == 16 and all(not b.key.endswith(("lif_neuron",)) for b in rows(at))


def test_detail_view_shows_the_learning_structure_figure_links_and_back():
    at = page("concepts").run()
    at.button(key="ccx_open_lif_neuron").click().run()
    assert not at.exception and at.header[0].value == "The leaky integrate-and-fire neuron"
    text = " ".join(m.value for m in at.markdown)
    for h in ("What it is", "Why it matters", "How it works", "A concrete example", "Worked example, step by step", "Picture", "Assumptions and limits", "A common mistake", "Connections", "Try it"):
        assert h in text, h
    assert len(at.get("plotly_chart")) >= 1 and any("ceil(" in m.value for m in at.markdown)           # a real figure and the computed first-spike step
    assert "ccx_try_lif_neuron" in [b.key for b in at.button] and "ccx_m_lif_neuron_CC7-M2" in [b.key for b in at.button]
    at.button(key="ccx_back").click().run()
    assert len(rows(at)) == 47


def test_partial_entries_show_their_scope_note_and_core_entries_do_not():
    at = page("concepts").run(); at.button(key="ccx_open_conditional_independence").click().run()
    assert any("Scope:" in w.value and "Markov" in w.value for w in at.warning)
    at = page("concepts").run(); at.button(key="ccx_open_hopfield_memory").click().run()
    assert not at.warning


def test_related_concept_buttons_move_between_entries():
    at = page("concepts").run(); at.button(key="ccx_open_bayes_rule").click().run()
    rel = [b for b in at.button if b.key.startswith("ccx_rel_bayes_rule_")]
    assert rel
    rel[0].click().run()
    assert at.header[0].value != "Bayes' rule and odds" and not at.exception


def test_glossary_entry_opens_without_atlas_only_sections_and_unknown_open_id_recovers():
    at = page("concepts").run(); at.button(key="ccx_open_neuron").click().run()
    assert not at.exception and at.header[0].value == "Artificial Neuron" and not at.get("plotly_chart")
    at = page("concepts", pre="st.session_state['ccx_open'] = 'does_not_exist'\n").run()
    assert not at.exception and len(rows(at)) == 47


def test_malformed_atlas_data_is_reported_not_a_crash(monkeypatch):
    from courses.cognitive_computing import concept_atlas as D
    broken = {"id": "broken", "title": "Broken entry", "family": "nope", "depth": "deep", "arcs": [2], "missions": ["CC99-M1"]}
    monkeypatch.setattr(D, "ATLAS", D.ATLAS + (broken,))                                         # restored automatically: the module is process-global
    at = page("concepts").run()
    assert not at.exception and at.error and "problems" in at.error[0].value and len(rows(at)) == 48
    at.button(key="ccx_open_broken").click().run()
    assert not at.exception                                                                     # even the broken entry opens without crashing the page
    at.button(key="ccx_back").click().run()
    assert not at.exception and len(rows(at)) == 48


def test_deep_link_query_parameter_opens_the_concept_and_a_bad_one_is_ignored():
    at = AppTest.from_string(BOOT + "\nst.query_params['ccx_concept'] = 'lif_neuron'\nfrom courses.cognitive_computing.page_adapters import render_concepts\nrender_concepts(course)\n", default_timeout=120).run()
    assert not at.exception and at.header[0].value == "The leaky integrate-and-fire neuron"
    at = AppTest.from_string(BOOT + "\nst.query_params['ccx_concept'] = 'nope'\nfrom courses.cognitive_computing.page_adapters import render_concepts\nrender_concepts(course)\n", default_timeout=120).run()
    assert not at.exception and len(rows(at)) == 47


# --- Sandbox --------------------------------------------------------------------------------------------------------------------------------------------
def tool(tid: str) -> AppTest:
    return page("sandbox", pre=f"st.session_state['ccx_sb_open'] = '{tid}'\n").run()


def test_sandbox_catalogue_lists_six_new_tools_and_the_existing_arc_1_tool_and_searches():
    at = page("sandbox").run()
    assert not at.exception and any("7 tools" in m.value for m in at.markdown)
    opens = [b.key for b in at.button if b.key.startswith("ccx_sb_open_")]
    assert len(opens) == 7 and "ccx_sb_open_cc1_feedforward_playground" in opens
    at.text_input(key="ccx_sb_q").set_value("spike").run()
    assert [b.key for b in at.button if b.key.startswith("ccx_sb_open_")] == ["ccx_sb_open_cc_sb_lif_neuron"]
    at.text_input(key="ccx_sb_q").set_value("zzzz").run()
    assert any("No tools match" in i.value for i in at.info)


def test_every_tool_renders_with_the_full_contract_and_no_error():
    from components.cognitive_computing import ccx_sandbox_page as P
    for tid in P.TOOLS:
        at = tool(tid)
        assert not at.exception and not at.error, tid
        text = " ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption) + " ".join(e.label for e in at.expander)
        for need in ("Goal.", "How the numbers arise", "What changed, and why?", "Limits and provenance", "Concepts and missions"):
            assert need in text, (tid, need)
        assert at.selectbox and at.button and len(at.metric) >= 2 and len(at.get("plotly_chart")) >= 1, tid
        assert [b.key for b in at.button if b.key.endswith("_apply")] and [b.key for b in at.button if b.key.endswith("_reset")], tid
        assert any("In words" in c.value for c in at.caption), tid


def test_arc_1_tool_still_opens_through_the_existing_catalogue_path():
    at = tool("cc1_feedforward_playground")
    assert not at.exception and "Feedforward Network Playground" in at.title[0].value


def test_threshold_controls_change_the_counts_as_the_hand_computed_values_say():
    at = tool("cc_sb_decision_threshold")
    assert (metric(at, "True positives"), metric(at, "False positives"), metric(at, "False negatives (missed)"), metric(at, "Detection delay (readings)")) == ("4", "1", "2", "2")
    at.slider(key="ccx_sb_threshold_threshold").set_value(38.0).run()
    assert (metric(at, "True positives"), metric(at, "False positives"), metric(at, "False negatives (missed)"), metric(at, "Detection delay (readings)")) == ("1", "0", "5", "3")
    at.slider(key="ccx_sb_threshold_threshold").set_value(35.0).run(); at.slider(key="ccx_sb_threshold_persistence").set_value(2).run()
    assert (metric(at, "True positives"), metric(at, "False positives"), metric(at, "Detection delay (readings)")) == ("3", "0", "3")
    assert any("False positives" in m.value and "baseline run" in m.value for m in at.markdown)


def test_hopfield_controls_change_the_outcome():
    at = tool("cc_sb_hopfield")
    assert metric(at, "Outcome").startswith("a stored pattern A")
    at.toggle(key="ccx_sb_hopfield_store_b").set_value(False).run(); at.multiselect(key="ccx_sb_hopfield_flipped").set_value(list(range(8))).run()
    assert "inverse" in metric(at, "Outcome") and not at.exception
    at.toggle(key="ccx_sb_hopfield_store_b").set_value(True).run(); at.radio(key="ccx_sb_hopfield_target").set_value("B").run()
    assert not at.exception and "Energy: cue to final" in [m.label for m in at.metric]


def test_gradient_controls_change_verdict_factor_and_final_loss():
    at = tool("cc_sb_gradient_descent")
    assert metric(at, "Shrink factor per step (1 - eta a)") == "0.8" and any("converges monotonically" in m.value for m in at.markdown)
    at.slider(key="ccx_sb_gradient_eta").set_value(1.2).run()
    assert metric(at, "Shrink factor per step (1 - eta a)") == "-1.4" and any("diverges" in m.value for m in at.markdown)
    at.slider(key="ccx_sb_gradient_a").set_value(1.0).run()
    assert metric(at, "Shrink factor per step (1 - eta a)") == "-0.2" and any("overshoots" in m.value for m in at.markdown)
    at.slider(key="ccx_sb_gradient_steps").set_value(1).run()
    assert not at.exception


def test_recurrent_controls_change_the_gradient_magnitude():
    at = tool("cc_sb_recurrent_gradient")
    m0 = metric(at, "|dh_10/dh_1|"); assert float(m0) < 0.01 and metric(at, "Verdict").startswith("vanishes")
    at.slider(key="ccx_sb_recurrent_w").set_value(0.0).run()
    assert float(metric(at, "|dh_10/dh_1|")) == 0.0
    at.slider(key="ccx_sb_recurrent_steps").set_value(3).run()
    assert "|dh_3/dh_1|" in [m.label for m in at.metric]


def test_lif_controls_change_spikes_and_the_below_threshold_warning():
    at = tool("cc_sb_lif_neuron")
    assert metric(at, "Spikes") == "4" and metric(at, "First spike at step") == "9" and metric(at, "Rate (spikes per step)") == "0.1"
    at.slider(key="ccx_sb_lif_current").set_value(0.5).run()
    assert metric(at, "Spikes") == "0" and any("never fires" in w.value for w in at.warning)
    at.slider(key="ccx_sb_lif_current").set_value(1.0).run(); at.slider(key="ccx_sb_lif_refractory").set_value(2).run()
    assert metric(at, "Spikes") == "3"                                                              # spikes at 9, 20, 31
    at.slider(key="ccx_sb_lif_alpha").set_value(0.8).run(); at.slider(key="ccx_sb_lif_refractory").set_value(0).run()
    assert metric(at, "First spike at step") == "5"


def test_fusion_controls_change_posterior_decision_and_double_counting_warning():
    at = tool("cc_sb_bayes_fusion")
    assert metric(at, "Posterior probability of a fault") == "0.6122" and metric(at, "Decision") == "act"
    at.multiselect(key="ccx_sb_fusion_present").set_value([]).run()
    assert metric(at, "Posterior probability of a fault") == "0.05" and metric(at, "Decision") == "do not act"
    at.multiselect(key="ccx_sb_fusion_present").set_value(["vibration", "heat", "report"]).run(); at.multiselect(key="ccx_sb_fusion_double").set_value(["vibration"]).run()
    assert metric(at, "Posterior probability of a fault") == "0.8633" and any("twice" in w.value for w in at.warning)
    at.multiselect(key="ccx_sb_fusion_double").set_value([]).run(); at.slider(key="ccx_sb_fusion_prior").set_value(0.2).run()
    assert metric(at, "Posterior probability of a fault") == "0.8824"                      # prior 0.2: odds 0.25 x 30 = 7.5, p = 7.5 / 8.5


@pytest.mark.parametrize("tid,field,low", [("cc_sb_decision_threshold", "threshold", 30.5), ("cc_sb_gradient_descent", "eta", 0.5), ("cc_sb_lif_neuron", "current", 2.0), ("cc_sb_recurrent_gradient", "w", 1.0), ("cc_sb_bayes_fusion", "prior", 0.3)])
def test_presets_apply_and_reset_restores_the_documented_defaults(tid, field, low):
    from components.cognitive_computing import ccx_sandbox_page as P
    at = tool(tid)
    short = tid.replace("cc_sb_", "").replace("decision_threshold", "threshold").replace("gradient_descent", "gradient").replace("lif_neuron", "lif").replace("bayes_fusion", "fusion").replace("recurrent_gradient", "recurrent")
    key = f"ccx_sb_{short}_{field}"
    default = at.session_state[key]
    at.slider(key=key).set_value(low).run()
    assert at.session_state[key] == low
    at.button(key=f"ccx_sb_{short}_reset").click().run()
    assert at.session_state[key] == default
    presets = at.selectbox(key=f"ccx_sb_{short}_preset").options
    assert len(presets) >= 4
    at.selectbox(key=f"ccx_sb_{short}_preset").set_value(presets[1]).run(); at.button(key=f"ccx_sb_{short}_apply").click().run()
    assert not at.exception and at.session_state[key] is not None


def test_a_named_preset_sets_the_documented_values():
    at = tool("cc_sb_decision_threshold")
    at.selectbox(key="ccx_sb_threshold_preset").set_value("Low threshold (30.5 deg C)").run(); at.button(key="ccx_sb_threshold_apply").click().run()
    assert at.session_state["ccx_sb_threshold_threshold"] == 30.5 and metric(at, "False positives") == "3" and metric(at, "False negatives (missed)") == "0"
    at.button(key="ccx_sb_threshold_reset").click().run()
    assert at.session_state["ccx_sb_threshold_threshold"] == 35.0 and metric(at, "True positives") == "4"


# --- integrity ------------------------------------------------------------------------------------------------------------------------------------------
def test_sandbox_and_concepts_never_touch_progress_or_any_non_ccx_state():
    pre = "st.session_state['mission_states'] = {'CC7-M7': {'stage_index': 3, 'completed_stages': [0, 1, 2]}}\nst.session_state['labbook'] = {'gate_evidence': {'prune_cut': {'passed': True}}}\n"
    for kind, sel in (("sandbox", "cc_sb_lif_neuron"), ("concepts", None)):
        at = page(kind, pre=pre + (f"st.session_state['ccx_sb_open'] = '{sel}'\n" if sel else "")).run()
        before = {k: repr(v) for k, v in at.session_state.filtered_state.items() if not k.startswith(("ccx_", "$$", "_", "FormSubmitter"))}
        if sel:
            at.slider(key="ccx_sb_lif_current").set_value(2.0).run(); at.button(key="ccx_sb_lif_reset").click().run()
        else:
            at.text_input(key="ccx_q").set_value("spike").run(); at.button(key="ccx_open_lif_neuron").click().run()
        after = {k: repr(v) for k, v in at.session_state.filtered_state.items() if not k.startswith(("ccx_", "$$", "_", "FormSubmitter"))}
        assert before == after and before["mission_states"].count("CC7-M7") == 1 and "'completed_stages': [0, 1, 2]" in after["mission_states"], kind
        assert not at.exception


def test_nothing_imports_nengo_or_tensorflow():
    code = ("import sys; sys.path.insert(0, r'%s')\nimport courses.cognitive_computing.page_adapters as p\nfrom components.cognitive_computing import ccx_concepts_page, ccx_sandbox_page, ccx_atlas, ccx_figures, ccx_sandbox_models\n"
            "bad = [m for m in sys.modules if m.split('.')[0] in ('nengo', 'nengo_dl', 'tensorflow', 'keras', 'torch')]\nassert not bad, bad\nprint('clean')" % ROOT)
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT)
    assert "clean" in out.stdout, out.stderr[-400:]


def test_no_guarded_or_protected_file_was_modified_by_this_work():
    import hashlib, yaml
    out = subprocess.run(["git", "status", "--porcelain", "--", "core/concept_registry.py", "core/navigation.py", "core/course_loader.py", "components/layout.py", ".streamlit"], cwd=ROOT, capture_output=True, text=True).stdout
    assert out.strip() == "", out                                                                       # no registry, loader, navigation, layout or theme change (E1 touches only core/course_pages.py and the two pages)
    cc = ROOT / "courses" / "cognitive_computing"
    assert hashlib.sha256((cc / "concepts.py").read_bytes()).hexdigest() == "9be56075edf9063398f1fe1f493aa1b5231f6a4c3dfdbbab27364c2cd6ac2ffa" and not (cc / "concepts").exists()
    d = yaml.safe_load((cc / "course.yaml").read_text(encoding="utf-8"))
    assert d["features"] == {"missions": True, "concepts": False, "sandbox": False} and len(d["mission_order"]) == 136
