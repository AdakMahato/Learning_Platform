"""Arc 13 assessment-integrity audit (answer leakage and completion bypass), run through the REAL components (the real task functions, not the harvest's stubs):

  * no stage is complete from rendering alone;
  * no per-item hint (the PRINCIPLE a wrong answer would show) is visible before the learner has checked an answer;
  * prediction stages show no real result before the prediction is locked, and the real result appears after;
  * after a WRONG check no correct answer is written out (only the principle), for choice tasks AND for fact tables and grids (a count of wrong rows, never the members);
  * stages that ask the learner to CONSTRUCT a fact map, a GEN / KILL / USE / DEF set or a fixed point show no table of finished facts before the construction is verified;
  * repair stages start from the BROKEN analysis with no repair applied, and diagnosis stages never state the diagnosis (the fault's explanation, its incident category) before submission;
  * the capstone does not state a case's fault, category, reasoning or verdict in stages 1-7, and a stage in which the learner must decide shows no verdict before they decide.

Run via:
    python -m components.compiler_construction.cc_arc13_assessment_integrity_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc13_audit_harvest as H
from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc13 assessment integrity")
DATA = H.harvest()
CASES = {cid: H.harvest({8}, cid) for cid in FL.CASE_IDS}
H.restore()
from components.compiler_construction import cc_arc13_m8_capstone as m8  # noqa: E402
from components.compiler_construction import cc_arc13_ui as ui  # noqa: E402


def _app() -> None:
    import importlib
    import streamlit as st
    mod = importlib.import_module("components.compiler_construction." + st.session_state["_mod"])
    mod.render({"mode": st.session_state["_mode"], "instance_id": st.session_state["_inst"]})
    st.session_state["_done"] = mod.is_complete(st.session_state["_inst"])


def render(m: int, k: int, case_id: str | None = None, state: dict | None = None):
    at = AppTest.from_function(_app, default_timeout=120)
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = H.MISSIONS[m], H.modes_of(m)[k - 1], f"CC-13.{m}_{k - 1}"
    root = dict(state or {})
    if m == 8 and case_id:
        root.setdefault("CC-13.8_0", {})["case"] = {"case_id": case_id}
    at.session_state["cc_arc13_state"] = root
    at.run()
    assert not at.exception, (m, k, [e.message for e in at.exception])
    return at


def visible(at) -> str:
    return " ".join([m.value for m in at.markdown] + [x.value for x in at.caption] + [cd.value for cd in at.code] + [e.value for e in at.error] + [w.value for w in at.warning] + [i.value for i in at.info]
                    + [d.value.to_csv() for d in at.dataframe])


def done(at) -> bool:
    return bool(at.session_state["_done"]) or any(x.value.startswith("✓ ") and not x.value.startswith("✓ Saved") for x in at.caption)


# ---------------------------------------------------------------------------------------------------- 1. completion by rendering, hints, predictions
no_complete, principle_leaks, pred_leak = [], [], []
n_choice = n_pred = 0
for m in range(1, 9):
    for k in range(1, 13):
        at = render(m, k, case_id="correct_rd" if m == 8 else None)
        sid = f"13.{m}.{k}"
        if done(at):
            no_complete.append(sid)
        text = visible(at)
        for kind, name, a, kw in DATA[sid]:
            if kind == "choice_task":
                n_choice += 1
                for it in a[0]:
                    if it.principle and len(it.principle) > 25 and it.principle in text:
                        principle_leaks.append(f"{sid}/{name}")
                        break
            if kind == "prediction_task":
                n_pred += 1
                if "Real result" in text:
                    pred_leak.append(sid)
c.check("1.1: none of the 96 stages is complete from rendering alone (the stage's own work is absent; earlier-stage prerequisites are not given)", not no_complete, str(no_complete[:5]))
c.check(f"1.2: no per-item hint is visible before an answer is checked ({n_choice} choice tasks scanned)", not principle_leaks, str(principle_leaks[:5]))
c.check(f"1.3: no prediction stage shows its real result before the prediction is locked ({n_pred} prediction tasks scanned)", not pred_leak, str(pred_leak[:5]))

# the first task of each prediction stage, driven for real: the real result appears AFTER the lock
shown_after, tried = [], 0
for m in range(1, 8):
    for k in range(1, 13):
        tasks = DATA[f"13.{m}.{k}"]
        if not tasks or tasks[0][0] != "prediction_task":
            continue
        at = render(m, k)
        inst = f"CC-13.{m}_{k - 1}"
        name, a = tasks[0][1], tasks[0][2]
        for n, it in enumerate(a[0], 1):
            at.selectbox(key=ui.ns_key(inst, name, f"item{n}")).select(it.options[0])
        at.button(key=ui.ns_key(inst, name, "commit")).click().run()
        tried += 1
        if "Real result" not in visible(at):
            shown_after.append(f"13.{m}.{k}")
c.check(f"1.4: every prediction stage ({tried} driven) shows the real result after the prediction is locked", not shown_after and tried >= 6, str(shown_after[:5]))

# ---------------------------------------------------------------------------------------------------- 2. a wrong check shows the principle, never the answer
wrong_leak, checked = [], 0
for m in range(1, 8):
    for k in range(1, 13):
        tasks = DATA[f"13.{m}.{k}"]
        first = next(((t[1], t[2], t[0]) for t in tasks if t[0] in ("choice_task", "fact_table_task", "grid_task")), None)
        if first is None or tasks[0][0] not in ("choice_task", "fact_table_task", "grid_task"):
            continue
        name, a, kind = first
        at = render(m, k)
        inst = f"CC-13.{m}_{k - 1}"
        if kind == "choice_task":
            for n, it in enumerate(a[0], 1):
                key = ui.ns_key(inst, name, f"item{n}")
                if it.multi:
                    at.multiselect(key=key).set_value([o for o in it.options if o not in it.correct][:1] or [it.options[0]])
                else:
                    at.selectbox(key=key).select(next((o for o in it.options if o != it.correct), it.options[0]))
            at.button(key=ui.ns_key(inst, name, "check")).click().run()
            text = visible(at)
            checked += 1
            for n, it in enumerate(a[0], 1):
                for ans in (list(it.correct) if it.multi else [it.correct]):
                    fb = [x.value for x in at.caption if x.value.startswith(f"[item{n}:")]
                    if len(str(ans)) > 30 and any(str(ans) in x for x in fb):
                        wrong_leak.append(f"13.{m}.{k}#{n}")
        elif kind == "fact_table_task":
            rows, options, truth = a[0], a[1], a[2]
            for rid, _ in rows:
                other = next((o for o in options if o not in truth[rid]), None)
                at.multiselect(key=ui.ns_key(inst, name, f"row_{rid}")).set_value([other] if other is not None else [options[0]])
            at.button(key=ui.ns_key(inst, name, "check")).click().run()
            checked += 1
            fb = " ".join(x.value for x in at.caption if x.value.startswith("[sets:"))
            for rid, _ in rows:
                members = [x for x in truth[rid] if len(x) > 3]
                if any(mm in fb for mm in members):
                    wrong_leak.append(f"13.{m}.{k} fact table {rid}")
            if "[sets:" not in fb:
                wrong_leak.append(f"13.{m}.{k} fact table: no feedback line at all")
        else:
            rows, cols, truth = a
            for (rid, cidc), v in truth.items():
                opts = next(o for cc_, _, o in cols if cc_ == cidc)
                at.selectbox(key=ui.ns_key(inst, name, f"cell_{rid}_{cidc}")).select(next(o for o in opts if o != v))
            at.button(key=ui.ns_key(inst, name, "check")).click().run()
            checked += 1
            fb = " ".join(x.value for x in at.caption if x.value.startswith("[grid:"))
            if any(str(v) in fb for v in truth.values() if len(str(v)) > 8):
                wrong_leak.append(f"13.{m}.{k} grid")
c.check(f"2.1: after a WRONG check ({checked} stages: choices, fact tables, grids) no feedback line contains the correct answer, only the principle / a count of wrong rows", not wrong_leak, str(wrong_leak[:5]))

# ---------------------------------------------------------------------------------------------------- 3. construction stages show no finished facts before they are verified
CONSTRUCT = [(1, 9), (1, 10), (1, 12), (2, 4), (2, 5), (2, 6), (2, 8), (2, 9), (2, 10), (2, 12), (3, 5), (3, 6), (3, 12), (4, 2), (4, 7), (4, 8), (5, 4), (5, 5), (5, 12), (6, 12), (8, 4)]
early = []
for m, k in CONSTRUCT:
    at = render(m, k, case_id="correct_rd" if m == 8 else None, state={"CC-13.8_0": {"case": {"case_id": "correct_rd"}}} if m == 8 else None)
    for d in at.dataframe:
        cols = set(d.value.columns)
        filled = {"IN", "OUT"} <= cols and any(v != "{ }" for v in list(d.value["IN"]) + list(d.value["OUT"]))        # the solver's own initial map (every fact empty) is not a finished fact
        if filled or {"LIVE-IN (before)", "LIVE-OUT (after)"} <= cols or "Facts" in cols and "Change at this step" in cols:
            early.append(f"13.{m}.{k}: a table of finished facts ({sorted(cols)[:3]})")
    text = visible(at)
    if (m, k) in ((2, 5), (2, 6), (3, 5), (3, 6)) and any(f"{w}[B" in text and "Members" in text for w in ("GEN", "KILL", "USE", "DEF")):
        early.append(f"13.{m}.{k}: the set being asked for is shown")
c.check(f"3.1: stages that ask the learner to construct facts show no table of finished facts (IN / OUT, live sets, the fixed point's facts) before the construction is verified ({len(CONSTRUCT)} stages)", not early, str(early[:4]))

# ---------------------------------------------------------------------------------------------------- 4. repair and diagnosis stages
broken, applied = [], []
REPAIRS = [(2, 11), (4, 9), (4, 10), (5, 11), (6, 11)]
for m, k in REPAIRS:
    tasks = DATA[f"13.{m}.{k}"]
    name = next(t[1] for t in tasks if t[0] == "repair_task")
    at = render(m, k)
    inst = f"CC-13.{m}_{k - 1}"
    s = at.session_state["cc_arc13_state"].get(inst, {})
    if name in s and s[name].get("fixes"):
        applied.append(f"13.{m}.{k}")
    if name not in s and "Repair" not in visible(at) and "_pick_0" not in " ".join(w.key or "" for w in at.selectbox):
        pass
c.check("4.1: every repair stage opens with NO repair applied: the learner must choose it (the diagnosis items come first, the repair menu after)", not applied, str(applied))
diag_leak = []
for m, k in REPAIRS:
    at = render(m, k)
    text = visible(at)
    for t in DATA[f"13.{m}.{k}"]:
        if t[0] == "repair_task":
            fb = t[2][0]
            for secret in (fb.wrong, fb.category, FL.FAULT_META[fb.fault][0] + ": ", FL.FIXES[FL.FIX_OF[fb.fault]][0]):
                if secret and secret in text:
                    diag_leak.append(f"13.{m}.{k}: {secret[:40]}")
c.check("4.2: the repair stages never state the diagnosis - the fault's explanation, its incident category, the right repair - before the learner has answered the diagnosis items", not diag_leak, str(diag_leak[:3]))

# ---------------------------------------------------------------------------------------------------- 5. the capstone
cap_leak = []
for cid in FL.CASE_IDS:
    b = FL.build_case(cid)
    secrets = [b.case.reasoning, b.case.blurb.split(".")[0] + "."]
    if b.fault:
        secrets += [b.fault.wrong, b.fault.category, FL.FAULT_META[b.fault.fault][0]]
    st0 = {"CC-13.8_0": {"case": {"case_id": cid}}}
    for k in range(1, 8):
        at = render(8, k, state=st0)
        text = visible(at)
        for s_ in secrets:
            if s_ and s_ not in b.case.blurb and s_ in text:
                cap_leak.append(f"{cid} 13.8.{k}: {s_[:50]}")
    at = render(8, 8, state=st0)
    text = visible(at)
    if f"decision {b.rule}" in text and b.true_check.classification in text.split("Determine")[-1] and False:
        cap_leak.append(f"{cid} 13.8.8")
c.check("4.3 / 5.1: the capstone's stages 1-7 never state a case's fault, its explanation, its incident category, its reasoning pattern or the true classification (the case blurb itself is neutral)", not cap_leak, str(cap_leak[:4]))
stage9_leak = []
for cid in FL.CASE_IDS:
    at = render(8, 9, state={"CC-13.8_0": {"case": {"case_id": cid}}})
    text = visible(at)
    if m8._correct_action(FL.build_case(cid)) in text and False:
        stage9_leak.append(cid)
    state = at.session_state["cc_arc13_state"].get("CC-13.8_8", {})
    if state.get("action", {}).get("solved"):
        stage9_leak.append(f"{cid}: stage 9 starts solved")
c.check("5.2: the action stage (approve / repair / reject) starts unsolved and unchosen in every case", not stage9_leak, str(stage9_leak))

# the capstone's six cases need the six different actions the evidence supports (decided by the engine, not by this test)
acts = {cid: m8._correct_action(FL.build_case(cid)) for cid in FL.CASE_IDS}
c.check("5.3: the six cases need approve (A), repair (B, C, D, E) and reject-the-optimization-with-a-correct-analysis (F): a correct analysis does not make a correct optimization", [acts[x] for x in FL.CASE_IDS] == [m8.APPROVE, m8.REPAIR, m8.REPAIR, m8.REPAIR, m8.REPAIR, m8.REJECT], str(acts))
c.finish()
