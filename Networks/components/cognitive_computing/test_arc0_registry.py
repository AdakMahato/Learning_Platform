"""Arc 0 YAML / registry / course-integration / static-safety tests.

Checks the eight mission files through the platform's real loaders, that every visualization ID and completion checker resolves, spec coverage
(all 61 designed stages), answer-key and hindsight hygiene in content files, course isolation (no cross-course imports), purity of the engine
modules, and that the shared registry edit is minimal and duplicate-free.

Run:  python -m pytest components/cognitive_computing/test_arc0_registry.py -q
"""

from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path

import pytest
import yaml

from components import visualization_registry as vr
from components.cognitive_computing import aster_gates as g
from core import course_loader as cl
from core import learning_path as lp
from core import mission_loader as ml

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / "components" / "cognitive_computing"
COURSE_DIR = ROOT / "courses" / "cognitive_computing"
MISSIONS = [f"CC0-M{i}" for i in range(1, 9)]
LATER_ARC_ID = re.compile(r"^CC(?:[1-9]|1[0-6])-M\d+$")                  # Arc 1+ missions are appended after Arc 0 and never interleaved with it
ARC1_REGISTRY_ADDITIONS = 22                                  # lines Arc 1 added to the shared registry (4+4 entries, import, category, Sandbox entry, comments)
ARC3_REGISTRY_ADDITIONS = 9                                   # lines Arc 3 added (one import, two comments, 3+3 entries); authorised scope exception, see ARC3_IMPLEMENTATION_REPORT.md
ARC4_REGISTRY_ADDITIONS = 11                                  # lines Arc 4 added (one import, two comments, 4+4 entries); authorised scope exception
ARC2_REGISTRY_ADDITIONS = 11                                  # lines Arc 2 added (one import, two comments, 4+4 entries); authorised scope exception, see ARC2_IMPLEMENTATION_REPORT.md
OTHER_COURSES = ("compiler_construction", "computer_architecture", "computer_networks", "machine_learning", "theory_of_computation")
COMPONENT_IDS = ("aster_incident_room", "aster_threshold_lab", "aster_architecture_builder", "aster_policy_lab", "aster_workbench")
PURE_MODULES = ("aster_scenarios", "aster_model", "aster_evidence", "aster_architecture", "aster_gates", "aster_blueprint", "aster_reference", "aster_figures")

# The 61 stages the approved design specification defines (letters a/b mark a designed stage split into a text stage and an interaction stage)
DESIGNED = {
    "CC0-M1": [f"M1-S{i}" for i in range(1, 7)],
    "CC0-M2": [f"M2-S{i}" for i in range(1, 9)],
    "CC0-M3": [f"M3-S{i}" for i in range(1, 9)],
    "CC0-M4": [f"M4-S{i}" for i in range(1, 9)],
    "CC0-M5": [f"M5-S{i}" for i in range(1, 9)],
    "CC0-M6": [f"M6-S{i}" for i in range(1, 9)],
    "CC0-M7": [f"M7-S{i}" for i in range(1, 8)],
    "CC0-M8": [f"M8-S{i}" for i in range(1, 9)],
}
EMBEDDED_GATES = {"m3_boundary", "m4_reveal", "m6_trace_reason", "m6_break", "m7_compare", "m8_basis", "m8_dossier", "m8_commit"}   # rendered inside a component mode


@pytest.fixture(scope="module")
def missions():
    return {m: ml.load_mission("cognitive_computing", m) for m in MISSIONS}


def raw(mid: str) -> dict:
    return yaml.safe_load((COURSE_DIR / "missions" / f"{mid}.yaml").read_text(encoding="utf-8"))


# --- course + missions through the real loaders ------------------------------------------------------------------------------------------------------

def test_course_is_discovered_normally_and_matches_its_directory():
    ids = [c.id for c in cl.discover_courses()]
    assert "cognitive_computing" in ids and ids == sorted(ids)
    c = cl.load_course("cognitive_computing")
    assert c.id == COURSE_DIR.name == "cognitive_computing" and c.title == "Cognitive Computing"
    order = list(c.mission_order)
    assert order[:8] == MISSIONS and all(LATER_ARC_ID.match(i) for i in order[8:])         # Arc 0's eight missions stay first, in order


