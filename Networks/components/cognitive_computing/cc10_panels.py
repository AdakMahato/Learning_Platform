"""Arc 10 stage panels: givens plus an instrument whose default is a NEARBY case ("practice query") so the method is learned on one example and the gate asks for another. Every number
comes from `cc10_model` (exact fractions); widgets are namespaced by the stage instance."""

from __future__ import annotations

from fractions import Fraction as Fr

import streamlit as st

from components.cognitive_computing import cc10_model as M
from components.cognitive_computing import cc10_scenarios as S
from components.cognitive_computing.cc916_figs import bars, graph, stacked
from components.cognitive_computing.cc916_runtime import table

PRACTICE = dict(v=Fr("6.3"), t=Fr(18), l=Fr("0.70"), type="centrifugal", age=1)       # a nearby query used by the instruments (never the gate's own query)


def fl(x) -> float:
    return float(x)


def case_rows(ids=None) -> list[dict]:
    return [{"case": c, "v": fl(v["v"]), "t": fl(v["t"]), "load": fl(v["l"]), "type": v["type"], "age": v["age"], "solution": v["sol"], "interval d": v["interval"], "outcome": v["outcome"], "days since": v["days"]}
            for c, v in S.CASES.items() if ids is None or c in ids]


def query_widgets(ctx, default: dict, prefix: str = "q") -> dict:
    c = st.columns(5)
    q = {"v": Fr(str(c[0].number_input("v mm/s", 0.0, 10.0, fl(default["v"]), 0.1, key=ctx.k(prefix + "v")))),
         "t": Fr(str(c[1].number_input("t °C", 0.0, 40.0, fl(default["t"]), 1.0, key=ctx.k(prefix + "t")))),
         "l": Fr(str(c[2].number_input("load", 0.0, 1.0, fl(default["l"]), 0.01, key=ctx.k(prefix + "l")))),
         "type": c[3].selectbox("type", S.TYPES, index=S.TYPES.index(default["type"]), key=ctx.k(prefix + "type")),
         "age": c[4].selectbox("age band", [0, 1, 2, 3], index=default["age"], key=ctx.k(prefix + "age"))}
    ctx._seen(prefix, tuple(sorted((k, str(v)) for k, v in q.items())))
    return q


def weight_widgets(ctx, default: dict | None = None, key: str = "w") -> dict:
    d = default or S.W
    c = st.columns(5)
    return {f: int(c[i].slider(f"w {f}", 0, 9, int(d[f]), 1, key=ctx.k(f"{key}_{f}"))) for i, f in enumerate(S.FEATURES)}


def sim_tool(ctx, title="Instrument: similarity of a practice query to any case") -> None:
    st.markdown(f"##### {title}")
    q = query_widgets(ctx, PRACTICE)
    cid = ctx.select("case", "Case", list(S.CASES), index=1)
    w = weight_widgets(ctx)
    r = M.similarity(q, S.CASES[cid], w)
    if r["S"] is None:
        st.warning("No feature available - similarity is undefined.")
        return
    table([{"feature": f, "weight": fl(t[0]), "similarity s": fl(t[1]), "weighted w x s": fl(t[2])} for f, t in r["terms"].items()])
    st.markdown(f"S = {fl(r['num']):.4f} / {fl(r['den']):.0f} = **{fl(r['S']):.6f}**   (distance {fl(M.distance(r['S'])):.6f})")
    ctx.chart(stacked([cid], {f: [fl(t[2]) / fl(r["den"])] for f, t in r["terms"].items()}, f"Contribution of each feature to S({cid})", "share of S", height=240), "contrib")


def ranking_tool(ctx, title="Instrument: rank the archive for a practice query", with_k: bool = True) -> list:
    st.markdown(f"##### {title}")
    q = query_widgets(ctx, PRACTICE)
    w = weight_widgets(ctx)
    r = M.rank(q, weights=w)
    k = ctx.slider("k", "k", 1, 9, 3, 1) if with_k else 3
    table([{"rank": i + 1, "case": c, "S": fl(s), "in top-k": "yes" if i < k else "", "solution": S.CASES[c]["sol"], "outcome": S.CASES[c]["outcome"]} for i, (c, s) in enumerate(r)])
    ctx.chart(bars([c for c, _ in r], [fl(s) for _, s in r], "Similarity to the practice query (higher = more similar)", "S", ymax=1.1), "rank")
    return r


