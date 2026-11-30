"""CLI terminal shell - the one Streamlit-aware layer for Diagnostic Mode.

Renders a scrollback transcript, a command-line input, and a running
history - purely a presentation/input layer. Every command's actual
behavior lives in components.computer_networks.cli_commands, which this module calls into
and never duplicates.

    Sandbox / (future) mission stages
          v
    Terminal transcript state (this module) - one list of {prompt, output}
    entries per instance_id, plus the running history list
          v
    components.computer_networks.cli_commands.run_command() - the only place command logic
    actually lives
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks import cli_commands

PROMPT = f"{cli_commands.DEVICE_CONFIG['hostname']}>"

_STARTER_HINTS = ["ipconfig", "ping 192.168.1.1", "route print", "help"]


def _get_state(instance_id: str, state_overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("cli_terminal_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {
            "transcript": [],  # list of {"prompt": str, "output": list[str]}
            "history": [],
            "input_counter": 0,
            **(state_overrides or {}),
        }
    return all_instances[instance_id]


def is_complete(instance_id: str) -> bool:
    """Whether the student has successfully run at least one real command
    (not just opened the terminal). Used by the Mission Engine to gate
    stage progression.
    """
    state = st.session_state.get("cli_terminal_instances", {}).get(instance_id)
    return bool(state and state["history"])


def render(config: dict[str, Any] | None = None) -> None:
    """Render a CLI terminal.

    config:
        instance_id: namespaces state (default "default").
        intro: optional guided task-intro text shown above the terminal
            the first time it's opened (default: a generic exploration prompt).
        why: optional "why does this matter" text for the same guided
            intro panel (default: a generic explanation of the terminal's
            relationship to the rest of the platform's simulators).
        look_for: optional "what to look for" text for the same panel
            (default: a generic "try help" suggestion).
        state_overrides: optional dict merged into this instance's state
            the FIRST time it's created (e.g. {"device_config": {...},
            "network_faults": {...}}) - lets a caller like
            components.computer_networks.cli_challenge inject a specific fault scenario's
            data, which components.computer_networks.cli_commands' handlers read in
            preference to their own defaults. A plain Sandbox terminal
            session never sets this, so its behavior is unaffected.
        show_hints: whether to show the "Try: ..." starter-command
            suggestions when nothing has been run yet (default True) -
            a challenge scenario typically sets this False, since showing
            generic starter commands would give away that investigation
            is even possible before the student decides to try it.
        show_learn_mode_toggle: whether to show the Learn Mode checkbox
            (default True). To default Learn Mode ON for a guided lesson,
            pass state_overrides={"learn_mode": True} rather than a
            separate config key - it's the same override mechanism
            everything else in this config already uses.
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _get_state(instance_id, config.get("state_overrides"))

    st.markdown("#### 🖥️ Diagnostic Mode")
    key = f"cli_{instance_id}"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            config.get("intro", "Use the terminal below to investigate this device - type real commands, not menu clicks."),
            why=config.get("why", "Every simulator elsewhere in this platform reuses this exact same underlying logic - this is the command-line way of driving it."),
            look_for=config.get("look_for", "Try 'help' first to see what's available."),
        )
    st.session_state[key] = True

    st.caption("📐 Simulated CLI: a small, fixed set of commands over a fixed simulated device and network - not a real shell.")

    if config.get("show_learn_mode_toggle", True):
        state["learn_mode"] = st.checkbox(
            "📖 Learn Mode (show a short explanation after each command)",
            value=state.get("learn_mode", False), key=f"cli_{instance_id}_learn_toggle",
        )

    _render_transcript(state)
    _render_input(instance_id, state)

    if not state["history"] and config.get("show_hints", True):
        st.caption("Try: " + "  •  ".join(f"`{h}`" for h in _STARTER_HINTS))


def _render_transcript(state: dict[str, Any]) -> None:
    lines = []
    for entry in state["transcript"]:
        lines.append(f"{PROMPT} {entry['prompt']}")
        lines.extend(entry["output"])
    if not lines:
        lines = [f"{PROMPT} _"]
    st.code("\n".join(lines), language="shell-session")


def _render_input(instance_id: str, state: dict[str, Any]) -> None:
    input_key = f"cli_{instance_id}_input_{state['input_counter']}"
    command_line = st.text_input(PROMPT, key=input_key, label_visibility="collapsed", placeholder="Type a command (try 'help')...")

    col1, col2 = st.columns([1, 5])
    with col1:
        run_clicked = st.button("Run ▶", key=f"cli_{instance_id}_run_{state['input_counter']}")
    with col2:
        if st.button("↺ Reset terminal", key=f"cli_{instance_id}_reset"):
            state["transcript"] = []
            state["history"] = []
            state["input_counter"] += 1
            st.rerun()

    if run_clicked and command_line.strip():
        output = cli_commands.run_command(command_line, state)
        state["history"].append(command_line)
        if state.pop("_clear_requested", False):
            state["transcript"] = []
        else:
            state["transcript"].append({"prompt": command_line, "output": output})
        state["input_counter"] += 1
        st.rerun()