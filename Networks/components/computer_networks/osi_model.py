"""The shared data/logic module for "Seeing the Whole Network — The OSI Model."

This is a CONSOLIDATION workshop - it does not reimplement DNS, TCP,
VLAN, STP, NAT, firewall, or any other protocol engine already built in
this course. Every "concept" entry below points to a real activity_id
that must exist in courses/computer_networks/course.yaml; validate_links()
is the actual audit function that proves this, rather than assuming it.
"""

from __future__ import annotations

from typing import Any

# --- The seven OSI layers, mapped to real, already-built activities -------

OSI_LAYERS: tuple[dict[str, Any], ...] = (
    {
        "number": 7, "name": "Application", "pdu": "Message / Data",
        "responsibility": "Provides network services directly to applications - the layer users and programs actually interact with.",
        "problem_solved": "How do applications actually request and provide services over a network?",
        "examples": ["A browser requesting a web page", "An email client submitting a message", "A resolver looking up a domain name"],
        "devices": ["Application servers, gateways operating at this level (though many devices span multiple layers)"],
        "misconception": "\"DNS is Layer 3\" and \"HTTP is Layer 4\" are both false - DNS and HTTP are application-layer protocols, regardless of which transport protocol carries them.",
        "concepts": [
            {"name": "DNS", "activity_id": "dns_workshop"},
            {"name": "HTTP/HTTPS", "activity_id": "website_request"},
            {"name": "FTP/SFTP, SMTP, POP3/IMAP, SNMP, sockets, proxies, P2P", "activity_id": "application_services_workshop"},
        ],
    },
    {
        "number": 6, "name": "Presentation", "pdu": "Message / Data",
        "responsibility": "Classically responsible for data representation, encoding, translation, compression, and encryption/decryption.",
        "problem_solved": "How do two systems agree on how data is represented, so bytes mean the same thing on both ends?",
        "examples": ["Character encoding", "Data serialization formats", "Compression before transmission"],
        "devices": [],
        "misconception": "\"TLS is exactly Layer 6\" is an oversimplification - modern Internet stacks generally don't implement a separate, standalone Presentation Layer; encryption/compression concerns are commonly handled within application protocols or libraries instead.",
        "concepts": [
            {"name": "TLS/encryption concepts (as a connected idea, not a strict Layer 6 mapping)", "activity_id": "security_protocols_workshop"},
        ],
    },
    {
        "number": 5, "name": "Session", "pdu": "Message / Data",
        "responsibility": "Classically responsible for establishing, managing, and synchronizing communication sessions between two systems.",
        "problem_solved": "How do two systems keep track of an ongoing, multi-exchange conversation?",
        "examples": ["An application-level session token", "A TLS session being resumed"],
        "devices": [],
        "misconception": "Modern Internet protocol stacks do not necessarily implement a distinct, standalone Session Layer - session-like concerns are commonly handled by applications or by lower-layer protocol state instead.",
        "concepts": [
            {"name": "Application-level session/state management", "activity_id": "application_services_workshop"},
            {"name": "TLS session concepts", "activity_id": "security_protocols_workshop"},
        ],
    },
    {
        "number": 4, "name": "Transport", "pdu": "Segment (TCP) / Datagram (UDP)",
        "responsibility": "Provides end-to-end communication between applications, using ports to distinguish them - reliably (TCP) or not (UDP).",
        "problem_solved": "How does data get from the correct application on one host to the correct application on another, over a network that itself can lose and reorder packets?",
        "examples": ["A TCP handshake establishing a reliable connection", "Sequence numbers and ACKs tracking delivery", "A UDP datagram sent with no delivery guarantee"],
        "devices": [],
        "misconception": "\"TCP is Layer 3\" is false - TCP (and UDP) are transport-layer protocols; IP is the network-layer protocol beneath them.",
        "concepts": [
            {"name": "TCP: ports, sockets, sequence numbers, ACKs, flow/congestion control, MSS", "activity_id": "tcp_workshop"},
            {"name": "UDP (compared directly against TCP)", "activity_id": "tcp_workshop"},
        ],
    },
    {
        "number": 3, "name": "Network", "pdu": "Packet",
        "responsibility": "Provides logical addressing and routing - moving packets across multiple networks toward their destination.",
        "problem_solved": "How does a packet find its way across many interconnected networks to a host it isn't directly connected to?",
        "examples": ["A router forwarding a packet based on its routing table", "NAT translating a private address to a public one", "IPv6 address assignment via SLAAC"],
        "devices": ["Routers (though many routers also perform switching/firewall functions)"],
        "misconception": "\"IP is Layer 4\" is false - IP is the defining network-layer protocol; \"NAT is exactly one OSI layer\" is an oversimplification, since NAT alters addressing information in a way that goes beyond ordinary Layer 3 forwarding.",
        "concepts": [
            {"name": "IPv4 addressing and subnetting", "activity_id": "subnetting_lab"},
            {"name": "Routing and routing tables", "activity_id": "inside_the_router"},
            {"name": "NAT", "activity_id": "nat_investigation"},
            {"name": "IPv6", "activity_id": "ipv6_story"},
        ],
    },
    {
        "number": 2, "name": "Data Link", "pdu": "Frame",
        "responsibility": "Provides local-link delivery and framing - moving frames across a single physical or logical link, using MAC addresses.",
        "problem_solved": "How does data actually move correctly across one link - the same local network segment - between directly-connected (or switched) devices?",
        "examples": ["A switch forwarding a frame based on a learned MAC address table", "CRC detecting a corrupted frame", "STP preventing a switching loop"],
        "devices": ["Switches, bridges, wireless access points (though many switches also perform Layer-3 functions)"],
        "misconception": "\"A switch is only Layer 2\" is an oversimplification - many modern switches (\"Layer-3 switches\") also perform routing functions; \"ARP doesn't fit cleanly into the seven-layer model\" is true - it resolves a Layer-3 address into a Layer-2 address, genuinely straddling the two.",
        "concepts": [
            {"name": "MAC addresses and ARP", "activity_id": "wifi_troubleshooting"},
            {"name": "Error detection/correction, ARQ, CSMA/CD", "activity_id": "datalink_lab"},
            {"name": "VLANs and 802.1Q trunking", "activity_id": "vlan_lab"},
            {"name": "STP and BPDUs", "activity_id": "stp_story"},
        ],
    },
    {
        "number": 1, "name": "Physical", "pdu": "Bits",
        "responsibility": "Transmits raw bits as actual signals over a physical (or wireless) medium.",
        "problem_solved": "How does a 0 or a 1 actually get from one device to another as a real, physical signal?",
        "examples": ["Electrical signals over twisted-pair copper", "Light pulses over fiber", "Radio waves over Wi-Fi"],
        "devices": ["Hubs, cables, transceivers (though a single physical port on a switch also supports Layer-2 functions)"],
        "misconception": "Modern devices very commonly perform functions across multiple layers at once - a single switch port, for instance, involves genuine physical-layer signaling as well as Layer-2 frame handling.",
        "concepts": [
            {"name": "Transmission media, cabling, distance limitations", "activity_id": "connect_the_campus"},
            {"name": "Wired vs. wireless connections", "activity_id": "meet_the_network"},
        ],
    },
)

