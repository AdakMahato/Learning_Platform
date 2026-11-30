"""Arc 12 stage panels: concept-learning instruments (instance space, hypothesis builder, candidate elimination, Find-S, theory prover, rule compiler, evaluator). Each instrument runs on
any closed-world domain in the picker; the default is the small PLANT domain, not the gate's own domain, so the method is practised on one world and the gate asks about another.
All numbers come from `cc12_model`."""

from __future__ import annotations

import streamlit as st

from components.cognitive_computing import cc12_model as M
from components.cognitive_computing import cc12_scenarios as S
from components.cognitive_computing.cc12_model import Domain
from components.cognitive_computing.cc916_runtime import table

PLANT_LOG = [(S.PLANT.inst("high", "weak", "open"), True), (S.PLANT.inst("low", "strong", "shut"), True), (S.PLANT.inst("low", "strong", "open"), False), (S.PLANT.inst("high", "strong", "open"), False),
             (S.PLANT.inst("high", "weak", "shut"), True)]
assert all(S.PLANT.truth(x) == y for x, y in PLANT_LOG)
LOGS = {"PLANT": PLANT_LOG, "SHUT": S.TRAIN, "GAS": S.GAS_TRAIN}


def domain(ctx, default="PLANT") -> Domain:
    names = list(S.DOMAINS)
    return S.DOMAINS[ctx.select("dom", "World", names, index=names.index(default))]


def fh(h) -> str:
    return M.fmt(h)


def inst_str(x: dict) -> str:
    return "(" + ",".join(x.values()) + ")"


def hyp_builder(ctx, d: Domain, key="h") -> tuple:
    cols = st.columns(len(d.attrs))
    h = tuple(cols[i].selectbox(a, ["?"] + list(d.vals[a]), key=ctx.k(f"{key}_{a}")) for i, a in enumerate(d.attrs))
    ctx._seen(key, h)
    return h


def example_table(d: Domain, log, h=None) -> None:
    rows = []
    for i, (x, y) in enumerate(log, 1):
        r = {"example": f"E{i}", **x, "label": "+" if y else "−"}
        if h is not None:
            cov = d.covers(h, x)
            r["covered"] = "yes" if cov else "no"
            r["classified"] = "correct" if cov == y else "WRONG"
        rows.append(r)
    table(rows)


# ================================================================ Mission 1 ================================================================
def v_card_sort(ctx) -> None:
    st.markdown("Eight incident cards. Sort them by instinct into *shutdown* and *keep running*; nothing is graded and no rule is named.")
    for i, (x, y) in enumerate(S.TRAIN):
        ctx.select(f"c{i}", f"{inst_str(x)}", ["unsure", "shutdown", "keep running"])


def v_instance_space(ctx) -> None:
    d = domain(ctx)
    table([{"attribute": a, "values": ", ".join(d.vals[a]), "count": len(d.vals[a])} for a in d.attrs])
    st.caption(f"{d.name}: the instance space is the product of the value counts; a concept is any subset of it (2^n of them).")


def v_log_counts(ctx) -> None:
    d = domain(ctx)
    log = LOGS[d.name]
    f = ctx.radio("f", "Show", ["all", "positive", "negative"])
    rows = [(x, y) for x, y in log if f == "all" or (f == "positive") == y]
    example_table(d, rows)
    st.caption(f"{len(log)} of {d.n_instances()} instances labelled.")


def v_label_conflict(ctx) -> None:
    st.markdown("A second log, LOG-B, has six records. Look for two records with identical attributes and opposite labels.")
    table([{"record": n, **x, "label": "+" if y else "−"} for n, x, y in S.LOG_B])
    st.caption("No hypothesis language can be consistent with both; the log must be repaired by a supervisor - the arc never silently drops a record.")


def v_leakage(ctx) -> None:
    st.markdown("Candidate features: vib, heat, load, oil, backup, `shutdown_order_issued`, `post_incident_report_code`.")
    st.caption("A feature is *leaky* if it records the label or something that exists only after the decision: it would look perfect and be useless at prediction time.")


def v_label_meaning(ctx) -> None:
    st.markdown("In this arc a label is the supervisors' decision under their written rule (revealed in Mission 5): a *closed world*. Accuracy therefore measures agreement with that rule.")


