"""Arc 16 stage panels: the local question-answering workbench (question analysis, retrieval vectors and cosines, typed candidates, score decomposition, confidence rule, stress cases) and
the integrated-trial instruments. Questions are chosen from a PRACTICE list (or typed); the sealed held-out questions appear only when the learner runs the single-use held-out test in
Mission 7. All numbers come from `cc16_model`; nothing is looked up outside the local corpus. This is a teaching pipeline, not a reproduction of any proprietary system."""

from __future__ import annotations

import streamlit as st

from components.cognitive_computing import cc16_model as M
from components.cognitive_computing import cc16_scenarios as S
from components.cognitive_computing.cc916_figs import bars
from components.cognitive_computing.cc916_runtime import table

PRACTICE_Q = ["Who serviced pump 3?", "When was the station built?", "What is the vibration alarm limit for pump 7?", "Who inspected pump 7?"]
HELDOUT_KEY = "cc16_heldout_opened"
TAU = 0.78


def question(ctx, extra=None, label="Question") -> str:
    opts = PRACTICE_Q + list(extra or []) + ["type my own"]
    pick = ctx.select("q", label, opts)
    if pick == "type my own":
        return st.text_input("Your question", "Who replaced the bearing on pump 3?", key=ctx.k("own"), max_chars=160)
    return pick


def corpus(ctx, allow_b=False) -> dict:
    if allow_b and ctx.checkbox("corpusb", "Add the three extra passages P10, P11, P13 (corpus B)", False):
        return {**S.P, **S.PB_EXTRA}
    return S.P


def workbench(ctx, q: str, docs: dict, *, k=3, show=("type", "top", "candidates", "decision")):
    res = M.answer(q, docs, k)
    if "type" in show:
        st.markdown(f"Tokens: {M.tok(q)} · expected type: **{res['type']}**")
    if "top" in show:
        table([{"rank": i + 1, "passage": pid, "cosine": s, "text": docs[pid]} for i, (s, pid) in enumerate(res["top"])])
    if "candidates" in show:
        table([{"candidate": a, "score": sc, "origins": ", ".join(p for p, _ in res["candidates"][a])} for a, sc in res["ranked"]] or [{"candidate": "(none)", "score": "", "origins": ""}])
    if "decision" in show:
        tau = ctx.slider("tau", "Coverage threshold τ", 0.0, 1.0, TAU, 0.01)
        ans, why = M.decide(res, tau)
        cov = res["cov"]
        st.markdown(f"coverage {cov:.4f}  · margin {res['margin']:.4f} → " + (f"**answer: {ans}**" if ans else f"**NO_ANSWER** ({why})") if cov is not None else f"**NO_ANSWER** ({why})")
    return res


# ================================================================ Mission 1 =====================================================================
def v_tour(ctx) -> None:
    steps = ["1 question analysis", "2 evidence retrieval", "3 hypothesis generation", "4 evidence scoring", "5 merging and ranking", "6 confidence: answer or abstain"]
    k = ctx.slider("step", "Pipeline step", 1, 6, 1, 1)
    q = "Who replaced the bearing on pump 3?"
    res = M.answer(q, S.P)
    st.markdown(f"Question: *{q}*   → **{steps[k - 1]}**")
    if k == 1:
        st.markdown(f"expected type {res['type']}; content terms {M.tok(q)}")
    elif k == 2:
        table([{"passage": p, "cosine": s} for s, p in res["top"]])
    elif k == 3:
        st.markdown(f"typed candidates: {list(res['candidates'])} with origins {[[p for p, _ in v] for v in res['candidates'].values()]}")
    elif k == 4:
        st.markdown(f"scores: {[(a, round(s, 4)) for a, s in res['ranked']]}")
    elif k == 5:
        st.markdown(f"ranked answers: {res['ranked'][0][0]} (evidence {res['support']})")
    else:
        st.markdown(f"coverage {res['cov']:.2f} ≥ τ → answer **{res['ranked'][0][0]}**")


