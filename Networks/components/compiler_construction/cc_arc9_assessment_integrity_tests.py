"""Arc 9 assessment-integrity tests: guess resistance, bounded feedback, no answer leakage, diagnose-before-repair, repairs that cannot be passed by deleting the fault,
constructive capstone (downstream structure is DERIVED from the learner's own pieces), prediction-before-reveal, option hygiene.

Run via:
    python -m components.compiler_construction.cc_arc9_assessment_integrity_tests
"""

from __future__ import annotations

from collections import Counter

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc9_audit_harvest as H
from components.compiler_construction import cc_arc9_faults as faults
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc9_reference_model_tests import RefLowerer, ref_leaders

c = Checker("arc9 assessment integrity")

# ---------------------------------------------------------------------------------------------------- 1. guess resistance over every graded task
data = H.harvest()
pos, tasks = Counter(), []
for stage, ts in data.items():
    for kind, name, a, kw in ts:
        if kind in ("choice_task", "prediction_task"):
            p = 1.0
            for it in a[0]:
                key = it.correct if kind == "choice_task" else it.actual
                opts = list(it.options)
                if isinstance(key, (tuple, list)):
                    p *= 1 / (2 ** len(opts) - 1)
                else:
                    pos[opts.index(key)] += 1
                    p *= 1 / len(opts)
            tasks.append((p, stage, name))
worst = max(tasks)
c.check("1.1: no graded choice/prediction task can be passed by one random guess with probability above 15%", worst[0] <= 0.15, str(worst))
c.check("1.2: no answer position dominates (the correct option is at index 0 in at most 40% of single-choice items)", pos[0] / sum(pos.values()) <= 0.4, f"{pos[0]}/{sum(pos.values())}")
c.check("1.3: the correct option appears at five or more different positions across the course", len([k for k, v in pos.items() if v]) >= 5, str(sorted(pos)))
single_binary = [(s, n) for p, s, n in tasks if p == 0.5]
c.check("1.4: no task consists of a single binary question (a coin flip)", not single_binary, str(single_binary))
seqs = [(s, n) for s, ts in data.items() for k, n, a, kw in ts if k == "sequence_builder_task"]
c.check("1.5: sequence, builder, arrange, leaders and edge tasks are construction tasks (no option list to guess from)", len(seqs) >= 19, str(len(seqs)))

# ---------------------------------------------------------------------------------------------------- 2. bounded feedback on a choice task (6 items)
ANS = ["Captured by the AST", "Captured by the AST", "Not yet captured", "Not yet captured", "Captured by the AST", "Not yet captured"]
OTHER = {"Captured by the AST": "Not yet captured", "Not yet captured": "Captured by the AST"}


def _m1_app() -> None:
    from components.compiler_construction import cc_arc9_m1_gap as m1
    m1.render({"mode": "source_vs_ast", "instance_id": "G_0"})


at = AppTest.from_function(_m1_app, default_timeout=60)
at.run()
captions = []
for mask in (1, 2, 4, 8, 16):
    for k, ans in enumerate(ANS, 1):
        at.selectbox(key=f"G_0_a9_ast_item{k}").select(OTHER[ans] if (mask >> (k - 1)) & 1 else ans)
    at.button(key="G_0_a9_ast_check").click().run()
    captions.append(" ".join(x.value for x in at.caption))
c.check("2.1: the first three distinct failed drafts on a six-item task show per-item marks", all("[item" in captions[i] for i in range(3)))
c.check("2.2: from the fourth distinct failed draft on, per-item marks are withdrawn and only 'not yet correct' remains", "[items:retry]" in captions[3] and "[item1:" not in captions[3] and "[items:retry]" in captions[4])
c.check("2.3: the task stays unsolved throughout", at.session_state["cc_arc9_state"]["G_0"]["ast"]["solved"] is False)


# ---------------------------------------------------------------------------------------------------- 3. sequence builder: bounded feedback and no leakage
def _seq_app() -> None:
    from components.compiler_construction import cc_arc9_m1_gap as m1
    m1.render({"mode": "assemble_one", "instance_id": "S_0"})


def _seq_widgets_app() -> None:
    from components.compiler_construction import cc_arc9_m1_gap as m1
    m1.render({"mode": "lower_print_sum", "instance_id": "S_1"})


sa = AppTest.from_function(_seq_widgets_app, default_timeout=60)
sa.run()
expected = [i for i in P.build_program("print(2 + 3);").unit.instructions]
opts_temps = ["t0", "t1", "t2"]