# ================================================================ Mission 1: the case ====================================================================
def v_narrative(ctx) -> None:
    st.markdown("Three short notes. For each sentence decide which kind of information it carries - *problem*, *context*, *solution*, *outcome* or *provenance*. Nothing is graded.")
    for i, note in enumerate(S.NARRATIVES):
        st.markdown(f"**Note {i + 1}.** {note}")
        ctx.select(f"n{i}", f"Kind of the first sentence of note {i + 1}", S.ROLES)


def v_anatomy(ctx) -> None:
    c = S.CASES["C1"]
    st.markdown("**Case C1 as a card.**")
    table([{"part": "problem (features)", "content": f"v {fl(c['v'])}, t {fl(c['t'])}, load {fl(c['l'])}, {c['type']}, age band {c['age']}"}, {"part": "context", "content": "night shift, summer load"},
           {"part": "solution", "content": f"{c['sol']}; recheck interval {c['interval']} d"}, {"part": "outcome", "content": c["outcome"]}, {"part": "provenance", "content": f"logged {c['days']} days ago"}])
    st.caption("Retrieval compares the problem (and sometimes the context); solution and outcome are what we hope to reuse; provenance says how far to trust the record.")


def v_extract(ctx) -> None:
    st.markdown("*Station 7: vibration 5.9 mm/s, temperature up 21 °C, running at 77 % load, centrifugal pump, machine in its 6-10-year band.*")
    st.caption("Conversion rules: percent → fraction (77 % → 0.77). Age bands: 0 = under 1 year, 1 = 1-5, 2 = 6-10, 3 = over 10.")
    st.markdown("##### Instrument: practise on another note")
    st.markdown("*Station 3: vibration 4.4 mm/s, temperature up 15 °C, 55 % load, piston pump, 1-5 years old.*")
    ctx.number("pl", "Load as a fraction", 0.0, 1.0, 0.5, 0.01)


def v_types(ctx) -> None:
    table([{"feature": f, "label": S.FEATURE_LABELS[f]} for f in S.FEATURES])
    st.caption("Numeric: compare by difference over a range. Categorical: equal or not. Ordinal: ordered, compare by band distance over the number of steps. A range is a DECLARED scale, not the observed spread.")


def v_leakage(ctx) -> None:
    c = S.CASES["C1"]
    table([{"field": k, "value": str(v)} for k, v in [("v", fl(c["v"])), ("t", fl(c["t"])), ("l", fl(c["l"])), ("type", c["type"]), ("age", c["age"]), ("solution", c["sol"]), ("interval", c["interval"]), ("outcome", c["outcome"]), ("days_since", c["days"])]])
    st.caption("Similarity must use problem/context features only: using the solution or outcome would let the answer choose its own precedent.")


def v_counts(ctx) -> None:
    by = ctx.select("filter", "Filter the archive by", ["all", "outcome = success", "outcome = failure", "solution = replace_bearing"])
    rows = case_rows()
    if by == "outcome = success":
        rows = [r for r in rows if r["outcome"] == "success"]
    elif by == "outcome = failure":
        rows = [r for r in rows if r["outcome"] == "failure"]
    elif by.startswith("solution"):
        rows = [r for r in rows if r["solution"] == "replace_bearing"]
    table(rows)
    st.caption(f"{len(rows)} case(s) shown.")


def v_quality(ctx) -> None:
    table(case_rows())
    st.caption("Provenance matters. In this arc 'stale' means days since > 730 (strictly). Failed cases are lessons, not errors. Near-identical records may be duplicates (computed in Mission 7).")


def v_query_card(ctx) -> None:
    st.markdown("*Station 7: vibration 5.9 mm/s, temperature up 21 °C, 77 % load, centrifugal pump, 6-10 years old.*")
    st.markdown("##### Instrument: the validator (try a record)")
    c = st.columns(5)
    rec = {"v": c[0].number_input("v", value=5.9, key=ctx.k("v")), "t": c[1].number_input("t", value=45.0, key=ctx.k("t")), "l": c[2].number_input("l", value=0.5, key=ctx.k("l")),
           "type": c[3].selectbox("type", S.TYPES, key=ctx.k("type")), "age": c[4].number_input("age", value=2, step=1, key=ctx.k("age"))}
    ctx._seen("rec", tuple(rec.values()))
    try:
        M.validate_card(rec)
        st.success("valid: every field lies in its declared range")
    except M.ValidationError as e:
        st.warning(f"rejected (never clipped): {e}")


