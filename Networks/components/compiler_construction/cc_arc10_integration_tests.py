"""Arc 10 integration tests (real AppTest / Streamlit-testing-v1 interaction - NOT a live browser walkthrough; this file makes no browser claims).

  1. All 96 interactive stages plus the 8 completion screens of CC-10.1..CC-10.8 are DRIVEN THROUGH THE REAL MISSION ENGINE by operating the rendered widgets
     (selectboxes, multiselects, buttons, the stage's Next button) - never by calling completion functions.
  2. Graded tasks first receive a deliberately WRONG answer (asserting the stage does not complete and that the answer is not revealed), then a correct one derived
     from the real engine.
  3. Prediction stages are checked for answer leakage BEFORE the commit.
  4. Repair stages are checked to stay LOCKED until the diagnosis is right, then driven through the real edit menus (engine re-run after every edit), including one
     wrong edit that is undone.
  5. The capstone is driven from the learner's OWN built maps and events; with A10_EQUIV=1 the learner builds a VALID EQUIVALENT layout (renamed cells) and the whole
     capstone still completes.
  6. After CC-10.8 the Forge Project is runtime_storage_ready and the canonical Incident Log holds the Arc 10 incidents.

Driver technique: the shared task functions are wrapped (THIS process only) to RECORD what they render so the driver knows the answer key each stage derived from the
real engine. Independent correctness of those keys is tested in the oracle / answer-key files; this file tests that the WIDGET path enforces them.

Run via:
    python -m components.compiler_construction.cc_arc10_integration_tests
"""

from __future__ import annotations

import io
import os
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc9_faults as _af
from components.compiler_construction import cc_arc10_ui as _ui

_MISSION_IDS = [f"CC-10.{i}" for i in range(1, 9)]
_FILTER = [m for m in os.environ.get("A10_MISSIONS", "").split(",") if m]
_EQUIV = bool(os.environ.get("A10_EQUIV"))        # build the capstone symbol map as a VALID EQUIVALENT layout (slots reversed)
_RUN_IDS = _FILTER or _MISSION_IDS
_total = 0
_failures: list[str] = []

# ---- recording wrappers --------------------------------------------------------------------------
_REC: dict[tuple[str, str], tuple[str, tuple, dict]] = {}
_BAD_KEYS: list[str] = []
_TASKS = ("choice_task", "prediction_task", "arrange_task", "mapping_task", "events_task", "classify_task", "map_repair_task", "life_repair_task", "ir_repair_task")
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


# ---- AppTest app ------------------------------------------------------------------------------------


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
        return at.session_state["cc_arc10_state"].get(inst, {}).get(name, {})
    except Exception:
        return {}


def _next_enabled(at, mid: str, idx: int) -> bool:
    b = _find(at, "button", f"{mid}_{idx}_next")
    return b is not None and not getattr(b, "disabled", False)


def _k(inst: str, name: str, suffix: str) -> str:
    return f"{inst}_a10_{name}_{suffix}"


class Stats:
    def __init__(self) -> None:
        self.stages = 0
        self.wrong_probes = 0
        self.recon_probes = 0
        self.map_probes = 0
        self.arrange_probes = 0
        self.event_probes = 0
        self.classify_probes = 0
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
        if any("Engine result" in t for t in _texts(at)) or any("[item" in t for t in _texts(at)):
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
        _find(at, "selectbox", _k(inst, name, "pick_0")).select(lab[expected[-1]])
        _find(at, "button", _k(inst, name, "append")).click().run()
        _find(at, "button", _k(inst, name, "check")).click().run()
        stats.arrange_probes += 1
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{inst}/{name}: a wrong order was accepted")
        _find(at, "button", _k(inst, name, "undo")).click().run()
    for n, key in enumerate(expected):
        _find(at, "selectbox", _k(inst, name, f"pick_{n}")).select(lab[key])
        _find(at, "button", _k(inst, name, "append")).click().run()
    _find(at, "button", _k(inst, name, "check")).click().run()


def _target_location(rt, owner: str, contract: str) -> tuple[str, str]:
    """Where the driver places `owner`: the canonical cell (or, with A10_EQUIV on a VALID task, a renamed cell: the slot numbers reversed within the offered cells)."""
    o = rt.canonical_map.by_owner(owner)
    idx = o.location.index
    if _EQUIV and contract == _ui.VALID and o.location.kind == "slot":
        idx = len(rt.canonical_map.symbols()) + 1 - idx
    return o.location.frame, f"{o.location.kind}{idx}"


