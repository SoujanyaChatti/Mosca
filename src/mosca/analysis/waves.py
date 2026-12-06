"""Q4 — migration waves: layer tasks by REQUIRES depth, keep coupled tasks together,
and check each wave's finish date against NIST IR 8547 dates (separate from z)."""
from __future__ import annotations

from mosca.graph.broker import Broker
from mosca.ingest import capability, data_assets


def plan(b: Broker, start_year: float | None = None) -> dict:
    A = data_assets.load()
    nist = capability.load_matrix()["nist"]["ir8547"]
    rows = b.query("waves")
    depth = {r["task"]: r["depth"] for r in rows}
    # coupled tasks share a wave: the later of their depths
    changed = True
    while changed:
        changed = False
        for r in rows:
            for k in r["coupled"]:
                if k in depth and depth[k] != depth[r["task"]]:
                    m = max(depth[k], depth[r["task"]])
                    depth[k] = depth[r["task"]] = m
                    changed = True
    effort = {r["task"]: r["effort"] for r in rows}
    kind = {r["task"]: r["kind"] for r in rows}
    t = float(start_year if start_year is not None else A["base_year"] + 1)  # work starts Jan 1 next year
    waves = []
    for w in sorted(set(depth.values())):
        tasks = sorted(k for k, v in depth.items() if v == w)
        dur = max(effort[k] for k in tasks)
        start, end = t, t + dur
        waves.append({"wave": w + 1, "tasks": [{"id": k, "kind": kind[k], "effort_years": effort[k]} for k in tasks],
                      "start": round(start, 2), "end": round(end, 2),
                      "after_key_establishment_deadline": end > 2031.0,   # PQ key establishment by 2030-12-31
                      "after_deprecation": end > nist["deprecated_after"] + 1,
                      "after_disallowed": end > nist["disallowed_after"] + 1})
        t = end
    return {"waves": waves, "finish": round(t, 2), "nist": {
        "pq_key_establishment_by": nist["pq_key_establishment_by"], "deprecated_after": nist["deprecated_after"],
        "disallowed_after": nist["disallowed_after"], "source": nist["url"]}}
