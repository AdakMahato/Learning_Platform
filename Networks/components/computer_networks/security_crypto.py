"""Authentication, authorization, hashing, encryption, signatures, and certificates.

    Investigation / Sandbox
          v
    Pure crypto/identity functions (this module) - a real SHA-256 hash
    for the hashing demo (genuinely demonstrating the avalanche effect,
    not a fabricated digest), and a real certificate-validity check
          v
    Streamlit rendering
"""

from __future__ import annotations

import hashlib
from typing import Any

import streamlit as st

from components import guidance_panel

_USERS: dict[str, dict[str, Any]] = {
    "student01": {"role": "Student", "permissions": ["View own grades", "Enroll in courses", "View own schedule"]},
    "faculty01": {"role": "Faculty", "permissions": ["View own grades", "Modify course grades", "View class rosters"]},
    "admin01": {"role": "Administrator", "permissions": ["Manage users", "Modify any record", "View system logs"]},
}


def sha256_hex(text: str) -> str:
    """A real SHA-256 hash, hex-encoded - not a fabricated digest. Genuinely
    demonstrates the avalanche effect: a one-character input change
    produces a completely different output.
    """
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def salted_hash(password: str, salt: str) -> str:
    """A salted hash - the salt is concatenated before hashing, exactly
    demonstrating why identical passwords with different salts produce
    completely different stored values.
    """
    return sha256_hex(salt + password)


def evaluate_certificate(cert: dict[str, Any], expected_hostname: str, current_year: int, trusted_issuers: set[str]) -> dict[str, Any]:
    """Whether a certificate should be trusted for a given hostname - a
    real (if simplified) validation check: hostname match, validity
    period, and issuer trust, each checked independently.
    """
    issues = []
    if cert["subject"] != expected_hostname:
        issues.append(f"Hostname mismatch: certificate is for '{cert['subject']}', not '{expected_hostname}'.")
    if cert["expiry_year"] < current_year:
        issues.append(f"Certificate expired in {cert['expiry_year']}.")
    if cert["issuer"] not in trusted_issuers:
        issues.append(f"Issuer '{cert['issuer']}' is not a trusted certificate authority.")
    return {"trusted": len(issues) == 0, "issues": issues}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "auth_vs_authz")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown security_crypto section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("security_crypto_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("security_crypto_instances", {})[instance_id] = True


# --- Section 1: Authentication vs. Authorization --------------------------


def _render_auth_vs_authz(instance_id: str) -> None:
    st.markdown("#### 🔑 Authentication vs. Authorization")
    key = f"security_crypto_{instance_id}_auth"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Log in as different simulated users and see what each one is actually permitted to do.",
            why="These two words get used almost interchangeably, but they answer genuinely different questions.",
            look_for="How successfully logging in never automatically grants every possible permission.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Authentication:** \"Who are you?\"  •  **Authorization:** \"What are you allowed to do?\"")
    username = st.selectbox("Username", list(_USERS.keys()), key=f"{key}_user")
    if st.button("Log in", key=f"{key}_login"):
        st.session_state[f"{key}_logged_in"] = username

    logged_in = st.session_state.get(f"{key}_logged_in")
    if logged_in:
        user = _USERS[logged_in]
        st.success(f"Authenticated as **{logged_in}** ({user['role']})")
        st.markdown("**Authorized permissions:**")
        for p in user["permissions"]:
            st.markdown(f"- {p}")

    guidance_panel.render_explanation(
        "Every one of these accounts can successfully authenticate - that step only confirms identity. "
        "What each one is then *authorized* to actually do is a completely separate question, decided "
        "by role. Successful authentication never automatically implies authorization for every action."
    )
    guidance_panel.render_next_step("See how these actions get recorded, so they can be reviewed later.")


# --- Section 2: Accounting/Auditing ---------------------------------------

_AUTH_LOG: list[dict[str, str]] = [
    {"user": "student01", "time": "10:31:20", "source": "192.168.10.50", "action": "Login success"},
    {"user": "student01", "time": "10:31:45", "source": "192.168.10.50", "action": "Viewed grades"},
    {"user": "admin01", "time": "10:32:10", "source": "192.168.10.99", "action": "Login success"},
]