def v_hyp_space(ctx) -> None:
    d = domain(ctx)
    wild = ctx.checkbox("wild", "Allow '?' (any value)", True)
    n = 1
    for a in d.attrs:
        n *= len(d.vals[a]) + (1 if wild else 0)
    st.markdown(f"{d.name}: {'product of (values + 1)' if wild else 'product of values'} = {n}, plus 1 empty hypothesis = **{n + 1}** (brute-force enumeration gives {len(d.hypotheses()) if wild else d.n_instances() + 1}).")


def v_concept_card(ctx) -> None:
    st.markdown("The card names the target concept, the positive and negative training instances (E-ids) and the hypothesis language. It contains ids only.")
    table([{"id": f"E{i + 1}", "label": "+" if y else "−"} for i, (x, y) in enumerate(S.TRAIN)])


# ================================================================ Mission 2 ================================================================
def v_predict_attrs(ctx) -> None:
    example_table(S.SHUT, S.TRAIN)
    st.caption("Which attributes do you think decide the label? (Recorded, compared with the converged hypothesis later.)")


def v_coverage(ctx) -> None:
    d = domain(ctx)
    h = hyp_builder(ctx, d)
    st.markdown(f"{fh(h)} covers **{d.coverage(h)}** of {d.n_instances()} instances (product of the number of values allowed per attribute).")


def v_consistency(ctx) -> None:
    d = domain(ctx)
    h = hyp_builder(ctx, d)
    example_table(d, LOGS[d.name], h)
    wrong = [i for i, (x, y) in enumerate(LOGS[d.name], 1) if d.covers(h, x) != y]
    st.caption("Consistent: " + ("yes" if not wrong else f"no (wrong on E{', E'.join(map(str, wrong))})"))


def v_generality(ctx) -> None:
    d = domain(ctx)
    st.markdown("h1 ≥ h2 iff h1 covers every instance h2 covers (decided over all instances).")
    h1, h2 = hyp_builder(ctx, d, "a"), hyp_builder(ctx, d, "b")
    st.markdown(f"{fh(h1)} versus {fh(h2)}: **{d.relation(h1, h2)}**")


def v_misclassified(ctx) -> None:
    d = domain(ctx)
    h = hyp_builder(ctx, d)
    log = LOGS[d.name]
    fp = [i for i, (x, y) in enumerate(log, 1) if d.covers(h, x) and not y]
    fn = [i for i, (x, y) in enumerate(log, 1) if not d.covers(h, x) and y]
    example_table(d, log, h)
    st.caption(f"False positives (covered but negative): {fp or 'none'}; false negatives (positive but uncovered): {fn or 'none'}.")


def find_s_stepper(ctx, d: Domain, log) -> tuple:
    k = ctx.slider("k", "Examples processed", 0, len(log), 0, 1)
    h = d.find_s(log[:k])
    st.markdown(f"After {k} example(s): **{fh(h)}**" + ("  (negatives are skipped)" if k and not log[k - 1][1] else ""))
    example_table(d, log[:k])
    return h


def v_find_s_12(ctx) -> None:
    d = domain(ctx)
    find_s_stepper(ctx, d, LOGS[d.name])


def v_find_s_done(ctx) -> None:
    d = domain(ctx)
    h = find_s_stepper(ctx, d, LOGS[d.name])
    st.caption(f"Covers {d.coverage(h)} instances. Find-S never checked the negatives: consistency is a separate test.")


def v_commit_hyp(ctx) -> None:
    d = domain(ctx)
    h = hyp_builder(ctx, d)
    log = LOGS[d.name]
    wrong = [f"E{i}" for i, (x, y) in enumerate(log, 1) if d.covers(h, x) != y]
    st.markdown(f"{fh(h)}: " + ("consistent with the whole log" if not wrong else f"misclassifies {', '.join(wrong)}"))


# ================================================================ Mission 3 ================================================================
def ce_stepper(ctx, d: Domain, log, name="k"):
    k = ctx.slider(name, "Examples applied", 0, len(log), 0, 1)
    vs = d.vs(log[:k])
    S_, G_ = d.boundaries(vs) if vs else ([], [])
    st.markdown(f"|VS| = **{len(vs)}** of {len(d.hypotheses())}; S = {[fh(h) for h in S_]}; G = {[fh(h) for h in G_]}")
    example_table(d, log[:k])
    if not vs and k:
        st.warning("The version space is empty: no conjunctive hypothesis is consistent with these examples.")
    return vs


def v_vs1(ctx) -> None:
    d = domain(ctx)
    ce_stepper(ctx, d, LOGS[d.name])


