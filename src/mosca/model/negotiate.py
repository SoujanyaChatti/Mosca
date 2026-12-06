"""TLS 1.3 key-establishment negotiation model (pure functions, unit-tested).

See docs/CRYPTO_MODEL.md. Confidentiality only: this decides which key-exchange
group a client/server pair ends up with, not authenticity (signatures).

Rules
-----
* An endpoint's *stack* is its TLS library's supported groups plus its default
  group list (preference order). An application may override the default list
  (e.g. PostgreSQL ``ssl_groups``, Envoy ``ecdh_curves``).
* Policy per endpoint:
    - ``default``   -> the (possibly overridden) default list.
    - ``hybrid``    -> PQ groups the library supports, prepended to the default list.
    - ``pq_strict`` -> only PQ groups the library supports.
* Negotiated group = first group in the client's offer order that the server
  accepts. No common group -> handshake failure (``broken``).
* A hop is PQ-safe iff it is encrypted, uses TLS 1.3, and the negotiated group is
  PQ (hybrid counts: it is secure if either component holds). TLS 1.2 is never
  PQ-safe in this model.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# Hybrid and pure ML-KEM groups (IANA TLS Supported Groups names).
PQ_GROUPS: dict[str, dict] = {
    "X25519MLKEM768": {"hybrid": True, "nist_status": "ML-KEM (FIPS 203) hybrid"},
    "SecP256r1MLKEM768": {"hybrid": True, "nist_status": "ML-KEM (FIPS 203) hybrid"},
    "SecP384r1MLKEM1024": {"hybrid": True, "nist_status": "ML-KEM (FIPS 203) hybrid"},
    "MLKEM512": {"hybrid": False, "nist_status": "ML-KEM (FIPS 203)"},
    "MLKEM768": {"hybrid": False, "nist_status": "ML-KEM (FIPS 203)"},
    "MLKEM1024": {"hybrid": False, "nist_status": "ML-KEM (FIPS 203)"},
    # Pre-standard Kyber draft codepoint: PQ but not FIPS 203; still counted PQ for HNDL.
    "X25519Kyber768Draft00": {"hybrid": True, "nist_status": "pre-standard Kyber draft"},
}
CLASSICAL_GROUPS = {"X25519", "X448", "secp256r1", "secp384r1", "secp521r1",
                    "ffdhe2048", "ffdhe3072", "ffdhe4096", "ffdhe6144", "ffdhe8192"}

POLICIES = ("default", "hybrid", "pq_strict")
STATES = ("pq", "classical", "broken", "plaintext")


def is_pq(group: str | None) -> bool:
    return group in PQ_GROUPS


@dataclass(frozen=True)
class Stack:
    """What one endpoint can do. ``default`` is in preference order."""
    supported: tuple[str, ...]
    default: tuple[str, ...]
    override: tuple[str, ...] | None = None  # app-level default list, if any

    @property
    def base(self) -> tuple[str, ...]:
        return tuple(self.override) if self.override else tuple(self.default)

    @property
    def pq_supported(self) -> tuple[str, ...]:
        return tuple(g for g in self.supported if is_pq(g))

    @property
    def can_pq(self) -> bool:
        return bool(self.pq_supported)


def groups_for(stack: Stack, policy: str = "default") -> list[str]:
    """Groups an endpoint offers (as client, in order) / accepts (as server)."""
    if policy not in POLICIES:
        raise ValueError(f"unknown policy {policy!r}")
    if policy == "default":
        return list(stack.base)
    if policy == "pq_strict":
        return list(stack.pq_supported)
    # hybrid: PQ first (library support order), then the existing defaults
    out = list(stack.pq_supported)
    out += [g for g in stack.base if g not in out]
    return out


@dataclass(frozen=True)
class Outcome:
    state: str                  # pq | classical | broken | plaintext
    group: str | None           # negotiated group, None if broken/plaintext
    client_groups: tuple[str, ...] = field(default=())
    server_groups: tuple[str, ...] = field(default=())
    fallback: bool = False      # an endpoint could do PQ, the pair didn't
    reason: str = ""

    @property
    def pq_safe(self) -> bool:
        return self.state == "pq"


def negotiate(client: Stack, server: Stack, client_policy: str = "default",
              server_policy: str = "default", tls: str = "1.3", encrypted: bool = True) -> Outcome:
    """Negotiate the key-exchange group for one hop."""
    if not encrypted:
        return Outcome("plaintext", None, reason="hop is unencrypted (outside PQC scope; fix first)")
    offer = groups_for(client, client_policy)
    accept = groups_for(server, server_policy)
    group = next((g for g in offer if g in accept), None)
    capable = client.can_pq or server.can_pq
    if group is None:
        return Outcome("broken", None, tuple(offer), tuple(accept), False,
                       reason="no common group: handshake failure")
    if tls != "1.3":
        return Outcome("classical", group, tuple(offer), tuple(accept), capable,
                       reason=f"TLS {tls} is never PQ-safe in this model")
    if is_pq(group):
        return Outcome("pq", group, tuple(offer), tuple(accept), False, reason=f"negotiated {group}")
    return Outcome("classical", group, tuple(offer), tuple(accept), capable,
                   reason=_fallback_reason(client, server, offer, accept) if capable else
                   "neither endpoint supports a PQ group")


def _fallback_reason(client: Stack, server: Stack, offer: list[str], accept: list[str]) -> str:
    parts = []
    for side, stack, active in (("client", client, offer), ("server", server, accept)):
        if any(is_pq(g) for g in active):
            continue
        parts.append(f"{side} library supports PQ but its active group list omits it" if stack.can_pq
                     else f"{side} library has no PQ group")
    return "; ".join(parts) or "client and server PQ groups do not overlap"


def missing_side(o: Outcome, client: Stack, server: Stack) -> list[str]:
    """Which endpoint(s) must change for this hop to become PQ: 'client', 'server'."""
    if o.state in ("pq", "plaintext"):
        return []
    sides = []
    if not any(is_pq(g) for g in o.client_groups):
        sides.append("client")
    if not any(is_pq(g) for g in o.server_groups):
        sides.append("server")
    return sides
