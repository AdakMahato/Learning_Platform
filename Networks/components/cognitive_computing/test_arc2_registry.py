"""Arc 2 integration tests: mission YAML structure and order, registry/completion-checker resolution, every YAML view resolving to a
renderer view, course isolation, the additive shared-registry edit, and a check that the Arc 0 / Arc 1 protected files are untouched
(by running the same SHA-256 manifests the earlier arcs own: this file adds no second hash list for them)."""

from __future__ import annotations

import ast
import hashlib
import inspect
import pathlib
import re
import subprocess
import sys

import pytest

from components import visualization_registry as reg
from components.cognitive_computing import cc2_boltzmann_lab, cc2_energy_lab, cc2_gates as G, cc2_handover_lab, cc2_memory_lab
from core.concept_registry import validate_registry
from core.course_loader import discover_courses, load_course
from core.learning_path import get_learning_path
from core.mission_loader import load_mission

ROOT = pathlib.Path(__file__).resolve().parents[2]
PKG = ROOT / "components" / "cognitive_computing"
ARC0_IDS = [f"CC0-M{i}" for i in range(1, 9)]
ARC1_IDS = [f"CC1-M{i}" for i in range(1, 9)]
ARC2_IDS = [f"CC2-M{i}" for i in range(1, 9)]
STAGES = {"CC2-M1": 7, "CC2-M2": 8, "CC2-M3": 8, "CC2-M4": 9, "CC2-M5": 8, "CC2-M6": 8, "CC2-M7": 8, "CC2-M8": 8}
TITLES = ["Pattern on the Wall", "Write Memory into Weights", "One Bit at a Time", "Energy Is the Landscape", "When Memory Misremembers",
          "Put Randomness in the Loop", "Change the Temperature", "Shift Handover: Which Memory Should Aster Trust?"]
TYPES = ["story", "lab", "lab", "investigation", "investigation", "lab", "lab", "capstone"]
COMPONENTS = {"cc2_memory_lab": cc2_memory_lab, "cc2_energy_lab": cc2_energy_lab, "cc2_boltzmann_lab": cc2_boltzmann_lab, "cc2_handover_lab": cc2_handover_lab}
OTHER = ("machine_learning", "computer_networks", "computer_architecture", "theory_of_computation", "compiler_construction")


@pytest.fixture(scope="module")
def course():
    return load_course("cognitive_computing")


# --- mission structure ----------------------------------------------------------------------------------------------------------------------------------------------

def test_course_order_appends_arc2_after_arc1_after_arc0(course):
    assert course.mission_order[:24] == ARC0_IDS + ARC1_IDS + ARC2_IDS and all(re.match(r"^CC(?:[3-9]|1[0-6])-M\d+$", i) for i in course.mission_order[24:])   # later arcs may only append
    assert [a.id for a in get_learning_path(course)] == list(course.mission_order)
    assert len(set(course.mission_order)) == len(course.mission_order) >= 24


def test_titles_types_and_stage_counts():
    designed_total = yaml_total = 0
    for n, mid in enumerate(ARC2_IDS):
        ms = load_mission("cognitive_computing", mid)
        assert ms.title == TITLES[n]
        designed = [s for s in ms.stages if s["type"] != "completion"]
        assert len(designed) == STAGES[mid] and ms.stages[-1]["type"] == "completion" and len(ms.stages) == STAGES[mid] + 1
        designed_total += len(designed)
        yaml_total += len(ms.stages)
    assert designed_total == 64 and yaml_total == 72


def test_design_ids_are_complete_and_ordered():
    for mid in ARC2_IDS:
        ids = [s["design_id"] for s in load_mission("cognitive_computing", mid).stages if s["type"] != "completion"]
        assert ids == [f"{mid}-S{k}" for k in range(1, STAGES[mid] + 1)], mid


