"""Arc 9 integration tests (real AppTest / Streamlit-testing-v1 interaction - NOT a live browser walkthrough; this file makes no browser claims).

  1. All 96 interactive stages plus the 8 completion screens of CC-9.1..CC-9.8 are DRIVEN THROUGH THE REAL MISSION ENGINE by operating the
     rendered widgets (selectboxes, multiselects, buttons, the stage's Next button) - never by calling completion functions.
  2. Graded tasks first receive a deliberately WRONG answer (asserting the stage does not complete and that the correct answer is not revealed),
     then a correct one derived from the real engine.
  3. Prediction stages are checked for answer leakage BEFORE the commit.
  4. Repair stages are checked to stay LOCKED until the diagnosis is right, then driven through the real edit menus (engine re-run after every edit),
     including one wrong edit that is undone.
  5. The capstone stages 9.8.9-9.8.12 are driven from the learner's OWN built pieces (the unit is assembled from what the learner constructed).
  6. After CC-9.8 the Forge Project is ir_ready and the canonical Incident Log holds the Arc 9 incidents.

Driver technique: the shared task functions are wrapped (THIS process only) to RECORD what they render so the driver knows the answer key each stage derived
from the real engine. Independent correctness of those keys is tested in the oracle / answer-key files; this file tests that the WIDGET path enforces them.

Run via:
    python -m components.compiler_construction.cc_arc9_integration_tests
"""

from __future__ import annotations

import io
import os
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc9_faults as _faults
from components.compiler_construction import cc_arc9_ir_model as _ir
from components.compiler_construction import cc_arc9_profile as _prof
from components.compiler_construction import cc_arc9_ui as _ui

_MISSION_IDS = [f"CC-9.{i}" for i in range(1, 9)]
_FILTER = [m for m in os.environ.get("A9_MISSIONS", "").split(",") if m]
_EQUIV = bool(os.environ.get("A9_EQUIV"))      # build capstone piece A as a VALID EQUIVALENT (independent declarations in the other order)
_RUN_IDS = _FILTER or _MISSION_IDS
_total = 0
_failures: list[str] = []

# ---- recording wrappers --------------------------------------------------------------------------
_REC: dict[tuple[str, str], tuple[str, tuple, dict]] = {}
_BAD_KEYS: list[str] = []
_TASKS = ("choice_task", "prediction_task", "instruction_builder_task", "sequence_builder_task", "arrange_task", "leaders_task", "cfg_edges_task", "ir_repair_task")
_orig = {n: getattr(_ui, n) for n in _TASKS}


def _validate_items(kind, inst, name, items) -> None:
    for k, it in enumerate(items, 1):
        if kind == "choice":
            ok = all(c in it.options for c in it.correct) if it.multi else it.correct in it.options
            if not ok:
                _BAD_KEYS.append(f"{inst}/{name} item{k}: correct {it.correct!r} not in options")
            if len(set(it.options)) != len(it.options):
                _BAD_KEYS.append(f"{inst}/{name} item{k}: duplicate options")
        elif it.actual not in it.options:
            _BAD_KEYS.append(f"{inst}/{name} item{k}: actual {it.actual!r} not in options")
        elif len(set(it.options)) != len(it.options):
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
        return at.session_state["cc_arc9_state"].get(inst, {}).get(name, {})
    except Exception:
        return {}


def _next_enabled(at, mid: str, idx: int) -> bool:
    b = _find(at, "button", f"{mid}_{idx}_next")
    return b is not None and not getattr(b, "disabled", False)


def _k(inst: str, name: str, suffix: str) -> str:
    return f"{inst}_a9_{name}_{suffix}"


class Stats:
    def __init__(self) -> None:
        self.stages = 0
        self.wrong_probes = 0
        self.recon_probes = 0
        self.builder_probes = 0
        self.sequence_probes = 0
        self.arrange_probes = 0
        self.leader_probes = 0
        self.edge_probes = 0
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


def _fill(at, inst, name, suffix, ins, opts) -> bool:
    """Operate the structured instruction widgets for `ins`; returns False if a widget is missing."""
    def sel(part, value):
        w = _find(at, "selectbox", _k(inst, name, f"{part}{suffix}"))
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
    K = _ir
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
    elif ins.kind in (K.LABEL, K.JUMP):
        ok = sel("a", ins.a.name)
    elif ins.kind == K.CJUMP:
        ok = sel("a", ins.a.name) and sel("b", ins.b.name) and sel("c", ins.c.name)
    at.run()
    return ok


