"""Build the canonical store: ingest raw inputs -> model -> fresh .rl file (temp + atomic move).

Deterministic: sorted inputs and stable ids, so the same inputs produce the same graph.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

from mosca.graph import ops
from mosca.graph.broker import Broker, load_statements
from mosca.ingest import capability, cbom, data_assets, services
from mosca.model.negotiate import PQ_GROUPS, is_pq

ROOT = services.ROOT
STORE = ROOT / "store" / "mosca.rl"


def _lib_rows(M: dict) -> tuple[list[dict], list[dict], list[dict]]:
    libs, sup, groups = [], [], set()
    for L in sorted(M["libraries"], key=lambda r: r["id"]):
        libs.append({"id": L["id"], "props": {"id": L["id"], "name": L["name"], "version": str(L["version"]),
                     "source": L["source"], "verified": bool(L["verified"]), "prov": "measured",
                     "notes": L.get("notes", "")}})
        order = list(L["default"]) + [g for g in L["supported"] if g not in L["default"]]
        for rank, g in enumerate(order):
            groups.add(g)
            sup.append({"lib": L["id"], "group": g, "rank": rank, "default": g in L["default"], "source": L["source"]})
    grows = [{"name": g, "props": {"name": g, "pq": is_pq(g), "hybrid": PQ_GROUPS.get(g, {}).get("hybrid", False),
                                   "nist_status": PQ_GROUPS.get(g, {}).get("nist_status", "quantum-vulnerable (classical)"),
                                   "prov": "measured"}} for g in sorted(groups)]
    return libs, sup, grows


def _evidence_rows(conn_ids: set[str]) -> list[dict]:
    """Real handshake results from `make verify-handshake`, if present (prov: measured)."""
    p = ROOT / "results" / "handshakes.json"
    if not p.exists():
        return []
    doc = json.loads(p.read_text())
    rows = []
    for r in sorted(doc.get("results", []), key=lambda r: (r["connection"], r["case"])):
        if r["connection"] not in conn_ids:
            continue
        rows.append({"id": f"hs:{r['connection']}:{r['case']}", "conn": r["connection"], "props": {
            "id": f"hs:{r['connection']}:{r['case']}", "kind": "openssl-handshake", "case": r["case"],
            "negotiated_group": r["real_group"], "state": r["real_state"], "agrees_with_model": r["agrees_with_model"],
            "client_groups": r["client_groups"], "server_groups": r["server_groups"],
            "at": doc.get("openssl", ""), "prov": "measured", "source": "results/handshakes.json"}})
    return rows


def build(store: Path = STORE) -> dict:
    """Full pipeline. Returns a small summary dict."""
    M = capability.load_matrix()
    A = data_assets.load()
    S = data_assets.scenario()
    env = services.load_env()
    svcs = services.services(env)
    edges = services.edges(env)
    stacks = [capability.resolve(s, M) for s in svcs]
    crypto = cbom.load_all(ref_year=A["base_year"])

    store.parent.mkdir(parents=True, exist_ok=True)
    tmpdir = tempfile.mkdtemp(prefix="mosca-build-")
    tmp = Path(tmpdir) / "mosca.rl"
    b = Broker.open(tmp)
    try:
        for stmt in load_statements("schema"):
            b.write(lambda tx, s=stmt: tx.run(s))  # DDL: one statement per transaction
        libs, sup, grows = _lib_rows(M)
        b.write(lambda tx: tx.qs("ingest_capabilities", {"groups": grows, "libs": libs, "supports": sup}))

        runtimes = {}
        for st in stacks:
            for r in [st.runtime] + st.target_runtimes:
                runtimes.setdefault(r.id, r)
        rt_rows = [{"id": r.id, "lib": r.lib, "props": {"id": r.id, "name": r.name, "version": r.version,
                    "os_release": r.os_release or "", "prov": r.prov, "source": r.source}} for _, r in sorted(runtimes.items())]
        svc_rows = [{"name": st.name, "runtime": st.runtime.id, "props": {
            "name": st.name, "language": st.language, "image": st.image, "os_release": st.runtime.os_release or "",
            "tls_policy": S.get("policy_default", "default"), "groups_override": st.override,
            "override_source": st.override_source or "", "prov": "measured", "source": st.image_source,
            "notes": "; ".join(st.notes)}} for st in sorted(stacks, key=lambda s: s.name)]

        b.write(lambda tx: tx.qs("ingest_services", {"runtimes": rt_rows, "services": svc_rows}))

        conn_rows = [{"id": f"{e.client}->{e.server}", "client": e.client, "server": e.server, "props": {
            "id": f"{e.client}->{e.server}", "protocol": e.protocol, "port": e.port, "via": e.via,
            "encrypted_as_shipped": e.tls_as_shipped, "encrypted": bool(S["encrypt_all_hops"]) or e.tls_as_shipped,
            "tls": S["tls_version"], "tls_prov": "assumed", "scenario": S["name"],
            "terminates_at": e.client if e.client == "frontend-proxy" else (e.server if e.server == "frontend-proxy" else ""),
            "prov": "measured", "source": e.source}} for e in edges]

        b.write(lambda tx: tx.qs("ingest_connections", {"rows": conn_rows}))

        effort = A["effort_years"]
        task_rows, req_rows = {}, []
        for st in sorted(stacks, key=lambda s: s.name):
            for i, step in enumerate(st.plan):
                terminal = i == len(st.plan) - 1
                task_rows.setdefault(step.id, {"id": step.id, "target": None if step.shared else st.name, "props": {
                    "id": step.id, "kind": step.kind, "description": step.description,
                    "effort_years": float(effort[step.kind]), "effort_prov": "assumed", "status": "todo", "owner": None,
                    "applied": False, "terminal": terminal, "upgrade_to": step.upgrade_to, "sets_policy": step.sets_policy,
                    "prov": step.prov, "source": step.source}})
                req_rows += [{"a": step.id, "b": r} for r in step.requires]
        trows = [task_rows[k] for k in sorted(task_rows)]

        b.write(lambda tx: tx.qs("ingest_tasks", {"tasks": trows, "targets": [r for r in trows if r["target"]],
                                                  "requires": sorted(req_rows, key=lambda r: (r["a"], r["b"]))}))

        conn_ids = {r["id"] for r in conn_rows}
        asset_rows, flow_rows = [], []
        for d in sorted(A["data_assets"], key=lambda d: d["name"]):
            asset_rows.append({"name": d["name"], "props": {"name": d["name"], "x_years": float(d["x_years"]),
                               "description": d["description"], "rationale": d.get("rationale", ""),
                               "prov": "assumed", "source": "data/assumptions.yaml"}})
            for f in d["flows"]:
                if f["conn"] not in conn_ids:
                    raise ValueError(f"data asset {d['name']}: unknown connection {f['conn']}")
                flow_rows.append({"asset": d["name"], "conn": f["conn"], "hop": int(f["hop"]),
                                  "prov": f["prov"], "source": f["source"]})

        b.write(lambda tx: tx.qs("ingest_assets", {"assets": asset_rows, "flows": flow_rows}))

        crows = [{"id": c["id"], "service": c["service"], "props": {k: v for k, v in c.items() if k != "service"}}
                 for c in crypto]

        b.write(lambda tx: tx.qs("ingest_crypto", {"rows": crows, "linked": [r for r in crows if r["service"]]}))
        ev = _evidence_rows(conn_ids)
        if ev:
            b.write(lambda tx: tx.qs("ingest_evidence", {"rows": ev}))

        b.write(lambda tx: ops.recompute_negotiation(tx))
        b.write(ops.derive_blocked)
        counts = {r["label"]: r["n"] for r in b.query("store_summary")}
        summary = {"services": counts.get("Service", 0), "connections": counts.get("Connection", 0),
                   "tasks": counts.get("Task", 0), "crypto_assets": counts.get("CryptoAsset", 0),
                   "evidence": counts.get("Evidence", 0), "states": b.query("connection_counts")}
    finally:
        b.close()
    if Broker._registry.get(str(store.resolve())):
        raise RuntimeError("the target store is open in this process; close it before rebuilding")
    os.replace(tmp, store)
    shutil.rmtree(tmpdir, ignore_errors=True)
    return summary