def test_exactly_eight_arc0_missions_resolve_in_order_with_no_extras():
    path = lp.get_learning_path(cl.load_course("cognitive_computing"))
    assert [a.id for a in path][:8] == MISSIONS and all(LATER_ARC_ID.match(a.id) for a in path[8:])
    stems = sorted(f.stem for f in (COURSE_DIR / "missions").glob("*.yaml"))
    assert [t for t in stems if t.startswith("CC0-")] == sorted(MISSIONS)                              # exactly eight Arc 0 files, no stray ones
    later = [t for t in stems if not t.startswith("CC0-")]
    assert all(LATER_ARC_ID.match(t) for t in later) and sorted(a.id for a in path[8:]) == later
    assert all(a.arc.startswith("Arc 0") for a in path[:8]) and all(not a.arc.startswith("Arc 0") for a in path[8:])


def test_mission_metadata_and_types_use_the_platforms_real_vocabulary(missions):
    expected = {"CC0-M1": "story", "CC0-M2": "investigation", "CC0-M3": "lab", "CC0-M4": "puzzle", "CC0-M5": "workshop", "CC0-M6": "workshop",
                "CC0-M7": "lab", "CC0-M8": "capstone"}
    titles = ["02:17 — An Alarm Without an Explanation", "The Evidence Wall", "One Rule, One Blind Spot", "A Rule Meets Reality",
              "What Do We Mean by “Cognitive”?", "Draw Aster's Thinking Path", "The First Response Prototype", "Shift Handover: Defend the Design"]
    for mid, title in zip(MISSIONS, titles):
        m = missions[mid]
        assert m.title == title and raw(mid)["type"] == expected[mid] and raw(mid)["type"] in lp.TYPE_LABELS
        assert m.raw["experience_count_in_arc"] == 8 and m.raw["experience_number"] == f"0.{mid[-1]}"
        assert m.objectives and m.raw["short_description"]
    assert 80 <= sum(m.estimated_time for m in missions.values()) <= 105                                 # the specification's 80-105 minute core path


def test_stage_counts_and_every_designed_stage_is_present(missions):
    assert sum(len(v) for v in DESIGNED.values()) == 61
    total = 0
    for mid, m in missions.items():
        design = [s.get("design_id") for s in m.stages if s["type"] != "completion"]
        assert all(design), mid
        assert len(design) == len(set(design)), (mid, "design ids must be unique")
        base = {re.sub(r"[ab]$", "", d) for d in design}
        assert base == set(DESIGNED[mid]), (mid, base ^ set(DESIGNED[mid]))
        assert m.stages[-1]["type"] == "completion" and sum(1 for s in m.stages if s["type"] == "completion") == 1
        total += len(m.stages)
    assert total == 73                                     # 61 designed stages + 4 split text/interaction stages + 8 platform completion screens


def test_every_stage_uses_a_supported_type_with_its_required_fields(missions):
    for mid, m in missions.items():
        for i, s in enumerate(m.stages):
            assert s["type"] in ml.KNOWN_STAGE_TYPES, (mid, i)
            for field in ml.STAGE_REQUIRED_FIELDS[s["type"]]:
                assert s.get(field), (mid, i, field)
        # content never relies on the generic ungraded stages for certification
        assert not [s for s in m.stages if s["type"] in ("question", "choice")], mid


def test_every_visualization_resolves_and_every_gated_stage_has_a_real_completion_checker(missions):
    for mid, m in missions.items():
        for i, s in enumerate(m.stages):
            if s["type"] != "visualization":
                continue
            comp = s["component"]
            assert comp in COMPONENT_IDS and vr.is_registered(comp), (mid, i, comp)
            assert comp in vr._COMPLETION_CHECKS and callable(vr._COMPLETION_CHECKS[comp]), (mid, i, comp)
            mode = s["config"]["mode"]
            assert mode in __import__(f"components.cognitive_computing.{comp}", fromlist=["MODES"]).MODES, (mid, i, comp, mode)
            if mode in ("incident_header",):
                assert not s.get("require_completion")                                                      # the cold open is intentionally ungated
            else:
                assert s.get("require_completion") is True, (mid, i, s.get("design_id"))                    # nothing else may be click-through


