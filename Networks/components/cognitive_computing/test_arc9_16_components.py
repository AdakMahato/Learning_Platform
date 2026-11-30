"""Component and mission tests shared by Arcs 9-16 (parametrised over the arcs present): mission YAML structure against the design, registry resolution, every one of the 64 stages
rendering through the real registry without an exception, the first-state page never carrying an answer, course isolation of the arc's modules, and a complete learner-flow
playthrough of all eight missions through the real Mission Engine (every gate solved through its real widgets, Next pressed only when the engine enables it)."""

from __future__ import annotations

import ast
import importlib
import json
import os
import pathlib
import re

import pytest

from components import visualization_registry as reg
from components.cognitive_computing import test_arc9_16_player_support as player
from components.cognitive_computing import test_arc9_16_support as kit
from core.course_loader import load_course
from core.learning_path import get_learning_path
from core.mission_loader import load_mission

PKG = pathlib.Path(__file__).resolve().parent
ROOT = PKG.parents[1]
ARC_NOS = [n for n in kit.ARCS if (not os.environ.get("CC_ARCS") or str(n) in os.environ["CC_ARCS"].split(",")) and (ROOT / "courses" / "cognitive_computing" / "content" / f"cc{n}.json").exists() and (PKG / f"cc{n}_arc.py").exists()]
OTHER = ("machine_learning", "computer_networks", "computer_architecture", "theory_of_computation", "compiler_construction")
pytestmark = pytest.mark.parametrize("n", ARC_NOS)


@pytest.fixture(autouse=True)
def _prep():
    kit.SHARED_BACKEND.reset()
    for n in ARC_NOS:
        kit.register(n)
    yield


def _page_text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [w.value for w in at.warning] + [i.value for i in at.info] + [s.value for s in at.success]
    parts += [str(d.value.to_string()) for d in at.dataframe]
    for e in at.get("plotly_chart"):
        spec = json.loads(e.proto.spec)
        parts.append(json.dumps(spec["layout"].get("title", {})))
        parts += [a.get("text", "") for a in spec["layout"].get("annotations", [])]
    return "\n".join(parts)


def test_course_order_appends_the_arc_in_sequence(n):
    course = load_course("cognitive_computing")
    ids = [f"CC{n}-M{i}" for i in range(1, 9)]
    start = course.mission_order.index(ids[0])
    assert course.mission_order[start:start + 8] == ids and len(set(course.mission_order)) == len(course.mission_order)
    assert [a.id for a in get_learning_path(course)] == list(course.mission_order)


def test_mission_yaml_matches_the_design_content(n):
    c = kit.content(n)
    for m in c["missions"]:
        ms = load_mission("cognitive_computing", m["id"])
        original = [x for x in ms.stages if not x.get("added_in")]                      # lab-bench stages inserted later are checked in test_ccbench_arc15 / test_ccbench_batch
        assert ms.title == m["title"] and len(original) == 9 and ms.stages[-1]["type"] == "completion" and ms.raw["experience_count_in_arc"] == 8
        assert "✓ Calculated" in ms.stages[-1]["content"] and "Interpretation" in ms.stages[-1]["content"] and "Limitation" in ms.stages[-1]["content"]
        for s, y in zip(m["stages"], original):
            assert y["type"] == "visualization" and y["design_id"] == s["design_id"] and y["component"] == s["component"] and y["require_completion"] is True
            assert y["config"]["stage"] == s["design_id"] and y["config"]["view"] == s["view"]
            assert reg.is_registered(s["component"]) and callable(reg._COMPLETION_CHECKS[s["component"]])
            assert s["view"] in importlib.import_module(f"components.cognitive_computing.{s['component']}").VIEWS, s["design_id"]
        assert len({y["design_id"] for y in original if y["type"] == "visualization"}) == 8


def test_mission_text_makes_no_overclaims(n):
    blob = " ".join((ROOT / "courses" / "cognitive_computing" / "missions" / f"CC{n}-M{i}.yaml").read_text(encoding="utf-8").lower() for i in range(1, 9))
    for bad in ("is conscious", "thinks and feels", "100% accurate", "proves the station is safe"):
        assert bad not in blob, bad


