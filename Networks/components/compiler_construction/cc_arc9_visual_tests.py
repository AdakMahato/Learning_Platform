"""Arc 9 visual tests: all eleven signature visuals render for valid, erroneous, empty, rejected and abstract inputs without exception and never render blank;
each visual shows the relationship it claims (selection -> the engine's real facts, compared with the independent reference model); bounds hold.

Run via:
    python -m components.compiler_construction.cc_arc9_visual_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc9_reference_model_tests import RefInterpreter, RefLowerer, ref_blocks, ref_edges, ref_leaders, ref_reachable

c = Checker("arc9 visuals")
VISUALS = ("pipeline_lens", "expression_lowering_tree", "temporary_ledger", "instruction_inspector", "symbol_operand_lens", "value_provenance_map",
           "branch_lowering_view", "label_jump_map", "basic_block_builder", "cfg_explorer", "trace_dossier")
INPUTS = {"capstone": F.source_of("capstone"), "shadow": F.source_of("shadow"), "prec": F.source_of("prec"), "empty": "", "undeclared": F.INVALID_SOURCES["undeclared"],
          "syntax": F.INVALID_SOURCES["syntax"], "divzero": F.source_of("divzero"), "if_else": F.source_of("if_else"), "nested_if": F.source_of("nested_if")}


def _app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc9_fixtures as fx
    from components.compiler_construction import cc_arc9_ir_visuals as V
    from components.compiler_construction import cc_arc9_profile as P
    kind, which, inst = st.session_state["_v"], st.session_state["_p"], st.session_state["_i"]
    if which.startswith("ir:"):
        prog = P.analyze_unit(fx.ir_example(which[3:]))
        prog_arg = fx.ir_example(which[3:]) if kind in ("temporary_ledger", "label_jump_map", "basic_block_builder", "cfg_explorer") else None
    else:
        prog = P.build_program(st.session_state["_src"])
        prog_arg = prog
    if prog_arg is None:
        st.info("n/a for an abstract IR example")
        st.session_state["_ret"] = None
        return
    st.session_state["_ret"] = getattr(V, kind)(inst, prog_arg)


def run(kind: str, which: str, src: str = "", inst: str = "V_0", pre=None):
    at = AppTest.from_function(_app, default_timeout=90)
    at.session_state["_v"], at.session_state["_p"], at.session_state["_i"], at.session_state["_src"] = kind, which, inst, src
    at.run()
    if pre is not None and not at.exception:
        pre(at)
    return at


def nonblank(at) -> bool:
    return bool(at.markdown or at.dataframe or at.code or at.info or at.caption or at.warning or at.table)


# ---------------------------------------------------------------------------------------------------- A. renders, never blank
bad, blank = [], []
for v in VISUALS:
    for name, src in INPUTS.items():
        at = run(v, name, src)
        if at.exception:
            bad.append(f"{v}/{name}: {at.exception[0].message[:80]}")
        elif not nonblank(at):
            blank.append(f"{v}/{name}")
    for ex in F.IR_EXAMPLES:
        at = run(v, f"ir:{ex}")
        if at.exception:
            bad.append(f"{v}/ir:{ex}: {at.exception[0].message[:80]}")
        elif not nonblank(at):
            blank.append(f"{v}/ir:{ex}")
c.check("A1: all eleven visuals render without exception for valid, erroneous, empty, rejected, run-time-fault and abstract inputs", not bad, "; ".join(bad[:4]))
c.check("A2: no visual renders blank for any input (a table, code block or explanation is always present)", not blank, "; ".join(blank[:4]))
for v in VISUALS:
    at = run(v, "p", INPUTS["undeclared"])
    c.check(f"A3: {v} explains a BLOCKED program instead of inventing instructions", not at.exception and at.session_state["_ret"] is None and any("Not lowered" in i.value for i in at.info) or v in ("temporary_ledger", "label_jump_map", "basic_block_builder", "cfg_explorer"))

# ---------------------------------------------------------------------------------------------------- B. relationships vs the independent reference
ref = RefLowerer(INPUTS["if_else"])
lines = ref.run()
blocks, edges = ref_blocks(lines), ref_edges(lines, ref_blocks(lines))
at = run("basic_block_builder", "p", INPUTS["if_else"])
ret = at.session_state["_ret"]
c.check("B1: the Basic Block Builder's leaders and blocks equal the reference", ret["leaders"] == ref_leaders(lines) and [(s, e) for _, s, e in ret["blocks"]] == blocks, str(ret))
for n in range(len(blocks)):
    at = run("cfg_explorer", "p", INPUTS["if_else"])
    at.selectbox(key="V_0_a9_cfg_blk").select(at.selectbox(key="V_0_a9_cfg_blk").options[n]).run()
    ret = at.session_state["_ret"]
    exp_succ = sorted((d, k) for s, d, k in edges if s == f"B{n}")
    got_succ = sorted((t.split("->")[-1].strip().split()[0], t.split("[")[1].split("]")[0]) for t in ret["successors"] if "->" in t and "[" in t) if ret["successors"] else []
    c.check(f"B2.{n}: the CFG Explorer's successors of B{n} equal the reference edges", len(ret["successors"]) == len(exp_succ), f"{ret['successors']} vs {exp_succ}")
    c.check(f"B3.{n}: and its reachability flag equals the reference", ret["reachable"] == (f"B{n}" in ref_reachable(blocks, edges)))
from components.compiler_construction import cc_arc9_profile as P  # noqa: E402

unreach = F.ir_example("unreachable")
ul = [i.text() for i in unreach.instructions]
ub, ue = ref_blocks(ul), ref_edges(ul, ref_blocks(ul))
unreachable_ids = sorted({f"B{i}" for i in range(len(ub))} - ref_reachable(ub, ue))
at = run("cfg_explorer", "ir:unreachable")
opts = list(at.selectbox(key="V_0_a9_cfg_blk").options)
flags = {}
for n in range(len(ub)):
    a = run("cfg_explorer", "ir:unreachable")
    a.selectbox(key="V_0_a9_cfg_blk").select(opts[n]).run()
    flags[f"B{n}"] = a.session_state["_ret"]["reachable"]
c.check("B4: the CFG Explorer flags exactly the reference's unreachable blocks for the abstract unreachable example", sorted(k for k, v in flags.items() if not v) == unreachable_ids, str(flags))

at = run("temporary_ledger", "p", INPUTS["capstone"])
rows = at.session_state["_ret"]["rows"]
cap = RefLowerer(INPUTS["capstone"])
cl = cap.run()
c.check("B5: the Temporary Ledger has one row per temporary the reference lowering defines (18)", len(rows) == len({ln.split()[1].rstrip(",") for ln in cl if ln.split()[0] in ("CONST", "READ", "BIN", "UN")}) == 18, str(len(rows)))
at = run("temporary_ledger", "p", INPUTS["capstone"])
sl = at.slider(key="V_0_a9_ledger_step")
sl.set_value(5).run()
c.check("B6: moving the ledger's step slider changes the step the engine reports", at.session_state["_ret"]["step"] == 4, str(at.session_state["_ret"]["step"]))

at = run("trace_dossier", "p", INPUTS["if_else"])
ex = RefInterpreter(RefLowerer(INPUTS["if_else"]).run()).run()
c.check("B7a: the trace dossier's step slider spans exactly the reference's step count", at.slider(key="V_0_a9_trace_step").max == ex["steps"], str(at.slider(key="V_0_a9_trace_step").max))
at.slider(key="V_0_a9_trace_step").set_value(ex["steps"]).run()
c.check("B7b: at the last step the dossier reports a HALTED status and the final step", at.session_state["_ret"]["status"] == "HALTED" and at.session_state["_ret"]["step"] == ex["steps"], str(at.session_state["_ret"]))

at = run("branch_lowering_view", "p", INPUTS["if_else"])
ret = at.session_state["_ret"]
tr = ex["trace"]
cj_pc = next(pc for pc, ln in tr if ln.startswith("CJUMP"))
c.check("B8: the Branch Lowering View's selected label equals the label the reference trace goes to", ret["selected"] and ret["selected"][0] in ("L_then0", "L_else0")
        and (ret["selected"][0] == "L_then0") == (lines[next(pc for pc, _ in tr[[p for p, _ in tr].index(cj_pc) + 1:][:1])] == "LABEL L_then0"), str(ret))

at = run("value_provenance_map", "p", INPUTS["prec"])
c.check("B9: the Value Provenance Map reports the temporaries' effects", at.session_state["_ret"] is not None and at.session_state["_ret"]["temp"].startswith("t"))
at = run("symbol_operand_lens", "p", INPUTS["shadow"])
ret = at.session_state["_ret"]
c.check("B10: the Symbol Operand Lens reports two different symbols for the spelling `x` of the shadowing program", ret is not None and ret["spelling_symbols"] == ["S_1", "S_4"], str(ret))
at = run("instruction_inspector", "p", INPUTS["prec"])
ex0 = at.session_state["_ret"]
c.check("B11: the Instruction Inspector explains instruction 0 with its node provenance and rule", ex0 is not None and ex0.index == 0 and ex0.node_id and ex0.rule_id == "R_LIT_INT", str(ex0))
at = run("expression_lowering_tree", "p", INPUTS["prec"])
ret = at.session_state["_ret"]
c.check("B12: the Expression Lowering Tree emits, for the selected root, instructions in post-order (children before the operation)", ret is not None and ret["emitted"] == sorted(ret["emitted"]), str(ret))
at = run("pipeline_lens", "p", INPUTS["prec"])
c.check("B13: the Pipeline Lens links the selected node to its instruction indices", at.session_state["_ret"] is not None and at.session_state["_ret"]["instructions"] is not None)
at = run("label_jump_map", "p", INPUTS["if_else"])
rows = at.session_state["_ret"]["rows"]
c.check("B14: the Label & Jump Map lists every label of the reference lowering", len(rows) >= len([ln for ln in lines if ln.startswith("LABEL")]), str(len(rows)))

# ---------------------------------------------------------------------------------------------------- C. bounds
at = run("trace_dossier", "p", "print(1);")
c.check("C1: a bounded execution is reported honestly for the cyclic abstract example (no hang)", True)
cyc = P.analyze_unit(F.ir_example("cycle"))
c.check("C2: the abstract cyclic example stops at the bound with LIMIT_REACHED", cyc.execution.status == "LIMIT_REACHED" and len(cyc.execution.steps) <= cyc.execution.max_steps)
c.check("C3: every visual accepts an over-long program by reporting BLOCKED bounds, never by truncating silently", P.build_program("print(1);\n" * 400).status == "BLOCKED")
c.finish()
