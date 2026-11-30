"""Arc 5 integration tests (durable content-level wiring checks): mission YAML structure and order, registry / completion-checker resolution, every YAML view resolving to a renderer view,
every gate used by exactly one view, course isolation and the additive shared-registry edit. They read the committed course and registry CONTENT, so they keep passing after the working tree is
committed (they do not depend on a git diff)."""

from __future__ import annotations

import ast
import inspect
import pathlib
import re

import pytest
import yaml

from components import visualization_registry as reg
from components.cognitive_computing import cc5_gates as G
from components.cognitive_computing import cc5_error_lab, cc5_chain_lab, cc5_trail_lab, cc5_repair_lab
from core.course_loader import discover_courses, load_course
from core.learning_path import get_learning_path
from core.mission_loader import load_mission

ROOT = pathlib.Path(__file__).resolve().parents[2]
PKG = ROOT / "components" / "cognitive_computing"
EARLIER = [f"CC{a}-M{i}" for a in range(5) for i in range(1, 9)]
ARC_IDS = [f"CC5-M{i}" for i in range(1, 9)]
TITLES = ['Error Radar', 'The Slope of a Mistake', 'Chain of Responsibility', 'One Careful Step', 'Send the Signal Backward', 'The Training-Room Detective', 'Three Bad Teachers', 'The Repair Docket']
TYPES = ['story', 'investigation', 'lab', 'lab', 'lab', 'investigation', 'investigation', 'capstone']
COMPONENTS = {"cc5_error_lab": cc5_error_lab, "cc5_chain_lab": cc5_chain_lab, "cc5_trail_lab": cc5_trail_lab, "cc5_repair_lab": cc5_repair_lab}
OTHER = ("machine_learning", "computer_networks", "computer_architecture", "theory_of_computation", "compiler_construction")


@pytest.fixture(scope="module")
def course():
    return load_course("cognitive_computing")


def _raw(mid: str) -> dict:
    return yaml.safe_load((ROOT / "courses" / "cognitive_computing" / "missions" / f"{mid}.yaml").read_text(encoding="utf-8"))


# --- mission structure ------------------------------------------------------------------------------------------------------------------------------------------
def test_course_order_appends_arc5_after_the_earlier_arcs(course):
    assert course.mission_order[:40] == EARLIER and course.mission_order[40:48] == ARC_IDS
    assert [a.id for a in get_learning_path(course)][:48] == EARLIER + ARC_IDS
    assert len(set(course.mission_order)) == len(course.mission_order)


def _original(stages):
    """The stages Arc 5 shipped with: lab-bench stages added later carry `added_in` and are checked by test_lab_bench_additions_are_declared_and_isolated."""
    return [s for s in stages if not s.get("added_in")]


ADDED = {"CC5-M6": ["CC5-M6-B1"], "CC5-M7": ["CC5-M7-B1", "CC5-M7-B2", "CC5-M7-B3"]}                                              # lab-bench stages inserted after the arc shipped (design id per mission, in order)


def test_lab_bench_additions_are_declared_and_isolated():
    for mid in ARC_IDS:
        ms = load_mission("cognitive_computing", mid)
        added = [s for s in ms.stages if s.get("added_in")]
        assert [s["design_id"] for s in added] == ADDED.get(mid, []), mid
        for s in added:
            assert s["added_in"] == "lab-bench" and s["type"] == "visualization" and s["component"].startswith("ccbench_") and s.get("require_completion") is True and s["config"].get("intro")
            assert ms.stages.index(s) < len(ms.stages) - 1 and ms.stages[-1]["type"] == "completion"        # always before the completion screen
        assert not any(s.get("component", "").startswith("ccbench_") for s in _original(ms.stages))