def _wrong_instruction(expected, opts):
    """A plausible WRONG instruction of a different kind (never the expected one)."""
    t = opts.temps[0] if opts.temps else "t0"
    return _ir.Instr(_ir.PRINT, None, _ir.Temp(t)) if expected.kind != _ir.PRINT else _ir.Instr(_ir.CONST, _ir.Temp(t), _ir.Lit(7))


def _drive_builder(at, inst, name, payload, stats, probe) -> None:
    expected, opts = payload[0], payload[1]
    if _st(at, inst, name).get("solved"):
        return
    if probe and not _st(at, inst, name).get("verdict"):
        if _fill(at, inst, name, "", _wrong_instruction(expected, opts), opts):
            _find(at, "button", _k(inst, name, "check")).click().run()
            stats.builder_probes += 1
            if _st(at, inst, name).get("solved"):
                stats.gate_failures.append(f"{inst}/{name}: a wrong instruction was accepted")
            if expected.text() in " ".join(_texts(at)).replace("  ", " ") and any("[instr:✗]" in t and expected.text() in t for t in _texts(at)):
                stats.gate_failures.append(f"{inst}/{name}: the expected instruction was revealed")
    if not _fill(at, inst, name, "", expected, opts):
        stats.gate_failures.append(f"{inst}/{name}: instruction widgets missing")
        return
    _find(at, "button", _k(inst, name, "check")).click().run()


def _drive_sequence(at, inst, name, payload, stats, probe) -> None:
    expected, opts = payload[0], payload[1]
    if _EQUIV and name == "A" and len(expected) == 4:
        expected = [expected[2], expected[3], expected[0], expected[1]]
    s = _st(at, inst, name)
    if s.get("solved"):
        return
    if probe and not s.get("seq") and len(expected) > 1:
        # wrong probe: leave out the first instruction
        for n, ins in enumerate(expected[1:]):
            _fill(at, inst, name, f"_{n}", ins, opts)
            _find(at, "button", _k(inst, name, "append")).click().run()
        _find(at, "button", _k(inst, name, "check")).click().run()
        stats.sequence_probes += 1
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{inst}/{name}: an incomplete sequence was accepted")
        clear = _find(at, "button", _k(inst, name, "clear"))
        if clear is not None:
            clear.click().run()
    n0 = len(_st(at, inst, name).get("seq", []))
    for n, ins in enumerate(expected[n0:], n0):
        if not _fill(at, inst, name, f"_{n}", ins, opts):
            stats.gate_failures.append(f"{inst}/{name}: widgets missing at instruction {n}")
            return
        _find(at, "button", _k(inst, name, "append")).click().run()
    _find(at, "button", _k(inst, name, "check")).click().run()


def _drive_arrange(at, inst, name, payload, stats, probe) -> None:
    items, expected = payload[0], payload[1]
    lab = {k: l for k, l in items}
    s = _st(at, inst, name)
    if s.get("solved"):
        return
    if probe and not s.get("order") and len(expected) > 1:
        w = _find(at, "selectbox", _k(inst, name, "pick_0"))
        w.select(lab[expected[-1]])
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


def _drive_leaders(at, inst, name, payload, stats, probe) -> None:
    unit, expected = payload[0], payload[1]
    if _st(at, inst, name).get("solved"):
        return
    label = lambda n: f"{n}: {unit.instructions[n].text()}"
    w = _find(at, "multiselect", _k(inst, name, "sel"))
    if probe:
        w.set_value([label(0)])
        _find(at, "button", _k(inst, name, "check")).click().run()
        stats.leader_probes += 1
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{inst}/{name}: a wrong leader set was accepted")
        w = _find(at, "multiselect", _k(inst, name, "sel"))
    w.set_value([label(n) for n in sorted(expected)])
    _find(at, "button", _k(inst, name, "check")).click().run()


def _drive_edges(at, inst, name, payload, stats, probe) -> None:
    block_ids, expected = payload[0], set(payload[1])
    if _st(at, inst, name).get("solved"):
        return

    def add(e):
        _find(at, "selectbox", _k(inst, name, "src")).select(e[0])
        _find(at, "selectbox", _k(inst, name, "dst")).select(e[1])
        _find(at, "selectbox", _k(inst, name, "kind")).select(e[2])
        _find(at, "button", _k(inst, name, "add")).click().run()

    if probe and not _st(at, inst, name).get("edges"):
        fake = (block_ids[-1], block_ids[0], "jump")
        add(fake)
        _find(at, "button", _k(inst, name, "check")).click().run()
        stats.edge_probes += 1
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{inst}/{name}: an unjustified edge was accepted")
        _find(at, "button", _k(inst, name, "rm1")).click().run()
    # remove any drafted edge that is not justified (repair variant), highest index first
    for _ in range(10):
        cur = [tuple(e) for e in _st(at, inst, name).get("edges", [])]
        bad = [i for i, e in enumerate(cur, 1) if e not in expected]
        if not bad:
            break
        _find(at, "button", _k(inst, name, f"rm{bad[-1]}")).click().run()
    have = {tuple(e) for e in _st(at, inst, name).get("edges", [])}
    for e in sorted(expected - have):
        add(e)
    _find(at, "button", _k(inst, name, "check")).click().run()


