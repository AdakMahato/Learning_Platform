"""TLS versions, downgrade attacks, cipher suites, and perfect forward secrecy.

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
from components.computer_networks.security_protocols_model import is_downgrade_possible, negotiate_tls_version


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "tls_versions")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown tls_deep_dive section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("tlsdd_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("tlsdd_instances", {})[instance_id] = True

_ALL_VERSIONS = ["SSLv3", "TLS 1.0", "TLS 1.1", "TLS 1.2", "TLS 1.3"]


# --- Section 1: TLS Versions ---------------------------------------------


def _render_tls_versions(instance_id: str) -> None:
    st.markdown("#### 🔢 TLS Versions")
    guidance_panel.render_task_intro(
        "Recall the TLS handshake you already stepped through. Now learn that TLS itself has evolved through several versions.",
        why="Not every version provides equal security - some are genuinely considered insecure today.",
    )
    _mark_interacted(instance_id)

    st.table({"Version": _ALL_VERSIONS, "Status": ["Deprecated/insecure", "Deprecated", "Deprecated", "Widely used", "Current, faster handshake"]})
    st.error("**SSLv3, TLS 1.0, and TLS 1.1 are considered insecure by modern standards** and are disabled in most current browsers/servers.")

    guidance_panel.render_next_step("See exactly how client and server settle on which version to actually use.")


# --- Section 2: Version Negotiation (interactive) --------------------------


def _render_version_negotiation(instance_id: str) -> None:
    st.markdown("#### 🤝 Version Negotiation")
    key = f"tlsdd_{instance_id}_negotiation"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Choose which versions the client and server each support, and watch the actual negotiated version computed live.",
            why="This is the real rule: the highest version both sides support - genuinely computed from both lists, not assumed.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    client_versions = st.multiselect("Client supports", _ALL_VERSIONS, default=["TLS 1.2", "TLS 1.3"], key=f"{key}_client")
    server_versions = st.multiselect("Server supports", _ALL_VERSIONS, default=["TLS 1.0", "TLS 1.1", "TLS 1.2"], key=f"{key}_server")

    result = negotiate_tls_version(client_versions, server_versions)
    if result["negotiated"]:
        st.success(f"Negotiated version: **{result['negotiated']}** (the highest version both sides support)")
    else:
        st.error("No mutually supported version - the handshake fails.")

    guidance_panel.render_next_step("See what happens when an attacker interferes with this exact negotiation.")


# --- Section 3: Downgrade Attack (interactive, real before/after) ---------


def _render_downgrade_attack(instance_id: str) -> None:
    st.markdown("#### ⬇️ Downgrade Attacks")
    key = f"tlsdd_{instance_id}_downgrade"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "An on-path attacker strips TLS 1.3 from what the client offers, before the server ever sees it. Watch the honest and attacked negotiations compared side by side.",
            why="This is a real category of attack - manipulating the negotiation itself to force a weaker, more exploitable version.",
            look_for="Whether the final negotiated version actually changes because of the attacker's interference.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    client_versions = ["TLS 1.2", "TLS 1.3"]
    server_versions = ["TLS 1.0", "TLS 1.1", "TLS 1.2", "TLS 1.3"]
    stripped = st.multiselect("Attacker strips these versions from the client's offer", client_versions, default=["TLS 1.3"], key=f"{key}_stripped")

    result = is_downgrade_possible(client_versions, stripped, server_versions)
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Honest negotiation**")
        st.success(result["honest_version"])
    with col2:
        st.markdown("**With attacker interference**")
        if result["downgrade_occurred"]:
            st.error(result["attacked_version"])
        else:
            st.success(result["attacked_version"])

    if result["downgrade_occurred"]:
        st.warning("A real downgrade occurred - the connection now uses a weaker version than both sides actually support, purely because of the attacker's interference with the negotiation.")

    guidance_panel.render_next_step("Learn about one more layer of the handshake: which specific cryptographic algorithms actually get used.")


# --- Section 4: Cipher Suites (brief) --------------------------------------


def _render_cipher_suites(instance_id: str) -> None:
    st.markdown("#### 🔐 Cipher Suites")
    guidance_panel.render_task_intro(
        "Read through what a cipher suite actually specifies.",
        why="TLS version alone doesn't fully determine security - the specific algorithms chosen matter too.",
    )
    _mark_interacted(instance_id)

    st.code("Cipher suite example:\nTLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384\n\n  Key exchange: ECDHE\n  Authentication: RSA\n  Bulk encryption: AES-256-GCM\n  Hash: SHA-384", language=None)
    st.caption("Not required to memorize this naming format - the key idea is that a cipher suite bundles several algorithm choices together, not just one.")

    guidance_panel.render_next_step("Learn a specific, important security property connected to the key-exchange choice within a cipher suite.")


# --- Section 5: Perfect Forward Secrecy ------------------------------------


def _render_forward_secrecy(instance_id: str) -> None:
    st.markdown("#### 🔮 Perfect Forward Secrecy")
    guidance_panel.render_task_intro(
        "Think through a specific scenario: a server's long-term private key is stolen a year from now.",
        why="Whether past traffic is protected depends entirely on a specific design choice made during the original handshake.",
    )
    _mark_interacted(instance_id)

    st.markdown("**If a server's long-term private key is stolen later, can an attacker decrypt *past* recorded traffic?**")
    answer = st.radio("Your thinking", ["Yes, always - the private key unlocks everything", "Depends on the key-exchange method used at the time", "No, past traffic is always safe"], key=f"tlsdd_{instance_id}_pfs_q", index=None)
    if answer and "Depends" in answer:
        st.success("Exactly right.")

    st.info("**Perfect Forward Secrecy (PFS):** using ephemeral (temporary, per-session) key-exchange values means each session's actual encryption key isn't simply derivable from the server's long-term private key - so a future key compromise doesn't retroactively expose past traffic.")
    st.caption("This directly connects to the ephemeral Diffie-Hellman values from the key-exchange section - a genuinely fresh value per session is what makes forward secrecy possible.")

    guidance_panel.render_next_step("With TLS covered in depth, learn about protecting entire network paths, not just individual connections.")


_SECTION_RENDERERS = {
    "tls_versions": _render_tls_versions,
    "version_negotiation": _render_version_negotiation,
    "downgrade_attack": _render_downgrade_attack,
    "cipher_suites": _render_cipher_suites,
    "forward_secrecy": _render_forward_secrecy,
}