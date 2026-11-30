"""Batch wiring tests for Cognitive Computing Arcs 5-8 (durable content-level checks): the exact CC0-CC8 mission order and file set, the course.yaml header and append-only structure, the shared
visualization registry (exact Cognitive Computing key sets, one import line per arc, render / completion-check parity, no duplicate keys, CRLF, additive edits only), artifact-key and component-id
collisions across arcs and courses, the established regression courses' sizes, and course isolation when switching A -> B -> A -> B between Cognitive Computing arcs and the other courses.
They read the course and registry CONTENT, so they keep passing after the working tree is committed (the numstat check is applied only while the edit is still an uncommitted diff)."""

from __future__ import annotations

import ast
import pathlib
import re
import subprocess

import pytest
import yaml
from streamlit.testing.v1 import AppTest

from components import visualization_registry as reg
from core.course_loader import discover_courses, load_course
from core.learning_path import get_learning_path
from core.mission_loader import load_mission

ROOT = pathlib.Path(__file__).resolve().parents[2]
PKG = ROOT / "components" / "cognitive_computing"
COURSE_YAML = ROOT / "courses" / "cognitive_computing" / "course.yaml"
REGISTRY = ROOT / "components" / "visualization_registry.py"
MISSIONS = ROOT / "courses" / "cognitive_computing" / "missions"
EXPECTED_ORDER = [f"CC{a}-M{i}" for a in range(17) for i in range(1, 9)]                    # Arc 0-16, 136 missions (Arcs 9-16 were appended later)
LATER_CC_KEYS = {                                                                                 # Arcs 9-16 lab keys, written out explicitly (not derived from the registry under test)
    9: ("cc9_bayes_lab", "cc9_graph_lab", "cc9_inference_lab"), 10: ("cc10_case_lab", "cc10_retrieval_lab", "cc10_analogy_lab", "cc10_cycle_lab"),
    11: ("cc11_plan_lab", "cc11_trace_lab", "cc11_search_lab", "cc11_conflict_lab", "cc11_budget_lab", "cc11_decision_lab"), 12: ("cc12_hypothesis_lab", "cc12_explanation_lab", "cc12_field_lab"),
    13: ("cc13_token_lab", "cc13_parse_lab", "cc13_meaning_lab"), 14: ("cc14_pipeline_lab", "cc14_tone_lab", "cc14_summary_lab", "cc14_story_lab", "cc14_ship_lab"),
    15: ("cc15_stream_lab", "cc15_predict_lab", "cc15_fuse_lab", "cc15_vision_lab", "cc15_audio_lab"),
    16: ("cc16_pipeline_lab", "cc16_data_lab", "cc16_question_lab", "cc16_hypothesis_lab", "cc16_retrieval_lab", "cc16_confidence_lab", "cc16_stress_lab", "cc16_trial_lab")}
BENCH_KEYS = ("ccbench_prune_lab", "ccbench_quant_lab", "ccbench_extract_lab", "ccbench_energy_lab", "ccbench_snn_lab", "ccbench_nengo_lab", "ccbench_speech_lab", "ccbench_edge_lab", "ccbench_commit_lab")                                                                       # lab-bench components used by stages that carry `added_in` (a stage inserted after the arc shipped)
ARC_TITLES = {5: "Follow the Error Trail", 6: "Don't Drop the Thread", 7: "Every Spike Tells a Story", 8: "The Time-Window Machine"}
CC_KEYS = {
    0: ("aster_incident_room", "aster_threshold_lab", "aster_architecture_builder", "aster_policy_lab", "aster_workbench"),
    1: ("cc1_neuron_lab", "cc1_network_lab", "cc1_xor_lab", "cc1_handover_lab"), 2: ("cc2_memory_lab", "cc2_energy_lab", "cc2_boltzmann_lab", "cc2_handover_lab"),
    3: ("cc3_sequence_lab", "cc3_state_lab", "cc3_handover_lab"), 4: ("cc4_baseline_lab", "cc4_candidate_lab", "cc4_growth_lab", "cc4_handover_lab"),
    5: ("cc5_error_lab", "cc5_chain_lab", "cc5_trail_lab", "cc5_repair_lab"), 6: ("cc6_cue_lab", "cc6_bptt_lab", "cc6_gate_lab", "cc6_trial_lab"),
    7: ("cc7_membrane_lab", "cc7_event_lab", "cc7_code_lab", "cc7_decode_lab"), 8: ("cc8_window_lab", "cc8_basis_lab", "cc8_replay_lab", "cc8_stress_lab")}
ALL_CC_KEYS = {k for v in CC_KEYS.values() for k in v}
ALL_ARC_KEYS = {**CC_KEYS, **LATER_CC_KEYS}
ARTIFACT_KEYS = ("aster_cognitive_system", "cc1_feedforward_model_card", "cc2_associative_memory_journal", "cc3_temporal_context_notebook", "cc4_cascade_growth_journal", "cc5_error_trail_labbook",
                 "cc6_sequence_memory_labbook", "cc7_spike_signal_labbook", "cc8_time_window_labbook")