def _diff_edit(current, canon):
    ct, kt = [i.text() for i in current.instructions], [i.text() for i in canon.instructions]
    first = next((i for i in range(min(len(ct), len(kt))) if ct[i] != kt[i]), None)
    if len(ct) == len(kt):
        return (_faults.REPLACE, first, canon.instructions[first]) if first is not None else None
    if len(ct) < len(kt):
        at_ = first if first is not None else len(ct)
        return (_faults.INSERT, at_, canon.instructions[at_])
    at_ = first if first is not None else len(ct) - 1
    return (_faults.DELETE, at_, None)


def _drive_repair(at, inst, name, payload, stats) -> None:
    source, broken, faulty_index, invariant, opts = payload[:5]
    key = f"{inst}/{name}"
    if key not in stats.repairs:
        stats.repairs.append(key)
    if _st(at, inst, name).get("solved"):
        return
    diag_solved = _st(at, inst, name + "_diag").get("solved") is True
    if not diag_solved:
        if _find(at, "selectbox", _k(inst, name, "op_1")) is None:
            stats.locked_checks += 1
        else:
            stats.gate_failures.append(f"{key}: edit controls were available before the diagnosis")
        return
    canon = _prof.build_program(source).unit
    s = _st(at, inst, name)
    if len(s["versions"]) == 1 and _find(at, "selectbox", _k(inst, name, "op_1")) is not None:
        # one wrong edit (delete the first instruction), then undo it
        _find(at, "selectbox", _k(inst, name, "op_1")).select(_faults.DELETE)
        at.run()
        _find(at, "selectbox", _k(inst, name, "at_1")).select(list(_find(at, "selectbox", _k(inst, name, "at_1")).options)[0])
        _find(at, "button", _k(inst, name, "apply")).click().run()
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{key}: deleting an instruction solved the repair")
        u = _find(at, "button", _k(inst, name, "undo"))
        if u is not None:
            u.click().run()
            stats.undo_checks += 1
    for _ in range(5):
        s = _st(at, inst, name)
        if s.get("solved"):
            return
        current = s["versions"][-1]
        edit = _diff_edit(current, canon)
        if edit is None:
            stats.gate_failures.append(f"{key}: current version equals the canonical unit but is not solved")
            return
        op, idx, ins = edit
        v = len(s["versions"])
        _find(at, "selectbox", _k(inst, name, f"op_{v}")).select(op)
        at.run()
        pos = f"before {idx}" if op == _faults.INSERT else f"{idx}: {current.instructions[idx].text()}"
        _find(at, "selectbox", _k(inst, name, f"at_{v}")).select(pos)
        if ins is not None:
            if not _fill(at, inst, name, f"_v{v}", ins, opts):
                stats.gate_failures.append(f"{key}: repair instruction widgets missing")
                return
        _find(at, "button", _k(inst, name, "apply")).click().run()


_ACTION_PREFIXES = ("File the incident report", "File the IR review", "Save to the Compiler Forge")