v_vs_sizes = v_s_boundary = v_g_boundary = v_vs1


def v_vs_members(ctx) -> None:
    d = domain(ctx)
    vs = ce_stepper(ctx, d, LOGS[d.name])
    table([{"hypothesis": fh(h), "covers": d.coverage(h)} for h in vs[:20]])


def v_vote(ctx) -> None:
    d = domain(ctx)
    log = LOGS[d.name]
    vs = d.vs(log[:max(1, len(log) - 1)])
    names = [inst_str(x) for x in d.instances]
    pick = d.instances[names.index(ctx.select("pick", "Unseen instance", names, index=0))]
    p, n = d.votes(vs, pick)
    st.markdown(f"{len(vs)} hypotheses remain; votes for {inst_str(pick)}: {p} positive, {n} negative → **{'decided' if 0 in (p, n) else 'undecided - the data do not choose'}**")


def v_query(ctx) -> None:
    d = domain(ctx)
    log = LOGS[d.name]
    vs = d.vs(log[:max(1, len(log) - 1)])
    q = d.best_query(vs, [x for x, _ in log[:max(1, len(log) - 1)]])
    st.markdown(f"Best query (even split, tie: smallest tuple): **{inst_str(q) if q else 'none - the space has converged'}**" + (f" with split {d.votes(vs, q)}" if q else ""))


def v_converge(ctx) -> None:
    d = domain(ctx)
    vs = ce_stepper(ctx, d, LOGS[d.name])
    if len(vs) == 1:
        st.success(f"Converged: S = G = {fh(vs[0])}; constrained attributes: {[a for a, v in zip(d.attrs, vs[0]) if v != '?']}")


# ================================================================ Mission 4 ================================================================
def v_noise(ctx) -> None:
    d = S.SHUT
    on = st.toggle("Add E6 = (high,hot,heavy,clean,up), labelled negative", False, key=ctx.k("e6"))
    ctx._seen("e6", on)
    log = S.TRAIN + ([(S.E6, False)] if on else [])
    vs = d.vs(log)
    st.markdown(f"|VS| = **{len(vs)}**")
    if not vs:
        st.warning("Empty: inconsistent or unrepresentable. Locate the identical-instance pair and return it to a supervisor.")


def v_bias_collapse(ctx) -> None:
    d = S.SHUT
    on = st.toggle("Use EX7 instead of E5", False, key=ctx.k("ex7"))
    ctx._seen("ex7", on)
    log = S.TRAIN[:4] + ([(S.EX7, True)] if on else [S.TRAIN[4]])
    vs = d.vs(log)
    st.markdown(f"|VS| = **{len(vs)}**; Find-S = {fh(d.find_s(log))}.")
    if not vs:
        st.warning("Empty although no label is wrong: the target is a disjunction (dirty OR hot) and the language only has conjunctions.")


def eval_tool(ctx, d: Domain, preds: dict):
    pick = ctx.radio("pred", "Predictor", list(preds))
    c = M.confusion(d, preds[pick])
    r = M.ratios(*c)
    table([{"TP": c[0], "FP": c[1], "FN": c[2], "TN": c[3], "precision": r["precision"], "recall": r["recall"], "accuracy": r["accuracy"]}])
    return c


def _predictors(d: Domain, log):
    h = (d.vs(log) or [d.find_s(log)])[0]
    pos = [tuple(x.values()) for x, y in log if y]
    return {"converged hypothesis": lambda x: d.covers(h, x), "memoriser": lambda x: tuple(x.values()) in pos, "always negative": lambda x: False}


def v_heldout(ctx) -> None:
    d = domain(ctx)
    eval_tool(ctx, d, _predictors(d, LOGS[d.name]))


v_predictors = v_heldout


def v_error_list(ctx) -> None:
    d = domain(ctx)
    log = LOGS[d.name]
    h = (d.vs(log) or [d.find_s(log)])[0]
    fp = [inst_str(x) for x in d.instances if d.covers(h, x) and not d.truth(x)]
    fn = [inst_str(x) for x in d.instances if d.truth(x) and not d.covers(h, x)]
    st.markdown(f"{d.name}: hypothesis {fh(h)}: {len(fp)} false positive(s), {len(fn)} false negative(s).")
    table([{"error": "false positive", "instance": i} for i in fp] + [{"error": "false negative", "instance": i} for i in fn])


