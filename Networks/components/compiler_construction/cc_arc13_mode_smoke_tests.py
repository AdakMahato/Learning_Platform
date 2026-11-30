"""Smoke test: render EVERY mode of every Arc 13 mission module (96 stages) in its initial state, verify no exception, and verify every graded choice / prediction item has its key
among its options with unique options. With no arguments all eight mission modules are checked; module names may be passed to check only those.

Run via:
    python -m components.compiler_construction.cc_arc13_mode_smoke_tests [cc_arc13_m1_redundant_workbench ...]
"""

import sys

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc13_ui as ui

DEFAULT = ["cc_arc13_m1_missing_information", "cc_arc13_m2_who_could_have_written", "cc_arc13_m3_what_still_needed", "cc_arc13_m4_when_paths_meet", "cc_arc13_m5_how_facts_travel",
           "cc_arc13_m6_worklist_machine", "cc_arc13_m7_analysis_becomes_optimization", "cc_arc13_m8_capstone"]
BAD = []
_oc, _op = ui.choice_task, ui.prediction_task


def _chk_fact(inst, name, rows, options, truth):
    for rid, _ in rows:
        if not frozenset(truth[rid]) <= set(options):
            BAD.append(f"{inst}/{name} row {rid}: truth {sorted(truth[rid])} not within the options")


_of = ui.fact_table_task


def _fact_table(i, n, rows, options, truth, **kw):
    _chk_fact(i, n, rows, options, truth)
    return _of(i, n, rows, options, truth, **kw)


ui.fact_table_task = _fact_table


def _chk(kind, inst, name, items):
    for k, it in enumerate(items, 1):
        if kind == "c":
            ok = all(c in it.options for c in it.correct) if it.multi else it.correct in it.options
            if not ok:
                BAD.append(f"{inst}/{name} item{k}: {it.correct!r} not in options {it.options[:4]}...")
            if len(set(it.options)) != len(it.options):
                BAD.append(f"{inst}/{name} item{k}: duplicate options")
        elif it.actual not in it.options:
            BAD.append(f"{inst}/{name} item{k}: actual {it.actual!r} not in options")


def _choice(i, n, items, **kw):
    _chk("c", i, n, items)
    return _oc(i, n, items, **kw)


def _pred(i, n, items, *a, **kw):
    _chk("p", i, n, items)
    return _op(i, n, items, *a, **kw)


ui.choice_task, ui.prediction_task = _choice, _pred


def app():
    import importlib
    import streamlit as st
    mod = importlib.import_module("components.compiler_construction." + st.session_state["_mod"])
    mod.render({"mode": st.session_state["_mode"], "instance_id": "smoke_" + st.session_state["_mode"]})


bad_render = []
total = 0
for modname in sys.argv[1:] or DEFAULT:
    m = __import__("components.compiler_construction." + modname, fromlist=["x"])
    for mode in m.MODES:
        total += 1
        at = AppTest.from_function(app, default_timeout=60)
        at.session_state["_mod"], at.session_state["_mode"] = modname, mode
        at.run()
        if at.exception:
            bad_render.append(f"{modname}/{mode}: {at.exception[0].message[:240]}")
print("render failures:", bad_render)
print("bad keys:", BAD)
print(f"{total - len(bad_render)}/{total} modes rendered cleanly; answer keys checked on every rendered choice / prediction item.")
if bad_render or BAD or (not sys.argv[1:] and total != 96):
    sys.exit(1)
