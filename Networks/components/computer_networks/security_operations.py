"""Reconnaissance, patching, risk prioritization, controls, defense in depth, incident response.

    Investigation / Sandbox
          v
    Pure prioritization logic (this module) - a real sort-by-risk-score
    function, reusing components.computer_networks.security_fundamentals.risk_score
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.security_fundamentals import risk_score

# --- Pure logic -----------------------------------------------------------


def prioritize_risks(risks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sort risks by risk score, highest first - the actual prioritization
    logic, not just a narrative claim about what "should" be prioritized.
    """
    scored = [{**r, "score": risk_score(r["likelihood"], r["impact"])} for r in risks]
    return sorted(scored, key=lambda r: r["score"], reverse=True)


THREAT_CONTROLS: dict[str, list[str]] = {
    "ARP spoofing": ["Dynamic ARP Inspection", "DHCP snooping", "Network segmentation", "Monitoring"],
    "Rogue DHCP": ["DHCP snooping", "Trusted switch ports", "Monitoring"],
    "Weak password": ["MFA", "Password policy", "Secure storage (hashing + salt)", "Account monitoring"],
    "DNS manipulation": ["DNSSEC", "Validating resolvers", "Trusted DNS configuration"],
}

CONTROL_CATEGORIES: dict[str, str] = {
    "Firewall": "Preventive", "MFA": "Preventive", "Patch": "Preventive",
    "IDS alert": "Detective", "Monitoring": "Detective", "Security log review": "Detective",
    "Backup restore": "Recovery", "Incident investigation": "Detective/Corrective (depends on context)",
    "Account lockout policy": "Deterrent/Preventive",
}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "reconnaissance")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown security_operations section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("security_operations_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("security_operations_instances", {})[instance_id] = True


# --- Section 1: Reconnaissance --------------------------------------------


def _render_reconnaissance(instance_id: str) -> None:
    st.markdown("#### 🔎 Reconnaissance")
    guidance_panel.render_task_intro(
        "Read through what information an attacker commonly gathers before attempting anything.",
        why="Understanding this defensively - what's exposed, and why it matters - is the goal, not learning to gather it yourself.",
    )
    _mark_interacted(instance_id)

    st.info("Attackers often gather information before attempting an attack, to understand what's actually reachable and worth targeting.")
    st.markdown("Commonly gathered information: **IP ranges**, **exposed services**, **software versions**, **exposed interfaces**, **DNS information**, **organizational structure**.")

    st.markdown("**What's actually exposed about a typical university network?**")
    exposure_items = ["Public web server IP", "Internal server room location", "DNS records for public services", "Staff internal phone extensions", "Software versions on public-facing services"]
    exposed = st.multiselect("Select what you think is realistically exposed to an outside observer", exposure_items, key=f"security_ops_{instance_id}_recon")
    if exposed:
        st.caption("Public DNS records, the public web server's IP, and often service software versions are commonly visible externally; internal-only details like phone extensions or exact server room locations usually aren't.")

    guidance_panel.render_explanation(
        "Recognizing what's genuinely exposed - and what isn't - is exactly the defensive skill here: "
        "minimizing unnecessary exposure (part of the attack surface concept from the Firewall "
        "Investigation) directly reduces what reconnaissance can actually reveal."
    )
    guidance_panel.render_next_step("Learn the distinction between a weakness and something that actually takes advantage of it.")


# --- Section 2: Vulnerability vs. Exploit ----------------------------------


def _render_vulnerability_vs_exploit(instance_id: str) -> None:
    st.markdown("#### 🔓 Vulnerability vs. Exploit")
    guidance_panel.render_task_intro(
        "Read through a safe, fictional example distinguishing these two ideas.",
        why="Just like threat/vulnerability/risk earlier, these two terms are related but not interchangeable.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.info("**Vulnerability**\n\nA weakness.")
    with col2:
        st.info("**Exploit**\n\nA method that takes advantage of a vulnerability.")

    st.markdown("**Example (fictional):** A service exposes an unnecessary management interface.")
    st.markdown("**Risk:** unauthorized access attempts.")
    st.markdown("**Defense:** disable the unnecessary service, restrict access to it, and keep it patched.")

    guidance_panel.render_explanation(
        "The vulnerability (the exposed interface) exists whether or not anyone ever actually exploits "
        "it - fixing the vulnerability directly (removing or restricting the exposure) is generally "
        "more reliable than only trying to detect exploitation attempts after the fact."
    )
    guidance_panel.render_next_step("See the process that actually keeps known vulnerabilities from lingering.")


# --- Section 3: Patching --------------------------------------------------

_PATCH_QUEUE: list[dict[str, Any]] = [
    {"name": "Critical CVE on public web server", "impact": 5, "exposure": 5},
    {"name": "Minor bug on internal-only tool", "impact": 2, "exposure": 1},
    {"name": "High-severity issue on internal database", "impact": 4, "exposure": 2},
]


def _render_patching(instance_id: str) -> None:
    st.markdown("#### 🩹 Patching")
    guidance_panel.render_task_intro(
        "Rank these three patch queue items by how urgently they should be addressed.",
        why="Not every vulnerability deserves the same urgency - impact and exposure both matter.",
        look_for="Whether the item combining high impact with high exposure genuinely stands out.",
    )
    _mark_interacted(instance_id)

    st.markdown("- **Security updates** - vendor-released fixes for known vulnerabilities.")
    st.markdown("- **Vulnerability management** - the ongoing process of finding and tracking weaknesses.")
    st.markdown("- **Asset inventory** - you can't patch what you don't know you have.")
    st.markdown("- **Patch prioritization** - not everything can be patched instantly; order matters.")

    st.markdown("**Patch queue:**")
    for item in _PATCH_QUEUE:
        st.markdown(f"- {item['name']} (impact {item['impact']}/5, exposure {item['exposure']}/5)")

    guidance_panel.render_explanation(
        "The critical CVE on the public web server combines the highest impact *and* the highest "
        "exposure - it should clearly come first. The internal database issue has high impact but "
        "lower exposure (fewer people/systems can reach it); the internal tool bug has both low impact "
        "and low exposure. Prioritization isn't just about severity alone - what's actually reachable "
        "matters just as much."
    )
    guidance_panel.render_next_step("Formalize this prioritization using the risk model from earlier.")


# --- Section 4: Risk Prioritization ----------------------------------------

_RISK_ITEMS: list[dict[str, Any]] = [
    {"name": "Asset A", "likelihood": 5, "impact": 5},
    {"name": "Asset B", "likelihood": 2, "impact": 5},
    {"name": "Asset C", "likelihood": 4, "impact": 2},
]


def _render_risk_prioritization(instance_id: str) -> None:
    st.markdown("#### 📊 Risk Prioritization")
    guidance_panel.render_task_intro(
        "Rank these three risks using the same likelihood x impact model from earlier, then check your ordering.",
        why="Applying the risk formula to genuinely compare multiple items - not just one in isolation - is what actually drives prioritization decisions.",
    )
    _mark_interacted(instance_id)

    for item in _RISK_ITEMS:
        score = risk_score(item["likelihood"], item["impact"])
        st.code(f"{item['name']}: {item['likelihood']} x {item['impact']} = {score}", language=None)

    ranked = prioritize_risks(_RISK_ITEMS)
    st.markdown("**Prioritized order (highest risk first):**")
    for i, item in enumerate(ranked, start=1):
        st.markdown(f"{i}. {item['name']} - score {item['score']}")

    guidance_panel.render_explanation(
        "Asset A's combination of high likelihood *and* high impact makes it the clear top priority. "
        "Asset B has the same impact as Asset A but much lower likelihood, landing it below Asset C, "
        "which has lower impact but higher likelihood - this is exactly why the formula considers both "
        "factors together rather than ranking by either alone."
    )
    with st.expander("⚠️ Educational model"):
        st.caption("This is an educational model, not a universal professional risk-prioritization framework.")
    guidance_panel.render_next_step("Now match specific threats to the defenses that actually address them.")


# --- Section 5: Security Controls Mapping ----------------------------------


def _render_security_controls(instance_id: str) -> None:
    st.markdown("#### 🧩 Match Threats to Defenses")
    key = f"security_ops_{instance_id}_controls"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "For each threat below, select every control that would actually help defend against it.",
            why="Recognizing which specific defenses map to which specific threats - not just knowing a list of both - is the real skill.",
            look_for="Controls that show up as relevant for more than one threat.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    all_controls = sorted({c for controls in THREAT_CONTROLS.values() for c in controls})
    for threat, correct_controls in THREAT_CONTROLS.items():
        st.markdown(f"**{threat}**")
        selected = st.multiselect("Applicable defenses", all_controls, key=f"{key}_{threat}")
        if selected:
            if set(selected) == set(correct_controls):
                st.success(f"Correct: {', '.join(correct_controls)}")
            else:
                st.info(f"Actual answer: {', '.join(correct_controls)}")
        st.divider()

    guidance_panel.render_explanation(
        "Notice **monitoring** and **DHCP snooping** both show up as relevant for more than one "
        "threat - real defenses are rarely one-to-one with a single specific attack. This overlap is "
        "exactly what makes layered defense effective, covered next."
    )
    guidance_panel.render_next_step("See why layering multiple controls together matters more than any single one being perfect.")


# --- Section 6: Defense in Depth --------------------------------------------

_DEFENSE_LAYERS = ["Physical", "Network", "Transport", "Application", "Identity", "Endpoint", "Monitoring", "Recovery"]


def _render_defense_in_depth(instance_id: str) -> None:
    st.markdown("#### 🏰 Defense in Depth")
    key = f"security_ops_{instance_id}_depth"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Simulate one layer failing, and see whether the other layers still provide protection.",
            why="This is the core principle behind everything you've learned - no single control should be assumed perfect.",
            look_for="Which layers keep functioning even when one specific layer (the firewall) is disabled.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown(" → ".join(_DEFENSE_LAYERS))

    firewall_failed = st.toggle("Simulate: Firewall (Network layer) fails/is bypassed", value=False, key=f"{key}_toggle")
    layers_status = {
        "Physical": True, "Network": not firewall_failed, "Transport (TLS)": True,
        "Application": True, "Identity (authentication)": True, "Endpoint protection": True, "Monitoring": True,
    }
    for layer, ok in layers_status.items():
        st.markdown(f"{'🟢' if ok else '🔴'} {layer}")

    if firewall_failed:
        st.warning("The network layer is compromised - but TLS, authentication, endpoint protection, and monitoring are all still functioning independently.")
    guidance_panel.render_explanation(
        "No single security control should be assumed to be perfect. **Defense in depth** means "
        "layering multiple, genuinely independent controls, so that one layer failing doesn't mean the "
        "whole system fails - the remaining layers still provide meaningful protection."
    )
    guidance_panel.render_next_step("Learn the process for actually responding when a real incident occurs.")


# --- Section 7: Incident Response ------------------------------------------

_IR_LIFECYCLE = ["Detect", "Analyze", "Contain", "Eradicate", "Recover", "Learn / improve"]


def _render_incident_response(instance_id: str) -> None:
    st.markdown("#### 🚨 Incident Response")
    key = f"security_ops_{instance_id}_ir"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Read through each phase, then decide what should happen next for a simulated incident.",
            why="This lifecycle gives structure to what could otherwise feel like a chaotic, ad hoc reaction.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown(" → ".join(_IR_LIFECYCLE))
    phase_descriptions = {
        "Detect": "Recognizing that something worth investigating is happening.",
        "Analyze": "Understanding what's actually going on and how serious it is.",
        "Contain": "Limiting the incident's spread or ongoing impact.",
        "Eradicate": "Removing the actual cause.",
        "Recover": "Restoring normal operation.",
        "Learn / improve": "Understanding what allowed this, and improving defenses accordingly.",
    }
    for phase, desc in phase_descriptions.items():
        st.markdown(f"**{phase}:** {desc}")

    st.markdown("**Simulated incident:** A rogue DHCP server has just been confirmed on the network.")
    next_step = st.radio("What should happen next?", [
        "Immediately delete all DHCP logs to clean up",
        "Contain: disable the switch port the rogue server is connected to",
        "Ignore it since DHCP will eventually fix itself",
    ], key=f"{key}_decision", index=None)
    if next_step:
        if "Contain" in next_step:
            st.success("Correct - this is exactly the containment phase: limiting the ongoing impact before moving to eradication and recovery.")
        else:
            st.error("Not the right move - see the explanation below.")

    guidance_panel.render_explanation(
        "This lifecycle isn't about memorizing six words in order - it's a structure for making sure "
        "nothing important gets skipped under pressure: understanding the incident before reacting, "
        "limiting damage before removing the cause, and explicitly learning from what happened rather "
        "than just moving on once things are back to normal."
    )
    guidance_panel.render_next_step("With every core concept now covered, it's time to actually investigate a real incident yourself.")


_SECTION_RENDERERS = {
    "reconnaissance": _render_reconnaissance,
    "vulnerability_vs_exploit": _render_vulnerability_vs_exploit,
    "patching": _render_patching,
    "risk_prioritization": _render_risk_prioritization,
    "security_controls": _render_security_controls,
    "defense_in_depth": _render_defense_in_depth,
    "incident_response": _render_incident_response,
}