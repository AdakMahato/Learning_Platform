"""Shared stack-visualization helper for every Arc 9 UI component (spec
S44: the learner must SEE the actual stack symbols, never merely a size
counter) - one rendering function, reused everywhere, so the visual
vocabulary for "what does the stack look like right now" never drifts
between components. Backed directly by toc_stack_model.Stack - never a
second, decorative stack representation."""

from __future__ import annotations

import streamlit as st

from components.theory_of_computation import toc_stack_model as sm

_MAX_SHOWN = 12


def render_stack(stack: sm.Stack, *, label: str = "Stack", key: str | None = None) -> None:
    top_to_bottom = stack.display_top_to_bottom()
    st.markdown(f"**{label} (top → bottom):**")
    shown = top_to_bottom[:_MAX_SHOWN]
    lines = ["TOP"] + [f"  {s}" for s in shown]
    if len(top_to_bottom) > _MAX_SHOWN:
        lines.append(f"  … ({len(top_to_bottom) - _MAX_SHOWN} more below)")
    lines.append("BOTTOM")
    st.code("\n".join(lines), language=None)


def render_three_layer(state: str, remaining_input: str, stack: sm.Stack, *,
                        state_label: str = "STATE", input_label: str = "INPUT") -> None:
    """The three-band layout every major PDA visualization must expose
    (spec S7): input, finite control, stack, side by side."""
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(f"**{state_label}**")
        st.code(state, language=None)
    with col2:
        st.markdown(f"**{input_label}**")
        st.code(remaining_input if remaining_input else "(empty)", language=None)
    with col3:
        render_stack(stack)


def stack_string(stack: sm.Stack) -> str:
    """A compact single-line top-to-bottom string, for Case File records
    and table cells where the full boxed view would be too large."""
    return "".join(stack.display_top_to_bottom())
