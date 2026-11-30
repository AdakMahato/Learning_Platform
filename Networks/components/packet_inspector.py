"""Generic multi-layer packet representation and its Packet Inspector UI.

Two concerns are kept deliberately separate, mirroring components/network_graph.py:

  - Packet / PacketLayer / PacketField: a plain, protocol-agnostic model of a
    packet's fields and their current state (populated or not, where a value
    came from, why it has that value, and which simulation step set it). No
    Streamlit code, so it can be built and tested independently of rendering.
  - render(): the only Streamlit-aware layer. Displays a Packet read-only,
    distinguishing populated from unpopulated fields without ever exposing
    raw Python dicts to the student.

This is NOT a protocol simulator. No ARP/DNS/TCP behavior lives here - a
future simulation calls packet.set_field(...) as it runs, and this component
displays whatever state that simulation has reached. build_sample_arp_request
below exists only to exercise the Inspector before that simulation exists.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import streamlit as st

# --- Packet data model ------------------------------------------------


@dataclass
class PacketField:
    """A single named field within a protocol layer.

    value=None means "not yet populated" - this is distinct from a field
    that was explicitly set to an empty string, so the Inspector can tell
    "unknown" apart from "known but blank".
    """

    name: str
    value: Any | None = None
    source: str | None = None       # e.g. "Sender", "ARP Reply", "DHCP"
    explanation: str | None = None  # short "why this field has this value"
    step: int | None = None         # simulation step at which it was set

    @property
    def is_populated(self) -> bool:
        return self.value is not None


@dataclass
class PacketLayer:
    """An ordered collection of fields belonging to one protocol layer."""

    name: str  # e.g. "Ethernet", "ARP", "IPv4", "TCP"
    fields: dict[str, PacketField] = field(default_factory=dict)

    def ensure_field(self, field_name: str) -> PacketField:
        """Return the named field, creating it (unpopulated) if it doesn't exist yet."""
        if field_name not in self.fields:
            self.fields[field_name] = PacketField(name=field_name)
        return self.fields[field_name]


class Packet:
    """A generic, multi-layer packet whose fields populate over time.

    Layers are created on first use (e.g. packet.layer("ARP")), so new
    protocol layers can be introduced later without changing this class.
    """

    def __init__(self, label: str = "Packet") -> None:
        self.label = label
        self._layers: dict[str, PacketLayer] = {}

    def layer(self, name: str) -> PacketLayer:
        """Return (creating if needed) the named layer, in insertion order."""
        if name not in self._layers:
            self._layers[name] = PacketLayer(name=name)
        return self._layers[name]

    @property
    def layers(self) -> list[PacketLayer]:
        return list(self._layers.values())

    def set_field(
        self,
        layer: str,
        field: str,
        value: Any,
        source: str | None = None,
        explanation: str | None = None,
        step: int | None = None,
    ) -> None:
        """Populate (or update) a single field within a layer.

        Example:
            packet.set_field(
                layer="ARP", field="target_mac", value="AA:BB:CC:DD:EE:FF",
                source="ARP Reply",
            )
        """
        packet_field = self.layer(layer).ensure_field(field)
        packet_field.value = value
        if source is not None:
            packet_field.source = source
        if explanation is not None:
            packet_field.explanation = explanation
        if step is not None:
            packet_field.step = step

    def declare_field(self, layer: str, field: str, explanation: str | None = None) -> None:
        """Declare that a field exists but is not yet known.

        Useful for showing "<not yet known>" placeholders for fields a
        future simulation step will populate (e.g. an ARP target MAC before
        the reply arrives), without inventing a value.
        """
        packet_field = self.layer(layer).ensure_field(field)
        if explanation is not None:
            packet_field.explanation = explanation


# --- Sample data (for demo/testing only, not a protocol simulation) -------


def build_sample_arp_request(sender_ip: str, sender_mac: str, target_ip: str) -> Packet:
    """Build a small in-progress "ARP request" packet, for demos and tests.

    This is not the ARP simulation itself - just a realistic example packet
    used to exercise the Packet Inspector before that simulation is built.
    An ARP request is carried inside an Ethernet frame, so both layers are
    populated; the target's MAC address is unknown until a reply arrives.
    """
    packet = Packet(label="ARP Request")

    packet.set_field("Ethernet", "source_mac", sender_mac, source="Sender NIC")
    packet.set_field(
        "Ethernet", "destination_mac", "FF:FF:FF:FF:FF:FF",
        source="ARP broadcast convention",
        explanation="ARP requests are sent to the Ethernet broadcast address "
        "since the sender doesn't know who owns the target IP yet.",
    )
    packet.set_field("Ethernet", "ethertype", "0x0806", source="ARP EtherType")

    packet.set_field("ARP", "operation", "Request", source="Sender")
    packet.set_field("ARP", "sender_mac", sender_mac, source="Sender")
    packet.set_field("ARP", "sender_ip", sender_ip, source="Sender")
    packet.declare_field(
        "ARP", "target_mac",
        explanation="This is what the sender is trying to learn - it's "
        "unknown until an ARP reply arrives.",
    )
    packet.set_field(
        "ARP", "target_ip", target_ip, source="Sender",
        explanation="The sender is asking which device owns this IP address.",
    )
    return packet


# --- Field label formatting -------------------------------------------

_ACRONYMS = {"ip", "mac", "ttl", "tcp", "udp", "arp", "dns", "http", "mtu"}
_LABEL_OVERRIDES = {"ethertype": "EtherType"}


def _pretty_field_name(name: str) -> str:
    """Turn a snake_case field name into a readable label, e.g.

    "source_mac" -> "Source MAC", "ethertype" -> "EtherType".
    """
    if name in _LABEL_OVERRIDES:
        return _LABEL_OVERRIDES[name]
    words = name.split("_")
    return " ".join(word.upper() if word.lower() in _ACRONYMS else word.capitalize() for word in words)


# --- Rendering ----------------------------------------------------------


def render(packet: Packet, key_prefix: str = "packet_inspector") -> None:
    """Render a read-only, layered view of a packet's current field state.

    Populated fields show their value with a source note; unpopulated
    fields show a clear "not yet known" placeholder. Neither ever exposes
    the underlying dict/dataclass directly.
    """
    st.markdown(f"##### 📦 {packet.label}")

    if not packet.layers:
        st.caption("This packet has no fields yet.")
        return

    for layer in packet.layers:
        st.markdown(f"**{layer.name}**")
        for packet_field in layer.fields.values():
            _render_field(packet_field, key_prefix)
        st.divider()


def _render_field(packet_field: PacketField, key_prefix: str) -> None:
    label = _pretty_field_name(packet_field.name)
    label_col, value_col = st.columns([1, 2])

    with label_col:
        st.caption(label)

    with value_col:
        if packet_field.is_populated:
            st.markdown(f"`{packet_field.value}` ✓")
            meta_bits = []
            if packet_field.source:
                meta_bits.append(f"from {packet_field.source}")
            if packet_field.step is not None:
                meta_bits.append(f"step {packet_field.step}")
            if meta_bits:
                st.caption(" • ".join(meta_bits))
        else:
            st.markdown("*&lt;not yet known&gt;* …")

    if packet_field.explanation:
        with st.expander("Why?", expanded=False, key=f"{key_prefix}_{packet_field.name}_why"):
            st.caption(packet_field.explanation)