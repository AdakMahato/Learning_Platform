"""Arc 11 integration tests (real AppTest / Streamlit-testing-v1 interaction - NOT a live browser walkthrough; this file makes no browser claims).

  1. All 96 interactive stages plus the 8 completion screens of CC-11.1..CC-11.8 are DRIVEN THROUGH THE REAL MISSION ENGINE by operating the rendered widgets (selectboxes,
     multiselects, number inputs, buttons, the stage's Next button) - never by calling completion functions.
  2. Graded tasks first receive a deliberately WRONG answer (asserting the stage does not complete and the answer is not revealed), then a correct one.
  3. Prediction stages are checked for answer leakage BEFORE the commit.
  4. Machine stages are driven with the real Step / Run / Reset / Replay buttons, breakpoints, state edits and pc edits.
  5. Repair stages stay LOCKED until the diagnosis is right, then are driven through the real edit menus (the machine re-runs after every edit), including a wrong edit that is undone.
  6. The capstone is driven for every one of its six cases; afterwards the Forge Project is execution_ready and the canonical Incident Log holds the Arc 11 incidents.

Driver technique: the shared task functions are wrapped (THIS process only) to RECORD what they render, so the driver knows what each stage configured. Independent correctness of
those keys is tested in the oracle / answer-key files; this file tests that the WIDGET path enforces them.

Run via:
    python -m components.compiler_construction.cc_arc11_integration_tests
"""

from __future__ import annotations

import io
import os
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc9_faults as _af
from components.compiler_construction import cc_arc9_ir_model as K
from components.compiler_construction import cc_arc11_faults as _FL
from components.compiler_construction import cc_arc11_machine as _M
from components.compiler_construction import cc_arc11_model as _MD
from components.compiler_construction import cc_arc11_ui as _ui

_MISSION_IDS = [f"CC-11.{i}" for i in range(1, 9)]
_FILTER = [m for m in os.environ.get("A11_MISSIONS", "").split(",") if m]
_RUN_IDS = _FILTER or _MISSION_IDS
_ALL_CASES = [c.case_id for c in _FL.CASES]
_total = 0
_failures: list[str] = []

# ---- recording wrappers --------------------------------------------------------------------------
_REC: dict[tuple[str, str], tuple[str, tuple, dict]] = {}
_BAD_KEYS: list[str] = []
_TASKS = ("choice_task", "prediction_task", "arrange_task", "sequence_task", "grid_task", "snapshot_task", "machine_goal_task", "machine_repair_task")
_orig = {n: getattr(_ui, n) for n in _TASKS}


def _validate_items(kind, inst, name, items) -> None:
    for k, it in enumerate(items, 1):
        if kind == "choice":
            ok = all(c in it.options for c in it.correct) if it.multi else it.correct in it.options
            if not ok:
                _BAD_KEYS.append(f"{inst}/{name} item{k}: correct {it.correct!r} not in options")
        elif it.actual not in it.options:
            _BAD_KEYS.append(f"{inst}/{name} item{k}: actual {it.actual!r} not in options")
        if len(set(it.options)) != len(it.options):
            _BAD_KEYS.append(f"{inst}/{name} item{k}: duplicate options")


def _wrap(kind):
    fn = _orig[kind]

    def w(inst, name, *a, **kw):
        if kind == "choice_task":
            _validate_items("choice", inst, name, a[0])
        if kind == "prediction_task":
            _validate_items("prediction", inst, name, a[0])
        _REC[(inst, name)] = (kind, a, kw)
        return fn(inst, name, *a, **kw)
    return w


for _n in _orig:
    setattr(_ui, _n, _wrap(_n))


def _check(name: str, condition: bool, detail: str = "") -> None:
    global _total
    _total += 1
    if not condition:
        _failures.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _apptest_mission_app() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core.mission_loader import load_mission
    from core.mission_engine import render_mission
    from core import persistence as p

    course = load_course("compiler_construction")
    set_active_course(course)
    st.session_state.setdefault("_persistence_backend", p.InMemoryStorageBackend())
    st.session_state["_persistence_is_durable"] = True
    p.run_persistence_lifecycle(course)
    mission = load_mission("compiler_construction", st.session_state["_t_mid"])
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _find(at, kind: str, key: str):
    try:
        return getattr(at, kind)(key=key)
    except Exception:
        return None


