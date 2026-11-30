"""Educational encapsulation / decapsulation explorer.

A stateful, step-by-step walkthrough of how application data gets wrapped
with protocol information moving down the stack (encapsulation), and how a
receiver unwraps those same layers in reverse (decapsulation), built
entirely on top of existing pieces:

    Mission / Sandbox / Concepts
          v
    Encapsulation walkthrough (this module) - owns step state only
          v
    Packet (components.packet_inspector) - frame field state, not owned here
          v
    Packet Inspector - the only Streamlit-aware field rendering
          v
    components.guidance_panel - the only Streamlit-aware instructional framing

This module never renders packet fields or instructional panels itself; it
drives packet_inspector.Packet/render() and guidance_panel's functions
through their public APIs, and only owns what's genuinely specific to this
walkthrough: which step the student is on, and the fixed example message
used throughout.

This is a deliberately simplified educational abstraction, not a protocol
implementation:
- Only one representative field set per layer is shown (not every possible
  header field).
- The Ethernet "trailer" is represented as a single frame-check-sequence
  field, not a bit-accurate CRC.
- No real transmission, timing, or loss occurs - see the "experiments"
  section for guided what-if reasoning instead.

Reusable well beyond Mission 2: nothing here hard-codes a specific mission,
scenario, or fixed pair of endpoints beyond the example values used to
illustrate each layer.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, packet_inspector

# --- Step sequence --------------------------------------------------------

ENCAP_STEPS: tuple[str, ...] = (
    "app_data",
    "payload_intro",
    "header_intro",
    "tcp_added",
    "ip_added",
    "ethernet_added",
    "bits",
)

DECAP_STEPS: tuple[str, ...] = (
    "frame_received",
    "ethernet_stripped",
    "ip_stripped",
    "tcp_stripped",
    "app_data_recovered",
)

STEPS: tuple[str, ...] = ENCAP_STEPS + DECAP_STEPS

STEP_LABELS: dict[str, str] = {
    "app_data": "1. Application data",
    "payload_intro": "2. What's a payload?",
    "header_intro": "3. What's a header?",
    "tcp_added": "4. TCP header added",
    "ip_added": "5. IP header added",
    "ethernet_added": "6. Ethernet header/trailer added",
    "bits": "7. Bits on the wire",
    "frame_received": "8. Frame received",
    "ethernet_stripped": "9. Ethernet layer removed",
    "ip_stripped": "10. IP layer removed",
    "tcp_stripped": "11. TCP layer removed",
    "app_data_recovered": "12. Application data recovered",
}

# Example application-layer message, fixed for the whole walkthrough - not a
# real HTTP parser, just illustrative example data.
APP_DATA_TEXT = "GET /index.html\nHost: example.com"

# Example addressing used to illustrate each layer.
SOURCE_PORT = "49512"
DEST_PORT = "80"
SEQUENCE_NUMBER = "1000"
SOURCE_IP = "192.168.1.42"
DEST_IP = "203.0.113.10"
TTL = "64"
SOURCE_MAC = "AA:BB:CC:11:22:33"
DEST_MAC = "AA:BB:CC:00:00:FF"


# --- Simulation state (pure logic, no Streamlit) --------------------------


def _get_sim_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("encap_sim_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"step": "app_data"}
    return all_instances[instance_id]


def _step_index(step: str) -> int:
    return STEPS.index(step)


def _can_advance(sim: dict[str, Any]) -> bool:
    return _step_index(sim["step"]) < len(STEPS) - 1


def _can_go_back(sim: dict[str, Any]) -> bool:
    return _step_index(sim["step"]) > 0


def _advance(sim: dict[str, Any]) -> None:
    index = _step_index(sim["step"])
    if index + 1 < len(STEPS):
        sim["step"] = STEPS[index + 1]


def _go_back(sim: dict[str, Any]) -> None:
    index = _step_index(sim["step"])
    if index > 0:
        sim["step"] = STEPS[index - 1]


def is_complete(instance_id: str) -> bool:
    """Whether the student has walked all the way through both encapsulation
    and decapsulation. Used by the Mission Engine to gate stage progression.
    """
    sim = st.session_state.get("encap_sim_instances", {}).get(instance_id)
    if sim is None:
        return False
    return sim["step"] == STEPS[-1]


# --- Packet building (delegates display to packet_inspector) --------------


# Explicit per-step layer visibility - deliberately not inferred from a
# "not in" exclusion list, since encapsulation and decapsulation steps
# aren't symmetric in a way that a single simple test can capture safely
# (e.g. TCP is present through most of decapsulation, then absent for its
# last two steps) - a bug here would silently mis-teach the very thing this
# component exists to make concrete.
_LAYER_VISIBILITY: dict[str, tuple[bool, bool, bool]] = {
    # step: (include_tcp, include_ip, include_ethernet)
    "app_data": (False, False, False),
    "payload_intro": (False, False, False),
    "header_intro": (False, False, False),
    "tcp_added": (True, False, False),
    "ip_added": (True, True, False),
    "ethernet_added": (True, True, True),
    "bits": (True, True, True),
    "frame_received": (True, True, True),
    "ethernet_stripped": (True, True, False),
    "ip_stripped": (True, False, False),
    "tcp_stripped": (False, False, False),
    "app_data_recovered": (False, False, False),
}


def _build_packet_for_step(step: str) -> packet_inspector.Packet:
    """Build the packet exactly as it should look at the given step.

    Encapsulation steps accumulate layers top-down (Application, then
    Transport, then IP, then Ethernet). Decapsulation steps remove them in
    the same order they were added, outside-in, mirroring how a real
    receiver processes a frame.
    """
    packet = packet_inspector.Packet(label="Browser request to example.com")
    include_tcp, include_ip, include_ethernet = _LAYER_VISIBILITY[step]

    packet.set_field("Application", "content", APP_DATA_TEXT, source="Browser")

    if include_tcp:
        packet.set_field("TCP", "source_port", SOURCE_PORT, source="Browser's operating system")
        packet.set_field("TCP", "destination_port", DEST_PORT, source="Browser's operating system",
                          explanation="Port 80 is the conventional port for plain HTTP.")
        packet.set_field("TCP", "sequence_number", SEQUENCE_NUMBER, source="TCP",
                          explanation="Identifies this data's position in the connection's byte stream.")
        packet.set_field("TCP", "flags", "ACK", source="TCP",
                          explanation="This example represents ordinary data sent on an already-established connection.")

    if include_ip:
        packet.set_field("IP", "source_ip", SOURCE_IP, source="Laptop")
        packet.set_field("IP", "destination_ip", DEST_IP, source="Laptop")
        packet.set_field("IP", "ttl", TTL, source="IP",
                          explanation="Time to Live - decremented by every router the packet passes through, so it can't loop forever.")
        packet.set_field("IP", "protocol", "TCP", source="IP header",
                          explanation="Tells the receiving IP layer which transport protocol to hand this packet's payload to.")

    if include_ethernet:
        packet.set_field("Ethernet", "source_mac", SOURCE_MAC, source="Laptop's network interface")
        packet.set_field("Ethernet", "destination_mac", DEST_MAC, source="Local router's network interface",
                          explanation="The frame's destination MAC is the next hop on the local link, not the final server.")
        packet.set_field("Ethernet", "ethertype", "0x0800", source="IPv4 EtherType")
        packet.set_field("Ethernet", "frame_check_sequence", "(checksum)", source="Ethernet",
                          explanation="A trailer added after the payload, used to detect transmission errors - shown here as a placeholder, not a real checksum.")

    return packet


# --- Step content (instructional text) -------------------------------------

_LOOK_FOR: dict[str, str] = {
    "app_data": "This is just text right now - nothing has been added to it yet.",
    "payload_intro": "The application data hasn't changed at all - only the word we use for it has.",
    "header_intro": "Still no new bytes yet - this step is just naming the piece that's about to appear.",
    "tcp_added": "The Packet Inspector now shows a new TCP section above the application data.",
    "ip_added": "A new IP section appeared above TCP - and the whole thing is now called a packet.",
    "ethernet_added": "A new Ethernet section appeared, and there's a trailer this time too, not just a header.",
    "bits": "Nothing new to inspect here - every layer you've built is about to become electrical/radio signal.",
    "frame_received": "This is the exact same frame you just built, now arriving at the server.",
    "ethernet_stripped": "The Ethernet section is gone - the server used it, then discarded it.",
    "ip_stripped": "The IP section is gone too - only TCP and the application data remain.",
    "tcp_stripped": "The TCP section is gone - only the original application data is left.",
    "app_data_recovered": "This is exactly the same text the browser started with, all the way back at step 1.",
}

_WHY: dict[str, str] = {
    "app_data": "Your browser wants to send a request to a web server. That request has to travel through several networking layers - let's see what each one adds.",
    "payload_intro": "\"Payload\" means the useful data being carried by a protocol. Right now, the application data is about to become the transport layer's payload.",
    "header_intro": "A header is control information placed before the payload, so a protocol can process and deliver it. You're about to see one get added for real.",
    "tcp_added": "TCP needs to know which application on each end this data belongs to, and where it fits in the conversation - that's what its header carries.",
    "ip_added": "IP needs to know where this packet is ultimately going, across potentially many networks - information TCP doesn't carry.",
    "ethernet_added": "Ethernet only cares about the next hop on the local link, not the final destination - a completely different job from IP's.",
    "bits": "Every layer you just built ultimately has to travel as an electrical signal, radio wave, or pulse of light on physical media.",
    "frame_received": "The server has received the frame. Now it needs to work backward through the exact same layers, in reverse, to get back to the original request.",
    "ethernet_stripped": "The Ethernet header did its job (local delivery) the moment the frame arrived - the server strips it to see what's inside.",
    "ip_stripped": "The IP header did its job (getting the packet to this device) - the server strips it to find out which transport protocol comes next.",
    "tcp_stripped": "The TCP header did its job (identifying the connection and data position) - stripping it reveals the original application data.",
    "app_data_recovered": "This is decapsulation, completed: the server has recovered exactly what the browser originally sent.",
}

_LEARN_MORE: dict[str, str] = {
    "app_data": (
        "Application data is whatever a program actually wants to say - a request, a message, "
        "a file chunk. At this point it's just text; none of the networking layers below have "
        "touched it yet."
    ),
    "payload_intro": (
        "The term \"payload\" is relative, not absolute: to the transport layer, the application "
        "data is its payload. Once TCP wraps it, the resulting TCP segment becomes *IP's* payload. "
        "Each layer only cares about delivering whatever payload it's handed - it doesn't need to "
        "understand what's inside."
    ),
    "header_intro": (
        "`[ Header ][ Payload ]` is the basic shape every layer follows. A header is placed *before* "
        "the payload and contains exactly the control information that layer's protocol needs to do "
        "its job - nothing more. Different protocols' headers contain different fields, because "
        "different layers solve different problems."
    ),
    "tcp_added": (
        "TCP (Transmission Control Protocol) is a transport-layer protocol. Its header identifies "
        "which application on each end this data is for (via port numbers), where this data falls "
        "in an ordered byte stream (sequence number), and control information like acknowledgment "
        "flags. `Application Data → [TCP Header][Application Data] → TCP Segment`."
    ),
    "ip_added": (
        "IP (Internet Protocol) is a network-layer protocol. Its header adds source and destination "
        "IP addresses, so the packet can be routed between networks - something TCP's header doesn't "
        "handle at all. `TCP Segment → [IP Header][TCP Segment] → IP Packet`."
    ),
    "ethernet_added": (
        "Ethernet is a link-layer protocol concerned only with local, link-layer delivery - getting "
        "a frame to the next device on the same physical network, not the packet's ultimate "
        "destination. Its header adds MAC addresses; its trailer adds error-detection information. "
        "`IP Packet → [Ethernet Header][IP Packet][Ethernet Trailer] → Ethernet Frame`."
    ),
    "bits": (
        "However it's carried - electrical voltage on copper, light pulses on fiber, radio waves for "
        "Wi-Fi - the Ethernet frame is ultimately transmitted as a stream of bits, encoded as some "
        "physical signal. This platform doesn't simulate physical-layer signal encoding in detail; "
        "the idea that \"it eventually becomes a signal\" is what matters at this level."
    ),
    "frame_received": (
        "Decapsulation is the reverse of encapsulation: the receiver strips off each layer's header "
        "(and, for Ethernet, trailer) in the opposite order they were added, using the information in "
        "each header to decide what to do next - which is exactly why headers exist in the first "
        "place."
    ),
    "ethernet_stripped": (
        "The network interface reads the Ethernet header, confirms the frame was meant for this "
        "device (or was broadcast/multicast), checks the trailer for transmission errors, then passes "
        "everything else up to the IP layer."
    ),
    "ip_stripped": (
        "The IP layer reads its header, confirms the packet has actually arrived at the right "
        "destination IP, checks the protocol field to know this is TCP, and passes the remaining data "
        "up to TCP."
    ),
    "tcp_stripped": (
        "TCP reads its header, uses the port number to hand the data to the correct application, uses "
        "the sequence number to place it correctly in the byte stream, and passes the remaining "
        "payload - the original application data - up to that application."
    ),
    "app_data_recovered": (
        "The application on the receiving end now has exactly the data the sending application "
        "started with. Every header along the way did its job and was then discarded - none of them "
        "are part of \"the message\" itself, only the delivery mechanism around it."
    ),
}

_NEXT: dict[str, str] = {
    "app_data": "Let's give this piece of data a name.",
    "payload_intro": "Now let's give the piece that gets added a name too.",
    "header_intro": "Time to add a real header: TCP's.",
    "tcp_added": "Now let's add IP's header on top of that.",
    "ip_added": "Now let's add Ethernet's header (and trailer) on top of that.",
    "ethernet_added": "One more step: what happens to this frame physically.",
    "bits": "The frame has arrived at the server. Let's watch it get unwrapped.",
    "frame_received": "Let's strip the outermost layer first: Ethernet.",
    "ethernet_stripped": "Next, let's strip the IP layer.",
    "ip_stripped": "Next, let's strip the TCP layer.",
    "tcp_stripped": "One layer left - let's recover the original application data.",
    "app_data_recovered": "Try the guided experiments below, or reset to run through it again.",
}


# --- Rendering --------------------------------------------------------


def render(config: dict[str, Any] | None = None) -> None:
    """Render the interactive encapsulation/decapsulation walkthrough.

    config:
        instance_id: namespaces state (default "default").
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    sim = _get_sim_state(instance_id)
    step = sim["step"]

    st.markdown("#### 📦 Encapsulation & Decapsulation")
    st.caption("What happens to your browser's request on the way out - and on the way in.")

    if step == "app_data":
        guidance_panel.render_task_intro(
            "Watch a simple web request get wrapped, layer by layer, on its way out - "
            "then unwrapped the same way when it arrives.",
            why=_WHY["app_data"],
        )

    _render_progress(step)
    st.divider()

    if step == "frame_received":
        st.info(
            "🌍 **The server has received the frame.** What happens next? Let's find out by "
            "moving backward through the same layers."
        )

    packet = _build_packet_for_step(step)
    packet_inspector.render(packet, key_prefix=f"{instance_id}_encap_packet")

    st.divider()
    guidance_panel.render_observation(_LOOK_FOR[step])
    guidance_panel.render_explanation(_WHY[step])
    with st.expander("📖 Learn more"):
        st.markdown(_LEARN_MORE[step])
    guidance_panel.render_next_step(_NEXT[step])

    st.divider()
    _render_controls(instance_id, sim)

    if is_complete(instance_id):
        st.divider()
        _render_experiments(instance_id)


