"""Quick smoke: render every mode of the given Arc 10 mission modules once, verify no exception and valid answer keys.
Usage: python -m components.compiler_construction.cc_arc9_mode_smoke_tests cc_arc9_m1_gap ..."""
import sys
from streamlit.testing.v1 import AppTest
from components.compiler_construction import cc_arc10_ui as ui

BAD = []
_oc, _op = ui.choice_task, ui.prediction_task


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


ui.choice_task = lambda i, n, items, **kw: (_chk("c", i, n, items), _oc(i, n, items, **kw))[1]
ui.prediction_task = lambda i, n, items, *a, **kw: (_chk("p", i, n, items), _op(i, n, items, *a, **kw))[1]


def app():
    import importlib
    import streamlit as st
    mod = importlib.import_module("components.compiler_construction." + st.session_state["_mod"])
    mod.render({"mode": st.session_state["_mode"], "instance_id": "smoke_" + st.session_state["_mode"]})


bad_render = []
for modname in sys.argv[1:]:
    m = __import__("components.compiler_construction." + modname, fromlist=["x"])
    for mode in m.MODES:
        at = AppTest.from_function(app, default_timeout=60)
        at.session_state["_mod"], at.session_state["_mode"] = modname, mode
        at.run()
        if at.exception:
            bad_render.append(f"{modname}/{mode}: {at.exception[0].message[:240]}")
        print(modname, mode, "ok" if not at.exception else "EXC")
print("render failures:", bad_render)
print("bad keys:", BAD)