def _drive_mapping(at, inst, name, payload, stats, probe) -> None:
    rt, owners = payload[0], payload[1]
    contract = payload[2] if len(payload) > 2 else _ui.VALID
    if _st(at, inst, name).get("solved"):
        return
    cells = list(_ui.cell_options(rt))

    def place(owner, frame, cell):
        _find(at, "selectbox", _k(inst, name, f"frame_{owner}")).select(frame)
        w = _find(at, "selectbox", _k(inst, name, f"cell_{owner}"))
        if cell not in w.options:
            return False
        w.select(cell)
        return True

    pair = next(((a, b) for a in owners for b in owners if a != b and rt.canonical_map.by_owner(a).location.kind == rt.canonical_map.by_owner(b).location.kind), None)
    if probe and pair is not None:
        # wrong probe: two owners of the same kind in ONE cell
        for o in owners:
            frame, cell = _target_location(rt, pair[0] if o == pair[1] else o, contract)
            place(o, frame, cell)
        _find(at, "button", _k(inst, name, "check")).click().run()
        stats.map_probes += 1
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{inst}/{name}: a colliding map was accepted")
        text = " ".join(_texts(at))
        want = rt.canonical_map.by_owner(pair[1]).location.text
        if "[map:" in text and f"move to {want}" in text:
            stats.gate_failures.append(f"{inst}/{name}: feedback revealed the answer")
    for o in owners:
        place(o, *_target_location(rt, o, contract))
    _find(at, "button", _k(inst, name, "check")).click().run()


def _drive_events(at, inst, name, payload, stats, probe) -> None:
    kinds, targets, expected = payload[0], payload[1], payload[2]
    if _st(at, inst, name).get("solved"):
        return

    def add(kind, target):
        n = len(_st(at, inst, name).get("seq", []))
        _find(at, "selectbox", _k(inst, name, f"kind_{n}")).select(kind)
        _find(at, "selectbox", _k(inst, name, f"target_{n}")).select(target)
        _find(at, "button", _k(inst, name, "append")).click().run()

    if probe and not _st(at, inst, name).get("seq"):
        _, k0, t0 = expected[0]
        add(k0, next(t for t in targets if t != t0))
        _find(at, "button", _k(inst, name, "check")).click().run()
        stats.event_probes += 1
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{inst}/{name}: a wrong event sequence was accepted")
        _find(at, "button", _k(inst, name, "clear")).click().run()
    for _, k, t in expected:
        add(k, t)
    _find(at, "button", _k(inst, name, "check")).click().run()


def _drive_classify(at, inst, name, payload, stats, probe) -> None:
    rows, options, truth = payload[0], payload[1], payload[2]
    if _st(at, inst, name).get("solved"):
        return
    if probe:
        for n, (rid, _) in enumerate(rows):
            want = truth[rid] if n else next(o for o in options if o != truth[rid])
            _find(at, "selectbox", _k(inst, name, f"row_{rid}")).select(want)
        _find(at, "button", _k(inst, name, "check")).click().run()
        stats.classify_probes += 1
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{inst}/{name}: a wrong classification was accepted")
    for rid, _ in rows:
        _find(at, "selectbox", _k(inst, name, f"row_{rid}")).select(truth[rid])
    _find(at, "button", _k(inst, name, "check")).click().run()


