"""Harvest every graded task of all 96 Arc 9 interactive stages by rendering each stage through the real component while the shared task
functions are RECORDED. Used by the independent answer-key audit (and, with --dump, for reviewing what every stage configures).

No stage builder is asked for its own answer here: this module only captures what the stage configured."""

from __future__ import annotations

import importlib
import sys

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_ui as ui

MISSIONS = {
    1: "cc_arc9_m1_gap", 2: "cc_arc9_m2_expressions", 3: "cc_arc9_m3_temporaries", 4: "cc_arc9_m4_symbols",
    5: "cc_arc9_m5_control", 6: "cc_arc9_m6_flow", 7: "cc_arc9_m7_pipeline", 8: "cc_arc9_m8_capstone",
}
TASKS = ("choice_task", "prediction_task", "instruction_builder_task", "sequence_builder_task", "arrange_task", "leaders_task", "cfg_edges_task", "ir_repair_task")

# (stage id, task kind, task name, args, kwargs)
REC: list[tuple[str, str, str, tuple, dict]] = []
_cur = {"stage": ""}
_orig = {n: getattr(ui, n) for n in TASKS}


def _wrap(kind):
    fn = _orig[kind]

    def w(inst, name, *a, **kw):
        REC.append((_cur["stage"], kind, name, a, kw))
        return fn(inst, name, *a, **kw)
    return w


for _n in _orig:
    setattr(ui, _n, _wrap(_n))


SHOWN_SRC: dict[str, list[str]] = {}
SHOWN_IR: dict[str, list] = {}
_orig_show_source, _orig_show_ir = ui.show_source, ui.show_ir


def _show_source(source, title="SOURCE"):
    SHOWN_SRC.setdefault(_cur["stage"], []).append(source)
    return _orig_show_source(source, title)


def _show_ir(unit, title="ForgeIR", marks=None):
    SHOWN_IR.setdefault(_cur["stage"], []).append((title, unit))
    return _orig_show_ir(unit, title, marks)


ui.show_source, ui.show_ir = _show_source, _show_ir


def modes_of(mission: int) -> list[str]:
    return list(importlib.import_module("components.compiler_construction." + MISSIONS[mission]).MODES)


def _app() -> None:
    import importlib
    import streamlit as st
    mod = importlib.import_module("components.compiler_construction." + st.session_state["_mod"])
    mod.render({"mode": st.session_state["_mode"], "instance_id": st.session_state["_inst"]})


def capstone_prefill(k: int) -> dict:
    """State the real learner would have when arriving at capstone stage k (built from the canonical units, as if the learner solved each piece)."""
    from components.compiler_construction import cc_arc9_m8_capstone as m8
    root: dict = {}
    mid = "CC-9.8"
    solved = lambda extra=None: {"solved": True, "verdict": None, "fails": 0, "last_failed": None, **(extra or {})}
    canon = m8._canon().unit
    for stage in range(1, k):
        inst = f"{mid}_{stage - 1}"
        st_ = root.setdefault(inst, {})
        if stage == 5:
            st_["A"] = solved({"seq": [canon.instructions[n] for n in (0, 1, 2, 3)]})
        elif stage == 6:
            st_["B1"] = solved({"seq": [canon.instructions[n] for n in (17, 18, 19, 20)]})
            st_["B2"] = solved({"seq": [canon.instructions[n] for n in (23, 24, 25, 26)]})
        elif stage == 7:
            st_["D1"] = solved({"seq": [canon.instructions[n] for n in range(4, 10)]})
            st_["D2"] = solved({"seq": [canon.instructions[n] for n in range(10, 15)]})
        elif stage == 8:
            st_["E"] = solved({"seq": [canon.instructions[n] for n in (15, 16, 21, 22, 27)]})
        elif stage == 9:
            st_["arr"] = solved({"order": [key for key, *_ in m8.SEGMENTS]})
        else:
            st_["x"] = solved()
    return root


def render_stage(mission: int, k: int, mode: str):
    REC.clear()
    _cur["stage"] = f"9.{mission}.{k}"
    SHOWN_SRC.pop(_cur["stage"], None)
    SHOWN_IR.pop(_cur["stage"], None)
    at = AppTest.from_function(_app, default_timeout=90)
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = MISSIONS[mission], mode, f"CC-9.{mission}_{k - 1}"
    if mission == 8 and k >= 9:
        at.session_state["cc_arc9_state"] = capstone_prefill(k)
    at.run()
    assert not at.exception, (f"9.{mission}.{k}", at.exception)
    return at


def harvest() -> dict[str, list[tuple[str, str, tuple, dict]]]:
    """stage id -> [(task kind, task name, args, kwargs)] for every one of the 96 stages."""
    out: dict[str, list] = {}
    for m in range(1, 9):
        for k, mode in enumerate(modes_of(m), 1):
            render_stage(m, k, mode)
            out[f"9.{m}.{k}"] = [(kind, name, a, kw) for (_, kind, name, a, kw) in REC]
    return out


def describe(kind: str, name: str, a: tuple, kw: dict) -> list[str]:
    lines = []
    if kind == "choice_task":
        for k, it in enumerate(a[0], 1):
            lines.append(f"    [{name}#{k}] {it.label}\n        -> {it.correct!r}   (of {len(it.options)})")
    elif kind == "prediction_task":
        for k, it in enumerate(a[0], 1):
            lines.append(f"    [{name}#{k}] PREDICT {it.label}\n        -> {it.actual!r}   (of {len(it.options)})")
    elif kind == "instruction_builder_task":
        lines.append(f"    [{name}] BUILD one instruction -> {a[0].text()}")
    elif kind == "sequence_builder_task":
        lines.append(f"    [{name}] BUILD sequence exact={kw.get('exact_names', False)}: " + " ; ".join(i.text() for i in a[0]))
    elif kind == "arrange_task":
        lines.append(f"    [{name}] ARRANGE {a[1]}")
    elif kind == "leaders_task":
        lines.append(f"    [{name}] LEADERS {sorted(a[1])} of {len(a[0])} instrs")
    elif kind == "cfg_edges_task":
        lines.append(f"    [{name}] CFG EDGES {sorted(a[1])} initial={kw.get('initial')}")
    elif kind == "ir_repair_task":
        lines.append(f"    [{name}] REPAIR faulty_index={a[2]} invariant={a[3]!r}")
    return lines


if __name__ == "__main__":
    if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    data = harvest()
    for stage, tasks in data.items():
        print(stage, "SRC:", [x.replace(chr(10), " / ")[:70] for x in SHOWN_SRC.get(stage, [])], "IR:", [t for t, _ in SHOWN_IR.get(stage, [])])
        for kind, name, a, kw in tasks:
            for line in describe(kind, name, a, kw):
                print(line)
