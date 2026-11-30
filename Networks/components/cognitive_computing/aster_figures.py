"""Plotly figure factories and the pure tables behind them for Arc 0. Each figure is built FROM a pure data function so tests can assert
that what is plotted equals what the engines computed. No Streamlit imports.

Visual grammar differs per question: swim-lane incident timeline, threshold scatter with decision line, grid architecture graph,
radial mechanism map, decision ladder. Status is never colour-only: markers differ in shape and carry text.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from components.cognitive_computing import aster_architecture as arch
from components.cognitive_computing import aster_evidence as ev
from components.cognitive_computing import aster_model as model
from components.cognitive_computing import aster_scenarios as sc

C_T07, C_T03, C_ALERT, C_OK, C_UNKNOWN, C_LATER, C_NEUTRAL, C_ACCENT = (
    "#d9480f", "#1c7ed6", "#c92a2a", "#2b8a3e", "#e67700", "#7048e8", "#868e96", "#0b7285")
FONT = dict(family="Inter, Segoe UI, sans-serif", size=13)


def _base_layout(fig: go.Figure, title: str, height: int) -> go.Figure:
    fig.update_layout(title=dict(text=title, x=0.01, font=dict(size=15)), height=height, margin=dict(l=50, r=20, t=60, b=50),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=FONT,
                      legend=dict(orientation="h", yanchor="bottom", y=-0.35, x=0), hovermode="closest")
    return fig


# --- incident timeline ----------------------------------------------------------------------------------------------------------------

LANES = ("smoke", "load_kw", "operator_report", "legacy_rule", "later_record")
LANE_LABELS = {"smoke": "Smoke detector", "load_kw": "Electrical load", "operator_report": "Operator report", "legacy_rule": "Legacy rule output",
               "later_record": "Later record"}


def timeline_data(scenario_id: str, signals: list[str] | None = None, window: tuple[int, int] | None = None, hindsight: bool = False) -> dict[str, Any]:
    """Everything the timeline plots, as plain data. `signals` selects which channels are shown; `window` filters by relative minute."""
    s = sc.get_scenario(scenario_id)
    show = set(signals) if signals is not None else {"T07", "T03", "smoke", "load_kw", "operator_report", "legacy_rule"}
    inwin = lambda t: window is None or (window[0] <= t <= window[1])  # noqa: E731
    temps: dict[str, list[tuple[int, float, str]]] = {"T07": [], "T03": []}
    for t, v in s["t07_history"]:
        if "T07" in show and inwin(t):
            temps["T07"].append((t, v, sc.time_label(s, t)))
    for t, v in s["t03_history"]:
        if "T03" in show and inwin(t):
            temps["T03"].append((t, v, sc.time_label(s, t)))
    lanes: list[dict[str, Any]] = []
    smoke = sc.smoke_state(s)
    if "smoke" in show and inwin(0):
        lanes.append({"lane": "smoke", "t": 0, "state": smoke,
                      "text": {"fresh_zero": "0 (fresh)", "fresh_detected": "1 (fresh)", "unknown": "unknown (stale)"}[smoke]})
    if "load_kw" in show and inwin(0):
        lanes.append({"lane": "load_kw", "t": 0, "state": "abnormal" if model.load_is_abnormal(s["load_kw"]) else "normal", "text": f"{s['load_kw']:.1f} kW"})
    if "operator_report" in show and inwin(s["report"]["t"]):
        lanes.append({"lane": "operator_report", "t": s["report"]["t"], "state": "concerning" if s["report"]["concerning"] else "routine",
                      "text": s["report"]["text"]})
    if "legacy_rule" in show and inwin(0):
        lg = model.run_legacy(s)
        lanes.append({"lane": "legacy_rule", "t": 0, "state": "alert" if lg["alert"] else "no_alert", "text": f"A = {lg['alert']} ({lg['output']})"})
    later = None
    if hindsight and s["later_record"]:
        later = {"lane": "later_record", "t": 1, "state": "later", "text": "later record (not known at decision time)"}
        lanes.append(later)
    return {"scenario_id": scenario_id, "temps": temps, "lanes": lanes, "window": window, "hindsight": hindsight,
            "tick_text": {t: sc.time_label(s, t) for t in sorted({t for t, _ in s["t07_history"]} | {0})},
            "threshold_c": sc.DEFAULT_THRESHOLD_C}


_STATE_STYLE = {
    "fresh_zero": dict(symbol="circle-open", color=C_OK), "fresh_detected": dict(symbol="square", color=C_ALERT),
    "unknown": dict(symbol="x", color=C_UNKNOWN), "normal": dict(symbol="circle", color=C_OK), "abnormal": dict(symbol="diamond", color=C_UNKNOWN),
    "concerning": dict(symbol="triangle-up", color=C_UNKNOWN), "routine": dict(symbol="circle-open", color=C_NEUTRAL),
    "alert": dict(symbol="diamond", color=C_ALERT), "no_alert": dict(symbol="diamond-open", color=C_NEUTRAL), "later": dict(symbol="star", color=C_LATER),
}


def timeline_figure(scenario_id: str, signals: list[str] | None = None, window: tuple[int, int] | None = None, hindsight: bool = False,
                    focus: str | None = None, highlight_t: int | None = None) -> go.Figure:
    d = timeline_data(scenario_id, signals, window, hindsight)
    s = sc.get_scenario(scenario_id)
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.58, 0.42], vertical_spacing=0.08)
    for name, color in (("T07", C_T07), ("T03", C_T03)):
        pts = d["temps"][name]
        if not pts:
            continue
        emph = focus in (None, name)
        fig.add_trace(go.Scatter(x=[p[0] for p in pts], y=[p[1] for p in pts], mode="lines+markers+text", name=f"{name} (°C)",
                                 text=[f"{p[1]:.1f}" for p in pts], textposition="top center",
                                 line=dict(color=color, width=4 if emph and focus == name else 2, dash="solid" if name == "T07" else "dot"),
                                 marker=dict(size=11 if emph else 7, symbol="circle" if name == "T07" else "square", color=color),
                                 opacity=1.0 if emph else 0.35,
                                 hovertemplate=f"{name}: %{{y:.1f}} °C<br>%{{customdata}}<extra></extra>", customdata=[p[2] for p in pts]), row=1, col=1)
    fig.add_hline(y=d["threshold_c"], line_dash="dash", line_color=C_NEUTRAL, row=1, col=1,
                  annotation_text=f"legacy threshold τ = {d['threshold_c']:.1f} °C", annotation_position="bottom right")
    for lane in d["lanes"]:
        st_ = _STATE_STYLE[lane["state"]]
        fig.add_trace(go.Scatter(x=[lane["t"]], y=[LANE_LABELS[lane["lane"]]], mode="markers+text", name=LANE_LABELS[lane["lane"]],
                                 text=[lane["text"]], textposition="middle right", showlegend=False,
                                 marker=dict(size=15, symbol=st_["symbol"], color=st_["color"], line=dict(width=2, color=st_["color"])),
                                 opacity=1.0 if focus in (None, lane["lane"]) else 0.35,
                                 hovertemplate=f"{LANE_LABELS[lane['lane']]}: {lane['text']}<extra></extra>"), row=2, col=1)
    fig.add_vline(x=0, line_dash="dot", line_color=C_NEUTRAL)
    fig.add_annotation(x=0, y=1.02, yref="paper", text="decision time", showarrow=False, xanchor="left", font=dict(size=11, color=C_NEUTRAL))
    if highlight_t is not None:
        fig.add_vrect(x0=highlight_t - 0.15, x1=highlight_t + 0.15, fillcolor=C_ACCENT, opacity=0.18, line_width=0)
    lo = min([p[0] for pts in d["temps"].values() for p in pts] + [0]) - 1
    fig.update_xaxes(range=[lo, 2.5 if hindsight else 1.5], tickmode="array", tickvals=list(d["tick_text"]), ticktext=list(d["tick_text"].values()),
                     title_text="time (relative to decision time)", row=2, col=1)
    fig.update_yaxes(title_text="Temperature (°C)", range=[min(20.0, *[p[1] for pts in d["temps"].values() for p in pts] or [20.0]) - 1,
                                                          max(44.0, *[p[1] for pts in d["temps"].values() for p in pts] or [44.0]) + 1], row=1, col=1)
    fig.update_yaxes(categoryorder="array", categoryarray=[LANE_LABELS[k] for k in reversed(LANES)], row=2, col=1)
    return _base_layout(fig, f"Scenario {scenario_id} - {s['title']}", 470)


# --- threshold experiment --------------------------------------------------------------------------------------------------------------------

def threshold_points(threshold_c: float, scenario_ids: tuple[str, ...] = sc.SEEN_SCENARIO_IDS) -> list[dict[str, Any]]:
    out = []
    for sid in scenario_ids:
        s = sc.get_scenario(sid)
        a = model.threshold_alert(s["t07"], threshold_c)
        out.append({"scenario_id": sid, "t07": s["t07"], "alert": a, "margin_c": model._clean(s["t07"] - threshold_c), "title": s["title"]})
    return out


def threshold_figure(threshold_c: float, selected: str | None = None, scenario_ids: tuple[str, ...] = sc.SEEN_SCENARIO_IDS) -> go.Figure:
    pts = threshold_points(threshold_c, scenario_ids)
    fig = go.Figure()
    fig.add_hrect(y0=threshold_c, y1=sc.THRESHOLD_MAX_C + 4, fillcolor=C_ALERT, opacity=0.07, line_width=0,
                  annotation_text="rule emits ALERT (A = 1)", annotation_position="top left")
    fig.add_hline(y=threshold_c, line_color=C_NEUTRAL, line_dash="dash",
                  annotation_text=f"threshold τ = {threshold_c:.1f} °C", annotation_position="bottom right")
    fig.add_trace(go.Scatter(
        x=[p["scenario_id"] for p in pts], y=[p["t07"] for p in pts], mode="markers+text", name="T07 per scenario",
        text=[f"{p['t07']:.1f} °C<br>{'ALERT' if p['alert'] else 'no alert'}" for p in pts], textposition="top center",
        marker=dict(size=[20 if p["scenario_id"] == selected else 14 for p in pts], symbol=["diamond" if p["alert"] else "diamond-open" for p in pts],
                    color=[C_ALERT if p["alert"] else C_NEUTRAL for p in pts], line=dict(width=2, color=C_ACCENT if selected else C_NEUTRAL)),
        hovertemplate="Scenario %{x}: T07 = %{y:.1f} °C<extra></extra>"))
    fig.update_xaxes(title_text="Scenario (small illustrative set, not a representative sample)")
    fig.update_yaxes(title_text="T07 temperature (°C)", range=[sc.THRESHOLD_MIN_C - 2, sc.THRESHOLD_MAX_C + 4])
    return _base_layout(fig, "One reading, one threshold: what the legacy rule sees", 380)


# --- architecture graph ----------------------------------------------------------------------------------------------------------------------

COLS = 4


def architecture_positions(n: int) -> list[tuple[float, float]]:
    """Stable grid layout: left-to-right, wrapping every COLS nodes. Depends only on the stage count."""
    return [(i % COLS, -(i // COLS)) for i in range(n)]


def architecture_data(state: dict[str, Any]) -> dict[str, Any]:
    graph = arch.build_graph(state)
    pos = architecture_positions(len(graph["nodes"]))
    nodes = [{**n, "x": pos[i][0], "y": pos[i][1]} for i, n in enumerate(graph["nodes"])]
    return {"nodes": nodes, "edges": graph["edges"], "checks": arch.validate_pipeline(state), "faults": list(state.get("faults", []))}


def architecture_figure(state: dict[str, Any], selected: str | None = None) -> go.Figure:
    d = architecture_data(state)
    by_id = {n["id"]: n for n in d["nodes"]}
    fig = go.Figure()
    for e in d["edges"]:
        a, b = by_id[e["src"]], by_id[e["dst"]]
        style = {"flow": dict(color=C_NEUTRAL, dash="solid", width=2), "bypass": dict(color=C_ALERT, dash="dash", width=3),
                 "feedback": dict(color=C_ACCENT, dash="dot", width=2)}[e["kind"]]
        bend = {"flow": 0.0, "bypass": 0.22, "feedback": -0.22}[e["kind"]]
        mx, my = (a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2 + bend
        fig.add_annotation(x=b["x"], y=b["y"], ax=a["x"], ay=a["y"], xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3,
                           arrowwidth=style["width"], arrowcolor=style["color"], standoff=22, startstandoff=22, opacity=0.9)
        label = {"flow": "", "bypass": "DIRECT severe action", "feedback": "feedback"}[e["kind"]]
        if label:
            fig.add_annotation(x=mx, y=my, text=label, showarrow=False, font=dict(size=11, color=style["color"]), bgcolor="rgba(255,255,255,0.0)")
    colors, symbols, texts = [], [], []
    for n in d["nodes"]:
        degraded = (n["id"] == "data_quality" and not (n["attrs"].get("timestamps_kept", True) and n["attrs"].get("unknown_preserved", True))) \
            or n["attrs"].get("bypassed", False)
        tag = "FAULT" if degraded else ("worked in Arc 0" if n["readiness"] == arch.RUNS else "planned / conceptual")
        colors.append(C_ALERT if degraded else (C_ACCENT if n["readiness"] == arch.RUNS else C_NEUTRAL))
        symbols.append("square" if degraded else ("circle" if n["readiness"] == arch.RUNS else "circle-open"))
        texts.append(f"{n['order'] + 1}. {n['label']}<br><i>{tag}</i>")
    fig.add_trace(go.Scatter(x=[n["x"] for n in d["nodes"]], y=[n["y"] for n in d["nodes"]], mode="markers+text", text=texts, textposition="bottom center",
                             marker=dict(size=[30 if n["id"] == selected else 24 for n in d["nodes"]], color=colors, symbol=symbols, line=dict(width=3, color=colors)),
                             customdata=[n["id"] for n in d["nodes"]], hovertemplate="%{customdata}<extra></extra>", showlegend=False))
    rows = max(1, -(-len(d["nodes"]) // COLS))
    fig.update_xaxes(visible=False, range=[-0.6, COLS - 0.4])
    fig.update_yaxes(visible=False, range=[-(rows - 1) - 0.9, 0.5])
    return _base_layout(fig, "Aster's thinking path (generated from your selections)", 230 + 170 * rows)


# --- mechanism map (Mission 5) -----------------------------------------------------------------------------------------------------------------

MECHANISMS = (
    ("threshold", "Explicit threshold rule", "worked", "You traced and tested this in Arc 0: an engineer-written rule, A = 1 if T07 ≥ τ."),
    ("pattern", "Learned pattern detector", "upcoming", "Upcoming: parameters adjusted from examples to detect patterns in numbers (feedforward networks)."),
    ("temporal", "Temporal state / memory", "upcoming", "Upcoming: keeps context across a sequence, so a trend is not just a single reading."),
    ("retrieval", "Case retrieval", "upcoming", "Upcoming: finds prior incidents that resemble the current one."),
    ("probabilistic", "Probabilistic inference", "upcoming", "Upcoming: represents uncertainty and updates beliefs from conditional evidence."),
    ("constraint", "Constraint reasoning", "upcoming", "Conceptual preview: rejects combinations of facts that cannot all be true."),
    ("language", "Language processing", "upcoming", "Conceptual preview: extracts structured facts from operator text."),
    ("evaluation", "Evaluation / feedback", "preview", "Previewed here: comparing decisions with later outcomes (your ledger and error vocabulary)."),
)
_MECH_STATUS = {"worked": "Worked in Arc 0", "upcoming": "Upcoming (not implemented)", "preview": "Conceptual preview"}


def mechanism_map_data(selected: str | None = None) -> list[dict[str, Any]]:
    import math
    out = []
    for i, (mid, label, status, blurb) in enumerate(MECHANISMS):
        ang = 2 * math.pi * i / len(MECHANISMS) - math.pi / 2
        out.append({"id": mid, "label": label, "status": status, "status_label": _MECH_STATUS[status], "blurb": blurb,
                    "x": round(math.cos(ang), 4), "y": round(math.sin(ang), 4), "selected": mid == selected})
    return out


def mechanism_map_figure(selected: str | None = None) -> go.Figure:
    data = mechanism_map_data(selected)
    fig = go.Figure()
    for m in data:
        fig.add_trace(go.Scatter(x=[0, m["x"]], y=[0, m["y"]], mode="lines", showlegend=False, hoverinfo="skip",
                                 line=dict(color=C_ACCENT if m["status"] == "worked" else C_NEUTRAL, width=3 if m["status"] == "worked" else 1,
                                           dash="solid" if m["status"] == "worked" else "dot")))
    sym = {"worked": "star", "upcoming": "circle-open", "preview": "diamond-open"}
    fig.add_trace(go.Scatter(x=[m["x"] for m in data], y=[m["y"] for m in data], mode="markers+text", showlegend=False,
                             text=[f"{m['label']}<br><i>{m['status_label']}</i>" for m in data], textposition="top center",
                             marker=dict(size=[34 if m["selected"] else 24 for m in data], symbol=[sym[m["status"]] for m in data],
                                         color=[C_ACCENT if m["status"] == "worked" else C_NEUTRAL for m in data], line=dict(width=3, color=C_ACCENT)),
                             customdata=[m["id"] for m in data], hovertemplate="%{customdata}<extra></extra>"))
    fig.add_trace(go.Scatter(x=[0], y=[0], mode="markers+text", text=["Aster decision<br>system"], textposition="middle center", showlegend=False,
                             marker=dict(size=70, color="rgba(11,114,133,0.15)", line=dict(width=2, color=C_ACCENT)), hoverinfo="skip"))
    fig.update_xaxes(visible=False, range=[-1.7, 1.7])
    fig.update_yaxes(visible=False, range=[-1.55, 1.55], scaleanchor="x")
    return _base_layout(fig, "Mechanisms a cognitive system can combine (only one is worked in Arc 0)", 460)


# --- policy decision ladder ------------------------------------------------------------------------------------------------------------------

def ladder_data(result: dict[str, Any], upto: int) -> list[dict[str, Any]]:
    """The first `upto` rows of the decision trace (1..len), straight from the policy engine's rule list."""
    trace = model.decision_trace(result)
    return trace[:max(0, min(upto, len(trace)))]


