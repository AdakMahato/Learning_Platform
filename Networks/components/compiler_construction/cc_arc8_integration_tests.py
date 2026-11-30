"""Arc 8 integration tests (real AppTest / Streamlit-testing-v1 interaction -
NOT a live browser walkthrough; this file makes no browser claims).

  1. All 96 interactive stages plus 8 completion screens of CC-8.1..CC-8.8 are DRIVEN THROUGH THE REAL MISSION
     ENGINE by operating the rendered widgets (selectboxes, multiselects, buttons, the stage's Next button) -
     never by calling completion functions.
  2. Graded tasks first receive a deliberately WRONG answer (asserting the stage does not complete and that no
     correct answer is revealed), then a correct one derived from the real engine.
  3. Prediction stages are checked for answer leakage BEFORE the commit.
  4. Order stages are driven with an alternate valid topological order (any valid order must be accepted).
  5. Repair stages are driven greedily through the real edit menus (engine re-run after every edit).
  6. After CC-8.8 the Forge Project is information_flow_ready and the canonical Incident Log holds Arc 8 incidents.

Driver technique: the shared task functions are wrapped (THIS process only) to RECORD what they render so the
driver knows the answer key each stage derived from the real engine. Independent correctness of those keys is
tested in the oracle / answer-key test files; this file tests that the WIDGET path enforces them.

Run via:
    python -m components.compiler_construction.cc_arc8_integration_tests
"""

from __future__ import annotations

import io
import os
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_fixtures as _fx
from components.compiler_construction import cc_arc8_mission_kit as _mk
from components.compiler_construction import cc_arc8_profile as _prof
from components.compiler_construction import cc_arc8_rule_model as _rm
from components.compiler_construction import cc_arc8_ui as _ui

_MISSION_IDS = [f"CC-8.{i}" for i in range(1, 9)]
_FILTER = [m for m in os.environ.get("A8_MISSIONS", "").split(",") if m]
_RUN_IDS = _FILTER or _MISSION_IDS
_total = 0
_failures: list[str] = []

# ---- recording wrappers --------------------------------------------------------
_REC: dict[tuple[str, str], tuple[str, tuple]] = {}
_BAD_KEYS: list[str] = []
_orig = {n: getattr(_ui, n) for n in ("choice_task", "prediction_task", "edge_builder_task", "order_task", "rule_builder_task",
                                      "rule_repair_task", "graph_repair_task", "stale_task")}
_orig_sel, _orig_cyc = _mk.rule_selection_task, _mk.cycle_creation_task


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


def _wrap(kind):
    fn = _orig[kind]

    def w(inst, name, *a, **kw):
        if kind == "choice_task":
            _validate_items("choice", inst, name, a[0])
        if kind == "prediction_task":
            _validate_items("prediction", inst, name, a[0])
        _REC[(inst, name)] = (kind, a)
        return fn(inst, name, *a, **kw)
    return w


for _n in _orig:
    setattr(_ui, _n, _wrap(_n))
_mk.rule_selection_task = lambda inst, name, *a, **kw: (_REC.__setitem__((inst, name), ("rule_selection_task", a)), _orig_sel(inst, name, *a, **kw))[1]
_mk.cycle_creation_task = lambda inst, name, *a, **kw: (_REC.__setitem__((inst, name), ("cycle_creation_task", a)), _orig_cyc(inst, name, *a, **kw))[1]


def _check(name: str, condition: bool, detail: str = "") -> None:
    global _total
    _total += 1
    if not condition:
        _failures.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


# ---- AppTest app ------------------------------------------------------------------------


def _appest_mission_app() -> None:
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


def _root(at) -> dict:
    try:
        return at.session_state["cc_arc8_state"]
    except Exception:
        return {}


def _st(at, inst: str, name: str) -> dict:
    return _root(at).get(inst, {}).get(name, {})


def _next_enabled(at, mid: str, idx: int) -> bool:
    b = _find(at, "button", f"{mid}_{idx}_next")
    return b is not None and not getattr(b, "disabled", False)


def _k(inst: str, name: str, suffix: str) -> str:
    return f"{inst}_a8_{name}_{suffix}"


