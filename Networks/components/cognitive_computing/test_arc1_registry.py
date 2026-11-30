"""Arc 1 integration tests: mission YAML structure and order, registry/completion-checker resolution, Concepts and Sandbox scoping,
course isolation, the additive shared-registry edit, and the Arc 0 limited-freeze boundary (SHA-256 manifest)."""

from __future__ import annotations

import ast
import hashlib
import importlib
import pathlib
import re

import pytest

from components import visualization_registry as reg
from components.cognitive_computing import cc1_ffn_gates as G
from core.concept_registry import get_concept_registry, validate_registry
from core.course_loader import discover_courses, load_course
from core.learning_path import get_learning_path
from core.mission_loader import load_mission

ROOT = pathlib.Path(__file__).resolve().parents[2]
PKG = ROOT / "components" / "cognitive_computing"
ARC0_IDS = [f"CC0-M{i}" for i in range(1, 9)]
ARC1_IDS = [f"CC1-M{i}" for i in range(1, 9)]
STAGES = {"CC1-M1": 7, "CC1-M2": 7, "CC1-M3": 8, "CC1-M4": 8, "CC1-M5": 9, "CC1-M6": 8, "CC1-M7": 8, "CC1-M8": 9}
TITLES = ["A Neuron Gets Two Signals", "Bias Moves the Starting Line", "The Activation Switchboard", "Inside the Network",
          "Trace the Whole Forward Pass", "Turn the Weights", "The XOR Trick", "Shift Handover: Explain the Model"]
COMPONENTS = ("cc1_neuron_lab", "cc1_network_lab", "cc1_xor_lab", "cc1_handover_lab")


@pytest.fixture(scope="module")
def course():
    return load_course("cognitive_computing")


def test_course_order_appends_arc1_after_arc0(course):
    later = r"^CC(?:[2-9]|1[0-6])-M\d+$"                                                      # later arcs are appended after Arc 1 (authorised scope exception for Arc 2)
    assert course.mission_order[:16] == ARC0_IDS + ARC1_IDS and all(re.match(later, i) for i in course.mission_order[16:])
    assert [a.id for a in get_learning_path(course)][:16] == ARC0_IDS + ARC1_IDS and [a.id for a in get_learning_path(course)] == list(course.mission_order)


def test_titles_types_and_counts(course):
    total = 0
    for n, mid in enumerate(ARC1_IDS):
        ms = load_mission("cognitive_computing", mid)
        assert ms.title == TITLES[n]
        designed = [s for s in ms.stages if s["type"] != "completion"]
        assert len(designed) == STAGES[mid] and ms.stages[-1]["type"] == "completion" and len(ms.stages) == STAGES[mid] + 1
        total += len(designed)
    assert total == 64


def test_design_ids_are_complete_and_ordered():
    for mid in ARC1_IDS:
        ids = [s["design_id"] for s in load_mission("cognitive_computing", mid).stages if s["type"] != "completion"]
        assert ids == [f"{mid}-S{k}" for k in range(1, STAGES[mid] + 1)], mid


def test_every_interactive_stage_requires_validated_completion():
    for mid in ARC1_IDS:
        for s in load_mission("cognitive_computing", mid).stages:
            if s["type"] == "visualization":
                assert s["component"] in COMPONENTS and s.get("require_completion") is True, (mid, s["design_id"])
            else:
                assert s["type"] in ("text", "completion"), (mid, s["type"])
    assert load_mission("cognitive_computing", "CC1-M8").stages[0]["type"] == "text"


def _views():
    out = {}
    for name in COMPONENTS:
        mod = importlib.import_module(f"components.cognitive_computing.{name}")
        out[name] = mod
    return out


def test_registry_and_completion_checks_resolve_for_every_stage():
    mods = _views()
    used: dict[str, set] = {n: set() for n in COMPONENTS}
    for mid in ARC1_IDS:
        for s in load_mission("cognitive_computing", mid).stages:
            if s["type"] != "visualization":
                continue
            comp, cfg = s["component"], s["config"]
            assert reg.is_registered(comp) and comp in reg._COMPLETION_CHECKS, comp
            assert reg._REGISTRY[comp] == mods[comp].render and reg._COMPLETION_CHECKS[comp] == mods[comp].is_complete
            key = (cfg["mode"], cfg["view"]) if comp != "cc1_handover_lab" else cfg["view"]
            assert key in mods[comp]._VIEWS, (comp, key)
            if comp != "cc1_handover_lab":
                assert cfg["mode"] in mods[comp].MODES
            assert cfg.get("intro"), (mid, s["design_id"])
            used[comp].add(key)
    for comp, mod in mods.items():                                   # no orphan views: every view is reachable from a mission stage
        assert set(mod._VIEWS) == used[comp], (comp, set(mod._VIEWS) ^ used[comp])


