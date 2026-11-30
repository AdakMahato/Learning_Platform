"""Arc 10's eleven signature visuals. Every one is MODEL-DRIVEN: it reads a RuntimeProgram (the canonical result, or the result of judging a learner's storage map /
lifetime model) and shows what the model says - never a hand-drawn picture - and every selection changes what the model's facts show.

  1  value_location_lens          source name -> semantic symbol -> storage object -> location -> current value (four different things)
  2  ir_storage_binding_map       an Arc 9 instruction -> the symbol / temporary it names -> their locations
  3  frame_blueprint              the program frame F0: source slots and temporary cells
  4  runtime_scope_stack          the LOGICAL scope stack at a step, beside the single frame
  5  lifetime_timeline            allocation / activation / deactivation of every storage object
  6  shadowing_chamber            same spelling, different symbols, different homes; lookup at a step
  7  slot_allocation_inspector    the allocator's order and any collision in the judged map
  8  memory_region_explorer       stack / heap / static, with ForgeLang V1 status stated
  9  activation_record_explorer   GENERAL RUNTIME CONCEPT (not ForgeLang V1): frames of calls
 10  storage_effect_trace         the actual READ / WRITE effects, step by step
 11  runtime_handoff_dossier      the final artifact and its verification state (UP TO DATE / STALE / UNVERIFIED)
"""

from __future__ import annotations

import functools

import streamlit as st

from components.compiler_construction import cc_arc10_fixtures as F
from components.compiler_construction import cc_arc10_lifetime as L
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction import cc_arc10_trace as T
from components.compiler_construction import cc_arc10_ui as ui
from components.compiler_construction.cc_arc10_model import ACTIVE, ENTER_SCOPE, EXIT_SCOPE, INVARIANTS, state_at


def _guard(fn):
    @functools.wraps(fn)
    def wrapper(inst, rt, *args, **kwargs):
        if rt is None or not rt.input.ready:
            why = "; ".join(rt.input.reasons) if rt is not None and rt.input.reasons else "nothing to show"
            st.info(f"LOWERING_NOT_READY - {why}. Runtime storage is built from semantic symbols and intermediate values established earlier; the compiler does not invent storage for a program whose IR does not exist.")
            return None
        return fn(inst, rt, *args, **kwargs)
    return wrapper


def _pick(inst: str, name: str, label: str, options: list[str], index: int = 0) -> int:
    if not options:
        return -1
    choice = st.selectbox(label, options, index=min(index, len(options) - 1), key=ui.ns_key(inst, name))
    return options.index(choice)


def _table(rows: list[dict]) -> None:
    if rows:
        st.dataframe(rows, hide_index=True, width="stretch")


def _value(v) -> str:
    return "(nothing yet)" if v is None else "true" if v is True else "false" if v is False else str(v)


def _symbol_label(rt, sid: str) -> str:
    s = rt.input.symbol(sid)
    return f"{sid}  `{s.name}`  ({s.type}, scope {s.scope_id})"


def _step_slider(inst: str, name: str, rt, label: str = "Execution step") -> int:
    n = rt.input.n_steps
    return st.slider(label, 0, max(n - 1, 0), 0, key=ui.ns_key(inst, name, "step")) if n > 1 else 0


# --- 1. Value vs Location Lens ----------------------------------------------------------------------------------------------------
@_guard
def value_location_lens(inst: str, rt: RP.RuntimeProgram, name: str = "vlens") -> dict | None:
    st.markdown("### 🔎 Value vs Location Lens - four different things")
    syms = [s.sid for s in rt.input.symbols]
    if not syms:
        st.caption("This program declares no variables, so there is no symbol to follow. Temporaries still have homes - see the Frame Blueprint.")
        return None
    i = _pick(inst, f"{name}_sym", "Follow a variable", [_symbol_label(rt, s) for s in syms])
    sid = syms[i]
    step = _step_slider(inst, name, rt, "Execution step (the value changes as the program runs)")
    obj = rt.smap.by_owner(sid)
    vals = T.values_before(rt.trace, step)
    where = obj.location.text if obj else None
    value = vals.get(where)
    rows = [{"Layer": "1  source name", "Answers": "what the programmer wrote", "Shown": f"`{rt.input.symbol(sid).name}`"},
            {"Layer": "2  semantic symbol", "Answers": "WHICH entity (identity)", "Shown": sid},
            {"Layer": "3  storage object", "Answers": "who OWNS which home", "Shown": obj.object_id if obj else "(none)"},
            {"Layer": "4  location", "Answers": "WHERE (a logical cell)", "Shown": where or "(none)"},
            {"Layer": "5  current value", "Answers": "WHAT it holds right now", "Shown": _value(value)}]
    _table(rows)
    st.markdown(f"`{rt.input.symbol(sid).name}` → **{sid}** → **{where}** → **{_value(value)}**")
    st.caption("A location is not a value: the location stays the same while the value changes. A name is not a symbol: two names that look alike can be two symbols.")
    return {"symbol": sid, "object": obj.object_id if obj else None, "location": where, "value": value}


