"""Panel of the depth stage CC10-M6-D1 (view `analogy`): build a mapping from the cooling-water loop to a target domain, see which relations survive, and compare it with a word-similarity mapping
and with the score of every possible one-to-one mapping."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.cognitive_computing import ccdepth_analogy as A


def _histogram(target: str, mine: int | None) -> go.Figure:
    hist: dict[int, int] = {}
    for perm_total in _all_totals(target):
        hist[perm_total] = hist.get(perm_total, 0) + 1
    xs = sorted(hist)
    fig = go.Figure(go.Bar(x=[str(x) for x in xs], y=[hist[x] for x in xs], text=[str(hist[x]) for x in xs], textposition="outside", marker=dict(color="#555555", pattern=dict(shape="/"))))
    fig.update_layout(title=f"Score of every one-to-one mapping to the {A.TARGETS[target]['name'].lower()} ({sum(hist.values())} mappings)", xaxis_title="score (relations preserved, out of 6)",
                      yaxis_title="number of mappings", height=260, margin=dict(l=10, r=10, t=50, b=40), yaxis=dict(range=[0, max(hist.values()) * 1.2]))
    return fig


def _all_totals(target: str) -> list[int]:
    from itertools import permutations
    tgt = A.TARGETS[target]
    return [A.score(dict(zip(A.SOURCE["objects"], p)), target)["total"] for p in permutations(tgt["objects"], len(A.SOURCE["objects"]))]


def panel(ctx) -> None:
    src = A.SOURCE
    st.markdown("##### The source: the " + src["name"].lower())
    st.markdown("Relations: " + "; ".join(f"`{A.rel_text(r)}`" for r in src["rels"]) + ".  Higher-order: *the push causes the delivery* (`causes(drives, feeds)`); *the restriction reduces the delivery* (`reduces(limits, feeds)`).")
    target = ctx.radio("target", "Target domain to map the loop onto", list(A.ORDER), horizontal=True, format_func=lambda k: A.TARGETS[k]["name"])
    tgt = A.TARGETS[target]
    st.markdown("Target relations: " + "; ".join(f"`{A.rel_text(r)}`" for r in tgt["rels"]) + (f".  Higher-order: {', '.join(f'`{h[0]}` between relations {h[1] + 1} and {h[2] + 1}' for h in tgt['higher'])}." if tgt["higher"] else ".  No higher-order relations."))
    st.markdown("**Your mapping** (each source part goes to a different target part):")
    cols = st.columns(len(src["objects"]))
    mapping = {}
    for col, obj in zip(cols, src["objects"]):
        with col:
            default = A.word_mapping(target)[obj]
            mapping[obj] = ctx.select(f"{target}_{obj}", f"{obj} →", list(tgt["objects"]), index=list(tgt["objects"]).index(default))
    if len(set(mapping.values())) < len(mapping):
        st.warning("Two source parts are sent to the same target part. A mapping must be one-to-one - change one of them.")
        return
    s = A.score(mapping, target)
    table = pd.DataFrame([{"source relation": r["relation"], "becomes in the target": r["mapped"], "found in the target?": "yes - preserved" if r["preserved"] else "no - missing"} for r in s["rows"]])
    st.table(table)
    hi = [f"`{src['higher'][j][0]}` holds" for j in s["higher"]]
    st.markdown(f"**Score: {s['total']} of {s['max_total']}** - {s['first_order']} of {len(src['rels'])} relations preserved and {s['systematic']} of {len(src['higher'])} higher-order relations carried over"
                + (f" ({', '.join(hi)})" if hi else "") + f".  Reading: **{A.strength(s['total'], s['max_total'])}**.")
    inf = A.inferences(mapping, target)
    if inf:
        st.markdown("Source relations with no counterpart, restated for the target (claims the analogy *suggests*, which nothing here has checked): " + "; ".join(f"`{i}`" for i in inf))
    w = A.word_mapping(target)
    ws = A.score(w, target)
    st.markdown(f"**Mapping by words alone** ({', '.join(f'{a}→{b}' for a, b in w.items())}) preserves {ws['first_order']} of {len(src['rels'])} relations: score {ws['total']} of {ws['max_total']}. "
                "It pairs parts whose names share a word and ignores every relation; where no names are shared it pairs them in the order the target lists them, which is arbitrary.")
    with st.expander("Score of every possible mapping (24 one-to-one mappings)", expanded=False):
        ctx.chart(_histogram(target, s["total"]), "hist")
    st.caption("A small hand-built fixture: relations are matched by name and argument order only, so this is a teaching model of structure mapping, not a model of how people or systems find analogies.")