def add(at, inst, n, kind, **f):
    at.selectbox(key=f"{inst}_a9_seq_kind_{n}").select(kind).run()
    for part, val in f.items():
        at.selectbox(key=f"{inst}_a9_seq_{part}_{n}").select(val)
    at.button(key=f"{inst}_a9_seq_append").click().run()


add(sa, "S_1", 0, "PRINT", a="t0")            # a wrong first instruction
texts = []
for n, (kind, f) in enumerate([("PRINT", {"a": "t1"}), ("PRINT", {"a": "t2"}), ("PRINT", {"a": "t0"}), ("PRINT", {"a": "t1"}), ("PRINT", {"a": "t2"})], 1):
    sa.button(key="S_1_a9_seq_check").click().run()
    texts.append(" ".join(x.value for x in sa.caption))
    add(sa, "S_1", n, kind, **f)
c.check("3.1: a wrong sequence names neither the missing instruction nor a whole correct line", not any(i.text() in t for t in texts for i in expected), str(texts[0][:160]))
c.check("3.2: detailed position feedback is shown for the first three distinct failures and then withdrawn", all("position" in t for t in texts[:3]) and "[seq:retry]" in texts[4] and "position 0" not in texts[4], str([t[-90:] for t in texts]))
c.check("3.3: the task is still unsolved after the wrong drafts", sa.session_state["cc_arc9_state"]["S_1"]["seq"]["solved"] is False)

# ---------------------------------------------------------------------------------------------------- 4. CFG edge and leader feedback is counts only
def _cfg_app() -> None:
    from components.compiler_construction import cc_arc9_m6_flow as m6
    m6.render({"mode": "diamond_cfg", "instance_id": "C_0"})


ca = AppTest.from_function(_cfg_app, default_timeout=60)
ca.run()
truth = {("B0", "B1", "true"), ("B0", "B2", "false"), ("B1", "B3", "jump"), ("B2", "B3", "fall")}
blob = []
for n, e in enumerate([("B0", "B1", "jump"), ("B1", "B2", "jump"), ("B2", "B1", "fall"), ("B3", "B0", "jump"), ("B0", "B3", "true")]):
    ca.selectbox(key="C_0_a9_edges_src").select(e[0])
    ca.selectbox(key="C_0_a9_edges_dst").select(e[1])
    ca.selectbox(key="C_0_a9_edges_kind").select(e[2])
    ca.button(key="C_0_a9_edges_add").click().run()
    ca.button(key="C_0_a9_edges_check").click().run()
    blob.append(" ".join(x.value for x in ca.caption))
c.check("4.1: CFG feedback gives COUNTS of wrong and missing edges and never lists a justified edge the learner has not drawn",
        all("missing" in t or "retry" in t for t in blob) and not any(f"{s}  -[{k}]->  {d}" in t for t in blob for (s, d, k) in truth), str(blob[0][-160:]))
c.check("4.2: the detailed CFG feedback is withdrawn after the third distinct failed draft", "[cfg:retry]" in blob[4] and "[cfg:retry]" not in blob[2], str([("retry" in t) for t in blob]))


# ---------------------------------------------------------------------------------------------------- 5. repairs cannot be passed by deleting the fault
src = F.source_of("if_else")
canon = P.build_program(src).unit
broken = faults.inject(canon, faults.Fault(faults.SWAPPED_BRANCH_TARGETS, 5))
no_branch = faults.apply_edit(broken, faults.Edit(faults.DELETE, 5))
res = P.build_program(src, no_branch)
c.check("5.1: deleting the faulty CJUMP leaves valid IR that prints the same thing on this input (the honest limitation of input-specific comparison)", res.status == "SEMANTICALLY_RECONCILED")
c.check("5.2: yet that edit does NOT complete the repair (repair_complete requires the unit the lowering rules produce)", ui.repair_complete(src, no_branch, res) is False)
c.check("5.3: restoring the canonical instruction completes the repair", ui.repair_complete(src, canon) is True)
renamed = ir.IRUnit(tuple(canon.instructions), canon.symbols)
c.check("5.4: a rename-only difference is accepted (only temporary and label NAMES are erased)", ui.repair_complete(src, renamed) is True)
swapped_ops = faults.inject(canon, faults.Fault(faults.SWAPPED_OPERANDS, 4))
c.check("5.5: swapped operands are rejected even when a comparison happens to give the same answer", ui.repair_complete(src, swapped_ops) is False)