# --- 2. IR Storage Binding Map ----------------------------------------------------------------------------------------------------
@_guard
def ir_storage_binding_map(inst: str, rt: RP.RuntimeProgram, name: str = "bind") -> dict | None:
    st.markdown("### 🔗 IR Storage Binding Map - from Arc 9's instructions to homes")
    unit = rt.input.unit
    if not len(unit):
        st.caption("This program has no instructions.")
        return None
    i = _pick(inst, f"{name}_ins", "Select an Arc 9 instruction", [f"{n:>3}  {x.text()}" for n, x in enumerate(unit.instructions)])
    acc = rt.accesses[i]
    ins = unit.instructions[i]
    st.code(f"{i}: {ins.text()}", language=None)
    rows = []
    if acc.symbol:
        rows.append({"Operand": acc.symbol, "Is a": "semantic symbol", "Resolves to": rt.smap.by_owner(acc.symbol).object_id if rt.smap.by_owner(acc.symbol) else "(none)", "Location": acc.symbol_location or "(none)", "Role": "destination home (l-value: store)" if acc.direction == "store" else "source home (load the current value)"})
    for t, where in ([(acc.temp, acc.temp_location)] if acc.temp else []) + list(acc.sources):
        rows.append({"Operand": t, "Is a": "temporary", "Resolves to": f"OBJ_{t}", "Location": where or "(none)", "Role": "holds one intermediate value"})
    _table(rows)
    if acc.direction == "load":
        st.markdown(f"**load**: the current value of **{acc.symbol_location}** is copied into **{acc.temp_location}**")
    elif acc.direction == "store":
        st.markdown(f"**store**: the value in **{acc.temp_location}** is stored into **{acc.symbol_location}**")
    elif ins.kind in ("LABEL", "JUMP", "CJUMP"):
        st.caption("A label names a position in the CODE. It is not storage and has no runtime location.")
    st.markdown("**All symbol accesses of the program**")
    _table([{"Instr": a.index, "Text": unit.instructions[a.index].text(), "Symbol": a.symbol, "Location": a.symbol_location, "Temp": a.temp, "Temp cell": a.temp_location} for a in rt.accesses if a.symbol])
    return {"index": i, "symbol": acc.symbol, "symbol_location": acc.symbol_location, "temp": acc.temp, "temp_location": acc.temp_location}


# --- 3. Frame Blueprint -----------------------------------------------------------------------------------------------------------
@_guard
def frame_blueprint(inst: str, rt: RP.RuntimeProgram, name: str = "frame") -> dict | None:
    st.markdown("### 🧱 Frame Blueprint - the program frame F0 (abstract cells, not addresses)")
    syms, temps = rt.smap.symbols(), rt.smap.temps()
    left, right = st.columns(2)
    with left:
        st.markdown("**SOURCE STORAGE**")
        _table([{"Cell": o.location.text, "Owner": o.owner_id, "Name": rt.input.symbol(o.owner_id).name if rt.input.symbol(o.owner_id) else "?", "Type": o.type, "Scope": o.scope_id} for o in sorted(syms, key=lambda o: (o.location.frame, o.location.index))] or [{"Cell": "-"}])
    with right:
        st.markdown("**TEMPORARY STORAGE**")
        _table([{"Cell": o.location.text, "Owner": o.owner_id, "Type": o.type} for o in sorted(temps, key=lambda o: (o.location.frame, o.location.index))] or [{"Cell": "-"}])
    st.caption(f"Frames in this program: {', '.join(rt.smap.frames)}. Lexical scopes: {len(rt.input.scopes)}. Nested blocks add scopes, not frames.")
    cells = [o.location.text for o in rt.smap.objects]
    if not cells:
        return {"slots": 0, "temps": 0, "frames": list(rt.smap.frames)}
    i = _pick(inst, f"{name}_cell", "Inspect a cell", cells)
    obj = rt.smap.objects[i]
    st.markdown(f"**{obj.location.text}** is owned by **{obj.owner_id}** ({obj.owner_kind.lower()}, {obj.type}); region {obj.location.region}; allocation rule `{obj.rule}`.")
    return {"slots": len(syms), "temps": len(temps), "frames": list(rt.smap.frames), "cell": obj.location.text, "owner": obj.owner_id}


