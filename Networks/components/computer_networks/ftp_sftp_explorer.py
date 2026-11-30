"""FTP, SFTP, control/data channels, active/passive mode, and file-transfer calculations.

    Workshop / Sandbox
          v
    components.computer_networks.application_services_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.application_services_model import transfer_time_seconds


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "ftp_motivation")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown ftp_sftp_explorer section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("ftp_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("ftp_instances", {})[instance_id] = True


# --- Section 1: FTP Motivation ------------------------------------------


def _render_ftp_motivation(instance_id: str) -> None:
    st.markdown("#### 📁 You Need to Move a Large File")
    guidance_panel.render_task_intro(
        "You need to move a large file between two machines. Could you use HTTP? Possibly. Is there something designed specifically for this?",
        why="File transfer has real, specific requirements - authentication, browsing, upload, download, listing - that a protocol designed around it handles directly.",
    )
    _mark_interacted(instance_id)

    st.info("**FTP - File Transfer Protocol** - was designed specifically around the core problem: how can a client authenticate, browse, upload, download, and list files on a remote server?")

    guidance_panel.render_next_step("Learn FTP's most commonly confusing design choice: it uses two separate connections, not one.")


# --- Section 2: FTP Control vs. Data --------------------------------------


def _render_ftp_control_vs_data(instance_id: str) -> None:
    st.markdown("#### 🔀 FTP: Control vs. Data")
    guidance_panel.render_task_intro(
        "Look at FTP's two separate connections.",
        why="This exact split explains several confusing FTP behaviors you'll see later - including a real troubleshooting scenario.",
    )
    _mark_interacted(instance_id)

    st.code("FTP Client\n  │\n  ├── Control connection\n  │\n  └── Data connection", language=None)
    st.warning("Traditional FTP separates control communication from data transfer - two genuinely different connections, not one. Modern secure file-transfer protocols don't necessarily work the same way.")

    guidance_panel.render_next_step("Learn what actually travels over the control connection.")


# --- Section 3: FTP Control Connection --------------------------------


def _render_ftp_control_connection(instance_id: str) -> None:
    st.markdown("#### 🎛️ The FTP Control Connection")
    guidance_panel.render_task_intro(
        "Look at the commands exchanged over FTP's control connection.",
        why="These commands and control messages are genuinely separate from the actual file data itself.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Traditional FTP control connection commonly uses TCP port 21.**")
    st.table({"Command": ["USER", "PASS", "LIST", "RETR", "STOR"], "Purpose": ["Provide username", "Provide password", "List files", "Retrieve (download) a file", "Store (upload) a file"]})
    st.caption("Commands/control messages ≠ actual file data - memorizing every command isn't the point here.")

    guidance_panel.render_next_step("Learn where the actual file bytes travel.")


# --- Section 4: FTP Data Connection --------------------------------------


def _render_ftp_data_connection(instance_id: str) -> None:
    st.markdown("#### 📦 The FTP Data Connection")
    guidance_panel.render_task_intro(
        "Learn where file listings and actual transferred data travel.",
        why="This separate connection is exactly what active/passive mode - covered next - is actually about.",
    )
    _mark_interacted(instance_id)

    st.info("File listings and actual data transfer use a **separate data connection** from the control connection.")
    st.caption("How that data connection actually gets established involves active and passive mode - covered next, since it has real firewall/NAT implications.")

    guidance_panel.render_next_step("Learn the two different ways this data connection can actually be established.")


# --- Section 5: Active vs. Passive FTP ------------------------------------


def _render_active_passive(instance_id: str) -> None:
    st.markdown("#### ⚖️ Active vs. Passive FTP")
    guidance_panel.render_task_intro(
        "Compare how the data connection gets established in each mode.",
        why="This distinction directly determines whether FTP works through a typical firewall/NAT setup.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Active mode:** the server initiates the data connection *toward* the client.")
    answer = st.radio("Why could this be difficult through NAT/firewalls?", ["The client's firewall/NAT often doesn't expect or allow unsolicited inbound connections", "It isn't actually difficult", "Not sure"], key=f"ftp_{instance_id}_active_q", index=None)
    if answer and "unsolicited" in answer:
        st.success("Exactly right.")

    st.markdown("**Passive mode:** the server opens a listening port for the *client* to connect to instead.")
    st.info("Passive mode is widely useful in modern firewall/NAT environments precisely because the client - not the server - initiates both connections.")

    guidance_panel.render_next_step("Apply this exact distinction to a real troubleshooting scenario.")


# --- Section 6: FTP + Firewall/NAT ----------------------------------------


def _render_ftp_firewall_nat(instance_id: str) -> None:
    st.markdown("#### 🛡️ FTP + Firewall/NAT")
    guidance_panel.render_task_intro(
        "The FTP control connection works. File listing fails.",
        why="This is a genuine multi-layer troubleshooting scenario, connecting directly to the Firewall and NAT Investigations you already completed.",
    )
    _mark_interacted(instance_id)

    st.markdown("**How can the control connection work while the data connection fails?**")
    answer = st.radio("Your reasoning", ["They're the same connection, so this shouldn't happen", "They're separate connections - the data connection alone can be blocked", "Not sure"], key=f"ftp_{instance_id}_fw_q", index=None)
    if answer and "separate" in answer:
        st.success("Exactly right - the control channel (port 21) and the data channel use genuinely separate connections, so a firewall rule or NAT behavior can allow one while blocking the other.")

    st.code("Control channel (port 21) → allowed\nData channel → blocked by firewall rule or NAT behavior", language=None)

    guidance_panel.render_next_step("Meet a fundamentally different, SSH-based approach to file transfer.")


# --- Section 7: SFTP -----------------------------------------------------


def _render_sftp(instance_id: str) -> None:
    st.markdown("#### 🔐 SFTP")
    guidance_panel.render_task_intro(
        "Read through what SFTP actually is - the name is genuinely misleading.",
        why="A very common misconception is that SFTP is just \"FTP with encryption\" - it isn't.",
    )
    _mark_interacted(instance_id)

    st.error("**SFTP is SSH File Transfer Protocol - it is NOT simply \"FTP with encryption.\"**")
    st.info("SFTP operates through SSH and uses a different protocol design entirely - not FTP's control/data connection split.")
    st.code("SFTP\n  ↓\nSSH transport\n  ↓\nTCP  (commonly port 22)", language=None)

    guidance_panel.render_next_step("Compare FTP and SFTP directly.")


# --- Section 8: FTP vs. SFTP ---------------------------------------------


def _render_ftp_vs_sftp(instance_id: str) -> None:
    st.markdown("#### 🆚 FTP vs. SFTP")
    guidance_panel.render_task_intro(
        "Compare the two side by side.",
        why="This connects everything you just learned into one clear comparison.",
    )
    _mark_interacted(instance_id)

    st.table({
        "": ["Connection model", "Security", "Design"],
        "FTP": ["Separate control/data connections", "Traditional weaknesses (unencrypted by default)", "Purpose-built file-transfer protocol"],
        "SFTP": ["Single SSH-based session", "Encrypted channel", "Runs through SSH, not a standalone protocol"],
    })
    st.caption("Neither is universally superior without context - though SFTP's security and simpler connection model make it broadly preferred in most modern contexts.")

    guidance_panel.render_next_step("Try a real interactive file transfer yourself.")


# --- Section 9: Guided File Transfer ------------------------------------


def _render_guided_transfer(instance_id: str) -> None:
    st.markdown("#### ✍️ Guided File Transfer")
    key = f"ftp_{instance_id}_guided"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Choose an action and watch the actual request/response flow.",
            why="This ties the control/data connection concept to a concrete interaction.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    action = st.selectbox("Choose an action", ["Upload", "Download", "List files", "Delete", "Rename"], key=f"{key}_action")
    st.code(f"Application request: {action.upper()}\n  ↓\nTransport connection (control, then data if needed)\n  ↓\nServer processing\n  ↓\nResponse", language=None)
    if action in ("Upload", "Download"):
        st.caption("For a large file, transfer rate and estimated time matter too - covered next.")

    guidance_panel.render_next_step("Calculate exactly how long a real file transfer takes.")


# --- Section 10: File Transfer Calculation --------------------------------


def _render_transfer_calc(instance_id: str) -> None:
    st.markdown("#### 🧮 File Transfer Calculation")
    key = f"ftp_{instance_id}_calc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different file sizes and transfer rates and watch transfer time calculated live.",
            why="This is the real arithmetic - and the real unit conversion (MB to Mb) - behind every file-transfer time estimate.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    size_mb = st.slider("File size (MB)", 10, 500, 100, step=10, key=f"{key}_size")
    rate_mbps = st.slider("Transfer rate (Mbps)", 1, 100, 20, key=f"{key}_rate")
    result = transfer_time_seconds(size_mb, rate_mbps)
    st.code(
        f"{size_mb} MB × 8 = {result['size_megabits']:.0f} Mb\n"
        f"{result['size_megabits']:.0f} Mb / {rate_mbps} Mbps = {result['seconds']:.1f} seconds",
        language=None,
    )
    st.warning("Actual transfer can be slower due to protocol overhead, congestion, retransmissions, server limitations, disk speed, latency, and other traffic.")

    guidance_panel.render_next_step("With file transfer fully covered, move to a completely different application service: email.")


_SECTION_RENDERERS = {
    "ftp_motivation": _render_ftp_motivation,
    "ftp_control_vs_data": _render_ftp_control_vs_data,
    "ftp_control_connection": _render_ftp_control_connection,
    "ftp_data_connection": _render_ftp_data_connection,
    "active_passive": _render_active_passive,
    "ftp_firewall_nat": _render_ftp_firewall_nat,
    "sftp": _render_sftp,
    "ftp_vs_sftp": _render_ftp_vs_sftp,
    "guided_transfer": _render_guided_transfer,
    "transfer_calc": _render_transfer_calc,
}