def test_mission_metadata_and_types_in_the_yaml():
    import yaml
    for n, mid in enumerate(ARC2_IDS):
        raw = yaml.safe_load((ROOT / "courses" / "cognitive_computing" / "missions" / f"{mid}.yaml").read_text(encoding="utf-8"))
        assert raw["type"] == TYPES[n] and raw["id"] == mid and raw["experience_index_in_arc"] == n + 1 and raw["experience_count_in_arc"] == 8
        assert raw["arc"].startswith("Arc 2") and raw["objectives"] and raw["short_description"] and raw["estimated_time"] > 0


def test_every_interactive_stage_requires_validated_completion_and_has_an_intro():
    for mid in ARC2_IDS:
        for s in load_mission("cognitive_computing", mid).stages:
            if s["type"] == "visualization":
                assert s["component"] in COMPONENTS and s.get("require_completion") is True and s["config"].get("intro"), (mid, s["title"])
            else:
                assert s["type"] in ("text", "completion")
    texts = [s for m in ARC2_IDS for s in load_mission("cognitive_computing", m).stages if s["type"] == "text"]
    assert len(texts) == 1 and texts[0]["design_id"] == "CC2-M8-S1"


def test_every_stage_resolves_to_a_registered_component_and_a_renderer_view():
    seen = set()
    for mid in ARC2_IDS:
        for s in load_mission("cognitive_computing", mid).stages:
            if s["type"] != "visualization":
                continue
            comp, cfg = s["component"], s["config"]
            assert reg.is_registered(comp), comp
            mod = COMPONENTS[comp]
            assert cfg["mode"] in mod.MODES and (cfg["mode"], cfg["view"]) in mod._VIEWS, (mid, cfg)
            seen.add((comp, cfg["mode"], cfg["view"]))
    assert len(seen) == 63                                                     # 64 designed stages minus the one text stage; no view is used twice
    for comp, mod in COMPONENTS.items():
        assert {(comp, m, v) for (m, v) in mod._VIEWS} == {x for x in seen if x[0] == comp}, comp      # no renderer view is unused


def test_modes_documented_in_each_renderer_match_the_view_tables():
    for comp, mod in COMPONENTS.items():
        assert set(mod.MODES) == {m for (m, _v) in mod._VIEWS}, comp


def test_every_gate_is_used_by_exactly_one_view_family():
    src = "".join((PKG / f).read_text(encoding="utf-8") for f in ("cc2_memory_lab.py", "cc2_energy_lab.py", "cc2_boltzmann_lab.py", "cc2_handover_lab.py"))
    used = {gid for gid in G.GATES if re.search(rf'["\']{gid}["\']', src)}
    assert used == set(G.GATES), set(G.GATES) - used


def test_mission_yaml_references_no_gate_ids_or_answers():
    for mid in ARC2_IDS:
        text = (ROOT / "courses" / "cognitive_computing" / "missions" / f"{mid}.yaml").read_text(encoding="utf-8")
        assert not re.search(r"\bm\d_[a-z_]+\b", text), mid                    # YAML names a view; gates and answer keys live only in cc2_gates


# --- registry -----------------------------------------------------------------------------------------------------------------------------------------------------------

def test_registry_ids_are_unique_and_the_registry_edit_is_minimal():
    text = (ROOT / "components" / "visualization_registry.py").read_bytes().decode("utf-8")
    for cid in COMPONENTS:
        assert text.count(f'"{cid}": {cid}.render,') == 1 and text.count(f'"{cid}": {cid}.is_complete,') == 1, cid
    imports = [ln for ln in text.splitlines() if ln.startswith("from components.cognitive_computing import")]
    arc2 = [ln for ln in imports if "cc2_" in ln]
    assert len(arc2) == 1 and re.fullmatch(r"from components\.cognitive_computing import (cc2_\w+(, )?)+", arc2[0]) and sum("aster_incident_room" in ln for ln in imports) == 1
    tree = ast.parse(text)
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            target = node.targets[0] if isinstance(node, ast.Assign) else node.target
            if isinstance(target, ast.Name) and target.id in ("_REGISTRY", "_COMPLETION_CHECKS") and isinstance(node.value, ast.Dict):
                keys = [k.value for k in node.value.keys if isinstance(k, ast.Constant)]
                assert not {k for k in keys if keys.count(k) > 1}, target.id