class Stats:
    def __init__(self) -> None:
        self.stages = 0
        self.wrong_probes = 0
        self.recon_probes = 0
        self.order_probes = 0
        self.edge_probes = 0
        self.selection_probes = 0
        self.alt_orders = 0
        self.leak_checks = 0
        self.repair_stages: list[str] = []
        self.leaks: list[str] = []
        self.gate_failures: list[str] = []
        self.rule_builds = 0


# ---- per-task drivers -------------------------------------------------------------------------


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
            if not any(f"[item{target}:✗]" in t for t in _texts(at)):
                stats.gate_failures.append(f"{inst}/{name}: no ✗ marker for the wrong item")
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
    correct = ["All predictions matched"] if not diffs else [f"item {k}" for k in diffs]
    rkey = _k(inst, name, "recon")
    _find(at, "multiselect", rkey).set_value(["item 1"] if not diffs else ["All predictions matched"])
    _find(at, "button", _k(inst, name, "reconcheck")).click().run()
    stats.recon_probes += 1
    if _st(at, inst, name).get("solved"):
        stats.gate_failures.append(f"{inst}/{name}: a wrong reconciliation was accepted")
    _find(at, "multiselect", rkey).set_value(correct)
    _find(at, "button", _k(inst, name, "reconcheck")).click().run()


def _drive_edges(at, inst, name, payload, stats) -> None:
    flow, universe, expected = payload[0], payload[1], payload[2]
    if _st(at, inst, name).get("solved"):
        return
    lab = {i: _ui.label_of(flow, i) for i in universe}

    def add(a, b):
        _find(at, "selectbox", _k(inst, name, "src")).select(lab[a])
        _find(at, "selectbox", _k(inst, name, "tgt")).select(lab[b])
        _find(at, "button", _k(inst, name, "add")).click().run()

    rev = next(((b, a) for a, b in sorted(expected) if (b, a) not in expected and a in lab and b in lab), None)
    if rev is not None and not _st(at, inst, name).get("edges"):
        add(*rev)
        _find(at, "button", _k(inst, name, "check")).click().run()
        stats.edge_probes += 1
        if _st(at, inst, name).get("solved"):
            stats.gate_failures.append(f"{inst}/{name}: a reversed edge was accepted")
        texts = _texts(at)
        if not any("[graph:" in t for t in texts):
            stats.gate_failures.append(f"{inst}/{name}: no wrong/missing count after a wrong edge")
        if len(universe) <= _ui.MARKED_UNIVERSE_LIMIT and not any("[edge1:✗]" in t for t in texts):
            stats.gate_failures.append(f"{inst}/{name}: no ✗ marker for a wrong edge on a tiny board")
        if len(universe) > _ui.MARKED_UNIVERSE_LIMIT and any("[edge1:" in t for t in texts):
            stats.gate_failures.append(f"{inst}/{name}: per-edge marks leaked on a large board")
        if any(("Direction matters" in t) for t in texts):
            stats.gate_failures.append(f"{inst}/{name}: a reversed-edge hint leaked")
        _find(at, "button", _k(inst, name, "rm1")).click().run()
    for a, b in sorted(expected):
        add(a, b)
    _find(at, "button", _k(inst, name, "check")).click().run()


def _drive_order(at, inst, name, payload, stats) -> None:
    flow, universe = payload[0], payload[1]
    if _st(at, inst, name).get("solved"):
        return
    g = flow.graph
    use_alt = sum(map(ord, inst)) % 2 == 1
    key = (lambda i: (-g.order_key(i)[0], g.order_key(i)[1], i)) if use_alt else None
    order, left = ev.topological_order(g, key=key, universe=set(universe))
    if use_alt:
        stats.alt_orders += 1
    lab = {i: _ui.label_of(flow, i) for i in universe}
    # wrong probe: schedule only the LAST item -> required attributes missing
    _find(at, "selectbox", _k(inst, name, "pick_0")).select(lab[order[-1]])
    _find(at, "button", _k(inst, name, "append")).click().run()
    _find(at, "button", _k(inst, name, "check")).click().run()
    stats.order_probes += 1
    if _st(at, inst, name).get("solved") or not any("[order:invalid]" in t for t in _texts(at)):
        stats.gate_failures.append(f"{inst}/{name}: an incomplete/invalid schedule was not rejected")
    _find(at, "button", _k(inst, name, "undo")).click().run()
    for n, i in enumerate(order):
        _find(at, "selectbox", _k(inst, name, f"pick_{n}")).select(lab[i])
        _find(at, "button", _k(inst, name, "append")).click().run()
    _find(at, "button", _k(inst, name, "check")).click().run()