def _render_progress(step: str) -> None:
    phase = "Encapsulation (sending)" if step in ENCAP_STEPS else "Decapsulation (receiving)"
    st.caption(f"**{phase}** — {STEP_LABELS[step]}")
    lines = []
    for s in STEPS:
        marker = "●" if _step_index(s) <= _step_index(step) else "○"
        lines.append(f"{marker} {STEP_LABELS[s]}")
    with st.expander("Full step list", expanded=False):
        st.markdown("  \n".join(lines))


def _render_controls(instance_id: str, sim: dict[str, Any]) -> None:
    key = f"encap_{instance_id}"
    prev_col, next_col, reset_col = st.columns(3)
    with prev_col:
        if st.button("← Previous Step", key=f"{key}_prev", disabled=not _can_go_back(sim)):
            _go_back(sim)
            st.rerun()
    with next_col:
        if st.button("Next Step →", key=f"{key}_next", disabled=not _can_advance(sim)):
            _advance(sim)
            st.rerun()
    with reset_col:
        if st.button("↺ Reset", key=f"{key}_reset"):
            sim["step"] = STEPS[0]
            st.rerun()


# --- Guided experiments -----------------------------------------------


def _render_experiments(instance_id: str) -> None:
    st.markdown("##### 🧪 Guided experiments")
    st.caption("A few guided what-ifs, now that you've seen the whole round trip.")

    with st.expander("Experiment 1: Remove the TCP layer"):
        st.markdown("**Which information would be missing if the application data had no transport-layer support?**")
        answer = st.radio(
            "Pick one:",
            [
                "Nothing important - IP and Ethernet cover everything",
                "Which application/process the data is for, and TCP's connection-tracking mechanisms",
                "The destination IP address",
            ],
            key=f"encap_{instance_id}_exp1", index=None,
        )
        if answer is not None:
            if answer.startswith("Which application"):
                st.success(
                    "Correct. Without TCP's header, there'd be no port numbers (so the receiving "
                    "device couldn't tell which application the data is for) and none of TCP's "
                    "sequence-number/acknowledgment/flag mechanisms - IP and Ethernet don't provide "
                    "any of that."
                )
            else:
                st.warning(
                    "Not quite - IP handles addressing and Ethernet handles local delivery, but "
                    "neither one identifies *which application* the data belongs to, or tracks "
                    "position in a byte stream. That's specifically TCP's job."
                )

    with st.expander("Experiment 2: Change the destination IP"):
        st.caption("The IP layer's fields change - but the application data underneath never does.")
        alt_ip = st.selectbox(
            "Pick a different destination IP:", ["203.0.113.10", "198.51.100.25", "192.0.2.77"],
            key=f"encap_{instance_id}_exp2",
        )
        st.table({"Field": ["Destination IP"], "Value": [alt_ip]})
        st.info(
            f"Changing the destination IP to `{alt_ip}` only affects the **IP layer** - it changes "
            "where the packet is routed. The TCP segment and application data inside it are "
            "completely unaffected; IP doesn't know or care what it's carrying."
        )

    with st.expander("Experiment 3: Change the local destination MAC"):
        st.caption("MAC addresses only matter for the next hop on the local link - not the final destination.")
        alt_mac = st.selectbox(
            "Pick a different destination MAC (a different local router/next hop):",
            ["AA:BB:CC:00:00:FF", "AA:BB:CC:00:01:10", "AA:BB:CC:00:02:20"],
            key=f"encap_{instance_id}_exp3",
        )
        st.table({"Field": ["Destination MAC"], "Value": [alt_mac]})
        st.info(
            f"Changing the destination MAC to `{alt_mac}` only changes which device receives this "
            "frame *on the local network* - it does not change the packet's final IP destination. "
            "This is exactly why MAC addresses are described as local/link-layer addressing, and IP "
            "addresses as end-to-end logical addressing: they answer completely different questions."
        )