def v_validation(ctx) -> None:
    d = S.SHUT
    cols = st.columns(5)
    x = {a: cols[i].text_input(a, ["high", "hot", "heavy", "dirty", "up"][i], key=ctx.k(f"x_{a}")) for i, a in enumerate(d.attrs)}
    lab = ctx.select("label", "Label", ["True", "False", "maybe"])
    try:
        d.validate_example(x, {"True": True, "False": False}.get(lab, lab))
        st.success("valid example")
    except M.DomainError as e:
        st.warning(f"refused: reason code `{e}`")


def v_bias_statements(ctx) -> None:
    st.markdown("Inductive bias = the assumptions that let a learner generalise beyond its examples. Classify the statements in the gate as an assumption, a consequence, or false.")
    table([{"statement": s} for s in ["the target is a conjunction of attribute constraints", "labels are noise-free", "the examples are representative", "no bias is needed to classify unseen instances", "the bias is correct for Shutdown"]])


def v_counter_report(ctx) -> None:
    d = S.SHUT
    h = d.vs(S.TRAIN)[0]
    c = M.confusion(d, lambda x: d.covers(h, x))
    st.markdown(f"Report skeleton for the converged hypothesis: FP/FN counts and a representational note code are recomputed from the engine (practice: {d.name} FP {c[1]}, FN {c[2]} is the gate's own answer - compute it in the instrument above).")


# ================================================================ Mission 5/6: explanation-based learning ======================================
def v_predict_reason(ctx) -> None:
    st.markdown("E1 = (high, hot, heavy, dirty, up). Tick the observable facts you think explain the shutdown decision.")
    ctx.multiselect("facts", "Facts", ["VibHigh", "HeatHot", "LoadHeavy", "OilDirty"])


def v_theory_stats(ctx) -> None:
    d = S.SHUT
    st.markdown("\n".join(f"- {c}" for c in S.CLAUSE_TEXT))
    st.caption("Heads of clauses are *derived* predicates; facts that can be read from a sensor are *operational*.")


def prover(ctx, d: Domain, x: dict):
    log = []
    p = d.prove(d.goal, x, log)
    if p is None:
        st.warning(f"Unprovable under the theory. Failed clauses (clause, failing leaf): {log}")
        return None
    st.markdown(f"Proof clauses: **{d.clauses_of(p)}**; operational leaves: **{d.leaves(p)}**" + (f"; failed clauses tried first: {log}" if log else ""))
    return p


def instance_picker(ctx, d: Domain):
    names = [inst_str(x) for x in d.instances]
    return d.instances[names.index(ctx.select("inst", "Instance", names, index=len(names) - 1))]


def v_prove(ctx) -> None:
    d = domain(ctx)
    prover(ctx, d, instance_picker(ctx, d))


v_prove_fail = v_prove


def v_proof_count(ctx) -> None:
    d = domain(ctx)
    x = instance_picker(ctx, d)
    st.markdown(f"{inst_str(x)}: **{d.proof_count(d.goal, x)}** distinct proof(s) (the arc uses the first in clause order).")


def v_explain_report(ctx) -> None:
    st.markdown("A report states the clause list, the operational leaves, the assumptions (closed world, first applicable clause) and the limitation. The page checks the clause list against the prover.")
    prover(ctx, S.PLANT, S.PLANT.inst("high", "weak", "open"))


def v_operational(ctx) -> None:
    d = domain(ctx)
    table([{"predicate": f, "observable": "yes (operational)"} for f in d.facts] + [{"predicate": h, "observable": "no (derived)"} for h in sorted({h for h, _ in d.theory})])


def rule_tool(ctx, d: Domain):
    x = instance_picker(ctx, d)
    r = d.rule_of(x)
    if r is None:
        st.warning("No proof, so no rule.")
        return None
    h = d.rule_hypothesis(r)
    st.markdown(f"Rule {d.goal} ← {' ∧ '.join(r)}  as a hypothesis {fh(h)}: covers **{d.coverage(h)}** instances; sound: **{all(d.truth(i) for i in d.instances if d.covers(h, i))}**")
    return r


def v_rule_e1(ctx) -> None:
    rule_tool(ctx, domain(ctx))


v_rule_coverage = v_justified = v_soundness = v_rule_e1


