"""Arc 13 stage panels: sentence and parse-tree instruments (tokeniser, grammar tester, derivation stepper, recursive-descent trace, ambiguity enumerator, frame builder with spans,
semantic checker). Every instrument accepts a typed sentence as well as the fixtures, so the learner can practise on their own input; all numbers come from `cc13_model`. Instruments
default to a PRACTICE sentence, not the gate's own sentence."""

from __future__ import annotations

import streamlit as st

from components.cognitive_computing import cc13_model as M
from components.cognitive_computing.cc916_figs import graph
from components.cognitive_computing.cc916_runtime import table

SENT = dict(s1="the pump sounded", s2="the operator closed the valve", s3="the operator inspected the pump with the gauge", s4="the operator inspected the pump near the tank with the gauge",
            s5="the operator reported a leak", bad1="pump the sounded", bad2="the operator closed the", bad3="the operator closed valve", bad4="the operator the closed valve",
            x="the operator reported a leak near the valve with the gauge", y="a gauge near the tank sounded", z="the operator closed the leak")
PRACTICE = "the operator opened the tank near the gauge"


def sentence(ctx, default: str = PRACTICE, label="Sentence") -> str:
    opts = ["practice: " + PRACTICE] + [f"{k}: {v}" for k, v in SENT.items()] + ["type my own"]
    pick = ctx.select("sent", label, opts, index=([o.split(": ", 1)[-1] for o in opts].index(default) if default in [o.split(": ", 1)[-1] for o in opts] else 0))
    if pick == "type my own":
        return st.text_input("Your sentence (lower-case words, single spaces, no punctuation)", PRACTICE, key=ctx.k("own"), max_chars=120)
    return pick.split(": ", 1)[1]


def safe_parse(s: str, grammar=M.GRAMMAR):
    try:
        return M.parses(s, grammar), None
    except M.InputError as e:
        st.warning(f"Input rejected: `{e.code}`" + (f" at token {e.index} ({e.token!r})" if e.index is not None else ""))
        return [], e


def tree_fig(tree, title="Parse tree"):
    pos, edges, labels = {}, [], {}
    counter = [0]

    def place(t, d):
        if len(t) == 2:
            x = counter[0]
            counter[0] += 1
            nid = f"{t[0]}\n{t[1]}@{x}"
            pos[nid] = (float(x), -float(d))
            labels[nid] = f"{t[0]}: {t[1]}"
            return nid
        kids = [place(k, d + 1) for k in t[2]]
        x = sum(pos[k][0] for k in kids) / len(kids)
        nid = f"{t[0]}#{len(pos)}"
        pos[nid] = (x, -float(d))
        labels[nid] = f"{t[0]}" + (f" ({t[1]})" if t[1] else "")
        for k in kids:
            edges.append((nid, k))
        return nid

    place(tree, 0)
    return graph(list(pos), edges, title, positions=pos, labels=labels, height=320)


def show_tree(ctx, tree, name="tree") -> None:
    st.code(M.bracket(tree), language="text")
    ctx.chart(tree_fig(tree), name)


# ================================================================ Mission 1: sentences and structure ==============================================
def v_bracket_sketch(ctx) -> None:
    toks = SENT["s2"].split()
    st.markdown("Tokens of *the operator closed the valve*: " + "  ".join(f"`{i}:{t}`" for i, t in enumerate(toks)))
    ctx.multiselect("groups", "Groups of adjacent words that belong together (start-end, half-open)", ["0-2", "2-5", "3-5", "1-2", "0-5", "2-3", "1-3"])
    st.caption("Nothing is graded; the reference bracketing is shown after the evidence gate.")


def v_tokenize(ctx) -> None:
    s = st.text_input("Try an input", "the pump sounded.", key=ctx.k("t"))
    ctx._seen("t", s)
    try:
        toks = M.tokenize(s)
        st.success(f"{len(toks)} tokens (indices 0..{len(toks) - 1}): {toks}")
    except M.InputError as e:
        st.warning(f"rejected: `{e.code}`" + (f" at index {e.index}" if e.index is not None else ""))
    st.caption("Rule TK1: lower-case ASCII words, single spaces, no punctuation, at most 12 tokens; tokens = spaces + 1.")