def decision_ladder_figure(result: dict[str, Any], upto: int) -> go.Figure:
    rows = ladder_data(result, upto)
    rules = [r for r in rows if r["rule"] != "FINAL"]
    fig = go.Figure()
    ys = [r["rule"] for r in rules]
    fig.add_trace(go.Scatter(x=[model.RESPONSE_RANK[r["level"]] for r in rules], y=ys, mode="markers+text", showlegend=False,
                             text=[("FIRED  " if r["fired"] else "no  ") + r["reason"][:70] for r in rules], textposition="middle right",
                             marker=dict(size=18, symbol=["square" if r["fired"] else "square-open" for r in rules],
                                         color=[C_ALERT if r["fired"] and r["level"] == model.URGENT else C_UNKNOWN if r["fired"] and r["level"] == model.INSPECT
                                                else C_OK if r["fired"] else C_NEUTRAL for r in rules], line=dict(width=2)),
                             hovertemplate="%{y}<extra></extra>"))
    if rows and rows[-1]["rule"] == "FINAL":
        fig.add_annotation(x=model.RESPONSE_RANK[result["response"]], y=-0.7, yref="y", text=f"FINAL: {result['response']}", showarrow=True,
                           arrowhead=2, font=dict(size=14, color=C_ALERT))
    fig.update_xaxes(tickmode="array", tickvals=[0, 1, 2], ticktext=list(model.RESPONSE_LEVELS), range=[-0.4, 4.6], title_text="response level the rule maps to")
    fig.update_yaxes(autorange="reversed", categoryorder="array", categoryarray=[r["id"] for r in result["rules"]], title_text="rule (priority order)")
    return _base_layout(fig, f"Decision trace - Scenario {result['scenario_id']}", 360)


