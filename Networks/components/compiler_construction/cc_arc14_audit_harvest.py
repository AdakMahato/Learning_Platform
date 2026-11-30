"""Harvest every graded task of all 104 Arc 14 interactive stages by rendering each stage through the real component while the shared task functions are RECORDED and answered as SOLVED (so everything a stage
shows AFTER its task - reveals, follow-up items, forge hand-offs - also renders). Used by the answer-key audit, the content audits and the integration driver (and, run as a script, to DUMP what every stage
configures for review).

No stage builder is asked for its own answer here: this module only captures what each stage configured. A stage whose later work builds on an earlier stage's own work (the capstone's opened case, a learner's
repair) gets the state a learner would have produced, built from the real backend.
"""

from __future__ import annotations

import importlib
import sys

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc14_cases as CS
from components.compiler_construction import cc_arc14_mission_kit as mk
from components.compiler_construction import cc_arc14_ui as ui

MISSIONS = {1: "cc_arc14_m1_meet_forgecpu", 2: "cc_arc14_m2_translate_small_things", 3: "cc_arc14_m3_give_every_value_a_home", 4: "cc_arc14_m4_turn_paths_into_jumps", 5: "cc_arc14_m5_survive_register_pressure",
            6: "cc_arc14_m6_catch_the_miscompiler", 7: "cc_arc14_m7_assemble_the_whole_pipeline", 8: "cc_arc14_m8_compiler_rescue_operation"}
TASKS = ("choice_task", "prediction_task", "arrange_task", "grid_task", "fact_table_task", "machine_task", "assemble_task", "repair_task")
REC: list[tuple[str, str, str, tuple, dict]] = []
_cur = {"stage": ""}
SHOWN_SRC: dict[str, list] = {}
SHOWN_PROG: dict[str, list] = {}
_ORIG_UI = {n: getattr(ui, n) for n in TASKS + ("show_source", "show_ir")}
_ORIG_NEED = mk.need


def _record(kind, inst, name, a, kw):
    REC.append((_cur["stage"], kind, name, a, kw))


def _choice(inst, name, items, **kw):
    _record("choice_task", inst, name, (items,), kw)
    return True


def _prediction(inst, name, items, reveal=None, **kw):
    _record("prediction_task", inst, name, (items,), kw)
    if reveal is not None:
        reveal()
    return True


def _arrange(inst, name, items, expected, **kw):
    _record("arrange_task", inst, name, (items, expected), kw)
    return True


def _grid(inst, name, rows, cols, truth, **kw):
    _record("grid_task", inst, name, (rows, cols, truth), kw)
    return True


def _fact_table(inst, name, rows, options, truth, **kw):
    _record("fact_table_task", inst, name, (rows, options, truth), kw)
    return True


def _machine(inst, name, items, goal, **kw):
    _record("machine_task", inst, name, (items,), {"goal": goal, **kw})
    sess = ui.fold_machine(items, [("run",)], memory=kw.get("memory"), registers=kw.get("registers"), inputs=kw.get("inputs", ()))
    ui.show_asm(items, "Program")
    ui.show_state(sess.state, last=sess.last)
    if kw.get("show") is not None:
        kw["show"](sess)
    return True, sess


def _assemble(inst, name, goal, **kw):
    _record("assemble_task", inst, name, (), {"goal": goal, **kw})
    ref = tuple(kw.get("reference") or ())
    assert ref, f"stage {_cur['stage']}: an assemble task must carry an audit-only reference listing"
    ui.show_asm(ref, "Your program")
    if kw.get("show") is not None:
        kw["show"](ref, ui.MC.execute(list(ref), memory=kw.get("memory")))
    return True, ref


def _repair(inst, name, cid, **kw):
    _record("repair_task", inst, name, (cid,), kw)
    cfg = CS.Config()
    if kw.get("show") is not None:
        kw["show"](cfg, CS.verify(cid, cfg), CS.regression(cid, cfg))
    return True, cfg


for _n, _f in (("choice_task", _choice), ("prediction_task", _prediction), ("arrange_task", _arrange), ("grid_task", _grid), ("fact_table_task", _fact_table), ("machine_task", _machine),
               ("assemble_task", _assemble), ("repair_task", _repair)):
    setattr(ui, _n, _f)
mk.need = lambda ctx, stages: True


_orig_show_source, _orig_show_ir = ui.show_source, ui.show_ir


def _show_source(source, title="SOURCE"):
    SHOWN_SRC.setdefault(_cur["stage"], []).append(source)
    return _orig_show_source(source, title)


def _show_ir(program, title="ForgeIR", marks=None):
    SHOWN_PROG.setdefault(_cur["stage"], []).append((title, program))
    return _orig_show_ir(program, title, marks)


ui.show_source, ui.show_ir = _show_source, _show_ir


def restore() -> None:
    """Put the real task functions and listings back (the harvest answers every task as solved; an interaction test needs the real ones)."""
    for n, f in _ORIG_UI.items():
        setattr(ui, n, f)
    mk.need = _ORIG_NEED


def modes_of(mission: int) -> list[str]:
    return list(importlib.import_module("components.compiler_construction." + MISSIONS[mission]).MODES)


def _app() -> None:
    import importlib
    import streamlit as st
    mod = importlib.import_module("components.compiler_construction." + st.session_state["_mod"])
    mod.render({"mode": st.session_state["_mode"], "instance_id": st.session_state["_inst"]})


def render_stage(mission: int, k: int, mode: str, case_id: str = "CASE-A", root: dict | None = None):
    """Render stage k of mission `mission` in a fresh AppTest with every task answered as solved. The capstone's opened case is seeded into the session."""
    REC.clear()
    stage = f"14.{mission}.{k}"
    _cur["stage"] = stage
    SHOWN_SRC.pop(stage, None)
    SHOWN_PROG.pop(stage, None)
    at = AppTest.from_function(_app, default_timeout=120)
    inst = f"CC-14.{mission}_{k - 1}"
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = MISSIONS[mission], mode, inst
    base = dict(root) if root is not None else {}
    if mission == 8:
        base.setdefault("CC-14.8_cases", {})["active"] = case_id
        base["CC-14.8_cases"].setdefault("probes", {})[case_id] = ["storage", "selection", "branch", "registers"]
        base.setdefault("CC-14.8_9", {})[f"repair_{case_id}"] = {"repairs": [(CS.case(case_id).layer, CS.FIX)], "solved": True}
    at.session_state["cc_arc14_state"] = base
    at.run()
    assert not at.exception, (stage, [e.message for e in at.exception])
    return at


def harvest(only: set[int] | None = None, case_id: str = "CASE-A") -> dict[str, list[tuple[str, str, tuple, dict]]]:
    out: dict[str, list] = {}
    for m in range(1, 9):
        if only is not None and m not in only:
            continue
        for k, mode in enumerate(modes_of(m), 1):
            render_stage(m, k, mode, case_id)
            out[f"14.{m}.{k}"] = [(kind, name, a, kw) for (_, kind, name, a, kw) in REC]
    return out


if __name__ == "__main__":
    only = {int(x) for x in sys.argv[1].split(",")} if len(sys.argv) > 1 and sys.argv[1] else None
    h = harvest(only)
    for stage, recs in h.items():
        print(stage, [(k, n) for k, n, _, _ in recs])
    print(f"{len(h)} stages rendered")
