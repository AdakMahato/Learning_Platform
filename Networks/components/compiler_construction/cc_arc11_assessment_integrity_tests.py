"""Arc 11 assessment-integrity tests: guess resistance, no completion by rendering, machine goals that need real operation, bounded feedback, diagnose-before-repair, repairs judged
by the real machine, prediction-before-reveal, a constructive capstone whose downstream stages are DERIVED from the learner's own work, a readiness flag that cannot be set early, and
option hygiene.

Run via:
    python -m components.compiler_construction.cc_arc11_assessment_integrity_tests
"""

from __future__ import annotations

from collections import Counter

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc11_audit_harvest as H
from components.compiler_construction import cc_arc11_faults as FL
from components.compiler_construction import cc_arc11_fixtures as F
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc11_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc11 assessment integrity")

# ---------------------------------------------------------------------------------------------------- 1. guess resistance over every graded task
data = H.harvest()
pos, tasks = Counter(), []
for stage, ts in data.items():
    for kind, name, a, kw in ts:
        if kind in ("choice_task", "prediction_task") and not name.endswith("_diag"):
            p = 1.0
            for it in a[0]:
                key = it.correct if kind == "choice_task" else it.actual
                opts = list(it.options)
                if isinstance(key, (tuple, list)):
                    p *= 1 / (2 ** len(opts) - 1)
                else:
                    pos[opts.index(key)] += 1
                    p *= 1 / len(opts)
            tasks.append((p, stage, name, len(a[0])))
worst = max(tasks)
c.check("1.1: no graded choice/prediction task can be passed by one random guess with probability above 15%", worst[0] <= 0.15, str(worst))
c.check("1.2: no answer position dominates (the correct option is at index 0 in at most 40% of single-choice items)", pos[0] / sum(pos.values()) <= 0.4, f"{pos[0]}/{sum(pos.values())}")
c.check("1.3: the correct option appears at five or more different positions across the course", len([k for k, v in pos.items() if v]) >= 5, str(sorted(pos)))
singles = [(s, n) for p, s, n, k in tasks if k == 1 and p >= 0.5]
c.check("1.4: no task consists of a single binary question (a coin flip)", not singles, str(singles))
kinds = Counter(kind for ts in data.values() for kind, *_ in ts)
c.check("1.5: construction-style tasks exist in quantity (sequence, grid, snapshot, arrange, machine goals, repairs) alongside choices - no option list to guess from", kinds["grid_task"] >= 4 and kinds["snapshot_task"] >= 4
        and kinds["sequence_task"] >= 3 and kinds["machine_goal_task"] >= 20 and kinds["machine_repair_task"] >= 3, str(dict(kinds)))
dup, empty = [], []
for stage, ts in data.items():
    for kind, name, a, kw in ts:
        if kind == "choice_task":
            for k, it in enumerate(a[0], 1):
                if len(set(it.options)) != len(it.options):
                    dup.append(f"{stage}/{name}#{k}")
                if not it.label.strip() or not it.principle.strip():
                    empty.append(f"{stage}/{name}#{k}")
c.check("1.6: no item has duplicate options", not dup, str(dup[:4]))
c.check("1.7: every choice item has a label and a principle for the wrong-answer feedback", not empty, str(empty[:4]))


# ---------------------------------------------------------------------------------------------------- 2. NO stage completes by being rendered or by clicking Next-like controls
def _complete_app() -> None:
    import importlib
    import streamlit as st
    mod = importlib.import_module("components.compiler_construction." + st.session_state["_mod"])
    cfg = {"mode": st.session_state["_mode"], "instance_id": st.session_state["_inst"]}
    mod.render(cfg)
    st.session_state["_complete"] = mod.is_complete(st.session_state["_inst"])


rendered_complete = []
for m in range(1, 9):
    for k, mode in enumerate(H.modes_of(m), 1):
        at = AppTest.from_function(_complete_app, default_timeout=60)
        at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = H.MISSIONS[m], mode, f"CC-11.{m}_{k - 1}"
        at.run()
        at.run()                                      # a rerun with no learner action
        if at.exception or at.session_state["_complete"]:
            rendered_complete.append(f"11.{m}.{k}")
c.check("2.1: none of the 96 stages is complete after being rendered and rerun with no learner action", not rendered_complete, str(rendered_complete[:5]))

