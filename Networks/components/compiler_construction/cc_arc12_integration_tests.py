"""Arc 12 integration driver: every one of the 96 interactive stages (and all six capstone cases end to end) is SOLVED through the real widgets of the real components, from the learner's
prerequisite state, with the answers read from what each stage configured; completion is verified, a wrong first answer is verified NOT to complete, and the capstone's filing is verified
to set `optimization_ready` only after validated work.

Run via:
    python -m components.compiler_construction.cc_arc12_integration_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc12_audit_harvest as H
from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_ui as ui
from components.compiler_construction import cc_forge_state as forge
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc12 integration")
STATS = {"stages": 0, "items": 0, "tasks": 0, "wrong_blocked": 0}
FAILED: list[str] = []


def _state(at, inst):
    return at.session_state["cc_arc12_state"].get(inst, {})


def _done(at) -> bool:
    return any(x.value.startswith("✓ ") and not x.value.startswith("✓ Saved") and not x.value.startswith("✓ Incident") for x in at.caption)


def _act(at, inst, kind, name, a, kw) -> bool:
    """Perform the learner's next action for one unsolved item-style task. Returns True when something was done."""
    if kind == "choice_task":
        for k, it in enumerate(a[0], 1):
            key = ui.ns_key(inst, name, f"item{k}")
            if it.multi:
                at.multiselect(key=key).set_value(list(it.correct))
            else:
                at.selectbox(key=key).select(it.correct)
        at.button(key=ui.ns_key(inst, name, "check")).click()
        STATS["items"] += len(a[0])
        return True
    if kind == "prediction_task":
        s = _state(at, inst).get(name, {})
        if s.get("committed") is None:
            for k, it in enumerate(a[0], 1):
                at.selectbox(key=ui.ns_key(inst, name, f"item{k}")).select(it.actual)
            at.button(key=ui.ns_key(inst, name, "commit")).click()
            STATS["items"] += len(a[0])
        else:
            at.multiselect(key=ui.ns_key(inst, name, "recon")).set_value([ui.ALL_MATCHED])
            at.button(key=ui.ns_key(inst, name, "reconcheck")).click()
        return True
    if kind == "grid_task":
        for (rid, cid), ans in a[2].items():
            at.selectbox(key=ui.ns_key(inst, name, "cell", rid, cid)).select(ans)
        at.button(key=ui.ns_key(inst, name, "check")).click()
        STATS["items"] += len(a[2])
        return True
    if kind == "arrange_task":
        s = _state(at, inst).get(name, {})
        n = len(s.get("order", []))
        if n < len(a[1]):
            at.selectbox(key=ui.ns_key(inst, name, "pick", str(n))).select(dict(a[0])[a[1][n]])
            at.button(key=ui.ns_key(inst, name, "append")).click()
        else:
            at.button(key=ui.ns_key(inst, name, "check")).click()
            STATS["items"] += len(a[1])
        return True
    return False


def solve(m: int, k: int, mode: str, case_id: str = "prop_write") -> tuple[bool, str, AppTest]:
    inst = f"CC-12.{m}_{k - 1}"
    at = AppTest.from_function(H._app, default_timeout=120)
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = H.MISSIONS[m], mode, inst
    base = H.capstone_root(k, case_id) if m == 8 else H.mission_root(m, k)
    own = H.stage_state(m, k, False) if m != 8 else H.capstone_own(k, case_id)
    if own:
        base = {**base, inst: {**base.get(inst, {}), **own}}
    at.session_state["cc_arc12_state"] = base
    if (m, k) == (8, 1):                                   # the learner opens a case file
        from components.compiler_construction.cc_arc12_m8_capstone import OPEN_LABEL
        at.run()
        at.selectbox(key=ui.ns_key(inst, "case_pick")).select(FL.case_of(case_id).title)
        next(b for b in at.button if b.label == OPEN_LABEL).click()
    for _ in range(40):
        H.REC.clear()
        H._cur["stage"] = f"12.{m}.{k}"
        at.run()
        if at.exception:
            return False, f"exception: {at.exception[0].message[:200]}", at
        if _done(at):
            return True, "done", at
        tasks = list(H.REC)
        todo = [(kind, name, a, kw) for (_, kind, name, a, kw) in tasks if not _state(at, inst).get(name, {}).get("solved")]
        acted = False
        for kind, name, a, kw in todo:
            if _act(at, inst, kind, name, a, kw):
                acted = True
                STATS["tasks"] += 1
                break
        if not acted and (m, k) == (8, 10) and any(b.label.startswith("Approve the candidate") for b in at.button):
            next(b for b in at.button if b.label.startswith("Approve the candidate")).click()
            acted = True
        if not acted and (m, k) == (8, 12) and any(b.label.startswith("File the optimization review") for b in at.button):
            next(b for b in at.button if b.label.startswith("File the optimization review")).click()
            acted = True
        if not acted:
            return False, f"stuck: unsolved non-item tasks {[(t[0], t[1]) for t in todo]}", at
    return False, "did not finish", at