# --- tables ----------------------------------------------------------------------------------------------------------------------------------

def scenario_comparison_rows(hindsight: bool = False, scenario_ids: tuple[str, ...] = sc.SEEN_SCENARIO_IDS,
                             threshold_c: float = sc.DEFAULT_THRESHOLD_C) -> list[dict[str, Any]]:
    rows = []
    for sid in scenario_ids:
        s = sc.get_scenario(sid)
        legacy = model.run_legacy(s, threshold_c)
        pol = model.run_policy(s, {"threshold_c": threshold_c})
        rate = pol["rate_c_per_min"]
        corrob = [f"ΔT {pol['sensor_difference_c']:.1f} °C", f"smoke {sc.smoke_state(s).replace('_', ' ')}", f"load {s['load_kw']:.1f} kW",
                  f"trend {rate:.1f} °C/min" if rate is not None else f"trend {s['trend']['status'].replace('_', ' ')}"]
        row = {"scenario": sid, "T07 (°C)": s["t07"], "T03 (°C)": s["t03"], "threshold-only output": f"{legacy['output']} (A = {legacy['alert']})",
               "corroborating observations": "; ".join(corrob), "suggested next step (preview of Mission 7)": pol["response"],
               "is_threshold_alert": bool(legacy["alert"]), "needs_investigation": pol["response"] != model.MONITOR}
        if hindsight and s["hindsight"]:
            row["hindsight label (later)"] = s["hindsight"]["text"]
        rows.append(row)
    return rows