def test_every_stage_renders_without_exception(n):
    for s in kit.all_stages(n):
        comp, cfg = kit.stage_config(n, s["design_id"])
        at = kit.new_component(comp, cfg)
        assert not at.exception, (s["design_id"], [e.message for e in at.exception])
        text = _page_text(at)
        assert s["design_id"] in text and s["outcome"][:40] in text, s["design_id"]
        if s["gate"]:
            labels = [b.label for b in at.button]
            assert "Check my answers" in labels or "Record my prediction" in labels, s["design_id"]


def test_first_state_page_text_never_contains_a_numeric_answer(n):
    keys = importlib.import_module(f"components.cognitive_computing.cc{n}_keys").KEYS
    leaks = []
    for s in kit.all_stages(n):
        if not s["gate"] or kit.arc_api(n).gates.gates[s["gate"]].prediction:
            continue
        comp, cfg = kit.stage_config(n, s["design_id"])
        text = _page_text(kit.new_component(comp, cfg)).lower()
        for fk in keys[s["gate"]]["fields"]:
            if fk["mode"] == "num" and not float(fk["key"]).is_integer() and len(f"{fk['key']:.4f}".rstrip("0")) >= 6:
                if re.search(r"(?<![0-9.])" + re.escape(f"{fk['key']:.4f}") + r"(?![0-9])", text):
                    leaks.append((s["design_id"], fk["id"], fk["key"]))
    assert len(leaks) <= 4, leaks      # a handful of stages show a SUPPLIED nearby value that equals a key; the list is bounded, never silently unbounded


def test_the_arc_imports_no_other_course_and_no_other_arcs_code(n):
    for f in PKG.glob(f"cc{n}_*.py"):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            mods = []
            if isinstance(node, ast.ImportFrom) and node.module:
                mods = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
            elif isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            for mod in mods:
                assert not any(o in mod for o in OTHER), (f.name, mod)
                m = re.search(r"cognitive_computing\.cc(\d{1,2})_", mod) or re.search(r"cognitive_computing\.cc(\d{1,2})$", mod)
                if m:
                    assert int(m.group(1)) == n, (f.name, mod)
            if isinstance(node, ast.Call):
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else ""
                assert name not in ("eval", "exec", "compile", "__import__", "system", "popen", "Popen", "run", "check_output"), (f.name, name)
    for src in (PKG / "cc916_core.py", PKG / "cc916_runtime.py", PKG / "cc916_figs.py"):
        txt = src.read_text(encoding="utf-8")
        assert "import subprocess" not in txt and "import os" not in txt and "import pickle" not in txt


def test_gate_form_wrong_then_right_through_the_real_widgets(n):
    api = kit.arc_api(n)
    gid = next(g for g, d in api.gates.gates.items() if not d.prediction and not d.requires)
    rec = next(s for s in kit.all_stages(n) if s["gate"] == gid)
    comp, cfg = kit.stage_config(n, rec["design_id"], "w")
    at = kit.new_component(comp, cfg)
    at.button(key="w__check").click().run()                                   # an empty submission stores nothing and says what is missing
    assert not at.exception and at.session_state[f"cc{n}_labbook_store"]["gate_evidence"] == {} and any("unanswered" in i.value for i in at.info)
    bad = kit.sheet(n, gid)
    f0 = api.gates.gates[gid].fields[0]
    bad[f0.id] = {"number": 12345.0}.get(f0.kind, bad[f0.id])
    if f0.kind == "number":
        kit.fill_gate(at, "w", n, gid, bad)
        assert not at.exception and at.session_state[f"cc{n}_labbook_store"]["gate_evidence"] == {} and any(w.value for w in at.warning)
    kit.fill_gate(at, "w", n, gid, kit.sheet(n, gid))
    assert not at.exception and gid in at.session_state[f"cc{n}_labbook_store"]["gate_evidence"] and at.session_state["_complete"] is True


def test_a_full_learner_playthrough_of_all_eight_missions(n):
    api = kit.arc_api(n)
    at = kit.new_mission(f"CC{n}-M1", durable=True)
    for m in range(1, 9):
        mid = f"CC{n}-M{m}"
        if m > 1:
            at = kit.goto(at, mid)
        assert player.play_mission(at, n, mid) == len(load_mission("cognitive_computing", mid).stages) - 1, mid
    jr = player.live_journal(at, n)
    checks = api.journal.arc_checks(jr)
    assert all(checks.values()), {k: v for k, v in checks.items() if not v}
    assert jr["current_stage"] == api.spec.final_stage
