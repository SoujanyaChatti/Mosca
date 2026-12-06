"""Broker, atomic claims, read-only guard, Q1–Q3 on the real store copy."""
import pytest
import relate

from mosca import tools
from mosca.analysis import counterfactual, exposure
from mosca.graph import ops
from mosca.graph.broker import Broker


def _snapshot(b):
    return b.cypher_read("MATCH (t:Task) RETURN t.id AS id, t.status AS s, t.owner AS o, t.applied AS a ORDER BY id")["rows"]


def test_broker_owns_the_only_connection(store_copy):
    b = Broker.open(store_copy)
    try:
        assert Broker.open(store_copy) is b                       # same process -> same broker
        with pytest.raises(relate.OperationalError):              # Relate itself refuses a 2nd opener
            relate.connect(str(store_copy))
    finally:
        b.close()


def test_cypher_read_rejects_writes_and_leaves_store_unchanged(broker):
    before = _snapshot(broker)
    for q in ["MATCH (t:Task) SET t.status = 'done'", "MATCH (n) DETACH DELETE n", "CREATE (:X)",
              "MERGE (a:Agent {id:'x'})"]:
        r = broker.cypher_read(q)
        assert r["refused"]
    assert _snapshot(broker) == before


def test_atomic_claim_all_or_none(broker):
    broker.write(lambda tx: ops.claim(tx, ["cfg:astronomy-db"], "other"))
    before = _snapshot(broker)
    r = broker.write(lambda tx: ops.claim(tx, ["upg:ad", "cfg:astronomy-db"], "me"))
    assert r["refused"] and r["tasks"] == ["cfg:astronomy-db"]
    assert _snapshot(broker) == before                            # upg:ad was NOT claimed either


def test_coupled_tasks_must_be_claimed_together(broker):
    r = broker.write(lambda tx: ops.claim(tx, ["upg:kafka"], "me"))
    assert r["refused"] and r["missing_partners"] == ["upg:fraud-detection"]
    r = broker.write(lambda tx: ops.claim(tx, ["upg:kafka", "upg:fraud-detection"], "me"))
    assert r["ok"]


def test_complete_is_gated_on_pq_negotiation(broker):
    r = broker.write(lambda tx: ops.complete(tx, ["upg:recommendation"], "me"))
    assert r["refused"] and "prerequisites" in r["reason"]
    broker.write(lambda tx: ops.complete(tx, ["tool:recommendation"], "me"))   # no connections to check
    r = broker.write(lambda tx: ops.complete(tx, ["upg:recommendation"], "me"))
    assert r["ok"]                                                 # JDK 27 on recommendation: both its hops PQ
    r = broker.write(lambda tx: ops.complete(tx, ["cfg:frontend-proxy"], "me"))
    assert r["refused"] and "load-generator" in " ".join(r["not_pq"])  # coupled peer still classical
    st = {x["id"]: x for x in _snapshot(broker)}
    assert st["cfg:frontend-proxy"]["s"] == "todo" and not st["cfg:frontend-proxy"]["a"]  # rolled back


def test_session_ids_not_at_risk_and_pii_first(broker):
    rows = exposure.report(broker, 2033)["rows"]
    by = {r["asset"]: r for r in rows}
    assert rows[0]["asset"] == "customer-pii"
    assert by["session-ids"]["exposure"] < 0 and not exposure.at_risk(by["session-ids"])
    assert by["customer-pii"]["y"] == 2.0 and by["customer-pii"]["chain"] == ["upg:kafka", "vendor:kafka-image-jdk27"]


def test_fallback_detected_on_capable_endpoints(broker):
    rows = {r["connection"]: r for r in broker.query("fallback")}
    assert "checkout->kafka" in rows and rows["checkout->kafka"]["client_pq"] and not rows["checkout->kafka"]["server_pq"]
    assert "fraud-detection->kafka" not in rows                   # neither side can do PQ: classical, not fallback
    assert rows["product-catalog->astronomy-db"]["reason"].startswith("server library supports PQ")


def test_whatif_rolls_back(broker):
    before = _snapshot(broker)
    w = counterfactual.whatif(broker, ["upg:kafka"], 2033)
    assert w["removed"] == pytest.approx(1.0)
    assert _snapshot(broker) == before
    assert broker.cypher_read("MATCH (c:Connection {id:'checkout->kafka'}) RETURN c.state AS s")["rows"][0]["s"] == "classical"


def test_counterfactual_differs_from_degree(broker):
    r = counterfactual.rank(broker, 2033)
    assert r["top_counterfactual_single"] == "upg:kafka"
    assert r["top_degree"] == "cfg:frontend-proxy" and r["differ"] and r["degree_choice_removed"] == 0.0


def test_preflight_strict_holds_with_path(broker):
    r = tools.preflight(broker, "checkout", "pq_strict")
    assert r["verdict"] == "HOLD" and "checkout->kafka" in r["reason"]
    assert tools.preflight(broker, "frontend-proxy", "enable_hybrid")["verdict"] == "GO"
    assert tools.preflight(broker, "kafka", "enable_hybrid")["verdict"] == "HOLD"
    assert tools.preflight(broker, "load-generator", "upgrade:upg:load-generator")["verdict"] == "COORDINATE"