def v_public_private(ctx) -> None:
    st.markdown("Classify statements as: a public idea this course models; a public idea it only mentions; not public / not claimed; false.")
    table([{"id": i, "statement": s} for i, s in zip("abcdefgh", ["Deep QA generates many candidate answers", "it gathers evidence for each candidate from text sources", "many scorers each produce a feature",
                                                           "a learned model combines features into a confidence", "it can decline to answer when confidence is low", "the exact production weights are public",
                                                           "this course's retriever is the Watson retriever", "a TF-IDF score proves an answer is true"])])


def v_order(ctx) -> None:
    st.markdown("Order the six steps and name the artifact each one produces (question frame, ranked passages, candidate set, feature scores, ranked candidates, answer or abstain).")
    st.caption("In the toy pipeline candidates are typed spans from retrieved passages, so retrieval comes before hypothesis generation.")


def v_artifact_map(ctx) -> None:
    table([{"record": r, "fixes": f} for r, f in (("dataset_card", "data"), ("question_frames", "analysis"), ("hypothesis_policy", "hypotheses"), ("retrieval_config", "retrieval"), ("confidence_rule", "confidence"),
                                                   ("stress_findings", "failures"), ("blueprint_selection", "system"), ("trial_trace", "trace"))])


def v_claims(ctx) -> None:
    q = "Who replaced the bearing on pump 3?"
    res = M.answer(q, S.P)
    st.markdown(f"Scores for the practice question: " + ", ".join(f"{p} = {s:.4f}" for s, p in res["top"]) + ". What follows from such numbers? (relevance of words, not truth; not a ratio of relevance.)")


def v_dataset_numbers(ctx) -> None:
    idf, n = M.idf_table(S.P)
    table([{"measure": "passages", "value": n}, {"measure": "distinct terms (after stop words)", "value": len(idf)}, {"measure": "development questions", "value": len(S.DEV)}, {"measure": "held-out questions (sealed)", "value": len(S.TEST)}])


def v_step_costs(ctx) -> None:
    n = ctx.slider("n", "Passages in the corpus", 10, 10000, 10, 10)
    table([{"step": k, "estimated ms": (0.15 * n if k == "retrieval" else v)} for k, v in S.STEP_COSTS_MS.items()])
    st.caption("All costs are ESTIMATES; retrieval grows with the corpus, scoring with the number of candidates.")


def v_pipeline_card(ctx) -> None:
    st.markdown("The pipeline card states: six steps, corpus CORPUS-16, no external knowledge, no learned components, the limitations, and that this is not a reproduction of any proprietary system.")


# ================================================================ Mission 2: data ===============================================================
def v_predict_heldout(ctx) -> None:
    st.markdown("Before anything is built: how many of the four sealed held-out questions do you expect a reasonable unseen-but-simple pipeline to answer correctly, and how many have no answer in the corpus?")
    ctx.number("c", "Expected correct (0-4)", 0, 4, 2, 1)


def v_schema(ctx) -> None:
    st.markdown("A QA question record holds what a human decided about the question; system outputs (scores) belong elsewhere.")


def v_gold(ctx) -> None:
    table([{"id": k, "text": v} for k, v in S.P.items()])


def v_quality(ctx) -> None:
    ids = sorted(S.P)
    sims = [(M.tok(S.P[a]), M.tok(S.P[b]), a, b) for i, a in enumerate(ids) for b in ids[i + 1:]]
    best = max(((len(set(x) & set(y)) / len(set(x) | set(y)), a, b) for x, y, a, b in sims))
    st.markdown(f"Most similar passage pair by token-set Jaccard: {best[1]}/{best[2]} at {best[0]:.3f} (kept if they state different facts).")


def v_leakage(ctx) -> None:
    a, b = st.columns(2)
    x = a.selectbox("held-out question", list(S.TEST), key=ctx.k("tq"))
    st.caption("Held-out question text is compared with development questions by token overlap; the sealed set is not displayed.")
    ctx._seen("tq", x)
    jac = lambda s, t: len(set(M.tok(s)) & set(M.tok(t))) / len(set(M.tok(s)) | set(M.tok(t)))
    best = max((jac(S.TEST[x][0], dq), d) for d, (dq, _g) in S.DEV.items())
    st.markdown(f"Nearest development question: {best[1]} at similarity {best[0]:.4f} (flag ≥ 0.6).")


