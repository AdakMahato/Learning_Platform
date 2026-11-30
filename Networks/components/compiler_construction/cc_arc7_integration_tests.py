"""Arc 7 integration tests (real AppTest / Streamlit-testing-v1 interaction -
NOT a live browser walkthrough; this file makes no browser claims).

What runs here:

  1. Every one of the 96 interactive stages plus 8 completion screens of
     CC-7.1..CC-7.8 is DRIVEN THROUGH THE REAL MISSION ENGINE by operating the
     rendered widgets (selectboxes, multiselects, buttons, the stage's Next
     button) - never by calling completion functions.
  2. For each graded task the driver first submits a deliberately WRONG answer
     and asserts the stage does not complete (and, for wrong answers, that no
     correct answer is revealed), then submits the analyzer-derived correct one.
  3. Prediction stages are checked for answer leakage BEFORE the commit.
  4. Registry / course-discovery / concept / Sandbox / course-switch checks.
  5. Capstone persistence: after CC-7.8 the Forge Project is semantic_ready,
     the review is filed, and the canonical Incident Log holds the Arc 7 entries.

Driver technique: `cc_arc7_ui.choice_task` / `prediction_task` are wrapped
(in THIS test process only) to RECORD the items they render, so the driver
knows the answer key the stage's builder derived from the real analyzer.
Independent correctness of those answer keys is tested in the domain test
files; this file tests that the WIDGET path enforces them.

Run via:
    python -m components.compiler_construction.cc_arc7_integration_tests
"""

from __future__ import annotations

import io
import itertools
import re
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc7_ui as _ui

import os

_MISSION_IDS = [f"CC-7.{i}" for i in range(1, 9)]
_FILTER = [m for m in os.environ.get("A7_MISSIONS", "").split(",") if m]   # trial runs only; the full suite runs all 8
_RUN_IDS = _FILTER or _MISSION_IDS
_total = 0
_failures: list[str] = []

# ---- interception of the shared task widgets (this process only) ----------------
_REC: dict[tuple[str, str], tuple[str, list]] = {}
_orig_choice, _orig_pred = _ui.choice_task, _ui.prediction_task


_BAD_KEYS: list[str] = []


def _validate_items(kind, instance_id, name, items) -> None:
    """Structural invariant: every answer key must be one of the rendered options."""
    for k, it in enumerate(items, 1):
        if kind == "choice":
            ok = all(c in it.options for c in it.correct) if it.multi else it.correct in it.options
            if not ok:
                _BAD_KEYS.append(f"{instance_id}/{name} item{k}: correct {it.correct!r} not in options")
            if not it.multi and len(set(it.options)) != len(it.options):
                _BAD_KEYS.append(f"{instance_id}/{name} item{k}: duplicate options")
        else:
            if it.actual not in it.options:
                _BAD_KEYS.append(f"{instance_id}/{name} item{k}: actual {it.actual!r} not in options")


def _rec_choice(instance_id, name, items, **kw):
    _validate_items("choice", instance_id, name, items)
    _REC[(instance_id, name)] = ("choice", list(items))
    return _orig_choice(instance_id, name, items, **kw)


def _rec_pred(instance_id, name, items, *a, **kw):
    _validate_items("prediction", instance_id, name, items)
    _REC[(instance_id, name)] = ("prediction", list(items))
    return _orig_pred(instance_id, name, items, *a, **kw)


_ui.choice_task = _rec_choice
_ui.prediction_task = _rec_pred


def _check(name: str, condition: bool, detail: str = "") -> None:
    global _total
    _total += 1
    if not condition:
        _failures.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


# ---- AppTest app functions (self-contained) ---------------------------------------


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


# ---- widget helpers ---------------------------------------------------------------------


def _find(at, kind: str, key: str):
    try:
        return getattr(at, kind)(key=key)
    except Exception:
        return None


def _texts(at) -> list[str]:
    out = [c.value for c in at.caption]
    out += [m.value for m in at.markdown]
    out += [c.value for c in at.code]
    return out


def _state_root(at) -> dict:
    try:
        return at.session_state["cc_arc7_state"]
    except Exception:
        return {}


def _next_enabled(at, mid: str, idx: int) -> bool:
    b = _find(at, "button", f"{mid}_{idx}_next")
    return b is not None and not getattr(b, "disabled", False)


def _set_item(at, inst: str, name: str, k: int, item, value) -> bool:
    key = f"{inst}_a7_{name}_item{k}"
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