# --- OSI vs. TCP/IP conceptual mapping -------------------------------------

TCPIP_MAPPING: tuple[dict[str, Any], ...] = (
    {"tcpip_layer": "Application", "osi_layers": ["Application", "Presentation", "Session"]},
    {"tcpip_layer": "Transport", "osi_layers": ["Transport"]},
    {"tcpip_layer": "Internet", "osi_layers": ["Network"]},
    {"tcpip_layer": "Link / Network Access", "osi_layers": ["Data Link", "Physical"]},
)

# --- Encapsulation (HTTPS example) -----------------------------------------

ENCAPSULATION_STAGES: tuple[dict[str, Any], ...] = (
    {"layer": "Application", "adds": "HTTP request", "why": "The actual request the application wants to send.", "example": "GET /index.html HTTP/1.1"},
    {"layer": "Transport", "adds": "TCP header (ports, sequence number)", "why": "Identifies the sending/receiving application and enables reliable, ordered delivery.", "example": "Source port 51544 -> destination port 443"},
    {"layer": "Network", "adds": "IP header (source/destination IP)", "why": "Identifies which hosts, across potentially many networks, this data is traveling between.", "example": "192.168.1.20 -> 93.184.216.34"},
    {"layer": "Data Link", "adds": "Ethernet frame header/trailer (MAC addresses, CRC)", "why": "Identifies the next hop on this specific local link, and lets that hop detect transmission errors.", "example": "Source MAC -> destination MAC (the next hop, not the final destination)"},
    {"layer": "Physical", "adds": "Actual bits/signals", "why": "The data has to physically travel as real signals over some medium.", "example": "Electrical, optical, or radio signals"},
)

# --- Router hop behavior ----------------------------------------------

