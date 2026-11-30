"""Test-support code for Arc 2 (never imported by the learner-facing app). It is named test_arc2_support so the Arc 0 package-hygiene scan treats it as test code,
like the test files. AppTest drivers perform the genuine interaction each Arc 2 stage asks for, using real widget events, plus a complete journal built from the
independent oracle's hand-written gate sheets. Reuses the generic AppTest helpers of the Arc 0 test kit without modifying it."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.cognitive_computing import cc2_gates as G
from components.cognitive_computing import cc2_journal as J
from components.cognitive_computing import cc2_reference as ref
from components.cognitive_computing.aster_testkit import (  # noqa: F401  (re-exported for the tests)
    SHARED_BACKEND, click_next, goto, new_component, new_mission, next_is_disabled, stage_index)
from core.mission_loader import load_mission

CFG = ref.SHEET_CONFIG


def build_complete_journal() -> dict:
    """Drive the pure journal API through the whole arc with the hand-written sheets."""
    j = J.default_journal()
    j, err = J.record_hopfield(j, CFG["memory_set"], CFG["update_schedule"])
    assert err is None
    j, err = J.record_boltzmann(j, CFG["temperature"], CFG["seed"], CFG["sample_count"])
    assert err is None
    for gid in G.GATES:
        j, res = J.record_gate(j, gid, ref.GATE_SHEETS[gid])
        assert res["passed"], (gid, res)
    return j


_DYNAMIC_KINDS = {"d0": "number", "d1": "number", "kind": "single", "p111": "number", "sample": "single", "deterministic": "single", "limit": "single", "evidence": "single", "need": "single"}


def field_kind(gate_id: str, fid: str) -> str:
    for f in G.GATES[gate_id].fields:
        if f.id == fid:
            return f.kind
    return _DYNAMIC_KINDS[fid]


def fill_gate(at: AppTest, iid: str, gate_id: str, answers: dict, submit: bool = True) -> AppTest:
    for fid, value in answers.items():
        kind = field_kind(gate_id, fid)
        key = f"{iid}__{fid}"
        if kind == "single":
            at.radio(key=key).set_value(value)
        elif kind == "multi":
            at.multiselect(key=key).set_value(list(value))
        elif kind == "number":
            at.number_input(key=key).set_value(float(value))
    at.run()
    if submit:
        at.button(key=f"{iid}__check").click().run()
    return at


def _sheet(gate_id: str) -> dict:
    return ref.GATE_SHEETS[gate_id]


def _slide(at: AppTest, key: str, *values) -> None:
    for v in values:
        at.slider(key=key).set_value(v).run()


def _sel(at: AppTest, key: str, *values) -> None:
    for v in values:
        at.selectbox(key=key).set_value(v).run()


def _radio(at: AppTest, key: str, *values) -> None:
    for v in values:
        at.radio(key=key).set_value(v).run()


GATE_VIEWS = {
    ("pattern_recovery", "cue_gate"): "m1_cue", ("pattern_recovery", "hamming"): "m1_hamming", ("pattern_recovery", "predict"): "m1_predict",
    ("weight_matrix", "where"): "m2_where", ("weight_matrix", "encode"): "m2_encode", ("weight_matrix", "hebb"): "m2_hebb", ("weight_matrix", "reconstruct"): "m2_matrix",
    ("hopfield_trace", "predict"): "m3_predict", ("hopfield_trace", "tie"): "m3_tie", ("hopfield_trace", "trace"): "m3_trace",
    ("energy_calculation", "predict"): "m4_predict", ("energy_calculation", "target"): "m4_target", ("energy_calculation", "corrupt"): "m4_corrupt", ("energy_calculation", "calc"): "m4_calc",
    ("failure_explorer", "wrong"): "m5_blame", ("failure_explorer", "spurious"): "m5_spurious", ("failure_explorer", "inverse"): "m5_inverse", ("failure_explorer", "sync"): "m5_sync",
    ("failure_explorer", "diagnose"): "m5_diagnose",
    ("energy_table", "predict"): "m6_predict", ("energy_table", "formula"): "m6_energy", ("distribution", "normalize"): "m6_norm", ("distribution", "table_gate"): "m6_table",
    ("distribution", "predict"): "m7_predict", ("conditional_probability", "guided"): "m7_cond", ("sampling", "interpret"): "m7_interpret",
    ("comparison", "predict"): "m8_predict", ("comparison", "execute"): "m8_run", ("comparison", "compare"): "m8_compare", ("comparison", "limit"): "m8_limit",
    ("dossier", "review"): "m8_dossier", ("commit", "defend"): "m8_defend",
}


def _solve_memory(at: AppTest, iid: str, mode: str, view: str) -> None:
    if (mode, view) in GATE_VIEWS:
        fill_gate(at, iid, GATE_VIEWS[(mode, view)], _sheet(GATE_VIEWS[(mode, view)]))
    elif (mode, view) == ("pattern_recovery", "archive"):
        _radio(at, f"{iid}__idea", "Use the damaged pattern itself to find the closest stored pattern")
    elif (mode, view) == ("pattern_recovery", "inspect"):
        _sel(at, f"{iid}__row", 2, 3)
        _sel(at, f"{iid}__col", 2)
    elif (mode, view) == ("pattern_recovery", "missing"):
        _radio(at, f"{iid}__kind", "Known inactive cell (−1)", "Damaged cell (flipped)", "Unavailable cell (no reading)")
    elif (mode, view) == ("pattern_recovery", "reveal"):
        at.select_slider(key=f"{iid}__n").set_value(0).run()
        at.select_slider(key=f"{iid}__n").set_value(4).run()
    elif (mode, view) == ("weight_matrix", "outer"):
        _sel(at, f"{iid}__i", 1, 3)
        _sel(at, f"{iid}__j", 3, 4)
    elif (mode, view) == ("weight_matrix", "matrix"):
        _sel(at, f"{iid}__i", 1, 3)
        _sel(at, f"{iid}__j", 3)
    elif (mode, view) == ("weight_matrix", "meaning"):
        _radio(at, f"{iid}__pair", "w₂₁ = +0.25 (positive)", "w₂₃ = −0.25 (negative)")
        _sel(at, f"{iid}__s", -1)
    elif (mode, view) == ("weight_matrix", "edit"):
        at.checkbox(key=f"{iid}__u1").set_value(False).run()
    elif (mode, view) == ("hopfield_trace", "load"):
        _radio(at, f"{iid}__first", 2)
    elif (mode, view) == ("hopfield_trace", "field"):
        _sel(at, f"{iid}__unit", 3)
    elif (mode, view) == ("hopfield_trace", "commit"):
        at.button(key=f"{iid}__apply").click().run()
    elif (mode, view) == ("hopfield_trace", "order"):
        _radio(at, f"{iid}__sched", "2134", "1234")
    elif (mode, view) == ("hopfield_trace", "compare"):
        _radio(at, f"{iid}__cue", "The canonical cue", "The second cue (unit 1 damaged)")
    elif (mode, view) == ("failure_explorer", "store"):
        _radio(at, f"{iid}__set", "alpha", "alpha_beta")
    elif (mode, view) == ("failure_explorer", "basins"):
        _radio(at, f"{iid}__set", "alpha_beta")
        _radio(at, f"{iid}__order", "forward", "reverse")
    elif (mode, view) == ("failure_explorer", "capacity"):
        _radio(at, f"{iid}__set", "alpha", "alpha_beta", "alpha_beta_gamma")
    else:
        raise AssertionError((mode, view))


def _solve_energy(at: AppTest, iid: str, mode: str, view: str) -> None:
    if (mode, view) in GATE_VIEWS:
        fill_gate(at, iid, GATE_VIEWS[(mode, view)], _sheet(GATE_VIEWS[(mode, view)]))
    elif (mode, view) == ("energy_calculation", "define"):
        _sel(at, f"{iid}__s", "+−−−", "−−−−", "++−−")
    elif (mode, view) == ("energy_trace", "before_after"):
        _radio(at, f"{iid}__sched", "2134", "1234")
    elif (mode, view) == ("energy_trace", "descent"):
        _sel(at, f"{iid}__s", "+−−−", "−−−−", "++++")
        _sel(at, f"{iid}__s", "−+−+")
    elif (mode, view) == ("state_space", "walk"):
        _sel(at, f"{iid}__s", "+−−−", "−−−−", "++−−")
    elif (mode, view) == ("state_space", "minimum"):
        _sel(at, f"{iid}__pick", "++−−", "−−++")
    else:
        raise AssertionError((mode, view))


def _solve_boltzmann(at: AppTest, iid: str, mode: str, view: str) -> None:
    if (mode, view) == ("energy_table", "formula"):
        fill_gate(at, iid, "m6_energy", _sheet("m6_energy"))
        _sel(at, f"{iid}__x", "000", "101", "110")
    elif (mode, view) in GATE_VIEWS:
        fill_gate(at, iid, GATE_VIEWS[(mode, view)], _sheet(GATE_VIEWS[(mode, view)]))
    elif (mode, view) == ("energy_table", "meet"):
        _radio(at, f"{iid}__u", "v1", "h")
    elif (mode, view) == ("energy_table", "table"):
        _sel(at, f"{iid}__x", "000", "101", "110")
    elif (mode, view) == ("distribution", "weights"):
        _sel(at, f"{iid}__x", "000", "101", "110")
    elif (mode, view) == ("distribution", "marginal"):
        _radio(at, f"{iid}__v", "00", "01", "11")
    elif (mode, view) == ("distribution", "explorer"):
        _slide(at, f"{iid}__T", 0.5, 2.0, 1.5)
    elif (mode, view) == ("conditional_probability", "explore"):
        _slide(at, f"{iid}__T", 0.5, 2.0)
        _radio(at, f"{iid}__o2", 1)
        _radio(at, f"{iid}__o3", 1)
    elif (mode, view) == ("sampling", "run"):
        at.button(key=f"{iid}__run").click().run()
    elif (mode, view) == ("sampling", "compare"):
        at.button(key=f"{iid}__run").click().run()
        at.number_input(key=f"{iid}__seed").set_value(7).run()
        at.button(key=f"{iid}__run").click().run()
    elif (mode, view) == ("sampling", "cooling"):
        at.button(key=f"{iid}__run").click().run()
    else:
        raise AssertionError((mode, view))


def _solve_handover(at: AppTest, iid: str, mode: str, view: str) -> None:
    if (mode, view) == ("comparison", "configure"):
        at.selectbox(key=f"{iid}__set").set_value(CFG["memory_set"]).run()
        at.selectbox(key=f"{iid}__sched").set_value(CFG["update_schedule"]).run()
        at.button(key=f"{iid}__use").click().run()
    elif (mode, view) == ("comparison", "compare"):
        at.slider(key=f"{iid}__T").set_value(CFG["temperature"]).run()
        at.number_input(key=f"{iid}__seed").set_value(CFG["seed"]).run()
        at.select_slider(key=f"{iid}__n").set_value(CFG["sample_count"]).run()
        at.button(key=f"{iid}__rec").click().run()
        fill_gate(at, iid, "m8_compare", _sheet("m8_compare"))
    else:
        fill_gate(at, iid, GATE_VIEWS[(mode, view)], _sheet(GATE_VIEWS[(mode, view)]))


def solve_stage(at: AppTest, iid: str, component: str, cfg: dict) -> None:
    mode, view = cfg.get("mode"), cfg.get("view")
    {"cc2_memory_lab": _solve_memory, "cc2_energy_lab": _solve_energy, "cc2_boltzmann_lab": _solve_boltzmann, "cc2_handover_lab": _solve_handover}[component](at, iid, mode, view)


def solve_current_stage(at: AppTest, mid: str) -> dict:
    idx = stage_index(at, mid)
    stage = load_mission("cognitive_computing", mid).stages[idx]
    if stage["type"] == "visualization":
        solve_stage(at, f"{mid}_{idx}", stage["component"], stage.get("config", {}))
    return stage


def play_mission(at: AppTest, mid: str, observe=None) -> list[dict]:
    """Play every stage of a mission through the real Mission Engine, pressing Next only when the engine enables it."""
    stages = load_mission("cognitive_computing", mid).stages
    played = []
    for idx, stage in enumerate(stages):
        assert stage_index(at, mid) == idx, (mid, idx, stage_index(at, mid))
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        if stage["type"] == "completion":
            played.append(stage)
            break
        if observe:
            observe(at, mid, idx, stage)
        solve_current_stage(at, mid)
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        click_next(at, mid)
        played.append(stage)
    return played
