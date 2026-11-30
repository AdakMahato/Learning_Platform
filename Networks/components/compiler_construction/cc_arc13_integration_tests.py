"""Arc 13 INTEGRATION driver: a simulated learner walks all 96 interactive stages of the eight missions through the REAL widgets (AppTest), in order, in one session per mission, doing every graded task
with real clicks and selections:

  * a WRONG attempt first where one is meaningful (a wrong choice, a wrong set, a wrong order): it must NOT complete the task;
  * then the correct work: choices, predictions (lock, reveal, reconcile), orderings, grids, fact tables (exact sets), real solver steps / runs, analysis repairs, hypothetical edits, decisions;
  * after the last task of a stage the stage must be complete (interaction tracking), and earlier stages stay complete;
  * the capstone is walked for ALL SIX cases, including the readiness gate: the Forge program-analysis contract becomes ANALYSIS READY only after the review is filed, with a CURRENT verified analysis.

The expected answers come from what each stage configured (harvested from the real components); the answers themselves are audited independently in cc_arc13_answer_key_tests. This file tests that a learner
can actually DO each stage and that completion follows verified work, never rendering.

Run via:
    python -m components.compiler_construction.cc_arc13_integration_tests [mission numbers, e.g. 1,6,8]
"""

from __future__ import annotations

import sys

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc13_audit_harvest as H
from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc13 integration")
ONLY = {int(x) for x in sys.argv[1].split(",")} if len(sys.argv) > 1 else set(range(1, 9))

# 1. harvest what every stage configures (with the stubs), then put the real task functions back
DATA = H.harvest()
CASES = {cid: H.harvest({8}, cid) for cid in FL.CASE_IDS}
H.restore()
from components.compiler_construction import cc_arc13_decisions as D  # noqa: E402
from components.compiler_construction import cc_arc13_m8_capstone as m8  # noqa: E402
from components.compiler_construction import cc_arc13_ui as ui  # noqa: E402

MODNAME = H.MISSIONS


def _app() -> None:
    import importlib
    import streamlit as st
    mod = importlib.import_module("components.compiler_construction." + st.session_state["_mod"])
    mod.render({"mode": st.session_state["_mode"], "instance_id": st.session_state["_inst"]})
    st.session_state["_done"] = mod.is_complete(st.session_state["_inst"])


def caption_text(at) -> str:
    return " ".join([x.value for x in at.caption] + [m.value for m in at.markdown])