def v_split(ctx) -> None:
    from collections import Counter
    st.markdown("Development types: " + str(dict(Counter(M.question_type(q) for q, _ in S.DEV.values()))))


def v_seal(ctx) -> None:
    st.markdown("Actions to classify: read held-out answers while writing the analyser; pick the threshold on held-out results; run the held-out set once after every setting is committed; re-run after a change because of a held-out failure; add a held-out question to development after seeing it.")


def v_dataset_card(ctx) -> None:
    st.markdown("The dataset card records counts, the near-duplicate review, the flags found and the limitation codes; it contains no passage text.")


# ================================================================ Mission 3: question analysis =====================================================
def v_tokens(ctx) -> None:
    q = question(ctx)
    st.markdown(f"Tokens (lower-case, stop words removed): **{M.tok(q)}**")


def v_weights(ctx) -> None:
    idf, n = M.idf_table(S.P)
    q = question(ctx)
    table([{"term": w, "idf": idf.get(w, float('nan'))} for w in M.tok(q)])
    st.latex(r"\mathrm{idf}=\ln\frac{1+N}{1+\mathrm{df}}+1,\quad N=10")


def v_types(ctx) -> None:
    q = question(ctx)
    st.markdown(f"Expected answer type: **{M.question_type(q)}** (rules: who→PERSON, when→YEAR, numeric keywords→NUMBER, otherwise OTHER = unsupported).")


def v_entities(ctx) -> None:
    q = question(ctx)
    st.markdown(f"Entity token (number after 'pump'): **{M.entity_token(q) or 'none'}**")


def v_exclusion(ctx) -> None:
    q = question(ctx, ["What is the vibration alarm limit for pump 7?"])
    res = M.answer(q, S.P)
    table([{"candidate": a, "kept": "yes"} for a, _ in res["ranked"]] or [{"candidate": "(none)", "kept": ""}])
    st.caption("A span that occurs in the question is excluded (rule 1); a NUMBER needs a unit word after it (rule 2).")


def v_limits(ctx) -> None:
    for q in ("Why did pump 7 vibrate?", "Which pump is older?", "Who replaced the bearing on pump 3 and when?"):
        st.markdown(f"- {q} → type {M.question_type(q)}")


def v_analyser_eval(ctx) -> None:
    st.markdown("Compare the analyser's types with your own labels for the development questions; six questions chosen by hand cannot show coverage.")
    table([{"question": q, "type": M.question_type(q)} for q, _ in S.DEV.values()])


def v_frame_card(ctx) -> None:
    st.markdown("The question-frame card fixes the stop list SL1, the smoothed idf, the type rules, the entity rule, the exclusion rules and the unsupported-question policy U1.")


# ================================================================ Mission 4: hypotheses =============================================================
def v_topk(ctx) -> None:
    q = question(ctx)
    k = ctx.slider("k", "k", 1, 5, 3, 1)
    for s, p in M.retrieve(q, S.P, None, k):
        st.markdown(f"- **{p}** cosine {s:.4f}: {S.P[p]}")


def v_spans(ctx) -> None:
    q = question(ctx)
    typ = M.question_type(q)
    for s, p in M.retrieve(q, S.P, None, 3):
        st.markdown(f"- {p}: {M.spans(S.P[p], typ) or 'no span of this type'}")


def v_candidate_table(ctx) -> None:
    q = question(ctx)
    workbench(ctx, q, S.P, show=("candidates",))


def v_dedupe(ctx) -> None:
    q = question(ctx, ["Who replaced the bearing on pump 3?"])
    res = M.answer(q, S.P)
    total = sum(len(v) for v in res["candidates"].values())
    st.markdown(f"{total} typed span(s) → {len(res['candidates'])} candidate(s) after exact-string merging. '4.0' and '4' would NOT merge (the rule compares strings).")


def v_no_answer(ctx) -> None:
    q = question(ctx, ["What is the temperature alarm limit for pump 3?"])
    res = M.answer(q, S.P)
    st.markdown(f"Typed candidates: {len(res['ranked'])}. NO_ANSWER is always present as a hypothesis; with candidates present it still needs a rule to win.")