def _drive_map_repair(at, inst, name, payload, stats) -> None:
    rt, broken, faulty_owner, code = payload[0], payload[1], payload[2], payload[3]
    key = f"{inst}/{name}"
    if key not in stats.repairs:
        stats.repairs.append(key)
    if _st(at, inst, name).get("solved"):
        return
    if not _st(at, inst, name + "_diag").get("solved"):
        if _find(at, "selectbox", _k(inst, name, "op_1")) is None:
            stats.locked_checks += 1
        else:
            stats.gate_failures.append(f"{key}: edit controls were available before the diagnosis")
        return
    from components.compiler_construction import cc_arc10_faults as FL
    s = _st(at, inst, name)
    if len(s["versions"]) == 1:
        owners = [o.owner_id for o in rt.canonical_map.objects]
        _find(at, "selectbox", _k(inst, name, "op_1")).select(FL.MOVE)
        at.run()
        _find(at, "selectbox", _k(inst, name, "who_1")).select(owners[0])
        _find(at, "selectbox", _k(inst, name, "arg_1")).select("F1.slot0")
        _find(at, "button", _k(inst, name, "apply")).click().run()
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{key}: a wrong move solved the repair")
        u = _find(at, "button", _k(inst, name, "undo"))
        if u is not None:
            u.click().run()
            stats.undo_checks += 1
    for _ in range(6):
        s = _st(at, inst, name)
        if s.get("solved"):
            return
        cur = s["versions"][-1]
        step = None
        for o in rt.canonical_map.objects:
            c = cur.by_owner(o.owner_id)
            if c is None:
                step = (FL.ADD, o.owner_id, o.location.text)
            elif c.location != o.location:
                step = (FL.MOVE, o.owner_id, o.location.text)
            elif c.type != o.type:
                step = (FL.SET_TYPE, o.owner_id, o.type)
            elif c.location.region != o.location.region:
                step = (FL.SET_REGION, o.owner_id, o.location.region)
            elif c.scope_id != o.scope_id:
                step = (FL.SET_SCOPE, o.owner_id, o.scope_id)
            if step:
                break
        if step is None:
            stats.gate_failures.append(f"{key}: current map equals the canonical map but is not solved")
            return
        n = len(s["versions"])
        _find(at, "selectbox", _k(inst, name, f"op_{n}")).select(step[0])
        at.run()
        _find(at, "selectbox", _k(inst, name, f"who_{n}")).select(step[1])
        _find(at, "selectbox", _k(inst, name, f"arg_{n}")).select(step[2])
        _find(at, "button", _k(inst, name, "apply")).click().run()


def _drive_life_repair(at, inst, name, payload, stats) -> None:
    rt, broken, faulty_owner, code = payload[0], payload[1], payload[2], payload[3]
    key = f"{inst}/{name}"
    if key not in stats.repairs:
        stats.repairs.append(key)
    if _st(at, inst, name).get("solved"):
        return
    if not _st(at, inst, name + "_diag").get("solved"):
        if _find(at, "selectbox", _k(inst, name, "who_1")) is None:
            stats.locked_checks += 1
        else:
            stats.gate_failures.append(f"{key}: edit controls were available before the diagnosis")
        return
    steps = [f"step {k}: {rt.input.unit.instructions[pc].text()}" for k, pc in enumerate(rt.input.pcs)] + [f"step {rt.input.n_steps}: end of the run"]

    def label(v):
        return "never" if v is None else steps[v]

    s = _st(at, inst, name)
    if len(s["versions"]) == 1:
        _find(at, "selectbox", _k(inst, name, "who_1")).select(faulty_owner)
        _find(at, "selectbox", _k(inst, name, "field_1")).select("enter")
        _find(at, "selectbox", _k(inst, name, "when_1")).select("never")
        _find(at, "button", _k(inst, name, "apply")).click().run()
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{key}: a wrong lifetime edit solved the repair")
        u = _find(at, "button", _k(inst, name, "undo"))
        if u is not None:
            u.click().run()
            stats.undo_checks += 1
    for _ in range(5):
        s = _st(at, inst, name)
        if s.get("solved"):
            return
        cur = s["versions"][-1]
        want = rt.canonical_lifetimes.of(faulty_owner)
        have = cur.of(faulty_owner)
        field = next((f for f in ("enter", "activate", "exit") if getattr(have, f) != getattr(want, f)), None)
        if field is None:
            stats.gate_failures.append(f"{key}: lifetime equals the canonical one but is not solved")
            return
        n = len(s["versions"])
        _find(at, "selectbox", _k(inst, name, f"who_{n}")).select(faulty_owner)
        _find(at, "selectbox", _k(inst, name, f"field_{n}")).select(field)
        _find(at, "selectbox", _k(inst, name, f"when_{n}")).select(label(getattr(want, field)))
        _find(at, "button", _k(inst, name, "apply")).click().run()


def _fill(at, inst, name, suffix, ins, opts) -> bool:
    from components.compiler_construction import cc_arc9_ir_model as K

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
    symlabel = lambda sid: f"{sid}  ({spell[sid]})"
    ok = True
    if ins.kind == K.CONST:
        ok = sel("dest", ins.dest.name) and sel("a", ins.a.text())
    elif ins.kind == K.READ:
        ok = sel("dest", ins.dest.name) and sel("a", symlabel(ins.a.sid))
    elif ins.kind == K.WRITE:
        ok = sel("a", symlabel(ins.a.sid)) and sel("b", ins.b.name)
    elif ins.kind == K.BIN:
        ok = sel("dest", ins.dest.name) and sel("a", ins.a.name) and sel("op", ins.op) and sel("b", ins.b.name)
    elif ins.kind == K.PRINT:
        ok = sel("a", ins.a.name)
    at.run()
    return ok