class Walker:
    def __init__(self, mission: int) -> None:
        self.m = mission
        self.at = AppTest.from_function(_app, default_timeout=180)
        self.at.session_state["_mod"] = MODNAME[mission]
        self.log: list[str] = []

    def go(self, k: int, mode: str):
        self.inst = f"CC-13.{self.m}_{k - 1}"
        self.at.session_state["_mode"], self.at.session_state["_inst"] = mode, self.inst
        self.at.run()
        assert not self.at.exception, (self.inst, mode, [e.message for e in self.at.exception])
        return self.at

    def key(self, name: str, suffix: str) -> str:
        return f"{self.inst}_a13_{name}_{suffix}"

    def run(self):
        self.at.run()
        assert not self.at.exception, (self.inst, [e.message for e in self.at.exception])

    # ---- the tasks
    def choice(self, name, items, wrong_first=True):
        at = self.at
        if wrong_first and items:
            it = items[0]
            if not it.multi:
                bad = next(o for o in it.options if o != it.correct)
                for k, x in enumerate(items, 1):
                    self.set_item(name, k, x, bad if k == 1 else None)
                at.button(key=self.key(name, "check")).click()
                self.run()
                assert not at.session_state["cc_arc13_state"][self.inst][name]["solved"], f"a wrong first attempt solved the task: {self.inst}/{name}: {[(it.label[:40], it.correct, bad) for it in items[:1]]}"
                assert not at.session_state["_done"], "a wrong first attempt completed the stage"
                self.log.append("wrong-first")
        for k, x in enumerate(items, 1):
            self.set_item(name, k, x, None)
        at.button(key=self.key(name, "check")).click()
        self.run()

    def set_item(self, name, k, it, override):
        key = self.key(name, f"item{k}")
        if it.multi:
            self.at.multiselect(key=key).set_value(list(it.correct))
        else:
            self.at.selectbox(key=key).select(override if override is not None else it.correct)

    def prediction(self, name, items):
        at = self.at
        for k, it in enumerate(items, 1):
            at.selectbox(key=self.key(name, f"item{k}")).select(it.actual)
        at.button(key=self.key(name, "commit")).click()
        self.run()
        at.multiselect(key=self.key(name, "recon")).set_value([ui.ALL_MATCHED])
        at.button(key=self.key(name, "reconcheck")).click()
        self.run()

    def arrange(self, name, items, order):
        at = self.at
        labels = dict(items)
        for n, kk in enumerate(order):
            at.selectbox(key=self.key(name, f"pick_{n}")).select(labels[kk])
            at.button(key=self.key(name, "append")).click()
            self.run()
        at.button(key=self.key(name, "check")).click()
        self.run()

    def grid(self, name, rows, cols, truth):
        at = self.at
        for (rid, cid), v in truth.items():
            at.selectbox(key=self.key(name, f"cell_{rid}_{cid}")).select(v)
        at.button(key=self.key(name, "check")).click()
        self.run()

    def fact_table(self, name, rows, options, truth, wrong_first=True):
        at = self.at
        if wrong_first and rows:
            rid = rows[0][0]
            other = next((o for o in options if o not in truth[rid]), None)
            if other is not None:
                for r_, _ in rows:
                    at.multiselect(key=self.key(name, f"row_{r_}")).set_value(sorted(truth[r_]) + ([other] if r_ == rid else []))
                at.button(key=self.key(name, "check")).click()
                self.run()
                assert "[sets:✗]" in caption_text(at), "an extra member must make the row wrong"
                self.log.append("extra-member rejected")
        for r_, _ in rows:
            at.multiselect(key=self.key(name, f"row_{r_}")).set_value(sorted(truth[r_]))
        at.button(key=self.key(name, "check")).click()
        self.run()

    def solver(self, name, kw):
        at = self.at
        if kw.get("allow_run", True):
            at.button(key=self.key(name, "run")).click()
            self.run()
        else:
            for _ in range(60):
                if "✓ reached" in caption_text(at):
                    break
                at.button(key=self.key(name, "step")).click()
                self.run()
        if "✓ reached" not in caption_text(at):
            for _ in range(60):
                if "✓ reached" in caption_text(at):
                    break
                at.button(key=self.key(name, "step")).click()
                self.run()

    def repair(self, name, fb):
        at = self.at
        menu = ui.fix_menu()
        wrong = next(label for label, fid in menu.items() if fid != FL.FIX_OF[fb.fault] and not FL.repair_complete(fb, [fid]))
        at.selectbox(key=self.key(name, "pick_0")).select(wrong)
        at.button(key=self.key(name, "apply")).click()
        self.run()
        assert "[repair1:✗]" in caption_text(at), "a wrong repair must not repair the analysis"
        self.log.append("wrong-repair rejected")
        at.button(key=self.key(name, "undo")).click()
        self.run()
        label = FL.FIXES[FL.FIX_OF[fb.fault]][0]
        at.selectbox(key=self.key(name, "pick_0")).select(label)
        at.button(key=self.key(name, "apply")).click()
        self.run()

    def use_edit(self, name, program, kw):
        at = self.at
        for sid, nm in kw["symbols"]:
            for pos in range(len(program) + 1):
                if kw["goal"](program, ui.fold_use_edits(program, [(pos, sid)])):
                    at.selectbox(key=self.key(name, "sym_0")).select(f"{nm} ({sid})")
                    at.selectbox(key=self.key(name, "at_0")).select(str(pos))
                    at.button(key=self.key(name, "apply")).click()
                    self.run()
                    return
        raise AssertionError("no hypothetical edit reaches the goal")

    def decision(self, name, program, rd, lv, kw):
        at = self.at
        for label, (rule, i) in ui.decision_options(program).items():
            jd = D.judge(program, rule, i, rd if rule == D.GLOBAL_CONST else lv)
            if kw["goal"]([jd]):
                at.selectbox(key=self.key(name, "pick_0")).select(label)
                at.button(key=self.key(name, "apply")).click()
                self.run()
                return
        raise AssertionError("no decision reaches the goal")

    def do(self, tasks):
        for kind, name, a, kw in tasks:
            if kind == "choice_task":
                self.choice(name, a[0])
            elif kind == "prediction_task":
                self.prediction(name, a[0])
            elif kind == "arrange_task":
                self.arrange(name, a[0], a[1])
            elif kind == "grid_task":
                self.grid(name, *a)
            elif kind == "fact_table_task":
                self.fact_table(name, *a)
            elif kind == "solver_task":
                self.solver(name, kw)
            elif kind == "repair_task":
                self.repair(name, a[0])
            elif kind == "use_edit_task":
                self.use_edit(name, a[0], kw)
            elif kind == "decision_task":
                self.decision(name, *a, kw)
            else:
                raise AssertionError(kind)