def _render_accounting(instance_id: str) -> None:
    st.markdown("#### 📋 Accounting / Auditing")
    guidance_panel.render_task_intro(
        "Look through this authentication log.",
        why="Knowing who did what, and when, is what makes any later investigation possible at all.",
        look_for="The specific fields every entry records - not just 'something happened.'",
    )
    _mark_interacted(instance_id)

    st.info("**Accounting/auditing** answers: what happened? Who did it? When? From where?")
    st.table({"User": [e["user"] for e in _AUTH_LOG], "Time": [e["time"] for e in _AUTH_LOG],
              "Source": [e["source"] for e in _AUTH_LOG], "Action": [e["action"] for e in _AUTH_LOG]})

    guidance_panel.render_explanation(
        "Every one of these fields matters for a future investigation: *who* narrows down which "
        "account, *when* establishes a timeline, *from where* reveals whether the source looks "
        "expected, and *what action* shows exactly what happened. Later in this investigation, you'll "
        "use a log exactly like this to investigate a suspicious login."
    )
    guidance_panel.render_next_step("Now look at how passwords themselves should actually be protected.")


# --- Section 3: Password Security -----------------------------------------


def _render_password_security(instance_id: str) -> None:
    st.markdown("#### 🔒 Password Security")
    guidance_panel.render_task_intro(
        "Read through these defensive password concepts.",
        why="This investigation teaches defense, not attack - understanding how passwords should be protected matters more than any technique for breaking them.",
    )
    _mark_interacted(instance_id)

    st.markdown("- **Password strength** - longer, less predictable passwords resist more guessing attempts.")
    st.markdown("- **Password reuse** - using the same password across services means one breach can compromise many accounts.")
    st.markdown("- **MFA (multi-factor authentication)** - requiring a second, independent factor beyond just a password.")
    st.markdown("- **Password storage** - passwords should not normally be stored as plaintext.")

    st.code("Input\n  ↓\nHash function\n  ↓\nDigest", language=None)
    st.info("Instead of storing a password directly, a system stores a **hash** of it - a one-way transformation of the input.")

    guidance_panel.render_explanation(
        "If a password database is ever exposed, storing hashes (rather than plaintext passwords) "
        "means an attacker doesn't automatically get usable passwords - they get digests that don't "
        "directly reveal the original input. This is exactly why hashing matters, which you'll now try "
        "yourself."
    )
    guidance_panel.render_next_step("See a hash function in action, on real input.")


# --- Section 4: Hashing Demonstration -------------------------------------


def _render_hashing_demo(instance_id: str) -> None:
    st.markdown("#### 🔢 Hashing, Live")
    key = f"security_crypto_{instance_id}_hash"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Hash a password, then change just one character and hash it again.",
            why="Seeing the output change completely from a tiny input change is the core property that makes hashing useful here.",
            look_for="How different the two digests are, given how similar the two inputs are.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    text1 = st.text_input("Input 1", value="password123", key=f"{key}_t1")
    text2 = st.text_input("Input 2", value="password124", key=f"{key}_t2")

    st.code(f"SHA-256(\"{text1}\") =\n{sha256_hex(text1)}", language=None)
    st.code(f"SHA-256(\"{text2}\") =\n{sha256_hex(text2)}", language=None)

    guidance_panel.render_explanation(
        "This is a real SHA-256 hash - notice a single-character difference between the two inputs "
        "produces a completely different-looking digest, with no obvious relationship between them. "
        "This sensitivity is often called the **avalanche effect**, and it's exactly why a stored hash "
        "doesn't reveal anything obvious about the original password, even to someone who can see it."
    )
    guidance_panel.render_next_step("See why a hash alone still isn't quite enough.")


# --- Section 5: Salt ---------------------------------------------------


def _render_salt(instance_id: str) -> None:
    st.markdown("#### 🧂 Salt")
    key = f"security_crypto_{instance_id}_salt"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Hash the same password with two different salts and compare the results.",
            why="Two users with the identical password would otherwise produce identical hashes - a real, exploitable pattern in a stolen database.",
            look_for="That the two results share nothing in common, despite the password being identical both times.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    password = st.text_input("Password (same both times)", value="password123", key=f"{key}_pw")
    col1, col2 = st.columns(2)
    with col1:
        salt1 = st.text_input("Salt 1", value="a1b2c3", key=f"{key}_s1")
        st.code(f"salted_hash =\n{salted_hash(password, salt1)}", language=None)
    with col2:
        salt2 = st.text_input("Salt 2", value="x9y8z7", key=f"{key}_s2")
        st.code(f"salted_hash =\n{salted_hash(password, salt2)}", language=None)

    st.code("Password + Salt → Hash → Stored verifier", language=None)
    guidance_panel.render_explanation(
        "Even with the exact same password, a unique salt per user produces a completely different "
        "stored hash. This defeats precomputed lookup-table attacks that rely on many accounts sharing "
        "identical, unsalted hashes for the same common password."
    )
    guidance_panel.render_next_step("Compare hashing against a genuinely different concept: encryption.")