# --- 4. Runtime Scope Stack -------------------------------------------------------------------------------------------------------
@_guard
def runtime_scope_stack(inst: str, rt: RP.RuntimeProgram, name: str = "scopes") -> dict | None:
    st.markdown("### 📚 Runtime Scope Stack - the LOGICAL stack beside the single frame")
    step = _step_slider(inst, name, rt)
    stack = L.scope_stack_at(rt.events, step)
    left, right = st.columns(2)
    with left:
        st.markdown("**Logical scope stack** (innermost last)")
        st.code(chr(10).join(f"{'  ' * k}{sc}  ({', '.join(rt.input.scope(sc).symbols) or 'declares nothing'})" for k, sc in enumerate(stack)) or "(no scope active)", language=None)
    with right:
        st.markdown("**Physical / abstract frame**")
        st.code(chr(10).join(f"{o.location.text:<12} {o.owner_id}" for o in rt.smap.symbols()) or "(no source cells)", language=None)
    pc = rt.input.pcs[step] if rt.input.pcs else None
    if pc is not None:
        st.caption(f"Step {step} executes `{rt.input.unit.instructions[pc].text()}`.")
    st.markdown(f"**{len(stack)}** scope(s) are active, **{len(rt.smap.frames)}** frame exists. Entering a block changes the logical stack; it does not create a frame.")
    return {"stack": list(stack), "frames": len(rt.smap.frames), "step": step}


# --- 5. Lifetime Timeline ---------------------------------------------------------------------------------------------------------
@_guard
def lifetime_timeline(inst: str, rt: RP.RuntimeProgram, name: str = "life") -> dict | None:
    st.markdown("### ⏳ Lifetime Timeline - when each storage object is allocated, active and inactive")
    n = rt.input.n_steps
    show_temps = st.checkbox("Include temporaries", value=False, key=ui.ns_key(inst, name, "temps"))
    rows, lines = [], []
    for iv in rt.lifetimes.intervals:
        if iv.owner.startswith("t") and not show_temps:
            continue
        bar = []
        for k in range(max(n, 1)):
            stt = state_at(iv, k)
            bar.append({"UNALLOCATED": "·", "ALLOCATED_UNINITIALIZED": "░", "ACTIVE": "█", "INACTIVE": "·"}[stt])
        rows.append({"Owner": iv.owner, "Allocated at": "never" if iv.enter is None else str(iv.enter), "Initialized at": "never" if iv.activate is None else str(iv.activate), "Inactive from": "never" if iv.exit is None else str(iv.exit)})
        lines.append(f"{iv.owner:<5} {''.join(bar)}")
    st.code(chr(10).join(lines) + chr(10) + "legend: ░ allocated, not yet initialized   █ ACTIVE   · not allocated / inactive", language=None)
    _table(rows)
    st.markdown("**Events**")
    _table([{"Step": e.step, "Event": e.kind, "Scope": e.scope or "-", "Owner": e.owner or "-"} for e in rt.events if e.kind in ("ENTER_SCOPE", "EXIT_SCOPE", "ACTIVATE", "DEACTIVATE")])
    return {"events": len(rt.events), "intervals": len(rows)}