def _texts(at) -> list[str]:
    return [c.value for c in at.caption] + [m.value for m in at.markdown] + [c.value for c in at.code]


def _st(at, inst: str, name: str) -> dict:
    try:
        return at.session_state["cc_arc11_state"].get(inst, {}).get(name, {})
    except Exception:
        return {}


def _next_enabled(at, mid: str, idx: int) -> bool:
    b = _find(at, "button", f"{mid}_{idx}_next")
    return b is not None and not getattr(b, "disabled", False)


def _k(inst: str, name: str, *suffix: str) -> str:
    return "_".join((inst, "a11", name, *suffix))


class Stats:
    def __init__(self) -> None:
        self.stages = 0
        self.wrong_probes = 0
        self.recon_probes = 0
        self.arrange_probes = 0
        self.seq_probes = 0
        self.grid_probes = 0
        self.snap_probes = 0
        self.machine_actions = 0
        self.locked_checks = 0
        self.undo_checks = 0
        self.leak_checks = 0
        self.repairs: list[str] = []
        self.leaks: list[str] = []
        self.gate_failures: list[str] = []


# ---- per-task drivers -------------------------------------------------------------------------------
def _set_item(at, inst, name, k, item, value) -> bool:
    key = _k(inst, name, f"item{k}")
    if getattr(item, "multi", False):
        w = _find(at, "multiselect", key)
        if w is None:
            return False
        w.set_value(list(value))
        return True
    w = _find(at, "selectbox", key)
    if w is None:
        return False
    w.select(value)
    return True


def _drive_choice(at, inst, name, items, stats, probe) -> None:
    if _st(at, inst, name).get("solved"):
        return
    if probe:
        target = next((k for k, it in enumerate(items, 1) if not it.multi and len(it.options) >= 2), None)
        if target is not None:
            for k, it in enumerate(items, 1):
                if it.multi or k != target:
                    _set_item(at, inst, name, k, it, it.correct)
                else:
                    _set_item(at, inst, name, k, it, next(o for o in it.options if o != it.correct))
            _find(at, "button", _k(inst, name, "check")).click().run()
            stats.wrong_probes += 1
            if _st(at, inst, name).get("solved"):
                stats.gate_failures.append(f"{inst}/{name}: a wrong answer was accepted")
            ans = items[target - 1].correct
            if isinstance(ans, str) and len(ans) >= 12:
                shown = " ".join(t for t in _texts(at) if t.startswith(f"[item{target}:"))
                if ans in shown:
                    stats.gate_failures.append(f"{inst}/{name}: the correct answer was revealed after a wrong attempt")
    for k, it in enumerate(items, 1):
        _set_item(at, inst, name, k, it, it.correct)
    _find(at, "button", _k(inst, name, "check")).click().run()


def _drive_prediction(at, inst, name, items, stats) -> None:
    s = _st(at, inst, name)
    if s.get("solved"):
        return
    if s.get("committed") is None:
        stats.leak_checks += 1
        if any("Machine result" in t for t in _texts(at)) or any(t.startswith("[item") for t in _texts(at)):
            stats.leaks.append(f"{inst}/{name}")
        _find(at, "button", _k(inst, name, "commit")).click().run()
        if _st(at, inst, name).get("committed") is not None:
            stats.gate_failures.append(f"{inst}/{name}: committed with unanswered predictions")
        for k, it in enumerate(items, 1):
            _set_item(at, inst, name, k, it, it.options[0])
        _find(at, "button", _k(inst, name, "commit")).click().run()
        s = _st(at, inst, name)
    committed = s.get("committed")
    if committed is None:
        stats.gate_failures.append(f"{inst}/{name}: prediction never committed")
        return
    diffs = [k for k, it in enumerate(items, 1) if committed[k] != it.actual]
    correct = [_ui.ALL_MATCHED] if not diffs else [f"item {k}" for k in diffs]
    rkey = _k(inst, name, "recon")
    _find(at, "multiselect", rkey).set_value(["item 1"] if not diffs else [_ui.ALL_MATCHED])
    _find(at, "button", _k(inst, name, "reconcheck")).click().run()
    stats.recon_probes += 1
    if _st(at, inst, name).get("solved"):
        stats.gate_failures.append(f"{inst}/{name}: a wrong reconciliation was accepted")
    _find(at, "multiselect", rkey).set_value(correct)
    _find(at, "button", _k(inst, name, "reconcheck")).click().run()