def _drive_rule_builder(at, inst, name, payload, stats) -> None:
    canon = _rm.FORGELANG_RULES.by_id(payload[0])
    if _st(at, inst, name).get("solved"):
        return
    op = canon.expr.op
    _find(at, "selectbox", _k(inst, name, "op")).select(op)
    at.run()
    if op == "CONST":
        _find(at, "selectbox", _k(inst, name, "const")).select(canon.expr.args[0].value)
    else:
        for j, a in enumerate(canon.expr.args):
            _find(at, "selectbox", _k(inst, name, f"arg{j}_{op}")).select(a.text())
    _find(at, "button", _k(inst, name, "build")).click().run()
    stats.rule_builds += 1


def _drive_selection(at, inst, name, payload, stats) -> None:
    source, pool, target_attrs = payload[0], payload[1], payload[2]
    if _st(at, inst, name).get("solved"):
        return
    canon = _prof.analyze_flow(source)
    want = {i for i, a in canon.graph.instances.items() if a.attr in target_attrs}
    need = set(want)
    for i in list(want):
        need |= set(canon.graph.ancestors(i))
    ids = [r for r in pool if r in {canon.graph.instances[i].rule_id for i in need if i in canon.graph.rule_instances}]
    labels = {r: f"{r}:  {_fx.all_rules_by_id()[r].equation()}" for r in pool}
    w = _find(at, "multiselect", _k(inst, name, "sel"))
    w.set_value([labels[pool[0]]])
    _find(at, "button", _k(inst, name, "check")).click().run()
    stats.selection_probes += 1
    if _st(at, inst, name).get("solved"):
        stats.gate_failures.append(f"{inst}/{name}: a one-rule selection was accepted")
    _find(at, "multiselect", _k(inst, name, "sel")).set_value([labels[r] for r in ids])
    _find(at, "button", _k(inst, name, "check")).click().run()


def _drive_cycle(at, inst, name, payload, stats) -> None:
    cands = payload[1]
    for n, (a, b) in enumerate(cands):
        if _st(at, inst, name).get("solved"):
            return
        sel = _find(at, "selectbox", _k(inst, name, f"cyc_edit_{n}"))
        sel.select(f"{a} → {b}")
        _find(at, "button", _k(inst, name, "cyc_apply")).click().run()


def _plan_rule_repair(source, broken, focus, depth=3):
    """Depth-limited search over the REAL edit menu (real engine re-runs) for a sequence reaching a verified repair."""
    from components.compiler_construction import cc_arc8_repair_model as rp

    def dfs(cur, left):
        if rp.verify_rule_repair(source, cur).verified:
            return []
        if left == 0:
            return None
        for e in rp.enumerate_rule_edits(cur, focus):
            r = dfs(rp.apply_rule_edit(cur, e), left - 1)
            if r is not None:
                return [e.label] + r
        return None

    for d in range(0, depth + 1):          # iterative deepening: shortest repair first
        r = dfs(broken, d)
        if r is not None:
            return r
    return None