# --- 6. Shadowing Chamber ---------------------------------------------------------------------------------------------------------
@_guard
def shadowing_chamber(inst: str, rt: RP.RuntimeProgram, name: str = "shadow") -> dict | None:
    st.markdown("### 🪞 Shadowing Chamber - one spelling, different symbols, different homes")
    names = sorted({s.name for s in rt.input.symbols})
    if not names:
        st.caption("This program declares no variables.")
        return None
    shadowed = [n for n in names if sum(1 for s in rt.input.symbols if s.name == n) > 1]
    i = _pick(inst, f"{name}_name", "Name to look up", names, index=names.index(shadowed[0]) if shadowed else 0)
    nm = names[i]
    step = _step_slider(inst, name, rt)
    homes = [s for s in rt.input.symbols if s.name == nm]
    vals = T.values_before(rt.trace, step)
    _table([{"Symbol": s.sid, "Declared in": s.scope_id, "Location": rt.smap.by_owner(s.sid).location.text if rt.smap.by_owner(s.sid) else "(none)",
             "State now": state_at(rt.lifetimes.of(s.sid), step), "Value": _value(vals.get(rt.smap.by_owner(s.sid).location.text)) if rt.smap.by_owner(s.sid) else "-"} for s in homes])
    stack = L.scope_stack_at(rt.events, step)
    hit = next((s for sc in reversed(stack) for s in homes if s.scope_id == sc), None)
    if hit is not None:
        o = rt.smap.by_owner(hit.sid)
        st.markdown(f"At step {step}, the scope stack is `{' > '.join(stack)}` so `{nm}` → **{hit.sid}** → **{o.location.text if o else '?'}** → **{_value(vals.get(o.location.text)) if o else '?'}**")
    else:
        st.markdown(f"At step {step} no scope on the stack declares `{nm}`.")
    st.caption("Lookup picks the innermost scope that declares the name. The outer symbol is not destroyed: it keeps its own storage and value while the inner one hides it.")
    return {"name": nm, "step": step, "resolved": hit.sid if hit else None, "location": rt.smap.by_owner(hit.sid).location.text if hit and rt.smap.by_owner(hit.sid) else None,
            "symbols": [s.sid for s in homes]}


# --- 7. Slot Allocation Inspector -------------------------------------------------------------------------------------------------
@_guard
def slot_allocation_inspector(inst: str, rt: RP.RuntimeProgram, name: str = "alloc") -> dict | None:
    st.markdown("### 🗂️ Slot Allocation Inspector - the allocator's order and any collision")
    from components.compiler_construction import cc_arc10_allocator as A
    st.markdown("**Canonical allocation order (the deterministic policy)**")
    _table(A.allocation_rows(rt.input))
    st.markdown("**Rules**")
    _table([{"Rule": r, "Meaning": m} for r, m in A.RULES])
    groups: dict[str, list[str]] = {}
    for o in rt.smap.objects:
        groups.setdefault(o.location.text, []).append(o.owner_id)
    clash = {k: v for k, v in groups.items() if len(v) > 1}
    if clash:
        st.warning("Collision(s) in the judged map: " + "; ".join(f"{k} holds {', '.join(v)}" for k, v in clash.items()))
    else:
        st.success("No two storage objects share a location in the judged map.")
    if rt.report is not None and rt.report.issues:
        st.markdown("**Validator findings**")
        _table([{"Code": i.code, "Owner": i.owner or "-", "Finding": i.message} for i in rt.report.issues])
    return {"collisions": sorted(clash), "order": [r["Owner"] for r in A.allocation_rows(rt.input)]}


# --- 8. Memory Region Explorer ----------------------------------------------------------------------------------------------------
def memory_region_explorer(inst: str, name: str = "regions") -> dict:
    st.markdown("### 🗄️ Memory Region Explorer - stack, heap and static storage")
    names = list(F.REGION_FACTS)
    i = _pick(inst, f"{name}_region", "Region", names)
    r = names[i]
    facts = F.REGION_FACTS[r]
    (st.success if facts["v1"].startswith("CURRENT") else st.warning)(facts["v1"])
    _table([{"Property": "purpose", "Value": facts["purpose"]}, {"Property": "typical lifetime", "Value": facts["lifetime"]}, {"Property": "example", "Value": facts["example"]}])
    st.markdown("**Scenarios that belong to this region**")
    _table([{"Scenario": s.text, "Lifetime discipline": s.discipline, "ForgeLang V1": "yes" if s.v1 else "TRANSFER EXAMPLE - not a V1 feature"} for s in F.SCENARIOS if s.region == r])
    st.caption(F.TRANSFER_NOTE if r != "STACK" else "ForgeLang V1 uses stack-like program-frame storage plus abstract temporary storage.")
    return {"region": r, "v1": facts["v1"]}


# --- 9. Activation Record Explorer ------------------------------------------------------------------------------------------------
def activation_record_explorer(inst: str, name: str = "act") -> dict:
    st.markdown("### 📦 Activation Record Explorer")
    st.error(F.TRANSFER_NOTE)
    step = st.slider("Step of the example call sequence", 0, len(F.CALL_SEQUENCE) - 1, 0, key=ui.ns_key(inst, name, "step"))
    st.markdown(f"**{F.CALL_SEQUENCE[step]}**")
    live = []
    for k in range(step + 1):
        txt = F.CALL_SEQUENCE[k]
        if "push frame" in txt:
            live.append(txt.split("push frame ")[1])
        elif "pop frame" in txt:
            live.remove(txt.split("pop frame ")[1])
    st.code(chr(10).join(["F0  (the caller: the program frame)"] + [f"{f}  (an activation record)" for f in live]) , language=None)
    _table([{"Part": p, "Holds": d} for p, d in F.ACTIVATION_PARTS])
    st.caption("A function call may create a frame. A lexical block does not automatically create one.")
    return {"step": step, "live_frames": live}