# ================================================================ Mission 2: the measure ================================================================
def v_predict_nearest(ctx) -> None:
    st.markdown("**Query Q (Station 7):** v 5.9, t 21, load 0.77, centrifugal, age band 2.")
    table(case_rows())
    ctx.select("pick", "Which case do you expect to be most similar?", list(S.CASES))
    ctx.radio("conf", "Confidence", ["low", "medium", "high"])


def v_numeric_sim(ctx) -> None:
    st.latex(r"s = 1 - \frac{|a-b|}{\text{range}}")
    st.caption("Ranges: v 10, t 40, load 1. s = 1 for equal values and 0 when the gap equals the range.")
    sim_tool(ctx)


def v_cat_ord(ctx) -> None:
    st.markdown("Categorical: 1 if equal, else 0. Ordinal: 1 - |band difference| / 3.")
    sim_tool(ctx)


def v_weights(ctx) -> None:
    w = weight_widgets(ctx, key="rw")
    extra = ctx.checkbox("irr", "Add an irrelevant sixth feature with raw weight 3")
    raw = dict(w)
    if extra:
        raw["irrelevant"] = 3
    try:
        nw = M.normalised_weights(raw)
        table([{"feature": f, "raw": raw[f], "normalised": fl(x)} for f, x in nw.items()])
        st.caption(f"Sum of normalised weights = {fl(sum(nw.values())):.4f}. Scaling all raw weights by k leaves them unchanged.")
    except M.ValidationError as e:
        st.warning(str(e))


def v_combine(ctx) -> None:
    st.latex(r"S = \sum_f w_f s_f")
    sim_tool(ctx, "Instrument: combine per-feature scores (practice query)")


def v_missing(ctx) -> None:
    q = query_widgets(ctx, PRACTICE)
    miss = ctx.multiselect("miss", "Features missing from the query", list(S.FEATURES))
    pol = ctx.radio("pol", "Policy", ["skip and renormalise", "treat as zero"])
    qq = {k: v for k, v in q.items() if k not in miss}
    out = []
    for cid, c in S.CASES.items():
        r = M.similarity(qq, c)
        if r["S"] is None:
            continue
        s = r["S"] if pol.startswith("skip") else r["num"] / sum(S.W.values())
        out.append((cid, s))
    out.sort(key=lambda x: (-x[1], x[0]))
    table([{"case": c, "S": fl(s)} for c, s in out[:5]])
    if not out:
        st.warning("Every feature is missing: the similarity is undefined (no number is shown).")


def v_range_check(ctx) -> None:
    cols = st.columns(5)
    vals = [cols[0].number_input("v", value=5.9, key=ctx.k("rv")), cols[1].number_input("t", value=45.0, key=ctx.k("rt")), cols[2].number_input("l", value=77.0, key=ctx.k("rl")),
            cols[3].number_input("age", value=4, key=ctx.k("ra")), cols[4].text_input("type", "pump", key=ctx.k("rty"))]
    for name, v, hi in (("v", vals[0], 10), ("t", vals[1], 40), ("l", vals[2], 1), ("age", vals[3], 3)):
        st.caption(f"{name} = {v}: {'inside' if 0 <= v <= hi else 'OUTSIDE'} 0..{hi}")
    st.caption(f"type = {vals[4]!r}: {'known' if vals[4] in S.TYPES else 'unknown category'}")


def v_spec(ctx) -> None:
    w = weight_widgets(ctx, {f: 1 for f in S.FEATURES}, "sw")
    r = M.rank(S.QUERY, weights=w) if sum(w.values()) > 0 else []
    table([{"rank": i + 1, "case": c, "S": fl(s)} for i, (c, s) in enumerate(r[:5])])
    st.caption("The gate requires the arc's standard weights; this live ranking shows what your weights would do.")