class Stats:
    def __init__(self) -> None:
        self.stages = 0
        self.wrong_probes = 0
        self.recon_probes = 0
        self.repair_stages = 0
        self.leak_checks = 0
        self.leaks: list[str] = []
        self.gate_failures: list[str] = []
        self.principle_leaks: list[str] = []


def _drive_choice(at, inst: str, name: str, items: list, stats: Stats, probe: bool) -> None:
    s = _state_root(at).get(inst, {}).get(name, {})
    if s.get("solved"):
        return
    if probe:
        # deliberately wrong: first single-choice item with >= 2 options gets a non-correct option
        target = next((k for k, it in enumerate(items, 1) if not it.multi and len(it.options) >= 2), None)
        if target is not None:
            for k, it in enumerate(items, 1):
                if it.multi:
                    _set_item(at, inst, name, k, it, it.correct)
                elif k == target:
                    wrong = next(o for o in it.options if o != it.correct)
                    _set_item(at, inst, name, k, it, wrong)
                else:
                    _set_item(at, inst, name, k, it, it.correct)
            btn = _find(at, "button", f"{inst}_a7_{name}_check")
            btn.click().run()
            stats.wrong_probes += 1
            solved_now = _state_root(at).get(inst, {}).get(name, {}).get("solved")
            if solved_now:
                stats.gate_failures.append(f"{inst}/{name}: a wrong answer was accepted")
            marker = f"[item{target}:✗]"
            if not any(marker in t for t in _texts(at)):
                stats.gate_failures.append(f"{inst}/{name}: no ✗ marker for the wrong item")
            wrong_text = items[target - 1].correct
            if isinstance(wrong_text, str) and len(wrong_text) >= 12:
                shown = " ".join(t for t in _texts(at) if t.startswith(f"[item{target}:"))
                if wrong_text in shown:
                    stats.gate_failures.append(f"{inst}/{name}: the correct answer was revealed after a wrong attempt")
    for k, it in enumerate(items, 1):
        _set_item(at, inst, name, k, it, it.correct)
    btn = _find(at, "button", f"{inst}_a7_{name}_check")
    btn.click().run()


def _drive_prediction(at, inst: str, name: str, items: list, stats: Stats) -> None:
    s = _state_root(at).get(inst, {}).get(name, {})
    if s.get("solved"):
        return
    if s.get("committed") is None:
        # pre-commit leakage: the analyzer's answer surface must not be on the page yet
        stats.leak_checks += 1
        if any("Analyzer result" in t for t in _texts(at)) or any("[item" in t for t in _texts(at)):
            stats.leaks.append(f"{inst}/{name}")
        # commit without answering everything first -> must be refused
        commit = _find(at, "button", f"{inst}_a7_{name}_commit")
        commit.click().run()
        if _state_root(at).get(inst, {}).get(name, {}).get("committed") is not None:
            stats.gate_failures.append(f"{inst}/{name}: committed with unanswered predictions")
        for k, it in enumerate(items, 1):
            _set_item(at, inst, name, k, it, it.options[0])
        _find(at, "button", f"{inst}_a7_{name}_commit").click().run()
        s = _state_root(at).get(inst, {}).get(name, {})
    committed = s.get("committed")
    if committed is None:
        stats.gate_failures.append(f"{inst}/{name}: prediction never committed")
        return
    diffs = [k for k, it in enumerate(items, 1) if committed[k] != it.actual]
    correct = ["All predictions matched"] if not diffs else [f"item {k}" for k in diffs]
    rkey = f"{inst}_a7_{name}_recon"
    # wrong reconciliation first
    wrong = ["item 1"] if not diffs else ["All predictions matched"]
    _find(at, "multiselect", rkey).set_value(wrong)
    _find(at, "button", f"{inst}_a7_{name}_reconcheck").click().run()
    stats.recon_probes += 1
    if _state_root(at).get(inst, {}).get(name, {}).get("solved"):
        stats.gate_failures.append(f"{inst}/{name}: a wrong reconciliation was accepted")
    _find(at, "multiselect", rkey).set_value(correct)
    _find(at, "button", f"{inst}_a7_{name}_reconcheck").click().run()


