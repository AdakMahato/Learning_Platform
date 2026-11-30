"""Arc 14 stage panels: language-workflow instruments (cleaning counts, extraction highlighter, sentiment scorer, TF-IDF/centroid/MMR/TextRank summariser, template generator with
evidence links, story player). Each tool runs on a document picker whose default is a short PRACTICE report; the held-out report R15 is offered only in Mission 8. All numbers come from
`cc14_model` (NumPy + `re`)."""

from __future__ import annotations

import numpy as np
import streamlit as st

from components.cognitive_computing import cc14_model as M
from components.cognitive_computing import cc14_scenarios as S
from components.cognitive_computing.cc916_figs import bars
from components.cognitive_computing.cc916_runtime import table

PRACTICE = [
    "At 14:10 operator Das noticed a leak near the vent of pump 3.",
    "The pressure gauge read high and the alarm sounded at 14:12.",
    "Technician Rao closed the vent at 14:20 and the leak stopped.",
    "The pump is stable now and the repair was successful.",
]
DOCS_EARLY = {"practice report": PRACTICE, "R14": S.R14}
DOCS_ALL = {**DOCS_EARLY, "R15 (held-out)": S.R15}


def doc(ctx, held_out=False, default="practice report") -> list[str]:
    docs = DOCS_ALL if held_out else DOCS_EARLY
    pick = ctx.select("doc", "Document", list(docs), index=list(docs).index(default) if default in docs else 0)
    d = docs[pick]
    with st.expander("Show the document", expanded=False):
        for i, s in enumerate(d, 1):
            st.markdown(f"**{i}.** {s}")
    return d


def hl(s: str, spans) -> str:
    out, last = [], 0
    for text, a, b in sorted(spans, key=lambda x: x[1]):
        if a < last:
            continue
        out.append(s[last:a] + f"**[{s[a:b]}]**")
        last = b
    return "".join(out) + s[last:]


# ================================================================ Mission 1 =====================================================================
def v_raw_vs_clean(ctx) -> None:
    d = doc(ctx)
    lower = ctx.checkbox("lower", "Lower-case", True)
    punct = ctx.checkbox("punct", "Strip punctuation", True)
    stop = ctx.checkbox("stop", "Remove stop words", False)
    s = d[0]
    t = s.lower() if lower else s
    if punct:
        t = " ".join(M.words(t)) if lower else " ".join(w for w in s.replace(",", " ").replace(".", " ").split())
    if stop:
        t = " ".join(w for w in t.split() if w.lower() not in S.STOP)
    st.markdown(f"Raw: {s}\n\nCleaned: **{t}**")
    st.caption("Cleaning is a choice with consequences (see the loss stage): lower-casing hides capitals, stripping punctuation hides colons.")


def v_counts(ctx) -> None:
    d = doc(ctx)
    table([{"measure": "sentences", "value": len(d)}, {"measure": "whitespace words", "value": sum(len(s.split()) for s in d)}, {"measure": "alphabetic tokens", "value": sum(len(M.alpha_tokens(s)) for s in d)},
           {"measure": "content tokens (after stop list)", "value": sum(len(M.content_tokens(s)) for s in d)}])


def v_loss(ctx) -> None:
    d = doc(ctx)
    raw_people = sum(len(M.extract(s)["person"]) for s in d)
    lower_people = sum(len(M.PERSON_RE.findall(s.lower())) for s in d)
    alpha_times = sum(len(M.TIME_RE.findall(" ".join(M.alpha_tokens(s)))) for s in d)
    table([{"representation": "raw text", "persons found": raw_people, "times found": sum(len(M.extract(s)['time']) for s in d)},
           {"representation": "lower-cased", "persons found": lower_people, "times found": sum(len(M.TIME_RE.findall(s.lower())) for s in d)},
           {"representation": "letters only", "persons found": "-", "times found": alpha_times}])
    st.caption("Information that a cleaning step removes cannot be recovered by a later step.")