# ================================================================ Mission 3: by hand ====================================================================
def v_contrib(ctx) -> None:
    st.markdown("Work through Q (Station 7) against C1 feature by feature on paper, then check your method on the practice query below.")
    sim_tool(ctx)


def v_one_weight(ctx) -> None:
    tw = ctx.slider("tw", "Type weight", 0, 9, 2, 1)
    w = dict(S.W, type=tw)
    r = M.rank(PRACTICE, weights=w)
    table([{"case": c, "S": fl(s)} for c, s in r[:5]])


def v_distance(ctx) -> None:
    d = ctx.radio("dir", "Show", ["similarity (higher is better)", "distance (lower is better)"])
    r = M.rank(PRACTICE)
    vals = [fl(s) if d.startswith("sim") else fl(1 - s) for _, s in r]
    ctx.chart(bars([c for c, _ in r], vals, f"Practice query: {d}", "value", ymax=1.1), "d")


def v_c5(ctx) -> None:
    tw = ctx.slider("tw", "Type weight", 0, 9, 2, 1)
    r = M.rank(PRACTICE, weights=dict(S.W, type=tw))
    pos = [c for c, _ in r].index("C5") + 1
    table([{"rank": i + 1, "case": c, "S": fl(s)} for i, (c, s) in enumerate(r)])
    st.caption(f"With type weight {tw} the gear-pump case C5 ranks {pos} for the practice query.")


def v_c7(ctx) -> None:
    sim_tool(ctx, "Instrument: a near-twin of a good case")


def v_difference(ctx) -> None:
    a, b = st.columns(2)
    x = a.selectbox("case A", list(S.CASES), 0, key=ctx.k("a"))
    y = b.selectbox("case B", list(S.CASES), 6, key=ctx.k("b"))
    ctx._seen("ab", (x, y))
    ra, rb = M.similarity(PRACTICE, S.CASES[x]), M.similarity(PRACTICE, S.CASES[y])
    rows = [{"feature": f, "w x (sA - sB) / sum w": fl(ra["terms"][f][2] - rb["terms"][f][2]) / fl(ra["den"])} for f in S.FEATURES]
    table(rows)
    st.caption(f"S(A) - S(B) = {fl(ra['S'] - rb['S']):.6f} = sum of the contributions.")


def v_tie(ctx) -> None:
    p = ctx.radio("prec", "Display precision", [2, 4, 6], index=1)
    q = dict(v=Fr(5), t=Fr(20), l=Fr("0.5"), type="centrifugal", age=1)
    a = dict(v=Fr(6), t=Fr(20), l=Fr("0.5"), type="centrifugal", age=1, sol="x", outcome="s", days=1, interval=1)
    b = dict(v=Fr(4), t=Fr(20), l=Fr("0.5"), type="centrifugal", age=1, sol="x", outcome="s", days=1, interval=1)
    sa, sb = M.similarity(q, a)["S"], M.similarity(q, b)["S"]
    st.markdown(f"A: S = {fl(sa):.{p}f}  ·  B: S = {fl(sb):.{p}f}  ·  exact values equal: **{sa == sb}**")
    st.caption("The tie policy decides on exact values: similarity descending, then case id ascending. Display rounding can never reorder cases.")


def v_full_check(ctx) -> None:
    st.markdown("No scaffolding: compute the whole similarity of Q (Station 7) to C9 from the raw values in the archive table.")
    table(case_rows(["C9"]))


# ================================================================ Mission 4: retrieval =================================================================
def v_rank_all(ctx) -> None:
    ranking_tool(ctx, with_k=False)


def v_topk(ctx) -> None:
    ranking_tool(ctx)
    st.caption("Top-k is the first k rows of the ordered ranking; a tie at the cut-off would be extended to include all equal values.")


def v_margin(ctx) -> None:
    r = M.rank(PRACTICE)
    thr = ctx.slider("thr", "Ambiguity threshold", 0.0, 0.10, 0.02, 0.005)
    m = fl(M.margin(r))
    st.markdown(f"Practice query: margin = S1 - S2 = {m:.6f} → **{'ambiguous' if m < thr else 'clear winner'}** at threshold {thr:.3f}.")