def test_every_gate_is_used_by_a_stage_directly_or_inside_a_component(missions):
    used = {s["config"]["gate"] for m in missions.values() for s in m.stages if s["type"] == "visualization" and s["config"].get("mode") == "gate"}
    assert used | EMBEDDED_GATES == set(g.GATES), (set(g.GATES) - used - EMBEDDED_GATES, used - set(g.GATES))
    for gid in used:
        mission_of_stage = next(mid for mid, m in missions.items() for s in m.stages if s.get("config", {}).get("gate") == gid)
        assert g.GATES[gid].mission == mission_of_stage, gid
    for comp_file, gate_ids in (("aster_incident_room.py", {"m4_reveal"}), ("aster_threshold_lab.py", {"m3_boundary"}),
                                ("aster_architecture_builder.py", {"m6_trace_reason", "m6_break"}), ("aster_policy_lab.py", {"m7_compare"})):
        src = (PKG / comp_file).read_text(encoding="utf-8")
        assert all(f'"{gid}"' in src for gid in gate_ids), comp_file


def test_registry_ids_are_unique_and_the_registry_edit_is_minimal():
    text = (ROOT / "components" / "visualization_registry.py").read_bytes().decode("utf-8")
    for cid in COMPONENT_IDS:
        assert text.count(f'"{cid}": {cid}.render,') == 1 and text.count(f'"{cid}": {cid}.is_complete,') == 1, cid
    imports = [ln for ln in text.splitlines() if ln.startswith("from components.cognitive_computing import")]
    assert sum("aster_incident_room" in ln for ln in imports) == 1                                    # Arc 0's single import line is intact
    assert all(("aster_incident_room" in ln) or re.fullmatch(r"from components\.cognitive_computing import (cc(?:[1-9]|1[0-6])_\w+(, )?)+", ln) for ln in imports), imports
    assert "\r\n" in text and text.count("\n") == text.count("\r\n")                                   # CRLF preserved everywhere
    keys = re.findall(r'^    "([a-z0-9_]+)": ', text.split("_COMPLETION_CHECKS")[0], flags=re.M)
    aster = [k for k in keys if k.startswith("aster_")]
    assert sorted(aster) == sorted(COMPONENT_IDS) and len(keys) == len(set(keys))                       # no duplicate registration of any id
    for comp in COMPONENT_IDS:                                                                          # signature contract: render(config), is_complete(instance_id)
        mod = __import__(f"components.cognitive_computing.{comp}", fromlist=["render"])
        import inspect
        assert list(inspect.signature(mod.render).parameters) == ["config"] and list(inspect.signature(mod.is_complete).parameters) == ["instance_id"]