def v_vocab(ctx) -> None:
    d = doc(ctx)
    stop = ctx.radio("stop", "Stop list", ["none", "STOP-1"], index=1)
    toks = [w for s in d for w in M.alpha_tokens(s)]
    if stop == "STOP-1":
        toks = [w for w in toks if w not in S.STOP]
    st.markdown(f"{len(toks)} tokens, **{len(set(toks))}** distinct terms with stop list {stop}.")


def v_stage_order(ctx) -> None:
    st.markdown("Stages: normalise (text→text), split (text→sentences), tokenise (sentences→tokens), extract (sentences→records), sentiment (tokens→scores), tfidf (tokens→matrix), rank (matrix→scores), select (scores→summary).")
    st.caption("A stage may run only after its input exists: tokenise needs split; tfidf needs tokenise; rank needs tfidf; select needs rank.")


def v_record(ctx) -> None:
    d = doc(ctx)
    i = ctx.slider("i", "Sentence number", 1, len(d), 1, 1) - 1
    s = d[i]
    e = M.extract(s)
    st.markdown(s)
    table([{"representation": "alphabetic tokens", "value": len(M.alpha_tokens(s))}, {"representation": "content tokens", "value": len(M.content_tokens(s))},
           {"representation": "extracted", "value": str({k: [x[0] for x in v] for k, v in e.items() if v})}, {"representation": "sentiment", "value": M.sentence_score(s)[0]}])


def v_repro(ctx) -> None:
    d = doc(ctx)
    a = M.tfidf(d)[0]
    b = M.tfidf(d)[0]
    st.markdown(f"Two runs of the vocabulary builder give identical lists: **{a == b}**. No randomness is used anywhere in this arc.")


def v_workflow_card(ctx) -> None:
    st.markdown("The workflow card records ids and numbers only: stop list STOP-1, lexicon LEX-1, TF-IDF settings (norm, idf, tf), summary length k, redundancy λ and the sentiment threshold. It stores no text.")


# ================================================================ Mission 2: extraction =====================================================
def v_predict_fields(ctx) -> None:
    st.markdown(f"Sentence: *{S.R14[0]}*")
    ctx.multiselect("fields", "Which fields could a program read out of this sentence?", ["time", "person", "device", "incident", "action", "mood", "cause"])


def extraction_tool(ctx, keys, held_out=False):
    d = doc(ctx, held_out)
    rows, tot = [], {k: 0 for k in keys}
    for i, s in enumerate(d, 1):
        e = M.extract(s)
        spans = [x for k in keys for x in e[k]]
        for k in keys:
            tot[k] += len(e[k])
        if spans:
            st.markdown(f"{i}. " + hl(s, spans))
        rows.append({"sentence": i, **{k: ", ".join(x[0] for x in e[k]) for k in keys}})
    table(rows)
    st.caption("Totals: " + ", ".join(f"{k} {v}" for k, v in tot.items()))
    return tot


def v_times(ctx) -> None:
    extraction_tool(ctx, ["time"])
    st.caption("Pattern TM1: `\\b([01]\\d|2[0-3]):([0-5]\\d)\\b` - two-digit hour 00-23, a colon, two-digit minute 00-59. Spans are half-open character offsets.")
    s = st.text_input("Test a string against TM1", "24:10", key=ctx.k("tm"))
    ctx._seen("tm", s)
    st.markdown("matches" if M.TIME_RE.fullmatch(s) else "does not match")


def v_people(ctx) -> None:
    extraction_tool(ctx, ["person"])


def v_keywords(ctx) -> None:
    extraction_tool(ctx, ["device", "incident", "action"])


def v_spans(ctx) -> None:
    d = doc(ctx)
    i = ctx.slider("i", "Sentence number", 1, len(d), 1, 1) - 1
    e = M.extract(d[i])
    table([{"type": k, "text": x[0], "start": x[1], "end": x[2], "slice": d[i][x[1]:x[2]]} for k, v in e.items() for x in v])


