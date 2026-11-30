"""Arc 11 state tests: one namespaced state root, two machine sessions never share state or widget keys, a session is a replayed ACTION LIST (so reruns preserve it and a reset
clears it), completion is per instance, wrong attempts do not complete, bounded feedback escalates, the capstone reads only ITS OWN mission's state, and two Sandbox machines
side by side stay independent.

Run via:
    python -m components.compiler_construction.cc_arc11_state_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc11_audit_harvest as H
from components.compiler_construction import cc_arc11_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc11 state")


def _two_machines_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc11_m1_first_step as m1
    from components.compiler_construction import cc_arc11_m3_state_change as m3
    st.markdown("## A")
    m1.render({"mode": "take_first_step", "instance_id": "A_0"})
    st.markdown("## B")
    m1.render({"mode": "take_first_step", "instance_id": "B_0"})
    st.markdown("## C")
    m3.render({"mode": "one_value_one_location", "instance_id": "A_0"})       # same instance id, different component, mode and task name
    st.session_state["_done"] = {"A_m1": m1.is_complete("A_0"), "B_m1": m1.is_complete("B_0"), "A_m2": m3.is_complete("A_0")}


def _k(inst, name, suffix):
    return f"{inst}_a11_{name}_{suffix}"


def machine(at, inst):
    return at.session_state["cc_arc11_state"][inst]["m"]


at = AppTest.from_function(_two_machines_app, default_timeout=90)
at.run()
c.check("A1: two machine stages (and a different stage reusing an instance id) render without a duplicate-widget error", not at.exception, str(at.exception))
keys = [w.key for kind in ("selectbox", "multiselect", "button") for w in getattr(at, kind)]
c.check("A2: every widget key is unique and carries its instance namespace", len(keys) == len(set(keys)) and all("_a11_" in k for k in keys if k), str(len(keys)))

at.button(key=_k("A_0", "m", "step")).click().run()
root = at.session_state["cc_arc11_state"]
c.check("B1: stepping machine A completes A only (B, and the same-id stage of ANOTHER component, stay incomplete)", at.session_state["_done"] == {"A_m1": True, "B_m1": False, "A_m2": False}, str(at.session_state["_done"]))
c.check("B2: A's session recorded exactly one action; B's has none", root["A_0"]["m"]["actions"] == [("step",)] and root.get("B_0", {}).get("m", {}).get("actions", []) == [])
extra = sorted(k for k in at.session_state.filtered_state if k.startswith("cc_arc11") and k != "cc_arc11_state" and not k.endswith("_instances"))
c.check("B3: the namespaced root is the ONLY Arc 11 state key (besides the shared interaction tracker's per-namespace instance sets)", not extra, str(extra))
caps = " ".join(x.value for x in at.caption)
c.check("B4: A shows 1 completed step and B shows 0 (each session is folded from its own actions)", "1 completed step" in caps and "0 completed step" in caps)

# a plain rerun preserves the session (it is replayed from the action list)
at.run()
c.check("C1: a plain rerun preserves A's session and completion", machine(at, "A_0")["actions"] == [("step",)] and at.session_state["_done"]["A_m1"] is True)
# stepping B twice does not touch A
at.button(key=_k("B_0", "m", "step")).click().run()
at.button(key=_k("B_0", "m", "step")).click().run()
c.check("C2: stepping B leaves A's actions and step count unchanged", machine(at, "A_0")["actions"] == [("step",)] and len(machine(at, "B_0")["actions"]) == 2)
at.button(key=_k("B_0", "m", "reset")).click().run()
c.check("C3: Reset on B appends a reset action; the fold gives B a fresh machine while A keeps its progress", machine(at, "B_0")["actions"][-1] == ("reset",) and any("0 completed step" in x.value for x in at.caption) and any("1 completed step" in x.value for x in at.caption))
c.check("C4: a solved task stays solved after Reset (completion is not undone by resetting the machine)", machine(at, "B_0")["solved"] is True)


# the session itself: folding is pure and deterministic
def fold_twice() -> bool:
    from components.compiler_construction import cc_arc11_fixtures as F
    p = F.program_of("branch_then")
    acts = [("step",), ("step",), ("run", ()), ("reset",), ("step",), ("set_pc", 3), ("set_temp", "t0", 1)]
    a, b = ui.fold_session(p, ui.M.DEFAULT_POLICY, list(acts), []), ui.fold_session(p, ui.M.DEFAULT_POLICY, list(acts), [])
    return a.state == b.state and a.events == b.events and a.edits == b.edits


c.check("D1: folding the same action list twice gives the identical session (events, state, edits)", fold_twice())


def breakpoint_resume() -> bool:
    from components.compiler_construction import cc_arc11_fixtures as F
    p = F.program_of("branch_then")
    s1 = ui.fold_session(p, ui.M.DEFAULT_POLICY, [("run", (5,))], [5])
    s2 = ui.fold_session(p, ui.M.DEFAULT_POLICY, [("run", (5,)), ("run", (5,))], [5])
    return s1.state.pc == 5 and s1.state.running and s2.state.status == "HALTED" and s1.last_break == 5 and s2.last_break is None


c.check("D2: Run to a breakpoint, then Run again, pauses first and then continues past it (the breakpoint is skipped only once)", breakpoint_resume())


# placement of the same widgets in two Sandbox machines is independent
def _sandbox_pair() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc11_sandbox as sb
    sb.render({"mode": "forge_control_room", "instance_id": "sandbox_A"})
    sb.render({"mode": "forge_control_room", "instance_id": "sandbox_B"})
    st.session_state["_t_mission_states"] = list(st.session_state.get("mission_states", {}).keys())


sp = AppTest.from_function(_sandbox_pair, default_timeout=90)
sp.run()
c.check("E1: two Sandbox control rooms render side by side without a key collision", not sp.exception, str(sp.exception))
sa = [b for b in sp.button if (b.key or "").startswith("sandbox_A_a11_") and b.key.endswith("_step")][0]
sa.click().run()
st_ = sp.session_state["cc_arc11_state"]
n_a = sum(len(v["actions"]) for k, v in st_.get("sandbox_A", {}).items() if isinstance(v, dict) and "actions" in v)
n_b = sum(len(v["actions"]) for k, v in st_.get("sandbox_B", {}).items() if isinstance(v, dict) and "actions" in v)
c.check("E2: stepping Sandbox A records an action under A only", n_a == 1 and n_b == 0, f"{n_a}/{n_b}")
c.check("E3: Sandbox use never creates mission progress", sp.session_state["_t_mission_states"] == [])


# the capstone reads only its OWN mission's state
def _capstone_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc11_audit_harvest as Hh
    from components.compiler_construction import cc_arc11_m8_capstone as m8
    root = Hh.capstone_prefill(7)
    root["CC-11.7_0"] = root.pop("CC-11.8_0")           # move the opened case under ANOTHER mission id
    st.session_state["cc_arc11_state"] = root
    m8.render({"mode": "localize", "instance_id": "CC-11.8_5"})


t = AppTest.from_function(_capstone_app, default_timeout=60)
t.run()
c.check("F1: moving the opened case's state under another mission id leaves the capstone locked (it asks for the case file)", not t.exception and any("Open a case file" in i.value for i in t.info), str([i.value for i in t.info]))
c.check("F2: no investigation table is shown while the case is missing", not t.dataframe)


def _capstone_cold() -> None:
    from components.compiler_construction import cc_arc11_m8_capstone as m8
    m8.render({"mode": "apply_repair", "instance_id": "CC-11.8_8"})


t2 = AppTest.from_function(_capstone_cold, default_timeout=60)
t2.run()
c.check("F3: a later capstone stage on a cold session shows no repair controls and leaks nothing of the answer", not t2.exception and not [s for s in t2.selectbox if "_fix_" in (s.key or "")] and not t2.dataframe)

# bounded feedback on a choice task (five+ items)
def _meet_app() -> None:
    from components.compiler_construction import cc_arc11_m1_first_step as m1
    m1.render({"mode": "meet_machine", "instance_id": "G_0"})


at3 = AppTest.from_function(_meet_app, default_timeout=60)
at3.run()
good = ["0", "RUNNING", "0", "0", "0", "6"]
texts = []
for mask in (1, 2, 4, 8, 16):
    for kk, ans in enumerate(good, 1):
        w = at3.selectbox(key=_k("G_0", "meet", f"item{kk}"))
        w.select(next(o for o in w.options if o != ans) if (mask >> (kk - 1)) & 1 else ans)
    at3.button(key=_k("G_0", "meet", "check")).click().run()
    texts.append(" ".join(x.value for x in at3.caption))
c.check("G1: the first three distinct failed drafts show per-item marks; from the fourth on they are withdrawn", all("[item" in texts[i] for i in range(3)) and "[items:retry]" in texts[3] and "[items:retry]" in texts[4])
c.check("G2: the task stays unsolved throughout", at3.session_state["cc_arc11_state"]["G_0"]["meet"]["solved"] is False)
c.finish()