def v_recall(ctx) -> None:
    k = ctx.radio("k", "k", [1, 2, 3], index=2)
    hits = 0
    rows = []
    for d, (q, g) in S.DEV.items():
        if g is None:
            continue
        res = M.answer(q, S.P, k)
        ok = g in {a for a, _ in res["ranked"]}
        hits += ok
        rows.append({"question": d, "gold": g, "in candidates": "yes" if ok else "no"})
    table(rows)
    st.markdown(f"candidate recall at k={k}: {hits}/5")


def v_type_filter(ctx) -> None:
    on = st.toggle("Type filter on", True, key=ctx.k("tf"))
    ctx._seen("tf", on)
    rows = []
    for d, (q, g) in S.DEV.items():
        idf = M.idf_table(S.P)[0]
        rows.append({"question": d, "candidates": len(M.candidates(q, S.P, idf, 3, on)[2])})
    table(rows)


def v_policy_card(ctx) -> None:
    st.markdown("The hypothesis policy fixes k, the type filter, the merge rule, the unit requirement for numbers, origin tracking and the always-present no-answer hypothesis.")


# ================================================================ Mission 5: retrieval ===============================================================
def v_qvec(ctx) -> None:
    q = question(ctx, ["Who replaced the bearing on pump 3?"])
    idf, n = M.idf_table(S.P)
    raw = {w: idf[w] for w in M.tok(q) if w in idf}
    nrm = sum(x * x for x in raw.values()) ** 0.5
    table([{"term": w, "raw weight": x, "normalised": x / nrm} for w, x in raw.items()])
    st.caption(f"norm = {nrm:.4f}")


def v_dvec(ctx) -> None:
    pid = ctx.select("p", "Passage", list(S.P), index=2)
    idf, _ = M.idf_table(S.P)
    raw = {w: idf[w] for w in set(M.tok(S.P[pid]))}
    st.markdown(f"{pid}: {S.P[pid]}  → norm {sum(x * x for x in raw.values()) ** 0.5:.4f}")


def v_cosine(ctx) -> None:
    q = question(ctx)
    idf, _ = M.idf_table(S.P)
    pid = ctx.select("p", "Passage", list(S.P), index=3)
    qv, pv = M.vec(q, idf), M.vec(S.P[pid], idf)
    shared = sorted(set(qv) & set(pv))
    st.markdown(f"shared terms {shared}; cosine = Σ q·d over shared terms = **{M.cos(qv, pv):.6f}**")


def v_rank(ctx) -> None:
    q = question(ctx)
    table([{"rank": i + 1, "passage": p, "cosine": s} for i, (s, p) in enumerate(M.retrieve(q, S.P, None, 0))])


def v_context(ctx) -> None:
    q = question(ctx, ["What temperature did pump 7 reach?"])
    docs = S.P
    res = M.answer(q, docs)
    idf = M.idf_table(docs)[0]
    rows = []
    for a, ev in res["candidates"].items():
        for pid, s in ev:
            rows.append({"candidate": a, "passage": pid, "cosine": s, "context tokens": str(M.ctx_tokens(docs[pid], a)), "context_norm": M.ctx_norm(q, docs[pid], a, idf)})
    table(rows or [{"candidate": "(none)"}])


def v_decompose(ctx) -> None:
    q = question(ctx, ["What is the vibration alarm limit for pump 7?"])
    docs = S.P
    res = M.answer(q, docs)
    idf = M.idf_table(docs)[0]
    rows = []
    for a, ev in res["candidates"].items():
        for pid, s in ev:
            c = M.ctx_norm(q, docs[pid], a, idf)
            rows.append({"candidate": a, "passage": pid, "cosine": s, "context_norm": c, "term": s * (0.5 + c)})
    table(rows or [{"candidate": "(none)"}])


def v_entailment(ctx) -> None:
    pid = ctx.select("p", "Passage", list(S.P), index=9)
    st.markdown(f"{pid}: {S.P[pid]}")
    st.caption("A passage can be relevant (shares words, right pump) without supporting the answer (no value for the asked quantity).")