def v_events(ctx) -> None:
    d = doc(ctx)
    rows = []
    for i, s in enumerate(d, 1):
        e = M.extract(s)
        if e["action"]:
            rows.append({"sentence": i, "action": e["action"][0][0], "time": e["time"][0][0] if e["time"] else "missing", "person": e["person"][0][0] if e["person"] else "missing",
                         "device": e["device"][0][0] if e["device"] else "missing"})
    table(rows or [{"sentence": "-", "action": "no event"}])
    st.caption("An event is a sentence with an action keyword; fields that are not found stay 'missing' (never guessed).")


def v_extract_eval(ctx) -> None:
    d = doc(ctx)
    st.markdown("Compare the program's records with your own annotation: precision = TP/(TP+FP). A keyword list can over-match (a word like *station* in a name).")
    tot = {k: sum(len(M.extract(s)[k]) for s in d) for k in ("time", "person", "device", "incident", "action")}
    table([{"type": k, "found": v} for k, v in tot.items()])


def v_extract_report(ctx) -> None:
    extraction_tool(ctx, ["time", "person", "device", "incident", "action"])


# ================================================================ Mission 3: sentiment ======================================================
def v_lookup(ctx) -> None:
    d = doc(ctx)
    i = ctx.slider("i", "Sentence number", 1, len(d), 1, 1) - 1
    sc, parts = M.sentence_score(d[i])
    st.markdown(d[i])
    table([{"word": w, "lexicon value": v, "multiplier": m, "contribution": c} for w, v, m, c in parts] or [{"word": "(no lexicon word)", "lexicon value": "", "multiplier": "", "contribution": 0}])
    st.markdown(f"Sentence score **{sc:+g}** → label **{M.label(sc)}**")


v_positive = v_negation = v_intensity = v_lookup


def v_thresholds(ctx) -> None:
    d = doc(ctx)
    thr = ctx.radio("thr", "Label threshold θ", [0.5, 1.0, 2.0], index=0)
    labs = [M.label(M.sentence_score(s)[0], thr) for s in d]
    from collections import Counter
    c = Counter(labs)
    st.markdown(f"θ = {thr}: negative {c['negative']}, neutral {c['neutral']}, positive {c['positive']}")


def v_failures(ctx) -> None:
    s = st.text_input("Try a sentence", "The pump is not stable.", key=ctx.k("t"))
    ctx._seen("t", s)
    sc, parts = M.sentence_score(s)
    st.markdown(f"score **{sc:+g}** → {M.label(sc)}; lexicon words used: {[p[0] for p in parts] or 'none'}")
    st.caption("A word list cannot see sarcasm, domain shift or words that are missing from the lexicon.")


def v_aggregate(ctx) -> None:
    d = doc(ctx)
    sc = [M.sentence_score(s)[0] for s in d]
    ctx.chart(bars([f"s{i + 1}" for i in range(len(sc))], sc, "Sentence scores", "lexicon score", fmt="+.2g"), "agg")
    st.markdown(f"sum {sum(sc):+g}, mean {sum(sc) / len(sc):+.3f}, worst sentence {1 + sc.index(min(sc))}, first→last: {M.label(sc[0])} → {M.label(sc[-1])}")


def v_tone_report(ctx) -> None:
    v_aggregate(ctx)


# ================================================================ Mission 4/5: summaries ====================================================
def tfidf_view(ctx, d):
    vocab, idf, Mx, df = M.tfidf(d)
    return vocab, idf, Mx, df


def v_hand_tfidf(ctx) -> None:
    d = doc(ctx)
    vocab, idf, Mx, df = tfidf_view(ctx, d)
    st.latex(r"\mathrm{idf}(w)=\ln\frac{1+n}{1+\mathrm{df}(w)}+1")
    w = ctx.select("w", "Term", vocab)
    st.markdown(f"n = {len(d)}; df({w}) = {df[w]} → idf = **{idf[w]:.6f}**")
    i = ctx.slider("i", "Sentence", 1, len(d), 1, 1) - 1
    row = Mx[i]
    table([{"term": t, "normalised weight": float(x)} for t, x in zip(vocab, row) if x > 0])


