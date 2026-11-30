"""SNMP: manager/agent, polling, OIDs, traps, versions, and monitoring.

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
from components.computer_networks.application_services_model import average_polling_detection_delay_s


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "snmp_motivation")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown snmp_explorer section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("snmp_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("snmp_instances", {})[instance_id] = True


# --- Section 1: SNMP Motivation --------------------------------------


def _render_snmp_motivation(instance_id: str) -> None:
    st.markdown("#### 📡 Monitoring an Entire Network")
    guidance_panel.render_task_intro(
        "A university has 100 switches, 20 routers, and 50 access points. The administrator wants uptime, interface status, traffic counters, and errors from all of them.",
        why="This shifts from applications people directly use to applications that manage the network itself.",
    )
    _mark_interacted(instance_id)

    st.markdown("**How can one monitoring system collect information from hundreds of devices?**")
    st.info("**SNMP - Simple Network Management Protocol** - was designed specifically for this.")

    guidance_panel.render_next_step("Learn the two roles involved.")


# --- Section 2: SNMP Manager / Agent ---------------------------------


def _render_manager_agent(instance_id: str) -> None:
    st.markdown("#### 👤 SNMP Manager / Agent")
    guidance_panel.render_task_intro(
        "Look at the two sides of an SNMP relationship.",
        why="This is the same client/server pattern from earlier in this Workshop, applied to network management specifically.",
    )
    _mark_interacted(instance_id)

    st.code("Monitoring Server\n(SNMP Manager)\n\n  ↓\n\nNetwork Device\n(SNMP Agent)", language=None)
    st.markdown("**Manager:** queries/receives information.")
    st.markdown("**Agent:** runs on the managed device and exposes management data according to the model.")

    guidance_panel.render_next_step("Watch the manager actually query an agent.")


# --- Section 3: SNMP Polling (interactive) -----------------------------


def _render_snmp_polling(instance_id: str) -> None:
    st.markdown("#### 📊 SNMP Polling")
    key = f"snmp_{instance_id}_polling"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Select an object to query and watch the manager's request and the agent's response.",
            why="Polling is the most basic SNMP interaction pattern - the manager asks, the agent answers.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    obj = st.selectbox("Object to query", ["Interface packets", "Interface errors", "Uptime"], key=f"{key}_obj")
    values = {"Interface packets": "1,204,556", "Interface errors": "3", "Uptime": "14 days, 6 hours"}
    st.code(f"Manager → GET {obj} → Agent\nAgent → RESPONSE: {values[obj]} → Manager", language=None)

    guidance_panel.render_next_step("Learn how SNMP actually organizes and names all this queryable data.")


# --- Section 4: OIDs -----------------------------------------------------


def _render_oids(instance_id: str) -> None:
    st.markdown("#### 🌳 OIDs — Object Identifiers")
    guidance_panel.render_task_intro(
        "Look at how SNMP-managed data is organized.",
        why="Every GET request you saw actually targets a specific object in this hierarchy - not required to memorize the exact numeric path.",
    )
    _mark_interacted(instance_id)

    st.code("System\n  ├── Uptime\nInterface\n  ├── Status\n  ├── Traffic\n  └── Errors", language=None)
    st.caption("Real OIDs are long dotted-numeric paths (e.g. 1.3.6.1.2.1...) - this simplified tree captures the organizing idea without requiring memorization.")

    guidance_panel.render_next_step("Learn that SNMP can do more than just read values.")


# --- Section 5: SNMP SET --------------------------------------------------


def _render_snmp_set(instance_id: str) -> None:
    st.markdown("#### ✏️ SNMP SET")
    guidance_panel.render_task_intro(
        "Compare GET against SET.",
        why="Not every SNMP interaction is read-only - though this Workshop only simulates a harmless example.",
    )
    _mark_interacted(instance_id)

    st.markdown("**GET:** read a value.")
    st.markdown("**SET:** request a configuration value change, where permitted.")
    key = f"snmp_{instance_id}_set"
    label = st.text_input("Simulated harmless parameter: device contact/location label", value="NOC-DataCenter-1", key=f"{key}_label")
    st.code(f"Manager → SET sysLocation = \"{label}\" → Agent\nAgent → RESPONSE: OK → Manager", language=None)
    st.session_state[key] = True
    _mark_interacted(instance_id)

    guidance_panel.render_next_step("Learn the alternative to polling: the device reporting events on its own.")


# --- Section 6: Traps / Notifications (with real timing calculation) -----


def _render_traps(instance_id: str) -> None:
    st.markdown("#### 🚨 Traps / Notifications")
    key = f"snmp_{instance_id}_traps"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Compare polling against a trap, then calculate the real timing difference.",
            why="A trap can report an event immediately - polling only discovers it at the next scheduled check.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Polling:** the manager asks. **Trap/notification:** the device reports an event on its own.")
    st.code("Interface goes down.\n\nDevice → notification → Manager (immediate)", language=None)

    interval = st.slider("Polling interval (seconds)", 10, 120, 60, key=f"{key}_interval")
    avg_delay = average_polling_detection_delay_s(interval)
    st.code(
        f"Worst-case next poll: ≈ {interval} seconds\n\n"
        f"Average detection delay (uniform event-time assumption):\n"
        f"= ({0} + {interval}) / 2\n"
        f"= {avg_delay:.0f} seconds",
        language=None,
    )
    st.caption("This is an illustrative timing model - real monitoring systems may use different polling/notification mechanisms.")

    guidance_panel.render_next_step("Learn about the different SNMP versions, and one important distinction between them.")


# --- Section 7: SNMP Versions ----------------------------------------


def _render_versions(instance_id: str) -> None:
    st.markdown("#### 🔢 SNMP Versions")
    guidance_panel.render_task_intro(
        "Read through the three SNMP versions and the one distinction that matters most.",
        why="Security is the single most important difference between the older and newer versions.",
    )
    _mark_interacted(instance_id)

    st.markdown("**SNMPv1, SNMPv2c, SNMPv3**")
    st.error("**SNMPv3 provides security mechanisms missing from the community-string model used by older versions.**")
    st.caption("Deep protocol encoding details aren't required here - the security distinction is the key takeaway.")

    guidance_panel.render_next_step("Connect SNMP to the broader practice of network monitoring.")


# --- Section 8: Network Monitoring ------------------------------------


def _render_network_monitoring(instance_id: str) -> None:
    st.markdown("#### 📈 Network Monitoring")
    guidance_panel.render_task_intro(
        "See how SNMP data actually gets used in practice.",
        why="SNMP is one mechanism among several a real monitoring system relies on.",
    )
    _mark_interacted(instance_id)

    st.code("Device metrics\n  ↓\nMonitoring system\n  ↓\nDashboard", language=None)
    st.markdown("**Examples:** interface utilization, errors, packets, status, availability.")
    st.caption("SNMP is one mechanism used by monitoring systems - not the entirety of modern observability.")

    guidance_panel.render_next_step("Clarify one more important distinction before moving on.")


# --- Section 9: Management vs. Configuration -----------------------------


def _render_management_vs_config(instance_id: str) -> None:
    st.markdown("#### ⚖️ Monitoring vs. Management/Configuration")
    guidance_panel.render_task_intro(
        "Read through this conceptual distinction.",
        why="\"What is happening?\" and \"what should the device do?\" are genuinely different questions.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Monitoring:** *\"What is happening?\"*")
    st.markdown("**Management/configuration:** *\"What should the device do?\"*")
    st.info("SNMP can support both information retrieval (GET) and controlled changes (SET), depending on implementation and policy.")

    guidance_panel.render_next_step("With every application service covered, apply everything to systematic troubleshooting.")


_SECTION_RENDERERS = {
    "snmp_motivation": _render_snmp_motivation,
    "manager_agent": _render_manager_agent,
    "snmp_polling": _render_snmp_polling,
    "oids": _render_oids,
    "snmp_set": _render_snmp_set,
    "traps": _render_traps,
    "versions": _render_versions,
    "network_monitoring": _render_network_monitoring,
    "management_vs_config": _render_management_vs_config,
}