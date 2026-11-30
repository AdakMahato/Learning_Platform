"""Small shared Streamlit helpers for the Aster components: telemetry cards, status chips, notices. Restrained, theme-neutral styling
(semi-transparent neutrals); status is always conveyed by an icon AND text, never colour alone.
"""

from __future__ import annotations

import html
from typing import Any

import streamlit as st

from components.cognitive_computing import aster_evidence as ev
from components.cognitive_computing import aster_model as model
from components.cognitive_computing import aster_scenarios as sc

_CSS = """
<style>
.aster-card{border:1px solid rgba(128,128,128,.40);border-radius:10px;padding:.55rem .75rem;background:rgba(128,128,128,.08);min-height:4.6rem}
.aster-card .k{font-size:.74rem;letter-spacing:.04em;text-transform:uppercase;opacity:.75}
.aster-card .v{font-size:1.25rem;font-weight:650;line-height:1.35}
.aster-card .n{font-size:.78rem;opacity:.8}
.aster-alert{border-left:5px solid #c92a2a}.aster-warn{border-left:5px solid #e67700}.aster-ok{border-left:5px solid #2b8a3e}
.aster-later{border-left:5px dashed #7048e8}.aster-neutral{border-left:5px solid #868e96}
.aster-banner{border:1px dashed rgba(128,128,128,.55);border-radius:8px;padding:.4rem .7rem;font-size:.82rem;opacity:.9}
.aster-chip{display:inline-block;border:1px solid rgba(128,128,128,.5);border-radius:999px;padding:0 .55rem;font-size:.78rem;margin-right:.3rem}
@media (max-width:640px){.aster-card .v{font-size:1.05rem}}
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def banner() -> None:
    st.markdown(f'<div class="aster-banner">ⓘ {html.escape(sc.FICTIONAL_NOTE)}</div>', unsafe_allow_html=True)


def card(label: str, value: str, note: str = "", tone: str = "neutral") -> str:
    return (f'<div class="aster-card aster-{tone}"><div class="k">{html.escape(label)}</div>'
            f'<div class="v">{html.escape(value)}</div><div class="n">{html.escape(note)}</div></div>')


def telemetry_cards(scenario_id: str, include_report: bool = True) -> None:
    """Compact telemetry for one scenario: value, unit, time and freshness; unknown and fresh-zero are visibly different."""
    s = sc.get_scenario(scenario_id)
    legacy = model.run_legacy(s)
    smoke = sc.smoke_state(s)
    smoke_card = {"fresh_zero": ("0 · not detected", "fresh reading", "ok", "✓"), "fresh_detected": ("1 · DETECTED", "fresh reading", "alert", "⚠"),
                  "unknown": ("unknown", "stale: no fresh reading", "warn", "?")}[smoke]
    t = sc.time_label(s, 0)
    cols = st.columns(4)
    cols[0].markdown(card("T07 · east exhaust path", f"{s['t07']:.1f} °C", f"{t} · rule: {'⚠ ALERT' if legacy['alert'] else '✓ no alert'}",
                          "alert" if legacy["alert"] else "ok"), unsafe_allow_html=True)
    cols[1].markdown(card("T03 · equipment-room core", f"{s['t03']:.1f} °C", f"{t} · independent sensor", "neutral"), unsafe_allow_html=True)
    cols[2].markdown(card("Smoke detector", f"{smoke_card[3]} {smoke_card[0]}", smoke_card[1], smoke_card[2]), unsafe_allow_html=True)
    abnormal = model.load_is_abnormal(s["load_kw"])
    cols[3].markdown(card("Electrical load", f"{s['load_kw']:.1f} kW", "above usual range" if abnormal else "within usual range", "warn" if abnormal else "ok"),
                     unsafe_allow_html=True)
    if include_report:
        st.markdown(f"**Operator report ({t}):** “{s['report']['text']}”")
    trend = s["trend"]
    if trend["kind"] != "numeric_from_history":          # B's rate is computed in Mission 3, never pre-announced here
        st.caption(f"Recent T07 trend: {trend['note']}.")


def chip(text: str) -> str:
    return f'<span class="aster-chip">{html.escape(text)}</span>'


def evidence_card_html(item: dict[str, Any], selected: bool = False) -> str:
    icon = {"fresh": "●", "unknown": "?", "derived": "ƒ", "proposed": "◇", "later": "⏳"}.get(item["status"], "●")
    tone = {"unknown": "warn", "later": "later", "derived": "neutral", "proposed": "neutral"}.get(item["status"], "ok")
    border = "outline:2px solid #0b7285;" if selected else ""
    return (f'<div class="aster-card aster-{tone}" style="{border}"><div class="k">{html.escape(ev.SOURCE_LABELS[item["source"]])} · '
            f'{html.escape(item["time_label"])}</div><div class="v" style="font-size:1rem">{icon} {html.escape(item["value_or_summary"])}</div>'
            f'<div class="n">{html.escape(ev.STATUS_LABELS[item["status"]])} · {html.escape(ev.ROLE_LABELS[item["role"]])}</div></div>')


def passed_box(text: str) -> None:
    st.success(text, icon="✅")


def hint_box(text: str) -> None:
    st.info(text, icon="💡")
