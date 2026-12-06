"""Graph operations. Every function takes a ``Tx`` from the broker (never a connection).

Callers wrap them in ``broker.read`` / ``broker.write`` / ``broker.whatif`` so each
write op is exactly one explicit transaction. Cypher lives in queries/.
"""
from __future__ import annotations

from typing import Iterable

from mosca.graph.broker import Refusal, Tx
from mosca.model.negotiate import Stack, is_pq, negotiate


# --- negotiation ---------------------------------------------------------
def _stack(lib_groups: list[dict], override) -> Stack:
    return Stack(tuple(x["g"] for x in lib_groups), tuple(x["g"] for x in lib_groups if x["d"]),
                 tuple(override) if override else None)


def compute_negotiations(tx: Tx, ids: list[str] | None = None) -> list[dict]:
    rows = tx.q("negotiation_inputs", {"ids": ids})
    out = []
    for r in rows:
        cst, sst = _stack(r["client_lib"], r["client_override"]), _stack(r["server_lib"], r["server_override"])
        o = negotiate(cst, sst, r["client_policy"] or "default", r["server_policy"] or "default",
                      tls=r["tls"] or "1.3", encrypted=bool(r["encrypted"]))
        out.append({"id": r["id"], "state": o.state, "group": o.group, "fallback": o.fallback, "reason": o.reason,
                    "client_groups": list(o.client_groups), "server_groups": list(o.server_groups),
                    "client_pq": any(is_pq(g) for g in o.client_groups),
                    "server_pq": any(is_pq(g) for g in o.server_groups)})
    return out


def recompute_negotiation(tx: Tx, ids: list[str] | None = None) -> list[dict]:
    rows = compute_negotiations(tx, ids)
    if rows:
        tx.q("set_negotiation", {"rows": rows})
    return rows


def connections_of(tx: Tx, service: str) -> list[str]:
    return [r["id"] for r in tx.q("connections_of", {"s": service})]


def derive_blocked(tx: Tx) -> None:
    tx.qs("derive_blocked")


# --- task effects --------------------------------------------------------
def task(tx: Tx, task_id: str) -> dict | None:
    rows = [r for r in tx.q("tasks") if r["id"] == task_id]
    return rows[0] if rows else None


def apply_task(tx: Tx, task_id: str) -> list[str]:
    """Apply a task's effect to the graph (the change itself, not the 'done' claim).
    Returns ids of connections whose negotiation was recomputed."""
    t = task(tx, task_id)
    if t is None:
        raise Refusal(f"unknown task {task_id}")
    if t["upgrade_to"] and t["target"]:
        p = {"s": t["target"], "rt": t["upgrade_to"]}
        tx.q("runtime_unlink", p)
        tx.q("runtime_link", p)
    if t["sets_policy"] and t["target"]:
        tx.q("set_policy", {"s": t["target"], "p": t["sets_policy"], "keep_strict": True})
    tx.q("mark_applied", {"id": task_id})
    if t["target"]:
        ids = connections_of(tx, t["target"])
        recompute_negotiation(tx, ids)
        return ids
    return []


def set_policy(tx: Tx, service: str, policy: str) -> list[dict]:
    tx.q("set_policy", {"s": service, "p": policy, "keep_strict": False})
    return recompute_negotiation(tx, connections_of(tx, service))


def blocked_connections(tx: Tx, task_ids: Iterable[str]) -> list[dict]:
    return tx.q("blocked_connections", {"ids": list(task_ids)})


def mark_done(tx: Tx, task_ids: Iterable[str]) -> None:
    tx.q("mark_done", {"ids": list(task_ids)})


# --- coordination: claims and gated completion ----------------------------
def claim(tx: Tx, task_ids: list[str], agent: str, at: int = 0) -> dict:
    """Atomic: claim all tasks or none. Coupled partners must be in the same claim."""
    ids = sorted(set(task_ids))
    rows = tx.q("claim_check", {"ids": ids})
    found = {r["id"]: r for r in rows}
    missing = [i for i in ids if i not in found]
    if missing:
        raise Refusal("unknown task(s)", tasks=missing)
    busy = [i for i in ids if found[i]["status"] == "done" or (found[i]["owner"] and found[i]["owner"] != agent)]
    if busy:
        raise Refusal("task(s) unavailable (done or claimed by another agent)", tasks=busy,
                      owners={i: found[i]["owner"] for i in busy})
    partners = sorted({k for r in rows for k in r["coupled"]} - set(ids))
    if partners:
        raise Refusal("coupled tasks must be claimed together", missing_partners=partners)
    tx.q("claim_write", {"ids": ids, "agent": agent, "at": at})
    return {"ok": True, "claimed": ids, "agent": agent}


def complete(tx: Tx, task_ids: list[str], agent: str, evidence: str = "computed", at: int = 0,
             gate: bool = True) -> dict:
    """Mark tasks done ONLY if every connection they block now negotiates PQ.
    Applies each task's effect first (idempotent). On failure: records a FalseDone attempt
    and refuses. Note the FalseDone node is written by the caller after rollback."""
    ids = sorted(set(task_ids))
    for i in ids:
        t = task(tx, i)
        if t is None:
            raise Refusal(f"unknown task {i}")
        if t["owner"] and t["owner"] != agent:
            raise Refusal("task claimed by another agent", task=i, owner=t["owner"])
        pending = [r for r in t["requires"] if r not in ids and task(tx, r)["status"] != "done"]
        if pending:
            raise Refusal("prerequisites not done", task=i, pending=pending)
        if not t["applied"]:
            apply_task(tx, i)
    conns = blocked_connections(tx, ids)
    still = [c for c in conns if c["state"] != "pq"]
    if gate and still:
        raise Refusal("post-change negotiation is not PQ on every blocked connection",
                      tasks=ids, not_pq=[f"{c['id']} ({c['state']}: {c['group']})" for c in still])
    mark_done(tx, ids)
    ev = f"ev:{'+'.join(ids)}@{at}"
    tx.q("evidence_write", {"ev": ev, "kind": evidence, "at": at, "ids": ids, "agent": agent})
    return {"ok": True, "done": ids, "verified_connections": [c["id"] for c in conns], "evidence": ev}


def record_false_done(tx: Tx, task_ids: list[str], agent: str, at: int, reason: str) -> None:
    tx.q("false_done_write", {"id": f"fd:{agent}:{'+'.join(sorted(task_ids))}@{at}", "agent": agent,
            "task": "+".join(sorted(task_ids)), "at": at, "reason": reason})


# --- analysis reads ------------------------------------------------------
def exposure(tx: Tx, z: float, scale: float = 1.0, truth: bool = False) -> list[dict]:
    return tx.q("exposure", {"z": float(z), "scale": float(scale), "truth": truth})


def positive_exposure(rows: list[dict]) -> float:
    return round(sum(max(0.0, r["exposure"]) for r in rows if r["exposure"] is not None), 6)