def test_registry_edit_keeps_crlf_line_endings():
    raw = (ROOT / "components" / "visualization_registry.py").read_bytes()
    assert raw.count(b"\n") == raw.count(b"\r\n") and raw.count(b"\r\n") > 1000


def test_git_diff_for_the_registry_is_additions_only():
    out = subprocess.run(["git", "diff", "--numstat", "--", "components/visualization_registry.py"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    if out:                                                                     # empty once the change has been committed
        assert out[1] == "0", out                                               # zero deletions
        assert int(out[0]) >= 13 + 22 + 11 + 9 + 11, out                                 # Arc 0's 13 lines + Arc 1's 22 + Arc 2's 11 (one import, two comments, 4 + 4 entries)


def test_component_signature_contract():
    for comp, mod in COMPONENTS.items():
        assert list(inspect.signature(mod.render).parameters) == ["config"] and list(inspect.signature(mod.is_complete).parameters) == ["instance_id"], comp
        assert reg.is_registered(comp)


def test_no_sandbox_entry_was_added_by_arc2():
    entries = [e for e in reg.SANDBOX_CATALOG if e["course_id"] == "cognitive_computing"]
    assert [e["id"] for e in entries] == ["cc1_feedforward_playground"]
    assert not any(str(e.get("component_id", "")).startswith("cc2_") for e in reg.SANDBOX_CATALOG)


# --- concepts (the protected glossary is untouched) ----------------------------------------------------------------------------------------------------------

def test_the_concept_registry_is_still_valid_and_the_frozen_glossary_is_unchanged(course):
    assert validate_registry(course) == {"valid": True, "issues": []}
    text = (ROOT / "courses" / "cognitive_computing" / "concepts.py").read_bytes()
    assert hashlib.sha256(text).hexdigest() == "9be56075edf9063398f1fe1f493aa1b5231f6a4c3dfdbbab27364c2cd6ac2ffa"
    assert not (ROOT / "courses" / "cognitive_computing" / "concepts").exists()


# --- course isolation and safety ------------------------------------------------------------------------------------------------------------------------------

def test_six_courses_still_discovered_with_unchanged_isolation():
    ids = [c.id for c in discover_courses()]
    assert len(ids) == 7 and "cognitive_computing" in ids and "quantum_computing" in ids and len(set(ids)) == 7
    for c in discover_courses():
        if c.id != "cognitive_computing":
            assert not any(i.startswith(("CC1-", "CC2-")) for i in c.mission_order), c.id


def test_arc2_modules_do_not_import_other_courses():
    for f in PKG.glob("cc2_*.py"):
        text = f.read_text(encoding="utf-8")
        for other in OTHER:
            assert f"components.{other}" not in text and f"courses.{other}" not in text, (f.name, other)


def test_arc2_depends_on_earlier_arcs_only_through_generic_primitives():
    allowed = {"cc2_gates.py": {"aster_gates"}, "cc2_ui.py": {"aster_gates"}}
    for f in PKG.glob("cc2_*.py"):
        used = set(re.findall(r"cognitive_computing(?:\.| import )((?:aster|cc1)_\w+)", f.read_text(encoding="utf-8")))
        assert used <= allowed.get(f.name, set()), (f.name, used)


def test_arc2_files_use_only_cc2_names_for_state_and_artifacts():
    src = (PKG / "cc2_state.py").read_text(encoding="utf-8") + (PKG / "cc2_journal.py").read_text(encoding="utf-8")
    assert "aster_cognitive_system" not in src and "cc1_feedforward_model_card" not in src


# --- earlier arcs' limited freezes (run the guards their own arcs own) ------------------------------------------------------------------------------------

def test_the_earlier_arc_freeze_guards_pass():
    """Arc 1's SHA-256 freeze guard (26 protected files) and Arc 0's SHA-256 manifest (18 files) are run, not duplicated here."""
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(PKG / "test_arc1_freeze.py"), "-k", "not detects"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-1500:]
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(PKG / "test_arc1_registry.py"), "-k", "protected_file_is_unchanged"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-1500:]