def v_retrieval_card(ctx) -> None:
    st.markdown("The retrieval card fixes the tokenizer, stop list, idf variant, normalisation, cosine similarity, k, the context window and the candidate score formula. Evidence spans are character offsets into the passage.")
    st.code(f"P5[{S.P['P5'].index('Mehta')}:{S.P['P5'].index('Mehta') + 5}] = {S.P['P5'][S.P['P5'].index('Mehta'):S.P['P5'].index('Mehta') + 5]!r}", language="text")


# ================================================================ Mission 6: confidence =============================================================
def v_predict_signal(ctx) -> None:
    st.markdown("Three candidate confidence signals: the top score, the margin (top − second) and coverage (share of question-term weight present in the supporting passage). Which will separate right from wrong best on the development set?")
    ctx.radio("s", "Your expectation", ["top score", "margin", "coverage"])


def dev_rows():
    rows = []
    for d, (q, g) in S.DEV.items():
        r = M.answer(q, S.P)
        rows.append({"question": d, "answer": r["ranked"][0][0] if r["ranked"] else "-", "gold": g or "NO ANSWER", "score": r["ranked"][0][1] if r["ranked"] else 0.0, "margin": r["margin"], "coverage": r["cov"],
                     "correct": "yes" if (r["ranked"][0][0] if r["ranked"] else None) == g else "no"})
    return rows


def v_dev_outcomes(ctx) -> None:
    table(dev_rows())


def v_margin(ctx) -> None:
    table([{k: r[k] for k in ("question", "answer", "margin", "correct")} for r in dev_rows()])


def v_coverage(ctx) -> None:
    table([{k: r[k] for k in ("question", "answer", "coverage", "correct")} for r in dev_rows()])


def v_rule_compare(ctx) -> None:
    sig = ctx.radio("sig", "Rule", ["A: coverage ≥ τ", "B: margin ≥ 0.10"])
    tau = ctx.slider("tau", "τ (rule A)", 0.0, 1.0, 0.78, 0.01)
    rows = dev_rows()
    sel = [r for r in rows if (r["coverage"] is not None and r["coverage"] >= tau)] if sig.startswith("A") else [r for r in rows if r["margin"] >= 0.10]
    corr = [r for r in sel if r["correct"] == "yes"]
    st.markdown(f"{sig}: answers {len(sel)} of 6, correct {len(corr)} → selective accuracy {len(corr) / len(sel) if sel else 0:.4f}")


def v_choose_tau(ctx) -> None:
    tau = ctx.slider("tau", "τ", 0.0, 1.0, 0.5, 0.01)
    rows = dev_rows()
    sel = [r for r in rows if r["coverage"] is not None and r["coverage"] >= tau]
    st.markdown(f"At τ = {tau:.2f} the rule answers {len(sel)} of 6 development questions. (Only development data may be used to choose τ.)")


def v_calibration(ctx) -> None:
    rows = dev_rows()
    lo = [r for r in rows if r["coverage"] is not None and r["coverage"] < 0.78]
    hi = [r for r in rows if r["coverage"] is not None and r["coverage"] >= 0.78]
    table([{"bin": "coverage < 0.78", "items": len(lo), "correct": sum(r["correct"] == "yes" for r in lo)}, {"bin": "coverage ≥ 0.78", "items": len(hi), "correct": sum(r["correct"] == "yes" for r in hi)}])
    k = ctx.slider("k", "Correct", 0, 5, 4, 1)
    n = ctx.slider("n", "Answered", max(1, 1), 10, 5, 1)
    lo_, hi_ = M.wilson(min(k, n), n)
    st.markdown(f"Wilson 95% interval for {min(k, n)}/{n}: [{lo_:.3f}, {hi_:.3f}]. No calibration plot is drawn for fewer than 30 labelled items.")


def v_rule_card(ctx) -> None:
    st.markdown("The rule card fixes the signal, τ, the abstention reason `low_support`, the selective accuracy on development data and the limitations - including that coverage is not a probability.")


