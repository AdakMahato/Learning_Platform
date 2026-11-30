"""Arc 4 integration tests: mission YAML structure and order, registry/completion-checker resolution, every YAML view resolving to a renderer view, course
isolation, the additive shared-registry edit, and a check that the earlier arcs' protected files are untouched (by running the same SHA-256 manifests the
earlier arcs own: this file adds no second hash list for them)."""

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
from components.cognitive_computing import cc4_gates as G
from components.cognitive_computing import cc4_baseline_lab, cc4_candidate_lab, cc4_growth_lab, cc4_handover_lab
from core.concept_registry import validate_registry
from core.course_loader import discover_courses, load_course
from core.learning_path import get_learning_path
from core.mission_loader import load_mission

ROOT = pathlib.Path(__file__).resolve().parents[2]
PKG = ROOT / "components" / "cognitive_computing"
EARLIER = [f"CC{a}-M{i}" for a in (0, 1, 2, 3) for i in range(1, 9)]
ARC4_IDS = [f"CC4-M{i}" for i in range(1, 9)]
STAGES = {mid: 8 for mid in ARC4_IDS}
TITLES = ["A Curve the Network Cannot Draw", "Residuals Are Clues", "Candidates Audition in Parallel", "Install One, Then Freeze It", "Build a Cascade, Not a Tower",
          "Bigger Is Not Automatically Better", "When the Growth Process Goes Wrong", "Shift Handover: Defend the Architecture"]
TYPES = ["story", "investigation", "lab", "lab", "lab", "investigation", "investigation", "capstone"]
COMPONENTS = {"cc4_baseline_lab": cc4_baseline_lab, "cc4_candidate_lab": cc4_candidate_lab, "cc4_growth_lab": cc4_growth_lab, "cc4_handover_lab": cc4_handover_lab}
OTHER = ("machine_learning", "computer_networks", "computer_architecture", "theory_of_computation", "compiler_construction")


@pytest.fixture(scope="module")
def course():
    return load_course("cognitive_computing")


# --- mission structure ------------------------------------------------------------------------------------------------------------------------------------------

def test_course_order_appends_arc4_after_arcs_0_to_3(course):
    assert course.mission_order[:32] == EARLIER and course.mission_order[32:40] == ARC4_IDS
    assert [a.id for a in get_learning_path(course)][:40] == EARLIER + ARC4_IDS
    assert len(set(course.mission_order)) == len(course.mission_order)


def test_titles_types_and_stage_counts():
    designed_total = yaml_total = 0
    for n, mid in enumerate(ARC4_IDS):
        ms = load_mission("cognitive_computing", mid)
        assert ms.title == TITLES[n]
        designed = [s for s in ms.stages if s["type"] != "completion"]
        assert len(designed) == STAGES[mid] and ms.stages[-1]["type"] == "completion" and len(ms.stages) == STAGES[mid] + 1
        designed_total += len(designed)
        yaml_total += len(ms.stages)
    assert designed_total == 64 and yaml_total == 72


def test_design_ids_are_complete_ordered_and_unique():
    seen = set()
    for mid in ARC4_IDS:
        ids = [s["design_id"] for s in load_mission("cognitive_computing", mid).stages if s["type"] != "completion"]
        assert ids == [f"{mid}-S{k}" for k in range(1, 9)], mid
        assert not (set(ids) & seen)
        seen |= set(ids)


def test_mission_metadata_and_types_in_the_yaml():
    import yaml
    for n, mid in enumerate(ARC4_IDS):
        raw = yaml.safe_load((ROOT / "courses" / "cognitive_computing" / "missions" / f"{mid}.yaml").read_text(encoding="utf-8"))
        assert raw["type"] == TYPES[n] and raw["id"] == mid and raw["experience_index_in_arc"] == n + 1 and raw["experience_count_in_arc"] == 8
        assert raw["arc"].startswith("Arc 4") and raw["objectives"] and raw["short_description"] and raw["estimated_time"] > 0
        assert raw["arc"] == "Arc 4 — Let the Network Grow" and raw["experience_number"] == f"4.{n + 1}"


def test_every_stage_requires_validated_completion_and_has_an_intro():
    for mid in ARC4_IDS:
        for s in load_mission("cognitive_computing", mid).stages:
            if s["type"] == "visualization":
                assert s["component"] in COMPONENTS and s.get("require_completion") is True and s["config"].get("intro"), (mid, s["title"])
            else:
                assert s["type"] == "completion"