def v_weight_sens(ctx) -> None:
    tw = ctx.slider("tw", "Type weight", 0, 9, 2, 1)
    r = M.rank(PRACTICE, weights=dict(S.W, type=tw))
    table([{"rank": i + 1, "case": c, "S": fl(s), "type": S.CASES[c]["type"]} for i, (c, s) in enumerate(r[:5])])


def v_applic(ctx) -> None:
    on = st.toggle("Apply rule A1 (a replace_bearing solution needs the same pump type)", True, key=ctx.k("a1"))
    ctx._seen("a1", on)
    r = M.rank(PRACTICE, weights=dict(S.W, type=0))
    table([{"case": c, "S": fl(s), "type": S.CASES[c]["type"], "applicable": ("yes" if (not on or M.applicable(PRACTICE, S.CASES[c])) else "no: type mismatch")} for c, s in r[:6]])


def v_contra(ctx) -> None:
    a, b = st.columns(2)
    x = a.selectbox("case A", list(S.CASES), 0, key=ctx.k("a"))
    y = b.selectbox("case B", list(S.CASES), 6, key=ctx.k("b"))
    s = M.pair_sim(x, y)
    A, B = S.CASES[x], S.CASES[y]
    flag = s >= S.CONTRA_SIM and A["sol"] == B["sol"] and A["outcome"] != B["outcome"]
    st.markdown(f"similarity {fl(s):.6f}; same solution: {A['sol'] == B['sol']}; outcomes {A['outcome']} / {B['outcome']} → **{'contradiction' if flag else 'no contradiction'}**")
    st.caption("Trust T = (successes + 1) / (successes + failures + 2).")


def v_conf(ctx) -> None:
    fl_ = ctx.slider("floor", "Confidence floor", 0.30, 0.90, 0.50, 0.05)
    sv = ctx.slider("s", "Successes", 0, 5, 1, 1)
    fv = ctx.slider("f", "Failures", 0, 5, 0, 1)
    t = M.trust(sv, fv)
    r = M.rank(PRACTICE)[0]
    rc = M.retrieval_confidence(r[1], t)
    st.markdown(f"Practice query: nearest {r[0]} S = {fl(r[1]):.4f}, trust {fl(t):.4f}, rc = S x T = **{fl(rc):.4f}** → {'passes' if fl(rc) >= fl_ else 'fails'} the floor {fl_:.2f}.")


def v_statement(ctx) -> None:
    pick = ctx.select("case", "Retrieved case", list(S.CASES))
    r = {c: s for c, s in M.rank(S.QUERY)}
    st.caption(f"For Q the engine will evaluate the reason codes for {pick} when you check: highest_similarity, applicable, higher_trust, contradiction_flagged are computed true/false, never chosen.")


# ================================================================ Mission 5: adaptation ================================================================
def v_deltas(ctx) -> None:
    cid = ctx.select("src", "Source", ["C1", "C2", "C5"])
    d = M.deltas(PRACTICE, S.CASES[cid])
    table([{"feature": f, "query - source": fl(x), "direction": "↑" if x > 0 else "↓" if x < 0 else "="} for f, x in d.items()])
    st.caption("Practice query against the chosen source; categorical/ordinal differences are 0 when equal.")


def v_classify(ctx) -> None:
    st.markdown("A solution has an *action*, *parameters* and *conditions*. The action is preserved if the conditions hold; parameters are adapted; a failed condition rejects the whole source.")
    table([{"part": "action", "example": "replace_bearing"}, {"part": "parameter", "example": "recheck interval (days)"}, {"part": "condition", "example": "same pump type"}])


def v_ad1(ctx) -> None:
    old_i = ctx.slider("oi", "Source interval (days)", 7, 60, 30, 1)
    ov = ctx.slider("ov", "Source vibration", 1.0, 10.0, 6.0, 0.1)
    nv = ctx.slider("nv", "Query vibration", 1.0, 10.0, 5.0, 0.1)
    r = M.adapt_interval(old_i, Fr(str(ov)), Fr(str(nv)))
    st.markdown(f"{old_i} x {ov} / {nv} = {fl(r['raw']):.4f} → round half up → **{r['rounded']}** days" + (f" → clamped to {r['interval']}" if r["clamped"] else ""))


