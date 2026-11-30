"""The shared engine for "How Do We Trust a Network We Don't Control?"

Pure logic for Diffie-Hellman key exchange (real modular exponentiation),
certificate chain validation, TLS version/cipher negotiation, and VPN
tunnel overhead - genuinely computed, not narrated, and verified against
every worked example in the task spec. Deliberately does NOT reimplement
hashing, single-certificate validation, symmetric/asymmetric concepts, or
the TLS handshake state machine, all already covered by
components.computer_networks.security_crypto and components.computer_networks.tls_visualizer.
"""

from __future__ import annotations

import math
from typing import Any

from components.computer_networks.security_crypto import evaluate_certificate


# --- Diffie-Hellman key exchange (real modular exponentiation) -----------


def diffie_hellman_public_value(base_g: int, private_key: int, prime_p: int) -> int:
    """A party's public value: g^private mod p - genuine modular
    exponentiation, not a canned result."""
    return pow(base_g, private_key, prime_p)


def diffie_hellman_shared_secret(other_public_value: int, own_private_key: int, prime_p: int) -> int:
    """The shared secret one party computes: (other's public value)^(own
    private key) mod p. Calling this from both sides with swapped roles
    and confirming the result matches is the actual proof this Workshop
    wants students to see, not merely assert."""
    return pow(other_public_value, own_private_key, prime_p)


# --- RSA (real modular arithmetic, tiny educational numbers only) --------
# These numbers are chosen purely for hand-computability, not security -
# see the RSA safety note in key_exchange_explorer.py's rendering.


def rsa_modulus(p: int, q: int) -> int:
    """n = p * q."""
    return p * q


def rsa_totient(p: int, q: int) -> int:
    """phi(n) = (p-1)(q-1), for RSA's standard two-distinct-prime case."""
    return (p - 1) * (q - 1)


def rsa_is_valid_public_exponent(e: int, phi_n: int) -> bool:
    """A valid public exponent e must satisfy 1 < e < phi(n) and be coprime
    with phi(n) - gcd(e, phi(n)) == 1 - so a modular inverse (d) exists."""
    return 1 < e < phi_n and math.gcd(e, phi_n) == 1


def rsa_private_exponent(e: int, phi_n: int) -> int:
    """d such that e*d ≡ 1 (mod phi(n)) - the modular inverse of e, via the
    extended Euclidean algorithm (Python's built-in pow(e, -1, phi_n))."""
    return pow(e, -1, phi_n)


def rsa_encrypt(message: int, e: int, n: int) -> int:
    """c = m^e mod n - genuine modular exponentiation, not a canned result."""
    return pow(message, e, n)


def rsa_decrypt(ciphertext: int, d: int, n: int) -> int:
    """m = c^d mod n."""
    return pow(ciphertext, d, n)


# --- Certificate chain validation (extends security_crypto.evaluate_certificate) ---


def validate_certificate_chain(chain: list[dict[str, Any]], expected_hostname: str, current_year: int, trusted_roots: set[str]) -> dict[str, Any]:
    """Validate a full certificate chain (leaf -> intermediate(s) -> root):
    the leaf is checked against the expected hostname via the exact same
    components.computer_networks.security_crypto.evaluate_certificate used for a single
    certificate elsewhere in this course, then each link's issuer must
    match the next certificate's subject, terminating at a trusted root.
    """
    if not chain:
        return {"trusted": False, "issues": ["Empty certificate chain."]}

    leaf_result = evaluate_certificate(chain[0], expected_hostname, current_year, trusted_roots | {c["subject"] for c in chain[1:]})
    issues = list(leaf_result["issues"])

    for i in range(len(chain) - 1):
        current_cert, next_cert = chain[i], chain[i + 1]
        if current_cert["issuer"] != next_cert["subject"]:
            issues.append(f"Chain broken: '{current_cert['subject']}' was issued by '{current_cert['issuer']}', which doesn't match the next certificate's subject '{next_cert['subject']}'.")

    root = chain[-1]
    if root["issuer"] not in trusted_roots and root["subject"] not in trusted_roots:
        issues.append(f"Root certificate '{root['subject']}' is not in the trusted root store.")

    return {"trusted": len(issues) == 0, "issues": issues, "chain_length": len(chain)}