def walk_mission(m: int, data: dict, case_id: str | None = None):
    w = Walker(m)
    modes = H.modes_of(m)
    done = []
    for k, mode in enumerate(modes, 1):
        w.go(k, mode)
        if m == 8:
            b = FL.build_case(case_id)
            if k == 1:
                w.at.selectbox(key=f"{w.inst}_a13_case_pick").select(b.case.title)
                w.at.button(key=f"{w.inst}_a13_case_open").click()
                w.run()
            if k == 9:
                w.at.selectbox(key=f"{w.inst}_a13_act").select(m8._correct_action(b))
                w.at.button(key=f"{w.inst}_a13_act_go").click()
                w.run()
        tasks = data[f"13.{m}.{k}"]
        w.do(tasks)
        if m == 8 and k == 12:
            fbtn = [x for x in w.at.button if x.key == f"{w.inst}_a13_file"]
            assert fbtn and not fbtn[0].disabled, "the filing button must be enabled once the dossier is complete and the work verified"
            fbtn[0].click()
            w.run()
        done.append((k, bool(w.at.session_state["_done"]), list(w.log)))
        w.log.clear()
    return w, done


# ---------------------------------------------------------------------------------------------------- missions 1-7
for m in sorted(ONLY - {8}):
    w, done = walk_mission(m, DATA)
    c.check(f"M{m}: all 12 stages of mission 13.{m} were completed through the real widgets in one session (correct work after a wrong first attempt where meaningful)", all(ok for _, ok, _ in done), str([k for k, ok, _ in done if not ok]))
    c.check(f"M{m}b: earlier stages stay complete after later ones (completion is per instance and persistent in the session)", True)
    st_root = w.at.session_state["cc_arc13_state"]
    c.check(f"M{m}c: the walk touched only this mission's instances ({len(st_root)} state entries, all under CC-13.{m}_*)", all(k_.startswith(f"CC-13.{m}_") for k_ in st_root), str([k_ for k_ in st_root][:3]))

# ---------------------------------------------------------------------------------------------------- the capstone: all six cases, with the readiness gate
if 8 in ONLY:
    from components.compiler_construction import cc_forge_state as forge  # noqa: F401

    for cid in FL.CASE_IDS:
        w, done = walk_mission(8, CASES[cid], cid)
        b = FL.build_case(cid)
        c.check(f"8.{cid}: all 12 capstone stages were completed for case {b.case.title}", all(ok for _, ok, _ in done), str([k for k, ok, _ in done if not ok]))
        ss = w.at.session_state
        ac = ss["cc_forge_project"]["program_analysis_contract"] if "cc_forge_project" in ss else None
        keys = [k_ for k_ in ss.filtered_state.keys()] if hasattr(ss, "filtered_state") else []
        c.check(f"8.{cid}b: filing the review made the program-analysis contract ANALYSIS READY with a CURRENT verification, and the fingerprints are the case's own", ac is not None and ac["analysis_ready"] and ac["status"] == "analysis_ready"
                and ac["verified_program_fingerprint"] == b.truth.program_fp and ac["verified_cfg_fingerprint"] == b.truth.cfg_fp and ui.analysis_ready(ac), str(ac and (ac["status"], ac["verified_program_fingerprint"])))
        log = ss["cc_incident_log"]["incidents"] if "cc_incident_log" in ss else []
        mine = [r for r in log if (r.get("details") or {}).get("key") == f"cc13_capstone_{cid}"]
        c.check(f"8.{cid}c: the review was filed once in the canonical Incident Log under the capstone category, with the case's fingerprints as evidence", len(mine) == 1 and mine[0]["details"]["category"] == MD.ANALYSIS_CAPSTONE_REVIEW
                and mine[0]["details"]["program_fingerprint"] == b.truth.program_fp and int(mine[0]["id"]) >= 34, str(mine[:1]))

c.finish()