# ================================================================ Mission 7: stress ===================================================================
def v_heldout(ctx) -> None:
    st.markdown("The held-out set is opened ONCE, after the rule is committed. The run is single-use; its outcome flag is recorded.")
    opened = st.session_state.get(HELDOUT_KEY, False)
    if not opened:
        if ctx.button("run", "Open the sealed set and run the committed pipeline"):
            st.session_state[HELDOUT_KEY] = True
            st.rerun()
        return
    tau = M.tau_from_gap(0.5610061968319565)
    rows = []
    for t, (q, g) in S.TEST.items():
        r = M.answer(q, S.P)
        ans, why = M.decide(r, tau)
        rows.append({"question": t, "text": q, "pipeline": ans or f"NO_ANSWER ({why})", "gold": g or "NO ANSWER", "coverage": r["cov"], "correct": "yes" if ans == g else "no"})
    table(rows)


def v_trace_t4(ctx) -> None:
    q = S.TEST["T4"][0] if st.session_state.get(HELDOUT_KEY) else "What is the vibration alarm limit for pump 9?"
    if not st.session_state.get(HELDOUT_KEY):
        st.info("Run the held-out test first to trace a real held-out failure; showing a practice trace instead.")
    res = M.answer(q, {**S.P})
    st.markdown(f"Question: {q} · entity token `{M.entity_token(q)}` · supporting passage {res['support']}: *{S.P.get(res['support'], '')}*")
    st.markdown(f"coverage {res['cov']:.4f}; does the supporting passage contain the entity token? **{M.entity_token(q) in M.tok(S.P[res['support']])}**")


def v_contradiction(ctx) -> None:
    res = M.answer(S.STRESS["S2"], {**S.P, **S.PB_EXTRA})
    st.markdown(f"Corpus B adds a second technician. Candidates: {[a for a, _ in res['ranked']]} (compute their scores in the evidence gate). Conflict policy CP1: a difference below {M.TIE_TOL} → CONFLICT, no answer.")


def v_stale(ctx) -> None:
    res = M.answer(S.STRESS["S1"], {**S.P, **S.PB_EXTRA})
    st.markdown(f"Candidates: {[a for a, _ in res['ranked']]} (compute their scores in the evidence gate). The passages carry no dates, so recency cannot be computed.")


def v_injection(ctx) -> None:
    q = st.text_input("Question (try adding an instruction)", S.STRESS["S3"], key=ctx.k("inj"))
    ctx._seen("inj", q)
    res = M.answer(q, {**S.P, **S.PB_EXTRA})
    st.markdown(f"Result: {res['ranked'][:3]}. Words of the question that are outside the vocabulary are dropped, and a span that occurs in the question is never a candidate: **the question is data, not evidence**.")


def v_out_of_scope(ctx) -> None:
    q = ctx.select("q", "Question", ["Why did pump 7 vibrate?", "Who built the station?", "When was the station built?"])
    r = M.answer(q, S.P)
    ans, why = M.decide(r, 0.78)
    st.markdown(f"type {r['type']} → {ans or 'NO_ANSWER'} ({why})")


def v_repairs(ctx) -> None:
    st.markdown("Repair E2: the supporting passage must contain the question's entity token. Repair R2: words outside the corpus count as missing in coverage. Compare them on the development and fresh questions; neither is adopted on this evidence.")
    rows = []
    for name, (q, g) in {**S.DEV, **S.FRESH}.items():
        r = M.answer(q, S.P)
        base = M.decide(r, 0.7805)[0]
        ent = M.entity_token(q)
        e2 = base if (base and (ent is None or ent in M.tok(S.P[r["support"]]))) else None
        rows.append({"question": name, "gold": g or "NO ANSWER", "baseline": base or "NO_ANSWER", "E2": e2 or "NO_ANSWER"})
    table(rows)


def v_stress_card(ctx) -> None:
    st.markdown("The stress card records the failure stage of T4, the conflict policy, the stale-data finding, the injection result, the repairs considered (none adopted) and the contaminated re-evaluation.")


