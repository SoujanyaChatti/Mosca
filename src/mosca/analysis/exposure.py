"""Q1 — Mosca exposure per data asset (x + y - z), y computed from the graph.

The Cypher lives in queries/exposure.cypher; this module orchestrates presets and sensitivity.
"""
from __future__ import annotations

from mosca.graph import ops
from mosca.graph.broker import Broker
from mosca.ingest import data_assets


def report(b: Broker, z_year: int | None = None, scale: float = 1.0) -> dict:
    A = data_assets.load()
    z_year = z_year or A["z_default"]
    z = data_assets.z_of(z_year, A)
    rows = b.read(lambda tx: ops.exposure(tx, z, scale))
    return {"z_year": z_year, "z": z, "scale": scale, "rows": rows,
            "positive_total": ops.positive_exposure(rows)}


def sensitivity(b: Broker, z_year: int | None = None) -> dict:
    """Rerun with every effort scaled; is the top-3 ranking stable?"""
    A = data_assets.load()
    out = {}
    for f in A["sensitivity_factors"]:
        r = report(b, z_year, f)
        out[f] = [(x["asset"], x["exposure"]) for x in r["rows"]]
    top3 = {f: [a for a, _ in v[:3]] for f, v in out.items()}
    stable = len({tuple(v) for v in top3.values()}) == 1
    return {"by_factor": out, "top3": top3, "top3_stable": stable}


def at_risk(row: dict) -> bool:
    return row["exposure"] is not None and row["exposure"] > 0
