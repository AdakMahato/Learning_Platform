"""Security-protocol troubleshooting: the systematic workflow, guided incidents,
and the final independent challenge.

Mirrors the architecture of this platform's other diagnostic challenges,
built entirely on components.computer_networks.security_protocols_model.diagnose_security_protocol_incident.
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.security_protocols_model import diagnose_security_protocol_incident

_WORKFLOW_STEPS = [
    "Did the TLS handshake even begin/complete at a basic level?", "Is there a mutually supported TLS version?",
    "Does the certificate chain actually link to a trusted root?", "Is every certificate in the chain within its validity period?",
    "Has any certificate in the chain been revoked?",
]

CATEGORIES: tuple[str, ...] = ("cert_revoked", "cert_chain_broken", "cert_expired", "version_mismatch", "handshake_failed")

CATEGORY_LABELS: dict[str, str] = {
    "cert_revoked": "The certificate has been revoked",
    "cert_chain_broken": "The certificate chain doesn't link to a trusted root",
    "cert_expired": "The certificate has expired",
    "version_mismatch": "No mutually supported TLS version",
    "handshake_failed": "The handshake failed for another reason",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "cert_revoked": ("Revocation overrides everything else", "A revoked certificate should never be trusted again, regardless of an otherwise-valid chain or unexpired dates - revocation exists specifically to handle compromise before natural expiry."),
    "cert_chain_broken": ("Chain integrity matters, not just the leaf", "Every issuer/subject link in the chain must actually connect - a broken link anywhere breaks trust in the entire chain, even if the leaf certificate itself looks fine."),
    "cert_expired": ("Validity period is checked independently", "Certificate expiry is a separate condition from chain structure - a structurally perfect chain can still fail if any certificate has expired."),
    "version_mismatch": ("Negotiation requires genuine overlap", "If client and server share no mutually supported version, the handshake cannot proceed at all - this happens before certificates are even exchanged."),
    "handshake_failed": ("Not every failure is certificate-related", "Basic connectivity, cipher suite support, or other handshake issues can prevent TLS from completing, independent of certificate validity."),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {"id": "cert_revoked", "category": "cert_revoked", "handshake_failed": False, "cert_chain_broken": False, "cert_expired": False, "version_mismatch": False, "cert_revoked": True},
    {"id": "cert_chain_broken", "category": "cert_chain_broken", "handshake_failed": False, "cert_chain_broken": True, "cert_expired": False, "version_mismatch": False, "cert_revoked": False},
    {"id": "cert_expired", "category": "cert_expired", "handshake_failed": False, "cert_chain_broken": False, "cert_expired": True, "version_mismatch": False, "cert_revoked": False},
    {"id": "version_mismatch", "category": "version_mismatch", "handshake_failed": False, "cert_chain_broken": False, "cert_expired": False, "version_mismatch": True, "cert_revoked": False},
    {"id": "handshake_failed", "category": "handshake_failed", "handshake_failed": True, "cert_chain_broken": False, "cert_expired": False, "version_mismatch": False, "cert_revoked": False},
)

_SCENARIOS_BY_ID = {s["id"]: s for s in SCENARIOS}

TOOLS: tuple[tuple[str, str], ...] = (
    ("handshake_log", "🤝 Handshake Log"), ("chain_check", "⛓️ Certificate Chain Check"),
    ("expiry_check", "📅 Validity Period Check"), ("revocation_check", "🚫 Revocation Check"), ("version_check", "🔢 Version Negotiation Log"),
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "workflow")
    if section == "workflow":
        _render_workflow(instance_id)
    elif section.startswith("guided_incident_"):
        _render_guided_incident(instance_id, section)
    elif section == "final_challenge":
        _render_final_challenge(instance_id)
    else:
        st.error(f"Unknown security_protocols_troubleshooting section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("sp_ts_instances", {}).get(instance_id)
    if state is not None and "submitted" in state:
        return bool(state["submitted"])
    return instance_id in st.session_state.get("sp_ts_viewed", {})


def _mark_viewed(instance_id: str) -> None:
    st.session_state.setdefault("sp_ts_viewed", {})[instance_id] = True


# --- Section: Workflow -----------------------------------------------


def _render_workflow(instance_id: str) -> None:
    st.markdown("#### 🧭 Security-Protocol Diagnostic Workflow")
    guidance_panel.render_task_intro(
        "Read through this systematic diagnostic order.",
        why="\"The site shows a security warning\" can have several genuinely different causes - checking in order prevents jumping to conclusions.",
    )
    _mark_viewed(instance_id)

    for i, step in enumerate(_WORKFLOW_STEPS, start=1):
        st.markdown(f"**{i}.** {step}")

    guidance_panel.render_next_step("Apply this workflow to several guided incidents, each with a genuinely different cause.")


# --- Guided Incidents ------------------------------------------------

_GUIDED_INCIDENTS = {
    "guided_incident_revoked": "cert_revoked", "guided_incident_chain": "cert_chain_broken",
    "guided_incident_version": "version_mismatch",
}


def _render_guided_incident(instance_id: str, section: str) -> None:
    category = _GUIDED_INCIDENTS[section]
    scenario = _SCENARIOS_BY_ID[category]
    st.markdown(f"#### 🔎 Guided Incident: {CATEGORY_LABELS[category]}")
    guidance_panel.render_task_intro(
        "Walk through the evidence for this specific incident.",
        why="Seeing exactly how each cause surfaces prepares you for the final challenge, where nothing will be labeled.",
    )
    _mark_viewed(instance_id)

    with st.expander("🔧 Check the relevant evidence"):
        st.markdown(f"Handshake completed: {'❌ No' if scenario['handshake_failed'] else '✅ Yes'}")
        st.markdown(f"Chain links to trusted root: {'❌ No' if scenario['cert_chain_broken'] else '✅ Yes'}")
        st.markdown(f"Certificate within validity period: {'❌ No - expired' if scenario['cert_expired'] else '✅ Yes'}")
        st.markdown(f"Mutually supported TLS version: {'❌ No' if scenario['version_mismatch'] else '✅ Yes'}")
        st.markdown(f"Certificate revoked: {'⚠️ Yes' if scenario['cert_revoked'] else 'No'}")
    with st.expander("📦 Run the full diagnosis"):
        result = diagnose_security_protocol_incident(scenario["handshake_failed"], scenario["cert_chain_broken"], scenario["cert_expired"], scenario["version_mismatch"], scenario["cert_revoked"])
        st.error(result["reason"])

    st.success(f"**Diagnosis:** {CATEGORY_LABELS[category]}")
    topic, summary = CONCEPT_REVIEW[category]
    guidance_panel.render_explanation(f"**{topic}.** {summary}")
    guidance_panel.render_next_step("Continue to the next guided incident, or move on to the independent challenge once you've seen enough.")


# --- Final Independent Challenge -------------------------------------


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("sp_ts_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("sp_ts_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    return {"scenario_id": scenario["id"], "inspected": set(), "submitted": False, "attempt": counters[instance_id]}


def _render_final_challenge(instance_id: str) -> None:
    st.markdown("#### 🕵️ The Site Shows a Security Warning")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.info("**INCIDENT**\n\nA student reports a security warning when visiting a university web service. Investigate the handshake log, certificate chain, validity period, revocation status, and version negotiation - in whatever order you choose - before diagnosing the root cause.")
    st.caption("A security warning alone doesn't tell you which specific check actually failed.")

    tool_labels = ["— Select a tool —"] + [label for _, label in TOOLS]
    chosen = st.selectbox("Investigate", tool_labels, key=f"sp_ts_{instance_id}_{state['attempt']}_tool")
    if chosen != tool_labels[0]:
        tool_id = next(tid for tid, label in TOOLS if label == chosen)
        state["inspected"].add(tool_id)
        with st.container(border=True):
            if tool_id == "handshake_log":
                st.markdown("Handshake status: " + ("❌ Failed" if scenario["handshake_failed"] else "✅ Completed"))
            elif tool_id == "chain_check":
                st.markdown("Certificate chain: " + ("❌ Broken - does not link to a trusted root" if scenario["cert_chain_broken"] else "✅ Valid chain"))
            elif tool_id == "expiry_check":
                st.markdown("Validity period: " + ("❌ Expired" if scenario["cert_expired"] else "✅ Within validity period"))
            elif tool_id == "revocation_check":
                st.markdown("Revocation status: " + ("⚠️ REVOKED" if scenario["cert_revoked"] else "✅ Not revoked"))
            elif tool_id == "version_check":
                st.markdown("Version negotiation: " + ("❌ No mutually supported version" if scenario["version_mismatch"] else "✅ Successfully negotiated"))
        st.caption(f"Tools checked so far: {', '.join(t for t, _ in TOOLS if t in state['inspected'])}")

    st.divider()
    if state["submitted"]:
        _render_result(instance_id, state, scenario)
        if st.button("🔄 New Scenario", key=f"sp_ts_{instance_id}_{state['attempt']}_new"):
            st.session_state["sp_ts_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["inspected"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    key = f"sp_ts_{instance_id}_{state['attempt']}"
    labels = [CATEGORY_LABELS[c] for c in CATEGORIES]
    selected_label = st.radio("What's the root cause?", labels, key=f"{key}_diag")
    fix = st.text_area("Proposed fix", key=f"{key}_fix", height=70)

    if st.button("Submit Diagnosis", key=f"{key}_submit"):
        selected_category = CATEGORIES[labels.index(selected_label)]
        state.update({"submitted": True, "selected_category": selected_category, "correct": selected_category == scenario["category"], "fix": fix})
        st.rerun()


def _render_result(instance_id: str, state: dict[str, Any], scenario: dict[str, Any]) -> None:
    st.markdown("**Diagnosis**")
    if state["correct"]:
        st.success(f"Correct - {CATEGORY_LABELS[scenario['category']]}.")
    else:
        st.error(f"Not quite. You diagnosed **{CATEGORY_LABELS[state['selected_category']]}**, but the actual cause was **{CATEGORY_LABELS[scenario['category']]}**.")

    st.markdown("**Mechanism**")
    topic, summary = CONCEPT_REVIEW[scenario["category"]]
    st.info(f"**{topic}.** {summary}")

    if state.get("fix", "").strip():
        st.markdown("**Your proposed fix**")
        st.caption(state["fix"])

    st.markdown("**Verification**")
    st.success("Re-checking the handshake log, certificate chain, validity period, revocation status, and version negotiation after the fix should all show healthy, consistent results.")


_SECTION_RENDERERS = {"workflow": _render_workflow, "final_challenge": _render_final_challenge}