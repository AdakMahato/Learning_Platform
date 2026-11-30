"""Keyboard- and touch-operable ordering control for UCS619 (replaces the ordered multiselect).

The learner builds the order explicitly: choose the next card (radio group), press "Place card"; then select a placed card (radio group) and press
"Move up" / "Move down" / "Remove". Radio groups and buttons are native controls, so Tab, Shift+Tab, Arrow keys, Enter and Space all work, including on
touch-emulated narrow viewports where the old select box was read-only. The order is the learner's own arrangement (nothing is auto-filled); the
order is kept in session state under `key` and is removed by the gate's Reset (the keys returned by `reset_keys`).
"""

from __future__ import annotations

import html

import streamlit as st


def reset_keys(key: str) -> list[str]:
    return [key, key + "_next", key + "_sel", key + "_msg"]


def apply_place(placed: list[str], card: str | None) -> tuple[list[str], str]:
    """Pure state transition: append `card` at the end (ignored when None or already placed)."""
    if not card or card in placed:
        return list(placed), "Choose a card first."
    out = list(placed) + [card]
    return out, f"Placed at position {len(out)} of the order."


def apply_move(placed: list[str], card: str | None, delta: int) -> tuple[list[str], str]:
    """Pure state transition: move `card` by delta (-1 up, +1 down); a move past either end is refused and the order is unchanged."""
    if card not in placed:
        return list(placed), "Select a placed card first."
    i = placed.index(card)
    j = i + delta
    if j < 0 or j >= len(placed):
        return list(placed), f"Already at position {i + 1}; it cannot move {'up' if delta < 0 else 'down'} further."
    out = list(placed)
    out[i], out[j] = out[j], out[i]
    return out, f"Moved to position {j + 1} of {len(out)}."


def apply_remove(placed: list[str], card: str | None) -> tuple[list[str], str]:
    if card not in placed:
        return list(placed), "Select a placed card first."
    return [c for c in placed if c != card], "Removed; the card is available to place again."


def order_widget(cards: dict[str, str], offered: list[str], key: str, label: str = "Cards") -> list[str]:
    """Render the control; returns the learner's current order (a list of card ids, possibly partial)."""
    with st.container(key=key):
        return _order_body(cards, offered, key, label)


def _order_body(cards, offered, key, label):
    ss = st.session_state
    placed: list[str] = ss.setdefault(key, [])
    k_next, k_sel, k_msg = key + "_next", key + "_sel", key + "_msg"

    def remaining():
        return [c for c in offered if c not in ss.get(key, [])]

    def _set(new, msg, sel=None):
        ss[key] = new
        ss[k_msg] = msg
        ss[k_sel] = sel if sel in new else None
        left = [c for c in offered if c not in new]
        ss[k_next] = left[0] if left else None

    def on_place():
        c = ss.get(k_next)
        new, msg = apply_place(ss.get(key, []), c)
        _set(new, f"{cards[c]}: {msg}" if c else msg, c)

    def on_move(d):
        def f():
            c = ss.get(k_sel)
            new, msg = apply_move(ss.get(key, []), c, d)
            _set(new, f"{cards[c]}: {msg}" if c else msg, c)
        return f

    def on_remove():
        c = ss.get(k_sel)
        new, msg = apply_remove(ss.get(key, []), c)
        _set(new, f"{cards[c]}: {msg}" if c else msg, None)
        if c:
            ss[k_next] = c

    left = remaining()
    if left:
        st.radio(f"{label}: choose the next card to place", left, format_func=lambda c: cards[c], index=None, key=k_next)
        st.button("Place card at the end of the order", key=key + "_place", on_click=on_place, disabled=ss.get(k_next) is None)
    else:
        st.caption("All cards are placed. Select a card below to move it, or submit.")
    if placed:
        st.radio(f"Your order: select a card to move or remove ({len(placed)} of {len(offered)} placed)", placed,
                 format_func=lambda c: f"{placed.index(c) + 1}. {cards[c]}", index=None, key=k_sel)
        sel = ss.get(k_sel)
        i = placed.index(sel) if sel in placed else None
        c1, c2, c3 = st.columns(3)
        c1.button("Move selected card up", key=key + "_up", on_click=on_move(-1), disabled=i is None or i == 0)
        c2.button("Move selected card down", key=key + "_down", on_click=on_move(+1), disabled=i is None or i == len(placed) - 1)
        c3.button("Remove selected card", key=key + "_remove", on_click=on_remove, disabled=i is None)
    else:
        st.caption("No cards placed yet.")
    msg = ss.get(k_msg)
    safe = html.escape(msg or "")
    st.markdown(f'<div role="status" aria-live="polite" style="font-size:0.875rem;opacity:0.9">{safe}</div>', unsafe_allow_html=True)
    st.caption(f"{len(placed)} of {len(offered)} cards placed.")
    return list(placed)