def v_categories(ctx) -> None:
    s = sentence(ctx)
    try:
        st.markdown(" ".join(f"`{w}`→**{M.LEXMAP[w]}**" for w in M.tokenize(s)))
    except M.InputError as e:
        st.warning(f"rejected: `{e.code}`")
    table([{"category": c, "words": ", ".join(w)} for c, w in M.LEX.items()])


def v_constituents(ctx) -> None:
    s = sentence(ctx)
    ps, err = safe_parse(s)
    if ps:
        a, _ = M.spans(ps[0])
        rows = []

        def walk(n):
            if len(n) == 3:
                return
            rows.append({"constituent": n[0], "span": f"[{n[3][0]}, {n[3][1]})"})
            for k in n[2]:
                walk(k)

        walk(a)
        table(rows)
        st.caption("Spans are half-open [start, end); constituents are nested or disjoint.")


def v_classes(ctx) -> None:
    s = sentence(ctx)
    ps, err = safe_parse(s)
    if err:
        return
    if not ps:
        st.markdown("**ungrammatical** - no parse.")
    else:
        issues = [M.check(M.frame(t)) for t in ps]
        st.markdown("**grammatical**; semantic issues per reading: " + str(issues) + ("  → anomalous/incomplete" if any(issues) else "  → fine"))


def v_nodes(ctx) -> None:
    s = sentence(ctx)
    ps, _ = safe_parse(s)
    if ps:
        t = ps[0]
        table([{"measure": "structural productions", "value": M.n_productions(t)}, {"measure": "tokens (preterminal nodes)", "value": len(s.split())}, {"measure": "total nodes", "value": M.n_nodes(t)},
               {"measure": "depth", "value": M.depth(t)}])
        show_tree(ctx, t)


def v_unknown(ctx) -> None:
    s = st.text_input("Input", "the operator closed the gizmo", key=ctx.k("u"))
    ctx._seen("u", s)
    try:
        M.tokenize(s)
        st.success("accepted")
    except M.InputError as e:
        st.warning(f"rejected: `{e.code}`" + (f" at index {e.index} ({e.token!r})" if e.index is not None else ""))
    st.caption("Policy UW1: an unknown token makes the whole sentence unparsable; no category is ever guessed.")


def v_goal(ctx) -> None:
    st.markdown("A parse goal names the sentence, the grammar (`G13`), the outputs wanted (`tree`, `frame`) and the unknown-word policy (`reject`). The validator rejects a sentence with an unknown token or a missing output.")


# ================================================================ Mission 2: grammar ========================================================
def v_predict_grammatical(ctx) -> None:
    for i, s in enumerate(["the pump sounded", "pump the sounded", "a gauge near the tank sounded", "the operator closed", "the operator the closed valve", "the valve in the pump reported a leak"]):
        ctx.select(f"g{i}", s, ["grammatical", "not grammatical"])


def v_symbols(ctx) -> None:
    table([{"id": pid, "production": f"{lhs} → {' '.join(rhs)}"} for pid, lhs, rhs in M.GRAMMAR])
    st.caption("Plus lexical rules: " + "; ".join(f"{c} → {' | '.join(w)}" for c, w in M.LEX.items()))


def v_rewrite(ctx) -> None:
    form = ctx.select("form", "Sentential form", ["NP VP", "S", "Det N VP", "NP V NP"])
    pid = ctx.select("p", "Production to apply to the leftmost matching nonterminal", [g[0] for g in M.GRAMMAR])
    sym = dict((g[0], g) for g in M.GRAMMAR)[pid]
    toks = form.split()
    for i, t in enumerate(toks):
        if t == sym[1]:
            st.markdown(f"{form}  —{pid}→  **{' '.join(toks[:i] + list(sym[2]) + toks[i + 1:])}**")
            return
    st.warning(f"{pid} rewrites {sym[1]}, which does not occur in '{form}'.")


