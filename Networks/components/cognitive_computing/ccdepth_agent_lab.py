"""Panel of the depth stage CC14-M8-D1 (view `agent`): send a request to the local language-agent workflow, read the plan, the steps and the provenance of every line, and see what a damaged input does."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from components.cognitive_computing import ccdepth_agent as A

OWN = "Type my own request"


def _short(v, n: int = 90) -> str:
    t = str(v)
    return t if len(t) <= n else t[: n - 1] + "…"


def panel(ctx) -> None:
    st.markdown("##### The router's rules")
    st.table(pd.DataFrame([{"tool": A.TOOL_TEXT[t], "runs when the request contains": ", ".join(f'"{w}"' for w in words)} for t, words in A.RULES]
                          + [{"tool": "all five tools", "runs when the request contains": '"handover"'}]))
    st.caption("The controlled generator needs the extractor's facts, so asking for the generator also runs the extractor; the constraint checker always follows the generator. Tools run in the order extractor, sentiment scorer, summariser, generator, checker.")
    c1, c2 = st.columns(2)
    with c1:
        choice = ctx.select("req", "Request", list(A.REQUESTS) + [OWN], index=3, format_func=lambda k: A.REQUESTS[k] if k in A.REQUESTS else OWN)
        if choice == OWN:
            request = st.text_input("Your request (up to 120 characters)", key=ctx.k("own_req"), max_chars=120, value="Draft a message and a digest")
        else:
            request = A.REQUESTS[choice]
    with c2:
        kind = ctx.radio("kind", "Report received by the agent", list(A.RECEIVED), horizontal=False, format_func=lambda k: A.RECEIVED[k])
    tools = A.plan(request)
    st.markdown(f"**Request:** {request}  \n**Plan:** {A.plan_text(tools)}")
    if not tools:
        st.warning("No rule matches this request, so the agent runs no tool. A keyword router cannot understand a request it has no word for.")
        return
    out = A.execute(request, kind)
    with st.expander("The report the agent received", expanded=kind == "truncated"):
        for i, s in enumerate(out["sentences"], 1):
            st.markdown(f"s{i}. {s}")
    st.markdown("##### The steps, each with its inputs and the sentences it rests on")
    st.table(pd.DataFrame([{"step": s["id"], "tool": A.TOOL_TEXT[s["tool"]], "reads": ", ".join(s["inputs"]), "settings": s["params"], "result": _short(s["output"]), "sentences it rests on": ", ".join(s["sources"]) or "-"} for s in out["steps"]]))
    st.markdown("##### The answer, line by line")
    st.table(pd.DataFrame([{"line": l["text"], "produced by": f"{A.TOOL_TEXT[l['tool']]} ({l['step']})", "rests on sentences": ", ".join(l["sources"]) or "-"} for l in out["lines"]]))
    pick = ctx.select("inspect", "Inspect a step", [s["id"] for s in out["steps"]], index=0)
    step = next(s for s in out["steps"] if s["id"] == pick)
    st.markdown(f"**{pick} - {A.TOOL_TEXT[step['tool']]}.** Full result: `{step['output']}`")
    for sid in step["sources"]:
        st.markdown(f"- {sid}: {out['sentences'][int(sid[1:]) - 1]}")
    if kind == "truncated" and "check" in {s["tool"] for s in out["steps"]}:
        st.info("The constraint check compares the draft with the extractor's facts, and those facts came from the shortened report. Compare the alert with the complete report to see what the check cannot know.")
    st.caption("A rule-based router over local, deterministic tools: no language model, no network and no deployment outside this app. The router matches keywords; it does not understand the request.")