@pytest.fixture(scope="module")
def course():
    return load_course("cognitive_computing")


# --- the course ---------------------------------------------------------------------------------------------------------------------------------------------
def test_the_course_order_is_exactly_cc0_to_cc8_and_matches_the_files_on_disk(course):
    assert course.mission_order == EXPECTED_ORDER and len(course.mission_order) == 136 and len(set(course.mission_order)) == 136
    assert [a.id for a in get_learning_path(course)] == EXPECTED_ORDER
    on_disk = sorted(p.stem for p in MISSIONS.glob("CC*.yaml"))
    assert on_disk == sorted(EXPECTED_ORDER)                                                   # no stray CC mission file, no listed ID without a file


def test_course_yaml_header_comment_is_current_and_the_list_is_append_only():
    raw = COURSE_YAML.read_bytes()
    assert b"\r" not in raw                                                                    # course.yaml is LF
    text = raw.decode("utf-8")
    assert "Arcs 0, 1, 2, 3 and 4 are implemented so" not in text and "Arcs 0, 1, 2, 3, 4, 5, 6, 7 and 8 are" in text
    lines = text.splitlines()
    ids = [ln.strip()[2:] for ln in lines if re.fullmatch(r"\s+- CC\d+-M\d", ln)]
    assert ids == EXPECTED_ORDER
    start = lines.index("mission_order:")
    comments = [ln for ln in lines[start:] if ln.startswith("  # Arc")]
    assert len(comments) == 17 and [c.split(" - ")[0] for c in comments] == [f"  # Arc {n}" for n in range(17)] and comments[5:9] == [f"  # Arc {n} - {t}" for n, t in ARC_TITLES.items()]
    d = yaml.safe_load(text)
    assert d["id"] == "cognitive_computing" and d["features"]["concepts"] is False and d["features"]["sandbox"] is False
    assert d["mission_order"] == EXPECTED_ORDER


def test_mission_stage_totals_for_the_batch(course):
    designed = gated = 0
    for n in range(5, 9):
        for i in range(1, 9):
            ms = load_mission("cognitive_computing", f"CC{n}-M{i}")
            original = [s for s in ms.stages if not s.get("added_in")]                      # lab-bench stages are counted separately (test_arc5_registry.ADDED)
            designed += sum(1 for s in original if s["type"] == "visualization")
            assert ms.stages[-1]["type"] == "completion" and len(original) == 9
    assert designed == 256
    from components.cognitive_computing import cc5_gates, cc6_gates, cc7_gates, cc8_gates
    for mod in (cc5_gates, cc6_gates, cc7_gates, cc8_gates):
        gated += len(mod.GATES)
        assert len(mod.STAGES) == 64 and sum(1 for *_x, g in mod.STAGES if g is None) == 1
    assert gated == 252


# --- the shared registry --------------------------------------------------------------------------------------------------------------------------------------
def _cc_registry_text() -> str:
    return REGISTRY.read_bytes().decode("utf-8")


def test_the_registry_carries_exactly_the_thirty_six_cognitive_computing_lab_keys_in_both_tables():
    assert len(ALL_CC_KEYS) == 36 and [len(CC_KEYS[a]) for a in range(9)] == [5, 4, 4, 3, 4, 4, 4, 4, 4]
    for key in ALL_CC_KEYS:
        assert reg.is_registered(key) and key in reg._REGISTRY and key in reg._COMPLETION_CHECKS, key
    cc_registry = {k for k in reg._REGISTRY if k.startswith(("aster_", "cc1_", "cc2_", "cc3_", "cc4_", "cc5_", "cc6_", "cc7_", "cc8_"))}
    cc_checks = {k for k in reg._COMPLETION_CHECKS if k.startswith(("aster_", "cc1_", "cc2_", "cc3_", "cc4_", "cc5_", "cc6_", "cc7_", "cc8_"))}
    assert cc_registry == ALL_CC_KEYS == cc_checks                                                # exact key set, render / completion-check parity
    for key in ALL_CC_KEYS:
        mod = __import__(f"components.cognitive_computing.{key}", fromlist=["x"])
        assert reg._REGISTRY[key] is mod.render and reg._COMPLETION_CHECKS[key] is mod.is_complete, key


def test_every_cognitive_computing_stage_component_is_registered_and_belongs_to_its_own_arc(course):
    for mid in EXPECTED_ORDER:
        arc = int(mid[2:].split("-")[0])
        for s in load_mission("cognitive_computing", mid).stages:
            if s["type"] == "visualization" and s.get("added_in"):
                assert (s["component"] in BENCH_KEYS or s["component"] == "ccdepth_lab") and reg.is_registered(s["component"]), (mid, s["component"])
            elif s["type"] == "visualization":
                assert s["component"] in ALL_ARC_KEYS[arc] and reg.is_registered(s["component"]), (mid, s["component"])


