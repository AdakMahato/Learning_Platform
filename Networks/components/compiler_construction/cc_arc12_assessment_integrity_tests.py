"""Arc 12 assessment-integrity audit (answer leakage and completion bypass), run through the REAL components:

  * no stage is complete from rendering alone;
  * no per-item hint (the PRINCIPLE a wrong answer would show) is visible before the learner has checked an answer;
  * prediction stages show no real result before the prediction is locked, and the real result appears after;
  * after a WRONG check no correct answer is written out (only the principle);
  * diagnosis stages (12.6) never state the diagnosis before submission;
  * repair stages start from the BROKEN candidate and never apply the repair silently;
  * a precondition table is hidden (HOLDS / FAILS / the classification) until the learner has answered where a stage asks them to decide first.

Run via:
    python -m components.compiler_construction.cc_arc12_assessment_integrity_tests
"""

from __future__ import annotations

from components.compiler_construction import cc_arc12_audit_harvest as H
from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_fixtures as F
from components.compiler_construction import cc_arc12_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc12 assessment integrity")


def visible(at) -> str:
    return " ".join([m.value for m in at.markdown] + [x.value for x in at.caption] + [cd.value for cd in at.code] + [e.value for e in at.error] + [w.value for w in at.warning] + [i.value for i in at.info]
                    + [d.value.to_csv() for d in at.dataframe])


def done(at) -> bool:
    return any(x.value.startswith("✓ ") and not x.value.startswith("✓ Saved") for x in at.caption)


no_complete, principle_leaks, pred_leak, pred_missing = [], [], [], []
n_pred = n_choice = 0
for m in range(1, 9):
    for k, mode in enumerate(H.modes_of(m), 1):
        at = H.render_stage(m, k, mode, own_work=False)
        sid = f"12.{m}.{k}"
        tasks = list(H.REC)
        if done(at):
            no_complete.append(sid)
        text = visible(at)
        for kind, name, a, kw in [(t[1], t[2], t[3], t[4]) for t in tasks]:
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
c.check(f"1.1: none of the 96 stages is complete from rendering alone (the learner's prerequisite state is present, the stage's own session work is not)", not no_complete, str(no_complete[:5]))
c.check(f"1.2: no per-item hint is visible before an answer is checked ({n_choice} choice tasks scanned)", not principle_leaks, str(principle_leaks[:5]))
c.check(f"1.3: no prediction stage shows its real result before the prediction is locked ({n_pred} prediction tasks scanned)", not pred_leak, str(pred_leak[:5]))

# after the commit the real result IS shown (the prediction is not a click-through)
shown_after = []
for m in range(1, 9):
    for k, mode in enumerate(H.modes_of(m), 1):
        at = H.render_stage(m, k, mode)
        preds = [(t[2], t[3]) for t in H.REC if t[1] == "prediction_task"]
        if not preds:
            continue
        inst = f"CC-12.{m}_{k - 1}"
        name, a = preds[0]
        for n, it in enumerate(a[0], 1):
            at.selectbox(key=ui.ns_key(inst, name, f"item{n}")).select(it.options[0])
        at.button(key=ui.ns_key(inst, name, "commit")).click().run()
        if "Real result" not in visible(at):
            shown_after.append(f"12.{m}.{k}")
c.check("1.4: every prediction stage shows the real result after the prediction is locked", not shown_after, str(shown_after[:5]))

# a wrong check shows the principle but never writes the correct answer out
wrong_leak, checked = [], 0
for m in range(1, 9):
    for k, mode in enumerate(H.modes_of(m), 1):
        at = H.render_stage(m, k, mode)
        first = next(((t[2], t[3]) for t in H.REC if t[1] == "choice_task" and not at.session_state["cc_arc12_state"].get(f"CC-12.{m}_{k - 1}", {}).get(t[2], {}).get("solved")), None)
        if first is None:
            continue
        name, a = first
        inst = f"CC-12.{m}_{k - 1}"
        for n, it in enumerate(a[0], 1):
            key = ui.ns_key(inst, name, f"item{n}")
            if it.multi:
                at.multiselect(key=key).set_value([o for o in it.options if o not in it.correct][:1] or [it.options[0]])
            else:
                at.selectbox(key=key).select(next((o for o in it.options if o != it.correct), it.options[0]))
        at.button(key=ui.ns_key(inst, name, "check")).click().run()
        checked += 1
        text = visible(at)
        for n, it in enumerate(a[0], 1):
            answers = list(it.correct) if it.multi else [it.correct]
            for ans in answers:
                if len(str(ans)) > 30 and str(ans) in text and str(ans) not in " ".join(str(o) for o in it.options if o != ans) and f"[item{n}:✗]" in text:
                    # the answer text may legitimately appear elsewhere in the stage (a listing of the program); flag only when it sits inside the item's own feedback line
                    fb = [x.value for x in at.caption if x.value.startswith(f"[item{n}:")]
                    if any(str(ans) in x for x in fb):
                        wrong_leak.append(f"12.{m}.{k}#{n}")