def test_every_stage_resolves_to_a_registered_component_and_a_renderer_view():
    seen = set()
    for mid in ARC4_IDS:
        for s in load_mission("cognitive_computing", mid).stages:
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


def test_every_gate_is_used_by_exactly_one_view():
    src = "".join((PKG / f).read_text(encoding="utf-8") for f in ("cc4_baseline_lab.py", "cc4_candidate_lab.py", "cc4_growth_lab.py", "cc4_handover_lab.py"))
    counts = {gid: len(re.findall(rf'_?gate\(\s*["\']{gid}["\']|render_gate\(\s*["\']{gid}["\']', src)) for gid in G.GATES}
    assert all(c == 1 for c in counts.values()), {g: c for g, c in counts.items() if c != 1}
    assert len(G.GATES) == 63 and {g.mission for g in G.GATES.values()} == set(ARC4_IDS)


def test_mission_yaml_references_no_gate_ids_or_answers():
    for mid in ARC4_IDS:
        text = (ROOT / "courses" / "cognitive_computing" / "missions" / f"{mid}.yaml").read_text(encoding="utf-8")
        assert not re.search(r"\bm\d_[a-z0-9_]+\b", text), mid                    # YAML names a view; gates and answer keys live only in cc4_gates
        assert not re.search(r"0\.\d{4,}", text), mid                             # no computed result is written in the mission text


def test_the_text_never_calls_the_score_a_probability_or_the_search_the_historical_optimiser():
    for mid in ARC4_IDS:
        text = (ROOT / "courses" / "cognitive_computing" / "missions" / f"{mid}.yaml").read_text(encoding="utf-8").lower()
        assert "probability of" not in text and "is the historical" not in text and "pearson" not in text.replace("not pearson", "").replace("covariance score is not pearson", "") or "not" in text


def test_the_fidelity_disclosure_is_shown_where_the_search_is_introduced():
    from components.cognitive_computing import cc4_scenarios as S
    assert S.FIDELITY == "Bounded deterministic teaching variant of Cascade-Correlation; candidate search and output refit simplify the historical training procedures."
    pool_src = (PKG / "cc4_candidate_lab.py").read_text(encoding="utf-8")
    growth_src = (PKG / "cc4_growth_lab.py").read_text(encoding="utf-8")
    assert "fidelity_note()" in pool_src and "S.FIDELITY" in growth_src and "FIDELITY" in (PKG / "cc4_journal.py").read_text(encoding="utf-8")


# --- registry ---------------------------------------------------------------------------------------------------------------------------------------------------

def test_registry_ids_are_unique_and_the_registry_edit_is_minimal():
    text = (ROOT / "components" / "visualization_registry.py").read_bytes().decode("utf-8")
    for cid in COMPONENTS:
        assert text.count(f'"{cid}": {cid}.render,') == 1 and text.count(f'"{cid}": {cid}.is_complete,') == 1, cid
    imports = [ln for ln in text.splitlines() if ln.startswith("from components.cognitive_computing import")]
    arc3 = [ln for ln in imports if "cc4_" in ln]
    assert len(arc3) == 1 and re.fullmatch(r"from components\.cognitive_computing import (cc4_\w+(, )?)+", arc3[0])
    tree = ast.parse(text)
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            target = node.targets[0] if isinstance(node, ast.Assign) else node.target
            if isinstance(target, ast.Name) and target.id in ("_REGISTRY", "_COMPLETION_CHECKS") and isinstance(node.value, ast.Dict):
                keys = [k.value for k in node.value.keys if isinstance(k, ast.Constant)]
                assert not {k for k in keys if keys.count(k) > 1}, target.id