def policy_matrix_rows(settings: dict[str, Any] | None = None, scenario_ids: tuple[str, ...] = sc.SEEN_SCENARIO_IDS) -> list[dict[str, Any]]:
    rows = []
    for sid in scenario_ids:
        s = sc.get_scenario(sid)
        r = model.run_policy(s, settings)
        rows.append({"scenario": sid, "legacy output": r["legacy"]["output"], "layered response": r["response"],
                     "rules fired": ", ".join(x.split("_")[0] for x in r["fired_rule_ids"]), "evidence used": ", ".join(r["evidence_used"]),
                     "unknown / ignored": ", ".join([f"{u} (unknown)" for u in r["unknowns"]] + [f"{i} (not considered)" for i in r["evidence_ignored"]]) or "-",
                     "hindsight label": s["hindsight"]["text"] if s["hindsight"] else "not established",
                     "known limitation": _LIMITS[sid]})
    return rows


_LIMITS = {"A": "Cannot tell which of T07 / T03 is misleading; verification is needed.",
           "B": "Depends on a rising trend, abnormal load and a concerning report agreeing; thresholds are illustrative.",
           "C": "A routine reading could still hide a pattern no rule covers.",
           "D": "Escalation here depends on fresh smoke; a failed smoke channel would hide it.",
           "E": "Smoke is unknown; no policy can resolve that without a new reading."}