def v_two(ctx) -> None:
    srcs = ctx.multiselect("srcs", "Sources", ["C1", "C2", "C9"], ["C1", "C2"])
    out = []
    for c in srcs:
        r = M.adapt_interval(S.CASES[c]["interval"], S.CASES[c]["v"], Fr("6.3"))
        out.append({"source": c, "adapted interval": r["interval"]})
    table(out)
    if out:
        st.caption(f"Spread = {max(o['adapted interval'] for o in out) - min(o['adapted interval'] for o in out)} days (practice query v = 6.3).")


def v_bounds(ctx) -> None:
    nv = ctx.slider("nv", "Query vibration", 0.2, 10.0, 5.9, 0.1)
    r = M.adapt_interval(30, Fr(6), Fr(str(nv)))
    st.markdown(f"30 x 6.0 / {nv} = {fl(r['raw']):.2f} → {r['rounded']} → bounds [7, 60] → **{r['interval']}**" + (" (clamped - flagged, never shown as computed)" if r["clamped"] else ""))


def v_compat(ctx) -> None:
    table([{"pump type": t, "kit": k} for t, k in S.KITS.items()])
    c = ctx.select("src", "Source case", ["C1", "C5", "C8"])
    q = ctx.select("qt", "Query pump type", list(S.TYPES))
    st.markdown(f"{c} ({S.CASES[c]['type']}, {S.KITS[S.CASES[c]['type']]}) for a {q} pump → **{'compatible' if M.compatible({'type': q}, S.CASES[c]) else 'incompatible'}**")


def v_trace(ctx) -> None:
    steps = ["retrieve", "check applicability", "check compatibility", "compute the rule (AD1)", "apply bounds", "record the outcome-to-be-observed"]
    st.markdown("Precedence: applicability before compute; bounds after compute; nothing skipped.")
    for i, s in enumerate(steps, 1):
        st.markdown(f"{i}. {s}")


def v_half_up(ctx) -> None:
    rule = ctx.radio("rule", "Rounding rule", ["half up", "half to even"])
    raw = Fr(25, 2)
    r = M.adapt_interval(10, 9, Fr("7.2"), "half_up" if rule == "half up" else "even")
    st.markdown(f"A practice value of exactly 12.5 rounds to **{r['rounded']}** under {rule}" + ("" if rule == "half up" else " (not the arc rule)"))


# ================================================================ Mission 6: analogy ===================================================================
def _layout(ctx, name="Alpha"):
    lay = ctx.radio("lay", "Layout", list(S.LAYOUTS), index=list(S.LAYOUTS).index(name))
    return lay, S.LAYOUTS[lay]


def v_count(ctx) -> None:
    lay, (objs, rels) = _layout(ctx)
    table([{"relation": f"{r}({a}, {b})"} for r, a, b in rels])
    st.caption(f"{len(objs)} objects listed: {', '.join(objs)}. A one-to-one mapping assigns each source object a distinct target object.")


def v_triples(ctx) -> None:
    _, (objs, rels) = _layout(ctx)
    st.markdown("monitors(sensor, pump): the *sensor* monitors the *pump*. The first argument is the subject; swapping arguments gives a different triple.")
    table([{"triple": f"{r}({a}, {b})", "subject": "?"} for r, a, b in rels])


def v_score_given(ctx) -> None:
    st.markdown("Mapping M-key, chosen by 'sounds like' associations: " + ", ".join(f"{a}→{b}" for a, b in S.M_KEY.items()))
    table([{"relation": f"{r}({a}, {b})", "mapped": f"{r}({S.M_KEY[a]}, {S.M_KEY[b]})"} for r, a, b in S.ALPHA_REL])


def v_score_struct(ctx) -> None:
    st.markdown("Mapping M-best: " + ", ".join(f"{a}→{b}" for a, b in S.M_BEST.items()))
    table([{"relation": f"{r}({a}, {b})", "mapped": f"{r}({S.M_BEST[a]}, {S.M_BEST[b]})"} for r, a, b in S.ALPHA_REL])