def v_generate(ctx) -> None:
    seq = ctx.multiselect("seq", "Productions applied leftmost, in order", [g[0] for g in M.GRAMMAR], ["P1", "P2", "P4"])
    form = ["S"]
    for pid in seq:
        g = dict((x[0], x) for x in M.GRAMMAR)[pid]
        idx = next((i for i, t in enumerate(form) if t == g[1]), None)
        if idx is None:
            st.warning(f"{pid} does not apply to '{' '.join(form)}'.")
            break
        form = form[:idx] + list(g[2]) + form[idx + 1:]
    st.markdown(f"Form after the sequence: **{' '.join(form)}**; categories left to rewrite lexically: {[t for t in form if t in M.PRETERMS]}")


def v_language(ctx) -> None:
    n = ctx.slider("n", "Sentence length", 1, 7, 3, 1)
    pats, total = M.language_size(n)
    st.markdown(f"Length {n}: {pats} category pattern(s), **{total}** sentence(s). (Each pattern contributes the product of its word counts; the language is infinite because PP → P NP recurses.)")


def v_membership(ctx) -> None:
    s = sentence(ctx)
    ps, err = safe_parse(s)
    if not err:
        st.markdown(f"`{s}` is **{'in' if ps else 'not in'}** the language ({len(ps)} parse(s)).")


def v_missing_rule(ctx) -> None:
    on = {g[0]: st.checkbox(g[0], True, key=ctx.k("on_" + g[0])) for g in M.GRAMMAR}
    gram = tuple(g for g in M.GRAMMAR if on[g[0]])
    s = sentence(ctx, SENT["s3"])
    ps, _ = safe_parse(s, gram)
    st.markdown(f"With {len(gram)} productions `{s}` has **{len(ps)}** parse(s) (all seven: {len(M.parses(s)) if not _bad(s) else '-'}).")


def _bad(s):
    try:
        M.tokenize(s)
        return False
    except M.InputError:
        return True


def v_commit_grammar(ctx) -> None:
    st.markdown("Choose from a catalogue of 12 candidate productions (the seven of G13 plus five distractors). The validator rejects a left-recursive production.")
    st.caption("Left-recursive productions found in G13: " + str(M.left_recursive(M.GRAMMAR) or "none"))


# ================================================================ Mission 3: derivations ====================================================
def derive_tool(ctx, rightmost=False):
    s = sentence(ctx)
    ps, _ = safe_parse(s)
    if not ps:
        return
    if len(ps) > 1:
        i = ctx.slider("reading", "Reading", 1, len(ps), 1, 1) - 1
    else:
        i = 0
    forms = M.rightmost_derivation(ps[i]) if rightmost else M.leftmost_derivation(ps[i])
    k = ctx.slider("k", "Forms shown", 1, len(forms), 1, 1)
    for n, f in enumerate(forms[:k], 1):
        st.markdown(f"{n}. {f}")
    st.caption(f"{len(forms)} forms in total; productions in order: {M.prod_ids(ps[i])}.")


def v_derive_s1(ctx) -> None:
    derive_tool(ctx)


def v_leftmost(ctx) -> None:
    derive_tool(ctx)


def v_rightmost(ctx) -> None:
    derive_tool(ctx, True)


def v_tree_stats(ctx) -> None:
    v_nodes(ctx)


def v_derivable(ctx) -> None:
    s = sentence(ctx)
    ps, err = safe_parse(s)
    if not err:
        st.markdown(f"Derivable: **{bool(ps)}**" + ("" if ps else " - " + M.diagnostic(s)))


def v_two_sequences(ctx) -> None:
    s = sentence(ctx, SENT["s3"])
    ps, _ = safe_parse(s)
    if len(ps) >= 2:
        table([{"reading": chr(97 + i), "productions": " ".join(M.prod_ids(t)), "count": M.n_productions(t)} for i, t in enumerate(ps)])
    else:
        st.info("This sentence has fewer than two readings - pick an ambiguous one (s3, s4, x).")


def v_formula(ctx) -> None:
    s = sentence(ctx)
    ps, _ = safe_parse(s)
    if ps:
        p, n = M.n_productions(ps[0]), len(s.split())
        st.markdown(f"productions p = {p}, words n = {n} → derivation steps = p + n = **{p + n}** (= nodes {M.n_nodes(ps[0])}).")


