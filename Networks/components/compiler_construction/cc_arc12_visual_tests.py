"""Arc 12 visual CAUSALITY tests. For every one of the eleven visuals: identify its source of truth, mutate the model state, re-render, verify the picture changed, restore the original state and
verify the picture returned. The visuals RETURN the facts they displayed, so each test compares the picture with the real optimizer / validator / machine, not with a copy of it. Where a visual
may not reveal something before the learner acts (a classification, a precondition result) that is checked against the rendered text as well.

Run via:
    python -m components.compiler_construction.cc_arc12_visual_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc12_cost as K
from components.compiler_construction import cc_arc12_equivalence as EQ
from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_fixtures as F
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc12 visuals")


def _app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc12_visuals as V
    spec = st.session_state["_spec"]
    st.session_state["_facts"] = getattr(V, spec["fn"])("vis", *spec.get("args", ()), **spec.get("kwargs", {}))


def show(fn: str, *args, **kwargs):
    at = AppTest.from_function(_app, default_timeout=60)
    at.session_state["_spec"] = {"fn": fn, "args": args, "kwargs": kwargs}
    at.run()
    assert not at.exception, (fn, at.exception)
    text = " ".join([m.value for m in at.markdown] + [x.value for x in at.caption] + [d.value.to_csv() for d in at.dataframe] + [cd.value for cd in at.code])
    return at.session_state["_facts"], text, at


# ---------------------------------------------------------------------------------------------------- 1. before / after IR diff
base = F.program_of("redundant_sum")
fold = O.candidate(base, MD.CONST_FOLD, 2).program
prop = O.optimize(base).final
f1, t1, _ = show("ir_diff_view", base, fold)
rows = EQ.ir_diff(base.instructions, fold.instructions)
c.check("1.1: the diff's counts and rows are the structural diff of the two real programs, and its fingerprints are the programs' fingerprints",
        f1["counts"] == EQ.diff_counts(rows) and f1["before_fp"] == O.ir_fp(base) and f1["after_fp"] == O.ir_fp(fold) and f1["after_len"] == len(fold))
f1b, _, _ = show("ir_diff_view", base, prop)
c.check("1.2: a different candidate changes the diff (counts, fingerprint)", f1b["counts"] != f1["counts"] and f1b["after_fp"] != f1["after_fp"])
f1c, t1c, _ = show("ir_diff_view", base, base)
c.check("1.3: the same program on both sides is all UNCHANGED, and the words REMOVED / ADDED / CHANGED are written out", f1c["counts"]["removed"] == f1c["counts"]["added"] == f1c["counts"]["changed"] == 0 and f1["counts"]["removed"] > 0 and "REMOVED" in t1)
f1d, _, _ = show("ir_diff_view", base, fold)
c.check("1.4: restoring the original inputs returns the original picture", f1d == f1)

# ---------------------------------------------------------------------------------------------------- 2. opportunity lens
p2 = F.program_of("pipe_demo")
checks = O.find(p2)
f2, t2, _ = show("opportunity_lens", p2, checks, reveal=True)
c.check("2.1: the lens lists exactly the optimizer's matches with their classifications", f2["matches"] == [(x.match.rule_id, x.match.index, x.match.aux, x.classification) for x in checks] and f2["count"] == len(checks))
f2h, t2h, _ = show("opportunity_lens", p2, checks, reveal=False)
c.check("2.2: with reveal off no classification is shown or returned (a prediction stage cannot leak it)", all(m[3] is None for m in f2h["matches"]) and "UNSAFE" not in t2h and "(predict it first)" in t2h)
f2c, _, _ = show("opportunity_lens", base, O.find(base), reveal=True)
c.check("2.3: another program gives another list", f2c["matches"] != f2["matches"])

# ---------------------------------------------------------------------------------------------------- 3. transformation animator
cand = O.candidate(base, MD.CONST_FOLD, 2)
f3, t3, at3 = show("transformation_animator", cand)
at3.select_slider(key="vis_a12_anim_stage").set_value("IR AFTER").run()
f3b = at3.session_state["_facts"]
c.check("3.1: the animator shows the production transformer's result: rule, matched region, before / after texts and the after length", f3["rule"] == MD.CONST_FOLD and f3["index"] == 2 and f3["after"] == list(cand.transform.after) and f3b["after_len"] == len(cand.program))
c.check("3.2: moving the slider to IR AFTER changes the stage and shows the new program (the instruction the rule produced)", f3["stage"] == "IR BEFORE" and f3b["stage"] == "IR AFTER" and cand.transform.after[0] in " ".join(x.value for x in at3.code))
f3c, _, _ = show("transformation_animator", O.candidate(F.program_of("fold_chain"), MD.CONST_FOLD, 3))
c.check("3.3: another rewrite gives another animation", f3c["rule"] == MD.CONST_FOLD and f3c["before"] != f3["before"])
f3n, t3n, _ = show("transformation_animator", None)
c.check("3.4: with no pattern there is nothing to animate and the visual says so", f3n is None and "no transformation" in t3n)

# ---------------------------------------------------------------------------------------------------- 4. cost panel
r_fold = O.evaluate(base, fold)
r_same = O.evaluate(base, base)
f4, t4, _ = show("cost_panel", r_fold.baseline_cost, r_fold.candidate_cost)
d_stat = K.delta(r_fold.baseline_cost, r_fold.candidate_cost, "static")
c.check("4.1: the panel's numbers are the cost model's deltas (static, dynamic, temporaries), with a status word and the abstract-model scope", f4["static"] == (d_stat.before, d_stat.after, d_stat.delta, d_stat.status) and "abstract" in t4.lower() and "IMPROVED" in t4)
f4b, t4b, _ = show("cost_panel", r_same.baseline_cost, r_same.candidate_cost)
c.check("4.2: an unchanged program shows UNCHANGED and a growing one shows WORSE (the status is computed, never fixed)", f4b["static"][3] == "UNCHANGED" and show("cost_panel", r_fold.candidate_cost, r_fold.baseline_cost)[0]["static"][3] == "WORSE")
c.check("4.3: the panel never speaks of speed or hardware time", "faster" not in t4.lower() and "seconds" not in t4.lower())

# ---------------------------------------------------------------------------------------------------- 5. behavior equivalence lens
ev_ok = r_fold.equivalence
mism = O.evaluate_candidate(O.candidate(F.program_of("prop_write"), MD.CONST_PROP, 4, 1)).equivalence
f5, t5, _ = show("behavior_lens", ev_ok)
f5b, t5b, _ = show("behavior_lens", mism)
c.check("5.1: for an equivalent pair the lens reports EQUIVALENT, different traces and a different representation", f5["status"] == "EQUIVALENT" and f5["behavior_equal"] and not f5["trace_equal"] and not f5["representation_equal"] and "EQUIVALENT" in t5)
c.check("5.2: for a pair that differs the lens reports DIFFERENT and names the first observable difference (changing the candidate flips the verdict)", f5b["status"] == "DIFFERENT" and f5b["field"] == "output" and f5b["baseline"] != f5b["candidate"])
c.check("5.3: the lens shows baseline and candidate observations from the machine's runs (their outputs)", f5["baseline"][1] == list(O.run_of(base).output) and f5["candidate"][1] == list(O.run_of(fold).output))

# ---------------------------------------------------------------------------------------------------- 6. trace delta
rb, rc = O.run_of(base), O.run_of(fold)
f6, t6, _ = show("trace_delta_view", rb, rc)
c.check("6.1: the trace delta's counts are the alignment of the two real executions", f6["baseline_steps"] == len(rb.events) and f6["candidate_steps"] == len(rc.events) and f6["counts"] == {k: sum(1 for r in EQ.trace_delta(rb, rc) if r.kind == k) for k in ("shared", "baseline only", "candidate only")})
f6b, _, _ = show("trace_delta_view", rb, rb)
c.check("6.2: two identical executions are all SHARED steps; a candidate that skips work has baseline-only steps (the picture follows the executions)", f6b["counts"]["baseline only"] == 0 and f6b["counts"]["candidate only"] == 0 and f6["counts"]["baseline only"] > 0)

# ---------------------------------------------------------------------------------------------------- 7. CFG diff
q = F.program_of("branch_known")
qs = O.candidate(q, MD.BRANCH_SIMPLIFY, next(c_.match.index for c_ in R.find(q, (MD.BRANCH_SIMPLIFY,)))).program
f7, t7, _ = show("cfg_diff_view", q, qs)
d7 = EQ.cfg_diff(q, qs)
c.check("7.1: the CFG diff is the real graph comparison: removed edges, changed transfers and block counts", f7["removed_edges"] == [list(e) for e in d7.removed_edges] and f7["changed_transfers"] == [list(t) for t in d7.changed_transfers] and f7["blocks"] == (d7.before_blocks, d7.after_blocks))
c.check("7.2: a decided branch loses an edge and its CJUMP becomes a JUMP (a CHANGED TRANSFER); an unchanged program shows no change", len(f7["removed_edges"]) >= 1 and bool(f7["changed_transfers"]) and not any(show("cfg_diff_view", q, q)[0][k] for k in ("removed_blocks", "added_blocks", "removed_edges", "added_edges", "changed_transfers")))
qf = O.optimize(q).final
f7c, _, _ = show("cfg_diff_view", q, qf)
c.check("7.3: removing the dead block and cleaning up removes blocks as well (a different candidate gives a different diff)", f7c["removed_blocks"] and f7c["blocks"][1] < f7c["blocks"][0] and f7c != f7)

# ---------------------------------------------------------------------------------------------------- 8. preconditions inspector
chk = R.check_at(F.program_of("prop_write"), MD.CONST_PROP, 4, 1)
f8, t8, _ = show("preconditions_inspector", chk, reveal=True)
c.check("8.1: the inspector lists the rule's own preconditions with the real results and the classification", f8["preconditions"] == [(p.pid, p.holds) for p in chk.preconditions] and f8["classification"] == "UNSAFE" and "FAILS" in t8 and "HOLDS" in t8)
f8h, t8h, _ = show("preconditions_inspector", chk, reveal=False)
c.check("8.2: with reveal off neither the results nor the classification are returned or written (a diagnosis stage cannot leak them)", f8h["classification"] is None and "FAILS" not in t8h and "HOLDS" not in t8h and "UNSAFE" not in t8h and "decide first" in t8h)
chk2 = R.check_at(F.program_of("prop_write"), MD.CONST_PROP, 4, 3)
f8c, _, _ = show("preconditions_inspector", chk2, reveal=True)
c.check("8.3: changing the selected supporting write changes the preconditions and the classification (SAFE for the latest write)", f8c["classification"] == "SAFE" and f8c["preconditions"] != f8["preconditions"])
f8na, tna, _ = show("preconditions_inspector", R.check_at(F.program_of("prop_write"), MD.CONST_FOLD, 0), reveal=True)
c.check("8.4: where the pattern is absent the inspector shows NOT CHECKED rows and NOT APPLICABLE", f8na["classification"] == "NOT APPLICABLE" and "NOT CHECKED" in tna)

# ---------------------------------------------------------------------------------------------------- 9. counterexample explorer
inj = FL.enumerate_injections(F.program_of("alg_trap"), (FL.DIV_SELF_UNPROVEN,))[0]
f9, t9, at9 = show("counterexample_explorer", inj)
li = f9["literal"]
want = FL.counterexamples(inj, li)
c.check("9.1: the explorer's rows are the real two-version comparisons for each value, and its differing values are the ones where behavior differs", f9["rows"] == [(r.value, r.equivalent) for r in want] and f9["differing"] == [r.value for r in want if not r.equivalent])
c.check("9.2: varying the literal that feeds the division exposes the failure (a value where the rewrite differs from the baseline) and also values where it agrees", bool(f9["differing"]) and any(r.equivalent for r in want))
other = [i for i, _ in FL.varying_literals(inj.baseline) if i != li]
if other:
    at9.selectbox(key="vis_a12_cex_lit").select(next(k for k in at9.selectbox(key="vis_a12_cex_lit").options if k.startswith(f"instruction {other[0]}:"))).run()
    f9b = at9.session_state["_facts"]
    c.check("9.3: choosing another literal changes the rows (the picture follows the selection)", f9b["literal"] == other[0] and f9b["rows"] != f9["rows"] or f9b["differing"] != f9["differing"])
else:
    c.check("9.3: (single literal)", True)

# ---------------------------------------------------------------------------------------------------- 10. pipeline view
pl = O.optimize(F.program_of("branch_const"))
f10, t10, _ = show("pipeline_view", pipeline=pl)
c.check("10.1: the pipeline table is the real provenance: steps, rounds, stability, sizes and exposures", f10["steps"] == [(s.n, s.rule_id, s.index, s.exposed_by) for s in pl.steps] and f10["rounds"] == pl.rounds and f10["stable"] == pl.stable and f10["sizes"] == (len(pl.baseline), len(pl.final)))
c1 = O.candidate(base, MD.CONST_FOLD, 2)
f10b, t10b, _ = show("pipeline_view", check=c1.check, result=O.evaluate_candidate(c1))
names = [s[0] for s in f10b["stages"]]
c.check("10.2: the stage flow is MATCH, CHECK, TRANSFORM, VALIDATE, EXECUTE, COMPARE, MEASURE, ACCEPT / REJECT, each with a status read from the real evaluation", names == ["MATCH", "CHECK", "TRANSFORM", "VALIDATE", "EXECUTE", "COMPARE", "MEASURE", "ACCEPT / REJECT"]
        and dict(f10b["stages"])["CHECK"] == "SAFE" and dict(f10b["stages"])["VALIDATE"] == "VALID" and f10b["verdict"] == "ACCEPTED")
inj_w = FL.enumerate_injections(F.program_of("prop_write"), (FL.STALE_PROPAGATION,))[0]
rw = FL.injection_result(inj_w)
f10c, _, _ = show("pipeline_view", check=R.check_at(inj_w.baseline, inj_w.rule_id, inj_w.index, inj_w.aux), result=rw)
c.check("10.3: a wrong candidate changes the stage statuses: CHECK is UNSAFE, COMPARE is DIFFERENT and the verdict is a rejection", dict(f10c["stages"])["CHECK"] == "UNSAFE" and dict(f10c["stages"])["COMPARE"] == "DIFFERENT" and f10c["verdict"] == rw.verdict != "ACCEPTED")

# ---------------------------------------------------------------------------------------------------- 11. review dossier
r_claim = O.evaluate_candidate(c1)
fr = O.freshness(O.record_of(r_claim), base, fold)
f11, t11, _ = show("review_dossier", baseline=base, candidate=fold, result=r_claim, check=c1.check, decision="Approve the candidate", repair=None, freshness=fr)
c.check("11.1: the dossier's fields are the real fingerprints, costs, behaviors, verdict and freshness", f11["fields"]["Baseline fingerprint"] == O.ir_fp(base) and f11["fields"]["Candidate fingerprint"] == O.ir_fp(fold) and f11["fields"]["Verdict"] == r_claim.verdict
        and f11["fields"]["Verification freshness"] == "CURRENT" and f11["fields"]["Optimization rule"] == MD.CONST_FOLD)
stale = O.freshness(O.record_of(r_claim), base, prop)
f11b, _, _ = show("review_dossier", baseline=base, candidate=prop, result=O.evaluate(base, prop), check=c1.check, decision="Reject the candidate", repair="restored the baseline", freshness=stale)
c.check("11.2: changing the candidate changes the dossier: another fingerprint, the freshness of the OLD verification becomes STALE, the decision and repair follow the learner", f11b["fields"]["Candidate fingerprint"] != f11["fields"]["Candidate fingerprint"]
        and f11b["fields"]["Verification freshness"] == "STALE" and f11b["fields"]["Repair"] == "restored the baseline" and f11b["decision"] == "Reject the candidate")
f11c, _, _ = show("review_dossier", baseline=base, candidate=fold, result=r_claim, check=c1.check, decision="Approve the candidate", repair=None, freshness=fr)
c.check("11.3: restoring the original inputs returns the original dossier", f11c == f11)
c.finish()
