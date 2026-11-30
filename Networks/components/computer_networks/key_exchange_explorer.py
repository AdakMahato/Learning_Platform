"""Key exchange: the distribution problem, and a genuinely interactive Diffie-Hellman calculator.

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
from components import numeric_predict
from components.computer_networks.security_protocols_model import (
    diffie_hellman_public_value, diffie_hellman_shared_secret, rsa_decrypt, rsa_encrypt,
    rsa_is_valid_public_exponent, rsa_modulus, rsa_private_exponent, rsa_totient,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "key_distribution_problem")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown key_exchange_explorer section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("kx_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("kx_instances", {})[instance_id] = True


# --- Section 1: The Key Distribution Problem ------------------------------


def _render_key_distribution_problem(instance_id: str) -> None:
    st.markdown("#### 🔑 How Do Two Strangers Agree on a Secret Key?")
    guidance_panel.render_task_intro(
        "Recall symmetric encryption from the Security Investigation - both sides need the *same* key. But how do they agree on it in the first place, over a network an eavesdropper can watch?",
        why="This is one of the foundational problems modern cryptography actually had to solve.",
        look_for="Whether simply sending the key over the network would work.",
    )
    _mark_interacted(instance_id)

    st.markdown("**If Alice just sends the symmetric key to Bob directly, what happens?**")
    answer = st.radio("Your thinking", ["Perfectly safe, as long as the connection looks normal", "An eavesdropper watching the traffic could capture the key itself", "Not sure"], key=f"kx_{instance_id}_q1", index=None)
    if answer and "eavesdropper" in answer:
        st.success("Exactly right - sending the key in the clear defeats the entire purpose of encrypting with it.")

    st.error("**Simply transmitting the key doesn't work** - anyone watching the network sees the key itself, not just the encrypted data.")

    guidance_panel.render_next_step("See the actual mathematical technique that solves this.")


# --- Section 2: Diffie-Hellman Concept -----------------------------------


def _render_dh_concept(instance_id: str) -> None:
    st.markdown("#### 🧮 Diffie-Hellman Key Exchange")
    guidance_panel.render_task_intro(
        "Read through the core idea before the actual math.",
        why="Diffie-Hellman lets two parties agree on a shared secret while only ever exchanging values that are safe to expose publicly.",
    )
    _mark_interacted(instance_id)

    st.code("Alice and Bob agree publicly on: a prime p, and a base g\n\nEach picks a PRIVATE number, never transmitted.\nEach computes and exchanges a PUBLIC value.\nEach combines the other's public value with their own private number.\n\nBoth arrive at the SAME shared secret - independently.", language=None)
    st.warning("An eavesdropper sees p, g, and both public values - but genuinely cannot easily derive the shared secret from those alone, for real mathematical reasons (the discrete logarithm problem) beyond this Workshop's scope.")

    guidance_panel.render_next_step("Work through the actual calculation yourself, with real numbers.")


# --- Section 3: Diffie-Hellman Calculator (the real, interactive proof) ---


def _render_dh_calculator(instance_id: str) -> None:
    st.markdown("#### 🔢 Diffie-Hellman Calculator")
    key = f"kx_{instance_id}_calc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Choose Alice's and Bob's private numbers and watch both sides independently compute the exact same shared secret.",
            why="This isn't a claim to take on faith - watch both calculations happen separately and compare the results yourself.",
            look_for="That Alice's and Bob's final numbers match, even though neither ever saw the other's private number.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    p, g = 23, 5
    st.markdown(f"**Public parameters (safe to share):** p = {p}, g = {g}")

    col1, col2 = st.columns(2)
    with col1:
        alice_private = st.slider("Alice's private number (secret)", 2, 20, 6, key=f"{key}_alice")
    with col2:
        bob_private = st.slider("Bob's private number (secret)", 2, 20, 15, key=f"{key}_bob")

    alice_public = diffie_hellman_public_value(g, alice_private, p)
    bob_public = diffie_hellman_public_value(g, bob_private, p)
    st.code(f"Alice computes: {g}^{alice_private} mod {p} = {alice_public}  (public - sent to Bob)\nBob computes:   {g}^{bob_private} mod {p} = {bob_public}  (public - sent to Alice)", language=None)

    alice_shared = diffie_hellman_shared_secret(bob_public, alice_private, p)
    bob_shared = diffie_hellman_shared_secret(alice_public, bob_private, p)
    st.code(f"Alice computes: {bob_public}^{alice_private} mod {p} = {alice_shared}\nBob computes:   {alice_public}^{bob_private} mod {p} = {bob_shared}", language=None)

    if alice_shared == bob_shared:
        st.success(f"✅ Both sides independently arrived at the same shared secret: **{alice_shared}**")
    else:
        st.error("Something doesn't match - this shouldn't happen mathematically. Try different values.")

    guidance_panel.render_next_step("Practice this exact process with a fresh set of numbers.")


# --- Section 4: DH Practice -----------------------------------------------


def _render_dh_practice(instance_id: str) -> None:
    st.markdown("#### ✍️ Try It Yourself")
    key = f"kx_{instance_id}_practice"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Calculate Alice's public value yourself before checking - then confirm the shared secret still matches on both sides.",
            why="Doing this calculation once by hand builds real confidence in what's actually happening.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    p, g, alice_private = 23, 5, 8
    st.markdown(f"**p = {p}, g = {g}, Alice's private number = {alice_private}**")
    answer = st.text_input(f"Calculate {g}^{alice_private} mod {p}", key=f"{key}_answer")
    if st.button("Check", key=f"{key}_check"):
        correct = diffie_hellman_public_value(g, alice_private, p)
        if answer.strip() == str(correct):
            st.success(f"Correct - {correct}")
        else:
            st.error(f"Not quite. {g}^{alice_private} mod {p} = {correct}")

    guidance_panel.render_next_step("Connect this directly to a protocol you already know.")


# --- Section 5: Why DH Matters for TLS -------------------------------------


def _render_dh_and_tls(instance_id: str) -> None:
    st.markdown("#### 🔗 Why This Matters for TLS")
    guidance_panel.render_task_intro(
        "Recall the TLS handshake from the Website Request mission.",
        why="This exact mathematical technique - or a closely related elliptic-curve variant - is what a real TLS handshake uses to establish a session key.",
    )
    _mark_interacted(instance_id)

    st.info("A real TLS handshake uses a key-exchange mechanism built on this same underlying idea (commonly an elliptic-curve variant of Diffie-Hellman in modern TLS) to establish a shared **session key** - without ever transmitting that key itself across the network.")
    st.caption("Modern TLS commonly uses ECDHE (elliptic-curve Diffie-Hellman, ephemeral) rather than the classic finite-field version shown here - the same core mathematical idea, implemented differently.")

    guidance_panel.render_next_step("Learn how a client actually knows it's talking to the real server in the first place: certificates and PKI.")


# --- Section 6: RSA Concept ------------------------------------------------


def _render_rsa_concept(instance_id: str) -> None:
    st.markdown("#### 🔐 RSA: A Different Kind of Key Pair")
    guidance_panel.render_task_intro(
        "Read through how RSA's approach differs fundamentally from Diffie-Hellman's.",
        why="DH lets two parties agree on ONE shared secret together. RSA instead gives one party a genuine key PAIR - anyone can encrypt with the public half, but only the matching private half can decrypt.",
    )
    _mark_interacted(instance_id)

    st.code(
        "Diffie-Hellman: both sides jointly compute the SAME shared secret.\n\n"
        "RSA: one party publishes a PUBLIC key (e, n) that anyone can use to\n"
        "encrypt a message to them, and keeps a PRIVATE key (d, n) that only\n"
        "they can use to decrypt it.",
        language=None,
    )
    st.warning("**These two toy numbers are NOT interchangeable in real systems** - RSA and Diffie-Hellman solve genuinely different problems (encryption-to-a-public-key vs. joint-secret-agreement), even though both rely on hard number-theory problems.")

    guidance_panel.render_next_step("Work through a complete RSA key generation and encrypt/decrypt cycle, step by step.")


# --- Section 7: RSA Worked Example (full key generation + encrypt/decrypt) -


_RSA_WORKED_P, _RSA_WORKED_Q, _RSA_WORKED_E, _RSA_WORKED_M = 3, 11, 3, 5


def _render_rsa_worked_example(instance_id: str) -> None:
    st.markdown("#### 🧮 RSA Worked Example")
    guidance_panel.render_task_intro(
        "Follow a complete RSA key generation, encryption, and decryption, using genuinely tiny numbers so every step is checkable by hand.",
        why="Real RSA uses primes hundreds of digits long - the tiny numbers here are purely for hand-computability, not security. The mechanism is identical either way.",
    )
    _mark_interacted(instance_id)

    p, q, e, m = _RSA_WORKED_P, _RSA_WORKED_Q, _RSA_WORKED_E, _RSA_WORKED_M
    n = rsa_modulus(p, q)
    phi = rsa_totient(p, q)
    valid_e = rsa_is_valid_public_exponent(e, phi)
    d = rsa_private_exponent(e, phi)
    c = rsa_encrypt(m, e, n)
    recovered = rsa_decrypt(c, d, n)

    st.markdown(f"**Step 1-2: choose small primes and compute n.** p = {p}, q = {q}")
    st.code(f"n = p × q = {p} × {q} = {n}", language=None)

    st.markdown("**Step 3: compute φ(n).**")
    st.code(f"φ(n) = (p-1)(q-1) = ({p}-1)({q}-1) = {p - 1} × {q - 1} = {phi}", language=None)

    st.markdown("**Step 4: choose e with gcd(e, φ(n)) = 1.**")
    st.code(f"e = {e}\ngcd({e}, {phi}) = 1 → {'valid' if valid_e else 'INVALID'} choice", language=None)

    st.markdown("**Step 5: find d such that e × d ≡ 1 (mod φ(n)).**")
    st.code(f"d = {d}   (check: {e} × {d} = {e * d}, and {e * d} mod {phi} = {(e * d) % phi})", language=None)

    st.markdown("**Steps 6-7: the key pair.**")
    col1, col2 = st.columns(2)
    col1.success(f"🔓 Public key: (e={e}, n={n})")
    col2.error(f"🔒 Private key: (d={d}, n={n})")

    st.markdown(f"**Steps 8-9: encrypt a message.** Plaintext m = {m}")
    st.code(f"c = m^e mod n = {m}^{e} mod {n} = {c}", language=None)

    st.markdown("**Step 10: decrypt with the private key.**")
    st.code(f"m = c^d mod n = {c}^{d} mod {n} = {recovered}", language=None)
    if recovered == m:
        st.success(f"✅ Decryption recovers the original plaintext: {recovered}")
    else:
        st.error("Something doesn't match - this shouldn't happen mathematically.")

    guidance_panel.render_next_step("Now generate and use your own RSA key pair, on different numbers, before checking each step.")


# --- Section 8: RSA Practice (predict-first, gated) -------------------------


_RSA_PRACTICE_P, _RSA_PRACTICE_Q, _RSA_PRACTICE_E, _RSA_PRACTICE_M = 5, 11, 3, 7


def _render_rsa_practice(instance_id: str) -> None:
    st.markdown("#### ✍️ Try It Yourself: A Full RSA Cycle")
    key = f"kx_{instance_id}_rsa_practice"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Work through key generation, encryption, and decryption yourself on a fresh pair of primes, submitting each answer before it's checked.",
            why="Watching the worked example once isn't the same as producing every step yourself.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    p, q, e, m = _RSA_PRACTICE_P, _RSA_PRACTICE_Q, _RSA_PRACTICE_E, _RSA_PRACTICE_M
    n = rsa_modulus(p, q)
    phi = rsa_totient(p, q)
    d = rsa_private_exponent(e, phi)
    c = rsa_encrypt(m, e, n)

    predict_key = f"{key}_predict"
    submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[("p", str(p)), ("q", str(q)), ("e", str(e)), ("Plaintext m", str(m))],
        ask="Compute n, φ(n), and d. Then encrypt m with the public key, and decrypt your own ciphertext back with the private key to confirm you recover m.",
        fields=[
            {"label": "n = p × q", "field_key": "n", "correct": n},
            {"label": "φ(n) = (p-1)(q-1)", "field_key": "phi", "correct": phi},
            {"label": "d (e × d ≡ 1 mod φ(n))", "field_key": "d", "correct": d},
            {"label": "Ciphertext c = m^e mod n", "field_key": "c", "correct": c},
            {"label": "Decrypted plaintext (should equal m)", "field_key": "m_back", "correct": m},
        ],
        hints=[
            "n and φ(n) use the exact same two formulas as the worked example - just with this p and q.",
            f"For d, you need e × d ≡ 1 (mod φ(n)); try multiplying {e} by small values of d until the result mod φ(n) is 1.",
            "Encrypt with (e, n): c = m^e mod n. Decrypt with (d, n): m = c^d mod n - using the c you just computed.",
        ],
        formula="n = p×q   φ(n) = (p-1)(q-1)   e×d ≡ 1 (mod φ(n))   c = m^e mod n   m = c^d mod n",
        derivation=[
            f"n = {p} × {q} = {n}",
            f"φ(n) = ({p}-1)({q}-1) = {phi}",
            f"d = {d}  (check: {e} × {d} mod {phi} = {(e * d) % phi})",
            f"c = {m}^{e} mod {n} = {c}",
            f"m = {c}^{d} mod {n} = {rsa_decrypt(c, d, n)}",
        ],
        result_line=f"n={n}, φ(n)={phi}, d={d}, c={c}, decrypted={rsa_decrypt(c, d, n)}",
        interpretation="Decryption recovering the exact plaintext you started with is the actual proof that this key pair works - not just that the arithmetic 'looks right'.",
    )

    if submitted:
        guidance_panel.render_next_step("Before moving on, be clear about exactly what these toy numbers do and don't prove.")


# --- Section 9: RSA Safety / Clarity Note -----------------------------------


def _render_rsa_safety(instance_id: str) -> None:
    st.markdown("#### ⚠️ These Are Toy Numbers")
    guidance_panel.render_task_intro(
        "Read this before drawing any conclusion about RSA's real-world security from the numbers you just used.",
        why="Confusing 'I can compute this by hand' with 'this would be secure' is a genuine, common misconception.",
    )
    _mark_interacted(instance_id)

    st.error(
        "**The primes used above (single digits) provide zero real security.** Anyone could factor "
        "n = 33 or n = 55 by hand in seconds, which completely breaks RSA - factoring n back into p "
        "and q is exactly what an attacker needs to reconstruct the private key from the public key alone."
    )
    st.info(
        "**Real RSA uses primes hundreds of digits long** (n is typically 2048 or more bits), making "
        "factoring n computationally infeasible with current classical computers. The *mechanism* you "
        "just performed - n, φ(n), e, d, encrypt, decrypt - is exactly the same mechanism real RSA "
        "uses. Only the size of the numbers changes."
    )
    st.caption("The point of this Workshop's RSA section is understanding the mathematics and mechanism - never to suggest these specific numbers could protect anything.")

    guidance_panel.render_next_step("With both major key-exchange approaches covered, move on to how a client actually verifies who it's really talking to.")


_SECTION_RENDERERS = {
    "key_distribution_problem": _render_key_distribution_problem,
    "dh_concept": _render_dh_concept,
    "dh_calculator": _render_dh_calculator,
    "dh_practice": _render_dh_practice,
    "dh_and_tls": _render_dh_and_tls,
    "rsa_concept": _render_rsa_concept,
    "rsa_worked_example": _render_rsa_worked_example,
    "rsa_practice": _render_rsa_practice,
    "rsa_safety": _render_rsa_safety,
}