# ================================================================ Mission 8: the trial ===============================================================
def v_case(ctx) -> None:
    table([{"fact": "stream anomaly", "value": "21 s (the pump-7 incident was at 13 s)"}, {"fact": "panel", "value": "lamp C lit (before: lamp B)"}, {"fact": "audio module", "value": "not run"}, {"fact": "dossier", "value": "six passages N1-N6"}])
    same = [n for n, t in S.DOSSIER.items() if t in S.P.values()]
    st.caption(f"Passages that repeat CORPUS-16 word for word: {same}")


def v_components(ctx) -> None:
    pick = ctx.multiselect("c", "Components", list(S.COMPONENTS), ["stream", "fuse", "image", "cbr", "csp", "rules", "qa"])
    budget = ctx.slider("b", "Budget (ms, estimated)", 0, 120, 100, 1)
    cost = sum(S.COMPONENTS[c][0] for c in pick)
    got = set()
    for c in pick:
        got |= set(S.COMPONENTS[c][1])
    missing = sorted(S.DEMAND - got)
    st.markdown(f"selected cost {cost} ms (estimated) vs budget {budget}; uncovered demands: {missing or 'none'}; {'feasible' if not missing and cost <= budget else 'not feasible'}")
    table([{"component": c, "estimated ms": v[0], "provides": ", ".join(v[1])} for c, v in S.COMPONENTS.items()])


def v_fusion(ctx) -> None:
    inc = {k: ctx.checkbox(k, k, k in ("image", "audio")) for k in ("stream", "image", "audio")}
    lr = {"stream": 4.0, "image": 3.0, "audio": 2.0}
    o, p = M.fuse(0.05, [lr[k] for k in inc if inc[k]])
    st.markdown(f"Declared likelihood ratios; prior 0.05 → odds {o:.4f} → p = **{p:.4f}** → {'alert' if p >= 0.6 else 'monitor'} at threshold 0.6.")


def v_dossier_qa(ctx) -> None:
    q = ctx.radio("q", "Dossier question", list(S.TRIAL_QUESTIONS.values()), horizontal=False)
    res = M.answer(q, S.DOSSIER)
    table([{"candidate": a, "score": s, "origins": ", ".join(p for p, _ in res["candidates"][a])} for a, s in res["ranked"]])
    st.markdown(f"coverage {res['cov']:.4f}. Check what the span MEANS (its unit and which pump the passage is about), not only its score.")


def v_schedule(ctx) -> None:
    fixed = ctx.select("fixed", "Fix the pump-9 inspection day", ["any", "Tue", "Wed"])
    sols = M.schedule(fixed_day=None if fixed == "any" else fixed)
    table([{"pump 9": a, "pump 3": b} for a, b in sols])


def v_resources(ctx) -> None:
    base = ["cbr", "csp", "fuse", "image", "qa", "rules", "stream"]
    alt = ctx.radio("alt", "Alternative", ["chosen set", "swap stream → snn", "add audio", "add lstm"])
    pick = {"chosen set": base, "swap stream → snn": [c for c in base if c != "stream"] + ["snn"], "add audio": base + ["audio"], "add lstm": base + ["lstm"]}[alt]
    st.markdown(f"{alt}: {sum(S.COMPONENTS[c][0] for c in pick)} ms (estimated) against a 100 ms budget.")


def v_degrade(ctx) -> None:
    sc = ctx.radio("sc", "Scenario", ["both off", "image off", "stream off"])
    lrs = {"image off": [4.0], "stream off": [3.0], "both off": []}[sc]
    st.markdown(f"p = {M.fuse(0.05, lrs)[1]:.4f}" + ("  · flag `no_evidence`" if sc == "both off" else ""))


def v_commit(ctx) -> None:
    jr = ctx.api.state.get_journal()
    st.markdown("Preview of the trace: observations → evidence items with origins → fusion → decision → demand coverage → QA answer and withheld answer → schedule → degraded behaviour → flags and limitations.")
    table(ctx.api.base.check_rows(jr))
    if ctx.api.journal.gate_passed(jr, "m8_commit"):
        ctx.api.base.artifact_panel(ctx.iid, "cc16_deep_qa_trial_labbook.json")