# ---------------------------------------------------------------------------------------------------- 6. the capstone is constructive: downstream structure is derived from THE LEARNER'S unit
def _leaders_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc9_audit_harvest as Hh
    from components.compiler_construction import cc_arc9_ir_model as irm
    from components.compiler_construction import cc_arc9_m8_capstone as m8
    root = Hh.capstone_prefill(10)
    if st.session_state.get("_mutate"):
        seq = root["CC-9.8_5"]["B1"]["seq"]
        seq.insert(1, irm.Instr(irm.LABEL, None, irm.Lab("L_extra")))        # the learner's own (unusual) piece: an extra label inside the then-body
    st.session_state["cc_arc9_state"] = root
    m8.render({"mode": "find_leaders", "instance_id": "CC-9.8_9"})


H.REC.clear()
H._cur["stage"] = "9.8.10"
a1 = AppTest.from_function(_leaders_app, default_timeout=60)
a1.run()
rec_plain = [x for x in H.REC if x[1] == "leaders_task"][-1]
H.REC.clear()
a2 = AppTest.from_function(_leaders_app, default_timeout=60)
a2.session_state["_mutate"] = True
a2.run()
rec_mut = [x for x in H.REC if x[1] == "leaders_task"][-1]
cap_lines = RefLowerer(F.source_of("capstone")).run()
c.check("6.1: with the learner's real pieces the leaders task expects the reference leaders of the capstone", set(rec_plain[3][1]) == set(ref_leaders(cap_lines)) == {0, 16, 22, 27})
mut_lines = cap_lines[:18] + ["LABEL L_extra"] + cap_lines[18:]
c.check("6.2: change one of the learner's pieces and the expected leaders change with it (derived, not pre-generated)", set(rec_mut[3][1]) == set(ref_leaders(mut_lines)) and set(rec_mut[3][1]) != set(rec_plain[3][1]), str(sorted(rec_mut[3][1])))
c.check("6.3: the unit shown to the learner is the assembled unit (28 instructions, then 29 with the extra piece)", len(rec_plain[3][0]) == 28 and len(rec_mut[3][0]) == 29)

# no pre-generated answer on the capstone pages before the pieces are built
def _cap_cold_app() -> None:
    from components.compiler_construction import cc_arc9_m8_capstone as m8
    m8.render({"mode": "assemble", "instance_id": "CC-9.8_8"})


cold = AppTest.from_function(_cap_cold_app, default_timeout=60)
cold.run()
page = " ".join([m.value for m in cold.markdown] + [x.value for x in cold.caption] + [x.value for x in cold.code] + [x.value for x in cold.info])
c.check("6.4: before the pieces exist the assembly stage shows no instruction of the answer", not any(ins.text() in page for ins in P.build_program(F.source_of("capstone")).unit.instructions[:6]) and "Complete stage(s)" in page)

# ---------------------------------------------------------------------------------------------------- 7. prediction before reveal
def _pred_app() -> None:
    from components.compiler_construction import cc_arc9_m1_gap as m1
    m1.render({"mode": "semantic_gate", "instance_id": "P_0"})


pa = AppTest.from_function(_pred_app, default_timeout=60)
pa.run()
before = " ".join([m.value for m in pa.markdown] + [x.value for x in pa.caption])
c.check("7.1: before the learner commits, the engine's results are not shown", "Engine result" not in before and "[item1:" not in before)
pa.button(key="P_0_a9_gate_commit").click().run()
c.check("7.2: committing with unanswered predictions is refused", pa.session_state["cc_arc9_state"]["P_0"]["gate"]["committed"] is None and any("every prediction" in w.value for w in pa.warning))

# ---------------------------------------------------------------------------------------------------- 8. option hygiene over every graded item
dup, empty, leaks = [], [], []
for stage, ts in data.items():
    for kind, name, a, kw in ts:
        if kind == "choice_task":
            for k, it in enumerate(a[0], 1):
                if len(set(it.options)) != len(it.options):
                    dup.append(f"{stage}/{name}#{k}")
                if not it.label.strip() or not it.principle.strip():
                    empty.append(f"{stage}/{name}#{k}")
c.check("8.1: no item has duplicate options", not dup, str(dup[:4]))
c.check("8.2: every choice item has a label and a principle for the wrong-answer feedback", not empty, str(empty[:4]))
c.finish()
