"""Harvest every graded task of all 96 Arc 13 interactive stages by rendering each stage through the real component while the shared task functions are RECORDED and answered as SOLVED (so everything a
stage shows AFTER its task - reveals, follow-up items, forge hand-offs - also renders). Used by the answer-key audit, the content audits and the integration driver (and, run as a script, to DUMP what
every stage configures for review).

No stage builder is asked for its own answer here: this module only captures what each stage configured. A stage whose later work builds on an earlier stage's own work (the capstone's opened case, a
learner's solver session) gets the state a learner would have produced, built from the real engine.
"""

from __future__ import annotations

import importlib
import sys

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction import cc_arc13_mission_kit as mk
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction import cc_arc13_ui as ui

MISSIONS = {1: "cc_arc13_m1_missing_information", 2: "cc_arc13_m2_who_could_have_written", 3: "cc_arc13_m3_what_still_needed", 4: "cc_arc13_m4_when_paths_meet", 5: "cc_arc13_m5_how_facts_travel",
            6: "cc_arc13_m6_worklist_machine", 7: "cc_arc13_m7_analysis_becomes_optimization", 8: "cc_arc13_m8_capstone"}
TASKS = ("choice_task", "prediction_task", "arrange_task", "grid_task", "fact_table_task", "solver_task", "repair_task", "use_edit_task", "decision_task")
REC: list[tuple[str, str, str, tuple, dict]] = []
_cur = {"stage": ""}
SHOWN_SRC: dict[str, list] = {}
SHOWN_PROG: dict[str, list] = {}
_orig_show_source, _orig_show_program = ui.show_source, ui.show_program
_ORIG_UI = {n: getattr(ui, n) for n in TASKS + ("show_source", "show_program", "show_blocks")}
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


def _solver(inst, name, program, kind, goal, **kw):
    _record("solver_task", inst, name, (program, kind), {"goal": goal, **kw})
    sess = ui.fold_solver(program, kind, [("run",)], vars_policy=kw.get("vars_policy", MD.VARS_SYMBOLS), boundary=kw.get("boundary"), policy=kw.get("policy", ui.A.FAITHFUL))
    if kw.get("show") is not None:
        kw["show"](sess)
    return True, sess


def _repair(inst, name, fb, **kw):
    _record("repair_task", inst, name, (fb,), kw)
    fix = FL.FIX_OF[fb.fault]
    if kw.get("show") is not None:
        res = FL.repaired_result(fb, (fix,))
        kw["show"](res, ui.A.validate(fb.program, res))
    return True, (fix,)


def _use_edit(inst, name, program, goal, **kw):
    _record("use_edit_task", inst, name, (program,), {"goal": goal, **kw})
    edited = None
    for sid, _ in kw["symbols"]:
        for pos in range(len(program) + 1):
            cand = ui.fold_use_edits(program, [(pos, sid)])
            if goal(program, cand):
                edited = cand
                break
        if edited is not None:
            break
    if edited is None:
        edited = ui.fold_use_edits(program, [(len(program) - 1, kw["symbols"][0][0])])
    if kw.get("show") is not None:
        kw["show"](program, edited)
    return True, edited


def _decision(inst, name, program, rd, lv, goal, **kw):
    _record("decision_task", inst, name, (program, rd, lv), {"goal": goal, **kw})
    from components.compiler_construction import cc_arc13_decisions as D
    jds = [D.judge(program, rule, i, rd if rule == D.GLOBAL_CONST else lv) for rule, i in ui.decision_options(program).values()]
    pick = next((j for j in jds if goal([j])), jds[0])
    if kw.get("show") is not None:
        kw["show"](pick)
    return True, [pick]


for _n, _f in (("choice_task", _choice), ("prediction_task", _prediction), ("arrange_task", _arrange), ("grid_task", _grid), ("fact_table_task", _fact_table), ("solver_task", _solver),
               ("repair_task", _repair), ("use_edit_task", _use_edit), ("decision_task", _decision)):
    setattr(ui, _n, _f)
mk.need = lambda ctx, stages: True


def _show_source(source, title="SOURCE"):
    SHOWN_SRC.setdefault(_cur["stage"], []).append(source)
    return _orig_show_source(source, title)


def _show_program(program, title="ForgeIR", marks=None):
    SHOWN_PROG.setdefault(_cur["stage"], []).append((title, program))
    return _orig_show_program(program, title, marks)


_orig_show_blocks = ui.show_blocks


def _show_blocks(program, title="Control-flow graph (blocks and edges)"):
    SHOWN_PROG.setdefault(_cur["stage"], []).append((title, program))
    return _orig_show_blocks(program, title)


ui.show_source, ui.show_program, ui.show_blocks = _show_source, _show_program, _show_blocks


from components.compiler_construction import cc_arc13_visuals as _V  # noqa: E402
from components.compiler_construction.cc_arc11_model import ExecutionProgram  # noqa: E402


