"""Panel of the depth stage CC14-M6-D1 (view `nlg`): build a draft from extracted facts, read the trace back to the report, and run the executable constraints on generated, typed and fixed drafts."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from components.cognitive_computing import ccdepth_nlg as N

LABELS = {"required": "Required facts present", "unsupported": "No unsupported claim", "length": "Within the word limit", "format": "Required format"}
FAILS = {"required": "is missing a required fact", "unsupported": "makes a claim that no fact supports", "length": "is over the word limit", "format": "does not have the required format"}


def _report(res: dict) -> None:
    st.table(pd.DataFrame([{"constraint": LABELS[k], "result": "pass" if v["pass"] else "FAIL", "what the checker found": v["detail"]} for k, v in res["results"].items()]))
    if res["passed"]:
        st.success("Every constraint passes.")
    else:
        st.warning("This draft " + " and ".join(FAILS[k] for k, v in res["results"].items() if not v["pass"]) + ".")


def panel(ctx) -> None:
    f = N.facts()
    st.markdown("##### Represented facts (read from report R15 by the Arc 14 extractor)")
    st.table(pd.DataFrame([{"fact": N.SLOT_LABEL[k], "value": v["value"], "read from (sentence:characters)": v["evidence"] or "-"} for k, v in f.items()]))
    with st.expander("The eight sentences of report R15", expanded=False):
        for i, s in enumerate(N.REPORT, 1):
            st.markdown(f"s{i}. {s}")
    st.markdown("##### Constraints the draft must meet")
    c1, c2 = st.columns(2)
    with c1:
        limit = int(ctx.slider("limit", "Word limit", 8, 30, N.MAX_WORDS, 1))
    st.markdown(f"Required facts: **{', '.join(N.REQUIRED)}**.  Every claim the checker recognises must be supported by a fact.  Format: starts with `{N.PREFIX}` and ends with a full stop.  Word limit: **{limit}**.")
    st.markdown("##### Build a draft")
    plan = ctx.multiselect("plan", "Facts to include", ["incident", "device", "time", "person", "status", "alarms"], default=["incident", "device", "time"], format_func=lambda k: N.SLOT_LABEL[k])
    style = ctx.radio("style", "Style", ["alert", "plain"], horizontal=True, format_func=lambda s: "with the ALERT: prefix" if s == "alert" else "plain")
    extras = tuple(e for e in N.EXTRAS if ctx.checkbox("extra_" + e, f"Add a {e} phrase (\"{N.EXTRAS[e]}\") that no fact supports"))
    draft = N.realise(list(plan), style, extras)
    st.markdown(f"**Generated draft:** {draft['text'] or '(nothing selected)'}")
    if draft["trace"]:
        st.table(pd.DataFrame([{"phrase": t["phrase"], "comes from": t["source"], "source characters": t["evidence"] or "no source"} for t in draft["trace"]]))
    _report(N.check(draft["text"], max_words=limit))
    st.markdown("##### Check a draft of your own")
    own = st.text_area("Type a draft to check (up to 300 characters)", key=ctx.k("own"), max_chars=300, placeholder="ALERT: Fault near compressor at 21:05.")
    if own.strip():
        _report(N.check(own.strip(), max_words=limit))
    st.markdown("##### Five drafts to examine")
    pick = ctx.select("fixed", "Draft", list(N.DRAFTS), index=0)
    st.markdown(f"**{pick}:** {N.DRAFTS[pick]}")
    _report(N.check(N.DRAFTS[pick], max_words=N.MAX_WORDS))
    st.caption("The checker reads surface forms against small word lists. It cannot tell whether the facts themselves are right, and a claim phrased in words it does not list would pass. Rule-based; no language is understood.")
