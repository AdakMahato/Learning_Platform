"""Learner-flow player for the Arc 9-16 tests (test support; AppTest drivers need `.run()`): solves the genuine interaction each stage asks for through its real widgets and presses Next
only when the real Mission Engine enables it."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.cognitive_computing.aster_testkit import click_next, stage_index
from components.cognitive_computing.test_arc9_16_support import arc_api, fill_gate, sheet
from core.mission_loader import load_mission


def live_journal(at: AppTest, n: int) -> dict:
    key = f"cc{n}_labbook_store"
    return at.session_state[key] if key in at.session_state else arc_api(n).journal.default_journal()


def explore(at: AppTest, iid: str) -> None:
    """Change the first available control of an ungated opener to two different values (the opener completes after two distinct values were seen)."""
    for kind in ("slider", "radio", "selectbox", "number_input", "multiselect", "checkbox"):
        for w in list(getattr(at, kind)):
            if not w.key or not w.key.startswith(iid) or "calc" in w.key or w.disabled:
                continue
            if kind == "slider":
                w.set_value(w.min)
                at.run()
                getattr(at, kind)(key=w.key).set_value(w.max)
                at.run()
                return
            if kind in ("radio", "selectbox"):
                opts = list(w.options)
                if len(opts) >= 2:
                    w.set_value(opts[1])
                    at.run()
                    getattr(at, kind)(key=w.key).set_value(opts[0])
                    at.run()
                    return
    for w in list(at.multiselect):
        if w.key and w.key.startswith(iid) and not w.disabled and len(w.options) >= 2:
            w.set_value([w.options[0]])
            at.run()
            at.multiselect(key=w.key).set_value([w.options[0], w.options[1]])
            at.run()
            return
    for w in list(at.checkbox):
        if w.key and w.key.startswith(iid) and not w.disabled:
            w.set_value(not w.value)
            at.run()
            at.checkbox(key=w.key).set_value(w.value is False)
            at.run()
            return
    raise AssertionError(f"no control found to explore in {iid}")


def solve_stage(at: AppTest, n: int, mid: str, idx: int) -> dict:
    stage = load_mission("cognitive_computing", mid).stages[idx]
    if stage["type"] != "visualization":
        return stage
    iid = f"{mid}_{idx}"
    if stage.get("added_in"):                                                  # an added stage is solved by the support of its own gate set and artifact
        if stage.get("component") == "ccdepth_lab":
            from components.cognitive_computing import test_ccdepth_support as depth
            depth.solve_depth_stage(at, iid, stage)
            return stage
        from components.cognitive_computing import test_ccbench_support as bench
        bench.solve_bench_stage(at, iid, stage)
        return stage
    rec = arc_api(n).stage_index[stage["design_id"]]
    if rec["gate"]:
        fill_gate(at, iid, n, rec["gate"], sheet(n, rec["gate"], live_journal(at, n)))
    else:
        explore(at, iid)
    return stage


def play_mission(at: AppTest, n: int, mid: str) -> int:
    stages = load_mission("cognitive_computing", mid).stages
    for idx, stage in enumerate(stages):
        assert stage_index(at, mid) == idx, (mid, idx, stage_index(at, mid))
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        if stage["type"] == "completion":
            return idx
        solve_stage(at, n, mid, idx)
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        click_next(at, mid)
    return len(stages)