def _drive_ir_repair(at, inst, name, payload, stats) -> None:
    from components.compiler_construction import cc_arc9_profile as P9
    from components.compiler_construction import cc_arc9_ui as a9
    source, broken, faulty_owner, code = payload[0], payload[1], payload[2], payload[3]
    key = f"{inst}/{name}"
    if key not in stats.repairs:
        stats.repairs.append(key)
    if _st(at, inst, name).get("solved"):
        return
    if not _st(at, inst, name + "_diag").get("solved"):
        if _find(at, "selectbox", _k(inst, name, "op_1")) is None:
            stats.locked_checks += 1
        else:
            stats.gate_failures.append(f"{key}: edit controls were available before the diagnosis")
        return
    canon = P9.build_program(source).unit
    opts = a9.options_for(canon, extra_temps=2)
    s = _st(at, inst, name)
    if len(s["versions"]) == 1:
        _find(at, "selectbox", _k(inst, name, "op_1")).select(_af.DELETE)
        at.run()
        _find(at, "selectbox", _k(inst, name, "at_1")).select(list(_find(at, "selectbox", _k(inst, name, "at_1")).options)[0])
        _find(at, "button", _k(inst, name, "apply")).click().run()
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{key}: deleting an instruction solved the repair")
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
        elif len(ct) == len(kt) and first is not None:
            op, at_, ins = _af.REPLACE, first, canon.instructions[first]
        else:
            stats.gate_failures.append(f"{key}: cannot plan a repair")
            return
        n = len(s["versions"])
        _find(at, "selectbox", _k(inst, name, f"op_{n}")).select(op)
        at.run()
        _find(at, "selectbox", _k(inst, name, f"at_{n}")).select(f"before {at_}" if op == _af.INSERT else f"{at_}: {cur.instructions[at_].text()}")
        if not _fill(at, inst, name, f"_v{n}", ins, opts):
            stats.gate_failures.append(f"{key}: repair instruction widgets missing")
            return
        _find(at, "button", _k(inst, name, "apply")).click().run()


_ACTION_PREFIXES = ("File the incident report", "File the runtime memory review", "Save to the Compiler Forge")


def _drive_stage(at, mid: str, idx: int, stats: Stats) -> bool:
    inst = f"{mid}_{idx}"
    probed: dict[str, bool] = {}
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
            elif kind == "mapping_task":
                _drive_mapping(at, inst, name, payload, stats, probe)
                probed[kind] = True
            elif kind == "events_task":
                _drive_events(at, inst, name, payload, stats, probe)
                probed[kind] = True
            elif kind == "classify_task":
                _drive_classify(at, inst, name, payload, stats, probe)
                probed[kind] = True
            elif kind == "map_repair_task":
                _drive_map_repair(at, inst, name, payload, stats)
            elif kind == "life_repair_task":
                _drive_life_repair(at, inst, name, payload, stats)
            elif kind == "ir_repair_task":
                _drive_ir_repair(at, inst, name, payload, stats)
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