def v_search_all(ctx) -> None:
    lay = ctx.radio("tgt", "Target layout", ["Station 9", "Station 12"])
    if ctx.button("run", "Run exhaustive search (120 mappings)") or st.session_state.get(ctx.k("done")):
        st.session_state[ctx.k("done")] = True
        objs, rels = S.LAYOUTS[lay]
        r = M.search_all(S.ALPHA_OBJ, objs, S.ALPHA_REL, rels)
        table([{"relations preserved": k, "mappings": v} for k, v in r["histogram"].items()])
        st.caption(f"{r['count']} injective mappings; best score {r['best_score']} of 5; {len(r['best'])} best mapping(s).")


def v_surface(ctx) -> None:
    pick = ctx.radio("m", "Mapping", ["M-key", "M-best"])
    m = S.M_KEY if pick == "M-key" else S.M_BEST
    pres = M.preserved(m, S.ALPHA_REL, S.S9_REL)
    st.markdown(f"{pick}: preserves **{len(pres)} / 5** relations: {', '.join(r[0] for r in pres) or 'none'}.")


def v_infer(ctx) -> None:
    r = M.candidate_inferences(S.M_BEST, S.ALPHA_REL, S.S9_REL)
    st.markdown("Source relations with no target counterpart under the mapping can be carried over as candidates - hypotheses, never facts.")
    ctx.select("p", "Predicate", sorted({x[0] for x in S.ALPHA_REL}))
    st.caption(f"Engine view: {len(r['candidates'])} candidate(s), {len(r['unexplained_target'])} unexplained target relation(s). Status is 'unverified' until evidence outside this arc exists.")


def v_signoff(ctx) -> None:
    sc = ctx.slider("sc", "Preserved relations out of 5", 0, 5, 4, 1)
    st.markdown(f"{sc}/5 = {sc / 5:.2f} → **{M.strength(sc, 5)}** (thresholds: ≥1.00 strong, ≥0.80 usable with caution, ≥0.60 weak, else reject).")


# ================================================================ Mission 7: the cycle ================================================================
def v_predict_retire(ctx) -> None:
    table(case_rows())
    ctx.multiselect("ret", "Cases you would retire", list(S.CASES))
    ctx.select("why", "Main reason", ["old", "duplicate", "failed", "other"])


def v_stale(ctx) -> None:
    lim = ctx.slider("lim", "Staleness limit (days)", 100, 2000, 730, 10)
    table([{"case": c, "days since": v["days"], "stale": "yes" if v["days"] > lim else "no", "over by": max(0, v["days"] - lim)} for c, v in S.CASES.items()])
    st.caption("Rule ST1: stale iff days since is strictly greater than the limit.")


def v_dups(ctx) -> None:
    th = ctx.slider("th", "Duplicate threshold", 0.90, 1.0, 0.98, 0.005)
    pairs = M.duplicates(threshold=Fr(str(th)))
    table([{"pair": f"{a} ~ {b}", "S": fl(s), "keep (fresher)": a if S.CASES[a]["days"] < S.CASES[b]["days"] else b} for a, b, s in pairs] or [{"pair": "none at this threshold", "S": "", "keep (fresher)": ""}])
    st.caption("Rule DU1: S ≥ threshold, same solution and same outcome.")


def v_conflicts(ctx) -> None:
    c = M.contradictions()
    table([{"pair": f"{a} ~ {b}", "S": fl(s)} for a, b, s in c])
    st.caption("Rule CO1: S ≥ 0.95, same solution, different outcome. Resolve by keeping both with a conflict note - deleting the failure would hide a lesson.")


def v_trust_update(ctx) -> None:
    out = ctx.radio("o", "Outcome of the reuse", ["success", "failure"])
    sv = ctx.slider("s", "Prior successes", 0, 5, 1, 1)
    fv = ctx.slider("f", "Prior failures", 0, 5, 0, 1)
    new = M.trust(sv + (out == "success"), fv + (out == "failure"))
    st.markdown(f"T before = {fl(M.trust(sv, fv)):.4f} → T after = **{fl(new):.4f}**")


def v_retention(ctx) -> None:
    out = ctx.radio("o", "Planned outcome", ["success", "failure"])
    best = ctx.slider("best", "Best similarity to any live case", 0.50, 1.0, 0.90, 0.01)
    same = out == "success"
    st.markdown(f"Rule RT1: retain iff best S < 0.95 or the outcome differs from the retrieved case's → **{'retain' if M.retain(Fr(str(best)), same) else 'do not retain (record a reuse)'}**")


