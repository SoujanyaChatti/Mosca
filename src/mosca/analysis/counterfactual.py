"""Q3 — which single upgrade removes the most exposure? Counterfactual via rolled-back transactions.

For each candidate (a terminal task with its undone prerequisites, or a coupled pair of them):
begin txn -> apply + mark done -> recompute negotiation -> sum positive exposure -> ROLLBACK.
Compared with the naive degree ranking (queries/degree_rank.cypher).
"""
from __future__ import annotations

from mosca.graph import ops
from mosca.graph.broker import Broker, Refusal, Tx
from mosca.ingest import data_assets


def _closure(tx: Tx, task_id: str) -> tuple[list[str], float]:
    rows = tx.q("task_closure", {"id": task_id})
    if not rows:
        raise Refusal(f"unknown task {task_id!r}", task=task_id)
    r = rows[0]
    return r["ids"], float(r["effort"])


def _apply_all(tx: Tx, ids: list[str]) -> None:
    # prerequisites first (deepest last in closure order is fine: effects are independent)
    for i in reversed(ids):
        ops.apply_task(tx, i)
    ops.mark_done(tx, ids)


def whatif(b: Broker, task_ids: list[str], z_year: int | None = None) -> dict:
    """Exposure before/after completing task_ids (with their prerequisites); always rolled back."""
    A = data_assets.load()
    z = data_assets.z_of(z_year or A["z_default"], A)

    def work(tx: Tx):
        before = ops.exposure(tx, z)
        ids: list[str] = []
        for t in task_ids:
            for i in _closure(tx, t)[0]:
                if i not in ids:
                    ids.append(i)
        _apply_all(tx, ids)
        after = ops.exposure(tx, z)
        fixed = [c["id"] for c in ops.blocked_connections(tx, ids) if c["state"] == "pq"]
        return {"tasks": ids, "before": before, "after": after, "connections_now_pq": fixed,
                "removed": round(ops.positive_exposure(before) - ops.positive_exposure(after), 6)}

    return b.whatif(work)


def candidates(b: Broker) -> list[dict]:
    rows = b.query("tasks")
    singles = [{"label": r["id"], "tasks": [r["id"]]} for r in rows if r["terminal"] and r["status"] != "done"]
    pairs = sorted({tuple(sorted([r["id"], k])) for r in rows if r["terminal"] for k in r["coupled"]})
    return singles + [{"label": " + ".join(p), "tasks": list(p), "coupled": True} for p in pairs]


def rank(b: Broker, z_year: int | None = None) -> dict:
    A = data_assets.load()
    z_year = z_year or A["z_default"]
    results = []
    for c in candidates(b):
        w = whatif(b, c["tasks"], z_year)
        effort = float(b.query("task_effort", {"ids": w["tasks"]})[0]["effort"])
        results.append({**c, "closure": w["tasks"], "effort_years": round(effort, 6), "removed": w["removed"],
                        "connections_now_pq": w["connections_now_pq"],
                        "assets_cleared": sorted(a["asset"] for a in w["before"]
                                                 if a["exposure"] is not None and
                                                 next(x for x in w["after"] if x["asset"] == a["asset"])["exposure"] is None)})
    results.sort(key=lambda r: (-r["removed"], r["effort_years"], r["label"]))
    degree = b.query("degree_rank")
    singles = [r for r in results if not r.get("coupled")]
    top_cf = singles[0]["label"] if singles else None
    top_deg = degree[0]["task"] if degree else None
    return {"z_year": z_year, "counterfactual": results, "degree": degree,
            "top_counterfactual_single": top_cf, "top_degree": top_deg,
            "differ": top_cf != top_deg,
            "degree_choice_removed": next((r["removed"] for r in singles if r["label"] == top_deg), None)}
