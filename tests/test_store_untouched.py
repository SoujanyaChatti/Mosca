"""The committed store must stay byte-identical after every read path (demo, Q1–Q4, whatif, query).

Relate rewrites a .rl file on any writer open, even with nothing committed, so read paths open
the store read-only. Q3 and whatif still apply hypothetical writes inside a rolled-back transaction.
"""
import hashlib

from mosca import report, tools
from mosca.graph.broker import Broker


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_read_paths_leave_store_byte_identical(store_copy):
    before = _sha(store_copy)
    with Broker.open(store_copy, read_only=True) as b:
        text = report.demo(b, None)
        w = tools.whatif(b, ["upg:kafka"], 2033)
        r = tools.cypher_read(b, "MATCH (c:Connection) RETURN count(c) AS n")
    assert "Q1" in text and "Q3" in text
    assert w["exposure_removed"] > 0
    assert r["ok"] and r["rows"][0]["n"] == 24
    assert _sha(store_copy) == before


def test_read_only_broker_refuses_commits(store_copy):
    with Broker.open(store_copy, read_only=True) as b:
        try:
            b.write(lambda tx: tx.run("MATCH (t:Task) SET t.status = 'done'"))
        except RuntimeError as e:
            assert "read-only" in str(e)
        else:
            raise AssertionError("write on a read-only broker must raise")


def test_bad_inputs_return_structured_refusals(store_copy):
    """Agents (MCP) and judges (CLI) get a reason, never a traceback."""
    with Broker.open(store_copy, read_only=True) as b:
        w = tools.whatif(b, ["no-such-task"], 2033)
        q = tools.cypher_read(b, "MATCH (n RETURN n")
    assert w["refused"] and "unknown task" in w["reason"]
    assert q["refused"] and q["reason"] == "query failed" and "syntax" in q["error"]
