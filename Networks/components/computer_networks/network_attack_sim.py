"""Simulated network attacks: ARP spoofing, DNS spoofing, rogue DHCP, MITM, sniffing, DoS.

SAFETY/SCOPE: every simulation in this module is entirely self-contained
educational data - no real scanning, no real exploitation, no credential
theft tooling, nothing that could function against a real system. The
goal throughout is recognition and defense, not attack technique.

    Investigation / Sandbox
          v
    Pure simulated-state functions (this module) - small, explicit
    before/after data comparisons, genuinely testable
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

# --- Pure logic -----------------------------------------------------------


def dos_capacity_status(normal_traffic: int, attack_traffic: int, capacity: int) -> dict[str, Any]:
    """A simplified educational capacity model: total offered traffic vs.
    capacity, and the resulting excess (if any). Not a real traffic
    simulator - a deliberately simple arithmetic teaching model.
    """
    total = normal_traffic + attack_traffic
    excess = max(0, total - capacity)
    return {"total": total, "excess": excess, "available": total <= capacity}


ARP_SCENARIO: dict[str, str] = {"gateway_ip": "192.168.1.1", "legitimate_mac": "AA:AA:AA:AA:AA:AA", "attacker_mac": "EE:EE:EE:EE:EE:EE"}
DNS_SCENARIO: dict[str, str] = {"domain": "example.com", "legitimate_ip": "93.184.216.34", "spoofed_ip": "203.0.113.50"}
DHCP_OFFERS: dict[str, dict[str, str]] = {
    "legitimate": {"server": "192.168.1.1", "offered_ip": "192.168.1.42", "gateway": "192.168.1.1", "dns": "192.168.1.1"},
    "rogue": {"server": "192.168.1.250", "offered_ip": "192.168.1.99", "gateway": "192.168.1.250", "dns": "192.168.1.250"},
}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "arp_spoofing")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown network_attack_sim section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("network_attack_sim_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("network_attack_sim_instances", {})[instance_id] = True


def _simplification_notice(text: str) -> None:
    with st.expander("⚠️ Educational simplification"):
        st.caption(text)


# --- Section 1: ARP Spoofing ----------------------------------------------


def _render_arp_spoofing(instance_id: str) -> None:
    st.markdown("#### ⚠️ ARP Spoofing")
    key = f"attack_sim_{instance_id}_arp"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Compare the client's ARP cache before and after a simulated spoofing event.",
            why="This builds directly on the ARP knowledge from Mission 1 - ARP has no built-in way to verify who's actually answering.",
            look_for="What specifically changes in the cache, and what that means for where traffic actually goes.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown(f"**Client:** `192.168.1.20`  •  **Gateway IP:** `{ARP_SCENARIO['gateway_ip']}`")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Before**")
        st.code(f"{ARP_SCENARIO['gateway_ip']} → {ARP_SCENARIO['legitimate_mac']}\n(genuine router)", language=None)
    with col2:
        st.markdown("**After simulated spoofing**")
        st.code(f"{ARP_SCENARIO['gateway_ip']} → {ARP_SCENARIO['attacker_mac']}\n(attacker's device)", language=None)

    st.caption("An attacker sends misleading ARP information, causing the victim's cache to associate the gateway's IP with the attacker's own MAC address instead of the router's.")
    _simplification_notice("This simulator demonstrates the ARP spoofing concept using a simplified network model. Real networks involve additional protocol behavior, timing, switch configuration, and security controls.")

    guidance_panel.render_next_step("See what this cache change actually does to the client's traffic.")


# --- Section 2: ARP Spoofing Visualization + Defense -----------------------


def _render_arp_defense(instance_id: str) -> None:
    st.markdown("#### 🛡️ ARP Spoofing: Consequences and Defenses")
    guidance_panel.render_task_intro(
        "Read through what this cache change means for traffic, then the defensive concepts that address it.",
        why="Understanding the actual consequence - not just 'it's bad' - is what makes the specific defenses make sense.",
    )
    _mark_interacted(instance_id)

    st.code("Victim\n  ↓\nAttacker (unintended intermediary)\n  ↓\nRouter", language=None)
    st.warning("Traffic that should go directly to the router may now pass through the attacker first.")

    st.markdown("**Possible consequences:** traffic interception, traffic modification, disruption.")
    st.info("**Important:** HTTPS/TLS can continue protecting application data even when an attacker is positioned in the path - assuming certificate validation and endpoint security are working correctly. Not every intercepted connection becomes readable; metadata and availability may still be affected, though.")

    st.markdown("**Defenses:**")
    st.markdown("- Static ARP entries, where appropriate (limited scalability)")
    st.markdown("- **DHCP snooping** (already covered in the DHCP Puzzle)")
    st.markdown("- **Dynamic ARP Inspection** - validates ARP messages against known-good bindings")
    st.markdown("- Network segmentation - limiting the scope of a local ARP-based attack")
    st.markdown("- Encrypted protocols - reducing what an intermediary can actually use even if positioned in the path")
    st.markdown("- Monitoring - detecting unexpected ARP changes, exactly like the alert from this investigation's opening")

    guidance_panel.render_next_step("A different protocol you already know can be manipulated in a related way: DNS.")


# --- Section 3: DNS Spoofing ----------------------------------------------


def _render_dns_spoofing(instance_id: str) -> None:
    st.markdown("#### ⚠️ DNS Spoofing / Manipulation")
    key = f"attack_sim_{instance_id}_dns"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Compare the expected DNS resolution against a simulated manipulated result.",
            why="This builds on the DNS knowledge from Missions 1 and 2 - DNS responses aren't automatically verified as genuinely coming from the intended server.",
            look_for="What a user would actually experience if this manipulated response were accepted.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown(f"**Request:** resolve `{DNS_SCENARIO['domain']}`")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Expected**")
        st.success(f"{DNS_SCENARIO['domain']} → {DNS_SCENARIO['legitimate_ip']}")
    with col2:
        st.markdown("**Simulated manipulated result**")
        st.error(f"{DNS_SCENARIO['domain']} → {DNS_SCENARIO['spoofed_ip']}")

    st.markdown("**Why is the wrong address dangerous?** Redirection to an attacker-controlled destination, phishing risk, potential traffic interception, or service disruption.")
    _simplification_notice("This simulator demonstrates the DNS manipulation concept using simplified, self-contained data - not a real DNS attack or real external resolution.")
    guidance_panel.render_next_step("See how DNS security can help address exactly this problem.")


# --- Section 4: DNS Defense ------------------------------------------------


def _render_dns_defense(instance_id: str) -> None:
    st.markdown("#### 🛡️ DNS Security Defenses")
    guidance_panel.render_task_intro(
        "Read through the defensive concepts that address DNS manipulation.",
        why="Just like ARP, understanding why DNS is vulnerable to this in the first place makes the specific defenses make sense.",
    )
    _mark_interacted(instance_id)

    st.markdown("- **DNSSEC** - adds cryptographic signatures to DNS records, letting a resolver verify a response genuinely came from the authoritative source and wasn't altered.")
    st.markdown("- **Validating resolvers** - resolvers that actually check DNSSEC signatures rather than accepting any response.")
    st.markdown("- **Secure DNS transport** - encrypting the DNS query/response itself (conceptually, without building a full implementation here).")
    st.markdown("- **Trusted DNS configuration** - ensuring devices are configured to use a known, trustworthy resolver (connecting directly back to the DHCP Puzzle's rogue-DHCP-provided-DNS scenario).")
    st.markdown("- **Monitoring** - detecting unexpected DNS resolution patterns.")

    guidance_panel.render_explanation(
        "Notice this connects directly to something you already investigated: if a rogue DHCP server "
        "can hand out a malicious DNS server address, that's one concrete way DNS manipulation could "
        "actually happen in practice - two attacks working together, not isolated techniques."
    )
    guidance_panel.render_next_step("Speaking of rogue DHCP - revisit it now specifically through a security lens.")


# --- Section 5: Rogue DHCP -----------------------------------------------


def _render_rogue_dhcp(instance_id: str) -> None:
    st.markdown("#### ⚠️ Rogue DHCP")
    key = f"attack_sim_{instance_id}_dhcp"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Compare a legitimate DHCP offer against a rogue one - both responding to the same Discover.",
            why="This builds directly on the DHCP Puzzle - ordinary DHCP client behavior doesn't necessarily authenticate which server is legitimate.",
            look_for="Every field that differs between the two offers, not just the obvious one.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Client sends DHCP Discover. Two servers respond:**")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Legitimate server**")
        st.json(DHCP_OFFERS["legitimate"])
    with col2:
        st.markdown("**Rogue server**")
        st.json(DHCP_OFFERS["rogue"])

    st.markdown("**Which offer should the client trust?**")
    choice = st.radio("Your answer", ["Whichever arrives first", "The client can reliably tell which is legitimate", "Ordinary DHCP doesn't provide strong server authentication - neither is guaranteed"],
                       key=f"{key}_choice", index=None)
    if choice:
        st.caption("The third option is correct - see the explanation below.")

    guidance_panel.render_explanation(
        "Ordinary DHCP client behavior does not necessarily provide strong authentication of which "
        "server is legitimate - a client commonly accepts whichever valid-looking offer arrives, often "
        "the first one. A rogue server providing a malicious gateway or DNS server address (exactly "
        "like the DHCP Puzzle's own failure scenarios, but deliberately malicious here) can redirect a "
        "client's traffic without the client having any inherent way to detect it."
    )
    guidance_panel.render_next_step("See the defenses that address this at the network infrastructure level.")


# --- Section 6: Rogue DHCP Defense -----------------------------------------


def _render_rogue_dhcp_defense(instance_id: str) -> None:
    st.markdown("#### 🛡️ Rogue DHCP Defenses")
    guidance_panel.render_task_intro(
        "Read through how switches can actually enforce which ports are allowed to answer DHCP requests.",
        why="This is a defense implemented at the network infrastructure level, not something the client itself can do.",
    )
    _mark_interacted(instance_id)

    st.markdown("- **DHCP snooping** - a switch feature that only allows DHCP server responses (Offer, ACK) from explicitly trusted ports.")
    st.markdown("- **Trusted ports** - typically only the port connected to the legitimate DHCP server (or the uplink toward it) is marked trusted; ordinary client-facing ports are not.")
    st.markdown("- **Segmentation** - limiting how far a rogue device's traffic could even reach.")
    st.markdown("- **Monitoring** - detecting unexpected DHCP server activity, exactly like the alert from this investigation's opening.")

    guidance_panel.render_explanation(
        "With DHCP snooping enabled, a rogue server plugged into an ordinary client port would have "
        "its DHCP responses blocked by the switch itself - the client would never even see the "
        "malicious offer. This is a network-level defense specifically because the client's own "
        "trust decision (as you just saw) isn't reliable on its own."
    )
    guidance_panel.render_next_step("Now synthesize ARP spoofing and DNS manipulation into a single, broader concept.")


# --- Section 7: Man-in-the-Middle -----------------------------------------


def _render_mitm(instance_id: str) -> None:
    st.markdown("#### 🕴️ Man-in-the-Middle")
    guidance_panel.render_task_intro(
        "Read through how ARP spoofing and DNS manipulation both fit into this broader pattern.",
        why="Recognizing the shared underlying pattern - not just memorizing each technique separately - is what actually transfers to a real, unfamiliar incident.",
    )
    _mark_interacted(instance_id)

    st.code("Client\n  ↓\nAttacker\n  ↓\nServer", language=None)
    st.info("**Man-in-the-middle (MITM):** an attacker positions themselves between two communicating parties.")

    st.markdown("**Possible goals:** intercept, observe, modify, or disrupt the communication.")
    st.markdown("Both ARP spoofing (redirecting local traffic through the attacker) and DNS manipulation (redirecting a destination entirely) are ways an attacker can attempt to position themselves for a MITM scenario.")

    st.markdown("**Defenses:** TLS, certificate validation, secure protocols generally, network-level protections (DHCP snooping, Dynamic ARP Inspection), and endpoint protection.")
    st.warning("A successful MITM position does not automatically mean encrypted traffic becomes readable - properly validated TLS can still protect application data even when an attacker is in the path.")

    guidance_panel.render_next_step("See what an observer positioned like this can actually see, with and without encryption.")


# --- Section 8: Packet Sniffing --------------------------------------------


def _render_packet_sniffing(instance_id: str) -> None:
    st.markdown("#### 👁️ Packet Sniffing")
    guidance_panel.render_task_intro(
        "Compare what an observer sees for an HTTP connection versus an HTTPS connection.",
        why="This makes concrete exactly what encryption does and doesn't hide from someone positioned to observe traffic.",
        look_for="Which fields remain visible either way.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**HTTP (unencrypted)**")
        st.code("Source: 192.168.1.20\nDestination: 93.184.216.34\nProtocol: TCP\nPort: 80\n\nGET /login?user=alice&pass=secret123", language=None)
    with col2:
        st.markdown("**HTTPS (encrypted)**")
        st.code("Source: 192.168.1.20\nDestination: 93.184.216.34\nProtocol: TCP\nPort: 443\n\n[Encrypted application data]", language=None)

    guidance_panel.render_explanation(
        "The IP addresses, protocol, and port remain visible to an observer either way - encryption "
        "protects the *payload*, not the fact that a connection is happening at all or roughly who "
        "it's between. HTTP's payload is completely readable to anyone positioned to observe it; "
        "HTTPS's payload is not. This is exactly why sending credentials over HTTP is dangerous in a "
        "way sending them over HTTPS generally isn't."
    )
    guidance_panel.render_next_step("Move from confidentiality/integrity attacks to one targeting availability instead.")


# --- Section 9: DoS/DDoS --------------------------------------------------


def _render_dos_ddos(instance_id: str) -> None:
    st.markdown("#### ⚠️ Denial of Service")
    guidance_panel.render_task_intro(
        "Read through how a service degrades as traffic increases, connecting directly to concepts from the performance story.",
        why="This is the same congestion/queuing behavior you already learned - just deliberately caused by an attacker instead of organic traffic growth.",
    )
    _mark_interacted(instance_id)

    st.code("Normal traffic\n  ↓\nLarge traffic spike\n  ↓\nQueue growth\n  ↓\nService degradation\n  ↓\nService unavailable", language=None)
    st.info("**DoS/DDoS:** the goal is reducing availability by overwhelming or exhausting a resource.")

    guidance_panel.render_explanation(
        "You already learned exactly this mechanism - congestion, queue growth, and packet loss - in "
        "the \"Why Is My Online Game Lagging?\" story. A denial-of-service attack deliberately triggers "
        "the same underlying behavior, using traffic volume as the tool rather than organic demand."
    )
    guidance_panel.render_next_step("See this modeled with an actual capacity calculation.")


# --- Section 10: DoS Capacity Calculation ----------------------------------


def _render_dos_calculation(instance_id: str) -> None:
    st.markdown("#### 🧮 Capacity Under Attack")
    key = f"attack_sim_{instance_id}_dos_calc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Adjust attack traffic and watch exactly when the server's capacity is exceeded.",
            why="Seeing the actual arithmetic - not just 'too much traffic is bad' - makes this concrete and predictable.",
            look_for="The exact point where total traffic crosses the server's capacity.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    col1, col2, col3 = st.columns(3)
    with col1:
        capacity = st.number_input("Server capacity (req/s)", value=1000, step=100, key=f"{key}_cap")
    with col2:
        normal = st.number_input("Normal traffic (req/s)", value=400, step=50, key=f"{key}_normal")
    with col3:
        attack = st.slider("Attack traffic (req/s)", 0, 2000, 900, key=f"{key}_attack")

    result = dos_capacity_status(normal, attack, capacity)
    st.code(f"Total = Normal + Attack\n      = {normal} + {attack}\n      = {result['total']} req/s\n\nCapacity = {capacity} req/s", language=None)

    if result["available"]:
        st.success(f"Service remains available - total traffic ({result['total']}) is within capacity ({capacity}).")
    else:
        st.error(f"Service degraded/unavailable - excess = {result['total']} - {capacity} = {result['excess']} req/s over capacity.")

    guidance_panel.render_explanation(
        "This is a deliberately simplified educational model of a real, more complex phenomenon - real "
        "traffic isn't a flat constant number, and real services degrade gradually rather than at one "
        "precise threshold. The underlying idea holds regardless: once offered load exceeds capacity, "
        "something has to give - exactly the queuing behavior from the performance story."
    )
    guidance_panel.render_next_step("With core attack concepts covered, learn how attackers typically gather information before attempting any of this.")


_SECTION_RENDERERS = {
    "arp_spoofing": _render_arp_spoofing,
    "arp_defense": _render_arp_defense,
    "dns_spoofing": _render_dns_spoofing,
    "dns_defense": _render_dns_defense,
    "rogue_dhcp": _render_rogue_dhcp,
    "rogue_dhcp_defense": _render_rogue_dhcp_defense,
    "mitm": _render_mitm,
    "packet_sniffing": _render_packet_sniffing,
    "dos_ddos": _render_dos_ddos,
    "dos_calculation": _render_dos_calculation,
}