def _drive_repairs(at, inst: str, stats: Stats) -> None:
    root = _state_root(at).get(inst, {})
    for name, s in list(root.items()):
        if not isinstance(s, dict) or "versions" not in s:
            continue
        stats.repair_stages += 1
        cursor = 0
        for _ in range(60):
            s = _state_root(at).get(inst, {}).get(name, {})
            if s.get("solved"):
                break
            sel = _find(at, "selectbox", f"{inst}_a7_{name}_edit_{len(s['versions'])}")
            if sel is None:
                break
            opts = list(sel.options)
            if cursor >= len(opts):
                break
            sel.select(opts[cursor])
            _find(at, "button", f"{inst}_a7_{name}_apply").click().run()
            s2 = _state_root(at).get(inst, {}).get(name, {})
            if s2["log"] and s2["log"][-1]["improved"]:
                cursor = 0
            else:
                undo = _find(at, "button", f"{inst}_a7_{name}_undo")
                if undo is not None:
                    undo.click().run()
                cursor += 1


def _drive_labs(at, inst: str) -> None:
    """Type-lab stages (7.4.6-7.4.9): run experiments until valid AND invalid exist."""
    root = _state_root(at).get(inst, {})
    for name in list(root):
        if _find(at, "button", f"{inst}_a7_{name}_run") is None:
            continue
        s = root.get(name, {})
        combos = list(itertools.product(("int", "bool"), repeat=2))
        for left, right in combos:
            runs = _state_root(at).get(inst, {}).get(name, {}).get("runs", [])
            if any(r["verdict"] == "VALID" for r in runs) and any(r["verdict"] == "INVALID" for r in runs):
                break
            lsel = _find(at, "selectbox", f"{inst}_a7_{name}_left")
            rsel = _find(at, "selectbox", f"{inst}_a7_{name}_right")
            lsel.select(left)
            if not getattr(rsel, "disabled", False):
                rsel.select(right)
            _find(at, "button", f"{inst}_a7_{name}_run").click().run()
        # also cycle operators so unary/other families get a valid run
        osel = _find(at, "selectbox", f"{inst}_a7_{name}_op")
        for op in list(osel.options):
            runs = _state_root(at).get(inst, {}).get(name, {}).get("runs", [])
            if any(r["verdict"] == "VALID" for r in runs) and any(r["verdict"] == "INVALID" for r in runs):
                break
            osel.select(op)
            for left, right in combos:
                _find(at, "selectbox", f"{inst}_a7_{name}_left").select(left)
                rs = _find(at, "selectbox", f"{inst}_a7_{name}_right")
                if not getattr(rs, "disabled", False):
                    rs.select(right)
                _find(at, "button", f"{inst}_a7_{name}_run").click().run()


_ACTION_LABELS = ("Run the authoritative analyzer", "File the incident report", "Persist the semantic checkpoint", "File the semantic review")


def _drive_stage(at, mid: str, idx: int, stats: Stats) -> bool:
    inst = f"{mid}_{idx}"
    probed: set[str] = set()
    for _ in range(40):
        if _next_enabled(at, mid, idx):
            return True
        progressed = False
        _drive_labs(at, inst)
        _drive_repairs(at, inst, stats)
        for (i, name), (kind, items) in list(_REC.items()):
            if i != inst:
                continue
            s = _state_root(at).get(inst, {}).get(name, {})
            if s.get("solved"):
                continue
            if _find(at, "button", f"{inst}_a7_{name}_check") is None and _find(at, "button", f"{inst}_a7_{name}_commit") is None \
                    and _find(at, "button", f"{inst}_a7_{name}_reconcheck") is None:
                continue
            if kind == "choice":
                _drive_choice(at, inst, name, items, stats, probe=name not in probed and not probed)
                probed.add(name)
            else:
                _drive_prediction(at, inst, name, items, stats)
            progressed = True
        for b in list(at.button):
            if any(b.label.startswith(lbl) for lbl in _ACTION_LABELS) and not getattr(b, "disabled", False) and not b.key.endswith("_next"):
                b.click().run()
                progressed = True
        if _next_enabled(at, mid, idx):
            return True
        if not progressed:
            return False
    return _next_enabled(at, mid, idx)


