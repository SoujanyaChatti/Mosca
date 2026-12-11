"""The explorer page is a faithful, deterministic snapshot of the store."""
import hashlib
import json
import re

from conftest import ROOT, STORE
from mosca import explorer
from mosca.graph.broker import Broker


def _snap(path):
    with Broker.open(path, read_only=True) as b:
        return explorer.snapshot(b, path)


def test_snapshot_matches_store_and_leaves_it_untouched(store_copy):
    before = hashlib.sha256(store_copy.read_bytes()).hexdigest()
    s = _snap(store_copy)
    assert hashlib.sha256(store_copy.read_bytes()).hexdigest() == before
    assert len(s["services"]) == 18 and len(s["connections"]) == 24
    assert len(s["fallback"]) == sum(1 for c in s["connections"] if c["fallback"] and c["state"] == "classical")
    q1 = s["by_z"]["2033"]["q1"]["rows"]
    assert q1[0]["asset"] == "customer-pii" and q1[0]["exposure"] == 5.0
    top = s["by_z"]["2033"]["q3"]["counterfactual"][0]
    assert top["coupled"] and top["removed"] == 3.25
    # every connection's blockers/flows are real (null OPTIONAL MATCH rows dropped)
    assert all(b["task"] for c in s["connections"] for b in c["blockers"])
    assert all(f["asset"] for c in s["connections"] for f in c["flows"])


def test_render_is_deterministic_and_safe(store_copy, tmp_path):
    a, b = explorer.render(_snap(store_copy)), explorer.render(_snap(store_copy))
    assert a == b
    assert explorer.PLACEHOLDER not in a
    data = re.search(r"const D = (\{.*?\});\n", a, re.S).group(1)
    assert "</" not in data                       # cannot close the <script> early
    json.loads(data.replace("<\\/", "</"))


def test_committed_page_is_current():
    """explorer/index.html was regenerated after the last store/template change (run `make explorer`)."""
    committed = (ROOT / "explorer" / "index.html").read_text()
    assert committed == explorer.render(_snap(STORE)), "explorer/index.html is stale: run `make explorer`"