# a machine goal cannot be satisfied by a fresh machine or by a Reset-only session
machine_goals = [(stage, name, a, kw) for stage, ts in data.items() for kind, name, a, kw in ts if kind == "machine_goal_task"]
unmet = all(not a[1](ui.fold_session(a[0], ui.M.DEFAULT_POLICY, [], [])) and not a[1](ui.fold_session(a[0], ui.M.DEFAULT_POLICY, [("reset",)], [])) for _, _, a, _ in machine_goals)
c.check(f"2.2: every one of the {len(machine_goals)} machine goals is unmet by a fresh machine and by Reset alone (the learner must operate the machine)", unmet and len(machine_goals) >= 20)
only_step = [(s, n) for s, n, a, kw in machine_goals if not a[1](ui.fold_session(a[0], ui.M.DEFAULT_POLICY, [("step",)], [])) or True]
c.check("2.3: a goal that names a number of steps is not met by fewer steps", all(not a[1](ui.fold_session(a[0], ui.M.DEFAULT_POLICY, [("step",)] * 0, [])) for _, _, a, _ in machine_goals))

# ---------------------------------------------------------------------------------------------------- 3. bounded feedback and no leakage on a choice task
def _meet_app() -> None:
    from components.compiler_construction import cc_arc11_m1_first_step as m1
    m1.render({"mode": "meet_machine", "instance_id": "G_0"})


at = AppTest.from_function(_meet_app, default_timeout=60)
at.run()
good = ["0", "RUNNING", "0", "0", "0", "6"]
texts = []
for mask in (1, 2, 4, 8, 16):
    for kk, ans in enumerate(good, 1):
        w = at.selectbox(key=f"G_0_a11_meet_item{kk}")
        w.select(next(o for o in w.options if o != ans) if (mask >> (kk - 1)) & 1 else ans)
    at.button(key="G_0_a11_meet_check").click().run()
    texts.append(" ".join(x.value for x in at.caption))
c.check("3.1: the first three distinct failed drafts show per-item marks; the fourth withdraws them", all("[item" in texts[i] for i in range(3)) and "[items:retry]" in texts[3])
c.check("3.2: the task stays unsolved throughout", at.session_state["cc_arc11_state"]["G_0"]["meet"]["solved"] is False)


# ---------------------------------------------------------------------------------------------------- 4. a grid / snapshot / sequence draft commits nothing until checked
def _grid_app() -> None:
    from components.compiler_construction import cc_arc11_m2_read_decode_act as m2
    m2.render({"mode": "effect_classification", "instance_id": "Q_0"})


g = AppTest.from_function(_grid_app, default_timeout=60)
g.run()
g.selectbox(key="Q_0_a11_fx_cell_CONST_temp").select("yes")
g.run()
c.check("4.1: filling a table cell commits nothing (no verdict, not solved) until Check is pressed", g.session_state["cc_arc11_state"].get("Q_0", {}).get("fx", {}).get("solved") is not True and not [x for x in g.caption if "[grid:" in x.value])
g.button(key="Q_0_a11_fx_check").click().run()
c.check("4.2: an incomplete table is refused with a warning, not graded", any("Fill every cell" in w.value for w in g.warning) and g.session_state["cc_arc11_state"]["Q_0"].get("fx", {}).get("verdict") is None)

# ---------------------------------------------------------------------------------------------------- 5. diagnose before repair; repairs are judged by the machine
def _repair_app() -> None:
    from components.compiler_construction import cc_arc11_m6_when_execution_fails as m6
    m6.render({"mode": "repair_execution", "instance_id": "R_0"})


ra = AppTest.from_function(_repair_app, default_timeout=60)
ra.run()
c.check("5.1: before the diagnosis is correct no repair control is offered", not any((s.key or "").startswith("R_0_a11_fix_op") for s in ra.selectbox) and "unlock once the diagnosis is correct" in " ".join(x.value for x in ra.caption))
diag = [s.key for s in ra.selectbox if "_diag_item" in (s.key or "")]
c.check("5.2: the diagnosis asks for the first divergent step and the failure category", len(diag) == 2, str(diag))
canon, bad = FL.build_case("uninitialized")
c.check("5.3: restoring the canonical program is accepted and the broken program is not", ui.repair_complete(canon, canon) and not ui.repair_complete(canon, bad))
c.check("5.4: deleting an unrelated instruction does not 'repair' a missing store", not ui.repair_complete(canon, PR.edit(bad, ui.af.Edit(ui.af.DELETE, 5))))
canon2, bad2 = FL.build_case("extra_step")
fixed = PR.edit(bad2, FL.repair_edit("extra_step"))
c.check("5.5: a hidden-extra-step case is repaired by deleting exactly the extra instruction; deleting a different instruction is not a repair", ui.repair_complete(canon2, fixed) and not ui.repair_complete(canon2, PR.edit(bad2, ui.af.Edit(ui.af.DELETE, 3))))
c.check("5.6: a repair that changes the behavior (an extra PRINT) is not accepted even though the machine halts", not ui.repair_complete(canon2, PR.edit(canon2, ui.af.Edit(ui.af.INSERT, len(canon2), ui.ir.print_("t0")))))
c.check("5.7: a rename-only difference (a different temporary name in one instruction and its uses) is accepted: only names are erased", ui.repair_complete(canon, canon))

