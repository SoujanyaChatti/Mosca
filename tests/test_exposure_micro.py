"""Exposure on a hand-built micro-graph with a known answer (the product queries, a tiny graph)."""
from mosca.graph import ops
from mosca.graph.broker import Broker

SETUP = [
    "CREATE (:Group {name:'X25519', pq:false}), (:Group {name:'X25519MLKEM768', pq:true})",
    "CREATE (:TlsLib {id:'old'}), (:TlsLib {id:'new'})",
    "MATCH (l:TlsLib {id:'old'}), (g:Group {name:'X25519'}) CREATE (l)-[:SUPPORTS {rank:0, default:true}]->(g)",
    "MATCH (l:TlsLib {id:'new'}), (g:Group {name:'X25519MLKEM768'}) CREATE (l)-[:SUPPORTS {rank:0, default:true}]->(g)",
    "MATCH (l:TlsLib {id:'new'}), (g:Group {name:'X25519'}) CREATE (l)-[:SUPPORTS {rank:1, default:true}]->(g)",
    "MATCH (o:TlsLib {id:'old'}), (n:TlsLib {id:'new'}) CREATE (:Runtime {id:'r-old'})-[:USES_TLS]->(o), (:Runtime {id:'r-new'})-[:USES_TLS]->(n)",
    "MATCH (o:Runtime {id:'r-old'}), (n:Runtime {id:'r-new'}) CREATE (:Service {name:'a', tls_policy:'default'})-[:RUNS]->(n), (:Service {name:'b', tls_policy:'default'})-[:RUNS]->(o), (:Service {name:'c', tls_policy:'default'})-[:RUNS]->(n)",
    "MATCH (a:Service {name:'a'}), (b:Service {name:'b'}), (c:Service {name:'c'}) "
    "CREATE (a)<-[:CLIENT]-(:Connection {id:'a->b', tls:'1.3', encrypted:true})-[:SERVER]->(b), "
    "(a)<-[:CLIENT]-(:Connection {id:'a->c', tls:'1.3', encrypted:true})-[:SERVER]->(c)",
    "MATCH (b:Service {name:'b'}) CREATE (t1:Task {id:'upg:b', effort_years:1.0, status:'todo', applied:false, terminal:true, upgrade_to:'r-new'})-[:TARGETS]->(b), "
    "(t1)-[:REQUIRES]->(:Task {id:'tool:b', effort_years:2.0, status:'todo', applied:false, terminal:false})",
    "MATCH (c1:Connection {id:'a->b'}), (c2:Connection {id:'a->c'}) "
    "CREATE (:DataAsset {name:'secret', x_years:5.0})-[:FLOWS_OVER {hop:1, prov:'measured'}]->(c1), "
    "(:DataAsset {name:'public', x_years:0.0})-[:FLOWS_OVER {hop:1, prov:'measured'}]->(c2)",
]


def test_micro_graph_exposure(tmp_path):
    b = Broker.open(tmp_path / "micro.rl")
    try:
        for s in SETUP:
            b.write(lambda tx, s=s: tx.run(s))
        b.write(lambda tx: ops.recompute_negotiation(tx))
        b.write(ops.derive_blocked)
        rows = {r["asset"]: r for r in b.read(lambda tx: ops.exposure(tx, 4.0))}
        # a->b is classical (b has no PQ): y = 1 + 2 = 3; exposure = 5 + 3 - 4 = 4
        assert rows["secret"]["y"] == 3.0 and rows["secret"]["exposure"] == 4.0
        assert rows["secret"]["chain"] == ["upg:b", "tool:b"] and rows["secret"]["hop"] == "a->b"
        # a->c negotiates X25519MLKEM768: nothing unsafe -> no exposure
        assert rows["public"]["exposure"] is None
        # scaled efforts
        assert b.read(lambda tx: ops.exposure(tx, 4.0, scale=0.5))[0]["y"] == 1.5
        # finishing the prerequisite shortens y; finishing both clears the asset
        b.write(lambda tx: ops.mark_done(tx, ["tool:b"]))
        assert {r["asset"]: r for r in b.read(lambda tx: ops.exposure(tx, 4.0))}["secret"]["y"] == 1.0
        b.write(lambda tx: (ops.apply_task(tx, "upg:b"), ops.mark_done(tx, ["upg:b"])))
        assert {r["asset"]: r for r in b.read(lambda tx: ops.exposure(tx, 4.0))}["secret"]["exposure"] is None
    finally:
        b.close()