def _walk_mission(at, mid: str, stats: Stats):
    at.session_state["_t_mid"] = mid
    at.run()
    _check(f"{mid}: initial render without exception", not at.exception, str(at.exception))
    if at.exception:
        return at
    total = at.session_state["_t_stage_count"]
    _check(f"{mid}: has 13 stages (12 interactive + completion)", total == 13, str(total))
    for idx in range(total - 1):
        if any("[item" in t or "[recon" in t for t in _texts(at)):
            stats.leaks.append(f"{mid}_{idx}: verdict markers on first render")
        try:
            ok = _drive_stage(at, mid, idx, stats)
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
    at = AppTest.from_function(_apptest_mission_app, default_timeout=240)
    final_at = None
    for mid in _RUN_IDS:
        _walk_mission(at, mid, stats)
        if mid == "CC-10.8":
            final_at = at
    print(f"(missions {_RUN_IDS}; stages driven {stats.stages}, wrong probes {stats.wrong_probes}, recon probes {stats.recon_probes}, map probes {stats.map_probes}, arrange probes {stats.arrange_probes}, "
          f"event probes {stats.event_probes}, classify probes {stats.classify_probes}, locked repair checks {stats.locked_checks}, undo checks {stats.undo_checks}, repairs {stats.repairs})")
    print(f"gate failures: {stats.gate_failures}; leaks: {stats.leaks}; bad keys: {_BAD_KEYS[:8]}")
    if not _FILTER:
        _check("96 interactive stages were driven", stats.stages == 96, str(stats.stages))
        _check("wrong answers were probed on graded choice stages", stats.wrong_probes >= 25, str(stats.wrong_probes))
        _check("wrong reconciliations were probed on prediction stages", stats.recon_probes >= 8, str(stats.recon_probes))
        _check("colliding maps were rejected on mapping stages", stats.map_probes >= 8, str(stats.map_probes))
        _check("wrong event sequences were rejected", stats.event_probes >= 3, str(stats.event_probes))
        _check("wrong orders were rejected", stats.arrange_probes >= 3, str(stats.arrange_probes))
        _check("wrong classifications were rejected", stats.classify_probes >= 1, str(stats.classify_probes))
        _check("repair edit controls stayed locked until the diagnosis was correct (the 6 edit-based repair stages: 1 IR, 4 storage-map, 1 lifetime)", stats.locked_checks >= 6, str(stats.locked_checks))
        _check("a wrong edit was undone on every one of the 6 edit-based repairs", stats.undo_checks >= 6, str(stats.undo_checks))
        _check("every wrong answer was rejected and never revealed the answer", not stats.gate_failures, "; ".join(stats.gate_failures[:5]))
        _check("no prediction stage leaked engine output before commit", not stats.leaks and stats.leak_checks >= 8, f"{stats.leaks[:5]} ({stats.leak_checks})")
        _check("every answer key is one of its rendered options", not _BAD_KEYS, "; ".join(_BAD_KEYS[:6]))
        leaky = []
        for (inst, name), (kind, payload, kw) in _REC.items():
            if kind != "choice_task":
                continue
            for it in payload[0]:
                if isinstance(it.correct, str) and len(it.correct) >= 14 and it.correct.lower() in it.principle.lower():
                    leaky.append(f"{inst}/{name}: {it.correct[:30]}")
        _check("no wrong-answer principle spells out the correct answer", not leaky, "; ".join(leaky[:5]))
    if final_at is not None and not final_at.exception and "CC-10.8" in _RUN_IDS:
        proj = final_at.session_state["cc_forge_project"]
        rc = proj["runtime_storage_contract"]
        _check("capstone: runtime storage status is runtime_storage_ready", rc["status"] == "runtime_storage_ready", str(rc["status"]))
        _check("capstone: the contract holds the model, policies, frame model and a verified storage map", rc["runtime_model_version"] and rc["canonical_frame_policy"] and rc["frame_model"]
               and any(e["id"] == "capstone_runtime_review" for e in rc["verified_storage_maps"]))
        _check("capstone: the dossier records a learner-built map and a verified repair", (rc["capstone_dossier"] or {}).get("learner_built") is True and (rc["capstone_dossier"] or {}).get("repair_verified") is True, str(rc["capstone_dossier"]))
        _check("capstone: arc status advanced", proj["arc_status"] == "Arc 10 complete", str(proj["arc_status"]))
        if _EQUIV:
            sym = final_at.session_state["cc_arc10_state"]["CC-10.8_2"]["sym"]["placed"]
            _check("equivalent-layout capstone: the learner's symbol map really used renamed cells", sorted(cell for _, _, cell in sym) != [f"slot{k}" for k in range(len(sym))], str(sym))
        if not _FILTER:
            log = final_at.session_state["cc_incident_log"]["incidents"]
            keys = {(i.get("details") or {}).get("key") for i in log}
            cats = {(i.get("details") or {}).get("category") for i in log}
            ids = [i["id"] for i in log]
            need = {"cc10_uninitialized", "cc10_slot_collision", "cc10_lifetime", "cc10_shadow_collision", "cc10_frame_layout", "cc10_region", "cc10_capstone_review"}
            _check("canonical Incident Log holds the Arc 10 incidents, no duplicate ids", need <= keys and len(ids) == len(set(ids)), str(sorted(need - keys)))
            _check("incident categories cover the Arc 10 categories the repairs file", {"UNINITIALIZED_ACCESS", "SLOT_COLLISION", "LIFETIME_ERROR", "SHADOWING_STORAGE_ERROR", "FRAME_LAYOUT_ERROR", "REGION_CLASSIFICATION_ERROR",
                                                                                          "CAPSTONE_RUNTIME_REVIEW"} <= cats, str(cats))
    print(f"{_total - len(_failures)}/{_total} checks passed.")
    sys.exit(1 if _failures else 0)


if __name__ == "__main__":
    _run()