def test_registry_has_no_duplicate_keys_and_ids_are_intact():
    tree = ast.parse((ROOT / "components" / "visualization_registry.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            target = node.targets[0] if isinstance(node, ast.Assign) else node.target
            if isinstance(target, ast.Name) and target.id in ("_REGISTRY", "_COMPLETION_CHECKS") and isinstance(node.value, ast.Dict):
                keys = [k.value for k in node.value.keys if isinstance(k, ast.Constant)]
                dupes = {k for k in keys if keys.count(k) > 1}
                assert not dupes, (target.id, dupes)
    for comp in COMPONENTS + ("aster_workbench", "aster_incident_room", "cc_pipeline", "network_graph"):
        assert reg.is_registered(comp), comp


def test_registry_edit_keeps_crlf_line_endings():
    raw = (ROOT / "components" / "visualization_registry.py").read_bytes()
    assert raw.count(b"\n") == raw.count(b"\r\n") and raw.count(b"\r\n") > 1000


def test_all_gate_ids_are_used_by_some_stage():
    used = set()
    src = "".join((PKG / f).read_text(encoding="utf-8") for f in ("cc1_neuron_lab.py", "cc1_network_lab.py", "cc1_xor_lab.py", "cc1_handover_lab.py"))
    for gid in G.GATES:
        if re.search(rf'["\']{gid}["\']', src):
            used.add(gid)
    assert used == set(G.GATES), set(G.GATES) - used


# --- Concepts and Sandbox ----------------------------------------------------------------------------------------------------------------------------------

def test_concepts_validate_and_link_to_real_ids(course):
    assert validate_registry(course) == {"valid": True, "issues": []}
    concepts, cats = get_concept_registry(course)
    assert len(concepts) >= 14 and all(a in ARC1_IDS for c in concepts for a in c["activities"])
    ids = {c["id"] for c in concepts}
    assert {"neuron", "weight", "bias", "relu", "sigmoid", "forward_pass", "xor", "calibration"} <= ids
    assert {c["category"] for c in concepts} <= {c["id"] for c in cats}


def test_single_sandbox_entry_is_course_scoped_and_reuses_the_engine(course):
    entries = [e for e in reg.SANDBOX_CATALOG if e["course_id"] == "cognitive_computing"]
    assert [e["id"] for e in entries] == ["cc1_feedforward_playground"]
    e = entries[0]
    assert e["component_id"] == "cc1_network_lab" and reg.is_registered(e["component_id"]) and e["config"]["mode"] == "parameter_playground"
    cats = reg.get_sandbox_categories(course)
    assert [(c["id"], [x["id"] for x in c["entries"]]) for c in cats] == [("cognitive_neural_lab", ["cc1_feedforward_playground"])]
    assert reg.get_sandbox_entry(course, "cc1_feedforward_playground")["id"] == "cc1_feedforward_playground"
    for other in discover_courses():
        if other.id != "cognitive_computing":
            assert reg.get_sandbox_entry(other, "cc1_feedforward_playground") is None
            assert "cognitive_neural_lab" not in [c["id"] for c in reg.get_sandbox_categories(other)]
    assert all(e["id"] != "cc1_feedforward_playground" for e in reg.SANDBOX_CATALOG if e["course_id"] != "cognitive_computing")


def test_six_courses_still_discovered_with_unchanged_isolation():
    ids = [c.id for c in discover_courses()]
    assert len(ids) == 7 and "cognitive_computing" in ids and "quantum_computing" in ids and len(set(ids)) == 7
    for c in discover_courses():
        if c.id != "cognitive_computing":
            assert not any(i.startswith("CC1-") for i in c.mission_order), c.id


# --- course isolation and safety ------------------------------------------------------------------------------------------------------------------------------

def test_arc1_modules_do_not_import_other_courses():
    for f in PKG.glob("cc1_*.py"):
        text = f.read_text(encoding="utf-8")
        for other in ("machine_learning", "computer_networks", "computer_architecture", "theory_of_computation", "compiler_construction"):
            assert f"components.{other}" not in text and f"courses.{other}" not in text, (f.name, other)


def test_arc1_depends_on_arc0_only_through_generic_primitives():
    allowed = {"cc1_ffn_gates.py": {"aster_gates"}, "cc1_ui.py": {"aster_gates"}, "cc1_testkit.py": {"aster_testkit"}}
    for f in PKG.glob("cc1_*.py"):
        used = set(re.findall(r"cognitive_computing(?:\.| import )(aster_\w+)", f.read_text(encoding="utf-8")))
        assert used <= allowed.get(f.name, set()), (f.name, used)


# --- Arc 0 limited-freeze boundary ----------------------------------------------------------------------------------------------------------------------------

# test_arc0_registry.py: hash updated twice under the user's explicit approval - first to make six Arc 0 scope guards arc-aware (ARC1_IMPLEMENTATION_REPORT.md section 8),
# then to let the registry guards admit Arc 2's additions (ARC2_IMPLEMENTATION_REPORT.md, authorised exception).
ARC0_SHA256 = {
    "components/cognitive_computing/aster_scenarios.py": "bae08e7bd00a6b50fbf3e48f3f35e9d99c63d728dae741412963b29da5018043",
    "components/cognitive_computing/aster_model.py": "a59e996d9eabdee361e9e6dab13ac1eee2dc58c3c6368d63d97e1021b6dc61a2",
    "components/cognitive_computing/aster_gates.py": "e4762880fad65ece63373f117d9680441b85451f0c02035ebc966ea1cebc7f5c",
    "components/cognitive_computing/aster_blueprint.py": "4f472bdafc2cad42f8ab072118487dbbb15e379e37e87fbc14b3cdc4098c206b",
    "components/cognitive_computing/aster_architecture.py": "8189b1e546ea2fd6f57a7af8ba110cb61c351f6d875b7d94221dca19f95543f4",
    "components/cognitive_computing/aster_reference.py": "73cc1013a659d74f94eeb90bf4ce51766c5c1fa7993a708ac2d0c5656f750282",
    "components/cognitive_computing/test_arc0_models.py": "1c3b4547d03edea66fff905ca38cab43ad124d74d5f3fdfc429fa39f756460de",
    "components/cognitive_computing/test_arc0_artifact.py": "81f971a0cf2f743a1fa8269012cce41bd5865210a4965ad71c8ba283f5119b89",
    "components/cognitive_computing/test_arc0_registry.py": "4a9e0371d294d0d5542108254269ee38602987e0ed6666f3345f8069f7cb2feb",
    "components/cognitive_computing/test_arc0_components.py": "f1177c1090fbe54c507d67179bf17db3761a38fb7113cab39aa76514fa83c019",
    "courses/cognitive_computing/missions/CC0-M1.yaml": "6413d7f856eeeadb88c6ce3ec3732ee207784971061eb5f7c81b19dfc63529d6",
    "courses/cognitive_computing/missions/CC0-M2.yaml": "f04cba3341f612f240c17e0e4c53d18446ef27669273b7e3180ae9233ff91513",
    "courses/cognitive_computing/missions/CC0-M3.yaml": "d764ba83a7bd5b46bac59a9db80a314a289905539b3b4dbb0216f210b647a368",
    "courses/cognitive_computing/missions/CC0-M4.yaml": "2100bf3f1252e8660676a8ab76d69c1d728be2d689d7cbae2498b3c52dcc3322",
    "courses/cognitive_computing/missions/CC0-M5.yaml": "2bac572e704386a63f6dbf7ecb4609a299c45db905cc0b135e1c405ef753cefd",
    "courses/cognitive_computing/missions/CC0-M6.yaml": "0f5279dcc063c381853eca9952f7c0391ac3ab79791e62ab88aeec8d5aad7ec8",
    "courses/cognitive_computing/missions/CC0-M7.yaml": "c94308af800bc07658196c8b0846405666a53eefdcb6d5ef354d0ff63576608f",
    "courses/cognitive_computing/missions/CC0-M8.yaml": "755444e163e207f75f6c9e589184643260e94d3015973d29109f9babf2b80219",
}


@pytest.mark.parametrize("rel", sorted(ARC0_SHA256))
def test_arc0_protected_file_is_unchanged(rel):
    assert hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() == ARC0_SHA256[rel], f"{rel} was modified - Arc 0 is limited-frozen"
