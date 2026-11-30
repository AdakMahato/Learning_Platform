"""Harvest every graded task of all 96 Arc 11 interactive stages by rendering each stage through the real component while the shared task functions are RECORDED.
Used by the independent answer-key audit (and, run as a script, to DUMP what every stage configures for review).

No stage builder is asked for its own answer here: this module only captures what the stage configured and what the learner was shown.

Machine stages (Step / Run / Reset sessions) need the learner to have operated the machine before their graded items appear; `PREFILL` states, per stage, the machine
actions a learner would have taken (written by hand from each stage's goal), so the harvest renders the stage in its post-goal state.
"""

from __future__ import annotations

import importlib
import sys

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc11_ui as ui

MISSIONS = {1: "cc_arc11_m1_first_step", 2: "cc_arc11_m2_read_decode_act", 3: "cc_arc11_m3_state_change", 4: "cc_arc11_m4_where_execution_goes", 5: "cc_arc11_m5_one_branch_one_path",
            6: "cc_arc11_m6_when_execution_fails", 7: "cc_arc11_m7_whole_machine", 8: "cc_arc11_m8_capstone"}
TASKS = ("choice_task", "prediction_task", "arrange_task", "sequence_task", "grid_task", "snapshot_task", "machine_goal_task", "machine_repair_task")

REC: list[tuple[str, str, str, tuple, dict]] = []
_cur = {"stage": ""}
_orig = {n: getattr(ui, n) for n in TASKS}
SHOWN_SRC: dict[str, list[str]] = {}
SHOWN_PROG: dict[str, list] = {}
_orig_show_source, _orig_show_program = ui.show_source, ui.show_program

# stage -> {session name: [actions]} a learner would have taken to reach the stage's goal (HAND, from each stage's stated goal)
PREFILL: dict[str, dict[str, list]] = {
    "11.1.5": {"m": [("step",)]}, "11.1.6": {"m": [("step",), ("step",)]}, "11.1.9": {"m": [("run", ())]},
    "11.2.2": {"m": [("step",)]}, "11.2.3": {"m": [("step",)] * 5}, "11.2.4": {"m": [("step",)] * 8}, "11.2.10": {"m": [("step",)] * 6},
    "11.3.11": {"m": [("run", ()), ("reset",), ("run", ())]},
    "11.4.5": {"m": [("step",)] * 2},
    "11.5.2": {"m": {"actions": [("run", (5,))], "breakpoints": [5]}}, "11.5.4": {"m": [("step",)] * 6},
    "11.5.9": {"m": {"actions": [("run", (5,)), ("set_temp", "t3", False), ("run", (5,))], "breakpoints": [5]}},
    "11.5.11": {"m": [("run", ())]},
    "11.6.3": {"m": [("run", ())]}, "11.6.4": {"m": [("set_pc", 9), ("step",)]}, "11.6.5": {"m": [("run", ())]}, "11.6.6": {"m": [("run", ())]}, "11.6.7": {"m": [("run", ())]}, "11.6.8": {"m": [("run", ())]},
    "11.7.5": {"m": [("step",)] * 7}, "11.7.6": {"m": {"actions": [("run", (13,))], "breakpoints": [13]}}, "11.7.10": {"m": [("run", ()), ("reset",), ("run", ())]},
}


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


def _show_program(program, title="ForgeIR (Arc 9)", marks=None):
    SHOWN_PROG.setdefault(_cur["stage"], []).append((title, program))
    return _orig_show_program(program, title, marks)


ui.show_source, ui.show_program = _show_source, _show_program


def capstone_prefill(k: int, case_id: str = "control_flow") -> dict:
    """State the real learner would have when arriving at capstone stage k: the opened case, solved earlier stages and (from stage 10) a verified repair."""
    from components.compiler_construction import cc_arc11_faults as FL
    canon, bad = FL.build_case(case_id)
    edit = FL.repair_edit(case_id)
    from components.compiler_construction import cc_arc11_program as PR
    repaired = PR.edit(bad, edit)
    root: dict = {}
    mid = "CC-11.8"
    for stage in range(1, k):
        st_ = root.setdefault(f"{mid}_{stage - 1}", {})
        if stage == 1:
            st_["case"] = {"case_id": case_id}
        if stage == 9:
            st_["fix"] = {"versions": [bad, repaired], "log": [{"edit": edit.describe(), "before": "x", "after": "y", "status_before": "FAULTED", "status_after": "HALTED", "verified": True,
                                                                  "output_after": [], "evidence": {"before_text": [], "after_text": []}}], "solved": True}
        st_["x"] = {"solved": True, "verdict": None, "fails": 0, "last_failed": None}
    return root