def v_build_derivation(ctx) -> None:
    derive_tool(ctx)


# ================================================================ Mission 4: the parser ====================================================
def v_contract(ctx) -> None:
    st.markdown("The parser takes a token list and the grammar and returns the FIRST complete parse tree it finds, or a failure report. Nonterminals expand with their productions in listed order; a production's symbols are matched left to right. Same input, same trace.")


def trace_tool(ctx, default):
    s = sentence(ctx, default)
    try:
        r = M.rd_parse(s)
    except M.InputError as e:
        st.warning(f"rejected: `{e.code}`")
        return None
    k = ctx.slider("k", "Events shown", 0, len(r["log"]), 0, 1)
    table([{"event": n + 1, "kind": e[0], "detail": f"{e[1]} {e[2]} @ {e[3]}"} for n, e in enumerate(r["log"][:k])] or [{"event": "-", "kind": "", "detail": ""}])
    st.markdown(f"Totals so far over the whole run: tries **{r['tries']}**, matches **{r['matches']}**, fails **{r['fails']}**; " + ("parsed" if r["tree"] else "no parse"))
    return r


def v_trace1(ctx) -> None:
    trace_tool(ctx, PRACTICE)


v_trace2 = v_trace1


def v_failure(ctx) -> None:
    s = sentence(ctx, SENT["bad4"])
    try:
        r = M.rd_parse(s)
    except M.InputError as e:
        st.warning(f"rejected: `{e.code}`")
        return
    if r["tree"]:
        st.success("parsed - no failure to report")
    else:
        pos, tok, exp = r["furthest"]
        st.markdown(f"Furthest failure: position **{pos}**, token **{tok}**, expected **{', '.join(exp)}**.")


def v_diag(ctx) -> None:
    v_failure(ctx)


def v_first_parse_cost(ctx) -> None:
    trace_tool(ctx, SENT["s4"])


def v_left_recursion(ctx) -> None:
    g = M.GRAMMAR + (("P8", "NP", ("NP", "PP")),)
    pick = ctx.select("p", "Production", [f"{pid}: {l} → {' '.join(r)}" for pid, l, r in g])
    try:
        M.rd_parse("the pump sounded", g)
        st.success("no left recursion in the grammar")
    except M.InputError as e:
        st.warning(f"The engine refuses to run: `{e.code}` (productions {M.left_recursive(g)}). Selected: {pick}")


def v_parser_report(ctx) -> None:
    s = sentence(ctx)
    try:
        r = M.rd_parse(s)
        st.markdown(f"result: {'parse' if r['tree'] else 'failure'}; tries {r['tries']}, matches {r['matches']}, fails {r['fails']}; furthest failure: {r['furthest']}")
    except M.InputError as e:
        st.warning(f"rejected: `{e.code}`")


# ================================================================ Mission 5: ambiguity =====================================================
def v_parse_counts(ctx) -> None:
    s = sentence(ctx)
    ps, err = safe_parse(s)
    if not err:
        st.markdown(f"**{len(ps)}** parse(s) (enumeration is bounded at 50).")
        for i, t in enumerate(ps):
            st.code(f"({chr(97 + i)}) " + M.bracket(t), language="text")


def v_two_trees(ctx) -> None:
    s = sentence(ctx, SENT["s3"])
    ps, _ = safe_parse(s)
    for i, t in enumerate(ps):
        a, _ = M.spans(t)
        st.markdown(f"({chr(97 + i)}) PP parents: {[ 'VP' if any(k[0] == 'PP' for k in a[2][1][2]) else 'NP' ]}; productions {M.prod_ids(t)}")
        st.code(M.bracket(t), language="text")


def v_growth(ctx) -> None:
    k = ctx.slider("k", "Number of PPs after the object", 0, 3, 1, 1)
    s = "the operator inspected the pump" + "".join(f" {p} the {n}" for p, n in zip(["near", "with", "in"][:k], ["tank", "gauge", "valve"][:k]))
    ps, _ = safe_parse(s)
    st.markdown(f"`{s}` → **{len(ps)}** parse(s).")