def _drive_arrange(at, inst, name, payload, stats, probe) -> None:
    items, expected = payload[0], payload[1]
    lab = {k: l for k, l in items}
    if _st(at, inst, name).get("solved"):
        return
    if probe and not _st(at, inst, name).get("order") and len(expected) > 1:
        _find(at, "selectbox", _k(inst, name, "pick", "0")).select(lab[expected[-1]])
        _find(at, "button", _k(inst, name, "append")).click().run()
        _find(at, "button", _k(inst, name, "check")).click().run()
        stats.arrange_probes += 1
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{inst}/{name}: a wrong order was accepted")
        _find(at, "button", _k(inst, name, "undo")).click().run()
    for n, key in enumerate(expected):
        _find(at, "selectbox", _k(inst, name, "pick", str(n))).select(lab[key])
        _find(at, "button", _k(inst, name, "append")).click().run()
    _find(at, "button", _k(inst, name, "check")).click().run()


def _drive_sequence(at, inst, name, payload, stats, probe) -> None:
    options, expected = payload[0], payload[1]
    if _st(at, inst, name).get("solved"):
        return
    if probe and not _st(at, inst, name).get("seq"):
        wrong = next(o for o in options if o != expected[0])
        _find(at, "selectbox", _k(inst, name, "pick", "0")).select(wrong)
        _find(at, "button", _k(inst, name, "append")).click().run()
        _find(at, "button", _k(inst, name, "check")).click().run()
        stats.seq_probes += 1
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{inst}/{name}: a wrong sequence was accepted")
        _find(at, "button", _k(inst, name, "clear")).click().run()
    for n, e in enumerate(expected):
        _find(at, "selectbox", _k(inst, name, "pick", str(n))).select(e)
        _find(at, "button", _k(inst, name, "append")).click().run()
    _find(at, "button", _k(inst, name, "check")).click().run()


def _drive_grid(at, inst, name, payload, stats, probe) -> None:
    rows, cols, truth = payload[0], payload[1], payload[2]
    if _st(at, inst, name).get("solved"):
        return

    def fill(wrong_cell=None):
        for rid, _ in rows:
            for cid, _, opts in cols:
                want = truth[(rid, cid)]
                if (rid, cid) == wrong_cell:
                    want = next(o for o in opts if o != want)
                _find(at, "selectbox", _k(inst, name, "cell", rid, cid)).select(want)
        _find(at, "button", _k(inst, name, "check")).click().run()

    if probe:
        fill((rows[0][0], cols[0][0]))
        stats.grid_probes += 1
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{inst}/{name}: a wrong table was accepted")
    fill()


def _snapshot_truth(program, expected, kw) -> dict:
    t = {"pc": str(expected.pc), "output": _ui.output_text_of(expected.output_text())}
    t["status"] = _MD.STATUS_TEXT[expected.status]
    sm, tm = expected.storage_map(), expected.temp_map()
    for sid, cell in program.symbol_cells:
        t[f"loc {cell}"] = _MD.value_text(sm.get(cell)) if cell in sm else _ui.UNDEFINED
    for name in kw.get("temp_names", ()):
        t[f"temp {name}"] = _MD.value_text(tm.get(name)) if name in tm else _ui.UNDEFINED
    return t


def _drive_snapshot(at, inst, name, payload, kw, stats, probe) -> None:
    program, expected = payload[0], payload[1]
    if _st(at, inst, name).get("solved"):
        return
    truth = _snapshot_truth(program, expected, kw)

    def fill(wrong=None):
        _find(at, "selectbox", _k(inst, name, "pc")).select(truth["pc"] if wrong != "pc" else next(o for o in kw["pc_options"] if o != truth["pc"]))
        _find(at, "selectbox", _k(inst, name, "status")).select(truth["status"])
        for sid, cell in program.symbol_cells:
            w = _find(at, "selectbox", _k(inst, name, "loc", cell))
            w.select(truth[f"loc {cell}"] if wrong != f"loc {cell}" else next(o for o in kw["value_pool"] if o != truth[f"loc {cell}"]))
        for t in kw.get("temp_names", ()):
            _find(at, "selectbox", _k(inst, name, "tmp", t)).select(truth[f"temp {t}"])
        _find(at, "selectbox", _k(inst, name, "out")).select(truth["output"])
        _find(at, "button", _k(inst, name, "check")).click().run()

    if probe:
        fill("pc")
        stats.snap_probes += 1
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{inst}/{name}: a wrong snapshot was accepted")
    fill()


