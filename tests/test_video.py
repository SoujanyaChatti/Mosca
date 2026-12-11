"""The demo video shows only numbers from the store, and says only numbers the store backs.

video/data.js is exported from store/mosca.rl (like the explorer) and must be current;
the spoken narration (video/narration.json) is checked figure by figure against it.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "video"))

import build_data  # noqa: E402


def _committed() -> dict:
    return json.loads((ROOT / "video" / "data.js").read_text().split("window.MOSCA = ", 1)[1].rstrip().rstrip(";"))


def test_video_data_is_current(tmp_path):
    fresh = build_data.main(tmp_path / "data.js")
    assert json.loads(json.dumps(fresh, sort_keys=True)) == _committed(), "run: .venv/bin/python video/build_data.py"


def test_narration_matches_the_graph():
    d = _committed()
    text = {s["id"]: s["text"] for s in json.loads((ROOT / "video" / "narration.json").read_text())["scenes"]}
    pii = next(a for a in d["assets"] if a["asset"] == "customer-pii")
    session = next(a for a in d["assets"] if a["asset"] == "session-ids")
    assert f"{d['n_fallback']} of {len(d['connections'])} connections silently fall back" in text["harvest"]
    assert f"{d['counts']['Service']} services and {d['counts']['Connection']} connections" in text["site_hero"]
    assert f"{d['n_fallback']} of {len(d['connections'])} connections" in text["site_handshake"]
    assert f"{d['handshakes']['agreement'].replace('/', ' of ')} real OpenSSL" in text["site_handshake"]
    assert d["hero"]["client"] == "checkout" and d["hero"]["server"] == "kafka" and d["hero"]["negotiated"] == "X25519"
    assert "Java 25" in text["site_handshake"] and d["hero"]["server_lib"] == "Java JSSE 25"
    assert pii["hop"].endswith("->kafka") and "weakest hop runs to Kafka" in text["site_handshake"]
    assert pii["exposure"] == 5.0 and not session["at_risk"]
    assert d["q3"]["degree_removed"] == 0.0 and "removes zero" in text["site_fix"]
    assert f"removes {d['q3']['best']['removed']:g} years" in text["site_fix"]
    e = d["experiment"]
    assert f"Over {e['seeds']} seeded runs" in text["agents"] and f"file {e['A']['false_done']:g} false dones" in text["agents"]
    assert e["A"]["broken_peak"] > 0 and e["C"]["false_done"] == 0 and e["C"]["broken_peak"] == 0
    assert e["C"]["steps"] > e["A"]["steps"] and "Slower" in text["agents"]
    assert d["preflight"]["hold"]["verdict"] == "HOLD" and "HOLD" in text["agents"]
    assert d["waves_finish"] < d["nist"]["deprecated_after"] and f"NIST's {d['nist']['deprecated_after']}" in text["close"]