# --- 10. Storage Effect Trace -----------------------------------------------------------------------------------------------------
@_guard
def storage_effect_trace(inst: str, rt: RP.RuntimeProgram, name: str = "trace") -> dict | None:
    st.markdown("### 🔬 Storage Effect Trace - what each step does to storage")
    recs = rt.trace.records
    if not recs:
        st.caption("Nothing executed.")
        return None
    step = st.slider("Step", 0, len(recs) - 1, 0, key=ui.ns_key(inst, name, "step")) if len(recs) > 1 else 0
    r = recs[step]
    st.markdown(f"**STEP {r.step}** · instruction {r.pc} · `{r.text}`")
    a = r.access
    lines = []
    if a.direction == "load":
        lines += [f"1. resolve symbol: {a.symbol}", f"2. its location: {a.symbol_location}", f"3. current value there: {_value(r.loaded)}", f"4. destination temporary: {a.temp} at {a.temp_location}"]
    elif a.direction == "store":
        lines += [f"1. source temporary: {a.temp} at {a.temp_location}", f"2. resolve symbol: {a.symbol}", f"3. its location: {a.symbol_location}",
                  f"4. value before → after: {_value(r.effect[1]) if r.effect else '-'} → {_value(r.effect[2]) if r.effect else '-'}"]
    else:
        lines.append("No source variable is touched by this step." if a.kind != "CONST" else f"CONST puts its literal into {a.temp_location}.")
    st.code(chr(10).join(lines), language=None)
    states = T.states_at(rt.input, rt.smap, rt.lifetimes, r.step)
    _table([{"Owner": o, "State": s_} for o, s_ in states.items() if o.startswith("S_")])
    for i in r.issues:
        st.warning(f"[{i.code}] {i.message}")
    st.markdown("**All storage effects**")
    _table([{"Step": x.step, "Instruction": x.text, "Location": x.effect[0], "Before": _value(x.effect[1]), "After": _value(x.effect[2])} for x in recs if x.effect])
    return {"step": step, "text": r.text, "effect": r.effect, "loaded": r.loaded, "issues": [i.code for i in r.issues]}


# --- 11. Runtime Handoff Dossier --------------------------------------------------------------------------------------------------
@_guard
def runtime_handoff_dossier(inst: str, rt: RP.RuntimeProgram, name: str = "dossier", recorded_fp: str | None = None) -> dict | None:
    st.markdown("### 📜 Runtime Handoff Dossier")
    fresh = RP.freshness(rt.fingerprint, recorded_fp)
    st.markdown(f"Status of this dossier: **{fresh}** · pipeline status **{rt.status}** · fingerprint `{rt.fingerprint}`")
    _table([{"Rung": n, "Reached": "yes" if ok else "NO"} for n, ok in rt.ladder])
    st.markdown("**Contents**")
    _table([{"Section": "Source program", "Facts": f"{len(rt.input.source.splitlines())} line(s)"}, {"Section": "Semantic symbols", "Facts": ", ".join(s.sid for s in rt.input.symbols) or "-"},
            {"Section": "Arc 9 temporaries", "Facts": f"{len(rt.input.temps)}"}, {"Section": "Storage objects", "Facts": f"{len(rt.smap.objects)}"},
            {"Section": "Frames / scopes", "Facts": f"{len(rt.smap.frames)} / {len(rt.input.scopes)}"}, {"Section": "Validation", "Facts": rt.report.status if rt.report else "-"},
            {"Section": "Storage replay vs Arc 9", "Facts": (rt.reconciliation.detail if rt.reconciliation else "-")}])
    st.caption("The dossier claims only what the ladder verified. `runtime_storage_ready` is recorded only after the capstone review.")
    st.markdown("Arc 9 asked *what work must happen*; Arc 10 asked *where the data lives*; **Arc 11 asks how execution actually carries the steps out.**")
    return {"freshness": fresh, "status": rt.status, "ladder": rt.climbed()}
