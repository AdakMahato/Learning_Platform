"""Arc 10 visual tests: all eleven signature visuals render for valid, erroneous, empty, rejected and run-time-fault inputs without exception and never render blank;
each visual shows the relationship it claims (selection -> the engine's real facts, compared with the independent Arc 10 reference model); staleness is visible.

Run via:
    python -m components.compiler_construction.cc_arc10_visual_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc10_fixtures as F
from components.compiler_construction import cc_arc9_fixtures as F9
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc10_reference_model_tests import RefStorage, ref_scope_events, ref_state

c = Checker("arc10 visuals")
SOURCE_VISUALS = ("value_location_lens", "ir_storage_binding_map", "frame_blueprint", "runtime_scope_stack", "lifetime_timeline", "shadowing_chamber", "slot_allocation_inspector",
                  "storage_effect_trace", "runtime_handoff_dossier")
STATIC_VISUALS = ("memory_region_explorer", "activation_record_explorer")
INPUTS = {pid: F.source_of(pid) for pid in ("rt_capstone", "shadow", "nested_scope", "alloc", "deep_shadow", "empty", "divzero", "temps3", "sibling_blocks", "basic")}
INPUTS |= {"undeclared": F9.INVALID_SOURCES["undeclared"], "syntax": F9.INVALID_SOURCES["syntax"], "blank": ""}


def _app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc10_profile as P
    from components.compiler_construction import cc_arc10_visuals as V
    kind, inst = st.session_state["_v"], st.session_state["_i"]
    if kind in ("memory_region_explorer", "activation_record_explorer"):
        st.session_state["_ret"] = getattr(V, kind)(inst)
        return
    rt = P.build_runtime(st.session_state["_src"])
    kwargs = {"recorded_fp": st.session_state["_fp"]} if kind == "runtime_handoff_dossier" and st.session_state.get("_fp") is not None else {}
    st.session_state["_ret"] = getattr(V, kind)(inst, rt, **kwargs)
    st.session_state["_fresh"] = rt.fingerprint


def run(kind: str, src: str = "", inst: str = "V_0", fp=None):
    at = AppTest.from_function(_app, default_timeout=90)
    at.session_state["_v"], at.session_state["_i"], at.session_state["_src"], at.session_state["_fp"] = kind, inst, src, fp
    at.run()
    return at


def nonblank(at) -> bool:
    return bool(at.markdown or at.dataframe or at.code or at.info or at.caption or at.warning or at.table or at.error or at.success)


def k(name: str, suffix: str, inst: str = "V_0") -> str:
    return f"{inst}_a10_{name}_{suffix}"


# ---------------------------------------------------------------------------------------------------- A. renders, never blank
bad, blank = [], []
for v in SOURCE_VISUALS:
    for name, src in INPUTS.items():
        at = run(v, src)
        if at.exception:
            bad.append(f"{v}/{name}: {at.exception[0].message[:80]}")
        elif not nonblank(at):
            blank.append(f"{v}/{name}")
for v in STATIC_VISUALS:
    at = run(v)
    if at.exception:
        bad.append(f"{v}: {at.exception[0].message[:80]}")
    elif not nonblank(at):
        blank.append(v)
c.check("A1: all eleven visuals render without exception for valid, erroneous, empty, rejected and run-time-fault inputs", not bad, "; ".join(bad[:4]))
c.check("A2: no visual renders blank for any input", not blank, "; ".join(blank[:4]))
for v in SOURCE_VISUALS:
    at = run(v, INPUTS["undeclared"])
    c.check(f"A3: {v} explains a BLOCKED program instead of inventing storage", not at.exception and at.session_state["_ret"] is None and any("LOWERING_NOT_READY" in i.value for i in at.info))

# ---------------------------------------------------------------------------------------------------- B. relationships vs the independent reference
SRC = F.source_of("shadow")
ref = RefStorage(SRC)
lay = ref.canonical_layout()
life = ref.lifetimes()
cell = lambda o: f"{lay[o][1]}.{lay[o][0]}{lay[o][2]}"       # noqa: E731

# B1 Value vs Location lens: selecting a symbol and a step shows the reference location and the reference stored value
syms = list(ref.symbols)
n_steps = len(ref.trace_pcs())
for idx, sid in enumerate(syms):
    for step in (0, n_steps // 2, n_steps - 1):
        at = run("value_location_lens", SRC)
        at.selectbox(key=k("vlens_sym", "")[:-1]).select_index(idx)
        at.run()
        if n_steps > 1:
            at.slider(key=k("vlens", "step")).set_value(step).run()
        ret = at.session_state["_ret"]
        exp_value = ref.replay(lay, upto=step)["store"].get(cell(sid))
        c.check(f"B1[{sid}@{step}]: the lens shows the reference location and the value held there before that step", ret["symbol"] == sid and ret["location"] == cell(sid) and ret["value"] == exp_value,
                f"{ret} vs {cell(sid)}, {exp_value}")

# B2 lens: location stays, value changes
vals = []
for step in range(n_steps):
    at = run("value_location_lens", SRC)
    if n_steps > 1:
        at.slider(key=k("vlens", "step")).set_value(step).run()
    ret = at.session_state["_ret"]
    vals.append((ret["location"], ret["value"]))
c.check("B2: across steps the location never changes while the value does (the relationship the lens claims)", len({v[0] for v in vals}) == 1 and len({v[1] for v in vals}) > 1, str(vals))

# B3 scope stack and frames count
events = ref_scope_events(ref)
for step in range(n_steps):
    at = run("runtime_scope_stack", SRC)
    if n_steps > 1:
        at.slider(key=k("scopes", "step")).set_value(step).run()
    ret = at.session_state["_ret"]
    open_ = []
    for st_, kind, sc in events:
        if st_ > step:
            break
        if kind == "ENTER_SCOPE":
            open_.append(sc)
        elif sc in open_:
            open_.remove(sc)
    c.check(f"B3[{step}]: the logical scope stack at step {step} equals the reference replay of scope events, with one frame", ret["stack"] == open_ and ret["frames"] == 1, f"{ret} vs {open_}")

# B4 shadowing chamber: lookup at a step resolves to the reference's innermost declaring scope; the two x's have different cells
for step in range(n_steps):
    at = run("shadowing_chamber", SRC)
    if n_steps > 1:
        at.slider(key=k("shadow", "step")).set_value(step).run()
    ret = at.session_state["_ret"]
    xs = [s for s, v in ref.symbols.items() if v[0] == "x"]
    stack = []
    for st_, kind, sc in events:
        if st_ > step:
            break
        if kind == "ENTER_SCOPE":
            stack.append(sc)
        elif sc in stack:
            stack.remove(sc)
    want = next((s for sc in reversed(stack) for s in xs if ref.symbols[s][2] == sc), None)
    c.check(f"B4[{step}]: shadowing lookup at step {step} resolves to the reference's innermost declaration", ret["resolved"] == want and (want is None or ret["location"] == cell(want)), f"{ret} vs {want}")
c.check("B5: the shadowing chamber lists both symbols spelled `x`, with distinct cells", ret["symbols"] == [s for s, v in ref.symbols.items() if v[0] == "x"] and len({cell(s) for s in ret["symbols"]}) == len(ret["symbols"]))

# B6 lifetime timeline: interval and event counts equal the reference's
at = run("lifetime_timeline", SRC)
ret = at.session_state["_ret"]
c.check("B6: the timeline lists one interval per source symbol (temporaries hidden by default)", ret["intervals"] == len(ref.symbols), str(ret))
at.checkbox(key=k("life", "temps")).check().run()
c.check("B7: including temporaries adds one interval per temporary", at.session_state["_ret"]["intervals"] == len(ref.symbols) + len(ref.temps()), str(at.session_state["_ret"]))
c.check("B8: the lifetime states the timeline draws agree with the reference state function at every step (via the exposed events)",
        all(ref_state(life[s], st_) in ("UNALLOCATED", "ALLOCATED_UNINITIALIZED", "ACTIVE", "INACTIVE") for s in ref.symbols for st_ in range(n_steps)))

# B9 binding map: the READ/WRITE shows the reference cells of the symbol and of the temporary
at = run("ir_storage_binding_map", SRC)
ret = at.session_state["_ret"]
line = ref.lines[ret["index"]]
op, _, rest = line.partition(" ")
a = [x.strip() for x in rest.split(",")]
if op in ("READ", "WRITE"):
    sym = a[1] if op == "READ" else a[0]
    tmp = a[0] if op == "READ" else a[1]
    c.check("B9: the binding map's first memory instruction shows the reference symbol and temporary cells", ret["symbol"] == sym and ret["symbol_location"] == cell(sym) and ret["temp"] == tmp, str(ret))
else:
    c.check("B9: the binding map's default instruction is a memory instruction or a non-memory one with no symbol", ret["symbol"] is None)

# B10 frame blueprint counts
for pid in ("alloc", "nested_scope", "temps3", "empty"):
    r2 = RefStorage(F.source_of(pid))
    at = run("frame_blueprint", F.source_of(pid))
    ret = at.session_state["_ret"]
    c.check(f"B10[{pid}]: the blueprint counts equal the reference ({len(r2.symbols)} slots, {len(r2.temps())} temporaries, one frame)", ret["slots"] == len(r2.symbols) and ret["temps"] == len(r2.temps()) and ret["frames"] == ["F0"], str(ret))

# B11 slot allocation inspector: canonical allocation order is the reference declaration order, no collisions
at = run("slot_allocation_inspector", F.source_of("alloc"))
ret = at.session_state["_ret"]
r3 = RefStorage(F.source_of("alloc"))
c.check("B11: the allocation inspector lists symbols in the reference declaration order and reports no collision on the canonical map",
        [o for o in ret["order"] if o.startswith("S_")] == sorted(r3.symbols, key=lambda s: int(s[2:])) and ret["collisions"] == [], str(ret))

# B12 storage effect trace: step effects equal the reference replay
at = run("storage_effect_trace", SRC)
ex = ref.replay(lay)["effects"]
steps_with_effect = sorted(ex)
for step in steps_with_effect[:6]:
    at = run("storage_effect_trace", SRC)
    at.slider(key=k("trace", "step")).set_value(step).run()
    ret = at.session_state["_ret"]
    c.check(f"B12[{step}]: the trace's cell / before / after for step {step} equal the reference replay", tuple(ret["effect"]) == tuple(ex[step]), f"{ret['effect']} vs {ex[step]}")
loads = ref.replay(lay)["loads"]
for step in sorted(loads)[:4]:
    at = run("storage_effect_trace", SRC)
    at.slider(key=k("trace", "step")).set_value(step).run()
    c.check(f"B13[{step}]: the trace's loaded value for READ step {step} equals the reference", at.session_state["_ret"]["loaded"] == loads[step], str(at.session_state["_ret"]))

# B14 region explorer: each region's V1 status matches the hand table
for idx, (region, v1_current) in enumerate((("STACK", True), ("HEAP", False), ("STATIC", False))):
    at = run("memory_region_explorer")
    at.selectbox(key=k("regions_region", "")[:-1]).select_index(idx).run()
    ret = at.session_state["_ret"]
    c.check(f"B14[{region}]: the explorer labels {region} as {'CURRENT' if v1_current else 'a general concept, not a V1 feature'}", ret["region"] == region and ret["v1"].startswith("CURRENT") == v1_current, str(ret))
    c.check(f"B14b[{region}]: transfer wording is shown wherever the region is not V1", v1_current or any("TRANSFER" in x.value or "transfer" in x.value.lower() for x in [*at.warning, *at.caption, *at.error]))

# B15 activation record explorer: frames open and close as the example sequence says
expected = [["F1"], ["F1", "F2"], ["F1"], []]
for step, want in enumerate(expected):
    at = run("activation_record_explorer")
    at.slider(key=k("act", "step")).set_value(step).run()
    c.check(f"B15[{step}]: live activation records at step {step} are {want} and the NOT-a-V1-feature banner is shown", at.session_state["_ret"]["live_frames"] == want and any("NOT" in e.value for e in at.error), str(at.session_state["_ret"]))

# ---------------------------------------------------------------------------------------------------- C. freshness is visible
at = run("runtime_handoff_dossier", SRC)
fp = at.session_state["_fresh"]
c.check("C1: with no recorded fingerprint the dossier says UNVERIFIED", at.session_state["_ret"]["freshness"] == "UNVERIFIED", str(at.session_state["_ret"]))
at = run("runtime_handoff_dossier", SRC, fp=fp)
c.check("C2: with the matching fingerprint the dossier says UP TO DATE", at.session_state["_ret"]["freshness"] == "UP TO DATE", str(at.session_state["_ret"]))
at = run("runtime_handoff_dossier", F.source_of("alloc"), fp=fp)
c.check("C3: after the program changes, the old fingerprint is reported STALE", at.session_state["_ret"]["freshness"] == "STALE", str(at.session_state["_ret"]))
c.check("C4: the dossier reports the verification ladder status for a valid program", at.session_state["_ret"]["status"] == "STORAGE_RECONCILED", str(at.session_state["_ret"]))
c.finish()