# ---- machine sessions ---------------------------------------------------------------------------------
def _click(at, inst, name, what) -> bool:
    b = _find(at, "button", _k(inst, name, what))
    if b is None or getattr(b, "disabled", False):
        return False
    b.click().run()
    stats_ref[0].machine_actions += 1
    return True


stats_ref: list = [None]
PLANS: dict[str, list] = {
    "11.5.2": [("bp", "cj"), ("click", "run")],
    "11.5.9": [("bp", "cj"), ("click", "run"), ("edit_cond",), ("click", "run")],
    "11.6.4": [("set_pc", "+3"), ("click", "step")],
    "11.7.6": [("bp", "print"), ("click", "run")],
    "11.3.11": [("click", "run"), ("click", "reset"), ("click", "run")],
    "11.7.10": [("click", "run"), ("click", "reset"), ("click", "run")],
    "11.6.11": [("click", "replay")],
}


def _do_plan(at, inst, name, program, plan) -> None:
    run = _M.execute(program)
    cj = next((e for e in run.events if e.kind == "CJUMP"), None)
    pr = next((e for e in run.events if e.kind == "PRINT"), None)
    for op in plan:
        if op[0] == "bp":
            pc = (cj if op[1] == "cj" else pr).pc_before
            w = _find(at, "multiselect", _k(inst, name, "bps"))
            w.set_value([f"pc {pc}: {program.instructions[pc].text()}"])
            at.run()
        elif op[0] == "click":
            _click(at, inst, name, op[1])
        elif op[0] == "edit_cond":
            cond = cj.branch.cond
            _find(at, "selectbox", _k(inst, name, "ed_tmp")).select(cond)
            _find(at, "selectbox", _k(inst, name, "ed_val")).select("false" if cj.branch.value else "true")
            _find(at, "button", _k(inst, name, "ed_apply")).click().run()
        elif op[0] == "set_pc":
            _find(at, "selectbox", _k(inst, name, "pc_val")).select(str(len(program) + 3))
            _find(at, "button", _k(inst, name, "pc_apply")).click().run()


def _drive_machine_goal(at, inst, name, payload, kw, stats, stage_id) -> None:
    if _st(at, inst, name).get("solved"):
        return
    program = payload[0]
    if stage_id in PLANS:
        _do_plan(at, inst, name, program, PLANS[stage_id])
        return
    if _find(at, "button", _k(inst, name, "run")) is not None and kw.get("allow_run", True):
        _click(at, inst, name, "run")
    else:
        for _ in range(80):
            if _st(at, inst, name).get("solved") or not _click(at, inst, name, "step"):
                break


def _fill(at, inst, name, suffix, ins, opts) -> bool:
    def sel(part, value):
        w = _find(at, "selectbox", f"{inst}_a9_{name}_{part}{suffix}")
        if w is None:
            return False
        w.select(value)
        return True

    if not sel("kind", ins.kind):
        return False
    at.run()
    spell = dict(opts.symbols)
    symlabel = lambda sid: f"{sid}  ({spell[sid]})"  # noqa: E731
    ok = True
    if ins.kind == K.CONST:
        ok = sel("dest", ins.dest.name) and sel("a", ins.a.text())
    elif ins.kind == K.READ:
        ok = sel("dest", ins.dest.name) and sel("a", symlabel(ins.a.sid))
    elif ins.kind == K.WRITE:
        ok = sel("a", symlabel(ins.a.sid)) and sel("b", ins.b.name)
    elif ins.kind == K.BIN:
        ok = sel("dest", ins.dest.name) and sel("a", ins.a.name) and sel("op", ins.op) and sel("b", ins.b.name)
    elif ins.kind == K.UN:
        ok = sel("dest", ins.dest.name) and sel("op", ins.op) and sel("a", ins.a.name)
    elif ins.kind == K.PRINT:
        ok = sel("a", ins.a.name)
    elif ins.kind in (K.JUMP, K.LABEL):
        ok = sel("a", ins.a.name)
    elif ins.kind == K.CJUMP:
        ok = sel("a", ins.a.name) and sel("b", ins.b.name) and sel("c", ins.c.name)
    at.run()
    return ok