def v_rule_base3(ctx) -> None:
    d = domain(ctx)
    pos = [x for x in d.instances if d.truth(x)]
    rules = []
    for i, x in enumerate(pos):
        r = d.rule_of(x)
        if r not in rules:
            rules.append(r)
    pick = ctx.multiselect("rules", "Rules in the base", [" ∧ ".join(r) for r in rules], [" ∧ ".join(rules[0])])
    chosen = [r for r in rules if " ∧ ".join(r) in pick]
    cov = M.union_coverage(d, chosen)
    c = M.confusion(d, lambda x: any(d.rule_covers(r, x) for r in chosen))
    st.markdown(f"Union of the chosen rules covers **{len(cov)}** instances; TP {c[0]}, FP {c[1]}, FN {c[2]}.")


def v_missing_rule(ctx) -> None:
    d = domain(ctx)
    rules = {r for r in (d.rule_of(x) for x, y in LOGS[d.name] if y) if r is not None}      # a logged positive the theory cannot prove contributes no rule
    miss = [inst_str(x) for x in d.instances if d.truth(x) and not any(d.rule_covers(r, x) for r in rules)]
    if ctx.button("find", "Find uncovered positives"):
        st.markdown(f"Uncovered positives: {miss or 'none'}")


def v_ledger(ctx) -> None:
    d = domain(ctx)
    rules = {d.rule_of(x) for x in d.instances if d.truth(x)}
    table([{"rule": " ∧ ".join(r), "covers": d.coverage(d.rule_hypothesis(r)), "sound": all(d.truth(i) for i in d.instances if d.covers(d.rule_hypothesis(r), i))} for r in sorted(rules)])
    st.caption(f"Union of all rules: {len(M.union_coverage(d, rules))} instances = {sum(d.truth(x) for x in d.instances)} theory positives.")


# ================================================================ Mission 7: comparing learners =================================================
def _both(d: Domain, log):
    h = (d.vs(log) or [d.find_s(log)])[0]
    rules = {r for r in (d.rule_of(x) for x, y in log if y) if r is not None}
    return h, rules


def v_conf_ebl3(ctx) -> None:
    d = domain(ctx)
    h, rules = _both(d, LOGS[d.name])
    c = M.confusion(d, lambda x: any(d.rule_covers(r, x) for r in rules))
    r = M.ratios(*c)
    st.markdown(f"{d.name} rule base from the log's positive proofs: TP {c[0]}, FP {c[1]}, FN {c[2]}, TN {c[3]}; precision {r['precision']:.4f}, recall {r['recall']:.4f}.")


v_ratios = v_conf_ebl3


def v_holdout8(ctx) -> None:
    d = S.SHUT
    h, rules = _both(d, S.TRAIN)
    which = ctx.radio("who", "Learner", ["induced hypothesis", "rule base"])
    ok = [d.truth(x) == (d.covers(h, x) if which.startswith("induced") else any(d.rule_covers(r, x) for r in rules)) for x in S.HO8]
    st.markdown("Held-out set HO8 was never used to build either learner. Practice reading: the table shows the truth under the theory and each learner's call.")
    table([{"instance": inst_str(x), "truth": d.truth(x), "hypothesis": d.covers(h, x), "rule base": any(d.rule_covers(r, x) for r in rules)} for x in S.HO8])
    st.caption(f"Selected learner ({which}) agrees with the truth on {sum(ok)} of 8.")


def v_revised_theory(ctx) -> None:
    drop = ctx.multiselect("drop", "Remove clauses (numbers)", [1, 2, 3, 4, 5], [5])
    d2 = S.SHUT.with_theory(drop)
    _, rules = _both(S.SHUT, S.TRAIN)
    c = M.confusion(d2, lambda x: any(S.SHUT.rule_covers(r, x) for r in rules))
    st.markdown(f"Revised theory has {sum(d2.truth(x) for x in d2.instances)} positives. The (stale) rule base now scores TP {c[0]}, FP {c[1]}, FN {c[2]}, TN {c[3]}.")
    st.caption("Rules are NOT recomputed when the theory changes: they go stale.")


def v_unknown_value(ctx) -> None:
    d = S.SHUT
    unk = ctx.multiselect("unk", "Unknown attributes", list(d.attrs), ["oil"])
    x = {a: (None if a in unk else v) for a, v in zip(d.attrs, ("high", "hot", "heavy", "dirty", "up"))}
    _, rules = _both(d, S.TRAIN)
    firing = [" ∧ ".join(r) for r in rules if d.rule_covers(r, x)]
    st.markdown(f"Instance with unknown {unk}: rules that can fire: {firing or 'none'} → {'positive' if firing else 'no rule applies'}.")


