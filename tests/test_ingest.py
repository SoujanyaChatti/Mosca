"""Real-data ingest: services, connections (with citations), stacks, CBOM importer golden test."""
from pathlib import Path

from mosca.ingest import capability, cbom, services

FIX = Path(__file__).parent / "fixtures"


def test_services_and_connections_are_measured_and_cited():
    svcs = services.services()
    edges = services.edges()
    assert len(svcs) == 18
    assert len(edges) == 24
    names = {s.name for s in svcs}
    assert {"checkout", "kafka", "frontend-proxy", "astronomy-db"} <= names
    for e in edges:
        assert e.source.startswith("data/raw/otel-demo/") and e.source.rsplit(":", 1)[1].isdigit()
        assert not e.tls_as_shipped  # measured finding: every internal hop is plaintext as shipped


def test_proxy_splits_a_call_into_two_hops():
    ids = {f"{e.client}->{e.server}" for e in services.edges()}
    assert "load-generator->frontend-proxy" in ids and "frontend-proxy->frontend" in ids
    assert "load-generator->frontend" not in ids


def test_capability_resolution_known_stacks():
    M = capability.load_matrix()
    st = {s.name: capability.resolve(s, M) for s in services.services()}
    assert st["checkout"].runtime.lib == "go-crypto-tls-1.27"
    assert st["load-generator"].runtime.lib == "openssl-3.0"           # bookworm
    assert st["kafka"].runtime.lib == "jsse-25"                          # apache/kafka 4.4.0 ships Temurin 25
    assert st["astronomy-db"].override == ["X25519", "secp256r1"]       # PostgreSQL ssl_groups default
    assert [p.id for p in st["kafka"].plan] == ["vendor:kafka-image-jdk27", "upg:kafka"]
    assert [p.id for p in st["fraud-detection"].plan] == ["tool:fraud-detection", "upg:fraud-detection"]
    assert st["checkout"].plan == []


def test_every_capability_row_is_cited_and_verified_or_flagged():
    M = capability.load_matrix()
    for row in M["libraries"]:
        assert row["source"].startswith("https://")
        assert isinstance(row["verified"], bool)


def test_cbom_importer_golden():
    rows = cbom.parse(cbom.load(FIX / "sample.cdx.json"), "svc", "fixture", ref_year=2026)
    by = {(r["kind"], r["algorithm"]): r for r in rows}
    cert = by[("certificate", "RSA-2048")]
    assert cert["count"] == 2 and cert["location"] == "/etc/ssl/certs/"
    assert cert["not_after_max"] == 2038 and cert["valid_after_2035"] == 1 and cert["valid_after_2030"] == 1
    assert cert["quantum_vulnerable"] is True
    assert by[("algorithm", "ML-KEM-768")]["quantum_vulnerable"] is False
    assert by[("algorithm", "SHA256")]["quantum_vulnerable"] is False
    assert all("value" not in r for r in rows)
    assert len(rows) == 5


def test_cbom_rejects_old_cyclonedx():
    import pytest
    with pytest.raises(ValueError):
        cbom.parse({"bomFormat": "CycloneDX", "specVersion": "1.4", "components": []}, None, "x")