def v_cosine(ctx) -> None:
    d = doc(ctx)
    vocab, idf, Mx, df = tfidf_view(ctx, d)
    a = ctx.slider("a", "Sentence A", 1, len(d), 1, 1) - 1
    b = ctx.slider("b", "Sentence B", 1, len(d), min(2, len(d)), 1) - 1
    st.markdown(f"cosine(s{a + 1}, s{b + 1}) = **{float(Mx[a] @ Mx[b]):.6f}** (rows are L2-normalised, so the dot product is the cosine).")


def v_centroid(ctx) -> None:
    d = doc(ctx)
    vocab, idf, Mx, df = tfidf_view(ctx, d)
    sc = M.centroid_scores(Mx)
    ctx.chart(bars([f"s{i + 1}" for i in range(len(sc))], sc, "Cosine to the centroid", "score", ymax=1.1), "cent")


def v_rank(ctx) -> None:
    d = doc(ctx)
    vocab, _idf, Mx, _df = M.tfidf(d)
    lib_vocab, X = M.tfidf_toolbox(d)                 # the library call: scikit-learn's TfidfVectorizer with this arc's settings
    sc_lib = M.centroid_scores(X) if X.shape[1] else [0.0] * len(d)
    sc_hand = M.centroid_scores(Mx)
    gap = float(np.abs(X - Mx).max()) if X.size else 0.0
    st.markdown("The full-report matrix below is built by calling scikit-learn's `TfidfVectorizer(token_pattern=r'[a-z]+', stop_words=STOP-1, norm='l2', smooth_idf=True, sublinear_tf=False)`. "
                "The library only builds the matrix: the stop list, the centroid, the ranking and the tie-break by sentence number are this arc's own.")
    st.markdown(f"Library matrix {X.shape[0]} × {X.shape[1]}; same vocabulary as the hand computation: **{lib_vocab == vocab}**; largest absolute difference from your hand arithmetic: **{gap:.1e}**.")
    table([{"rank": r + 1, "sentence": i + 1, "score (library)": sc_lib[i], "score (by hand)": sc_hand[i]} for r, i in enumerate(M.rank_desc(sc_lib))])


def v_mmr_trace(ctx) -> None:
    d = doc(ctx)
    Mx = M.tfidf(d)[2]
    sc = M.centroid_scores(Mx)
    lam = ctx.radio("lam", "λ", [1.0, 0.7, 0.5], index=1)
    k = ctx.slider("k", "k", 1, min(5, len(d)), min(3, len(d)), 1)
    sel, trace = M.mmr(Mx, sc, k, lam)
    st.markdown(f"MMR (λ={lam}, k={k}) selects sentences **{[i + 1 for i in sel]}**; plain top-{k}: {[i + 1 for i in M.rank_desc(sc)[:k]]}.")
    table([{"step": s, "candidate": i + 1, "MMR value": v} for s, i, v in trace if s <= 2][:12])


def v_budget(ctx) -> None:
    d = doc(ctx)
    Mx = M.tfidf(d)[2]
    sc = M.centroid_scores(Mx)
    budget = ctx.slider("b", "Word budget", 10, 120, 40, 5)
    chosen, words = [], 0
    for i in M.mmr(Mx, sc, len(d), 0.7)[0]:
        w = len(d[i].split())
        if words + w <= budget:
            chosen.append(i + 1)
            words += w
    st.markdown(f"Within {budget} words the MMR order keeps sentences **{chosen}** ({words} words).")


def v_textrank(ctx) -> None:
    d = doc(ctx)
    Mx = M.tfidf(d)[2]
    tr_hand = M.textrank(Mx)
    tr = M.textrank_toolbox(Mx)                       # the library call: networkx.pagerank on the same similarity graph
    ctx.chart(bars([f"s{i + 1}" for i in range(len(tr))], list(tr), "TextRank score (damped PageRank on the similarity graph)", "score", fmt=".3f"), "tr")
    st.markdown(f"The scores come from `networkx.pagerank` (damping 0.85, edge weight = cosine); a hand power iteration on the same graph agrees to within **{float(np.abs(tr - tr_hand).max()) if len(tr) else 0.0:.1e}**.")


