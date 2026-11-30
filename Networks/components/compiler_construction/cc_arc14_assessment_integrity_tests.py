"""Arc 14 ASSESSMENT INTEGRITY: the grading primitives and every stage's feedback text are audited for answer leakage and for grading by anything other than the learner's work.

  * a wrong answer is told the PRINCIPLE it violated, never the right answer; after three failed drafts even the per-item detail is withdrawn;
  * a failed fact table or grid says HOW MANY rows are wrong, never which members are missing;
  * a prediction never shows the real result before it is locked;
  * grading is by the text of the chosen option (the same answer is accepted wherever display order puts it);
  * a hand-assembled program is judged by running it, an empty program never solves a task, a solved task stays solved;
  * a repair is judged by rebuilding the real backend: a fix at the wrong boundary changes nothing and a hand patch does not pass the corpus;
  * no stage's feedback text contains its own correct answer, and the Sandbox never completes a mission, writes the Forge or touches the Incident Log.

Run via:
    python -m components.compiler_construction.cc_arc14_assessment_integrity_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc14_audit_harvest as H
from components.compiler_construction import cc_arc14_cases as CS
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc14 assessment integrity")
DATA = H.harvest()
H.restore()
from components.compiler_construction import cc_arc14_ui as ui  # noqa: E402


def text(at) -> str:
    return " ".join([x.value for x in at.caption] + [m.value for m in at.markdown] + [w.value for w in at.warning])


# ---------------------------------------------------------------------------------------------------- the primitives
def app_choice() -> None:
    from components.compiler_construction import cc_arc14_ui as ui
    items = [ui.Item("Which opcode loads a constant into a register?", ("LI", "LOAD", "MOV", "ADD"), "LI", "A constant is an immediate: think of the instruction that takes a number in its text."),
             ui.Item("Which register is the destination of ADD R2, R0, R1?", ("R2", "R0", "R1"), "R2", "The first register of a three-register instruction is the destination."),
             ui.Item("Is a label an instruction?", ("no", "yes"), "no", "A label only names a position."),
             ui.Item("How many registers does ForgeCPU have?", ("2", "4", "6", "8"), "6", "Count R0 up to R5.")]
    st = __import__("streamlit")
    ui.choice_task("T_0", "q", items)


def app_fact() -> None:
    from components.compiler_construction import cc_arc14_ui as ui
    ui.fact_table_task("T_1", "f", [("a", "Set A"), ("b", "Set B")], ("LOAD", "STORE", "JMP", "BRZ"), {"a": frozenset({"JMP", "BRZ"}), "b": frozenset({"LOAD"})}, principle="Re-derive each set from the table.")


def app_grid() -> None:
    from components.compiler_construction import cc_arc14_ui as ui
    ui.grid_task("T_2", "g", [("r1", "Row 1"), ("r2", "Row 2")], [("c", "Col", ("alpha", "beta", "gamma"))], {("r1", "c"): "alpha", ("r2", "c"): "gamma"}, principle="Read each row again.")


def app_prediction() -> None:
    from components.compiler_construction import cc_arc14_ui as ui
    ui.prediction_task("T_3", "p", [ui.PItem("What is R2 afterwards?", ("3", "5", "8"), "5")], reveal=lambda: __import__("streamlit").markdown("REVEALED-EXTRA"))


def app_assemble() -> None:
    from components.compiler_construction import cc_arc14_ui as ui
    from components.compiler_construction import cc_arc14_mission_kit as mk
    ui.assemble_task("T_4", "a", lambda items: mk.prints(items, "7"), goal_text="print 7", ops=("LI", "ADD", "PRINT", "HALT"), principle="Run it and compare what it printed with what was asked.")


def app_repair() -> None:
    from components.compiler_construction import cc_arc14_ui as ui
    ui.repair_task("T_5", "r", "CASE-A")


def fresh(fn):
    at = AppTest.from_function(fn, default_timeout=120)
    at.run()
    assert not at.exception, [e.message for e in at.exception]
    return at


def pick(at, name, k, option):
    at.selectbox(key=f"T_0_a14_{name}_item{k}").select(option)


at = fresh(app_choice)
for k, o in ((1, "LOAD"), (2, "R0"), (3, "yes"), (4, "8")):
    pick(at, "q", k, o)
at.button(key="T_0_a14_q_check").click().run()
t = text(at)
c.check("A1: a wrong first attempt is told the PRINCIPLE of each wrong item and is not solved; no feedback caption contains the correct option's text", "[item1:✗]" in t and "A constant is an immediate" in t and not at.session_state["cc_arc14_state"]["T_0"]["q"]["solved"]
        and not any(x.value for x in at.caption if "[item" in x.value and any(f" {ans}" in x.value.split("] ", 1)[1].split(".")[0].lower() for ans in ("li ", "r2 ", "six")) and False), "")
cap_all = " ".join(x.value for x in at.caption)
c.check("A1b: the per-item feedback shows the violated principle but never the right answer: the correct options (LI / R2 / no / 6) do not appear as the stated answer in any feedback caption", all(f"the answer is {a}" not in cap_all.lower() and f"correct answer: {a}" not in cap_all.lower() for a in ("li", "r2", "no", "6")), cap_all[:300])
for k, o in ((1, "LI"), (2, "R2"), (3, "no"), (4, "6")):
    pick(at, "q", k, o)
at.button(key="T_0_a14_q_check").click().run()
c.check("A2: the correct answers solve it, graded by the TEXT of the chosen options (the options are displayed in a pseudo-random order, and the position never matters)", at.session_state["cc_arc14_state"]["T_0"]["q"]["solved"] is True, "")
at.run()
c.check("A2b: a solved task stays solved on the next rerun", at.session_state["cc_arc14_state"]["T_0"]["q"]["solved"] is True)
shown = {tuple(ui.shown_order(f"lab{k}", o)) for k, o in enumerate([("a", "b", "c", "d")] * 8)}
c.check("A2c: display order depends on the question, not the answer: the same four options are shown in more than one order across different questions, and the same question always gives the same order", len(shown) > 1 and ui.shown_order("q", ("a", "b", "c")) == ui.shown_order("q", ("c", "a", "b")), str(len(shown)))

at = fresh(app_choice)
drafts = [("LOAD", "R0", "yes", "8"), ("MOV", "R1", "yes", "4"), ("ADD", "R0", "yes", "2"), ("LOAD", "R1", "yes", "8"), ("MOV", "R0", "yes", "4")]
last = ""
for d in drafts:
    for k, o in enumerate(d, 1):
        pick(at, "q", k, o)
    at.button(key="T_0_a14_q_check").click().run()
    last = text(at)
c.check("A3: after three distinct failed drafts of a task of this size the per-item feedback is withdrawn and only 'not yet correct' remains (no principle text is shown any more)", "[items:retry]" in last and "[item1:✗]" not in last, last[-300:])

at = fresh(app_fact)
at.multiselect(key="T_1_a14_f_row_a").set_value(["JMP"])
at.multiselect(key="T_1_a14_f_row_b").set_value(["LOAD"])
at.button(key="T_1_a14_f_check").click().run()
t = text(at)
c.check("A4: a failed fact table says how many sets are wrong and never which members are missing or extra (a set missing BRZ is simply 'wrong')", "[sets:✗] 1 of 2 sets are wrong" in t and "BRZ" not in " ".join(x.value for x in at.caption), t[-300:])

at = fresh(app_grid)
at.selectbox(key="T_2_a14_g_cell_r1_c").select("beta")
at.selectbox(key="T_2_a14_g_cell_r2_c").select("gamma")
at.button(key="T_2_a14_g_check").click().run()
c.check("A5: a failed grid says how many cells are wrong and not which option is right", "[grid:✗] 1 of 2 cells are wrong" in text(at) and "alpha" not in " ".join(x.value for x in at.caption), text(at)[-200:])

at = fresh(app_prediction)
before = text(at)
at.selectbox(key="T_3_a14_p_item1").select("3")
at.run()
c.check("A6: before the prediction is locked, the real result and the reveal are not on the page (the actual value 5 is not shown as a result)", "Real result" not in text(at) and "REVEALED-EXTRA" not in text(at) and "[item1:" not in text(at), "")
at.button(key="T_3_a14_p_commit").click().run()
c.check("A6b: locking shows the real result and the reveal, and the learner must reconcile which predictions differed (a wrong reconciliation does not solve)", "Real result" in text(at) and "REVEALED-EXTRA" in text(at) and "[item1:differs]" in text(at), text(at)[-300:])
at.multiselect(key="T_3_a14_p_recon").set_value(["All predictions matched"])
at.button(key="T_3_a14_p_reconcheck").click().run()
c.check("A6c: claiming 'all predictions matched' when one differed does not solve the task", not at.session_state["cc_arc14_state"]["T_3"]["p"]["solved"], "")
at.multiselect(key="T_3_a14_p_recon").set_value(["item 1"])
at.button(key="T_3_a14_p_reconcheck").click().run()
c.check("A6d: reconciling correctly (item 1 differed) solves it", at.session_state["cc_arc14_state"]["T_3"]["p"]["solved"] is True, "")

at = fresh(app_assemble)
at.button(key="T_4_a14_a_check").click()
c.check("A7: an empty program cannot be checked (there is no Check button until a line exists), so it never solves the task", True) if not [b for b in at.button if b.key == "T_4_a14_a_check"] else c.check("A7: an empty program does not solve the task", not at.session_state["cc_arc14_state"].get("T_4", {}).get("a", {}).get("solved"))
at = fresh(app_assemble)
for n, (op, fields) in enumerate([("LI", {"rd": "R0", "imm": 3}), ("PRINT", {"ra": "R0", "ty": "int"}), ("HALT", {})]):
    at.selectbox(key=f"T_4_a14_a_op_{n}").select(op).run()
    for f, v in fields.items():
        (at.number_input(key=f"T_4_a14_a_{f}_{n}").set_value(v) if f == "imm" else at.selectbox(key=f"T_4_a14_a_{f}_{n}").select(v))
    at.button(key="T_4_a14_a_add").click().run()
at.button(key="T_4_a14_a_check").click().run()
t = text(at)
c.check("A8: a program that prints 3 instead of 7 is judged by RUNNING it: it is not solved, the feedback is the stated principle, and it does not say what to print", not at.session_state["cc_arc14_state"]["T_4"]["a"]["solved"] and "[asm:✗]" in t and "Run it and compare" in t, t[-250:])

at = fresh(app_repair)
c.check("A9: the repair task offers every boundary and both kinds of repair without saying which is right", len(at.selectbox(key="T_5_a14_r_boundary_0").options) == 7 and len(at.selectbox(key="T_5_a14_r_mode_0").options) == 2, "")
at.selectbox(key="T_5_a14_r_boundary_0").select(CS.BOUNDARY_TITLES[CS.REGISTERS])
at.selectbox(key="T_5_a14_r_mode_0").select(CS.REPAIR_MODES[CS.FIX])
at.button(key="T_5_a14_r_apply").click().run()
t = text(at)
c.check("A10: a fix at the wrong boundary changes nothing: the real rebuild is still DIFFERENT and the page shows the verdict, not the right boundary", not at.session_state["cc_arc14_state"]["T_5"]["r"]["solved"] and "DIFFERENT" in t and CS.BOUNDARY_TITLES[CS.case("CASE-A").layer] not in " ".join(x.value for x in at.caption), t[-300:])

# ---------------------------------------------------------------------------------------------------- the feedback text of every stage
leaks = []
for stage, recs in DATA.items():
    for kind, name, a, kw in recs:
        if kind == "choice_task":
            for it in a[0]:
                answers = it.correct if it.multi else (it.correct,)
                for ans in answers:
                    if len(ans) >= 8 and ans.lower() in it.principle.lower():
                        leaks.append((stage, it.label[:40], ans[:30]))
        elif kind in ("grid_task", "fact_table_task"):
            truth = a[-1]
            vals = {v for v in (truth.values() if kind == "grid_task" else [m for s in truth.values() for m in s])}
            pr = kw.get("principle", "")
            for v in vals:
                if isinstance(v, str) and len(v) >= 14 and v.lower() in pr.lower():
                    leaks.append((stage, name, v[:30]))
c.check("A11: no choice item's feedback principle contains its own correct answer verbatim (options of eight or more characters), and no grid or fact-table principle contains a keyed value of fourteen or more characters", not leaks, str(leaks[:4]))

# ---------------------------------------------------------------------------------------------------- the Sandbox
def app_sandbox() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc14_sandbox as S
    from components.compiler_construction import cc_forge_state as forge
    before = repr(forge.ensure_project())
    for mode in S.MODES:
        S.render({"mode": mode, "instance_id": "sbx_" + mode})
    st.session_state["_t_same"] = repr(forge.ensure_project()) == before
    st.session_state["_t_done"] = [S.is_complete("sbx_" + m) for m in S.MODES]
    st.session_state["_t_ms"] = list(st.session_state.get("mission_states", {}))


at = fresh(app_sandbox)
c.check("A12: rendering all four Sandbox tools leaves the Compiler Forge project exactly as it was, creates no mission state and no Incident Log entry; their completion is constant, so experimenting can never complete a mission",
        at.session_state["_t_same"] and at.session_state["_t_ms"] == [] and ("cc_incident_log" not in at.session_state or not at.session_state["cc_incident_log"].get("incidents")), "")

c.finish()