# --- Section 6: Encryption vs. Hashing ------------------------------------


def _render_encryption_vs_hashing(instance_id: str) -> None:
    st.markdown("#### 🔄 Encryption vs. Hashing")
    guidance_panel.render_task_intro(
        "Compare these two processes directly.",
        why="Both transform data, which makes them easy to conflate - but they serve fundamentally different purposes.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Encryption**")
        st.code("Plaintext\n  ↓ encrypt\nCiphertext\n  ↓ decrypt (with key)\nPlaintext", language=None)
        st.caption("Reversible, given the appropriate key.")
    with col2:
        st.markdown("**Hashing**")
        st.code("Input\n  ↓ hash\nDigest", language=None)
        st.caption("Designed as a one-way transformation in typical password-storage use.")

    guidance_panel.render_explanation(
        "Encryption is meant to be reversed by someone with the right key - that's the whole point, "
        "for protecting data that needs to be read again later. Hashing for password storage is "
        "specifically meant *not* to be reversed - the system only ever needs to check whether a new "
        "hash matches the stored one, never to recover the original password."
    )
    guidance_panel.render_next_step("Encryption itself comes in two fundamentally different approaches.")


# --- Section 7: Symmetric vs. Asymmetric ----------------------------------


def _render_symmetric_asymmetric(instance_id: str) -> None:
    st.markdown("#### 🔐 Symmetric vs. Asymmetric Encryption")
    guidance_panel.render_task_intro(
        "Compare the two key models.",
        why="This distinction underlies how HTTPS/TLS actually establishes a secure connection - worth understanding before revisiting certificates.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Symmetric**")
        st.code("Alice ---- shared secret ---- Bob", language=None)
        st.caption("The same secret key encrypts and decrypts - both parties must have it.")
    with col2:
        st.markdown("**Asymmetric**")
        st.code("Public key  ↔  Private key", language=None)
        st.caption("A mathematically related key pair - what one key encrypts, only the other can decrypt.")

    guidance_panel.render_explanation(
        "Symmetric encryption is generally faster but requires securely sharing a secret key in "
        "advance - a real logistical challenge. Asymmetric encryption solves that key-distribution "
        "problem (a public key can be shared openly), but is generally more computationally expensive. "
        "Real systems like TLS commonly use both together: asymmetric encryption to establish a "
        "connection, then a symmetric key for the actual ongoing data transfer."
    )
    guidance_panel.render_next_step("See how asymmetric keys also enable something beyond just confidentiality: verifying who sent a message.")


# --- Section 8: Digital Signatures -----------------------------------------


def _render_digital_signatures(instance_id: str) -> None:
    st.markdown("#### ✍️ Digital Signatures")
    guidance_panel.render_task_intro(
        "Walk through the signing and verification process, step by step.",
        why="Signatures provide integrity and authenticity - proof a message wasn't altered and genuinely came from who it claims.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Sender:**")
    st.code("Message\n  ↓ hash\nDigest\n  ↓ sign with private key\nSignature (sent along with the message)", language=None)
    st.markdown("**Receiver:**")
    st.code("Message\n  ↓ hash\nDigest A\n\nSignature\n  ↓ verify using sender's public key\nDigest B\n\nDigest A == Digest B?  →  Valid", language=None)

    guidance_panel.render_explanation(
        "If the message was altered in transit, the receiver's freshly-computed digest won't match "
        "what the signature verifies to - revealing tampering. If the signature wasn't actually "
        "created with the claimed sender's private key, verification with their public key will fail "
        "too. This is how a signature provides both integrity (unaltered) and authenticity (genuinely "
        "from the claimed sender)."
    )
    guidance_panel.render_next_step("Connect all of this directly back to HTTPS, which you first saw in Mission 2.")


# --- Section 9: Certificates ---------------------------------------------


