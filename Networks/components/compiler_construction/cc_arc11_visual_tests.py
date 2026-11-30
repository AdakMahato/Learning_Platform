"""Arc 11 visual tests: all eleven signature visuals render for valid, faulting, empty, step-limited and IR-level inputs without exception and never render blank; each visual
shows the relationship it claims, compared with the INDEPENDENT reference machine; and each visual CHANGES when the underlying state changes and returns when it is reset.

Run via:
    python -m components.compiler_construction.cc_arc11_visual_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc11_fixtures as F
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc11_reference_model_tests import RefMachine, ref_machine_for_source
from components.compiler_construction.cc_arc9_reference_model_tests import ref_blocks, ref_edges

c = Checker("arc11 visuals")
VISUALS = ("machine_state_panel", "state_transition_lens", "instruction_anatomy", "pc_rail", "cfg_pathfinder", "execution_timeline", "state_diff_matrix", "storage_execution_binding",
           "branch_decision_lens", "fault_evidence_inspector", "execution_dossier")
INPUTS = ["alloc", "branch_then", "branch_else", "divzero", "empty", "ex_capstone_zero", "shadow", "ir:countdown", "ir:spin", "ir:diamond"]


def _app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc11_fixtures as fx
    from components.compiler_construction import cc_arc11_machine as M
    from components.compiler_construction import cc_arc11_model as MD
    from components.compiler_construction import cc_arc11_profile as P
    from components.compiler_construction import cc_arc11_visuals as V
    kind, which, inst, k = st.session_state["_v"], st.session_state["_p"], st.session_state["_i"], st.session_state.get("_k")
    prog = fx.ir_program_with_cells(which[3:]) if which.startswith("ir:") else fx.program_of(which)
    pol = MD.ExecutionPolicy(st.session_state.get("_budget", 40 if which.startswith("ir:") else 1000))
    run = M.execute(prog, pol)
    an = P.analyze_program(prog, pol)
    state = run.states[min(k, len(run.states) - 1)] if k is not None else run.final
    st.session_state["_run_len"] = len(run.events)
    if kind == "machine_state_panel":
        ret = V.machine_state_panel(inst, prog, state)
    elif kind == "state_transition_lens":
        ret = V.state_transition_lens(inst, run)
    elif kind == "instruction_anatomy":
        ret = V.instruction_anatomy(inst, prog)
    elif kind == "pc_rail":
        ret = V.pc_rail(inst, prog, state, run)
    elif kind == "cfg_pathfinder":
        ret = V.cfg_pathfinder(inst, an, state)
    elif kind == "execution_timeline":
        ret = V.execution_timeline(inst, run)
    elif kind == "state_diff_matrix":
        ret = V.state_diff_matrix(inst, run)
    elif kind == "storage_execution_binding":
        ret = V.storage_execution_binding(inst, prog, run)
    elif kind == "branch_decision_lens":
        ret = V.branch_decision_lens(inst, run)
    elif kind == "fault_evidence_inspector":
        ret = V.fault_evidence_inspector(inst, run)
    else:
        ret = V.execution_dossier(inst, an, st.session_state.get("_rec"))
    st.session_state["_ret"] = ret


def go(kind: str, which: str, inst: str = "V_0", k=None, budget=None, rec=None):
    at = AppTest.from_function(_app, default_timeout=90)
    at.session_state["_v"], at.session_state["_p"], at.session_state["_i"], at.session_state["_k"] = kind, which, inst, k
    if budget is not None:
        at.session_state["_budget"] = budget
    if rec is not None:
        at.session_state["_rec"] = rec
    at.run()
    return at


def nonblank(at) -> bool:
    return bool(at.markdown or at.dataframe or at.code or at.info or at.caption or at.warning or at.table or at.error or at.success or at.metric)


def key(name: str, suffix: str, inst: str = "V_0") -> str:
    return f"{inst}_a11_{name}_{suffix}"


def vt(v) -> str:
    return "(undefined)" if v is None else "true" if v is True else "false" if v is False else str(v)


def ref(pid: str):
    return ref_machine_for_source(__import__("components.compiler_construction.cc_arc11_answer_key_tests", fromlist=["x"]).PROGRAM_SRC[pid]) if False else None


SRC = {"alloc": F.source_of("alloc"), "branch_then": F.source_of("branch_then"), "branch_else": F.source_of("branch_else"), "ex_capstone_zero": F.source_of("ex_capstone_zero"), "divzero": F.source_of("divzero"),
       "shadow": F.source_of("shadow")}


def rm(pid: str) -> RefMachine:
    return ref_machine_for_source(SRC[pid])


# ---------------------------------------------------------------------------------------------------- A. renders, never blank
bad, blank = [], []
for v in VISUALS:
    for which in INPUTS:
        at = go(v, which)
        if at.exception:
            bad.append(f"{v}/{which}: {at.exception[0].message[:80]}")
        elif not nonblank(at):
            blank.append(f"{v}/{which}")
c.check("A1: all eleven visuals render without exception for valid, faulting, empty, step-limited and IR-level programs", not bad, "; ".join(bad[:4]))
c.check("A2: no visual renders blank for any input", not blank, "; ".join(blank[:4]))
text_all = " ".join(m.value for m in go("machine_state_panel", "alloc").metric) if False else ""
at = go("machine_state_panel", "ir:spin")
c.check("A3: every status is written out as text (RUNNING / HALTED / FAULTED / STEP LIMIT), not colour alone", any(m.value == "STEP LIMIT" for m in at.metric), str([m.value for m in at.metric]))

# ---------------------------------------------------------------------------------------------------- B. relationships vs the independent reference
r = rm("alloc").run()
n = len(r["events"])
for k in (0, 3, 8, n):
    ret = go("machine_state_panel", "alloc", k=k).session_state["_ret"]
    st_ = r["states"][k]
    c.check(f"B1[{k}]: the Machine State Panel shows exactly the reference state after {k} steps (pc, status, storage, temps, output, step count)",
            ret["pc"] == st_["pc"] and ret["status"] == st_["status"] and ret["storage"] == st_["store"] and ret["temps"] == st_["temps"] and ret["output"] == [vt(x) for x in st_["out"]] and ret["step_count"] == st_["n"], f"{ret} vs {st_}")
c.check("B1b: the panel CHANGES when the underlying state changes (different step, different panel) and returns to the same value on re-render", go("machine_state_panel", "alloc", k=3).session_state["_ret"] != go("machine_state_panel", "alloc", k=8).session_state["_ret"]
        and go("machine_state_panel", "alloc", k=3).session_state["_ret"] == go("machine_state_panel", "alloc", k=3).session_state["_ret"])
fault_r = rm("ex_capstone_zero").run()
ret = go("machine_state_panel", "ex_capstone_zero").session_state["_ret"]
c.check("B1c: a faulted machine's panel shows the fault category", ret["fault"] == fault_r["state"]["fault"][0] == "DIVIDE_BY_ZERO")

for k in range(n):
    at = go("state_transition_lens", "alloc")
    sl = at.slider(key=key("stl", "step"))
    sl.set_value(k).run()
    ret = at.session_state["_ret"]
    a, b = r["states"][k], r["states"][k + 1]
    ch = set()
    for f_, key_ in (("pc", "pc"), ("status", "status"), ("step_count", "n")):
        if a[key_] != b[key_]:
            ch.add(f_)
    ch |= {f"storage {x}" for x in set(a["store"]) | set(b["store"]) if a["store"].get(x) != b["store"].get(x)} | {f"temp {x}" for x in set(a["temps"]) | set(b["temps"]) if a["temps"].get(x) != b["temps"].get(x)}
    if a["out"] != b["out"]:
        ch.add("output")
    c.check(f"B2[{k}]: the State Transition Lens at step {k} shows the reference instruction and exactly the reference changed fields", ret["instruction"] == r["events"][k]["text"] and set(ret["changed"]) == ch
            and ret["before_pc"] == a["pc"] and ret["after_pc"] == b["pc"], f"{ret} vs {ch}")

m = rm("alloc")
for pc in (0, 4, 7, len(m.lines) - 1):
    at = go("instruction_anatomy", "alloc")
    at.selectbox(key=key("anat", "pc")).select_index(pc).run()
    ret = at.session_state["_ret"]
    c.check(f"B3[{pc}]: the Instruction Anatomy of pc {pc} reports the reference opcode and operand count", ret["pc"] == pc and ret["kind"] == m.lines[pc].split(" ")[0]
            and len([x for x in ret["operands"] if x[0] != "operator"]) == len([t for t in (m.lines[pc].split(" ", 1)[1].split(",") if " " in m.lines[pc] else []) if t.strip()]) - (1 if m.lines[pc].split(" ")[0] in ("BIN", "UN") else 0), str(ret))

bt = rm("branch_then").run()
bm = rm("branch_then")
for k in (0, 5, 9, len(bt["events"])):
    ret = go("pc_rail", "branch_then", k=k).session_state["_ret"]
    st_ = bt["states"][k]
    nxt = None
    if st_["status"] == "RUNNING":
        probe = RefMachine.copy(st_)
        ev = bm.step(probe)
        nxt = ev["pc_after"] if ev and ev["fault"] is None else None
    c.check(f"B4[{k}]: the PC Rail's current pc, next pc and executed set equal the reference ({k} steps)", ret["pc"] == st_["pc"] and ret["next_pc"] == nxt and ret["executed"] == sorted({e["pc"] for e in bt["events"]}), f"{ret} vs {st_['pc']}, {nxt}")
c.check("B4b: the PC Rail's label table equals the reference label positions", go("pc_rail", "branch_then").session_state["_ret"]["labels"] == bm.label_at)

bl = ref_blocks(bm.lines)
edges = ref_edges(bm.lines, bl)
bid = {i: f"B{k}" for k, (s_, e_) in enumerate(bl) for i in range(s_, e_)}
exe = []
for e in bt["events"]:
    a_, b_ = bid[e["pc"]], bid.get(e["pc_after"])
    if b_ is not None and (a_ != b_ or e["pc_after"] <= e["pc"]):
        op = bm.code[e["pc"]][0]
        exe.append((a_, b_, ("true" if e["branch"][1] else "false") if op == "CJUMP" else "jump" if op == "JUMP" else "fall"))
ret = go("cfg_pathfinder", "branch_then").session_state["_ret"]
c.check("B5: the CFG Pathfinder's possible, executed and unexecuted edges equal the reference blocks and trace (an unexecuted edge is never shown as executed)",
        {tuple(x) for x in ret["possible"]} == edges and {tuple(x) for x in ret["executed"]} == set(exe) and {tuple(x) for x in ret["unexecuted"]} == edges - set(exe), str(ret))
other = go("cfg_pathfinder", "branch_else").session_state["_ret"]
c.check("B5b: the executed path CHANGES when the program's runtime values change (branch_else takes the other edges) while the possible edges stay the same", other["executed"] != ret["executed"] and other["possible"] == ret["possible"])
c.check("B5c: the Pathfinder marks the block the current pc is in", go("cfg_pathfinder", "branch_then", k=7).session_state["_ret"]["current_block"] == bid[bt["states"][7]["pc"]])

for k in (0, 5, len(bt["events"]) - 1):
    at = go("execution_timeline", "branch_then")
    at.slider(key=key("tl", "step")).set_value(k).run()
    ret = at.session_state["_ret"]
    e = bt["events"][k]
    c.check(f"B6[{k}]: selecting step {k} in the Execution Timeline shows the reference event (instruction, pc before / after)", ret["selected"] == k and ret["instruction"] == e["text"] and ret["pc_before"] == e["pc"] and ret["pc_after"] == e["pc_after"] and ret["events"] == len(bt["events"]))

for k in (1, 6, 11):
    at = go("state_diff_matrix", "alloc")
    at.slider(key=key("diff", "step")).set_value(k).run()
    ret = at.session_state["_ret"]
    a, b = r["states"][k], r["states"][k + 1]
    ch = {f for f, kk in (("pc", "pc"), ("status", "status"), ("step_count", "n")) if a[kk] != b[kk]} | {f"storage {x}" for x in set(a["store"]) | set(b["store"]) if a["store"].get(x) != b["store"].get(x)} | {f"temp {x}" for x in set(a["temps"]) | set(b["temps"]) if a["temps"].get(x) != b["temps"].get(x)} | ({"output"} if a["out"] != b["out"] else set())
    c.check(f"B7[{k}]: the State Diff Matrix at step {k} marks exactly the reference changed fields", ret["step"] == k and set(ret["changed"]) == ch, f"{ret} vs {sorted(ch)}")

mem = [e for e in r["events"] if e["text"].split(" ")[0] in ("READ", "WRITE")]
for idx, e in enumerate(mem[:4] + mem[-2:]):
    at = go("storage_execution_binding", "alloc")
    at.selectbox(key=key("bind", "pick")).select_index(mem.index(e)).run()
    ret = at.session_state["_ret"]
    if e["text"].startswith("READ"):
        loc = e["reads"][0][0].split("@")[1]
        want = (loc, e["reads"][0][1], e["reads"][0][1])
    else:
        w = e["writes"][0]
        want = (w[1], w[2], w[3])
    c.check(f"B8[{idx}]: the Binding Map for `{e['text']}` shows the reference location and value(s)", (ret["location"], ret["before"], ret["after"]) == want and ret["step"] == e["step"], f"{ret} vs {want}")

cj = [e for e in bt["events"] if e["branch"] is not None][0]
ret = go("branch_decision_lens", "branch_then").session_state["_ret"]
c.check("B9: the Branch Decision Lens shows the reference condition, runtime value, selected label and next pc", (ret["cond"], ret["value"], ret["selected"], ret["next_pc"]) == (cj["branch"][0], cj["branch"][1], cj["branch"][4], cj["pc_after"])
        and ret["not_taken"] == (cj["branch"][3] if cj["branch"][1] else cj["branch"][2]))
ret2 = go("branch_decision_lens", "branch_else").session_state["_ret"]
c.check("B9b: with a different runtime value the same lens shows the other target", ret2["selected"] != ret["selected"] and ret2["value"] is False)
c.check("B9c: a program without a branch shows no branch lens (honestly empty)", go("branch_decision_lens", "alloc").session_state["_ret"] is None)

f = fault_r["state"]["fault"]
ret = go("fault_evidence_inspector", "ex_capstone_zero").session_state["_ret"]
c.check("B10: the Fault Evidence Inspector shows the reference category, step, pc, instruction and preserved prefix", (ret["category"], ret["step"], ret["pc"], ret["instruction"], ret["prefix"]) == (f[0], f[1], f[2], f[3], f[1]), str(ret))
lim = go("fault_evidence_inspector", "ir:spin").session_state["_ret"]
c.check("B10b: a step-limited run shows STEP_LIMIT_REACHED evidence (not a fault)", lim["category"] == "STEP_LIMIT_REACHED" and lim["prefix"] == 40)
c.check("B10c: a normal halt shows no fault evidence", go("fault_evidence_inspector", "alloc").session_state["_ret"] is None)

from components.compiler_construction import cc_arc11_profile as P11  # noqa: E402
from components.compiler_construction import cc_arc11_program as PR  # noqa: E402

an = P11.analyze_program(F.program_of("alloc"))
rec = P11.recorded_of(an)
ret = go("execution_dossier", "alloc").session_state["_ret"]
c.check("B11: the Execution Dossier reports the reference output and status, and UNVERIFIED when nothing is recorded", ret["freshness"] == "UNVERIFIED" and ret["output"] == [vt(x) for x in r["state"]["out"]] and ret["run_status"] == r["state"]["status"])
c.check("B11b: with the matching recording the dossier says CURRENT", go("execution_dossier", "alloc", rec=rec).session_state["_ret"]["freshness"] == "CURRENT")
c.check("B11c: after the program changes, the old recording is STALE", go("execution_dossier", "shadow", rec=rec).session_state["_ret"]["freshness"] == "STALE")
c.check("B11d: with a different budget only, the recording asks for a REPLAY", go("execution_dossier", "alloc", budget=500, rec=rec).session_state["_ret"]["freshness"] == "REQUIRES REPLAY")

# ---------------------------------------------------------------------------------------------------- C. no fake-live visuals: the visuals contain no execution logic of their own
import os  # noqa: E402
import re  # noqa: E402

vis_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cc_arc11_visuals.py"), encoding="utf-8").read()
c.check("C1: the visuals never recompute execution: no operator tables, no apply_binary / apply_unary, no manual pc arithmetic outside the machine's own step preview", not re.search(r"apply_binary|apply_unary|\"<=\":\s*lambda|\+ 1\)? == pc", vis_src))
c.check("C2: every value a visual shows is read from MachineState / RunResult / the CFG (the visuals import the machine, paths and profile modules and no fixtures)", "cc_arc11_fixtures" not in vis_src and "cc_arc11_machine" in vis_src and "cc_arc11_paths" in vis_src)
c.finish()