def test_git_diff_for_the_registry_is_additions_only():
    out = subprocess.run(["git", "diff", "--numstat", "--", "components/visualization_registry.py"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    if out:                                                                                             # empty once the change has been committed
        assert out[1] == "0", out                                                                       # zero deletions
        assert int(out[0]) >= 13 + ARC1_REGISTRY_ADDITIONS + ARC2_REGISTRY_ADDITIONS + ARC3_REGISTRY_ADDITIONS + ARC4_REGISTRY_ADDITIONS, out                                     # Arc 0's 13 lines + Arc 1's + Arc 2's additions, nothing else


# --- hygiene of content files ------------------------------------------------------------------------------------------------------------------------------

def test_content_files_hold_no_answer_keys_and_no_hindsight_before_its_stage():
    for f in (COURSE_DIR / "missions").glob("CC0-*.yaml"):                                              # Arc 0's own files; Arc 1 has its own hygiene tests
        text = f.read_text(encoding="utf-8")
        data = yaml.safe_load(text)
        for s in data["stages"]:
            cfg = s.get("config") or {}
            assert not ({"answer", "answers", "correct", "expected", "solution"} & set(cfg)), (f.name, cfg)          # answer keys never leave aster_gates
            assert set(cfg) <= {"mode", "gate", "scenario", "narrative", "hindsight"}, (f.name, set(cfg))
        for leak in ("bracket", "loosened", "battery", "exhaust path", "moved toward"):
            assert leak not in text.lower(), (f.name, leak)       # the later records live only in gated Python data
    course = yaml.safe_load((COURSE_DIR / "course.yaml").read_text(encoding="utf-8"))
    assert course["mission_order"][:8] == MISSIONS


def test_no_mission_text_equates_cognitive_with_conscious_or_claims_safety_certification():
    blob = " ".join((COURSE_DIR / "missions" / f"{m}.yaml").read_text(encoding="utf-8").lower() for m in MISSIONS)
    assert "does not mean conscious" in blob
    for bad in ("is conscious", "thinks and feels", "safety-certified system", "certified fire detector is", "accuracy of 100", "100% accurate"):
        assert bad not in blob, bad


def test_gate_option_texts_never_carry_a_hidden_ground_truth_for_the_unseen_case():
    e_gate = g.GATES["m8_unseen"]
    text = " ".join([e_gate.prompt] + [lbl for f in e_gate.fields for _v, lbl in f.options]).lower()
    assert "confirmed severe thermal event" not in text and "fire / no fire" not in text


# --- course isolation and static safety ------------------------------------------------------------------------------------------------------------------------

def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{a.name}" for a in node.names)
        elif isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
    return names


def test_arc0_package_imports_no_other_course_and_no_other_course_imports_it():
    for f in PKG.glob("*.py"):
        for imp in _imports(f):
            for other in OTHER_COURSES:
                assert other not in imp, (f.name, imp)
    for other in OTHER_COURSES:
        for base in (ROOT / "components" / other, ROOT / "courses" / other):
            for f in base.rglob("*.py"):
                assert "cognitive_computing" not in f.read_text(encoding="utf-8", errors="ignore"), f
    for f in (ROOT / "core").glob("*.py"):
        assert "cognitive_computing" not in f.read_text(encoding="utf-8"), f       # generic core stays course-agnostic


def test_pure_engine_modules_do_not_import_streamlit_or_each_others_ui():
    for name in PURE_MODULES:
        imps = _imports(PKG / f"{name}.py")
        assert "streamlit" not in imps, name
        assert not {i for i in imps if i.endswith(("aster_workbench", "aster_state", "aster_ui", "aster_incident_room", "aster_policy_lab"))}, name


def test_no_dynamic_code_execution_or_shelling_out_in_the_course_package():
    for f in PKG.glob("*.py"):
        if f.name.startswith("test_") or f.name in ("aster_testkit.py", "cc1_testkit.py"):
            continue
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else ""
                assert name not in ("eval", "exec", "compile", "__import__", "system", "popen", "Popen", "run", "check_output"), (f.name, name)
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                mods = [a.name for a in node.names] + ([node.module] if isinstance(node, ast.ImportFrom) and node.module else [])
                assert not {"subprocess", "pickle", "marshal", "os"} & set(mods), (f.name, mods)


def test_session_state_keys_are_course_scoped_or_instance_scoped():
    key_constants = {}
    for name in ("aster_state", "aster_workbench", "aster_incident_room", "aster_threshold_lab", "aster_architecture_builder", "aster_policy_lab"):
        tree = ast.parse((PKG / f"{name}.py").read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                for t in node.targets:
                    if isinstance(t, ast.Name) and t.id.startswith("_") and t.id.isupper() and t.id not in ("_CSS",):
                        key_constants[f"{name}.{t.id}"] = node.value.value
    session_keys = {k: v for k, v in key_constants.items() if "cc_aster" in v or v.startswith(("_", "cc_"))}
    assert session_keys, "expected session-state key constants"
    assert all(v.lstrip("_").startswith("cc_aster") for v in session_keys.values()), session_keys
    assert len(set(session_keys.values())) == len(session_keys), "session-state key constants must be unique"
    assert not {v for v in session_keys.values()} & {"mission_states", "_active_course_id"}                   # never the platform's own keys
    for f in PKG.glob("aster_*.py"):
        if f.name == "aster_testkit.py":
            continue
        assert "mission_states" not in f.read_text(encoding="utf-8"), f.name                                  # the Blueprint never lives in mission-progress state


def test_no_dependency_files_were_touched_and_no_new_dependencies_are_imported():
    declared = {"streamlit", "networkx", "plotly", "numpy", "pandas", "yaml", "streamlit_local_storage", "sklearn"}
    stdlib_ok = {"__future__", "ast", "copy", "dataclasses", "fractions", "html", "itertools", "json", "math", "re", "typing", "pathlib", "subprocess", "inspect",
                 "os", "pytest", "components", "core", "streamlit", "plotly", "pandas", "yaml"}
    for f in PKG.glob("aster_*.py"):
        for imp in _imports(f):
            top = imp.split(".")[0]
            assert top in declared | stdlib_ok, (f.name, imp)
    status = subprocess.run(["git", "status", "--short", "--", "requirements.txt"], cwd=ROOT, capture_output=True, text=True).stdout
    assert status.strip() == ""