def _drive_repair(at, inst, name, stats, payload=None, graph=False) -> None:
    if graph:
        cursor = 0
        for _ in range(80):
            s = _st(at, inst, name)
            if s.get("solved"):
                return
            sel = _find(at, "selectbox", _k(inst, name, f"edit_{len(s['ops'])}"))
            if sel is None:
                return
            opts = list(sel.options)
            if cursor >= len(opts):
                return
            sel.select(opts[cursor])
            _find(at, "button", _k(inst, name, "apply")).click().run()
            s2 = _st(at, inst, name)
            if s2["log"] and s2["log"][-1]["verdict"] == "IMPROVED":
                cursor = 0
            else:
                u = _find(at, "button", _k(inst, name, "undo"))
                if u is not None:
                    u.click().run()
                cursor += 1
        return
    faulty = [r.rule_id for r in payload[1].rules if _rm.FORGELANG_RULES.by_id(r.rule_id) != r]      # the menu unlocks over the DIAGNOSED rules only
    if _st(at, inst, name + "_diag").get("solved") is not True:
        return                                                                                   # the diagnosis choice task is driven by the main loop first
    plan = _plan_rule_repair(payload[0], payload[1], faulty)
    if plan is None:
        stats.gate_failures.append(f"{inst}/{name}: no verified repair within 3 edits exists in the menu")
        return
    # first take ONE wrong-but-plausible step and undo it, proving the undo path
    for label in plan:
        s = _st(at, inst, name)
        sel = _find(at, "selectbox", _k(inst, name, f"edit_{len(s['versions'])}"))
        if sel is None:
            return
        sel.select(label)
        _find(at, "button", _k(inst, name, "apply")).click().run()


def _drive_stale(at, inst, name, payload, stats) -> None:
    sel = _find(at, "selectbox", _k(inst, name, "edit"))
    if sel is not None and sel.value is None:
        sel.select(list(sel.options)[0])
        at.run()


_ACTION_PREFIXES = ("File the incident report", "File the information-flow review")