_ORIG_V = {n: getattr(_V, n) for n in ("program_fact_map", "defuse_ledger", "reaching_flow", "gen_kill_lens", "live_value_radar", "merge_junction_view", "direction_compass", "analysis_bridge",
                                       "fixed_point_timeline", "analysis_diff_view", "review_dossier")}


def _wrap_visual(fn):
    def w(*a, **kw):
        prog = kw.get("program") or next((x for x in a[1:3] if isinstance(x, ExecutionProgram)), None)
        if prog is not None:
            SHOWN_PROG.setdefault(_cur["stage"], []).append((fn.__name__, prog))
        return fn(*a, **kw)
    w.__name__ = fn.__name__
    return w


for _vn in ("program_fact_map", "defuse_ledger", "reaching_flow", "gen_kill_lens", "live_value_radar", "merge_junction_view", "direction_compass", "analysis_bridge", "fixed_point_timeline",
            "analysis_diff_view", "review_dossier"):
    setattr(_V, _vn, _wrap_visual(getattr(_V, _vn)))


def restore() -> None:
    """Put the real task functions, listings and visuals back (the harvest answers every task as solved; an interaction test needs the real ones)."""
    for n, f in _ORIG_UI.items():
        setattr(ui, n, f)
    mk.need = _ORIG_NEED
    for n, f in _ORIG_V.items():
        setattr(_V, n, f)


def modes_of(mission: int) -> list[str]:
    return list(importlib.import_module("components.compiler_construction." + MISSIONS[mission]).MODES)


def _app() -> None:
    import importlib
    import streamlit as st
    mod = importlib.import_module("components.compiler_construction." + st.session_state["_mod"])
    mod.render({"mode": st.session_state["_mode"], "instance_id": st.session_state["_inst"]})


def render_stage(mission: int, k: int, mode: str, case_id: str = "correct_rd", root: dict | None = None):
    """Render stage k of mission `mission` in a fresh AppTest with every task answered as solved. The capstone's opened case (stage 1) is seeded into the session."""
    REC.clear()
    stage = f"13.{mission}.{k}"
    _cur["stage"] = stage
    SHOWN_SRC.pop(stage, None)
    SHOWN_PROG.pop(stage, None)
    at = AppTest.from_function(_app, default_timeout=120)
    inst = f"CC-13.{mission}_{k - 1}"
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = MISSIONS[mission], mode, inst
    base = dict(root) if root is not None else {}
    if mission == 8:
        from components.compiler_construction import cc_arc13_m8_capstone as m8
        base.setdefault("CC-13.8_0", {})["case"] = {"case_id": case_id}
        b = FL.build_case(case_id)
        st9 = base.setdefault("CC-13.8_8", {})
        st9["action"] = {"choice": m8._correct_action(b), "solved": True}
        if b.fault is not None:
            st9["fix"] = {"fixes": [FL.FIX_OF[b.fault.fault]], "solved": True, "log": []}
    at.session_state["cc_arc13_state"] = base
    at.run()
    assert not at.exception, (stage, [e.message for e in at.exception])
    return at


def harvest(only: set[int] | None = None, case_id: str = "correct_rd") -> dict[str, list[tuple[str, str, tuple, dict]]]:
    out: dict[str, list] = {}
    for m in range(1, 9):
        if only is not None and m not in only:
            continue
        for k, mode in enumerate(modes_of(m), 1):
            render_stage(m, k, mode, case_id=case_id)
            out[f"13.{m}.{k}"] = [(kind, name, a, kw) for (_, kind, name, a, kw) in REC]
    return out


def describe(kind: str, name: str, a: tuple, kw: dict) -> list[str]:
    lines = []
    if kind == "choice_task":
        for k, it in enumerate(a[0], 1):
            lines.append(f"    [{name}#{k}] {it.label}\n        -> {it.correct!r}   (of {len(it.options)})")
    elif kind == "prediction_task":
        for k, it in enumerate(a[0], 1):
            lines.append(f"    [{name}#{k}] PREDICT {it.label}\n        -> {it.actual!r}   (of {len(it.options)})")
    elif kind == "fact_table_task":
        for rid, label in a[0]:
            lines.append(f"    [{name}:{rid}] SET {label}\n        -> {sorted(a[2][rid])}")
    elif kind == "arrange_task":
        lines.append(f"    [{name}] ARRANGE {len(a[0])} steps")
    elif kind == "grid_task":
        lines.append(f"    [{name}] GRID rows={[r for r, _ in a[0]]} cols={[c for c, _, _ in a[1]]}")
    else:
        lines.append(f"    [{name}] {kind.upper()} {kw.get('goal_text', '')}")
    return lines


if __name__ == "__main__":
    if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    only = {int(x) for x in sys.argv[1].split(",")} if len(sys.argv) > 1 else None
    data = harvest(only)
    for stage, tasks in data.items():
        print(stage, "SRC:", [x.replace(chr(10), " / ")[:40] for x in SHOWN_SRC.get(stage, []) if x], "PROG:", [t for t, _ in SHOWN_PROG.get(stage, [])])
        for kind, name, a, kw in tasks:
            for line in describe(kind, name, a, kw):
                print(line)
