"""Arc 14 INTEGRATION driver: a simulated learner walks all 96 interactive stages of the eight missions through the REAL widgets (AppTest), in order, in one session per mission, doing every graded task with
real clicks and selections:

  * a WRONG attempt first where one is meaningful (a wrong choice, a wrong set, a wrong repair): it must NOT complete the task;
  * then the correct work: choices, predictions (lock, reveal, reconcile), orderings, grids, fact tables (exact sets), real machine runs, hand-assembled programs, repairs;
  * after the last task of a stage the stage must be complete (interaction tracking);
  * the capstone is walked for ALL SIX cases: every stage, the four audits run by clicking, the repair applied and verified, and the incident filed; the mission completes only when all six are filed, and the
    Compiler Forge backend contract records each case RESOLVED.

The expected answers come from what each stage configured (harvested from the real components); the answers themselves are audited independently in cc_arc14_answer_key_tests. This file tests that a learner can
actually DO each stage and that completion follows verified work, never rendering.

Run via:
    python -m components.compiler_construction.cc_arc14_integration_tests [mission numbers, e.g. 1,6,8]
"""

from __future__ import annotations

import sys

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc14_audit_harvest as H
from components.compiler_construction import cc_arc14_cases as CS
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc14 integration")
ONLY = {int(x) for x in sys.argv[1].split(",")} if len(sys.argv) > 1 and sys.argv[1] else set(range(1, 9))
CASES = CS.case_ids()

DATA = H.harvest()
CAP = {cid: H.harvest({8}, cid) for cid in CASES}
H.restore()
from components.compiler_construction import cc_arc14_ui as ui  # noqa: E402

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
        self.at = AppTest.from_function(_app, default_timeout=240)
        self.at.session_state["_mod"] = MODNAME[mission]
        self.log: list[str] = []
        self.gate = True

    def go(self, k: int, mode: str):
        self.inst = f"CC-14.{self.m}_{k - 1}"
        self.at.session_state["_mode"], self.at.session_state["_inst"] = mode, self.inst
        self.at.run()
        assert not self.at.exception, (self.inst, mode, [e.message for e in self.at.exception])
        return self.at

    def key(self, name: str, suffix: str) -> str:
        return f"{self.inst}_a14_{name}_{suffix}"

    def run(self):
        self.at.run()
        assert not self.at.exception, (self.inst, [e.message for e in self.at.exception])

    def solved(self, name: str) -> bool:
        return bool(self.at.session_state["cc_arc14_state"][self.inst][name]["solved"])

    # ---- the tasks
    def choice(self, name, items, wrong_first=True):
        at = self.at
        if wrong_first and items and not items[0].multi:
            it = items[0]
            bad = next(o for o in it.options if o != it.correct)
            for k, x in enumerate(items, 1):
                self.set_item(name, k, x, bad if k == 1 else None)
            at.button(key=self.key(name, "check")).click()
            self.run()
            assert not self.solved(name), f"a wrong first attempt solved the task: {self.inst}/{name}"
            if self.gate:
                assert not at.session_state["_done"], "a wrong first attempt completed the stage"
            self.log.append("wrong-first")
        for k, x in enumerate(items, 1):
            self.set_item(name, k, x, None)
        at.button(key=self.key(name, "check")).click()
        self.run()
        assert self.solved(name), f"the correct answers did not solve {self.inst}/{name}: {caption_text(at)[-300:]}"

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
        assert self.solved(name), f"the reconciled prediction did not solve {self.inst}/{name}"

    def arrange(self, name, items, order):
        at = self.at
        labels = dict(items)
        for n, kk in enumerate(order):
            at.selectbox(key=self.key(name, f"pick_{n}")).select(labels[kk])
            at.button(key=self.key(name, "append")).click()
            self.run()
        at.button(key=self.key(name, "check")).click()
        self.run()
        assert self.solved(name), f"the order did not solve {self.inst}/{name}"

    def grid(self, name, rows, cols, truth):
        at = self.at
        for (rid, cid), v in truth.items():
            at.selectbox(key=self.key(name, f"cell_{rid}_{cid}")).select(v)
        at.button(key=self.key(name, "check")).click()
        self.run()
        assert self.solved(name), f"the table did not solve {self.inst}/{name}"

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
        assert self.solved(name), f"the sets did not solve {self.inst}/{name}"

    def machine(self, name, kw):
        self.at.button(key=self.key(name, "run")).click()
        self.run()
        assert self.solved(name), f"running the machine did not reach the goal of {self.inst}/{name}"

    def assemble(self, name, kw):
        at = self.at
        ref = [i for i in kw["reference"] if isinstance(i, ISA.Instr)]
        for n, ins in enumerate(ref):
            at.selectbox(key=self.key(name, f"op_{n}")).select(ins.op)
            self.run()
            for f in ui._builder_fields(ins.op):
                k = self.key(name, f"{f}_{n}")
                if f == "imm":
                    at.number_input(key=k).set_value(int(ins.imm))
                elif f == "ty":
                    at.selectbox(key=k).select(ins.ty or "int")
                else:
                    at.selectbox(key=k).select({"rd": ins.rd, "ra": ins.ra, "rb": ins.rb, "loc": ins.loc, "label": ins.label}[f])
            at.button(key=self.key(name, "add")).click()
            self.run()
        at.button(key=self.key(name, "run")).click()
        self.run()
        at.button(key=self.key(name, "check")).click()
        self.run()
        assert self.solved(name), f"the assembled program did not solve {self.inst}/{name}: {caption_text(at)[-300:]}"

    def repair(self, name, cid):
        at = self.at
        case = CS.case(cid)
        wrong_b = next(b for b in CS.BOUNDARIES if b != case.layer)
        at.selectbox(key=self.key(name, "boundary_0")).select(CS.BOUNDARY_TITLES[wrong_b])
        at.selectbox(key=self.key(name, "mode_0")).select(CS.REPAIR_MODES[CS.FIX])
        at.button(key=self.key(name, "apply")).click()
        self.run()
        assert not self.solved(name), "a fix at the wrong boundary must not repair the case"
        self.log.append("wrong-boundary rejected")
        at.button(key=self.key(name, "undo")).click()
        self.run()
        at.selectbox(key=self.key(name, "boundary_0")).select(CS.BOUNDARY_TITLES[case.layer])
        at.selectbox(key=self.key(name, "mode_0")).select(CS.REPAIR_MODES[CS.PATCH])
        at.button(key=self.key(name, "apply")).click()
        self.run()
        assert not self.solved(name), "a hand patch must not solve the case: the regression corpus exposes it"
        self.log.append("hand-patch rejected")
        at.button(key=self.key(name, "undo")).click()
        self.run()
        at.selectbox(key=self.key(name, "boundary_0")).select(CS.BOUNDARY_TITLES[case.layer])
        at.selectbox(key=self.key(name, "mode_0")).select(CS.REPAIR_MODES[CS.FIX])
        at.button(key=self.key(name, "apply")).click()
        self.run()
        assert self.solved(name), f"the right repair did not solve {self.inst}/{name}: {caption_text(at)[-300:]}"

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
            elif kind == "machine_task":
                self.machine(name, kw)
            elif kind == "assemble_task":
                self.assemble(name, kw)
            elif kind == "repair_task":
                self.repair(name, a[0])
            else:
                raise AssertionError(kind)


