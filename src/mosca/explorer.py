"""Explorer snapshot: export the graph and every Q1–Q4 answer into one self-contained HTML page.

Everything in the page comes from the committed store through the broker and the same
functions the CLI and MCP server use (Q3 what-ifs are applied and rolled back). The browser
holds a snapshot, not a live database: no network, no server, no keys. Regenerate with
`make explorer`. Output is deterministic (no timestamps), so the committed page only
changes when the graph or the code does.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from mosca import tools
from mosca.analysis import counterfactual, exposure
from mosca.graph.broker import Broker, _plain
from mosca.ingest import capability, data_assets
from mosca.ingest.services import ROOT

TEMPLATE = ROOT / "explorer" / "template.html"
OUT = ROOT / "explorer" / "index.html"
PLACEHOLDER = "/*__MOSCA_SNAPSHOT__*/null"


def _drop_nulls(items: list[dict], key: str) -> list[dict]:
    return sorted((x for x in items if x.get(key)), key=lambda x: json.dumps(x, sort_keys=True))


def _rel(p: Path) -> str:
    try:
        return Path(p).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(p).name


def snapshot(b: Broker, store: Path) -> dict:
    A = data_assets.load()
    services = b.query("explorer_services")
    conns = b.query("explorer_connections")
    for c in conns:
        c["blockers"] = _drop_nulls(c["blockers"], "task")
        c["flows"] = _drop_nulls(c["flows"], "asset")
    tasks = b.query("tasks")
    for t in tasks:
        t["critical_path"] = b.query("critical_path", {"id": t["id"]})[0]
    assets = {a["name"]: {"name": a["name"], "description": a["description"], "x": a["x_years"],
                          "rationale": a["rationale"]} for a in A["data_assets"]}

    by_z = {}
    for z_year in A["z_presets"]:
        q1 = tools.exposure_report(b, z_year, top=99)
        sens = exposure.sensitivity(b, z_year)
        q3 = counterfactual.rank(b, z_year)
        for cand in q3["counterfactual"]:
            w = counterfactual.whatif(b, cand["tasks"], z_year)        # rolled back
            cand["after"] = {a["asset"]: a["exposure"] for a in w["after"]}
        by_z[str(z_year)] = {"q1": q1, "top3_stable": sens["top3_stable"], "q3": q3}

    shipped = b.query("shipped_counts")[0]
    nist = capability.load_matrix()["nist"]["ir8547"]
    snap = _plain({
        "meta": {"store": _rel(store),
                 "base_year": A["base_year"], "z_presets": A["z_presets"], "z_default": A["z_default"],
                 "counts": {r["label"]: r["n"] for r in b.query("store_summary")},
                 "shipped": shipped, "nist": nist},
        "services": services, "connections": conns, "tasks": tasks, "assets": assets,
        "fallback": b.query("fallback"), "evidence": b.query("explorer_evidence"), "by_z": by_z, "waves": tools.migration_waves(b),
    })
    # Content fingerprint, not a file hash: `make rebuild` gives identical query results but not
    # identical .rl bytes, so the page is pinned to what the graph says.
    snap["meta"]["graph_fingerprint"] = hashlib.sha256(
        json.dumps(snap, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:16]
    return snap


def render(snap: dict, template: Path = TEMPLATE) -> str:
    html = template.read_text()
    if html.count(PLACEHOLDER) != 1:
        raise ValueError(f"{template} must contain {PLACEHOLDER!r} exactly once")
    data = json.dumps(snap, sort_keys=True, separators=(",", ":")).replace("</", "<\\/")
    return html.replace(PLACEHOLDER, data)


def build(store: Path, out: Path = OUT) -> dict:
    with Broker.open(store, read_only=True) as b:
        snap = snapshot(b, store)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(snap))
    return snap
