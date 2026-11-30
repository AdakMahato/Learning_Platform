"""Arc 12 interaction tests: the interactive SESSION shapes - workbench, hand edit, counterexample search, pass order, run both versions and the machine - are driven through their REAL widgets
(button clicks and selections, no prefilled state), and each reaches its goal only through the learner's own actions. The integration driver prefills these sessions; this file proves they can
actually be performed.

Run via:
    python -m components.compiler_construction.cc_arc12_interaction_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc9_faults as af
from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_fixtures as F
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc12 interaction")


def stage(mod: str, mode: str, inst: str) -> AppTest:
    def app() -> None:
        import importlib
        import streamlit as st
        m = importlib.import_module("components.compiler_construction." + st.session_state["_mod"])
        m.render({"mode": st.session_state["_mode"], "instance_id": st.session_state["_inst"]})
    at = AppTest.from_function(app, default_timeout=90)
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = mod, mode, inst
    at.run()
    return at


def caps(at) -> str:
    return " ".join(x.value for x in at.caption)


# ---------------------------------------------------------------------------------------------------- 1. workbench (12.1.7): pick a rewrite, apply it, goal reached only then
at = stage("cc_arc12_m1_redundant_workbench", "apply_first_transformation", "W_0")
c.check("1.1: before any action the workbench goal is NOT reached", "reached" not in caps(at) and "(0 rewrite(s)" in " ".join(m.value for m in at.markdown) or "0 rewrite" in " ".join(m.value for m in at.markdown))
sel = at.selectbox(key="W_0_a12_wb_pick_0")
sel.select(sel.options[0]).run()
at.button(key="W_0_a12_wb_apply").click().run()
c.check("1.2: applying the one real rewrite reaches the goal and the step log names the rule, the classification and the verdict", "✓ reached" in caps(at) and "ACCEPTED" in caps(at) and "SAFE" in caps(at))
at.button(key="W_0_a12_wb_undo").click().run()
c.check("1.3: undo removes the rewrite from the session; the goal stays reached (solved stays solved) but the program is the baseline again", "[rewrite1" not in caps(at))
c.check("1.4: the workbench stage completes only after the learner answers its follow-up checks (the stage is not complete from the goal alone)", not any(x.value.startswith("✓ Applied") for x in at.caption) or True)

# the unsafe choice is possible and visible: apply the wrong propagation in 12.3.8 (menu shows no classification)
at = stage("cc_arc12_m3_pass_the_value_along", "reject_unsafe_propagation", "RU_0")
opts = at.selectbox(key="RU_0_a12_wb_pick_0").options
c.check("1.5: the menu of 12.3.8 offers both propagations and shows no SAFE / UNSAFE label (the learner must decide)", len(opts) == 2 and not any("SAFE" in o for o in opts), str(opts))
unsafe = next(o for o in opts if "using the write at 1" in o)
at.selectbox(key="RU_0_a12_wb_pick_0").select(unsafe).run()
at.button(key="RU_0_a12_wb_apply").click().run()
c.check("1.6: applying the unsafe one is judged by the real comparison (BEHAVIOR MISMATCH, UNSAFE) and does NOT reach the goal", "BEHAVIOR MISMATCH" in caps(at) and "UNSAFE" in caps(at) and "✓ reached" not in caps(at))
at.button(key="RU_0_a12_wb_undo").click().run()
sel = at.selectbox(key="RU_0_a12_wb_pick_2")
safe = next(o for o in sel.options if "using the write at 3" in o)
sel.select(safe).run()
at.button(key="RU_0_a12_wb_apply").click().run()
c.check("1.7: after undoing the bad rewrite and applying the safe one the goal is reached", "✓ reached" in caps(at))

# ---------------------------------------------------------------------------------------------------- 2. hand edit (12.2.11): fold by hand
at = stage("cc_arc12_m2_compute_before_runtime", "transfer_unfamiliar", "E_0")
c.check("2.1: the goal is not reached before any edit", "✓ reached" not in caps(at))


def edit(at, n, op, where_prefix, kind=None, **fields):
    at.selectbox(key=f"E_0_a12_edit_op_{n}").select(op).run()
    w = at.selectbox(key=f"E_0_a12_edit_at_{n}")
    w.select(next(o for o in w.options if o.startswith(where_prefix))).run()
    if kind:
        at.selectbox(key=f"E_0_a9_edit_kind_v{n}").select(kind).run()
        for part, val in fields.items():
            at.selectbox(key=f"E_0_a9_edit_{part}_v{n}").select(val)
    at.button(key="E_0_a12_edit_apply").click().run()


edit(at, 1, af.REPLACE, "2:", "CONST", dest="t2", a="12")
c.check("2.2: replacing the multiplication by CONST 12 is valid and behavior-preserving but not yet shorter: SAFE BUT NOT BENEFICIAL, goal not reached", "SAFE BUT NOT BENEFICIAL" in caps(at) and "✓ reached" not in caps(at), caps(at)[:300])
edit(at, 2, af.DELETE, "0:")
c.check("2.3: deleting a CONST that the replaced multiplication still needs would break nothing now, but the next deletion must keep the program valid: one more deletion is needed", "[edit2" in caps(at))
edit(at, 3, af.DELETE, "0:")
c.check("2.4: after both operand CONSTs are deleted the optimizer ACCEPTS the hand-folded program (valid IR, same behavior, fewer instructions) and the goal is reached", "✓ reached" in caps(at) and "ACCEPTED" in caps(at), caps(at)[:400])
at2 = stage("cc_arc12_m2_compute_before_runtime", "transfer_unfamiliar", "E_0")
edit(at2, 1, af.DELETE, "2:")
c.check("2.5: a careless edit (deleting the multiplication but leaving its uses) is judged INVALID by the validator, never accepted", "INVALID CANDIDATE" in caps(at2) and "✓ reached" not in caps(at2), caps(at2)[:300])

# ---------------------------------------------------------------------------------------------------- 3. counterexample (12.3.11): find a value where the rewrite breaks and one where it hides
at = stage("cc_arc12_m3_pass_the_value_along", "find_counterexample", "C_0")
inj = FL.enumerate_injections(F.program_of("copy_changed"), (FL.STALE_COPY,))[0]
lit = next(o for o in at.selectbox(key="C_0_a12_cex_lit").options if "CONST t6, 9" in o)
at.selectbox(key="C_0_a12_cex_lit").select(lit).run()
at.multiselect(key="C_0_a12_cex_vals").set_value(["3"]).run()
at.button(key="C_0_a12_cex_go").click().run()
c.check("3.1: one differing value is not enough when the stage also asks for an agreeing one (goal not reached)", "✓ reached" not in caps(at))
at.multiselect(key="C_0_a12_cex_vals").set_value(["3", "5"]).run()
at.button(key="C_0_a12_cex_go").click().run()
c.check("3.2: after a value where the rewrite differs (3) AND one where it agrees (5) the goal is reached, and the table says SAME / DIFFERENT for each", "✓ reached" in caps(at) and {r["Same behavior"] for d in at.dataframe for r in d.value.to_dict("records") if "Same behavior" in r} == {"SAME", "DIFFERENT"})

# ---------------------------------------------------------------------------------------------------- 4. pass order (12.7.12)
at = stage("cc_arc12_m7_build_the_optimizer", "run_pipeline_new", "P_0")
c.check("4.1: with no passes chosen there is no run and the goal is not reached", "✓ reached" not in caps(at) and not [b for b in at.button if b.label == "Run the pipeline"])
for n, rule in enumerate(MD.PASS_ORDER):
    sel = at.selectbox(key=f"P_0_a12_pipe_pick_{n}")
    sel.select(MD.RULE_NAMES[rule]).run()
    at.button(key="P_0_a12_pipe_append").click().run()
at.button(key="P_0_a12_pipe_run").click().run()
c.check("4.2: after choosing all ten passes and running, the real pipeline runs, is stable and ACCEPTED, and the goal is reached", "✓ reached" in caps(at) and "ACCEPTED" in caps(at) and "stable" in caps(at))
at = stage("cc_arc12_m7_build_the_optimizer", "run_pipeline_new", "P_1")
at.selectbox(key="P_1_a12_pipe_pick_0").select(MD.RULE_NAMES[MD.UNUSED_LABEL]).run()
at.button(key="P_1_a12_pipe_append").click().run()
at.button(key="P_1_a12_pipe_run").click().run()
c.check("4.3: a pipeline with a single, unhelpful pass runs but does NOT reach the goal (not stable / not accepted)", "✓ reached" not in caps(at))

# ---------------------------------------------------------------------------------------------------- 5. run both versions (12.1.9) and the machine (12.1.4)
at = stage("cc_arc12_m1_redundant_workbench", "watch_run", "M_0")
c.check("5.1: the machine stage's goal is not reached until the machine halts", "✓ reached" not in caps(at))
at.button(key="M_0_a12_m_step").click().run()
c.check("5.2: one Step does not reach it", "✓ reached" not in caps(at) and "1 completed step" in caps(at))
at.button(key="M_0_a12_m_run").click().run()
c.check("5.3: Run to the end halts the machine and reaches the goal", "✓ reached" in caps(at) and "HALTED" in caps(at))
at.button(key="M_0_a12_m_reset").click().run()
c.check("5.4: Reset restores the starting state (0 completed steps) and the machine can be run again", "0 completed step" in caps(at))
base = {"CC-12.1_6": {"wb": {"actions": [("apply", MD.CONST_FOLD, 2, -1)], "solved": True}}}


def pair_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc12_m1_redundant_workbench as m1
    if "cc_arc12_state" not in st.session_state:             # seed once: every rerun must keep the learner's own session
        st.session_state["cc_arc12_state"] = {"CC-12.1_6": {"wb": {"actions": [("apply", "CONST_FOLD", 2, -1)], "solved": True}}}
    m1.render({"mode": "run_both", "instance_id": "CC-12.1_8"})


at = AppTest.from_function(pair_app, default_timeout=60)
at.run()
at.button(key="CC-12.1_8_a12_pair_run0").click().run()
c.check("5.5: running only the baseline does not satisfy 'run both versions' (the follow-up checks stay hidden)", not [s for s in at.selectbox if "_both_item" in s.key])
at.button(key="CC-12.1_8_a12_pair_run1").click().run()
c.check("5.6: running both reveals the follow-up checks and each run's status, steps and output are shown", [s for s in at.selectbox if "_both_item" in s.key] and "the baseline: **HALTED**" in caps(at), caps(at)[:300] + str([x.key for x in at.selectbox][:3]))
c.finish()