def walk_mission(m: int, data: dict, w: Walker | None = None, cid: str | None = None):
    w = w or Walker(m)
    done = []
    for k, mode in enumerate(H.modes_of(m), 1):
        w.go(k, mode)
        if m == 8:
            label = f"{CS.case(cid).letter} - {CS.case(cid).title}"
            w.at.selectbox(key=f"{w.inst}_a14_active").select(label)
            w.run()
            if k == 7:
                for p in ("storage", "selection", "branch", "registers"):
                    w.at.button(key=f"{w.inst}_a14_probe_{cid}_{p}").click()
                    w.run()
        w.do(data[f"14.{m}.{k}"])
        if m == 8 and k == 12:
            btn = [x for x in w.at.button if x.key == f"{w.inst}_a14_incident_{cid}"]
            assert btn, f"the incident button must be offered once the repair is verified (case {cid})"
            btn[0].click()
            w.run()
        done.append((k, bool(w.at.session_state["_done"]), list(w.log)))
        w.log.clear()
    return w, done


# ---------------------------------------------------------------------------------------------------- missions 1-7
for m in sorted(ONLY - {8}):
    w, done = walk_mission(m, DATA)
    c.check(f"M{m}: all 12 stages of mission 14.{m} were completed through the real widgets in one session (correct work after a wrong first attempt where meaningful)", all(ok for _, ok, _ in done), str([k for k, ok, _ in done if not ok]))
    st_root = w.at.session_state["cc_arc14_state"]
    c.check(f"M{m}b: the walk touched only this mission's instances ({len(st_root)} state entries, all under CC-14.{m}_*)", all(k_.startswith(f"CC-14.{m}_") for k_ in st_root), str([k_ for k_ in st_root][:3]))

# ---------------------------------------------------------------------------------------------------- the capstone: all six cases
if 8 in ONLY:
    w8 = Walker(8)
    for n, cid in enumerate(CASES):
        w8.gate = n == 0
        _, done = walk_mission(8, CAP[cid], w8, cid)
        c.check(f"8.{cid}: all 12 capstone stages were walked for case {CS.case(cid).letter} ({CS.case(cid).title}) through the real widgets, including the four audits, the repair and the filing", len(done) == 12 and (n > 0 or all(ok for _, ok, _ in done[:-1])), str(done[-1:]))
    ss = w8.at.session_state
    project = ss["cc_forge_project"] if "cc_forge_project" in ss else {}
    bc = project.get("backend_contract", {})
    c.check("8.forge: the backend contract records all six cases RESOLVED with their boundary, repair, verification fingerprint and regression result", sorted(bc.get("rescue_cases", {})) == sorted(CASES) and all(v["status"] == CS.RESOLVED and v["verification_fp"] and v["regression"] for v in bc.get("rescue_cases", {}).values()), str(bc.get("rescue_cases"))[:300])
    c.check("8.forge2: each case's verification fingerprint is the fingerprint of the REPAIRED listing, not of the defective one", all(bc["rescue_cases"][cid]["verification_fp"] == CS.faithful(cid).gen.target_fp and bc["rescue_cases"][cid]["verification_fp"] != CS.faulty(cid).gen.target_fp for cid in CASES), "")
    log = ss["cc_incident_log"]["incidents"] if "cc_incident_log" in ss else []
    mine = [r for r in log if (r.get("details") or {}).get("case") in CASES]
    c.check("8.log: the canonical Incident Log holds exactly one incident per case, each with the case's boundary, repair and regression as evidence", len(mine) == 6 and {r["details"]["case"] for r in mine} == set(CASES) and all(r["details"].get("verified") for r in mine), str(len(mine)))
    c.check("8.done: the mission completes only when all six incidents are filed (stage 14.8.12 is complete after the sixth)", bool(w8.at.session_state["_done"]), "")
    trail = project.get("compiler_release_manifest", {}).get("incident_trail", [])
    c.check("8.trail: the release manifest's incident trail has one entry per case", sorted(e["case"] for e in trail) == sorted(CASES), str(trail)[:200])

c.finish()