def v_disagree(ctx) -> None:
    d = S.SHUT
    h, rules = _both(d, S.TRAIN)
    if ctx.button("go", "Show disagreements"):
        dis = [x for x in d.instances if d.covers(h, x) != any(d.rule_covers(r, x) for r in rules)]
        table([{"instance": inst_str(x), "truth": d.truth(x), "hypothesis": d.covers(h, x), "rule base": any(d.rule_covers(r, x) for r in rules)} for x in dis])


def v_hygiene(ctx) -> None:
    st.markdown("Procedures to classify as valid, leaking or optimistic: test on HO8; add HO8 positives to the log then re-test; choose a learner by HO8 accuracy then report that accuracy; check a rule on the training log only.")


def v_compare_report(ctx) -> None:
    d = S.SHUT
    h, rules = _both(d, S.TRAIN)
    rows = []
    for name, pred in (("hypothesis", lambda x: d.covers(h, x)), ("rule base", lambda x: any(d.rule_covers(r, x) for r in rules))):
        c = M.confusion(d, pred)
        rows.append({"learner": name, "TP": c[0], "FP": c[1], "FN": c[2], "TN": c[3], **M.ratios(*c)})
    table(rows)


# ================================================================ Mission 8: the GAS world =====================================================
def v_gas_open(ctx) -> None:
    G = S.GAS
    table([{"attribute": a, "values": ", ".join(G.vals[a])} for a in G.attrs])
    example_table(G, S.GAS_TRAIN)
    st.caption("The theory is hidden until the proofs stage.")


def v_gas_vs(ctx) -> None:
    ce_stepper(ctx, S.GAS, S.GAS_TRAIN)


def v_gas_findS(ctx) -> None:
    eval_tool(ctx, S.GAS, {"Find-S": lambda x: S.GAS.covers(S.GAS.find_s(S.GAS_TRAIN), x), "memoriser": lambda x: tuple(x.values()) in [tuple(a.values()) for a, y in S.GAS_TRAIN if y], "always negative": lambda x: False})


def v_gas_proofs(ctx) -> None:
    G = S.GAS
    names = [f"G{i}" for i in range(1, 6)]
    pick = ctx.select("g", "Example", names)
    prover(ctx, G, S.GAS_TRAIN[names.index(pick)][0])


def v_gas_rules(ctx) -> None:
    G = S.GAS
    rules = {G.rule_of(x) for x, y in S.GAS_TRAIN if y}
    if ctx.button("audit", "Run audit"):
        c = M.confusion(G, lambda x: any(G.rule_covers(r, x) for r in rules))
        table([{"rule": " ∧ ".join(r), "covers": G.coverage(G.rule_hypothesis(r)), "sound": all(G.truth(i) for i in G.instances if G.covers(G.rule_hypothesis(r), i))} for r in sorted(rules)])
        st.markdown(f"Union TP {c[0]}, FP {c[1]}, FN {c[2]}, TN {c[3]}.")


def v_gas_rule4(ctx) -> None:
    ctx.multiselect("leaves", "Leaves", list(S.GAS.facts))
    st.caption("Prove the uncovered positive with the prover, then compile its leaves into a rule.")


def v_gas_compare(ctx) -> None:
    G = S.GAS
    rules3 = {G.rule_of(x) for x, y in S.GAS_TRAIN if y}
    rows = []
    for name, pred in (("Find-S", lambda x: G.covers(G.find_s(S.GAS_TRAIN), x)), ("three-rule base", lambda x: any(G.rule_covers(r, x) for r in rules3))):
        c = M.confusion(G, pred)
        rows.append({"learner": name, **M.ratios(*c)})
    table(rows)


def v_commit(ctx) -> None:
    jr = ctx.api.state.get_journal()
    G = S.GAS
    rules = {G.rule_of(x) for x in G.instances if G.truth(x)}
    st.markdown(f"Preview: {len(rules)} sound rules cover all {sum(G.truth(x) for x in G.instances)} positives of {G.n_instances()}; induction alone empties the version space at G5.")
    table(ctx.api.base.check_rows(jr))
    if ctx.api.journal.gate_passed(jr, "m8_commit"):
        ctx.api.base.artifact_panel(ctx.iid, "cc12_explainable_rule_labbook.json")
