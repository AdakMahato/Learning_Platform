"""Arc 10's four Sandbox tools: open experimentation over EXACTLY the engine and visuals the missions use.

  storage_mapping_bench   place symbols and temporaries into frame cells; the real validator and storage replay answer
  scope_lifetime_lab      step through scope entry, activation, use, shadowing, exit, deactivation; inject a lifetime fault and watch the validator
  frame_layout_studio     build the program frame slot by slot; see canonical vs valid representation vs invalid layouts
  memory_model_workshop   classify abstract scenarios into stack / heap / static; ForgeLang V1 and general transfer examples are kept apart

Isolation and bounds: state lives under `cc_arc10_state` with a `sandbox_*` instance id and is never written to the Forge Project or the Incident Log; nothing
here can mark a mission complete. Source <= 1500 characters. Malformed input is handled, never executed (the model is data; there is no eval of any kind).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.compiler_construction import cc_arc10_equivalence as EQ
from components.compiler_construction import cc_arc10_faults as FL
from components.compiler_construction import cc_arc10_fixtures as F
from components.compiler_construction import cc_arc10_lifetime as L
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction import cc_arc10_trace as T
from components.compiler_construction import cc_arc10_ui as ui
from components.compiler_construction import cc_arc10_visuals as V
from components.compiler_construction.cc_arc10_model import INVARIANTS, state_at

MAX_CUSTOM_CHARS = 1500
CUSTOM = "(write my own program)"
_EXAMPLES = tuple(p for p in F.ALL_PROGRAMS)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    inst = ui.instance_of(config)
    dispatch = {"storage_mapping_bench": _bench, "scope_lifetime_lab": _lab, "frame_layout_studio": _studio, "memory_model_workshop": _workshop}
    fn = dispatch.get(config.get("mode"))
    if fn is None:
        st.error(f"Unknown cc_arc10_sandbox mode: '{config.get('mode')}'")
        return
    fn(inst)


def is_complete(instance_id: str) -> bool:
    """Sandbox experimentation never completes a mission."""
    return True


def _source_picker(inst: str, default: str) -> str:
    labels = [f"{p.title} [{p.program_id}]" for p in _EXAMPLES] + [CUSTOM]
    index = next(i for i, p in enumerate(_EXAMPLES) if p.program_id == default)
    choice = st.selectbox("Program", labels, index=index, key=ui.ns_key(inst, "example"))
    if choice == CUSTOM:
        seed = ui.state(inst).setdefault("custom_seed", F.source_of(default))
        return st.text_area("Your ForgeLang V1 program", value=seed, height=150, max_chars=MAX_CUSTOM_CHARS, key=ui.ns_key(inst, "custom"))
    return _EXAMPLES[labels.index(choice)].source


def _runtime(source: str, smap=None, lifetimes=None):
    if len(source) > MAX_CUSTOM_CHARS:
        st.warning(f"Not analyzed: the source is longer than {MAX_CUSTOM_CHARS} characters.")
        return None
    rt = RP.build_runtime(source, None, smap, lifetimes)
    if not rt.input.ready:
        st.warning("Not analyzed: LOWERING_NOT_READY - " + "; ".join(rt.input.reasons) + ". Runtime storage is built from a program whose meaning and IR are established.")
        return None
    return rt


# --- Sandbox 1: Storage Mapping Bench ----------------------------------------------------------------------------------------------
def _bench(inst: str) -> None:
    st.markdown("### 🧭 Storage Mapping Bench")
    st.caption("Place every symbol and temporary into a frame cell. Check against the engine whenever you like; nothing is graded or saved.")
    source = _source_picker(inst, "alloc")
    base = _runtime(source)
    if base is None:
        return
    s = ui.state(inst)
    rev = s.setdefault("reset", 0)
    cells = ui.cell_options(base)
    owners = [o.owner_id for o in base.canonical_map.objects]
    placed: dict[str, tuple[str, str]] = {}
    for owner in owners:
        obj = base.canonical_map.by_owner(owner)
        sym = base.input.symbol(owner)
        c1, c2 = st.columns(2)
        with c1:
            f = st.selectbox(f"{owner}{' `' + sym.name + '`' if sym else ' (temporary)'} - frame", ["F0", "F1"], key=ui.ns_key(inst, "frame", owner, str(rev)))
        with c2:
            ce = st.selectbox("cell", cells, index=cells.index(f"{obj.location.kind}{obj.location.index}") if f"{obj.location.kind}{obj.location.index}" in cells else 0, key=ui.ns_key(inst, "cell", owner, str(rev)))
        placed[owner] = (f, ce)
    if st.button("Reset to the canonical layout", key=ui.ns_key(inst, "resetbtn")):
        s["reset"] = rev + 1
        st.rerun()
    cand = ui.candidate_map(base, placed, tuple(owners))
    rt = RP.build_runtime(source, None, cand)
    st.markdown(f"Validator: **{rt.report.status}** · storage replay: **{'matches Arc 9' if rt.reconciliation.match else 'DIFFERS from Arc 9'}** · replayed output {list(rt.trace.output)} · pipeline status **{rt.status}**")
    V.slot_allocation_inspector(inst, rt)
    kind = "the canonical layout" if EQ.identical_layout(cand, base.canonical_map) else "a valid equivalent layout (cells renamed)" if EQ.valid_equivalent_layout(base.input, cand, base.canonical_map) else "NOT a valid layout of these storage objects"
    st.caption(f"Your draft is {kind}.")


# --- Sandbox 2: Scope & Lifetime Lab ------------------------------------------------------------------------------------------------
def _lab(inst: str) -> None:
    st.markdown("### 🔭 Scope & Lifetime Lab")
    st.caption("Enter, activate, use, shadow, exit, deactivate - read from the real model. Optionally inject a lifetime fault into a private copy.")
    source = _source_picker(inst, "shadow")
    base = _runtime(source)
    if base is None:
        return
    faults = ["(none)"] + [f"{f.kind} on {f.owner}" for f in FL.enumerate_life_faults(base.canonical_lifetimes) if f.owner.startswith("S_")]
    choice = st.selectbox("Inject a lifetime fault into a private copy", faults, key=ui.ns_key(inst, "fault"))
    lifetimes = None
    if choice != "(none)":
        kind, owner = choice.split(" on ")
        lifetimes = FL.inject_life(base.canonical_lifetimes, FL.LifeFault(kind, owner))
    rt = RP.build_runtime(source, None, None, lifetimes)
    V.runtime_scope_stack(inst, rt)
    V.lifetime_timeline(inst, rt)
    V.shadowing_chamber(inst, rt)
    if rt.report.issues:
        st.markdown("**Validator findings under the injected fault**")
        st.dataframe([{"Code": i.code, "Owner": i.owner or "-", "Finding": i.message, "Invariant": i.invariant} for i in rt.report.issues], hide_index=True, width="stretch")
    elif lifetimes is None:
        st.success("The derived lifetimes are consistent with the executed scopes.")


# --- Sandbox 3: Frame Layout Studio -------------------------------------------------------------------------------------------------
def _studio(inst: str) -> None:
    st.markdown("### 🏗️ Frame Layout Studio")
    st.caption("Decide which symbol sits in each slot of frame F0 and where the temporary area starts. The studio tells you whether the result is canonical, a valid representation, or invalid.")
    source = _source_picker(inst, "alloc")
    base = _runtime(source)
    if base is None:
        return
    syms = [o.owner_id for o in base.canonical_map.symbols()]
    order: list[str | None] = []
    for k in range(len(syms)):
        order.append(st.selectbox(f"Symbol in slot{k}", syms, index=k, key=ui.ns_key(inst, "slot", str(k))))
    temp_base = st.number_input("First temporary cell number", min_value=0, max_value=50, value=0, key=ui.ns_key(inst, "tbase"))
    placed = {}
    for k, sid in enumerate(order):
        placed[sid] = ("F0", f"slot{k}")
    for t in base.canonical_map.temps():
        placed[t.owner_id] = ("F0", f"temp{t.location.index + int(temp_base)}")
    # the cell menu of the bench is bounded; the studio builds objects directly
    from components.compiler_construction.cc_arc10_model import StorageObject
    cand = base.canonical_map
    for owner, (f, ce) in placed.items():
        b = base.canonical_map.by_owner(owner)
        cand = cand.with_object(StorageObject(b.object_id, b.owner_kind, owner, b.type, ui._cell(ce, f), b.scope_id, b.node_id, b.span, "learner"))
    rt = RP.build_runtime(source, None, cand)
    dup = len(set(order)) != len(order)
    if dup:
        st.warning("The same symbol appears in more than one slot: those slot choices cannot all be satisfied; the map below keeps only the last placement of each symbol.")
    kind = "CANONICAL" if EQ.identical_layout(cand, base.canonical_map) else "VALID REPRESENTATION (equivalent, cells renamed)" if EQ.valid_equivalent_layout(base.input, cand, base.canonical_map) else "INVALID for this program"
    st.markdown(f"This layout is **{kind}** · validator **{rt.report.status}**")
    V.frame_blueprint(inst, rt)
    st.caption("Reordering slots or shifting the temporary area renames cells; it never changes who owns what. Exact numbers matter only when a task asks for the canonical policy.")


# --- Sandbox 4: Memory Model Workshop -----------------------------------------------------------------------------------------------
def _workshop(inst: str) -> None:
    st.markdown("### 🏛️ Memory Model Workshop")
    st.caption("Explore stack, heap and static storage with abstract scenarios. ForgeLang V1 uses only stack-like program-frame storage; everything else here is a general transfer example.")
    tabs = st.tabs(["Regions", "Classify scenarios", "Activation records (transfer)"])
    with tabs[0]:
        V.memory_region_explorer(inst)
    with tabs[1]:
        rows = [(sc.sid, sc.text) for sc in F.SCENARIOS]
        picks = {sid: st.selectbox(label, ["STACK", "HEAP", "STATIC"], index=None, key=ui.ns_key(inst, "row", sid), placeholder="Region...") for sid, label in rows}
        if st.button("Compare with the model", key=ui.ns_key(inst, "compare")):
            st.session_state[ui.ns_key(inst, "shown")] = True
        if st.session_state.get(ui.ns_key(inst, "shown")):
            for sc in F.SCENARIOS:
                got = picks[sc.sid]
                if got is None:
                    continue
                msg = f"{sc.text}: {'consistent' if got == sc.region else 'not consistent'} with its lifetime discipline ({sc.discipline})."
                (st.success if got == sc.region else st.warning)(msg + ("" if sc.v1 else " [transfer example - not ForgeLang V1]"))
    with tabs[2]:
        V.activation_record_explorer(inst)