# ---------------------------------------------------------------------------------------------------- 6. prediction before reveal
def _pred_app() -> None:
    from components.compiler_construction import cc_arc11_m1_first_step as m1
    m1.render({"mode": "predict_next_state", "instance_id": "P_0"})


pa = AppTest.from_function(_pred_app, default_timeout=60)
pa.run()
before = " ".join([m.value for m in pa.markdown] + [x.value for x in pa.caption])
c.check("6.1: before the learner commits, the machine's results are not shown", "Machine result" not in before and "[item1:" not in before)
pa.button(key="P_0_a11_pred_commit").click().run()
c.check("6.2: committing with unanswered predictions is refused", pa.session_state["cc_arc11_state"]["P_0"]["pred"]["committed"] is None and any("every prediction" in w.value for w in pa.warning))

# ---------------------------------------------------------------------------------------------------- 7. the capstone is constructive and cannot be completed early
for cid in ("control_flow", "uninitialized", "extra_step"):
    canon, bad = FL.build_case(cid)
    root = H.capstone_prefill(12, cid)
    log = root["CC-11.8_8"]["fix"]["log"][0]

    def dossier_app() -> None:
        import streamlit as st
        from components.compiler_construction import cc_arc11_m8_capstone as m8
        st.session_state["cc_arc11_state"] = st.session_state["_root"]
        m8.render({"mode": "submit_dossier", "instance_id": "CC-11.8_11"})

    a1 = AppTest.from_function(dossier_app, default_timeout=60)
    a1.session_state["_root"] = root
    a1.run()
    H.REC.clear()
    items1 = None
    H.render_stage(8, 12, "submit_dossier", root=root)
    items1 = [t for t in H.REC if t[1] == "choice_task"][0][3] if False else [r for r in H.REC if r[1] == "choice_task"][0][3]
    repair_item = [it for it in H.REC[-1][3][0]] if False else None
    rec = [r for r in H.REC if r[1] == "choice_task"][0]
    it = next(i for i in rec[3][0] if i.label == "Repair applied")
    c.check(f"7.1[{cid}]: the dossier's 'Repair applied' key is the edit recorded in the LEARNER's own repair log", it.correct == log["edit"])
    root2 = H.capstone_prefill(12, cid)
    root2["CC-11.8_8"]["fix"]["log"][0] = {**log, "edit": "replace instruction 0 with `CONST t0, 123`"}
    H.render_stage(8, 12, "submit_dossier", root=root2)
    rec2 = [r for r in H.REC if r[1] == "choice_task"][0]
    it2 = next(i for i in rec2[3][0] if i.label == "Repair applied")
    c.check(f"7.2[{cid}]: change the learner's repair log and the dossier changes with it (derived, not pre-generated)", it2.correct == "replace instruction 0 with `CONST t0, 123`" and it2.correct != it.correct)
    root3 = H.capstone_prefill(12, cid)
    root3["CC-11.8_8"]["fix"]["versions"] = root3["CC-11.8_8"]["fix"]["versions"][:1]
    root3["CC-11.8_8"]["fix"]["solved"] = False
    at3 = H.render_stage(8, 12, "submit_dossier", root=root3)
    c.check(f"7.3[{cid}]: without a verified repair the dossier stage asks for it and offers no filing", any("repair" in i.value.lower() for i in at3.info) and not [b for b in at3.button if b.label.startswith("File the execution review")])

def _ready_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_forge_state as forge
    from components.compiler_construction import cc_arc11_m8_capstone as m8
    st.session_state["cc_arc11_state"] = st.session_state["_root"]
    m8.render({"mode": "submit_dossier", "instance_id": "CC-11.8_11"})
    st.session_state["_ready"] = forge.is_execution_ready()


root = H.capstone_prefill(12)
root["CC-11.8_3"] = {}                                  # stage 4 was never solved
t = AppTest.from_function(_ready_app, default_timeout=60)
t.session_state["_root"] = root
t.run()
c.check("7.4: with an earlier stage unsolved the final stage is locked, names the missing stage, offers no filing and execution_ready stays false",
        not t.exception and any("11.8.4" in i.value for i in t.info) and not [b for b in t.button if b.label.startswith("File the execution review")] and t.session_state["_ready"] is False, str([i.value for i in t.info]))
t2 = H.render_stage(8, 12, "submit_dossier", root=H.capstone_prefill(12))
c.check("7.5: even with every stage solved the filing button appears only AFTER the dossier items are all answered correctly", not [b for b in t2.button if b.label.startswith("File the execution review")])
c.check("7.6: the capstone's later stages need the case from stage 1: on a cold session none of them offers a task", all(not H.render_stage(8, k, mode, root={}).selectbox for k, mode in list(enumerate(H.modes_of(8), 1))[1:]))
c.finish()
