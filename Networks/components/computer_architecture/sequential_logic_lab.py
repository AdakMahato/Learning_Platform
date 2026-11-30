"""Sequential Logic Lab: the Arc 2 engine for Experience 2.8, the arc's
major conceptual pivot - combinational vs. sequential behavior, shown
side by side before either term is used.

    Arc 2 experience 2.8
          v
    components.computer_architecture.logic_model - pure behavior functions
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.logic_model import combinational_and, toggle_lamp_next


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "comb_vs_seq")
    renderer = {"comb_vs_seq": _render_comb_vs_seq}.get(mode)
    if renderer is None:
        st.error(f"Unknown sequential_logic_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "seqlogic")


def _render_comb_vs_seq(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 💡 The Machine Has a Memory Problem")
    key = f"seqlogic_{instance_id}"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Press the SAME button twice in a row and watch the lamp on the right. Then compare it against the AND gate on the left, "
            "which you feed the exact same input value twice.",
            why="One of these two mechanisms will do the same thing both times. The other will not - even though its input didn't change either time.",
        )
    st.session_state[key] = True

    lamp_state = st.session_state.get(f"{key}_lamp", 0)

    left, right = st.columns(2)
    with left:
        st.markdown("**Combinational: AND(button, 1)**")
        button_a = int(st.checkbox("Button (left)", key=f"{key}_btn_a"))
        out_a = combinational_and(button_a, 1)
        st.metric("Output", out_a)
        st.caption("Depends only on the CURRENT input. Every time button=1, output=1 - no exceptions, no history.")

    with right:
        st.markdown("**Sequential: toggle lamp**")
        st.caption(f"Current lamp state (before pressing): **{'ON' if lamp_state else 'OFF'}**")
        if st.button("Press the button", key=f"{key}_press"):
            new_state = toggle_lamp_next(1, lamp_state)
            history = st.session_state.setdefault(f"{key}_history", [])
            history.append((lamp_state, new_state))
            st.session_state[f"{key}_lamp"] = new_state
            st.rerun()
        st.metric("Lamp state now", "ON" if lamp_state else "OFF")

    history = st.session_state.get(f"{key}_history", [])
    if history:
        st.divider()
        st.markdown("**Press history: same input (button pressed = 1) every time**")
        lines = [f"Press {i + 1}: input=1, lamp was {'ON' if before else 'OFF'} → lamp becomes {'ON' if after else 'OFF'}" for i, (before, after) in enumerate(history)]
        st.code("\n".join(lines), language=None)

        distinct_outputs = {after for _, after in history}
        if len(history) >= 2 and len(distinct_outputs) > 1:
            st.success(
                "Notice: the input was 1 every single time, but the RESULT was different depending on what the lamp was already doing. "
                "The AND gate never does this - same input, same output, always."
            )
            guidance_panel.render_explanation(
                "A mechanism whose output depends only on its current input is called **combinational logic** - the AND gate on the left. "
                "A mechanism whose behavior depends on something remembered from before is **sequential logic** - the lamp on the right. "
                "The lamp needs to be storing something (whether it's currently on or off) for this behavior to be possible at all."
            )

    if config.get("show_edge_case", True) and len(history) >= 2:
        st.divider()
        st.markdown("**Edge case:** what if you press the button twice in a row without looking away?")
        st.caption("Try it above. The lamp still toggles both times - it always reacts to the CURRENT press using whatever it currently remembers, never anything older than that.")

    # Pressing the button at least once (producing real history) is the
    # required interaction - the AND gate and lamp simply rendering at
    # their starting states is not.
    if history:
        interaction_tracking.mark_interacted(instance_id, "seqlogic")
