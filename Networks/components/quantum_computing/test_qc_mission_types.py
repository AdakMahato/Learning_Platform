"""Mission-type regression: authored YAML -> loader -> learning path -> RENDERED label on the Learn page, per mission (not per arc)."""
import pathlib
import re
import sys

import pytest
import yaml
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools"))
from components.quantum_computing import qc_content
from core.course_loader import load_course
from core.learning_path import TYPE_LABELS, get_learning_path
from core.mission_loader import load_mission

ROOT = pathlib.Path(__file__).resolve().parents[2]
MISSIONS = [f"QC{a}-M{m}" for a in range(4) for m in range(1, 9)]
EXPECTED = {
    "QC0": ["story", "lab", "workshop", "puzzle", "lab", "investigation", "investigation", "capstone"],
    "QC1": ["workshop", "lab", "workshop", "puzzle", "workshop", "lab", "puzzle", "capstone"],
    "QC2": ["investigation", "workshop", "workshop", "puzzle", "lab", "lab", "investigation", "capstone"],
    "QC3": ["workshop", "workshop", "workshop", "lab", "lab", "lab", "investigation", "capstone"],
}
EXPECTED_BY_ID = {f"{a}-M{i + 1}": t for a, ts in EXPECTED.items() for i, t in enumerate(ts)}


def _builder():
    import qc_build_missions as b
    return b


def test_generator_table_matches_the_audited_matrix_and_uses_the_platform_taxonomy():
    table = _builder().MISSION_TYPES
    assert {k: v[0] for k, v in table.items()} == EXPECTED_BY_ID
    assert all(v[0] in TYPE_LABELS and len(v[1]) > 15 for v in table.values())              # supported type + written rationale


@pytest.mark.parametrize("mid", MISSIONS)
def test_type_survives_yaml_loader_and_learning_path(mid):
    raw = yaml.safe_load((ROOT / "courses" / "quantum_computing" / "missions" / f"{mid}.yaml").read_text(encoding="utf-8"))
    assert raw["type"] == EXPECTED_BY_ID[mid]
    assert load_mission("quantum_computing", mid).raw["type"] == EXPECTED_BY_ID[mid]
    act = {a.id: a for a in get_learning_path(load_course("quantum_computing"))}[mid]
    assert act.type == EXPECTED_BY_ID[mid]


@pytest.mark.parametrize("arc", ["QC0", "QC1", "QC2", "QC3"])
def test_no_arc_presents_one_repeated_type_and_each_has_at_least_three(arc):
    types = EXPECTED[arc]
    assert len(set(types)) >= 3 and len(set(types)) > 1


def test_stage_classification_and_interaction_routing_are_unchanged_by_the_type_fix():
    for mid in MISSIONS:
        m = load_mission("quantum_computing", mid)
        content = qc_content.load_mission(mid)["stages"]
        vis = [s for s in m.stages if s["type"] == "visualization"]
        assert [s["config"]["stage_id"] for s in vis] == [s["id"] for s in content] and {s["component"] for s in vis} == {"qc_stage"}
        assert [bool(s.get("require_completion")) for s in vis] == [c["cls"] == "G" for c in content]


def _labels(course):
    at = AppTest.from_file(str(ROOT / "pages" / "missions.py"), default_timeout=120)
    at.session_state["_active_course_id"] = course
    at.session_state["missions_expanded_sections"] = {f"Arc {a} — {t}": True for a, t in enumerate(
        ["The Quantum Briefing: Beyond the Bit", "The Complex-Amplitude Workshop", "The Hilbert-Space Observatory", "The Measurement Studio"])}
    at.run()
    assert not at.exception
    return at, [m.value.strip("`") for m in at.markdown if re.fullmatch(r"`[^`]+`", m.value) and any(l == m.value.strip("`") for l in TYPE_LABELS.values())]


def test_learn_page_renders_the_per_mission_label_in_course_order():
    at, labels = _labels("quantum_computing")
    assert labels == [TYPE_LABELS[EXPECTED_BY_ID[m]] for m in MISSIONS]
    for arc in ("QC0", "QC1", "QC2", "QC3"):
        seg = labels[int(arc[2]) * 8:(int(arc[2]) + 1) * 8]
        assert len(set(seg)) >= 3, (arc, seg)


def test_labels_survive_course_switching_and_rerun():
    first = _labels("quantum_computing")[1]
    _labels("machine_learning")
    again = _labels("quantum_computing")[1]
    assert first == again and len(again) == 32
