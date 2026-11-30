"""Harvest every graded task of all 96 Arc 10 interactive stages by rendering each stage through the real component while the shared task functions are RECORDED.
Used by the independent answer-key audit (and, with --dump, for reviewing what every stage configures).

No stage builder is asked for its own answer here: this module only captures what the stage configured and what the learner was shown."""

from __future__ import annotations

import importlib
import sys

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc10_ui as ui

MISSIONS = {1: "cc_arc10_m1_home", 2: "cc_arc10_m2_values", 3: "cc_arc10_m3_map", 4: "cc_arc10_m4_scope", 5: "cc_arc10_m5_shadow", 6: "cc_arc10_m6_frame", 7: "cc_arc10_m7_regions",
            8: "cc_arc10_m8_capstone"}
TASKS = ("choice_task", "prediction_task", "arrange_task", "mapping_task", "events_task", "classify_task", "map_repair_task", "life_repair_task", "ir_repair_task")

REC: list[tuple[str, str, str, tuple, dict]] = []
_cur = {"stage": ""}
_orig = {n: getattr(ui, n) for n in TASKS}
SHOWN_SRC: dict[str, list[str]] = {}
SHOWN_IR: dict[str, list] = {}
_orig_show_source, _orig_show_ir = ui.show_source, ui.show_ir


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


def _show_ir(unit, title="ForgeIR (Arc 9)", marks=None):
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
    """State the real learner would have when arriving at capstone stage k (their solved placements = the canonical layout; events solved)."""
    from components.compiler_construction import cc_arc10_profile as RP
    from components.compiler_construction import cc_arc10_fixtures as F
    rt = RP.build_runtime(F.source_of(F.CAPSTONE))
    root: dict = {}
    solved = lambda extra=None: {"solved": True, "verdict": None, "fails": 0, "last_failed": None, **(extra or {})}
    mid = "CC-10.8"
    for stage in range(1, k):
        st_ = root.setdefault(f"{mid}_{stage - 1}", {})
        if stage == 3:
            st_["sym"] = solved({"placed": tuple(sorted((o.owner_id, o.location.frame, f"{o.location.kind}{o.location.index}") for o in rt.canonical_map.symbols()))})
        elif stage == 4:
            st_["tmp"] = solved({"placed": tuple(sorted((o.owner_id, o.location.frame, f"{o.location.kind}{o.location.index}") for o in rt.canonical_map.temps()))})
        elif stage == 11:
            st_["fix"] = solved({"versions": [rt.canonical_map], "log": [{"edit": "MOVE S_7 -> F0.slot2", "before": ["SHADOWING_STORAGE_ERROR"], "after": [], "status_before": "INVALID", "status_after": "STORAGE_RECONCILED",
                                                                       "verified": True, "evidence": {"before_text": [], "after_text": []}}]})
        else:
            st_["x"] = solved()
    return root


def render_stage(mission: int, k: int, mode: str):
    REC.clear()
    _cur["stage"] = f"10.{mission}.{k}"
    SHOWN_SRC.pop(_cur["stage"], None)
    SHOWN_IR.pop(_cur["stage"], None)
    at = AppTest.from_function(_app, default_timeout=90)
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = MISSIONS[mission], mode, f"CC-10.{mission}_{k - 1}"
    if mission == 8 and k >= 5:
        at.session_state["cc_arc10_state"] = capstone_prefill(k)
    at.run()
    assert not at.exception, (f"10.{mission}.{k}", at.exception)
    return at


def harvest() -> dict[str, list[tuple[str, str, tuple, dict]]]:
    out: dict[str, list] = {}
    for m in range(1, 9):
        for k, mode in enumerate(modes_of(m), 1):
            render_stage(m, k, mode)
            out[f"10.{m}.{k}"] = [(kind, name, a, kw) for (_, kind, name, a, kw) in REC]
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
    elif kind == "mapping_task":
        contract = a[2] if len(a) > 2 else "valid"
        lines.append(f"    [{name}] MAP ({contract}) owners={list(a[1])}")
    elif kind == "events_task":
        lines.append(f"    [{name}] EVENTS {[(s, k, t) for s, k, t in a[2]]}")
    elif kind == "classify_task":
        lines.append(f"    [{name}] CLASSIFY {a[2]} initial={kw.get('initial')}")
    elif kind == "map_repair_task":
        lines.append(f"    [{name}] MAP REPAIR owner={a[2]} code={a[3]} contract={kw.get('contract')}")
    elif kind == "life_repair_task":
        lines.append(f"    [{name}] LIFETIME REPAIR owner={a[2]} code={a[3]}")
    elif kind == "ir_repair_task":
        lines.append(f"    [{name}] IR REPAIR owner={a[2]} code={a[3]}")
    return lines


if __name__ == "__main__":
    if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    data = harvest()
    for stage, tasks in data.items():
        print(stage, "SRC:", [x.replace(chr(10), " / ")[:60] for x in SHOWN_SRC.get(stage, [])], "IR:", [t for t, _ in SHOWN_IR.get(stage, [])])
        for kind, name, a, kw in tasks:
            for line in describe(kind, name, a, kw):
                print(line)