def test_one_import_line_per_arc_and_no_duplicate_dictionary_keys():
    text = _cc_registry_text()
    imports = [ln for ln in text.splitlines() if ln.startswith("from components.cognitive_computing import")]
    assert len(imports) == 17                                                       # Aster and Arcs 1-16 (the Arc 0 guard admits no other `import` line of this form)
    bench = [ln for ln in text.splitlines() if ln.startswith("from components.cognitive_computing.ccbench_")]
    assert len(bench) == len(BENCH_KEYS) and all(re.fullmatch(r"from components\.cognitive_computing\.(ccbench_\w+) import render as _\w+, is_complete as _\w+( +#.*)?", ln) for ln in bench), bench
    assert {re.match(r"from components\.cognitive_computing\.(ccbench_\w+) ", ln).group(1) for ln in bench} == set(BENCH_KEYS)
    for key in BENCH_KEYS:
        assert text.count(f'"{key}": _') == 2, key                                  # once in each table
    for arc in range(1, 17):
        mine = [ln for ln in imports if f"cc{arc}_" in ln]
        assert len(mine) == 1 and set(re.findall(rf"cc{arc}_\w+", mine[0])) == set(ALL_ARC_KEYS[arc]), arc
    assert len([ln for ln in imports if "aster_" in ln]) == 1
    tree = ast.parse(text)
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            target = node.targets[0] if isinstance(node, ast.Assign) else node.target
            if isinstance(target, ast.Name) and target.id in ("_REGISTRY", "_COMPLETION_CHECKS") and isinstance(node.value, ast.Dict):
                keys = [k.value for k in node.value.keys if isinstance(k, ast.Constant)]
                assert not {k for k in keys if keys.count(k) > 1}, target.id
    for arc in range(0, 9):
        assert text.count(f"# --- Cognitive Computing: Arc {arc} ---") == 2, arc