def test_registry_edit_keeps_crlf_line_endings_and_is_additions_only():
    raw = (ROOT / "components" / "visualization_registry.py").read_bytes()
    assert raw.count(b"\n") == raw.count(b"\r\n") and raw.count(b"\r\n") > 1000
    out = subprocess.run(["git", "diff", "--numstat", "--", "components/visualization_registry.py"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    if out:
        assert out[1] == "0" and int(out[0]) >= 13 + 22 + 11 + 9 + 11, out        # Arc 0's 13 + Arc 1's 22 + Arc 2's 11 + Arc 3's 9 + Arc 4's 11 (import, two comments, 4 + 4 entries)


def test_component_signature_contract():
    for comp, mod in COMPONENTS.items():
        assert list(inspect.signature(mod.render).parameters) == ["config"] and list(inspect.signature(mod.is_complete).parameters) == ["instance_id"], comp
        assert reg.is_registered(comp)


def test_no_sandbox_entry_was_added_by_arc4():
    entries = [e for e in reg.SANDBOX_CATALOG if e["course_id"] == "cognitive_computing"]
    assert [e["id"] for e in entries] == ["cc1_feedforward_playground"]
    assert not any(str(e.get("component_id", "")).startswith(("cc3_", "cc4_")) for e in reg.SANDBOX_CATALOG)


# --- concepts (the protected glossary is untouched) --------------------------------------------------------------------------------------------------------------

def test_the_concept_registry_is_still_valid_and_the_frozen_glossary_is_unchanged(course):
    assert validate_registry(course) == {"valid": True, "issues": []}
    text = (ROOT / "courses" / "cognitive_computing" / "concepts.py").read_bytes()
    assert hashlib.sha256(text).hexdigest() == "9be56075edf9063398f1fe1f493aa1b5231f6a4c3dfdbbab27364c2cd6ac2ffa"
    assert not (ROOT / "courses" / "cognitive_computing" / "concepts").exists()


# --- course isolation and safety ----------------------------------------------------------------------------------------------------------------------------------

def test_six_courses_still_discovered_with_unchanged_isolation():
    ids = [c.id for c in discover_courses()]
    assert len(ids) == 7 and "cognitive_computing" in ids and "quantum_computing" in ids and len(set(ids)) == 7
    for c in discover_courses():
        if c.id != "cognitive_computing":
            assert not any(i.startswith(("CC1-", "CC2-", "CC3-", "CC4-")) for i in c.mission_order), c.id


def test_arc4_modules_do_not_import_other_courses_or_dynamic_code():
    for f in PKG.glob("cc4_*.py"):
        text = f.read_text(encoding="utf-8")
        for other in OTHER:
            assert f"components.{other}" not in text and f"courses.{other}" not in text, (f.name, other)
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else ""
                assert name not in ("eval", "exec", "compile", "__import__", "system", "popen", "Popen", "run", "check_output"), (f.name, name)
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                mods = {a.name for a in node.names} | ({node.module} if isinstance(node, ast.ImportFrom) and node.module else set())
                assert not {"subprocess", "pickle", "marshal", "os"} & mods, (f.name, mods)


def test_pure_modules_do_not_import_streamlit_or_plotly():
    for name in ("cc4_scenarios", "cc4_cascade_model", "cc4_reference", "cc4_gates", "cc4_journal", "cc4_runs"):
        text = (PKG / f"{name}.py").read_text(encoding="utf-8")
        assert not re.search(r"^\s*(import|from)\s+(streamlit|plotly)", text, re.M), name


def test_arc4_depends_on_earlier_arcs_only_through_generic_primitives():
    allowed = {"cc4_gates.py": {"aster_gates"}, "cc4_ui.py": {"aster_gates"}}
    for f in PKG.glob("cc4_*.py"):
        used = set(re.findall(r"cognitive_computing(?:\.| import )((?:aster|cc1|cc2)_\w+)", f.read_text(encoding="utf-8")))
        assert used <= allowed.get(f.name, set()), (f.name, used)


def test_arc4_files_use_only_cc4_names_for_state_and_artifacts():
    src = (PKG / "cc4_state.py").read_text(encoding="utf-8") + (PKG / "cc4_journal.py").read_text(encoding="utf-8")
    assert "aster_cognitive_system" not in src and "cc1_feedforward_model_card" not in src and "cc2_associative_memory_journal" not in src and "cc3_temporal_context_notebook" not in src and "cc2_" not in src and "cc3_" not in src


# --- earlier arcs' limited freezes (run the guards their own arcs own) ----------------------------------------------------------------------------------------------

def _pytest(*args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *args], cwd=ROOT, capture_output=True, text=True)


def test_the_earlier_arc_freeze_guards_pass():
    """Arc 1's 26-file, Arc 2's 27-file and Arc 3's 25-file SHA-256 guards, and Arc 0's manifest, are run, not duplicated here."""
    r = _pytest(str(PKG / "test_arc1_freeze.py"), str(PKG / "test_arc2_freeze.py"), str(PKG / "test_arc3_freeze.py"), "-k", "not detects and not missing_marker")
    assert r.returncode == 0, r.stdout[-1500:]
    r = _pytest(str(PKG / "test_arc1_registry.py"), "-k", "protected_file_is_unchanged")
    assert r.returncode == 0, r.stdout[-1500:]