def _drive_stage(at, mid: str, idx: int, stats: Stats) -> bool:
    inst = f"{mid}_{idx}"
    probed = {}
    for _ in range(80):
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
                _drive_choice(at, inst, name, payload[0], stats, probe=probe and not probed.get("choice_task"))
                probed["choice_task"] = True
            elif kind == "prediction_task":
                if _find(at, "button", _k(inst, name, "commit")) is None and _find(at, "button", _k(inst, name, "reconcheck")) is None:
                    continue
                _drive_prediction(at, inst, name, payload[0], stats)
            elif kind == "instruction_builder_task":
                _drive_builder(at, inst, name, payload[0:2], stats, probe)
                probed[kind] = True
            elif kind == "sequence_builder_task":
                _drive_sequence(at, inst, name, (payload[0], payload[1]), stats, probe)
                probed[kind] = True
            elif kind == "arrange_task":
                _drive_arrange(at, inst, name, payload, stats, probe)
                probed[kind] = True
            elif kind == "leaders_task":
                _drive_leaders(at, inst, name, (payload[0], payload[1]), stats, probe)
                probed[kind] = True
            elif kind == "cfg_edges_task":
                _drive_edges(at, inst, name, (payload[0], payload[1]), stats, probe)
                probed[kind] = True
            elif kind == "ir_repair_task":
                _drive_repair(at, inst, name, payload, stats)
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
        if mid == "CC-9.8":
            final_at = at
    print(f"(missions {_RUN_IDS}; stages driven {stats.stages}, wrong probes {stats.wrong_probes}, recon probes {stats.recon_probes}, builder probes {stats.builder_probes}, "
          f"sequence probes {stats.sequence_probes}, arrange probes {stats.arrange_probes}, leader probes {stats.leader_probes}, edge probes {stats.edge_probes}, "
          f"locked repair checks {stats.locked_checks}, undo checks {stats.undo_checks}, repairs {stats.repairs})")
    print(f"gate failures: {stats.gate_failures}; leaks: {stats.leaks}; bad keys: {_BAD_KEYS[:8]}")
    if not _FILTER:
        _check("96 interactive stages were driven", stats.stages == 96, str(stats.stages))
        _check("wrong answers were probed on graded choice stages", stats.wrong_probes >= 25, str(stats.wrong_probes))
        _check("wrong reconciliations were probed on prediction stages", stats.recon_probes >= 8, str(stats.recon_probes))
        _check("wrong single instructions were rejected", stats.builder_probes >= 3, str(stats.builder_probes))
        _check("incomplete sequences were rejected", stats.sequence_probes >= 8, str(stats.sequence_probes))
        _check("wrong orders were rejected", stats.arrange_probes >= 2, str(stats.arrange_probes))
        _check("wrong leader sets were rejected", stats.leader_probes >= 2, str(stats.leader_probes))
        _check("unjustified CFG edges were rejected", stats.edge_probes >= 3, str(stats.edge_probes))
        _check("repair edit controls stayed locked until the diagnosis was correct", stats.locked_checks >= 8, str(stats.locked_checks))
        _check("a wrong edit was undone on every repair", stats.undo_checks >= 8, str(stats.undo_checks))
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
        if final_at is not None and not final_at.exception:
            proj = final_at.session_state["cc_forge_project"]
            ic = proj["ir_contract"]
            _check("capstone: IR status is ir_ready", ic["status"] == "ir_ready", str(ic["status"]))
            _check("capstone: the IR contract holds the vocabulary, policies and a verified example",
                   len(ic["instruction_set"]) == 9 and ic["lowering_policy"] and any(e["id"] == "capstone_ir_review" for e in ic["verified_examples"]))
            _check("capstone: the evidence records a learner-built unit and a verified repair", (ic["capstone_evidence"] or {}).get("repair_verified") is True
                   and (ic["last_verified_program"] or {}).get("learner_built") is True, str(ic["capstone_evidence"]))
            _check("capstone: arc status advanced", proj["arc_status"] == "Arc 9 complete", str(proj["arc_status"]))
            log = final_at.session_state["cc_incident_log"]["incidents"]
            keys = {(i.get("details") or {}).get("key") for i in log}
            cats = {(i.get("details") or {}).get("category") for i in log}
            ids = [i["id"] for i in log]
            need = {"cc9_operand_order", "cc9_expr_undefined", "cc9_temp_reuse", "cc9_undefined_print", "cc9_wrong_symbol", "cc9_swapped_targets", "cc9_missing_join", "cc9_cfg_edges", "cc9_wrong_temp", "cc9_capstone_review"}
            _check("canonical Incident Log holds the Arc 9 incidents, no duplicate ids", need <= keys and len(ids) == len(set(ids)), str(sorted(need - keys)))
            _check("incident categories cover every Arc 9 category", {"IR_RULE_ERROR", "TEMPORARY_ERROR", "OPERAND_ERROR", "CONTROL_FLOW_ERROR", "CFG_ERROR", "SEMANTIC_DRIFT", "VALIDATION_ERROR", "CAPSTONE_IR_REVIEW"} <= cats, str(cats))
    if _EQUIV and final_at is not None and not final_at.exception:
        proj = final_at.session_state["cc_forge_project"]
        _check("equivalent-representation capstone: piece A was built reordered and the capstone still completes and files ir_ready",
               proj["ir_contract"]["status"] == "ir_ready" and (proj["ir_contract"]["capstone_evidence"] or {}).get("repair_verified") is True)
        cap = final_at.session_state["cc_arc9_state"]["CC-9.8_4"]["A"]["seq"]
        _check("equivalent-representation capstone: the stored piece really is the reordered one", [i.text() for i in cap][:2] == ["CONST t1, 5", "WRITE S_4, t1"], str([i.text() for i in cap]))
    print(f"{_total - len(_failures)}/{_total} checks passed.")
    sys.exit(1 if _failures else 0)


if __name__ == "__main__":
    _run()