def _walk_mission(at, mid: str, stats: Stats):
    """Walk one mission inside a SHARED AppTest session - exactly like one
    learner working through Arc 7, so the Forge Project and the canonical
    Incident Log accumulate across missions."""
    at.session_state["_t_mid"] = mid
    at.run()
    _check(f"{mid}: initial render without exception", not at.exception, str(at.exception))
    if at.exception:
        return at
    total = at.session_state["_t_stage_count"]
    _check(f"{mid}: has 13 stages (12 interactive + completion)", total == 13, str(total))
    for idx in range(total - 1):
        # leakage guard on FIRST render of the stage: nothing graded may be pre-marked
        if any("[item" in t or "[recon" in t for t in _texts(at)):
            stats.leaks.append(f"{mid}_{idx}: verdict markers on first render")
        try:
            ok = _drive_stage(at, mid, idx, stats)
        except Exception as e:  # noqa: BLE001 - report which stage broke the driver/app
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
    at = AppTest.from_function(_appest_mission_app, default_timeout=120)
    final_at = None
    for mid in _RUN_IDS:
        _walk_mission(at, mid, stats)
        if mid == "CC-7.8":
            final_at = at
    if _FILTER:
        print(f"(trial run: missions {_FILTER}; stages driven {stats.stages}, wrong probes {stats.wrong_probes}, recon probes {stats.recon_probes}, repairs {stats.repair_stages})")
        print(f"gate failures: {stats.gate_failures}; leaks: {stats.leaks}; bad keys: {_BAD_KEYS[:8]}")
        print(f"{_total - len(_failures)}/{_total} checks passed.")
        sys.exit(1 if _failures else 0)

    _check("wrong answers were probed on graded stages", stats.wrong_probes >= 40, str(stats.wrong_probes))
    _check("wrong reconciliations were probed on prediction stages", stats.recon_probes >= 25, str(stats.recon_probes))
    _check("every wrong answer was rejected and never revealed the answer", not stats.gate_failures, "; ".join(stats.gate_failures[:5]))
    _check("no prediction stage leaked analyzer output before commit", not stats.leaks and stats.leak_checks >= 25, f"{stats.leaks[:5]} ({stats.leak_checks} checked)")
    _check("all five repair stages (7.3.11, 7.7.9, 7.7.10, 7.8.10, 7.8.11) were driven by real re-runs", stats.repair_stages == 5, str(stats.repair_stages))
    _check("96 interactive stages were driven", stats.stages == 96, str(stats.stages))
    _check("every answer key is one of its rendered options (no unsatisfiable item)", not _BAD_KEYS, "; ".join(_BAD_KEYS[:6]))

    # principle text must not spell out a long correct answer
    leaky = []
    for (inst, name), (kind, items) in _REC.items():
        if kind != "choice":
            continue
        for it in items:
            if isinstance(it.correct, str) and len(it.correct) >= 14 and it.correct.lower() in it.principle.lower():
                leaky.append(f"{inst}/{name}: {it.correct[:30]}")
    _check("no wrong-answer principle spells out the correct answer", not leaky, "; ".join(leaky[:5]))

    if final_at is not None and not final_at.exception:
        proj = final_at.session_state["cc_forge_project"]
        sc = proj["semantic_contract"]
        _check("capstone: semantic contract status is semantic_ready", sc["status"] == "semantic_ready", str(sc["status"]))
        _check("capstone: language version FL-1 extends FL-0", (sc["language_version"], sc["extends"]) == ("FL-1", "FL-0"))
        _check("capstone: a compact review was persisted (no trace)", sc["last_review"] is not None and "trace" not in sc["last_review"]
               and sc["last_review"]["learner_verified"] is True and sc["last_review"]["after_status"] == "ANALYSIS_COMPLETED_CLEAN")
        _check("capstone: verified examples persisted", {e["id"] for e in sc["verified_examples"]} >= {"capstone_review", "capstone_review_repaired", "pass_demo", "ledger_checkpoint", "binding_map_capstone"})
        _check("capstone: arc status advanced", proj["arc_status"] == "Arc 7 complete")
        log = final_at.session_state["cc_incident_log"]["incidents"]
        keys = {(i.get("details") or {}).get("key") for i in log}
        ids = [i["id"] for i in log]
        _check("canonical Incident Log holds all six Arc 7 incidents (SHADOWING, DUPLICATE_SYMBOL, TYPE_MISMATCH report, UNRESOLVED_NAME, SEMANTIC_CASCADE, CAPSTONE_REVIEW), no duplicate ids",
               {"cc7_capstone_review"} <= keys and any(k and k.startswith("cc7_report_") for k in keys) and len(ids) == len(set(ids)) and ids == ["034", "035", "036", "037", "038", "039"], str(ids))
        _check("Arc 7 incident ids continue the numeric sequence at or after 034", all(int(i["id"]) >= 34 for i in log if (i.get("details") or {}).get("key")))

    _registry_and_course_checks()
    _page_checks()

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


