"""Negotiation truth table (docs/CRYPTO_MODEL.md)."""
from mosca.model.negotiate import Stack, groups_for, missing_side, negotiate

PQ_DEFAULT = Stack(("X25519MLKEM768", "X25519", "secp256r1"), ("X25519MLKEM768", "X25519", "secp256r1"))
PQ_CAPABLE_NOT_DEFAULT = Stack(("X25519MLKEM768", "X25519", "secp256r1"), ("X25519", "secp256r1"))
CLASSICAL_ONLY = Stack(("X25519", "secp256r1", "secp384r1"), ("X25519", "secp256r1", "secp384r1"))


def test_both_pq_default_negotiates_pq():
    o = negotiate(PQ_DEFAULT, PQ_DEFAULT)
    assert o.state == "pq" and o.group == "X25519MLKEM768" and o.pq_safe and not o.fallback


def test_one_side_pq_is_silent_fallback():
    o = negotiate(PQ_DEFAULT, CLASSICAL_ONLY)
    assert o.state == "classical" and o.group == "X25519" and o.fallback
    assert "server library has no PQ group" in o.reason
    assert missing_side(o, PQ_DEFAULT, CLASSICAL_ONLY) == ["server"]


def test_capable_but_not_default_is_fallback_with_config_reason():
    o = negotiate(PQ_DEFAULT, PQ_CAPABLE_NOT_DEFAULT)
    assert o.state == "classical" and o.fallback
    assert "supports PQ but its active group list omits it" in o.reason


def test_neither_side_pq_is_classical_not_fallback():
    o = negotiate(CLASSICAL_ONLY, CLASSICAL_ONLY)
    assert o.state == "classical" and not o.fallback
    assert missing_side(o, CLASSICAL_ONLY, CLASSICAL_ONLY) == ["client", "server"]


def test_strict_vs_classical_only_is_broken():
    o = negotiate(PQ_DEFAULT, CLASSICAL_ONLY, client_policy="pq_strict")
    assert o.state == "broken" and o.group is None
    o = negotiate(CLASSICAL_ONLY, PQ_DEFAULT, server_policy="pq_strict")
    assert o.state == "broken"


def test_strict_vs_capable_peer_works():
    o = negotiate(PQ_CAPABLE_NOT_DEFAULT, PQ_DEFAULT, client_policy="default", server_policy="pq_strict")
    assert o.state == "broken"  # client's active list has no PQ even though the lib could
    o = negotiate(PQ_CAPABLE_NOT_DEFAULT, PQ_DEFAULT, client_policy="hybrid", server_policy="pq_strict")
    assert o.state == "pq"


def test_hybrid_policy_prepends_pq():
    assert groups_for(PQ_CAPABLE_NOT_DEFAULT, "hybrid")[0] == "X25519MLKEM768"
    assert groups_for(CLASSICAL_ONLY, "hybrid") == list(CLASSICAL_ONLY.default)
    assert groups_for(CLASSICAL_ONLY, "pq_strict") == []


def test_tls12_never_pq_safe():
    o = negotiate(PQ_DEFAULT, PQ_DEFAULT, tls="1.2")
    assert o.state == "classical" and not o.pq_safe


def test_plaintext_reported_separately():
    o = negotiate(PQ_DEFAULT, PQ_DEFAULT, encrypted=False)
    assert o.state == "plaintext" and o.group is None


def test_override_replaces_default_list():
    pg = Stack(PQ_DEFAULT.supported, PQ_DEFAULT.default, override=("X25519", "secp256r1"))
    o = negotiate(PQ_DEFAULT, pg)
    assert o.state == "classical" and o.fallback
    assert negotiate(PQ_DEFAULT, pg, server_policy="hybrid").state == "pq"


def test_client_preference_order_wins():
    client = Stack(("X25519", "X25519MLKEM768"), ("X25519", "X25519MLKEM768"))
    o = negotiate(client, PQ_DEFAULT)
    assert o.group == "X25519"  # first in client's order that the server accepts