ROUTER_HOP_BEHAVIOR: dict[str, Any] = {
    "at_host_a": {"frame": "MAC A -> Router MAC", "packet": "IP A -> IP B", "transport": "port A -> port B"},
    "at_router": ["Old Layer-2 frame is removed", "Routing table lookup determines the next hop", "TTL / Hop Limit is decremented", "A new Layer-2 frame is created for the next hop"],
    "at_next_hop": "New MAC addresses again for this next link - but ordinary routing (absent NAT or similar mechanisms) preserves the original source/destination IP and transport (port) information end-to-end.",
}

# --- Hop-by-hop vs. end-to-end ------------------------------------------

HOP_BY_HOP_VS_END_TO_END: tuple[dict[str, str], ...] = (
    {"layer": "Physical", "scope": "Hop-by-hop"},
    {"layer": "Data Link", "scope": "Hop-by-hop"},
    {"layer": "Network", "scope": "Packet is forwarded hop-by-hop, using end-to-end IP addressing"},
    {"layer": "Transport", "scope": "End-to-end"},
    {"layer": "Application", "scope": "End-to-end service semantics"},
)

# --- Common misconceptions -------------------------------------------

COMMON_MISCONCEPTIONS: tuple[dict[str, str], ...] = (
    {"claim": "OSI is how the Internet is literally implemented.", "verdict": "False", "explanation": "OSI is a conceptual reference model. Real Internet protocols were largely developed independently and are commonly described using a simpler 4-5 layer TCP/IP-style model."},
    {"claim": "Every protocol belongs to exactly one OSI layer.", "verdict": "False", "explanation": "Some protocols (like ARP) genuinely straddle layers, and the mapping of real protocols onto OSI's seven layers is often approximate."},
    {"claim": "Every network device operates at exactly one layer.", "verdict": "False", "explanation": "Many real devices span multiple layers - a Layer-3 switch performs both switching and routing functions."},
    {"claim": "Layers 5, 6, and 7 are always separate in modern networks.", "verdict": "False", "explanation": "Modern Internet protocol stacks commonly collapse session and presentation concerns into the application layer, rather than implementing them as distinct standalone layers."},
    {"claim": "TCP is Layer 3.", "verdict": "False", "explanation": "TCP is a transport-layer (Layer 4) protocol."},
    {"claim": "IP is Layer 4.", "verdict": "False", "explanation": "IP is a network-layer (Layer 3) protocol."},
    {"claim": "DNS is Layer 3.", "verdict": "False", "explanation": "DNS is an application-layer (Layer 7) protocol."},
    {"claim": "HTTP is Layer 4.", "verdict": "False", "explanation": "HTTP is an application-layer (Layer 7) protocol."},
    {"claim": "TLS is exactly Layer 6.", "verdict": "Oversimplification", "explanation": "TLS is conceptually related to presentation-layer concerns (encryption), but real TLS implementations don't map cleanly onto OSI's standalone Layer 6."},
    {"claim": "A switch is only Layer 2.", "verdict": "Oversimplification", "explanation": "Many modern switches (\"Layer-3 switches\") also perform routing functions."},
    {"claim": "A router only operates at Layer 3.", "verdict": "Oversimplification", "explanation": "Routers also handle Layer-2 framing on each interface, and many perform additional functions (firewalling, NAT) as well."},
    {"claim": "Firewall is always Layer 3.", "verdict": "False", "explanation": "Firewall behavior can involve multiple layers - from simple packet filtering (Layer 3/4) to deep application-aware inspection (Layer 7), depending on the firewall's actual functionality."},
    {"claim": "NAT is exactly one OSI layer.", "verdict": "Oversimplification", "explanation": "NAT alters network-layer addressing and commonly transport-layer port information too, making it genuinely cross-layer in practice."},
)


def get_activity_titles(course) -> dict[str, str]:
    """Real activity_id -> title, sourced directly from the course's own
    learning path - never hard-coded, so this always reflects whatever
    is actually built."""
    from core.learning_path import get_learning_path
    return {a.id: a.title for a in get_learning_path(course)}


def validate_links(course) -> dict[str, Any]:
    """The actual resource-link audit: confirm every activity_id
    referenced anywhere in OSI_LAYERS genuinely exists in the course's
    real learning path. Returns any broken references found - never
    assumes they're fine."""
    real_ids = set(get_activity_titles(course).keys())
    broken: list[dict[str, str]] = []
    for layer in OSI_LAYERS:
        for concept in layer["concepts"]:
            if concept["activity_id"] not in real_ids:
                broken.append({"layer": layer["name"], "concept": concept["name"], "activity_id": concept["activity_id"]})
    all_referenced = {c["activity_id"] for layer in OSI_LAYERS for c in layer["concepts"]}
    return {"valid": len(broken) == 0, "broken_links": broken, "referenced_activity_ids": sorted(all_referenced)}