def v_summary_config(ctx) -> None:
    st.markdown("A configuration names the library settings (lowercase, token pattern `[a-z]+`, stop list STOP-1, L2 norm, smoothed idf, raw tf), the method, λ, k and the word budget.")


def summary_eval(ctx, gold, held_out=False):
    d = doc(ctx, held_out)
    Mx = M.tfidf(d)[2]
    sc = M.centroid_scores(Mx)
    k = ctx.slider("k", "k", 1, min(5, len(d)), min(3, len(d)), 1)
    lam = ctx.radio("lam", "λ", [1.0, 0.7, 0.5], index=1)
    sel = M.mmr(Mx, sc, k, lam)[0]
    tp, p, r, f = M.prf(sel, gold)
    st.markdown(f"Selected {[i + 1 for i in sel]}; against the gold set {sorted(gold)}: TP {tp}, precision {p:.4f}, recall {r:.4f}, F1 {f:.4f}.")
    return d, sel


def v_predict_drop(ctx) -> None:
    st.markdown("Two three-sentence summaries of R14 are built: plain top-3 by centroid score and MMR top-3. Which of the plain top-3 sentences do you expect MMR to drop?")
    ctx.select("pick", "Sentence you expect to be dropped", [str(i) for i in range(1, 11)])


def v_overlap(ctx) -> None:
    d = doc(ctx)
    Mx = M.tfidf(d)[2]
    sc = M.centroid_scores(Mx)
    sel = M.mmr(Mx, sc, 3, 0.7)[0]
    ov = M.overlap(" ".join(d[i] for i in sorted(sel)), S.REF14)
    st.markdown(f"Matching content words with the reference summary: {ov[0]} of {ov[1]} reference words (system has {ov[2]} words).")


def v_sentence_prf(ctx) -> None:
    summary_eval(ctx, S.GOLD14)


def v_sweep_k(ctx) -> None:
    d = doc(ctx)
    Mx = M.tfidf(d)[2]
    sc = M.centroid_scores(Mx)
    table([{"k": k, "selection": str([i + 1 for i in M.mmr(Mx, sc, k, 0.7)[0]]), "F1 vs gold {1,5,8}": M.prf(M.mmr(Mx, sc, k, 0.7)[0], S.GOLD14)[3]} for k in range(1, 6)])


def v_sweep_lambda(ctx) -> None:
    d = doc(ctx)
    Mx = M.tfidf(d)[2]
    sc = M.centroid_scores(Mx)
    table([{"λ": lam, "selection": str([i + 1 for i in M.mmr(Mx, sc, 3, lam)[0]]), "F1": M.prf(M.mmr(Mx, sc, 3, lam)[0], S.GOLD14)[3]} for lam in (1.0, 0.7, 0.5)])


def v_audit(ctx) -> None:
    d, sel = summary_eval(ctx, S.GOLD14)
    sc = [M.sentence_score(s)[0] for s in d]
    omitted = [i + 1 for i in range(len(d)) if i not in sel and sc[i] > 0.5]
    st.markdown(f"Omitted positive sentences: {omitted}; summary mean tone {np.mean([sc[i] for i in sel]):+.2f} vs document mean {np.mean(sc):+.2f}.")


def v_coverage(ctx) -> None:
    d, sel = summary_eval(ctx, S.GOLD14)
    terms = {w for i in sel for w in M.content_tokens(d[i])}
    allterms = {w for s in d for w in M.content_tokens(s)}
    st.markdown(f"compression {sum(len(d[i].split()) for i in sel)}/{sum(len(s.split()) for s in d)} words; term coverage {len(terms)}/{len(allterms)}.")


def v_summary_card(ctx) -> None:
    summary_eval(ctx, S.GOLD14)


# ================================================================ Mission 6/7: generation and story ===========================================
def v_slots(ctx) -> None:
    st.code(S.TEMPLATE_T1, language="text")
    st.caption("Slots: incident, device, time, person from extraction records; status from the sentiment of the last sentence. No slot is free text.")


