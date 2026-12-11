"""Domain tools — the same functions back the MCP server, the CLI and the agent simulator.

Each takes a Broker and returns plain JSON-able dicts. Writes are single transactions;
what-ifs are always rolled back.
"""
from __future__ import annotations

from mosca.analysis import counterfactual, exposure, waves
from mosca.graph import ops
from mosca.graph.broker import Broker, Refusal, Tx, _plain


def exposure_report(b: Broker, z_year: int = 2033, top: int = 10) -> dict:
    r = exposure.report(b, z_year)
    rows = []
    for a in r["rows"][:top]:
        rows.append({**a, "at_risk": exposure.at_risk(a),
                     "provenance": {"x": "assumed", "y": "computed", "exposure": "computed",
                                    "flows": a["flow_prov"]},
                     "explanation": (f"{a['asset']}: x={a['x']}y [assumed] + y={a['y']}y [computed: "
                                     f"{a['hop']}→{'→'.join(a['chain'] or [])}] − z={r['z']}y [assumed] = "
                                     f"{a['exposure']}y" if a["exposure"] is not None else
                                     f"{a['asset']}: every hop negotiates a PQ group — not exposed")})
    return {"z_year": r["z_year"], "z": r["z"], "rows": _plain(rows), "positive_total": r["positive_total"]}


def explain(b: Broker, item: str) -> dict:
    """Explain a data asset, a connection (a->b) or a task in plain words, with the path behind it."""
    def work(tx: Tx):
        if tx.q("asset_exists", {"n": item}):
            hops = tx.q("explain_asset", {"name": item})
            words = [f"hop {h['hop']}: {h['connection']} is {h['state']}"
                     + (f" ({h['negotiated']})" if h["negotiated"] else "")
                     + (f"; blocked by {', '.join(x['task'] + ' [' + x['side'] + ']' for x in h['blockers'] if x['task'])}"
                        if any(x["task"] for x in h["blockers"]) else "")
                     + f"  [flow {h['prov']}: {h['source']}]" for h in hops]
            return {"kind": "data_asset", "item": item, "hops": hops, "plain": words}
        c = tx.q("explain_connection", {"id": item})
        if c and c[0]["id"]:
            r = c[0]
            chains = [tx.q("critical_path", {"id": x["task"]})[0] for x in r["blockers"] if x["task"]]
            plain = [f"{item} negotiates {r['grp'] or 'nothing'} → {r['state']} [computed]: {r['reason']}",
                     f"client offers {r['client_groups']}; server accepts {r['server_groups']} [measured]"]
            plain += [f"to make it PQ: {' → '.join(ch['chain'])} ({ch['y']}y [assumed efforts])" for ch in chains]
            return {"kind": "connection", "item": item, **r, "chains": chains, "plain": plain}
        t = ops.task(tx, item)
        if t:
            cp = tx.q("critical_path", {"id": item})[0]
            return {"kind": "task", "item": item, "task": t, "critical_path": cp,
                    "plain": [f"{item}: {t['description']}",
                              f"critical path {' → '.join(cp['chain'])} = {cp['y']}y [computed from assumed efforts]",
                              f"unblocks: {', '.join(t['blocks']) or 'nothing directly'}",
                              f"coupled with: {', '.join(t['coupled']) or 'none'}"]}
        raise Refusal(f"unknown item {item!r}: expected a data asset, a connection id (client->server) or a task id")

    try:
        return _plain(b.read(work))
    except Refusal as r:
        return r.as_dict()


def peers(b: Broker, service: str) -> dict:
    rows = b.read(lambda tx: tx.q("peers", {"service": service}))
    if not rows:
        return Refusal(f"unknown service or no connections: {service}").as_dict()
    return {"service": service, "peers": _plain(rows)}