def test_titles_types_and_stage_counts():
    designed_total = yaml_total = 0
    for n, mid in enumerate(ARC_IDS):
        ms = load_mission("cognitive_computing", mid)
        assert ms.title == TITLES[n]
        original = _original(ms.stages)
        designed = [s for s in original if s["type"] != "completion"]
        assert len(designed) == 8 and ms.stages[-1]["type"] == "completion" and len(original) == 9
        designed_total += len(designed)
        yaml_total += len(original)
    assert designed_total == 64 and yaml_total == 72


def test_design_ids_are_complete_ordered_and_unique():
    seen = set()
    for mid in ARC_IDS:
        ids = [s["design_id"] for s in _original(load_mission("cognitive_computing", mid).stages) if s["type"] != "completion"]
        assert ids == [f"{mid}-S{k}" for k in range(1, 9)], mid
        assert not (set(ids) & seen)
        seen |= set(ids)


def test_mission_metadata_and_types_in_the_yaml():
    for n, mid in enumerate(ARC_IDS):
        raw = _raw(mid)
        assert raw["type"] == TYPES[n] and raw["id"] == mid and raw["experience_index_in_arc"] == n + 1 and raw["experience_count_in_arc"] == 8
        assert raw["arc"].startswith("Arc 5 —") and raw["objectives"] and raw["short_description"] and raw["estimated_time"] > 0 and raw["experience_number"] == f"5.{n + 1}"


def test_every_stage_requires_validated_completion_and_has_an_intro():
    for mid in ARC_IDS:
        for s in _original(load_mission("cognitive_computing", mid).stages):
            if s["type"] == "visualization":
                assert s["component"] in COMPONENTS and s.get("require_completion") is True and s["config"].get("intro"), (mid, s["title"])
            else:
                assert s["type"] == "completion"


def test_every_stage_resolves_to_a_registered_component_and_a_renderer_view():
    seen = set()
    for mid in ARC_IDS:
        for s in _original(load_mission("cognitive_computing", mid).stages):
            if s["type"] != "visualization":
                continue
            comp, cfg = s["component"], s["config"]
            assert reg.is_registered(comp), comp
            mod = COMPONENTS[comp]
            assert cfg["mode"] in mod.MODES and (cfg["mode"], cfg["view"]) in mod._VIEWS, (mid, cfg)
            seen.add((comp, cfg["mode"], cfg["view"]))
    assert len(seen) == 64                                                     # 64 designed stages, every one interactive; no view is used twice
    for comp, mod in COMPONENTS.items():
        assert {(comp, m, v) for (m, v) in mod._VIEWS} == {x for x in seen if x[0] == comp}, comp      # no renderer view is unused


def test_modes_documented_in_each_renderer_match_the_view_tables():
    for comp, mod in COMPONENTS.items():
        assert set(mod.MODES) == {m for (m, _v) in mod._VIEWS}, comp


def test_every_gate_is_used_by_exactly_one_view_and_the_stage_map_agrees_with_the_yaml():
    src = "".join((PKG / f"{c}.py").read_text(encoding="utf-8") for c in COMPONENTS)
    counts = {gid: len(re.findall(rf'_gate\(\s*["\']{gid}["\']', src)) for gid in G.GATES}
    assert all(c == 1 for c in counts.values()), {g: c for g, c in counts.items() if c != 1}
    assert len(G.GATES) == 63 and {g.mission for g in G.GATES.values()} == set(ARC_IDS)
    for mid in ARC_IDS:
        rows = [r for r in G.STAGES if r[0].startswith(mid + "-")]
        stages = [s for s in _original(load_mission("cognitive_computing", mid).stages) if s["type"] == "visualization"]
        assert [(s["design_id"], s["component"], s["config"]["mode"], s["config"]["view"]) for s in stages] == [(r[0], r[1], r[2], r[3]) for r in rows]


def test_mission_yaml_references_no_gate_ids_or_answers():
    for mid in ARC_IDS:
        text = (ROOT / "courses" / "cognitive_computing" / "missions" / f"{mid}.yaml").read_text(encoding="utf-8")
        assert not re.search(r"\bm\d_[a-z0-9_]+\b", text), mid                    # YAML names a view; gates and answer keys live only in cc5_gates