def _render_certificates(instance_id: str) -> None:
    st.markdown("#### 📜 Certificates")
    guidance_panel.render_task_intro(
        "Think through how your browser actually decides to trust a server's public key.",
        why="You saw TLS/HTTPS work in Mission 2 - this is the missing piece explaining exactly how trust gets established.",
    )
    _mark_interacted(instance_id)

    st.markdown("**When your browser connects to HTTPS, how does it gain confidence the server's public key genuinely belongs to the intended site?**")
    st.info("**Certificate** - a document binding a public key to an identity (like a domain name), issued and vouched for by a **Certificate Authority (CA)**.")

    st.markdown("A certificate typically includes: **subject/domain identity**, the **public key**, a **validity period**, and the **issuing CA** - forming a **certificate chain** back to a CA your browser already trusts.")

    guidance_panel.render_explanation(
        "Your browser doesn't inherently trust a random public key claiming to belong to a site - it "
        "trusts a certificate specifically because it's signed by a CA already in the browser's own "
        "trusted list. That's exactly what turns \"here's a public key\" into \"here's a public key I "
        "have real reason to believe belongs to this specific site.\""
    )
    guidance_panel.render_next_step("Now put this into practice: inspect real certificates, including some that shouldn't be trusted.")


# --- Section 10: Certificate Inspector -------------------------------------

_VALID_CERT: dict[str, Any] = {"subject": "example.edu", "issuer": "Example Trusted CA", "expiry_year": 2027, "public_key": "04:A1:B2:...", "san": "example.edu"}
_EXPIRED_CERT: dict[str, Any] = {"subject": "example.edu", "issuer": "Example Trusted CA", "expiry_year": 2023, "public_key": "04:C3:D4:...", "san": "example.edu"}
_WRONG_HOST_CERT: dict[str, Any] = {"subject": "different-site.com", "issuer": "Example Trusted CA", "expiry_year": 2027, "public_key": "04:E5:F6:...", "san": "different-site.com"}
_UNTRUSTED_CERT: dict[str, Any] = {"subject": "example.edu", "issuer": "Unknown Issuer Inc", "expiry_year": 2027, "public_key": "04:11:22:...", "san": "example.edu"}
_TRUSTED_ISSUERS = {"Example Trusted CA"}
_CURRENT_YEAR = 2026


def _render_certificate_inspector(instance_id: str) -> None:
    st.markdown("#### 🔍 Certificate Inspector")
    key = f"security_crypto_{instance_id}_cert"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Inspect four certificates presented for 'example.edu' and decide, for each, whether the browser should trust it.",
            why="Real certificate validation checks several independent conditions - any one failing is enough to break trust.",
            look_for="Which specific condition fails for each problematic certificate.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    certs = {"Valid certificate": _VALID_CERT, "Expired certificate": _EXPIRED_CERT,
             "Wrong hostname": _WRONG_HOST_CERT, "Untrusted issuer": _UNTRUSTED_CERT}
    choice = st.selectbox("Certificate presented for example.edu", list(certs.keys()), key=f"{key}_choice")
    cert = certs[choice]

    st.json(cert)
    result = evaluate_certificate(cert, "example.edu", _CURRENT_YEAR, _TRUSTED_ISSUERS)
    if result["trusted"]:
        st.success("✅ Should be trusted - every check passes.")
    else:
        st.error("❌ Should NOT be trusted:")
        for issue in result["issues"]:
            st.markdown(f"- {issue}")

    guidance_panel.render_explanation(
        "Real certificate validation checks several genuinely independent things - hostname match, "
        "validity period, and issuer trust among them. Any single failed check is reason enough to "
        "reject a certificate, regardless of how correct the others look."
    )
    guidance_panel.render_next_step("With identity and trust covered, it's time to look at attacks against the network layer you already know well: ARP.")


_SECTION_RENDERERS = {
    "auth_vs_authz": _render_auth_vs_authz,
    "accounting": _render_accounting,
    "password_security": _render_password_security,
    "hashing_demo": _render_hashing_demo,
    "salt": _render_salt,
    "encryption_vs_hashing": _render_encryption_vs_hashing,
    "symmetric_asymmetric": _render_symmetric_asymmetric,
    "digital_signatures": _render_digital_signatures,
    "certificates": _render_certificates,
    "certificate_inspector": _render_certificate_inspector,
}