"""Harvest every graded task of all 96 Arc 12 interactive stages by rendering each stage through the real component while the shared task functions are RECORDED. Used by the answer-key
audit and the integration driver (and, run as a script, to DUMP what every stage configures for review).

No stage builder is asked for its own answer here: this module only captures what each stage configured. Stages whose graded work is an INTERACTIVE session (a workbench, a hand edit, a
counterexample search, a pass order, a machine run) need that work to have been done first; `stage_state` states, per stage, the session a learner would have produced (built here from the
real optimizer, not typed IR), so the stage renders in its post-goal state.
"""

from __future__ import annotations

import importlib
import sys
from dataclasses import replace

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_fixtures as F
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction import cc_arc12_ui as ui

MISSIONS = {1: "cc_arc12_m1_redundant_workbench", 2: "cc_arc12_m2_compute_before_runtime", 3: "cc_arc12_m3_pass_the_value_along", 4: "cc_arc12_m4_simplify_without_lying", 5: "cc_arc12_m5_collapse_the_path",
            6: "cc_arc12_m6_when_optimization_goes_wrong", 7: "cc_arc12_m7_build_the_optimizer", 8: "cc_arc12_m8_capstone"}
TASKS = ("choice_task", "prediction_task", "arrange_task", "grid_task", "machine_goal_task", "workbench_task", "edit_task", "counterexample_task", "pass_order_task", "run_pair_task")
REC: list[tuple[str, str, str, tuple, dict]] = []
_cur = {"stage": ""}
_orig = {n: getattr(ui, n) for n in TASKS}
SHOWN_SRC: dict[str, list[str]] = {}
SHOWN_PROG: dict[str, list] = {}
_orig_show_source, _orig_show_program = ui.show_source, ui.show_program


def _wrap(kind):
    fn = _orig[kind]

    def w(inst, name, *a, **kw):
        REC.append((_cur["stage"], kind, name, a, kw))
        return fn(inst, name, *a, **kw)
    return w


for _n in _orig:
    setattr(ui, _n, _wrap(_n))


def _show_source(source, title="SOURCE"):
    SHOWN_SRC.setdefault(_cur["stage"], []).append(source)
    return _orig_show_source(source, title)


def _show_program(program, title="ForgeIR", marks=None):
    SHOWN_PROG.setdefault(_cur["stage"], []).append((title, program))
    return _orig_show_program(program, title, marks)


ui.show_source, ui.show_program = _show_source, _show_program


# ------------------------------------------------------------------------------------------------ the sessions a learner has when a stage is reached
def _acts(program, order):
    return [("apply", s.rule_id, s.index, s.aux) for s in O.optimize(program, order=order).steps]


def _lit(program, text):
    return next(n for n, i in enumerate(program.instructions) if i.text() == text)


def _fix(inj, program):
    return {"versions": [inj.candidate, program], "log": [{"edit": "restored the original instruction", "before": "x", "after": "y", "valid": "VALID", "behavior": "EQUIVALENT"}], "solved": True}


