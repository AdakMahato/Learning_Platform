"""The core DHCP DORA exchange: mystery opening through full replay.

The flagship component of the "My Phone Says Connected... So Why Is Nothing
Loading?" puzzle - covers why automatic configuration is needed, who
provides it, the Discover/Offer/Request/ACK sequence (including a
sequencing puzzle and a full replay), and what DHCP actually configured.

    Puzzle / Sandbox
          v
    Shared client/lease state (this module) - one small state machine per
    instance, driving both the DORA replay and the packet inspector
          v
    components.packet_inspector.Packet - reused for every DHCP message's
    field view, not a second packet representation
          v
    components.guidance_panel - guided framing throughout

DHCP field values shown are a deliberately simplified "educational
representation," explicitly labeled as such wherever it matters -
DHCP options and real-world field population vary by client, server, and
implementation far more than this simulator models.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, packet_inspector

# --- Shared scenario data (pure) -----------------------------------------

OFFERED_CONFIG: dict[str, str] = {
    "ip": "192.168.10.42", "mask": "255.255.255.0", "gateway": "192.168.10.1",
    "dns": "192.168.10.1", "lease_hours": "8",
}

DORA_ORDER: list[str] = ["Discover", "Offer", "Request", "ACK"]


def build_dhcp_packet(message_type: str, config: dict[str, str] | None = None) -> packet_inspector.Packet:
    """Build a simplified, clearly-labeled "educational representation" of
    one DHCP message's fields - reusing components.packet_inspector's
    Packet class rather than a second packet representation. Only fields
    genuinely relevant to teaching each message's purpose are populated;
    this is not an attempt to reproduce every real-world DHCP option.
    """
    config = config or OFFERED_CONFIG
    packet = packet_inspector.Packet(label=f"DHCP {message_type}")

    packet.set_field("Ethernet", "source_mac", "Client NIC", source="Client")
    packet.set_field("Ethernet", "destination_mac",
                      "Broadcast (FF:FF:FF:FF:FF:FF)" if message_type in ("Discover", "Request") else "Client NIC",
                      source="Client" if message_type in ("Discover", "Request") else "Server")

    packet.set_field("IPv4", "source", "0.0.0.0" if message_type in ("Discover", "Request") else config["ip"] if message_type == "ACK" else "DHCP Server",
                      source="Client" if message_type in ("Discover", "Request") else "Server")
    packet.set_field("IPv4", "destination", "255.255.255.255" if message_type in ("Discover", "Request") else "Client",
                      source="Client" if message_type in ("Discover", "Request") else "Server",
                      explanation="Broadcast addressing lets the message reach a DHCP server before the client has any usable unicast address of its own.")

    packet.set_field("UDP", "source_port", "68" if message_type in ("Discover", "Request") else "67",
                      explanation="DHCPv4 clients use UDP port 68; DHCP servers use UDP port 67.")
    packet.set_field("UDP", "destination_port", "67" if message_type in ("Discover", "Request") else "68")

    packet.set_field("DHCP", "message_type", message_type.upper(), source="Client" if message_type in ("Discover", "Request") else "Server")
    packet.set_field("DHCP", "transaction_id", "0x3903F326",
                      explanation="A client-chosen identifier so the client can match responses to its own request, even if it sends more than one.")

    if message_type == "Discover":
        packet.declare_field("DHCP", "requested_ip", explanation="Usually empty on a first Discover - the client doesn't have a preference yet.")
    elif message_type == "Offer":
        packet.set_field("DHCP", "offered_ip", config["ip"], source="Server")
        packet.set_field("DHCP", "server_identifier", "DHCP Server", source="Server",
                          explanation="Identifies which server sent this offer, useful when more than one server responds.")
        packet.set_field("DHCP", "lease_time", f"{config['lease_hours']} hours", source="Server")
    elif message_type == "Request":
        packet.set_field("DHCP", "requested_ip", config["ip"], source="Client",
                          explanation="The client explicitly states which offered address it's accepting - important when multiple servers made offers.")
        packet.set_field("DHCP", "server_identifier", "DHCP Server", source="Client",
                          explanation="Tells every server which one's offer was accepted, so other servers can free their tentatively-reserved address.")
    elif message_type == "ACK":
        packet.set_field("DHCP", "your_ip", config["ip"], source="Server")
        packet.set_field("DHCP", "subnet_mask", config["mask"], source="Server")
        packet.set_field("DHCP", "router", config["gateway"], source="Server")
        packet.set_field("DHCP", "dns_server", config["dns"], source="Server")
        packet.set_field("DHCP", "lease_time", f"{config['lease_hours']} hours", source="Server")

    return packet


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("dhcp_exchange_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"dora_step": 0, "configured": False}
    return all_instances[instance_id]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "mystery_opening")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown dhcp_exchange section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("dhcp_exchange_instances", {})


def _mark_interacted(instance_id: str) -> None:
    _get_state(instance_id)


# --- Section: Mystery Opening --------------------------------------------


def _render_mystery_opening(instance_id: str) -> None:
    st.markdown("#### 📱 Connected to Wi-Fi... So Why Isn't Anything Loading?")
    guidance_panel.render_task_intro(
        "You've just connected your phone to the home Wi-Fi. Look at what it actually knows about itself.",
        why="The wireless connection working doesn't automatically mean everything else does - worth checking exactly what's still missing.",
    )
    _mark_interacted(instance_id)

    with st.container(border=True):
        st.markdown("**📱 Phone**")
        st.markdown("Connected to Wi-Fi: ✅")
        st.markdown("IP address: ❓")
        st.markdown("Subnet mask: ❓")
        st.markdown("Default gateway: ❓")
        st.markdown("DNS server: ❓")

    guidance_panel.render_observation(
        "The wireless connection itself is working - but every piece of IP configuration is still unknown."
    )
    guidance_panel.render_explanation(
        "Joining a Wi-Fi network is a **link-layer** process - your device and the access point agree "
        "to exchange frames over the radio link. That's a completely separate question from **IP-layer** "
        "configuration - what address to use, what network you're on, and how to reach anything beyond "
        "the local network. Being connected doesn't automatically answer any of those."
    )
    guidance_panel.render_next_step("Figure out exactly what information the phone actually needs before it can fully participate.")


# --- Section: What Is Missing ---------------------------------------------

_CONFIG_OPTIONS = ["IP address", "Subnet mask/prefix", "Default gateway", "DNS server", "MAC address", "Link speed", "Wi-Fi password"]
_NEEDED = {"IP address", "Subnet mask/prefix", "Default gateway", "DNS server"}
_ALREADY_HAS = {
    "MAC address": "The device already has this - it's burned into the network interface, not something the network provides.",
    "Link speed": "This is negotiated directly between the device and the access point at the link layer - not part of IP configuration.",
    "Wi-Fi password": "Already used to join the network in the first place - a separate step from IP configuration entirely.",
}


def _render_what_is_missing(instance_id: str) -> None:
    st.markdown("#### ❓ What Does the Phone Actually Need?")
    key = f"dhcp_{instance_id}_missing"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Select every item below that the phone genuinely still needs to fully participate in IP networking.",
            why="Being deliberate about exactly what's missing - not vaguely 'network stuff' - is the first real step toward understanding what has to provide it.",
            look_for="Which items the device already has some other way, versus which ones require external network information.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    selected = st.multiselect("Select what's still needed", _CONFIG_OPTIONS, key=f"{key}_select")
    if selected:
        for item in selected:
            if item in _NEEDED:
                st.markdown(f"✅ **{item}** - correctly needed.")
            else:
                st.markdown(f"⚠️ **{item}** - {_ALREADY_HAS[item]}")

        correct_selected = _NEEDED.issubset(set(selected))
        if correct_selected:
            guidance_panel.render_explanation(
                "IP address, subnet mask, default gateway, and DNS server are exactly the four pieces "
                "of configuration a device needs to fully communicate on an IP network: an identity "
                "(IP address), knowledge of its own local network (subnet mask), a way out to other "
                "networks (default gateway), and a way to resolve names to addresses (DNS server)."
            )
    guidance_panel.render_next_step("Now the real question: how is a device supposed to learn all of this automatically?")


# --- Section: Who Provides It ---------------------------------------------

_DEVICE_OPTIONS = ["Laptop", "Access Point", "Switch", "Router", "DHCP Server"]


def _render_who_provides_it(instance_id: str) -> None:
    st.markdown("#### 🤔 Who Actually Provides This Configuration?")
    key = f"dhcp_{instance_id}_who"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Pick which device/service is responsible for handing out IP configuration.",
            why="Before learning DHCP's mechanics, it's worth being clear about which role in the network actually does this job.",
            look_for="That it's a specific *service*, not automatically whichever device happens to be closest.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    choice = st.radio("Which one?", _DEVICE_OPTIONS, key=f"{key}_choice", index=None)
    if choice:
        if choice == "DHCP Server":
            st.success("Correct - a DHCP server is specifically responsible for this.")
        else:
            st.warning(f"Not quite - a {choice.lower()} doesn't provide IP configuration on its own.")

        st.markdown("### DHCP")
        st.info("**Dynamic Host Configuration Protocol** - a protocol that allows a device to obtain network configuration automatically from a DHCP service.")
        guidance_panel.render_explanation(
            "A **DHCP server** is the service responsible for handing out configuration; a **DHCP "
            "client** (your phone) is whatever requests it. Importantly, a DHCP server doesn't have "
            "to be a dedicated physical box somewhere - it commonly runs as a *service* on a home "
            "router, a firewall, or a dedicated server, depending on the network. The role matters, "
            "not the specific hardware it happens to run on."
        )
    guidance_panel.render_next_step("Now put the actual message exchange in order - before seeing it explained.")


# --- Section: DORA Sequencing Puzzle --------------------------------------

_DORA_DESCRIPTIONS = {
    "Discover": "🟦 The client looks for any DHCP server on the network.",
    "Offer": "🟩 A server responds with a candidate configuration.",
    "Request": "🟨 The client says which offer it wants to use.",
    "ACK": "🟥 The server confirms the configuration and lease.",
}


def _render_dora_sequencing(instance_id: str) -> None:
    st.markdown("#### 🧩 Reconstruct DORA")
    key = f"dhcp_{instance_id}_dora_seq"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Based only on each message's description below, put the four DHCP messages in the order you think they occur.",
            why="Reasoning through the order yourself - even if you get it wrong - makes the real sequence much more memorable than just being told.",
            look_for="Which message logically has to come first, and which one sounds like a final confirmation.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    for name, desc in _DORA_DESCRIPTIONS.items():
        st.caption(f"**{name}**: {desc}")

    order = []
    remaining = list(_DORA_DESCRIPTIONS.keys())
    for position in range(4):
        choice = st.selectbox(f"Position {position + 1}", ["—"] + remaining, key=f"{key}_pos{position}")
        if choice != "—":
            order.append(choice)

    if st.button("Submit order", key=f"{key}_submit") and len(order) == 4:
        st.session_state[f"{key}_submitted"] = order

    submitted = st.session_state.get(f"{key}_submitted")
    if submitted:
        if submitted == DORA_ORDER:
            st.success(f"Correct: {' → '.join(submitted)}")
        else:
            st.info(f"You chose: {' → '.join(submitted)}. The actual order is: **{' → '.join(DORA_ORDER)}**")
        st.markdown(
            "```\nClient\n  | DHCP Discover\n  v\nDHCP Server\n  | DHCP Offer\n  v\nClient\n  | DHCP Request\n  v\nDHCP Server\n  | DHCP ACK\n  v\nClient configured\n```"
        )
        guidance_panel.render_explanation(
            "Discover and Request both travel client→server; Offer and ACK both travel server→client - "
            "the exchange alternates direction every step. Request exists as a distinct step (rather "
            "than the client just using the offer immediately) specifically so the client can "
            "explicitly confirm its choice, which matters once you see what happens with multiple offers."
        )
    guidance_panel.render_next_step("Walk through each message individually, starting with Discover.")


# --- Section: Discover -----------------------------------------------------


def _render_discover(instance_id: str) -> None:
    st.markdown("#### 🔎 DHCP Discover")
    key = f"dhcp_{instance_id}_discover"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Inspect the Discover message's fields below.",
            why="The client doesn't yet know where the DHCP server is - notice how the addressing itself reflects that.",
            look_for="The source and destination IP addresses specifically.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    packet_inspector.render(build_dhcp_packet("Discover"), key_prefix=f"{key}_packet")

    guidance_panel.render_explanation(
        "The client has no IP address yet, so it sends from `0.0.0.0`. It doesn't know the server's "
        "address either, so it sends to the broadcast address `255.255.255.255` - reaching every "
        "device on the local network segment, since the client can't yet address anything specifically. "
        "This initial broadcast behavior is specific to how DHCPv4 discovery commonly works - it isn't "
        "true that \"DHCP always uses broadcast\" throughout its entire lifecycle, as later sections "
        "will show."
    )
    guidance_panel.render_next_step("See what a server actually offers in response.")


# --- Section: Offer -----------------------------------------------------


def _render_offer(instance_id: str) -> None:
    st.markdown("#### 📨 DHCP Offer")
    guidance_panel.render_task_intro(
        "Inspect what the server actually proposes.",
        why="An Offer bundles several genuinely different kinds of information together - worth pulling them apart.",
        look_for="Which fields are about addressing, which are about reaching other networks, and which are about the lease itself.",
    )
    _mark_interacted(instance_id)

    packet_inspector.render(build_dhcp_packet("Offer"), key_prefix=f"dhcp_{instance_id}_offer_packet")

    col1, col2, col3 = st.columns(3)
    col1.markdown(f"**Addressing**\n\nOffered IP: `{OFFERED_CONFIG['ip']}`\n\nSubnet mask: `{OFFERED_CONFIG['mask']}`")
    col2.markdown(f"**Path configuration**\n\nGateway: `{OFFERED_CONFIG['gateway']}`")
    col3.markdown(f"**Lease info**\n\nLease: `{OFFERED_CONFIG['lease_hours']} hours`")

    guidance_panel.render_explanation(
        "This single message carries several distinct kinds of information: an **address** the "
        "client could use, **network path** information (the gateway), and **lease** terms (how "
        "long this offer, if accepted, would remain valid). None of it is final yet - it's still "
        "just an offer, which is exactly why the next step exists."
    )
    guidance_panel.render_next_step("See what happens when more than one server makes an offer.")


# --- Section: Choose Offer --------------------------------------------


def _render_choose_offer(instance_id: str) -> None:
    st.markdown("#### 🤷 Multiple Offers")
    guidance_panel.render_task_intro(
        "Two DHCP servers both responded to the same Discover. Pick which offer the client should accept.",
        why="Real networks sometimes have more than one DHCP server reachable - worth seeing how that's actually resolved.",
        look_for="That there's no single 'objectively best' offer being calculated here.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Server A** (`192.168.10.50`)")
        st.caption("Offers: 192.168.10.40")
    with col2:
        st.markdown("**Server B** (`192.168.10.60`)")
        st.caption("Offers: 192.168.10.42")

    choice = st.radio("Which offer should the client accept?", ["Server A's offer", "Server B's offer"], key=f"dhcp_{instance_id}_choose", index=None)
    if choice:
        st.info(f"The client accepts **{choice}** and communicates that choice through a DHCP Request.")
        guidance_panel.render_explanation(
            "Either offer is a perfectly valid, functioning configuration - the client's exact "
            "selection behavior (which offer it picks when several arrive) depends on the specific "
            "implementation, not one universal protocol rule. What matters more than *which* offer "
            "wins is *how* the client communicates its choice - which is exactly what Request does."
        )
    guidance_panel.render_next_step("See the Request message that actually communicates this choice.")


# --- Section: Request -----------------------------------------------------


def _render_request(instance_id: str) -> None:
    st.markdown("#### 📝 DHCP Request")
    guidance_panel.render_task_intro(
        "Inspect the Request message's fields.",
        why="This is the client explicitly stating which offer it's accepting - important when more than one server might be listening.",
        look_for="The requested IP and server identifier fields specifically.",
    )
    _mark_interacted(instance_id)

    packet_inspector.render(build_dhcp_packet("Request"), key_prefix=f"dhcp_{instance_id}_request_packet")

    guidance_panel.render_explanation(
        "The Request explicitly names both the address being requested and which server's offer is "
        "being accepted. This is broadcast too, which serves a second purpose beyond just reaching "
        "the chosen server: every *other* server that made an offer also sees this broadcast Request, "
        "and can tell its own offer wasn't selected - freeing that tentatively-reserved address for "
        "someone else."
    )
    guidance_panel.render_next_step("See the server's final confirmation.")


# --- Section: ACK -----------------------------------------------------


def _render_ack(instance_id: str) -> None:
    st.markdown("#### ✅ DHCP ACK")
    key = f"dhcp_{instance_id}_ack"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Inspect the ACK message, then watch your phone's original mystery finally get resolved.",
            why="This is the moment the configuration actually becomes official.",
            look_for="The exact same four values from the very first screen, now filled in.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)
    state = _get_state(instance_id)
    state["configured"] = True

    packet_inspector.render(build_dhcp_packet("ACK"), key_prefix=f"{key}_packet")

    st.markdown("**Your phone, now:**")
    with st.container(border=True):
        st.markdown("**📱 Phone**")
        st.markdown(f"IP address: ~~❓~~ → **{OFFERED_CONFIG['ip']}**")
        st.markdown(f"Subnet mask: ~~❓~~ → **{OFFERED_CONFIG['mask']}**")
        st.markdown(f"Default gateway: ~~❓~~ → **{OFFERED_CONFIG['gateway']}**")
        st.markdown(f"DNS server: ~~❓~~ → **{OFFERED_CONFIG['dns']}**")
        st.markdown(f"Lease: **{OFFERED_CONFIG['lease_hours']} hours**")

    guidance_panel.render_explanation(
        "Every question mark from the opening mystery is now answered - and you watched exactly how, "
        "one message at a time, rather than it just happening invisibly. This full exchange is often "
        "called **DORA** - Discover, Offer, Request, ACK."
    )
    guidance_panel.render_next_step("Replay the whole exchange from the start, now that you understand every piece.")


# --- Section: Full Replay -----------------------------------------------


def _render_full_replay(instance_id: str) -> None:
    st.markdown("#### 🔁 Full DORA Replay")
    key = f"dhcp_{instance_id}_replay"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Step through the complete exchange, message by message, using the controls below.",
            why="Seeing all four messages in one continuous sequence - rather than one at a time across separate screens - should make the whole process click.",
            look_for="How the client and server state update at each step.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)
    state = _get_state(instance_id)

    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("⏭ Next message", key=f"{key}_next", disabled=state["dora_step"] >= 4):
            state["dora_step"] += 1
    with col2:
        if st.button("↻ Restart", key=f"{key}_restart"):
            state["dora_step"] = 0
    with col3:
        st.caption(f"Step {state['dora_step']} of 4")

    client_state = ["No configuration"]
    server_state = ["Idle"]
    for i, message in enumerate(DORA_ORDER[:state["dora_step"]], start=1):
        st.markdown(f"**{i}. DHCP {message}**")
        packet_inspector.render(build_dhcp_packet(message), key_prefix=f"{key}_replay_{message}")
        if message == "Discover":
            client_state.append("Broadcasting Discover")
            server_state.append("Received Discover")
        elif message == "Offer":
            client_state.append("Offer received")
            server_state.append("Tentatively reserved address")
        elif message == "Request":
            client_state.append("Requested selected offer")
            server_state.append("Received Request")
        elif message == "ACK":
            client_state.append("Fully configured")
            server_state.append("Lease active")

    st.caption(f"Client state: {client_state[-1]}  •  Server state: {server_state[-1]}")

    if state["dora_step"] >= 4:
        guidance_panel.render_explanation(
            "Four messages, alternating direction, taking the client from completely unconfigured to "
            "fully configured with a valid, time-bound lease - the entire mystery from the opening "
            "screen, resolved."
        )
    guidance_panel.render_next_step("One more question before moving on: which values did DHCP actually provide, and what happens if any of them is wrong?")


_SECTION_RENDERERS = {
    "mystery_opening": _render_mystery_opening,
    "what_is_missing": _render_what_is_missing,
    "who_provides_it": _render_who_provides_it,
    "dora_sequencing": _render_dora_sequencing,
    "discover": _render_discover,
    "offer": _render_offer,
    "choose_offer": _render_choose_offer,
    "request": _render_request,
    "ack": _render_ack,
    "full_replay": _render_full_replay,
}