def preflight(b: Broker, service: str, change: str) -> dict:
    """GO / HOLD / COORDINATE for a proposed change, with a path-based reason. Never writes."""
    def work(tx: Tx):
        stack = tx.q("service_stack", {"service": service})
        if not stack:
            raise Refusal(f"unknown service {service}")
        st = stack[0]
        can_pq = any(g["pq"] for g in st["groups"])
        if change == "enable_hybrid":
            if can_pq:
                ops.set_policy(tx, service, "hybrid")
                broken = [p for p in tx.q("peers", {"service": service}) if p["state"] == "broken"]
                if broken:
                    return {"verdict": "HOLD", "reason": f"enabling hybrid breaks {[p['connection'] for p in broken]}"}
                return {"verdict": "GO", "reason": f"{st['lib']} supports PQ; hybrid keeps classical groups, so no peer can break"}
            t = tx.q("terminal_task_of", {"s": service})
            chain = tx.q("critical_path", {"id": t[0]["id"]})[0]["chain"] if t else []
            return {"verdict": "HOLD", "reason": f"{st['runtime']} → {st['lib']} has no PQ group; first: {' → '.join(chain)}"}
        if change == "pq_strict":
            ops.set_policy(tx, service, "pq_strict")
            ps = tx.q("peers", {"service": service})
            broken = [p for p in ps if p["state"] == "broken"]
            if broken:
                return {"verdict": "HOLD", "reason": "pq_strict would break: " + "; ".join(
                    f"{p['connection']} (peer {p['peer']} on {p['peer_lib']} offers {p['peer_groups']})" for p in broken),
                        "would_break": [p["connection"] for p in broken]}
            return {"verdict": "GO", "reason": f"all {len(ps)} peers negotiate a PQ group under pq_strict"}
        if change.startswith("upgrade:"):
            tid = change.split(":", 1)[1]
            t = ops.task(tx, tid)
            if t is None or (t["target"] and t["target"] != service):
                raise Refusal(f"task {tid} does not target {service}")
            pending = [r for r in t["requires"] if ops.task(tx, r)["status"] != "done"]
            if pending:
                return {"verdict": "HOLD", "reason": f"prerequisites not done: {', '.join(pending)}"}
            ops.apply_task(tx, tid)
            conns = ops.blocked_connections(tx, [tid])
            still = [c for c in conns if c["state"] != "pq"]
            partners = [k for k in t["coupled"] if ops.task(tx, k)["status"] != "done"]
            if still and partners:
                return {"verdict": "COORDINATE", "reason": f"{', '.join(c['id'] for c in still)} stay classical until "
                        f"coupled task(s) {', '.join(partners)} are done; claim them together", "partners": partners}
            if still:
                return {"verdict": "HOLD", "reason": f"after the change {[c['id'] for c in still]} are still not PQ"}
            return {"verdict": "GO", "reason": f"{', '.join(c['id'] for c in conns)} negotiate PQ after the change"}
        raise Refusal(f"unknown change {change!r}: use enable_hybrid, pq_strict or upgrade:<task_id>")

    try:
        out = b.whatif(work)
    except Refusal as r:
        return r.as_dict()
    return {"service": service, "change": change, **out}


def claim(b: Broker, task_ids: list[str], agent: str) -> dict:
    return b.write(lambda tx: ops.claim(tx, task_ids, agent))


def complete(b: Broker, task_id: str | list[str], agent: str, evidence: str = "computed") -> dict:
    ids = [task_id] if isinstance(task_id, str) else list(task_id)
    res = b.write(lambda tx: ops.complete(tx, ids, agent, evidence))
    if res.get("refused") and "not PQ" in res.get("reason", ""):
        b.write(lambda tx: ops.record_false_done(tx, ids, agent, 0, res["reason"]))
        res["false_done_recorded"] = True
    return res


def whatif(b: Broker, task_ids: list[str], z_year: int = 2033) -> dict:
    try:
        w = counterfactual.whatif(b, task_ids, z_year)
    except Refusal as r:
        return r.as_dict()
    return _plain({"tasks": w["tasks"], "exposure_removed": w["removed"], "connections_now_pq": w["connections_now_pq"],
                   "before": [(a["asset"], a["exposure"]) for a in w["before"]],
                   "after": [(a["asset"], a["exposure"]) for a in w["after"]], "rolled_back": True})


def next_best_upgrade(b: Broker, z_year: int = 2033) -> dict:
    return _plain(counterfactual.rank(b, z_year))


def migration_waves(b: Broker) -> dict:
    return _plain(waves.plan(b))


def cypher_read(b: Broker, query: str) -> dict:
    return b.cypher_read(query)
