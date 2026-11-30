"""Security fundamentals: the opening mystery, assets, CIA triad, and risk.

The foundational multi-section component for the "Something Strange Is
Happening on the Network" investigation - establishes what security
actually protects and how to reason about risk, before any specific
attack technique is introduced.

    Investigation / Sandbox
          v
    Pure classification/risk functions (this module) - genuinely
    testable, not narrative-only
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

# --- Pure logic -----------------------------------------------------------


def risk_score(likelihood: int, impact: int) -> int:
    """A deliberately simple educational risk model: likelihood x impact,
    each on a 1-5 scale. Not a universal industry risk formula - real
    frameworks use richer methodologies (see this section's own caveat).
    """
    return likelihood * impact


ASSETS: list[dict[str, str]] = [
    {"name": "User credentials", "why": "Grant access to accounts and systems - compromise can cascade to everything that account can reach.", "impact": "Unauthorized access, impersonation, further compromise using that identity."},
    {"name": "Student records", "why": "Contains private information about real people.", "impact": "Privacy violation, regulatory/legal consequences, loss of trust."},
    {"name": "Servers", "why": "Run the services the university actually depends on.", "impact": "Service outage, data loss, further compromise of connected systems."},
    {"name": "Network infrastructure", "why": "Routers, switches, and DNS/DHCP services that everything else depends on.", "impact": "Widespread disruption - a single compromised device can affect an entire network segment."},
    {"name": "Campus applications", "why": "Portals and services students and staff rely on daily.", "impact": "Disruption to normal university operations."},
    {"name": "Availability of the network itself", "why": "Even with no data stolen, an unusable network stops everything that depends on it.", "impact": "Lost productivity, inability to deliver services, cascading effects on other systems."},
]

_CIA_SCENARIOS: list[dict[str, Any]] = [
    {"scenario": "A malicious actor reads student records without authorization.", "affected": ["Confidentiality"]},
    {"scenario": "A system stays online, but grade data is modified incorrectly.", "affected": ["Integrity"]},
    {"scenario": "The campus DNS service is overwhelmed and becomes unavailable.", "affected": ["Availability"]},
    {"scenario": "An attacker both reads and silently alters emails in transit.", "affected": ["Confidentiality", "Integrity"]},
]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "opening_mystery")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown security_fundamentals section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("security_fundamentals_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("security_fundamentals_instances", {})[instance_id] = True


# --- Section 1: Opening Mystery ------------------------------------------


def _render_opening_mystery(instance_id: str) -> None:
    st.markdown("#### 🔐 Something Strange Is Happening")
    guidance_panel.render_task_intro(
        "Read through the network operations team's observations and think about whether these are separate problems or connected.",
        why="Real security incidents rarely announce themselves clearly - they usually look like a handful of small, individually-explainable oddities first.",
        look_for="Whether any of these symptoms could plausibly share a single underlying cause.",
    )
    _mark_interacted(instance_id)

    st.code("🏫 UNIVERSITY NETWORK\n\nEverything appears normal:\n✅ Websites load\n✅ DNS resolves\n✅ Wi-Fi connects\n✅ Campus applications work", language=None)
    st.warning("⚠️ Some users are receiving unexpected gateway information.")
    st.warning("⚠️ A few devices are reporting unusual DNS results.")
    st.warning("⚠️ One switch shows unusual ARP activity.")
    st.warning("⚠️ Several accounts have suspicious login attempts.")

    st.markdown("**Is this one problem, or several symptoms of the same issue?**")
    hypothesis = st.radio("Your leading hypothesis", ["Coincidence - unrelated minor issues", "Connected - one underlying cause", "Not enough evidence yet"],
                           key=f"security_fund_{instance_id}_hypothesis", index=None)
    if hypothesis:
        st.caption("Keep this in mind - you're about to become a junior security analyst investigating exactly this.")

    guidance_panel.render_explanation(
        "This investigation follows a consistent process throughout: observe, form a hypothesis, "
        "collect evidence, understand the mechanism, identify the risk, apply a defense, and verify "
        "it worked. Before any of that, though, it helps to be precise about what security actually "
        "protects."
    )
    guidance_panel.render_next_step("Start with the most basic question: what are we actually protecting?")


# --- Section 2: Assets ---------------------------------------------------


def _render_assets(instance_id: str) -> None:
    st.markdown("#### 💎 What Are We Protecting?")
    key = f"security_fund_{instance_id}_assets"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Click each asset below to see why it's valuable and what could happen if it were compromised.",
            why="Security only makes sense in relation to something worth protecting - naming these explicitly grounds everything that follows.",
            look_for="How different assets have genuinely different reasons for mattering.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.info("**An asset is something valuable that needs protection.**")
    cols = st.columns(3)
    for i, asset in enumerate(ASSETS):
        with cols[i % 3]:
            if st.button(asset["name"], key=f"{key}_{asset['name']}", width="stretch"):
                st.session_state[f"{key}_selected"] = asset["name"]

    selected = st.session_state.get(f"{key}_selected")
    if selected:
        asset = next(a for a in ASSETS if a["name"] == selected)
        with st.container(border=True):
            st.markdown(f"**{asset['name']}**")
            st.markdown(f"*Why valuable:* {asset['why']}")
            st.markdown(f"*If compromised:* {asset['impact']}")
    else:
        st.caption("Click an asset above to see why it matters.")

    guidance_panel.render_next_step("Now learn the three properties security actually tries to protect for any asset.")


# --- Section 3: CIA Triad --------------------------------------------


def _render_cia_triad(instance_id: str) -> None:
    st.markdown("#### 🔺 The CIA Triad")
    guidance_panel.render_task_intro(
        "Read through the three core security properties, one at a time.",
        why="Almost every security concept in this investigation ultimately protects one (or more) of these three properties.",
    )
    _mark_interacted(instance_id)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.info("**Confidentiality**\n\nOnly authorized parties should access information.")
        st.caption("Example: student portal password exposed → confidentiality problem.")
    with col2:
        st.info("**Integrity**\n\nInformation should not be changed improperly.")
        st.caption("Example: grades modified without authorization → integrity problem.")
    with col3:
        st.info("**Availability**\n\nSystems and services should remain usable when needed.")
        st.caption("Example: campus DNS unavailable → availability problem.")

    guidance_panel.render_explanation(
        "These three properties are often called the **CIA triad**. Most security controls exist to "
        "protect one or more of them - and, importantly, a single incident can affect more than one "
        "at once, as you'll see next."
    )
    guidance_panel.render_next_step("Practice classifying real scenarios against these three properties.")


# --- Section 4: CIA Interactive Scenarios ---------------------------------


def _render_cia_scenarios(instance_id: str) -> None:
    st.markdown("#### 🎯 Classify the Scenario")
    key = f"security_fund_{instance_id}_cia_scenarios"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "For each scenario below, select every CIA property it affects - some affect more than one.",
            why="Real incidents don't announce which property they violate - recognizing it yourself is the actual skill.",
            look_for="Scenarios where more than one property is genuinely affected at once.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    for i, item in enumerate(_CIA_SCENARIOS):
        st.markdown(f"**{item['scenario']}**")
        choice = st.multiselect("Affected properties", ["Confidentiality", "Integrity", "Availability"],
                                 key=f"{key}_{i}")
        if choice:
            correct = set(choice) == set(item["affected"])
            if correct:
                st.success(f"Correct - {', '.join(item['affected'])}.")
            else:
                st.info(f"Actual answer: {', '.join(item['affected'])}.")
        st.divider()

    guidance_panel.render_explanation(
        "Notice the email example: an attacker reading *and* altering messages in transit affects "
        "both confidentiality (reading what shouldn't be read) and integrity (changing what shouldn't "
        "be changed) simultaneously - real incidents commonly touch more than one property at once."
    )
    guidance_panel.render_next_step("Now learn three terms that are easy to conflate but mean genuinely different things.")


# --- Section 5: Threat vs. Vulnerability vs. Risk -------------------------


def _render_threat_vulnerability_risk(instance_id: str) -> None:
    st.markdown("#### ⚖️ Threat vs. Vulnerability vs. Risk")
    guidance_panel.render_task_intro(
        "Read through this distinction carefully - it's foundational to everything else in this investigation.",
        why="These three words get used almost interchangeably in casual conversation, but they describe genuinely different things.",
    )
    _mark_interacted(instance_id)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.info("**Threat**\n\nSomething capable of causing harm.")
        st.caption("Example: a malicious actor.")
    with col2:
        st.info("**Vulnerability**\n\nA weakness that could be exploited.")
        st.caption("Example: an unprotected service.")
    with col3:
        st.info("**Risk**\n\nThe possibility and potential impact of a threat exploiting a vulnerability.")
        st.caption("Example: unauthorized access or disruption.")

    guidance_panel.render_explanation(
        "A vulnerability with no threat capable of exploiting it poses little practical risk. A threat "
        "with no exploitable vulnerability similarly poses little practical risk. Risk specifically "
        "describes what happens when both are present together - and, importantly, risk isn't just "
        "\"how likely is this\" - it commonly considers both likelihood *and* impact together."
    )
    guidance_panel.render_next_step("See a simple educational model for actually calculating a risk score.")


# --- Section 6: Risk Calculation ------------------------------------------


def _render_risk_calculation(instance_id: str) -> None:
    st.markdown("#### 🧮 Risk Calculation")
    key = f"security_fund_{instance_id}_risk_calc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Change likelihood and impact and watch the resulting risk score.",
            why="Turning 'this seems risky' into an actual number, however simplified, is what lets different risks be compared and prioritized.",
            look_for="How the same likelihood can produce very different risk scores depending on impact, and vice versa.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        likelihood = st.slider("Likelihood (1-5)", 1, 5, 4, key=f"{key}_likelihood")
    with col2:
        impact = st.slider("Impact (1-5)", 1, 5, 5, key=f"{key}_impact")

    score = risk_score(likelihood, impact)
    st.code(f"Risk = Likelihood x Impact\n     = {likelihood} x {impact}\n     = {score}", language=None)
    st.metric("Risk score", f"{score} / 25")

    guidance_panel.render_explanation(
        "This is a deliberately simple **educational teaching model**, not a universal professional "
        "risk formula - real security frameworks use considerably richer methodologies, often "
        "incorporating factors like exposure, existing controls, and business context. What matters "
        "here is the underlying idea: risk isn't just about how likely something is, or just about "
        "how bad it would be - it's a combination of both."
    )
    guidance_panel.render_next_step("With risk understood, look at exactly where a network is actually exposed to it.")


_SECTION_RENDERERS = {
    "opening_mystery": _render_opening_mystery,
    "assets": _render_assets,
    "cia_triad": _render_cia_triad,
    "cia_scenarios": _render_cia_scenarios,
    "threat_vulnerability_risk": _render_threat_vulnerability_risk,
    "risk_calculation": _render_risk_calculation,
}