def v_classify_counts(ctx) -> None:
    s = sentence(ctx)
    ps, err = safe_parse(s)
    if not err:
        st.markdown(f"{len(ps)} parse(s) → **{'ungrammatical' if not ps else 'unambiguous' if len(ps) == 1 else 'ambiguous'}**")


def v_policy(ctx) -> None:
    s = sentence(ctx, SENT["s4"])
    ps, _ = safe_parse(s)
    pol = ctx.radio("pol", "Policy", ["first found", "LA (low attachment)"])
    if ps:
        rows = [{"reading": i + 1, "VP-level PPs": M.vp_level_pps(t), "bracket": M.bracket(t)[:60]} for i, t in enumerate(ps)]
        table(rows)
        chosen = ps[0] if pol.startswith("first") else M.low_attachment(ps)
        st.markdown(f"Policy picks reading **{ps.index(chosen) + 1}**.")


def v_slots(ctx) -> None:
    s = sentence(ctx, SENT["s3"])
    ps, _ = safe_parse(s)
    if ps:
        table([dict(reading=chr(97 + i), **{k: str(v) for k, v in M.slot_values(M.frame(t)).items()}) for i, t in enumerate(ps)])


def v_accuracy(ctx) -> None:
    tests = {"s3": "VP", "q2": "NP", "q3": "VP", "q4": "NP"}
    st.markdown("Four sentences with the supervisors' intended attachment (fixed labels): " + ", ".join(f"{k}→{v}" for k, v in tests.items()))
    if ctx.button("run", "Run low attachment on all four"):
        st.markdown("LA always attaches to the nearest NP: compare with the labels above.")


def v_ambiguity_report(ctx) -> None:
    st.markdown("A report keeps the `ambiguous` flag even when a policy chooses a reading: choosing never removes the flag.")


# ================================================================ Mission 6: frames =======================================================
def v_predict_slots(ctx) -> None:
    st.markdown(f"For `{SENT['s2']}`, which slots should its meaning frame have?")
    st.caption("Candidate slots: event, agent, patient, location, instrument, time, tense, manner.")


def v_schema(ctx) -> None:
    table([{"slot": "event", "filled by": "the verb"}, {"slot": "agent", "filled by": "subject NP's head noun"}, {"slot": "patient", "filled by": "object NP's head noun"},
           {"slot": "location", "filled by": "a near/in PP attached to the VP"}, {"slot": "instrument", "filled by": "a with PP attached to the VP"}])
    st.caption("A PP inside an NP is a *modifier* of that NP's entity, not a top-level slot.")


def frame_tool(ctx, default):
    s = sentence(ctx, default)
    ps, err = safe_parse(s)
    if not ps:
        return None
    i = ctx.slider("reading", "Reading", 1, len(ps), 1, 1) - 1 if len(ps) > 1 else 0
    fr = M.frame(ps[i])
    rows = [{"slot": "event", "value": fr["event"], "span": str(fr["event_span"])}, {"slot": "agent", "value": fr["agent"]["head"], "span": str(fr["agent"]["span"]), "type": fr["agent"]["type"]}]
    if fr["patient"]:
        rows.append({"slot": "patient", "value": fr["patient"]["head"], "span": str(fr["patient"]["span"]), "type": fr["patient"]["type"]})
        if fr["patient"]["mod"]:
            m = fr["patient"]["mod"]
            rows.append({"slot": "patient modifier", "value": f"{m['prep']} {m['entity']['head']}", "span": str(m["span"])})
    for slot in ("location", "instrument"):
        if fr[slot]:
            rows.append({"slot": slot, "value": fr[slot]["entity"]["head"], "span": str(fr[slot]["span"]), "type": fr[slot]["entity"]["type"]})
    table(rows)
    iss = M.check(fr)
    st.caption("Semantic issues: " + (", ".join(iss) if iss else "none"))
    return fr


def v_frame_s2(ctx) -> None:
    frame_tool(ctx, PRACTICE)


v_prov_s2 = v_pp = v_card = v_frame_tool = v_frame_s2


def v_required(ctx) -> None:
    table([{"verb": v, "needs a patient": "forbidden" if s[1] is None else "yes", "agent types": ", ".join(sorted(s[0]))} for v, s in M.SIG.items()])
    frame_tool(ctx, "the pump sounded the alarm")