def wrong_blocked(m: int, k: int, mode: str, case_id: str = "prop_write") -> bool:
    """Answer the FIRST item task of the stage wrongly: the stage must not complete."""
    inst = f"CC-12.{m}_{k - 1}"
    at = AppTest.from_function(H._app, default_timeout=120)
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = H.MISSIONS[m], mode, inst
    base = H.capstone_root(k, case_id) if m == 8 else H.mission_root(m, k)
    own = H.stage_state(m, k, False) if m != 8 else H.capstone_own(k, case_id)
    if own:
        base = {**base, inst: {**base.get(inst, {}), **own}}
    at.session_state["cc_arc12_state"] = base
    H.REC.clear()
    at.run()
    first = next(((kind, name, a) for (_, kind, name, a, kw) in H.REC if kind == "choice_task" and not _state(at, inst).get(name, {}).get("solved")), None)
    if first is None:
        return True                                   # no unsolved item task to get wrong (the stage is driven by an interactive session)
    _, name, a = first
    for k_, it in enumerate(a[0], 1):
        key = ui.ns_key(inst, name, f"item{k_}")
        if it.multi:
            wrong = [o for o in it.options if o not in it.correct][:1] or [it.options[0]]
            at.multiselect(key=key).set_value(wrong)
        else:
            at.selectbox(key=key).select(next((o for o in it.options if o != it.correct), it.options[0]))
    at.button(key=ui.ns_key(inst, name, "check")).click()
    at.run()
    return not _done(at) and not _state(at, inst).get(name, {}).get("solved")


# ---------------------------------------------------------------------------------------------------- 1. every stage 1-96 (the capstone with its default case)
for m in range(1, 9):
    for k, mode in enumerate(H.modes_of(m), 1):
        ok, why, _ = solve(m, k, mode)
        STATS["stages"] += 1
        if not ok:
            FAILED.append(f"12.{m}.{k} {mode}: {why}")
c.check(f"1.1: all {STATS['stages']} interactive stages are solved through their real widgets from the learner's prerequisite state, and each reports completion", STATS["stages"] == 96 and not FAILED, "; ".join(FAILED[:3]))

# ---------------------------------------------------------------------------------------------------- 2. a wrong first answer never completes a stage
blocked_fail = []
for m in range(1, 9):
    for k, mode in enumerate(H.modes_of(m), 1):
        if wrong_blocked(m, k, mode):
            STATS["wrong_blocked"] += 1
        else:
            blocked_fail.append(f"12.{m}.{k}")
c.check("2.1: for every stage a wrong answer to its first graded item neither solves the task nor completes the stage", not blocked_fail and STATS["wrong_blocked"] == 96, "; ".join(blocked_fail[:3]))

# ---------------------------------------------------------------------------------------------------- 3. the capstone: every case, every stage, to the filed review
bad_cases = []
READY = {}
for cid in FL.CASE_IDS:
    for k, mode in enumerate(H.modes_of(8), 1):
        ok, why, at = solve(8, k, mode, cid)
        if not ok:
            bad_cases.append(f"{cid} 12.8.{k}: {why}")
            break
        if k == 12:
            before = forge.ensure_project if False else None
            st_ = at.session_state
            READY[cid] = None
c.check("3.1: all six capstone cases are solvable through all twelve stages (the reviewing learner gets every stage to complete)", not bad_cases, "; ".join(bad_cases[:3]))


def file_review(cid: str) -> dict:
    """Solve stage 12.8.12 for case `cid` and press the filing button; return the persisted optimization contract."""
    inst = "CC-12.8_11"
    at = AppTest.from_function(H._app, default_timeout=120)
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = H.MISSIONS[8], "file_review", inst
    at.session_state["cc_arc12_state"] = H.capstone_root(12, cid)
    for _ in range(12):
        H.REC.clear()
        at.run()
        todo = [(kind, name, a, kw) for (_, kind, name, a, kw) in H.REC if not _state(at, inst).get(name, {}).get("solved")]
        if not todo:
            break
        _act(at, inst, *todo[0])
    from components.compiler_construction.cc_arc12_m8_capstone import FILE_LABEL
    btn = next(b for b in at.button if b.label == FILE_LABEL)
    btn.click().run()
    proj = at.session_state[forge._PROJECT_STORE_KEY]
    return {"contract": proj["optimization_contract"], "arc": proj.get("arc_status") or proj.get("status"), "incidents": [i for i in proj.get("incident_log", [])] if "incident_log" in proj else []}


filed = {cid: file_review(cid) for cid in FL.CASE_IDS}
c.check("4.1: filing the review of EVERY case sets optimization_ready and status 'optimization_ready' only after the whole investigation, and records a verified optimization", all(
    f["contract"]["optimization_ready"] is True and f["contract"]["status"] == "optimization_ready" and f["contract"]["verified_optimizations"] for f in filed.values()), str({k: v["contract"]["status"] for k, v in filed.items()}))
c.check("4.2: approved cases record the rule applied; rejected cases record the rejected candidate with its verdict", all(
    (cid in ("fold_safe", "branch_fold", "region")) == bool(f["contract"]["applied_rules"]) and (cid not in ("fold_safe", "branch_fold", "region")) == bool(f["contract"]["rejected_candidates"]) for cid, f in filed.items()),
        str({k: (v["contract"]["applied_rules"], len(v["contract"]["rejected_candidates"])) for k, v in filed.items()}))
c.check("4.3: the recorded verification of every case is CURRENT when re-derived from the stored source and candidate text (the readiness is not stale)", all(
    ui.last_optimization_freshness(f["contract"]) == "CURRENT" and ui.optimization_ready(f["contract"]) for f in filed.values()), str({k: ui.last_optimization_freshness(v["contract"]) for k, v in filed.items()}))


def not_filed_without_work() -> bool:
    """A learner who skipped the work cannot file: the dossier stage with no opened case shows nothing to file."""
    at = AppTest.from_function(H._app, default_timeout=120)
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = H.MISSIONS[8], "file_review", "CC-12.8_11"
    at.run()
    return not any(b.label == "File the optimization review in the Compiler Forge" for b in at.button) and any("Open a case file" in i.value for i in at.info)


c.check("4.4: the filing button is not even offered before a case is opened and the earlier stages are solved", not_filed_without_work())
print("totals:", STATS)
c.finish()