def v_capacity(ctx) -> None:
    cap = ctx.slider("cap", "Capacity", 5, 9, 7, 1)
    plan = M.capacity_plan(cap)
    st.markdown(f"Removal order for capacity {cap}: **{plan or 'none needed'}**")
    st.caption("Duplicates first (archive the older), then stale cases oldest first; failures and unresolved-conflict members are never removed.")


def v_log(ctx) -> None:
    for c in ("C2", "C8", "C3", "C6", "C1", "C7"):
        ctx.select(f"a_{c}", f"Action for {c}", ["keep", "flag_stale", "flag_conflict", "archive_duplicate", "archive_stale"])
    ctx.checkbox("cmp", "Compare with my opening prediction")


# ================================================================ Mission 8: Station 12 ===============================================================
def v_q2_card(ctx) -> None:
    st.markdown("*Station 12: vibration 7.2 mm/s, temperature up 26 °C, load 88 %, piston pump, machine over ten years old.*")
    v_query_card(ctx)


def v_q2_retrieve(ctx) -> None:
    if ctx.button("go", "Retrieve") or st.session_state.get(ctx.k("go_done")):
        st.session_state[ctx.k("go_done")] = True
        r = M.rank(S.Q2)
        table([{"rank": i + 1, "case": c, "S": fl(s)} for i, (c, s) in enumerate(r)])


def v_q2_status(ctx) -> None:
    table([{"case": c, "days since": S.CASES[c]["days"], "solution": S.CASES[c]["sol"], "type": S.CASES[c]["type"]} for c in ("C8", "C3", "C1")])
    st.caption("Apply ST1 (stale iff > 730) and A1 (replace_bearing needs the same pump type as the query) to each of the top three. Stale and applicable are independent attributes.")


def v_q2_adapt(ctx) -> None:
    src = ctx.select("src", "Source", ["C8", "C3"])
    c = S.CASES[src]
    r = M.adapt_interval(c["interval"], c["v"], S.Q2["v"])
    st.caption(f"{src}: interval {c['interval']} d, v {fl(c['v'])}; query v {fl(S.Q2['v'])}. The engine records every flag it raises in the trace.")


def v_q2_analogy(ctx) -> None:
    for o in S.ALPHA_OBJ:
        ctx.select(f"m_{o}", f"{o} →", S.S12_OBJ)
    pairs = {o: st.session_state.get(ctx.k(f"m_{o}")) for o in S.ALPHA_OBJ}
    if len(set(pairs.values())) == 5:
        st.markdown(f"Your mapping preserves **{len(M.preserved(pairs, S.ALPHA_REL, S.S12_REL))} / 5** relations.")
    else:
        st.caption("A mapping must be one-to-one: choose five different targets.")


def v_q2_conf(ctx) -> None:
    fl_ = ctx.slider("floor", "Floor", 0.20, 0.80, 0.50, 0.05)
    r = M.rank(PRACTICE)[0]
    t = M.trust(1, 0)
    rc = M.retrieval_confidence(r[1], t)
    st.markdown(f"Practice: S {fl(r[1]):.4f} x T {fl(t):.4f} = {fl(rc):.4f}; stale penalty halves it → {fl(rc / 2):.4f}.")


def v_q2_decide(ctx) -> None:
    out = ctx.radio("o", "Planned outcome", ["works", "fails"])
    st.markdown("Apply RT1 (retain), the trust revision and the capacity rule in order. After the Mission 7 plan the archive holds 7 cases (capacity 7).")
    st.caption(f"Selected plan: the adapted interval {'works' if out == 'works' else 'fails'} after verification.")


def v_commit(ctx) -> None:
    jr = ctx.api.state.get_journal()
    r = M.rank(S.Q2)
    st.markdown(f"Preview: retrieved {r[0][0]} at S {fl(r[0][1]):.4f} (stale, needs verification); adapted interval {M.adapt_interval(10, 9, Fr('7.2'))['interval']} d; flags stale_reuse.")
    table(ctx.api.base.check_rows(jr))
    if ctx.api.journal.gate_passed(jr, "m8_commit"):
        ctx.api.base.artifact_panel(ctx.iid, "cc10_case_archive_labbook.json")