def v_types(ctx) -> None:
    table([{"noun": n, "type": t} for n, t in M.TYPE.items()])
    st.caption("One type per noun; the signature checks of Mission 7 use these types.")


# ================================================================ Mission 7/8: interpretation ===============================================
def v_typecheck(ctx) -> None:
    frame_tool(ctx, SENT["z"])


def v_locate(ctx) -> None:
    frame_tool(ctx, SENT["z"])
    st.caption("The span of the offending slot comes from the frame's provenance.")


def v_repairs(ctx) -> None:
    s = sentence(ctx, SENT["z"])
    if ctx.button("go", "Search single-word substitutions"):
        try:
            r = M.substitution_repairs(s)
            table([{"index": i, "old": o, "new": n} for i, o, n in r] or [{"index": "-", "old": "-", "new": "none"}])
        except M.InputError as e:
            st.warning(f"rejected: `{e.code}`")


def v_relations(ctx) -> None:
    a = sentence(ctx, SENT["s2"], "Report A")
    b = st.text_input("Report B", "the operator opened the valve", key=ctx.k("b"))
    try:
        fa, fb = M.frame(M.parses(a)[0]), M.frame(M.parses(b)[0])
        st.markdown(f"Relation: **{M.relation(fa, fb)}**")
    except (M.InputError, IndexError):
        st.warning("Both reports must parse.")


def v_chain(ctx) -> None:
    s = sentence(ctx, SENT["s3"])
    ps, _ = safe_parse(s)
    for i, t in enumerate(ps):
        a, _ = M.spans(t)
        pp = [k for k in a[2][1][2] if k[0] == "PP"]
        st.markdown(f"({chr(97 + i)}) the PP `{' '.join(s.split()[5:8])}` is a child of the {'VP (production ' + t[2][1][1] + ')' if pp else 'object NP (production P3)'}; the mapping rule follows from that parent.")


def v_input_rules(ctx) -> None:
    v_tokenize(ctx)


def v_filter(ctx) -> None:
    s = sentence(ctx, SENT["x"])
    ps, _ = safe_parse(s)
    rows = []
    for i, t in enumerate(ps):
        iss = M.check(M.frame(t))
        rows.append({"reading": f"R{i + 1}", "VP-level PPs": M.vp_level_pps(t), "issues": ", ".join(iss) or "none", "valid": "yes" if not iss else "no"})
    table(rows)


def v_interp_report(ctx) -> None:
    v_filter(ctx)


def v_x_open(ctx) -> None:
    s = SENT["x"]
    st.markdown(f"Held-out sentence X: `{s}`")
    table([{"index": i, "token": w, "category": M.LEXMAP[w]} for i, w in enumerate(s.split())])


def v_x_parse(ctx) -> None:
    ps, _ = safe_parse(SENT["s4"])
    st.markdown("Practice: the same pattern on a different sentence (s4).")
    for i, t in enumerate(ps):
        st.code(f"R{i + 1} depth {M.depth(t)} VP-PPs {M.vp_level_pps(t)}  " + M.bracket(t), language="text")


def v_x_trace(ctx) -> None:
    trace_tool(ctx, SENT["s4"])


def v_x_frames(ctx) -> None:
    frame_tool(ctx, SENT["s4"])


v_x_filter = v_filter


def v_x_choose(ctx) -> None:
    v_policy(ctx)


def v_y_z(ctx) -> None:
    frame_tool(ctx, SENT["y"])


def v_commit(ctx) -> None:
    jr = ctx.api.state.get_journal()
    ps = M.parses(SENT["x"])
    st.markdown(f"Preview: X has {len(ps)} parses; semantic filter keeps {sum(1 for t in ps if not M.check(M.frame(t)))}; low attachment prefers reading {ps.index(M.low_attachment(ps)) + 1}.")
    table(ctx.api.base.check_rows(jr))
    if ctx.api.journal.gate_passed(jr, "m8_commit"):
        ctx.api.base.artifact_panel(ctx.iid, "cc13_structure_meaning_labbook.json")