def gen_tool(ctx, held_out=False):
    d = doc(ctx, held_out)
    tmpl = ctx.radio("tmpl", "Template", ["T1 (formal)", "T2 (brief)"])
    r = M.fill(d, S.TEMPLATE_T1 if tmpl.startswith("T1") else S.TEMPLATE_T2)
    st.markdown(f"Message: **{r['message']}** ({len(r['message'])} characters)")
    table([{"claim": s, "value": v, "evidence": ", ".join(e) or "none"} for s, v, e in r["claims"]])
    st.caption(f"flags: {r['flags'] or 'none'}")
    return r


v_fill = v_evidence_links = v_missing_slot = v_styles = v_message_card = v_claim_audit = v_status_rule = v_gen = gen_tool


def v_story_vars(ctx) -> None:
    d = doc(ctx)
    v = M.story_variables(d)
    table([{"variable": k, "value": str(x)} for k, x in v.items()])


def v_story_table(ctx) -> None:
    table([{"from": a, "to": b, "guard": g} for a, b, g in S.STORY_EDGES])
    st.caption(f"{len(S.STORY_NODES)} nodes, {len(S.STORY_EDGES)} edges; endings {S.STORY_ENDINGS}.")


def v_play(ctx) -> None:
    d = doc(ctx)
    thr = ctx.radio("thr", "Drill threshold at N5 (mood ≤ threshold)", [-2, -3, -1], index=0)
    v = M.story_variables(d)
    st.markdown(f"variables {v} → path **{' → '.join(M.story_path(v, thr))}**")


v_threshold = v_play


def v_checks(ctx) -> None:
    broken = ctx.checkbox("broken", "Use the broken variant ST-1B (no 'no leak' edge, plus an orphan node N9)")
    nodes = S.STORY_NODES + (("N9",) if broken else ())
    edges = tuple(e for e in S.STORY_EDGES if not (broken and e[2] == "no leak"))
    st.json(M.story_checks(nodes, edges))


v_broken = v_checks


def v_story_card(ctx) -> None:
    st.markdown("Assemble the ten edges of ST-1 from a catalogue of 14 candidates (10 true + 4 distractors). The validator runs the four checks and compares with the reference.")


# ================================================================ Mission 8: ship it ==========================================================
def v_open_r15(ctx) -> None:
    d = doc(ctx, True, "R15 (held-out)")
    table([{"measure": "sentences", "value": len(d)}, {"measure": "whitespace words", "value": sum(len(s.split()) for s in d)}, {"measure": "alphabetic tokens", "value": sum(len(M.alpha_tokens(s)) for s in d)}])


def v_eval_extract(ctx) -> None:
    extraction_tool(ctx, ["time", "person", "device", "incident", "action"], True)


def v_eval_tone(ctx) -> None:
    d = doc(ctx, True, "R15 (held-out)")
    labs = [M.label(M.sentence_score(s)[0]) for s in d]
    table([{"sentence": i + 1, "score": M.sentence_score(s)[0], "program": labs[i]} for i, s in enumerate(d)])
    st.caption("Compare with the supervisors' labels in the gate; list the disagreements and the cause.")


def v_eval_summary(ctx) -> None:
    summary_eval(ctx, S.GOLD15, True)


def v_message_r15(ctx) -> None:
    gen_tool(ctx, True)


def v_story_r15(ctx) -> None:
    v_play(ctx)


def v_error_analysis(ctx) -> None:
    st.markdown("Attribute each error to the FIRST stage whose output is already wrong: errors upstream propagate. Remedies are proposals; nothing is applied automatically.")


def v_commit(ctx) -> None:
    jr = ctx.api.state.get_journal()
    st.markdown("Preview: the workflow configuration (ids and numbers only), the extraction schema, R14 and R15 evaluation numbers, the summary, message and story cards, errors and limitations.")
    table(ctx.api.base.check_rows(jr))
    if ctx.api.journal.gate_passed(jr, "m8_commit"):
        ctx.api.base.artifact_panel(ctx.iid, "cc14_language_workflow_labbook.json")