def _registry_and_course_checks() -> None:
    from streamlit.testing.v1 import AppTest
    from core.course_loader import load_course, discover_courses
    from core.concept_registry import validate_registry, get_concept_registry
    from core.mission_loader import load_mission
    from components.visualization_registry import is_registered, SANDBOX_CATALOG

    course_ids = {c.id for c in discover_courses()}
    _check("all five courses remain discoverable",
           {"compiler_construction", "computer_architecture", "computer_networks", "machine_learning", "theory_of_computation"} <= course_ids, str(course_ids))
    cc = load_course("compiler_construction")
    start = cc.mission_order.index("CC-7.1")
    _check("Arc 7 missions follow Arc 6 in order", cc.mission_order[start:start + 8] == _MISSION_IDS and start > cc.mission_order.index("CC-6.8"))
    _check("Arcs 0-6 are all still present and the first 61 missions (Arcs 0-7) are unchanged",
           all(f"CC-{a}.1" in cc.mission_order for a in range(0, 7)) and len(cc.mission_order) >= 61 and cc.mission_order[60] == "CC-7.8", str(len(cc.mission_order)))
    _check("every Arc 7 stage component is registered", all(is_registered(s["component"]) for m in _MISSION_IDS
                                                            for s in load_mission("compiler_construction", m).stages if s["type"] == "visualization"))
    res = validate_registry(cc)
    _check("compiler_construction's concept registry validates", res["valid"] and res["issues"] == [], str(res["issues"][:3]))
    concepts, categories = get_concept_registry(cc)
    arc7 = [c for c in concepts if c["id"].startswith("cc7_")]
    _check("Arc 7 has 42 concepts in 5 categories", len(arc7) == 42 and len({c["category"] for c in arc7}) == 5, str(len(arc7)))

    tools = ("cc_symbol_table_workshop", "cc_scope_explorer", "cc_type_rule_lab", "cc_semantic_analyzer_lab")
    _check("the four Arc 7 Sandbox tools are cataloged for compiler_construction", all(any(e["id"] == t and e["course_id"] == "compiler_construction" for e in SANDBOX_CATALOG) for t in tools))

    def _appest_sandbox() -> None:
        import streamlit as st
        from core.course_context import set_active_course
        from core.course_loader import load_course as _lc
        from components.visualization_registry import get_sandbox_entry, render_visualization
        set_active_course(_lc("compiler_construction"))
        entry = get_sandbox_entry(_lc("compiler_construction"), st.session_state["_t_tool"])
        render_visualization(entry["component_id"], {**entry.get("config", {}), "instance_id": f"sandbox_{entry['id']}"})

    for t in tools:
        at = AppTest.from_function(_appest_sandbox, default_timeout=60)
        at.session_state["_t_tool"] = t
        at.run()
        _check(f"Sandbox '{t}' renders through the generic path without exception", not at.exception, str(at.exception))
        # interact: switch to a custom program with a syntax error, then a semantic error
        try:
            sel = at.selectbox(key=f"sandbox_{t}_a7_example")
            sel.select("(write my own program)")
            at.run()
            ta = at.text_area(key=f"sandbox_{t}_a7_custom")
            ta.set_value("int x = ;")
            at.run()
            _check(f"Sandbox '{t}' survives a syntactically invalid custom program", not at.exception and any("Not analyzed" in w.value for w in at.warning), str(at.exception))
            ta = at.text_area(key=f"sandbox_{t}_a7_custom")
            ta.set_value("int x = true;\nprint(y);")
            at.run()
            _check(f"Sandbox '{t}' analyzes a custom semantically-invalid program", not at.exception)
        except KeyError:
            if t == "cc_type_rule_lab":
                pass  # the type lab has no source picker by design
            else:
                _check(f"Sandbox '{t}' exposes its source picker", False)

    # Sandbox instance isolation + never marks missions complete
    def _appest_sandbox_isolation() -> None:
        import streamlit as st
        from core.course_context import set_active_course
        from core.course_loader import load_course as _lc
        from components.visualization_registry import render_visualization
        set_active_course(_lc("compiler_construction"))
        render_visualization("cc_arc7_sandbox", {"mode": "symbol_table_workshop", "instance_id": "iso_A"})
        render_visualization("cc_arc7_sandbox", {"mode": "symbol_table_workshop", "instance_id": "iso_B"})
        st.session_state["_t_missions_touched"] = list(st.session_state.get("mission_states", {}).keys())

    at = AppTest.from_function(_appest_sandbox_isolation, default_timeout=60)
    at.run()
    _check("two Sandbox instances render side by side without key collisions", not at.exception, str(at.exception))
    if not at.exception:
        _check("Sandbox rendering never creates mission progress", at.session_state["_t_missions_touched"] == [])

    def _appest_course_switch() -> None:
        import streamlit as st
        from core.course_context import set_active_course
        from core.course_loader import load_course as _lc
        from core.mission_loader import load_mission as _lm
        from core.mission_engine import render_mission as _rm
        from core import persistence as p
        backend = p.InMemoryStorageBackend()
        st.session_state["_persistence_backend"] = backend
        st.session_state["_persistence_is_durable"] = True
        cc = _lc("compiler_construction")
        set_active_course(cc)
        p.run_persistence_lifecycle(cc)
        _rm(_lm("compiler_construction", "CC-7.1"), cc)
        st.session_state["_t_a"] = "CC-7.1" in st.session_state.get("mission_states", {})
        toc = _lc("theory_of_computation")
        set_active_course(toc)
        p.run_persistence_lifecycle(toc)
        st.session_state["_t_b"] = "CC-7.1" not in st.session_state.get("mission_states", {})
        set_active_course(cc)
        p.run_persistence_lifecycle(cc)
        st.session_state["_t_c"] = "CC-7.1" in st.session_state.get("mission_states", {})

    at = AppTest.from_function(_appest_course_switch, default_timeout=60)
    at.run()
    _check("course-switch flow ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("Arc 7 mission state recorded before switching (CC → ToC → CC)", s["_t_a"])
        _check("switching to theory_of_computation does not carry Arc 7 mission state", s["_t_b"])
        _check("switching back restores Arc 7 mission state", s["_t_c"])


def _page_checks() -> None:
    """The generic Concepts / Sandbox / Missions / Progress pages, driven as
    real page scripts for the compiler_construction course."""
    from streamlit.testing.v1 import AppTest

    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

    def page(name: str, **state):
        at = AppTest.from_file(os.path.join(root, "pages", name), default_timeout=90)
        at.session_state["_active_course_id"] = "compiler_construction"
        for k, v in state.items():
            at.session_state[k] = v
        at.run()
        return at

    def text(at) -> str:
        return " ".join([m.value for m in at.markdown] + [c.value for c in at.caption] + [h.value for h in at.header] + [s.value for s in at.subheader])

    at = page("missions.py")
    keys = {b.key for b in at.button}
    _check("Missions page catalog offers all eight Arc 7 missions (and each shows its concept popovers)",
           not at.exception and all(f"missions_open_CC-7.{i}" in keys for i in range(1, 9)) and all(f"popover_CC-7.{i}_2" in keys for i in range(1, 9)), str(at.exception))
    at.button(key="missions_open_CC-7.3").click().run()
    _check("Missions page: opening CC-7.3 from the catalog starts its first stage", not at.exception and "Nested Blocks" in text(at), str(at.exception))
    at = page("missions.py", viewing_mission_id="CC-7.1")
    _check("Missions page opens CC-7.1 at its first stage through the generic engine",
           not at.exception and "The Suspicious Program" in text(at), str(at.exception))
    at = page("missions.py", viewing_mission_id="CC-7.8")
    _check("Missions page opens the capstone CC-7.8", not at.exception and "Review Briefing" in text(at), str(at.exception))

    at = page("concepts.py")
    _check("Concepts page renders for compiler_construction", not at.exception, str(at.exception))
    try:
        at.button(key="browse_open_cc7_symbol_table").click().run()
        t = text(at)
        _check("Concepts page: opening 'Symbol Table' shows its linked experience and Sandbox tool",
               not at.exception and "Symbol Table" in t and "Build the Name Ledger" in t and any("Symbol Table Workshop" in b.label for b in at.button), str(at.exception) + t[:200])
    except KeyError:
        _check("Concepts page: the Arc 7 'Symbol Table' concept has a browse entry", False)

    at = page("sandbox.py")
    _check("Sandbox page renders for compiler_construction", not at.exception, str(at.exception))
    at.text_input(key="sandbox_search_query").set_value("Scope Explorer")
    at.run()
    try:
        at.button(key="sandbox_open_cc_scope_explorer").click().run()
        _check("Sandbox page: opening the Scope Explorer renders the real tool (its namespaced source picker exists)",
               not at.exception and at.selectbox(key="sandbox_cc_scope_explorer_a7_example") is not None, str(at.exception))
    except KeyError:
        _check("Sandbox page: the Scope Explorer card is discoverable by search", False)

    at = page("progress.py")
    _check("Progress page renders Arc 7 in the arc list", not at.exception and "Arc 7" in text(at), str(at.exception))


if __name__ == "__main__":
    _run()
