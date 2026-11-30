"""PKI: the trust problem, certificate chains, revocation, and pinning.

    Workshop / Sandbox
          v
    components.computer_networks.security_protocols_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.security_protocols_model import revocation_status, validate_certificate_chain


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "trust_problem")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown pki_hierarchy_explorer section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("pki_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("pki_instances", {})[instance_id] = True

_VALID_CHAIN = [
    {"subject": "www.example.com", "issuer": "Intermediate CA", "expiry_year": 2027},
    {"subject": "Intermediate CA", "issuer": "Trusted Root CA", "expiry_year": 2030},
    {"subject": "Trusted Root CA", "issuer": "Trusted Root CA", "expiry_year": 2035},
]


# --- Section 1: The Trust Problem --------------------------------------


def _render_trust_problem(instance_id: str) -> None:
    st.markdown("#### 🤔 How Does a Browser Know a Certificate Is Real?")
    guidance_panel.render_task_intro(
        "Recall the single-certificate check from the Security Investigation. Now think bigger: anyone can generate a certificate claiming to be for any domain.",
        why="This is exactly the problem PKI (Public Key Infrastructure) exists to solve.",
    )
    _mark_interacted(instance_id)

    st.markdown("**If anyone can create a certificate claiming \"I am www.yourbank.com,\" how does a browser know which certificates to actually trust?**")
    answer = st.radio("Your thinking", ["Browsers trust every certificate they see", "Trust has to come from somewhere else - a trusted third party", "Not sure"], key=f"pki_{instance_id}_q1", index=None)
    if answer and "third party" in answer:
        st.success("Exactly right - that's the role of a Certificate Authority.")

    guidance_panel.render_next_step("Learn how that trust actually gets established.")


# --- Section 2: Certificate Authorities ---------------------------------


def _render_certificate_authorities(instance_id: str) -> None:
    st.markdown("#### 🏛️ Certificate Authorities")
    guidance_panel.render_task_intro(
        "Read through what a Certificate Authority (CA) actually does.",
        why="This is the actual trust anchor everything else in this section builds on.",
    )
    _mark_interacted(instance_id)

    st.info("A **Certificate Authority (CA)** verifies a domain's ownership/control, then issues a certificate binding that domain to a public key - and signs it.")
    st.markdown("**Operating systems and browsers ship with a built-in list of trusted root CAs** - this is the actual foundation of web PKI trust.")

    guidance_panel.render_next_step("See that trust rarely comes from just one certificate - it's usually a chain.")


# --- Section 3: Certificate Chains ---------------------------------------


def _render_certificate_chains(instance_id: str) -> None:
    st.markdown("#### ⛓️ Certificate Chains")
    guidance_panel.render_task_intro(
        "Look at a real certificate chain: leaf, intermediate, and root.",
        why="Root CAs almost never sign website certificates directly - understanding why is the point of this section.",
    )
    _mark_interacted(instance_id)

    st.code("Root CA (in the trusted store)\n  ↓ signs\nIntermediate CA\n  ↓ signs\nwww.example.com  (leaf certificate)", language=None)
    st.warning("**Root CAs almost never sign website certificates directly.** They sign intermediate CAs, which in turn sign leaf (website) certificates - keeping the root's private key offline and far more protected.")

    guidance_panel.render_next_step("Understand exactly what makes a chain like this valid, before validating one interactively.")


# --- Section 4: Root / Intermediate / Leaf (roles) --------------------------


def _render_chain_roles(instance_id: str) -> None:
    st.markdown("#### 🎭 Root, Intermediate, and Leaf: Roles")
    guidance_panel.render_task_intro(
        "Look at what specifically must be true for each link in a chain to be valid.",
        why="Every one of these conditions is something you'll actually check in the next interactive section.",
    )
    _mark_interacted(instance_id)

    st.markdown("**For a chain to be valid:**")
    st.markdown("1. The leaf certificate's subject must match the hostname being visited.")
    st.markdown("2. Each certificate's *issuer* must match the *subject* of the next certificate up the chain.")
    st.markdown("3. The final certificate (the root) must be in the trusted root store.")
    st.markdown("4. Every certificate in the chain must be within its validity period.")

    guidance_panel.render_next_step("Validate a real chain yourself, genuinely checked against these exact rules.")


# --- Section 5: Chain Validation Practice (interactive) --------------------


def _render_chain_validation_practice(instance_id: str) -> None:
    st.markdown("#### ✍️ Validate a Certificate Chain")
    key = f"pki_{instance_id}_practice"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Break the chain in different ways and watch validation genuinely fail for the right reason each time.",
            why="This directly exercises the same real validation logic used later in this Workshop's troubleshooting challenge.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    scenario = st.selectbox("Try a scenario", ["Valid chain", "Wrong issuer/subject link", "Untrusted root", "Expired leaf certificate"], key=f"{key}_scenario")

    chain = [dict(c) for c in _VALID_CHAIN]
    trusted_roots = {"Trusted Root CA"}
    if scenario == "Wrong issuer/subject link":
        chain[0]["issuer"] = "Some Other CA"
    elif scenario == "Untrusted root":
        trusted_roots = {"A Completely Different Root"}
    elif scenario == "Expired leaf certificate":
        chain[0]["expiry_year"] = 2024

    result = validate_certificate_chain(chain, "www.example.com", 2026, trusted_roots)
    if result["trusted"]:
        st.success("✅ Chain validates successfully.")
    else:
        st.error("❌ Chain validation failed:")
        for issue in result["issues"]:
            st.markdown(f"- {issue}")

    guidance_panel.render_next_step("Learn what happens to a certificate that was once valid but shouldn't be trusted anymore.")


# --- Section 6: Revocation (CRL/OCSP) --------------------------------------


def _render_revocation(instance_id: str) -> None:
    st.markdown("#### 🚫 Revocation")
    key = f"pki_{instance_id}_revocation"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A certificate's private key is stolen. It's not expired - how does the world find out it should no longer be trusted?",
            why="Expiry alone isn't enough - certificates need a way to be invalidated before their stated expiry date.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**CRL (Certificate Revocation List):** a published list of revoked certificate serial numbers.")
    st.markdown("**OCSP (Online Certificate Status Protocol):** a real-time \"is this specific certificate still valid?\" check.")

    serial = st.text_input("Certificate serial number to check", value="SN12345", key=f"{key}_serial")
    revoked_set = {"SN12345", "SN99999"}
    result = revocation_status(serial.strip(), revoked_set)
    st.code(f"Checking serial {serial}: {result['status']}", language=None)
    if result["revoked"]:
        st.error("This certificate has been revoked and should never be trusted, regardless of its stated expiry date.")

    guidance_panel.render_next_step("Learn one more layer of trust some applications add on top of the standard CA model.")


# --- Section 7: Certificate Pinning (brief) --------------------------------


def _render_certificate_pinning(instance_id: str) -> None:
    st.markdown("#### 📌 Certificate Pinning (Brief)")
    guidance_panel.render_task_intro(
        "Read through an additional trust mechanism some applications use beyond the standard CA chain.",
        why="This addresses a real (if narrow) risk in the standard PKI model: what if a trusted CA itself is compromised or coerced?",
    )
    _mark_interacted(instance_id)

    st.info("**Certificate pinning:** an application hard-codes (\"pins\") the expected certificate or public key for a specific service, rather than trusting any certificate that happens to validate through the standard CA chain.")
    st.warning("Pinning has real operational trade-offs - it can make legitimate certificate rotation harder if not managed carefully, which is why it's used selectively, not universally.")

    guidance_panel.render_next_step("With trust and PKI covered, learn how TLS itself has evolved to protect this handshake.")


_SECTION_RENDERERS = {
    "trust_problem": _render_trust_problem,
    "certificate_authorities": _render_certificate_authorities,
    "certificate_chains": _render_certificate_chains,
    "chain_roles": _render_chain_roles,
    "chain_validation_practice": _render_chain_validation_practice,
    "revocation": _render_revocation,
    "certificate_pinning": _render_certificate_pinning,
}