# --- registry ---------------------------------------------------------------------------------------------------------------------------------------------------
def test_registry_ids_are_unique_and_the_registry_carries_exactly_this_arcs_entries():
    text = (ROOT / "components" / "visualization_registry.py").read_bytes().decode("utf-8")
    for cid in COMPONENTS:
        assert text.count(f'"{cid}": {cid}.render,') == 1 and text.count(f'"{cid}": {cid}.is_complete,') == 1, cid
    imports = [ln for ln in text.splitlines() if ln.startswith("from components.cognitive_computing import")]
    mine = [ln for ln in imports if "cc5_" in ln]
    assert len(mine) == 1 and re.fullmatch(r"from components\.cognitive_computing import (cc5_\w+(, )?)+", mine[0]) and set(re.findall(r"cc5_\w+", mine[0])) == set(COMPONENTS)
    tree = ast.parse(text)
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            target = node.targets[0] if isinstance(node, ast.Assign) else node.target
            if isinstance(target, ast.Name) and target.id in ("_REGISTRY", "_COMPLETION_CHECKS") and isinstance(node.value, ast.Dict):
                keys = [k.value for k in node.value.keys if isinstance(k, ast.Constant)]
                assert not {k for k in keys if keys.count(k) > 1}, target.id
    assert text.count("# --- Cognitive Computing: Arc 5 ---") == 2             # one comment header in _REGISTRY and one in _COMPLETION_CHECKS


def test_component_signature_contract():
    for comp, mod in COMPONENTS.items():
        assert list(inspect.signature(mod.render).parameters) == ["config"] and list(inspect.signature(mod.is_complete).parameters) == ["instance_id"], comp
        assert reg.is_registered(comp) and reg._REGISTRY[comp] is mod.render and reg._COMPLETION_CHECKS[comp] is mod.is_complete


def test_no_sandbox_entry_was_added_by_arc5():
    entries = [e for e in reg.SANDBOX_CATALOG if e["course_id"] == "cognitive_computing"]
    assert [e["id"] for e in entries] == ["cc1_feedforward_playground"]
    assert not any(str(e.get("component_id", "")).startswith("cc5_") for e in reg.SANDBOX_CATALOG)


# --- course isolation and safety ----------------------------------------------------------------------------------------------------------------------------------
def test_six_courses_still_discovered_with_unchanged_isolation():
    ids = [c.id for c in discover_courses()]
    assert len(ids) == 7 and "cognitive_computing" in ids and "quantum_computing" in ids and len(set(ids)) == 7
    for c in discover_courses():
        if c.id != "cognitive_computing":
            assert not any(i.startswith("CC5-") for i in c.mission_order), c.id


def test_arc5_modules_do_not_import_other_courses_or_dynamic_code():
    for f in PKG.glob("cc5_*.py"):
        text = f.read_text(encoding="utf-8")
        for other in OTHER:
            assert f"components.{other}" not in text and f"courses.{other}" not in text, (f.name, other)
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else ""
                assert name not in ("eval", "exec", "compile", "__import__", "system", "popen", "Popen", "check_output"), (f.name, name)
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                mods = {a.name for a in node.names} | ({node.module} if isinstance(node, ast.ImportFrom) and node.module else set())
                assert not {"subprocess", "pickle", "marshal", "os"} & mods, (f.name, mods)


def test_arc5_files_use_only_cc5_names_for_state_and_artifacts():
    src = (PKG / "cc5_state.py").read_text(encoding="utf-8") + (PKG / "cc5_journal.py").read_text(encoding="utf-8")
    assert "cc5_error_trail_labbook" in src and not any(k in src for k in ('cc6_sequence_memory_labbook', 'cc7_spike_signal_labbook', 'cc8_time_window_labbook', 'aster_cognitive_system', 'cc1_feedforward_model_card', 'cc2_associative_memory_journal', 'cc3_temporal_context_notebook', 'cc4_cascade_growth_journal'))