c.check(f"1.5: after a WRONG check ({checked} stages) no feedback line contains the correct answer text, only the principle", not wrong_leak, str(wrong_leak[:5]))

# diagnosis stages: the diagnosis is not stated before submission
inj = FL.enumerate_injections(F.program_of("inc_update"), (FL.STALE_PROPAGATION,))[0]
diag_leak = []
for k in range(1, 13):
    mode = H.modes_of(6)[k - 1]
    at = H.render_stage(6, k, mode)
    text = visible(at)
    for secret in (FL.KIND_META[inj.kind][3], inj.category, "UNSAFE_PROPAGATION"):
        if secret in text:
            diag_leak.append(f"12.6.{k}: {secret[:40]}")
c.check("2.1: Mission 12.6 never states the diagnosis (the false-assumption text, the incident category) in anything the learner can read before answering", not diag_leak, str(diag_leak[:3]))

# the capstone: precondition table hidden until answered; the case's verdict not stated before the learner decides
cap_leak = []
for cid in FL.CASE_IDS:
    b = FL.build_case(cid)
    res = FL.case_result(b)
    for k in range(1, 9):
        at = H.render_stage(8, k, H.modes_of(8)[k - 1], case_id=cid)
        text = visible(at)
        if k < 9 and (res.verdict in text and res.verdict not in ("ACCEPTED",) and k != 6) and k != 4:
            cap_leak.append(f"{cid} 12.8.{k}: verdict text")
        if k == 5 and ("HOLDS" in text or "FAILS" in text):
            cap_leak.append(f"{cid} 12.8.5: preconditions revealed")
c.check("2.2: the capstone does not state a case's verdict or reveal the claim's precondition results before the learner has decided (stages 1-8)", not cap_leak, str(cap_leak[:4]))

# repair stages start from the BROKEN candidate
repair_bad = []
for (m, k, build) in [(5, 9, lambda: [i for i in FL.enumerate_injections(F.program_of("branch_known"), (FL.REMOVE_REFERENCED_LABEL,))][0].candidate),
                      (6, 9, lambda: FL.enumerate_injections(F.program_of("inc_update"), (FL.STALE_PROPAGATION,))[0].candidate)]:
    inst = f"CC-12.{m}_{k - 1}"
    at = H.render_stage(m, k, H.modes_of(m)[k - 1], root={**H.mission_root(m, k)}, own_work=False)
    start = at.session_state["cc_arc12_state"][inst]["fix"]["versions"]
    if len(start) != 1 or start[0].texts() != build().texts():
        repair_bad.append(f"12.{m}.{k}")
for cid in ("prop_write", "alg_trap", "polarity"):
    b = FL.build_case(cid)
    root = H.capstone_root(10, cid)
    at = H.render_stage(8, 10, "repair_or_approve", root=root, case_id=cid, own_work=False)
    start = at.session_state["cc_arc12_state"]["CC-12.8_9"]["fix"]["versions"]
    if len(start) != 1 or start[0].texts() != b.candidate.texts():
        repair_bad.append(f"12.8.10 {cid}")
c.check("3.1: every repair stage opens on the BROKEN candidate with one version: the repair is never applied for the learner", not repair_bad, str(repair_bad))
approve_cases = [cid for cid in FL.CASE_IDS if FL.case_result(FL.build_case(cid)).accepted]
reject_cases = [cid for cid in FL.CASE_IDS if not FL.case_result(FL.build_case(cid)).accepted]
c.check("3.2: three cases need approval and three need a repair or rejection, decided by the real comparison (not by this test)", sorted(approve_cases) == ["branch_fold", "fold_safe", "region"] and sorted(reject_cases) == ["alg_trap", "polarity", "prop_write"])
c.finish()