def replay_prefill() -> dict:
    """State a learner has when arriving at 11.6.11: the solved repair of 11.6.10 (their repaired program is the canonical one)."""
    from components.compiler_construction import cc_arc11_faults as FL
    from components.compiler_construction import cc_arc11_program as PR
    canon, bad = FL.build_case("uninitialized")
    repaired = PR.edit(bad, FL.repair_edit("uninitialized"))
    return {"CC-11.6_9": {"fix": {"versions": [bad, repaired], "log": [], "solved": True}}}


def modes_of(mission: int) -> list[str]:
    return list(importlib.import_module("components.compiler_construction." + MISSIONS[mission]).MODES)


def _app() -> None:
    import importlib
    import streamlit as st
    mod = importlib.import_module("components.compiler_construction." + st.session_state["_mod"])
    mod.render({"mode": st.session_state["_mode"], "instance_id": st.session_state["_inst"]})


def render_stage(mission: int, k: int, mode: str, prefill: dict | None = None, root: dict | None = None):
    """Render stage k of mission `mission` in a fresh AppTest. `prefill` = {session name: [actions]} for machine stages; `root` = a complete cc_arc11_state (capstone)."""
    REC.clear()
    stage = f"11.{mission}.{k}"
    _cur["stage"] = stage
    SHOWN_SRC.pop(stage, None)
    SHOWN_PROG.pop(stage, None)
    at = AppTest.from_function(_app, default_timeout=90)
    inst = f"CC-11.{mission}_{k - 1}"
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = MISSIONS[mission], mode, inst
    pf = PREFILL.get(stage) if prefill is None else prefill
    if root is not None:
        at.session_state["cc_arc11_state"] = root
    elif pf:
        at.session_state["cc_arc11_state"] = {inst: {name: ({"actions": list(v), "breakpoints": [], "solved": False} if isinstance(v, (list, tuple)) else {"actions": list(v["actions"]), "breakpoints": list(v.get("breakpoints", [])),
                                                                "solved": False}) for name, v in pf.items()}}
    at.run()
    assert not at.exception, (stage, at.exception)
    return at


def harvest(only: set[int] | None = None) -> dict[str, list[tuple[str, str, tuple, dict]]]:
    out: dict[str, list] = {}
    for m in range(1, 9):
        if only is not None and m not in only:
            continue
        for k, mode in enumerate(modes_of(m), 1):
            render_stage(m, k, mode, root=capstone_prefill(k) if (m == 8 and k >= 2) else (replay_prefill() if (m, k) == (6, 11) else None))
            out[f"11.{m}.{k}"] = [(kind, name, a, kw) for (_, kind, name, a, kw) in REC]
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
        lines.append(f"    [{name}] ARRANGE {a[1]}")
    elif kind == "sequence_task":
        lines.append(f"    [{name}] SEQUENCE {a[1]}")
    elif kind == "grid_task":
        lines.append(f"    [{name}] GRID rows={[r for r, _ in a[0]]} cols={[c for c, _, _ in a[1]]}")
    elif kind == "snapshot_task":
        lines.append(f"    [{name}] SNAPSHOT pc={a[1].pc} status={a[1].status} storage={dict(a[1].storage)} temps={dict(a[1].temps)} output={list(a[1].output_text())}")
    elif kind == "machine_goal_task":
        lines.append(f"    [{name}] MACHINE GOAL {kw.get('goal_text')}")
    elif kind == "machine_repair_task":
        lines.append(f"    [{name}] MACHINE REPAIR")
    return lines


if __name__ == "__main__":
    if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    only = {int(x) for x in sys.argv[1].split(",")} if len(sys.argv) > 1 else None
    data = harvest(only)
    for stage, tasks in data.items():
        print(stage, "SRC:", [x.replace(chr(10), " / ")[:50] for x in SHOWN_SRC.get(stage, [])], "PROG:", [t for t, _ in SHOWN_PROG.get(stage, [])])
        for kind, name, a, kw in tasks:
            for line in describe(kind, name, a, kw):
                print(line)