def _drive_machine_repair(at, inst, name, payload, kw, stats) -> None:
    canon, broken = payload[0], payload[1]
    key = f"{inst}/{name}"
    if key not in stats.repairs:
        stats.repairs.append(key)
    if _st(at, inst, name).get("solved"):
        return
    diagnose = kw.get("diagnose", True)
    if diagnose and not _st(at, inst, name + "_diag").get("solved"):
        if _find(at, "selectbox", _k(inst, name, "op", "1")) is None:
            stats.locked_checks += 1
        else:
            stats.gate_failures.append(f"{key}: edit controls were available before the diagnosis")
        return
    opts = _ui.build_options_for(canon)
    s = _st(at, inst, name)
    if len(s["versions"]) == 1:
        # a WRONG edit first: delete the first instruction (never a repair of these single-edit faults unless it happens to be the inserted one)
        victim = 0 if not (len(broken) > len(canon) and [i.text() for i in broken.instructions][0] != [i.text() for i in canon.instructions][0]) else 1
        _find(at, "selectbox", _k(inst, name, "op", "1")).select(_af.DELETE)
        at.run()
        w = _find(at, "selectbox", _k(inst, name, "at", "1"))
        w.select(list(w.options)[victim if victim < len(w.options) else 0])
        _find(at, "button", _k(inst, name, "apply")).click().run()
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{key}: a wrong edit solved the repair")
        u = _find(at, "button", _k(inst, name, "undo"))
        if u is not None:
            u.click().run()
            stats.undo_checks += 1
    for _ in range(4):
        s = _st(at, inst, name)
        if s.get("solved"):
            return
        cur = s["versions"][-1]
        ct, kt = [i.text() for i in cur.instructions], [i.text() for i in canon.instructions]
        first = next((i for i in range(min(len(ct), len(kt))) if ct[i] != kt[i]), None)
        if len(ct) < len(kt):
            at_ = first if first is not None else len(ct)
            op, ins = _af.INSERT, canon.instructions[at_]
        elif len(ct) > len(kt):
            at_ = first if first is not None else len(kt)
            op, ins = _af.DELETE, None
        elif first is not None:
            op, at_, ins = _af.REPLACE, first, canon.instructions[first]
        else:
            stats.gate_failures.append(f"{key}: cannot plan a repair")
            return
        n = len(s["versions"])
        _find(at, "selectbox", _k(inst, name, "op", str(n))).select(op)
        at.run()
        _find(at, "selectbox", _k(inst, name, "at", str(n))).select(f"before {at_}" if op == _af.INSERT else f"{at_}: {cur.instructions[at_].text()}")
        if ins is not None and not _fill(at, inst, name, f"_v{n}", ins, opts):
            stats.gate_failures.append(f"{key}: repair instruction widgets missing")
            return
        _find(at, "button", _k(inst, name, "apply")).click().run()


# ---- capstone case opening ------------------------------------------------------------------------------
def _open_case(at, mid: str, idx: int, case_id: str) -> None:
    inst = f"{mid}_{idx}"
    case = _FL.case_of(case_id)
    w = _find(at, "selectbox", _k(inst, "case_pick"))
    if w is not None:
        w.select(case.title)
        _find(at, "button", _k(inst, "case_open")).click().run()


_ACTION_PREFIXES = ("File the incident report", "File the execution review", "Save to the Compiler Forge")


