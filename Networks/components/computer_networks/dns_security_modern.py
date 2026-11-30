"""DNS security and modern context: DNSSEC, DoH/DoT, split DNS, privacy, CDNs.

    Workshop / Sandbox
          v
    Streamlit rendering (conceptual - no new pure logic needed beyond simple state)
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "dnssec_problem")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown dns_security_modern section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("dns_sec_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("dns_sec_instances", {})[instance_id] = True


# --- Section 1: The DNSSEC Problem --------------------------------------


def _render_dnssec_problem(instance_id: str) -> None:
    st.markdown("#### 🔐 What Stops a Forged DNS Answer?")
    guidance_panel.render_task_intro(
        "Think through whether anything currently stops a malicious answer from being accepted as genuine.",
        why="This is exactly the security gap DNSSEC exists to address.",
    )
    _mark_interacted(instance_id)

    st.markdown("**What stops someone from giving a resolver a forged DNS answer?**")
    answer = st.radio("Your answer", ["Nothing, currently, without additional protection", "DNS automatically verifies every answer", "Not sure"],
                       key=f"dns_sec_{instance_id}_problem", index=None)
    if answer and answer.startswith("Nothing"):
        st.success("Correct - that's exactly the gap DNSSEC addresses.")

    guidance_panel.render_next_step("Meet the mechanism designed to close this gap.")


# --- Section 2: DNSSEC Concept -------------------------------------------


def _render_dnssec_concept(instance_id: str) -> None:
    st.markdown("#### ✍️ DNSSEC")
    guidance_panel.render_task_intro(
        "See how DNSSEC establishes trust conceptually.",
        why="This isn't a full cryptographic implementation - just enough to understand what problem it solves and how.",
    )
    _mark_interacted(instance_id)

    st.code("Record\n  ↓\nSignature\n  ↓\nChain of trust\n  ↓\nValidated / Failed", language=None)
    st.info("**DNSSEC** adds digital signatures to DNS records, providing **authenticity and integrity** through a **chain of trust** - not confidentiality.")
    with st.expander("📖 Learn more: DNSSEC record types"):
        st.markdown("- **DNSKEY** - the public key used to verify signatures for a zone.")
        st.markdown("- **RRSIG** - the actual digital signature over a set of records.")
        st.markdown("- **DS** - links a child zone's key to its parent, extending the chain of trust upward.")

    guidance_panel.render_next_step("See what happens specifically when this validation fails.")


# --- Section 3: DNSSEC Failure --------------------------------------------


def _render_dnssec_failure(instance_id: str) -> None:
    st.markdown("#### ❌ DNSSEC Validation Failure")
    guidance_panel.render_task_intro(
        "See what a validating resolver does when signature verification fails.",
        why="This connects directly back to the SERVFAIL failure type from earlier in this Workshop.",
    )
    _mark_interacted(instance_id)

    st.code("DNS answer arrives.\n  ↓\nSignature validation: FAIL\n  ↓\nResult: SERVFAIL", language=None)
    st.warning("A validating resolver may refuse to return an answer that fails DNSSEC validation - preferring to fail safely rather than pass along a potentially forged record.")

    guidance_panel.render_next_step("Learn how DNS traffic itself can be protected in transit, separate from DNSSEC's authenticity guarantees.")


# --- Section 4: Encrypted DNS (DoH vs. DoT) --------------------------------


def _render_encrypted_dns(instance_id: str) -> None:
    st.markdown("#### 🔒 Encrypted DNS: DoH vs. DoT")
    guidance_panel.render_task_intro(
        "Compare traditional DNS against two modern encrypted alternatives.",
        why="This addresses a genuinely different problem than DNSSEC - confidentiality in transit, not authenticity of the answer.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Traditional DNS:** query contents are visible to network observers unless otherwise protected.")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**DoT (DNS over TLS)**")
        st.caption("A dedicated encrypted TLS connection to the resolver.")
    with col2:
        st.markdown("**DoH (DNS over HTTPS)**")
        st.caption("DNS messages transported inside regular HTTPS traffic.")
    st.warning("Both protect DNS queries in transit - but encrypted DNS doesn't make all DNS activity invisible; metadata (like connection timing and destination) can still remain visible at other layers.")

    guidance_panel.render_next_step("Learn about a scenario where the same name can legitimately resolve differently depending on who's asking.")


# --- Section 5: Split DNS -------------------------------------------------


def _render_split_dns(instance_id: str) -> None:
    st.markdown("#### 🏢 Split DNS / Split-Horizon")
    guidance_panel.render_task_intro(
        "See how an enterprise might give internal and external users different answers for the same name.",
        why="This is a real, deliberate design pattern, not a DNS malfunction.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Internal users**")
        st.code("internal.example.com\n  → 10.10.10.50", language=None)
    with col2:
        st.markdown("**External users**")
        st.code("internal.example.com\n  → no public answer / different answer", language=None)

    st.info("A DNS service can provide **different answers depending on the client/network context** - used for internal services, private infrastructure, or maintaining separate internal vs. external views. Not every DNS implementation supports this identically.")

    guidance_panel.render_next_step("Connect DNS resolution to the CDN-based infrastructure much of the modern Internet actually runs on.")


# --- Section 6: DNS + CDNs / Modern Internet -----------------------------


def _render_dns_cdn_modern(instance_id: str) -> None:
    st.markdown("#### 🌍 DNS and the Modern Internet")
    guidance_panel.render_task_intro(
        "Read through how DNS supports distributed, CDN-based infrastructure.",
        why="This is how most large services actually operate today.",
    )
    _mark_interacted(instance_id)

    st.markdown("DNS can return addresses associated with **distributed infrastructure** - a name resolving to a nearby CDN edge location rather than one fixed server, using the same multiple-A-record and geo-aware techniques you've already seen.")
    st.caption("DNS alone doesn't perform every CDN routing decision - it works together with the broader infrastructure, providing the addressing layer other systems build on top of.")

    with st.expander("🔵 Optional: DNS logging and privacy"):
        st.caption(
            "Resolvers may log DNS queries for troubleshooting, security monitoring, or policy "
            "enforcement - but those same logs can reveal browsing-related metadata, creating a "
            "real privacy/security trade-off worth being aware of."
        )

    guidance_panel.render_next_step("With every concept covered, put it all together and trace a complete, real website lookup yourself.")


_SECTION_RENDERERS = {
    "dnssec_problem": _render_dnssec_problem,
    "dnssec_concept": _render_dnssec_concept,
    "dnssec_failure": _render_dnssec_failure,
    "encrypted_dns": _render_encrypted_dns,
    "split_dns": _render_split_dns,
    "dns_cdn_modern": _render_dns_cdn_modern,
}