def stage_state(m: int, k: int, solved: bool) -> dict:
    """{task name: session state} for stage k of mission m. `solved` marks the sessions solved (used for PREREQUISITE stages); the stage under test gets solved=False and reaches its goal on render."""
    P = F.program_of
    S = {"solved": solved}
    wb = lambda prog, order: {"wb": {"actions": _acts(prog, order), "solved": solved}}          # noqa: E731
    pair = {"pair": {"ran": [0, 1], "solved": solved}}
    run = {"m": {"actions": [("run", ())], "breakpoints": [], "solved": solved}}
    FOLD, PROP, BR, UN = MD.CONST_FOLD, MD.CONST_PROP, MD.BRANCH_SIMPLIFY, MD.UNREACHABLE_BLOCK
    if m == 1:
        return {4: run, 7: wb(P("redundant_sum"), (FOLD,)), 9: pair}.get(k, {})
    if m == 2:
        if k == 5:
            return wb(P("lit_sum"), (FOLD,))
        if k == 6:
            return wb(P("fold_kinds"), (FOLD,))
        if k == 8:
            return wb(P("fold_mix"), (FOLD,))
        if k == 11:
            p = P("new_expr")
            return {"edit": {"versions": [p, O.optimize(p, order=(FOLD,)).final], "log": [], "solved": solved}}
        return {}
    if m == 3:
        if k == 6:
            return wb(P("calc"), (PROP,))
        if k == 8:
            return wb(P("prop_write"), (PROP,))
        if k == 9:
            return pair
        if k == 11:
            inj = FL.enumerate_injections(P("copy_changed"), (FL.STALE_COPY,))[0]
            i = _lit(inj.baseline, "CONST t6, 9")
            return {"cex": {"tries": [(i, 5), (i, 3)], "solved": solved}}
        return {}
    if m == 4:
        if k == 6:
            inj = FL.enumerate_injections(P("alg_trap"), (FL.DIV_SELF_UNPROVEN,))[0]
            i = _lit(inj.baseline, "CONST t0, 4")
            return {"cex": {"tries": [(i, 0), (i, 4)], "solved": solved}}
        if k == 10:
            return wb(P("alg_join"), (MD.ALG_ADD_ZERO, MD.ALG_MUL_ONE))
        return {}
    if m == 5:
        p = P("branch_known")
        if k == 4:
            return wb(p, (BR,))
        if k == 7:
            start = O.optimize(p, order=(BR,)).final
            return {"wb": {"actions": _acts(start, (UN,)), "solved": solved}}
        if k == 9:
            inj = next(i for i in FL.enumerate_injections(p, (FL.REMOVE_REFERENCED_LABEL,)))
            return {"fix": _fix(inj, p) | {"solved": solved}}
        if k == 10:
            return pair
        return {}
    if m == 6:
        inj = FL.enumerate_injections(P("inc_update"), (FL.STALE_PROPAGATION,))[0]
        if k == 7:
            i = _lit(inj.baseline, "CONST t1, 2")
            return {"cex": {"tries": [(i, 0), (i, 2)], "solved": solved}}
        if k == 9:
            return {"fix": _fix(inj, inj.baseline) | {"solved": solved}}
        if k == 10:
            return pair
        return {}
    if m == 7:
        p = P("pipe_demo")
        if k == 5:
            return {"wb": {"actions": [("apply", PROP, 4, 1)], "solved": solved}}
        if k in (7, 8):
            return run
        if k == 12:
            return {"pipe": {"order": list(MD.PASS_ORDER), "ran": list(MD.PASS_ORDER), "solved": False}}
        return {}
    return {}


def capstone_root(k: int, case_id: str) -> dict:
    """State the real learner has when arriving at capstone stage k: the opened case, solved earlier stages and (from stage 10) the approval or the verified repair."""
    b = FL.build_case(case_id)
    res = FL.case_result(b)
    root: dict = {}
    mid = "CC-12.8"
    for stage in range(1, k):
        st_ = root.setdefault(f"{mid}_{stage - 1}", {})
        if stage == 1:
            st_["case"] = {"case_id": case_id}
        if stage == 6:
            st_["m"] = {"actions": [("run", ())], "breakpoints": [], "solved": True}
        if stage == 10:
            if res.accepted:
                st_["approval"] = {"solved": True}
            else:
                st_["fix"] = {"versions": [b.candidate, b.baseline], "log": [{"edit": "restored the original instruction", "before": "x", "after": "y", "valid": "VALID", "behavior": "EQUIVALENT"}], "solved": True}
        st_["x"] = {"solved": True, "verdict": None, "fails": 0, "last_failed": None}
    return root