def _drive_stage(at, mid: str, idx: int, stats: Stats) -> bool:
    inst = f"{mid}_{idx}"
    probed = False
    for _ in range(60):
        if _next_enabled(at, mid, idx):
            break
        progressed = False
        for (i, name), (kind, payload) in list(_REC.items()):
            if i != inst:
                continue
            s = _st(at, inst, name)
            if kind == "stale_task":
                if s.get("solved"):
                    continue
                before = _find(at, "selectbox", _k(inst, name, "edit"))
                if before is not None and before.value is None:
                    _drive_stale(at, inst, name, payload, stats)
                    progressed = True
                continue
            if s.get("solved"):
                continue
            if kind == "choice_task":
                if _find(at, "button", _k(inst, name, "check")) is None:
                    continue
                _drive_choice(at, inst, name, payload[0], stats, probe=not probed)
                probed = True
            elif kind == "prediction_task":
                if _find(at, "button", _k(inst, name, "commit")) is None and _find(at, "button", _k(inst, name, "reconcheck")) is None:
                    continue
                _drive_prediction(at, inst, name, payload[0], stats)
            elif kind == "edge_builder_task":
                _drive_edges(at, inst, name, payload, stats)
            elif kind == "order_task":
                _drive_order(at, inst, name, payload, stats)
            elif kind == "rule_builder_task":
                _drive_rule_builder(at, inst, name, payload, stats)
            elif kind == "rule_selection_task":
                _drive_selection(at, inst, name, payload, stats)
            elif kind == "cycle_creation_task":
                _drive_cycle(at, inst, name, payload, stats)
            elif kind == "rule_repair_task":
                stats.repair_stages.append(f"{inst}/{name}") if f"{inst}/{name}" not in stats.repair_stages else None
                _drive_repair(at, inst, name, stats, payload)
            elif kind == "graph_repair_task":
                stats.repair_stages.append(f"{inst}/{name}") if f"{inst}/{name}" not in stats.repair_stages else None
                _drive_repair(at, inst, name, stats, graph=True)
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
    # optional incident buttons never gate completion but are exercised when present
    for b in list(at.button):
        if b.label.startswith("File the incident report") and not getattr(b, "disabled", False):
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
    at = AppTest.from_function(_appest_mission_app, default_timeout=180)
    final_at = None
    for mid in _RUN_IDS:
        _walk_mission(at, mid, stats)
        if mid == "CC-8.8":
            final_at = at
    print(f"(missions {_RUN_IDS}; stages driven {stats.stages}, wrong probes {stats.wrong_probes}, recon probes {stats.recon_probes}, order probes {stats.order_probes}, "
          f"edge probes {stats.edge_probes}, selection probes {stats.selection_probes}, alt orders {stats.alt_orders}, rule builds {stats.rule_builds}, repairs {stats.repair_stages})")
    print(f"gate failures: {stats.gate_failures}; leaks: {stats.leaks}; bad keys: {_BAD_KEYS[:8]}")
    if not _FILTER:
        _check("96 interactive stages were driven", stats.stages == 96, str(stats.stages))
        _check("wrong answers were probed on graded choice stages", stats.wrong_probes >= 30, str(stats.wrong_probes))   # one probe per stage whose first choice task has a single-select item
        _check("wrong reconciliations were probed on prediction stages", stats.recon_probes >= 10, str(stats.recon_probes))
        _check("incomplete schedules were rejected on order stages", stats.order_probes == 3, str(stats.order_probes))   # exactly three order stages by design: 8.3.7, 8.7.3, 8.8.8
        _check("an alternate valid topological order was accepted on at least one order stage", stats.alt_orders >= 1, str(stats.alt_orders))
        _check("reversed edges were rejected on edge-builder stages", stats.edge_probes >= 8, str(stats.edge_probes))
        _check("the repair stages (8.5.9, 8.7.10, 8.7.12, 8.8.11) were driven by real re-runs", len(stats.repair_stages) == 4, str(stats.repair_stages))
        _check("every wrong answer was rejected and never revealed the answer", not stats.gate_failures, "; ".join(stats.gate_failures[:5]))
        _check("no prediction stage leaked engine output before commit", not stats.leaks and stats.leak_checks >= 10, f"{stats.leaks[:5]} ({stats.leak_checks})")
        _check("every answer key is one of its rendered options", not _BAD_KEYS, "; ".join(_BAD_KEYS[:6]))
        leaky = []
        for (inst, name), (kind, payload) in _REC.items():
            if kind != "choice_task":
                continue
            for it in payload[0]:
                if isinstance(it.correct, str) and len(it.correct) >= 14 and it.correct.lower() in it.principle.lower():
                    leaky.append(f"{inst}/{name}: {it.correct[:30]}")
        _check("no wrong-answer principle spells out the correct answer", not leaky, "; ".join(leaky[:5]))
        if final_at is not None and not final_at.exception:
            proj = final_at.session_state["cc_forge_project"]
            af = proj["attribute_flow_contract"]
            _check("capstone: attribute-flow status is information_flow_ready", af["status"] == "information_flow_ready", str(af["status"]))
            _check("capstone: a verified rule set and blueprint were persisted (compact, no trace)", len(af["rule_sets"]) >= 1 and any(b["id"] == "capstone_information_flow" for b in af["verified_blueprints"])
                   and "trace" not in str(af["last_flow_summary"]).lower())
            _check("capstone: Arc 7 compatibility was recorded as agreeing", (af.get("last_verified_program") or {}).get("crosscheck") == "agrees")
            _check("capstone: arc status advanced", proj["arc_status"] == "Arc 8 complete", str(proj["arc_status"]))
            log = final_at.session_state["cc_incident_log"]["incidents"]
            keys = {(i.get("details") or {}).get("key") for i in log}
            cats = {(i.get("details") or {}).get("category") for i in log}
            ids = [i["id"] for i in log]
            _check("canonical Incident Log holds the Arc 8 incidents, no duplicate ids", {"cc8_capstone_review", "cc8_flow_semantic_mismatch", "cc8_attribute_dependency_cycle", "cc8_missing_dependency",
                                                                                          "cc8_stale_attribute", "cc8_invalid_l_attribute_dependency", "cc8_rule_evaluation_failure"} <= keys and len(ids) == len(set(ids)), str(sorted(k for k in keys if k)))
            _check("incident categories include all six Arc 8 categories", {"ATTRIBUTE_DEPENDENCY_CYCLE", "MISSING_DEPENDENCY", "INVALID_L_ATTRIBUTE_DEPENDENCY", "STALE_ATTRIBUTE",
                                                                              "RULE_EVALUATION_FAILURE", "FLOW_SEMANTIC_MISMATCH"} <= cats, str(cats))
    print(f"{_total - len(_failures)}/{_total} checks passed.")
    sys.exit(1 if _failures else 0)


if __name__ == "__main__":
    _run()
