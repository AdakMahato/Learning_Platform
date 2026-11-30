"""Panel of the depth stage CC14-M7-D1 (view `fiction`): play the stateful night at Station 12, replay choice sequences, and read the exhaustive check of the world's rules. Play state is session-only."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.cognitive_computing import ccdepth_fiction as F


def _state_rows(states: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([{"after choice": i, "turn": s["turn"], "pressure": s["pressure"], "vent": "open" if s["vent"] else "closed", "turns the vent has been open": s["vent_turns"],
                          "crew at station": s["crew"], "turns until crew back": s["away"], "inspected": "yes" if s["inspected"] else "no"} for i, s in enumerate(states)])


def _pressure_chart(states: list[dict]) -> go.Figure:
    fig = go.Figure(go.Scatter(x=[s["turn"] for s in states], y=[s["pressure"] for s in states], mode="lines+markers", line=dict(color="#1f77b4", width=3), name="pressure"))
    fig.add_hline(y=9, line=dict(color="#d62728", dash="dash"), annotation_text="rupture at 9", annotation_position="top left")
    fig.add_hline(y=6, line=dict(color="#2ca02c", dash="dot"), annotation_text="safe handover at 6 or below (after inspection)", annotation_position="bottom right")
    fig.update_layout(title="Pressure by turn along this story", xaxis_title="turn", yaxis_title="pressure", yaxis=dict(range=[-0.5, 10.5]), xaxis=dict(range=[-0.2, F.T_MAX + 0.2]),
                      height=260, margin=dict(l=10, r=10, t=50, b=40), showlegend=False)
    return fig


def _exhaustive(variant: str) -> None:
    e = F.explore(variant)
    st.markdown(f"**Exhaustive check of the rules ({F.VARIANTS[variant]}):** {e['states']} reachable states; "
                f"dead ends (a non-final state with no available choice): {e['dead_ends']}.")
    st.table(pd.DataFrame([{"ending": name, "reachable?": "yes" if name in e["endings"] else "NO - unreachable", "final states reaching it": e["endings"].get(name, 0),
                            "fewest choices": e["min_steps"].get(name, "-")} for name in F.ENDINGS]))
    st.table(pd.DataFrame([{"invariant": text, "times broken over all transitions": e["violations"].get(k, 0), "status": "holds" if not e["violations"].get(k) else "BROKEN"} for k, text in F.INVARIANTS.items()]))


def panel(ctx) -> None:
    st.markdown("##### The rules of the world")
    st.markdown("Pressure starts at 5. Each turn a closed vent lets it rise by 1; an open vent lowers it by 1; opening the vent lowers it by one more that turn. "
                "A vent that has been open for **three turns in a row** ices open and the low-pressure trip shuts the compressor down. Sending the crew takes the one crew away for two turns; "
                "when it returns the compressor is inspected. Pressure of 9 ruptures a seal. A handover is safe when the compressor is inspected and the pressure is 6 or below. The shift ends after turn 8.")
    variant = ctx.radio("variant", "Rule set", list(F.VARIANTS), horizontal=False, format_func=lambda v: F.VARIANTS[v])
    pkey = ctx.k("path")
    if st.session_state.get(pkey + "_variant") != variant:
        st.session_state[pkey] = []
        st.session_state[pkey + "_variant"] = variant
    path: list[str] = st.session_state.setdefault(pkey, [])
    res = F.play(path, variant)
    states = res["states"]
    s = states[-1]
    st.markdown("##### Play")
    away = f", away for {s['away']} more turn(s)" if s["away"] else ""
    vent = "open" if s["vent"] else "closed"
    insp = "inspected" if s["inspected"] else "not yet inspected"
    st.markdown(f"Turn **{s['turn']}** - pressure **{s['pressure']}** - vent **{vent}** (open for {s['vent_turns']} turns) - crew at station **{s['crew']}**{away} - compressor {insp}.")
    end = res["ending"]
    if end:
        st.info(f"**Ending: {end}.** {F.ENDING_TEXT[end]}")
        if ctx.button("again", "Start the night again"):
            st.session_state[pkey] = []
            st.rerun()
    else:
        cols = st.columns(len(F.ACTIONS))
        for col, a in zip(cols, F.ACTIONS):
            with col:
                ok = a in F.allowed(s, variant)
                if ctx.button("act_" + a, F.ACTION_TEXT[a], disabled=not ok):
                    st.session_state[pkey] = path + [a]
                    st.rerun()
        if len(path):
            if ctx.button("undo", "Undo the last choice"):
                st.session_state[pkey] = path[:-1]
                st.rerun()
    if path:
        st.caption("Your choices so far: " + ", ".join(path))
        ctx.chart(_pressure_chart(states), "pressure")
    st.markdown("##### Replay a sequence")
    seq_text = st.text_input("Choices to replay from the start (open, close, wait, dispatch - separated by commas)", value="dispatch, open", key=ctx.k("replay"), max_chars=200)
    seq = [t.strip().lower() for t in seq_text.split(",") if t.strip()]
    if len(seq) > 20:
        st.warning("Replay at most 20 choices.")
    else:
        bad = [t for t in seq if t not in F.ACTIONS]
        if bad:
            st.warning("Unknown choice: " + ", ".join(bad) + ". Use open, close, wait or dispatch.")
        else:
            r = F.play(seq, variant)
            st.table(_state_rows(r["states"]))
            st.markdown(f"**Replay ending: {r['ending'] or 'the story is not over yet'}**" + (f" - {r['error']}" if r["error"] else ""))
    _exhaustive(variant)
    st.caption("A deliberately small deterministic world: the same choices always give the same story, which is what makes a replay a test. Nothing here is a model of a real compressor.")