def capstone_own(k: int, case_id: str) -> dict:
    """The session a learner has done IN capstone stage k itself (machine run, hand repair), so the stage reaches its goal on render. The approval is a button the driver presses."""
    b = FL.build_case(case_id)
    if k == 6:
        return {"m": {"actions": [("run", ())], "breakpoints": [], "solved": False}}
    if k == 10 and not FL.case_result(b).accepted:
        return {"fix": {"versions": [b.candidate, b.baseline], "log": [{"edit": "restored the original instruction", "before": "x", "after": "y", "valid": "VALID", "behavior": "EQUIVALENT"}], "solved": False}}
    return {}


def mission_root(m: int, k: int) -> dict:
    """Prerequisite state for stage k: every EARLIER stage of the mission, solved (sessions rebuilt from the real optimizer)."""
    root: dict = {}
    for j in range(1, k):
        e = dict(stage_state(m, j, True))
        e["x"] = {"solved": True, "verdict": None, "fails": 0, "last_failed": None}
        root[f"CC-12.{m}_{j - 1}"] = e
    return root


def modes_of(mission: int) -> list[str]:
    return list(importlib.import_module("components.compiler_construction." + MISSIONS[mission]).MODES)


def _app() -> None:
    import importlib
    import streamlit as st
    mod = importlib.import_module("components.compiler_construction." + st.session_state["_mod"])
    mod.render({"mode": st.session_state["_mode"], "instance_id": st.session_state["_inst"]})


def render_stage(mission: int, k: int, mode: str, root: dict | None = None, case_id: str = "prop_write", own_work: bool = True):
    """Render stage k of mission `mission` in a fresh AppTest with the learner's prerequisite state (or `root`, a complete cc_arc12_state)."""
    REC.clear()
    stage = f"12.{mission}.{k}"
    _cur["stage"] = stage
    SHOWN_SRC.pop(stage, None)
    SHOWN_PROG.pop(stage, None)
    at = AppTest.from_function(_app, default_timeout=120)
    inst = f"CC-12.{mission}_{k - 1}"
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = MISSIONS[mission], mode, inst
    base = root if root is not None else (capstone_root(k, case_id) if mission == 8 else mission_root(mission, k))
    own = (stage_state(mission, k, False) if mission != 8 else capstone_own(k, case_id)) if own_work else {}
    base = {**base, inst: {**base.get(inst, {}), **own}} if own else base
    at.session_state["cc_arc12_state"] = base
    at.run()
    assert not at.exception, (stage, at.exception)
    return at


def harvest(only: set[int] | None = None, case_id: str = "prop_write") -> dict[str, list[tuple[str, str, tuple, dict]]]:
    out: dict[str, list] = {}
    for m in range(1, 9):
        if only is not None and m not in only:
            continue
        for k, mode in enumerate(modes_of(m), 1):
            render_stage(m, k, mode, case_id=case_id)
            out[f"12.{m}.{k}"] = [(kind, name, a, kw) for (_, kind, name, a, kw) in REC]
    return out


def describe(kind: str, name: str, a: tuple, kw: dict) -> list[str]:
    lines = []
    if kind == "choice_task":
        for k, it in enumerate(a[0], 1):
            lines.append(f"    [{name}#{k}] {it.label}\n        -> {it.correct!r}   (of {len(it.options)})")
    elif kind == "prediction_task":
        for k, it in enumerate(a[0], 1):
            lines.append(f"    [{name}#{k}] PREDICT {it.label}\n        -> {it.actual!r}   (of {len(it.options)})")
    elif kind == "arrange_task":
        lines.append(f"    [{name}] ARRANGE {len(a[1])} steps")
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
        print(stage, "SRC:", [x.replace(chr(10), " / ")[:40] for x in SHOWN_SRC.get(stage, [])], "PROG:", [t for t, _ in SHOWN_PROG.get(stage, [])])
        for kind, name, a, kw in tasks:
            for line in describe(kind, name, a, kw):
                print(line)