def test_the_registry_keeps_crlf_endings_and_the_edit_is_additions_only():
    raw = REGISTRY.read_bytes()
    assert raw.count(b"\n") == raw.count(b"\r\n") and raw.count(b"\r\n") > 1000
    out = subprocess.run(["git", "diff", "--numstat", "--", "components/visualization_registry.py"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    if out:                                                                                        # only while the edit is still an uncommitted diff
        assert out[1] == "0" and int(out[0]) >= 44, out


def test_only_the_four_arc_blocks_were_appended_after_arc4_in_both_tables():
    text = _cc_registry_text()
    for arc in range(5, 9):
        for tbl_attr in ("render", "is_complete"):
            for lab in CC_KEYS[arc]:
                assert f'    "{lab}": {lab}.{tbl_attr},\r\n' in text, (lab, tbl_attr)
    first_cc4 = text.index('"cc4_handover_lab": cc4_handover_lab.render,')
    assert text.index('"cc5_error_lab": cc5_error_lab.render,') > first_cc4 and text.index("# --- Compiler Construction: Arc 0 ---") > text.index('"cc8_stress_lab": cc8_stress_lab.render,')


# --- collisions ------------------------------------------------------------------------------------------------------------------------------------------------
def test_artifact_keys_are_unique_per_arc_and_each_arcs_journal_uses_its_own():
    assert len(set(ARTIFACT_KEYS)) == 9
    from components.cognitive_computing import cc5_journal, cc6_journal, cc7_journal, cc8_journal
    assert [m.ARTIFACT_KEY for m in (cc5_journal, cc6_journal, cc7_journal, cc8_journal)] == list(ARTIFACT_KEYS[5:])
    assert [m.ARC for m in (cc5_journal, cc6_journal, cc7_journal, cc8_journal)] == ["CC5", "CC6", "CC7", "CC8"]
    assert len({m.STAGE_FINAL for m in (cc5_journal, cc6_journal, cc7_journal, cc8_journal)}) == 4


def test_session_key_prefixes_are_arc_private_and_component_ids_do_not_collide_with_other_courses():
    from components.cognitive_computing import cc5_state, cc6_state, cc7_state, cc8_state
    keysets = []
    for mod, pre in ((cc5_state, "cc5_"), (cc6_state, "cc6_"), (cc7_state, "cc7_"), (cc8_state, "cc8_")):
        ks = {getattr(mod.names, n) for n in ("_STORE", "_HYDRATED", "_SNAPSHOT", "_DURABLE", "_ATTEMPTS", "_INSTANCE_GATE", "_PASSED", "_OBS", "_DONE", "_PENDING")}
        assert all(k.lstrip("_").startswith(pre) for k in ks)
        keysets.append(ks)
    assert len(set().union(*keysets)) == 40
    others = [k for k in reg._REGISTRY if k not in ALL_CC_KEYS]
    assert not (set(others) & ALL_CC_KEYS) and len(reg._REGISTRY) == len(set(reg._REGISTRY))
    assert not any(str(e.get("component_id", "")).startswith(("cc5_", "cc6_", "cc7_", "cc8_")) for e in reg.SANDBOX_CATALOG)


def test_the_concepts_module_and_loader_were_not_touched():
    import hashlib
    assert hashlib.sha256((ROOT / "courses" / "cognitive_computing" / "concepts.py").read_bytes()).hexdigest() == "9be56075edf9063398f1fe1f493aa1b5231f6a4c3dfdbbab27364c2cd6ac2ffa"
    assert not (ROOT / "courses" / "cognitive_computing" / "concepts").exists()


# --- the established regression courses are unchanged in size -------------------------------------------------------------------------------------------------------------
def test_other_courses_are_discovered_with_their_established_sizes_and_never_list_cognitive_computing_ids():
    sizes = {c.id: len(c.mission_order) for c in discover_courses()}
    assert sizes == {"cognitive_computing": 136, "compiler_construction": 117, "computer_architecture": 99, "computer_networks": 27, "machine_learning": 90, "theory_of_computation": 112, "quantum_computing": 32}
    for c in discover_courses():
        if c.id != "cognitive_computing":
            assert not any(re.match(r"CC\d+-M\d", i) for i in c.mission_order), c.id


# --- course isolation: A -> B -> A -> B ------------------------------------------------------------------------------------------------------------------------------
KINDS = ("markdown", "caption", "warning", "info", "success", "error", "subheader", "text", "latex")


def _page(at: AppTest) -> str:
    return "\n".join(str(e.value) for kind in KINDS for e in getattr(at, kind))


def _switch_app():
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course as lc
    from core.mission_engine import render_mission
    from core.mission_loader import load_mission as lm
    course = lc(st.session_state["_course"])
    set_active_course(course)
    render_mission(lm(course.id, st.session_state["_mission"]), course)


def test_switching_between_cognitive_computing_arcs_and_the_other_courses_never_mixes_content():
    from components.cognitive_computing import cc5_scenarios, cc6_scenarios, cc7_scenarios, cc8_scenarios
    markers = {"CC5-M1": cc5_scenarios.UNIVERSAL_NOTE[:60], "CC6-M1": cc6_scenarios.UNIVERSAL_NOTE[:60], "CC7-M1": cc7_scenarios.UNIVERSAL_NOTE[:60], "CC8-M1": cc8_scenarios.UNIVERSAL_NOTE[:60]}
    first = {c.id: c.mission_order[0] for c in discover_courses()}
    sequence = [("cognitive_computing", "CC5-M1"), ("computer_networks", first["computer_networks"]), ("cognitive_computing", "CC6-M1"), ("machine_learning", first["machine_learning"]),
                ("cognitive_computing", "CC7-M1"), ("computer_architecture", first["computer_architecture"]), ("cognitive_computing", "CC8-M1"), ("theory_of_computation", first["theory_of_computation"]),
                ("cognitive_computing", "CC5-M1"), ("compiler_construction", first["compiler_construction"]), ("cognitive_computing", "CC7-M1"), ("computer_networks", first["computer_networks"])]
    at = AppTest.from_function(_switch_app, default_timeout=120)
    for cid, mid in sequence:
        at.session_state["_course"], at.session_state["_mission"] = cid, mid
        at.run()
        assert not at.exception, (cid, mid, [e.message for e in at.exception])
        page = _page(at)
        for m_id, snippet in markers.items():
            assert (snippet in page) == (cid == "cognitive_computing" and m_id == mid), (cid, mid, m_id)
        if cid != "cognitive_computing":
            assert "Aster" not in page and "leaky integrate" not in page and "Legendre" not in page, (cid, mid)
    states = at.session_state["mission_states"]
    assert {"CC5-M1", "CC7-M1"} <= set(states) and first["computer_networks"] in states and first["machine_learning"] in states     # every course keeps its own mission state, keyed by its own IDs


def test_confirming_an_import_gives_the_browser_storage_write_time_to_flush_before_the_rerun():
    """Real-browser finding (Arc 8 import): st.rerun() straight after the localStorage write dropped the write, so a confirmed import looked applied but reverted on reload."""
    from components.cognitive_computing import cclab_ui
    src = (PKG / "cclab_ui.py").read_text(encoding="utf-8")
    i = src.index("state.confirm_import()")
    assert cclab_ui.SAVE_FLUSH_SECONDS >= 0.5 and src.index("time.sleep(SAVE_FLUSH_SECONDS)", i) < src.index("st.rerun()", i)
