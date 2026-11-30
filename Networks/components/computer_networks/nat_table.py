"""The NAT/PAT translation table: allocation, PAT sharing, return traffic, state.

    Investigation / Sandbox
          v
    Pure translation-table functions (this module) - a real, deterministic
    NAT table model: allocate a mapping, look one up by its public side
    (return traffic), and expire idle entries
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

PUBLIC_IP = "203.0.113.10"
PORT_POOL_START = 40001


def allocate_mapping(table: list[dict[str, str]], inside_ip: str, inside_port: str,
                      destination_ip: str, destination_port: str, public_ip: str = PUBLIC_IP) -> dict[str, str]:
    """Allocate a new NAT/PAT entry, deterministically: the next unused
    translated port starting from PORT_POOL_START. This is a simplified,
    deterministic educational allocation model - production NAT devices
    use more elaborate port-allocation strategies.
    """
    used_ports = {int(entry["public_port"]) for entry in table}
    candidate = PORT_POOL_START
    while candidate in used_ports:
        candidate += 1
    entry = {
        "inside_ip": inside_ip, "inside_port": inside_port,
        "public_ip": public_ip, "public_port": str(candidate),
        "destination_ip": destination_ip, "destination_port": destination_port,
        "state": "active",
    }
    table.append(entry)
    return entry


def lookup_by_public_side(table: list[dict[str, str]], public_ip: str, public_port: str) -> dict[str, str] | None:
    """Given return traffic's destination (the public ip:port the server
    replied to), find the matching table entry - the exact operation a
    router performs to route a reply back to the correct internal host.
    """
    for entry in table:
        if entry["public_ip"] == public_ip and entry["public_port"] == public_port:
            return entry
    return None


def expire_idle_entries(table: list[dict[str, str]], idle_entry_ids: set[int]) -> list[dict[str, str]]:
    """Return a new table with entries at the given indices marked expired
    and removed - a pure function over the table, no hidden timers.
    """
    return [entry for i, entry in enumerate(table) if i not in idle_entry_ids]


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("nat_table_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"table": []}
    return all_instances[instance_id]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "table_intro")
    renderer = {
        "table_intro": _render_table_intro,
        "pat_napt": _render_pat_napt,
        "return_traffic": _render_return_traffic,
        "multi_connection": _render_multi_connection,
        "state_expiration": _render_state_expiration,
    }.get(section)
    if renderer is None:
        st.error(f"Unknown nat_table section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("nat_table_instances", {})


def _render_table(table: list[dict[str, str]]) -> None:
    if not table:
        st.caption("(no entries yet)")
        return
    st.table({
        "Inside Local": [f"{e['inside_ip']}:{e['inside_port']}" for e in table],
        "Inside Global": [f"{e['public_ip']}:{e['public_port']}" for e in table],
        "Destination": [f"{e['destination_ip']}:{e['destination_port']}" for e in table],
        "State": [e["state"] for e in table],
    })


# --- Section 1: Table Intro -----------------------------------------


def _render_table_intro(instance_id: str) -> None:
    st.markdown("#### 📋 The NAT Translation Table")
    key = f"nat_table_{instance_id}_intro"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Create the phone's translation entry, then create a second connection from a different device.",
            why="This is exactly where you'll discover how one public address can support many simultaneous connections.",
            look_for="What changes and what stays the same between the two entries.",
        )
    st.session_state[key] = True
    state = _get_state(instance_id)

    if st.button("➕ Phone connects (192.168.1.20:51542 → 93.184.216.34:443)", key=f"{key}_phone"):
        allocate_mapping(state["table"], "192.168.1.20", "51542", "93.184.216.34", "443")
    if st.button("➕ Laptop connects (192.168.1.21:51542 → 93.184.216.34:443)", key=f"{key}_laptop"):
        allocate_mapping(state["table"], "192.168.1.21", "51542", "93.184.216.34", "443")

    _render_table(state["table"])

    if len(state["table"]) >= 2:
        guidance_panel.render_explanation(
            "Both devices happened to use the exact same source port (51542) and reach the exact same "
            "destination - if the router only translated the IP address, these two connections would "
            "be indistinguishable on the public side. Notice the **translated port** is different for "
            "each entry - that's exactly what makes them distinguishable."
        )
    guidance_panel.render_next_step("See this port-sharing mechanism given its proper name.")


# --- Section 2: PAT/NAPT --------------------------------------------


def _render_pat_napt(instance_id: str) -> None:
    st.markdown("#### 🔢 PAT / NAPT")
    guidance_panel.render_task_intro(
        "Add a third device's connection and watch the table grow.",
        why="This is the mechanism that actually answers the investigation's opening mystery.",
        look_for="That every entry shares the exact same public IP, distinguished only by port.",
    )
    key = f"nat_table_{instance_id}_pat"
    state = _get_state(instance_id)

    st.info("**PAT / NAPT** - Port Address Translation / Network Address and Port Translation: many internal connections represented through one public IPv4 address, differentiated using transport-layer ports.")

    if st.button("➕ Console connects (192.168.1.23:51542 → 93.184.216.34:443)", key=f"{key}_console"):
        allocate_mapping(state["table"], "192.168.1.23", "51542", "93.184.216.34", "443")

    _render_table(state["table"])

    guidance_panel.render_explanation(
        "Every entry uses the exact same public IP address - only the port differs. This is exactly "
        "how one public IPv4 address supports many simultaneous connections at once: the port becomes "
        "the distinguishing factor, not the address."
    )
    with st.expander("📖 Learn more: PAT is not simply a synonym for all NAT"):
        st.markdown(
            "PAT/NAPT specifically involves this port-based multiplexing - it's one particular kind of "
            "NAT, not a universal synonym for the whole concept. Static and dynamic NAT (covered later "
            "in this investigation) work differently."
        )
    guidance_panel.render_next_step("Now follow one of these connections' actual reply back home.")


# --- Section 3: Return Traffic -----------------------------------------


def _render_return_traffic(instance_id: str) -> None:
    st.markdown("#### ↩️ Following the Return Traffic")
    key = f"nat_table_{instance_id}_return"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "The web server just replied. Use the table to figure out which internal device should receive it.",
            why="This is one of the most important ideas in this whole investigation - the table isn't just a record, it's what makes replies possible at all.",
            look_for="Which table entry's public side matches the reply's destination.",
        )
    st.session_state[key] = True
    state = _get_state(instance_id)
    if not state["table"]:
        allocate_mapping(state["table"], "192.168.1.20", "51542", "93.184.216.34", "443")

    entry_to_reply_to = state["table"][0]
    st.markdown("**Reply arrives at the router:**")
    st.code(f"Source: {entry_to_reply_to['destination_ip']}:{entry_to_reply_to['destination_port']}\nDestination: {entry_to_reply_to['public_ip']}:{entry_to_reply_to['public_port']}", language=None)

    _render_table(state["table"])

    looked_up = lookup_by_public_side(state["table"], entry_to_reply_to["public_ip"], entry_to_reply_to["public_port"])
    if looked_up:
        st.success(f"Table lookup: `{looked_up['public_ip']}:{looked_up['public_port']}` → `{looked_up['inside_ip']}:{looked_up['inside_port']}`")
        st.markdown(f"**The packet's destination becomes:** `{looked_up['inside_ip']}:{looked_up['inside_port']}`")

    guidance_panel.render_explanation(
        "The router uses the translation state to determine which internal connection the returning "
        "traffic belongs to - it looks up the public ip:port the reply was sent to, finds the matching "
        "entry, and rewrites the destination back to the original private address and port."
    )
    guidance_panel.render_next_step("Scale this up: watch several devices' traffic and replies happen at once.")


# --- Section 4: Multi-Connection ------------------------------------


_MULTI_DEVICES = [
    ("Phone", "192.168.1.20", "51542", "93.184.216.34", "443"),
    ("Laptop", "192.168.1.21", "58210", "142.250.72.14", "443"),
    ("Console", "192.168.1.23", "3074", "198.51.100.20", "3478"),
]


def _render_multi_connection(instance_id: str) -> None:
    st.markdown("#### 🖥️ Multiple Simultaneous Connections")
    guidance_panel.render_task_intro(
        "Connect all three devices, then click any table entry to see its full connection detail.",
        why="Real home networks have many devices talking to many different destinations at once - worth seeing that directly.",
        look_for="How every entry stays distinguishable, even with three completely different destinations involved.",
    )
    key = f"nat_table_{instance_id}_multi"
    state = _get_state(instance_id)

    for name, ip, port, dest_ip, dest_port in _MULTI_DEVICES:
        if st.button(f"➕ {name} connects", key=f"{key}_{name}"):
            allocate_mapping(state["table"], ip, port, dest_ip, dest_port)

    _render_table(state["table"])

    if state["table"]:
        labels = [f"{e['public_ip']}:{e['public_port']} (→ {e['destination_ip']})" for e in state["table"]]
        chosen = st.selectbox("Inspect an entry", labels, key=f"{key}_inspect")
        entry = state["table"][labels.index(chosen)]
        st.json(entry)

    guidance_panel.render_explanation(
        "Every entry - regardless of which device or which destination - is uniquely identified by "
        "its translated public port. This is the same table, and the same mechanism, whether it's "
        "tracking one connection or a hundred."
    )
    guidance_panel.render_next_step("See what eventually happens to an entry nobody is using anymore.")


# --- Section 5: State Expiration --------------------------------------


def _render_state_expiration(instance_id: str) -> None:
    st.markdown("#### ⏳ NAT State: Active, Idle, Expired")
    key = f"nat_table_{instance_id}_expire"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Mark an entry idle, then let it expire - watch it disappear from the table.",
            why="A NAT table can't grow forever - understanding cleanup matters for troubleshooting later, when a mapping unexpectedly seems 'missing.'",
            look_for="The state each entry moves through before it's finally removed.",
        )
    st.session_state[key] = True
    state = _get_state(instance_id)
    if not state["table"]:
        allocate_mapping(state["table"], "192.168.1.20", "51542", "93.184.216.34", "443")

    st.code("New flow\n  ↓\nTranslation entry created\n  ↓\nTraffic passes\n  ↓\nReturn traffic matched\n  ↓\nConnection ends\n  ↓\nMapping expires/removed", language=None)

    _render_table(state["table"])

    if st.button("💤 Mark first entry idle", key=f"{key}_idle") and state["table"]:
        state["table"][0]["state"] = "idle"
    if st.button("🗑️ Expire idle entries", key=f"{key}_expire"):
        idle_indices = {i for i, e in enumerate(state["table"]) if e["state"] == "idle"}
        state["table"] = expire_idle_entries(state["table"], idle_indices)

    guidance_panel.render_explanation(
        "The gateway keeps this state only as long as it's needed - once a connection ends and stays "
        "idle past some timeout, the entry is removed, and that translated port becomes available for "
        "a future connection."
    )
    with st.expander("⚠️ Actual timeout values vary"):
        st.markdown(
            "Real timeout rules vary by implementation, protocol, and connection state - there is no "
            "single universal timeout value across every NAT device. This section's manual "
            "idle/expire buttons stand in for that automatic, implementation-specific process."
        )
    guidance_panel.render_next_step("Reconnect this to something you already know: the transport-layer ports from Mission 2.")