def revocation_status(serial_number: str, revoked_serials: set[str]) -> dict[str, Any]:
    """Whether a certificate (by serial number) has been revoked -
    genuinely checked against a revocation set, modeling the real
    question a CRL or OCSP check answers."""
    revoked = serial_number in revoked_serials
    return {"revoked": revoked, "status": "REVOKED" if revoked else "VALID"}


# --- TLS version / cipher negotiation -------------------------------------


def negotiate_tls_version(client_supported: list[str], server_supported: list[str]) -> dict[str, Any]:
    """The actual negotiated version: the highest version both client and
    server support, following real TLS negotiation's "prefer the highest
    mutually-supported version" rule - genuinely computed from both
    parties' supported lists, not assumed."""
    version_order = ["SSLv3", "TLS 1.0", "TLS 1.1", "TLS 1.2", "TLS 1.3"]
    common = [v for v in version_order if v in client_supported and v in server_supported]
    if not common:
        return {"negotiated": None, "reason": "No mutually supported version - the handshake fails."}
    return {"negotiated": common[-1], "common_versions": common}


def is_downgrade_possible(client_supported: list[str], attacker_removes: list[str], server_supported: list[str]) -> dict[str, Any]:
    """Simulate an on-path attacker stripping specific versions from what
    the client offers, then negotiate again - showing whether the
    resulting (possibly weaker) version genuinely differs from the
    honest negotiation."""
    honest = negotiate_tls_version(client_supported, server_supported)
    stripped_client_list = [v for v in client_supported if v not in attacker_removes]
    attacked = negotiate_tls_version(stripped_client_list, server_supported)
    return {"honest_version": honest["negotiated"], "attacked_version": attacked["negotiated"], "downgrade_occurred": honest["negotiated"] != attacked["negotiated"]}


# --- VPN tunnel overhead ---------------------------------------------------


def vpn_tunnel_overhead_bytes(original_packet_bytes: int, tunnel_header_bytes: int) -> dict[str, Any]:
    """The real effect of tunnel encapsulation: additional header bytes
    added to every packet, and the resulting percentage overhead -
    genuinely computed, illustrating why tunnel MTU/fragmentation is a
    real practical concern, not just a theoretical one."""
    total = original_packet_bytes + tunnel_header_bytes
    overhead_fraction = tunnel_header_bytes / original_packet_bytes
    return {"total_bytes": total, "overhead_bytes": tunnel_header_bytes, "overhead_percent": overhead_fraction * 100}


# --- Diagnosis -------------------------------------------------------------


def diagnose_security_protocol_incident(handshake_failed: bool, cert_chain_broken: bool, cert_expired: bool,
                                         version_mismatch: bool, cert_revoked: bool) -> dict[str, Any]:
    """A real, ordered diagnostic pass across the security-protocol fault
    space this Workshop's final challenge draws from - genuinely
    computed, not narrated per-scenario."""
    if cert_revoked:
        return {"cause": "cert_revoked", "reason": "The certificate has been revoked - it should never be trusted again, regardless of its stated expiry date or an otherwise-valid chain."}
    if cert_chain_broken:
        return {"cause": "cert_chain_broken", "reason": "The certificate chain doesn't actually link to a trusted root - an issuer/subject mismatch somewhere in the chain breaks the entire trust path."}
    if cert_expired:
        return {"cause": "cert_expired", "reason": "The certificate has expired - a validity-period failure, independent of whether the chain itself is otherwise correctly structured."}
    if version_mismatch:
        return {"cause": "version_mismatch", "reason": "Client and server share no mutually supported TLS version - the handshake cannot proceed at all."}
    if handshake_failed:
        return {"cause": "handshake_failed", "reason": "The TLS handshake itself failed for a reason other than certificate or version issues - worth checking cipher suite support and basic connectivity."}
    return {"cause": None, "reason": "No security-protocol fault detected - certificate chain, validity period, revocation status, and version negotiation all appear healthy."}