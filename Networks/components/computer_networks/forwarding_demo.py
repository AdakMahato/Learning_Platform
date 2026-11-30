"""Hub vs. switch frame-forwarding demonstration.

Shows the one behavioral difference that actually matters pedagogically:
when a frame arrives for a specific destination, a hub repeats it out
every other port (a shared medium/collision domain), while a switch learns
which port each MAC address lives on and forwards only to that port.

This is deliberately its own small component rather than a reuse of
components.computer_networks.network_graph: network_graph always highlights the shortest
path between a chosen source and destination, which cannot represent
"floods every port" behavior - that's a genuinely different thing to
simulate, not a rendering variation of the same graph. No NetworkX/Plotly
here; a handful of ports and a MAC table is simple enough for plain
Streamlit layout.
"""

from __future__ import annotations

from typing import Any

import streamlit as st


def render(config: dict[str, Any] | None = None) -> None:
    """Render the hub/switch forwarding demo.

    config:
        instance_id: namespaces state (default "default").
        mode: "hub" or "switch" (default "switch").
        ports: list of {"id", "label", "mac"} dicts - the devices attached
            to the hub/switch. Defaults to four generic PCs if omitted.
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "switch")
    ports: list[dict[str, str]] = config.get("ports") or _default_ports()

    state = _get_state(instance_id, mode)

    label = "🔀 Switch" if mode == "switch" else "🔗 Hub"
    st.markdown(f"#### {label} demo")

    port_ids = [p["id"] for p in ports]
    port_labels = {p["id"]: f"{p['label']} ({p['mac']})" for p in ports}

    col_src, col_dst = st.columns(2)
    with col_src:
        source = st.selectbox(
            "Sends from", port_ids, format_func=lambda pid: port_labels[pid],
            key=f"fwd_{instance_id}_source",
        )
    with col_dst:
        remaining = [p for p in port_ids if p != source]
        destination = st.selectbox(
            "Destined for", remaining, format_func=lambda pid: port_labels[pid],
            key=f"fwd_{instance_id}_destination",
        )

    if st.button("📤 Send frame", key=f"fwd_{instance_id}_send"):
        _send_frame(state, mode, source, destination, port_ids)
        st.rerun()

    st.divider()
    _render_ports(ports, state)

    if mode == "switch":
        st.divider()
        _render_mac_table(ports, state)

    if state["last_send"]:
        st.divider()
        _render_explanation(mode, state, port_labels)

    if st.button("↺ Reset", key=f"fwd_{instance_id}_reset"):
        st.session_state["forwarding_demo_instances"][instance_id] = _new_state()
        st.rerun()


def _default_ports() -> list[dict[str, str]]:
    return [
        {"id": "pc1", "label": "PC1", "mac": "AA:BB:CC:00:01:01"},
        {"id": "pc2", "label": "PC2", "mac": "AA:BB:CC:00:01:02"},
        {"id": "pc3", "label": "PC3", "mac": "AA:BB:CC:00:01:03"},
        {"id": "pc4", "label": "PC4", "mac": "AA:BB:CC:00:01:04"},
    ]


def _get_state(instance_id: str, mode: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("forwarding_demo_instances", {})
    state = all_instances.get(instance_id)
    if state is None or state["mode"] != mode:
        state = _new_state()
        state["mode"] = mode
        all_instances[instance_id] = state
    return state


def _new_state() -> dict[str, Any]:
    return {"mode": "switch", "mac_table": {}, "last_send": None}


def _send_frame(state: dict[str, Any], mode: str, source: str, destination: str, port_ids: list[str]) -> None:
    """Update state to reflect one frame being sent. Pure logic, no rendering."""
    if mode == "switch":
        # Learn the sender's port unconditionally - a real switch learns from
        # every frame it sees, not only ones it can already forward correctly.
        state["mac_table"][source] = True
        known_destination = destination in state["mac_table"]
        if known_destination:
            received_by = [destination]
        else:
            # Unknown destination: flood everywhere except the sender, same
            # as a hub would - this is what "learning" avoids on later sends.
            received_by = [p for p in port_ids if p != source]
        state["last_send"] = {
            "source": source, "destination": destination,
            "received_by": received_by, "known_destination": known_destination,
        }
    else:
        received_by = [p for p in port_ids if p != source]
        state["last_send"] = {
            "source": source, "destination": destination,
            "received_by": received_by, "known_destination": None,
        }


def _render_ports(ports: list[dict[str, str]], state: dict[str, Any]) -> None:
    last_send = state["last_send"]
    columns = st.columns(len(ports))
    for column, port in zip(columns, ports):
        with column:
            with st.container(border=True):
                st.markdown(f"**{port['label']}**")
                st.caption(port["mac"])
                if last_send:
                    if port["id"] == last_send["source"]:
                        st.markdown("📤 sent")
                    elif port["id"] in last_send["received_by"] and port["id"] == last_send["destination"]:
                        st.markdown("📥 received (intended)")
                    elif port["id"] in last_send["received_by"]:
                        st.markdown("📥 received (flooded)")
                    else:
                        st.caption("— idle —")
                else:
                    st.caption("— idle —")


def _render_mac_table(ports: list[dict[str, str]], state: dict[str, Any]) -> None:
    st.markdown("###### 🗂️ MAC Address Table")
    learned = [p for p in ports if p["id"] in state["mac_table"]]
    if not learned:
        st.caption("(empty - the switch hasn't seen any frames yet)")
        return
    st.table({
        "MAC Address": [p["mac"] for p in learned],
        "Port": [p["label"] for p in learned],
    })
    st.caption(
        "A switch builds this table by watching which port each source MAC "
        "address arrives on - it isn't configured by hand."
    )


def _render_explanation(mode: str, state: dict[str, Any], port_labels: dict[str, str]) -> None:
    last = state["last_send"]
    src_label = port_labels[last["source"]]
    dst_label = port_labels[last["destination"]]

    if mode == "hub":
        st.warning(
            f"{src_label} sent a frame for {dst_label} - but a hub doesn't "
            "look at addresses at all. It's a purely physical-layer device, "
            "so it repeats the electrical signal out **every other port**, "
            "whether or not that device is the intended recipient. Every "
            "attached device shares the same collision domain."
        )
        return

    if last["known_destination"]:
        st.success(
            f"{src_label} sent a frame for {dst_label}. The switch already "
            f"had {dst_label}'s MAC address in its table, so it forwarded "
            "the frame to **only that one port** - the other devices never "
            "saw it."
        )
    else:
        st.info(
            f"{src_label} sent a frame for {dst_label}, but the switch "
            f"didn't have {dst_label}'s MAC address in its table yet, so it "
            "flooded the frame to every other port - just like a hub would "
            "for this one frame. Try sending another frame to the same "
            "destination now that it's been learned."
        )