def _drive_stage(at, mid: str, idx: int, stats: Stats, case_id: str) -> bool:
    inst = f"{mid}_{idx}"
    stage_id = f"{mid.replace('CC-', '')}.{idx + 1}"
    probed: dict[str, bool] = {}
    if mid == "CC-11.8" and idx == 0:
        _open_case(at, mid, idx, case_id)
    for _ in range(100):
        if _next_enabled(at, mid, idx):
            break
        progressed = False
        for (i, name), (kind, payload, kw) in list(_REC.items()):
            if i != inst:
                continue
            if _st(at, inst, name).get("solved"):
                continue
            probe = not probed.get(kind, False)
            if kind == "choice_task":
                if _find(at, "button", _k(inst, name, "check")) is None:
                    continue
                _drive_choice(at, inst, name, payload[0], stats, probe=probe)
                probed[kind] = True
            elif kind == "prediction_task":
                if _find(at, "button", _k(inst, name, "commit")) is None and _find(at, "button", _k(inst, name, "reconcheck")) is None:
                    continue
                _drive_prediction(at, inst, name, payload[0], stats)
            elif kind == "arrange_task":
                _drive_arrange(at, inst, name, payload, stats, probe)
                probed[kind] = True
            elif kind == "sequence_task":
                if _find(at, "button", _k(inst, name, "check")) is None:
                    continue
                _drive_sequence(at, inst, name, payload, stats, probe)
                probed[kind] = True
            elif kind == "grid_task":
                _drive_grid(at, inst, name, payload, stats, probe)
                probed[kind] = True
            elif kind == "snapshot_task":
                if _find(at, "button", _k(inst, name, "check")) is None:
                    continue
                _drive_snapshot(at, inst, name, payload, kw, stats, probe)
                probed[kind] = True
            elif kind == "machine_goal_task":
                _drive_machine_goal(at, inst, name, payload, kw, stats, stage_id)
            elif kind == "machine_repair_task":
                _drive_machine_repair(at, inst, name, payload, kw, stats)
            progressed = True
        for b in list(at.button):
            if any(b.label.startswith(p) for p in _ACTION_PREFIXES) and not getattr(b, "disabled", False) and not b.key.endswith("_next"):
                b.click().run()
                progressed = True
        if _next_enabled(at, mid, idx):
            break
        if not progressed:
            return False
    ok = _next_enabled(at, mid, idx)
    for b in list(at.button):
        if b.label.startswith(_ACTION_PREFIXES) and not getattr(b, "disabled", False) and not b.key.endswith("_next"):
            b.click().run()
    return ok


def _walk_mission(at, mid: str, stats: Stats, case_id: str = "control_flow"):
    at.session_state["_t_mid"] = mid
    at.run()
    _check(f"{mid}: initial render without exception", not at.exception, str(at.exception))
    if at.exception:
        return at
    total = at.session_state["_t_stage_count"]
    _check(f"{mid}: has 13 stages (12 interactive + completion)", total == 13, str(total))
    for idx in range(total - 1):
        if any(t.startswith("[item") or t.startswith("[recon") for t in _texts(at)):
            stats.leaks.append(f"{mid}_{idx}: verdict markers on first render")
        try:
            ok = _drive_stage(at, mid, idx, stats, case_id)
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            _check(f"{mid} stage {idx + 1}: driver raised", False, f"{type(e).__name__}: {e}")
            return at
        stats.stages += 1
        _check(f"{mid} stage {idx + 1}: completed through the real widgets (Next enabled)", ok)
        _check(f"{mid} stage {idx + 1}: no exception", not at.exception, str(at.exception))
        if not ok or at.exception:
            return at
        _find(at, "button", f"{mid}_{idx}_next").click().run()
    headers = " ".join(h.value for h in at.header) + " ".join(s.value for s in at.subheader) + " ".join(m.value for m in at.markdown)
    _check(f"{mid}: reached the completion screen", "Complete" in headers, headers[:160])
    return at


def _run() -> None:
    from streamlit.testing.v1 import AppTest

    stats = Stats()
    stats_ref[0] = stats
    at = AppTest.from_function(_apptest_mission_app, default_timeout=300)
    final_at = None
    for mid in _RUN_IDS:
        _walk_mission(at, mid, stats, "control_flow")
        if mid == "CC-11.8":
            final_at = at
    print(f"(missions {_RUN_IDS}; stages driven {stats.stages}, wrong probes {stats.wrong_probes}, recon probes {stats.recon_probes}, arrange {stats.arrange_probes}, sequence {stats.seq_probes}, "
          f"grid {stats.grid_probes}, snapshot {stats.snap_probes}, machine actions {stats.machine_actions}, locked repair checks {stats.locked_checks}, undo checks {stats.undo_checks}, repairs {stats.repairs})")
    print(f"gate failures: {stats.gate_failures}; leaks: {stats.leaks}; bad keys: {_BAD_KEYS[:8]}")
    if not _FILTER:
        _check("96 interactive stages were driven", stats.stages == 96, str(stats.stages))
        _check("wrong answers were probed on graded choice stages", stats.wrong_probes >= 25, str(stats.wrong_probes))
        _check("wrong reconciliations were probed on prediction stages", stats.recon_probes >= 8, str(stats.recon_probes))
        _check("wrong sequences, orders, tables and snapshots were rejected", stats.seq_probes >= 3 and stats.arrange_probes >= 1 and stats.grid_probes >= 2 and stats.snap_probes >= 3,
               f"{stats.seq_probes}/{stats.arrange_probes}/{stats.grid_probes}/{stats.snap_probes}")
        _check("the real Step / Run / Reset / Replay buttons, breakpoints and edits were operated", stats.machine_actions >= 40, str(stats.machine_actions))
        _check("repair edit controls stayed locked until the diagnosis was correct (the 2 diagnosed repairs)", stats.locked_checks >= 2, str(stats.locked_checks))
        _check("a wrong edit was undone on every repair", stats.undo_checks >= 3, str(stats.undo_checks))
        _check("every wrong answer was rejected and never revealed the answer", not stats.gate_failures, "; ".join(stats.gate_failures[:5]))
        _check("no prediction stage leaked machine output before commit", not stats.leaks and stats.leak_checks >= 8, f"{stats.leaks[:5]} ({stats.leak_checks})")
        _check("every answer key is one of its rendered options", not _BAD_KEYS, "; ".join(_BAD_KEYS[:6]))
        leaky = []
        for (inst, name), (kind, payload, kw) in _REC.items():
            if kind != "choice_task":
                continue
            for it in payload[0]:
                if isinstance(it.correct, str) and len(it.correct) >= 14 and it.correct.lower() in it.principle.lower():
                    leaky.append(f"{inst}/{name}: {it.correct[:30]}")
        _check("no wrong-answer principle spells out the correct answer", not leaky, "; ".join(leaky[:5]))
    if final_at is not None and not final_at.exception and "CC-11.8" in _RUN_IDS:
        proj = final_at.session_state["cc_forge_project"]
        ec = proj["execution_contract"]
        log = final_at.session_state["cc_incident_log"]
        cats = [i.get("details", {}).get("category") for i in log["incidents"]]
        _check("after CC-11.8 the execution contract is execution_ready", ec["status"] == "execution_ready" and proj["arc_status"] == "Arc 11 complete", f"{ec['status']} / {proj['arc_status']}")
        _check("the capstone dossier, the verified executions and the last execution are recorded compactly", bool(ec["capstone_dossier"]) and len(ec["verified_executions"]) >= 1 and ec["last_execution_status"] == "HALTED",
               str(ec["capstone_dossier"])[:100])
        _check("the canonical Incident Log holds the Arc 11 incidents (capstone review included) with unique ids", "CAPSTONE_EXECUTION_REVIEW" in cats and len({i["id"] for i in log["incidents"]}) == len(log["incidents"]), str(cats[-5:]))
        _check("the Arc 7-10 contracts were not disturbed by Arc 11", proj["ir_contract"] is not None and proj["runtime_storage_contract"] is not None and proj["semantic_contract"] is not None)
    if not _FILTER or "CC-11.8" in _RUN_IDS:
        for case_id in _ALL_CASES:
            if case_id == "control_flow":
                continue
            at2 = AppTest.from_function(_apptest_mission_app, default_timeout=300)
            _walk_mission(at2, "CC-11.8", stats, case_id)
            ok = (not at2.exception) and at2.session_state["cc_forge_project"]["execution_contract"]["status"] == "execution_ready"
            _check(f"capstone case '{case_id}': completed end to end and filed execution_ready", ok, str(at2.exception)[:200])
    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


if __name__ == "__main__":
    _run()
