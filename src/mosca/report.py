"""Plain, aligned text output. Every number carries its provenance tag."""
from __future__ import annotations

from mosca.analysis import counterfactual, exposure, waves
from mosca.graph.broker import Broker



def _chain(hop: str | None, chain: list[str] | None) -> str:
    if not hop:
        return "no unsafe hop"
    return hop + ("→" + "→".join(chain) if chain else " (no remaining task)")


def _table(rows: list[list[str]], indent: str = "  ") -> str:
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    return "\n".join(indent + "  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip() for r in rows)


def shipped_finding(b: Broker) -> str:
    r = b.query("shipped_counts")[0]
    return (f"Finding: as shipped, {r['plain']} of {r['n']} internal hops are unencrypted [measured: compose/.env/envoy]"
            " — fix first; outside PQC scope.\n"
            "Everything below analyses the native-tls scenario [assumed: every hop TLS 1.3 via the service's own stack].")


def q1(b: Broker, z_year: int | None = None) -> str:
    r = exposure.report(b, z_year)
    s = exposure.sensitivity(b, z_year)
    lines = [f"Q1  Exposure — which data will a quantum computer read first?   "
             f"z_year={r['z_year']} → z={r['z']:.1f}y [assumed]   exposure = x + y − z",
             ""]
    table = [["asset", "x", "y", "exposure", "unsafe hops", "y set by (hop → task chain)"]]
    for a in r["rows"]:
        if a["exposure"] is None:
            exp = "none: all hops PQ [computed]"
        else:
            exp = f"{a['exposure']:+.2f}y {'AT RISK' if a['exposure'] > 0 else 'ok'} [computed]"
        table.append([a["asset"], f"{a['x']:.1f}y [assumed]", f"{a['y']:.2f}y [computed]", exp,
                      f"{a['unsafe_hops']}/{a['total_hops']} [computed; flows {'+'.join(sorted(a['flow_prov']))}]",
                      _chain(a["hop"], a["chain"])])
    lines.append(_table(table))
    lines.append("")
    lines.append(f"  Positive exposure total: {r['positive_total']:.2f} asset-years [computed]. "
                 f"Top-3 ranking under effort ×0.5/×1.0/×1.5: "
                 f"{'stable' if s['top3_stable'] else 'NOT stable'} [computed: sensitivity].")
    return "\n".join(lines)


def q2(b: Broker) -> str:
    rows = b.query("fallback")
    total = b.query("shipped_counts")[0]["n"]
    lines = [f"Q2  Silent fallback — an endpoint can do PQ, the pair still negotiates classical: "
             f"{len(rows)} of {total} connections [computed: negotiation model]", ""]
    for r in rows:
        lines.append(f"  {r['connection']}  ({r['protocol']})  negotiates {r['negotiated']} [computed]"
                     + (f"   carries: {', '.join(r['assets'])}" if r["assets"] else ""))
        lines.append(f"      client {r['client']:<16} {r['client_lib']:<28} offers  {','.join(r['client_groups'])} [measured]")
        lines.append(f"      server {r['server']:<16} {r['server_lib']:<28} accepts {','.join(r['server_groups'])} [measured]")
        lines.append(f"      why: {r['reason']}.  fix: {', '.join(r['fix']) or '—'}")
    return "\n".join(lines)


def q3(b: Broker, z_year: int | None = None, top: int = 6) -> str:
    r = counterfactual.rank(b, z_year)
    lines = [f"Q3  Best single upgrade — counterfactual (apply → recompute → rollback) vs naive degree   z_year={r['z_year']}", ""]
    table = [["rank", "candidate (with prerequisites)", "effort", "exposure removed", "hops → PQ"]]
    for i, c in enumerate(r["counterfactual"][:top], 1):
        table.append([str(i), c["label"] + ("  [coupled pair]" if c.get("coupled") else ""),
                      f"{c['effort_years']:.2f}y [assumed]", f"{c['removed']:.2f}y [computed]",
                      f"{len(c['connections_now_pq'])} [computed]"])
    lines.append(_table(table))
    lines.append("")
    deg = r["degree"][:3]
    lines.append("  Degree ranking (tasks unblocking most connections): "
                 + ", ".join(f"{d['task']} ({d['degree']} [computed])" for d in deg))
    if r["differ"]:
        lines.append(f"  → They differ: degree picks {r['top_degree']}, which removes "
                     f"{(r['degree_choice_removed'] or 0):.2f}y of exposure [computed]; counterfactual picks "
                     f"{r['top_counterfactual_single']}. Degree counts hops; exposure counts what flows over them.")
    else:
        lines.append(f"  → Both pick {r['top_degree']} [computed].")
    return "\n".join(lines)


def q4(b: Broker) -> str:
    p = waves.plan(b)
    lines = [f"Q4  Migration waves (REQUIRES depth, coupled tasks together) vs NIST IR 8547 "
             f"[measured: {p['nist']['source']}]", ""]
    for w in p["waves"]:
        flag = []
        if w["after_key_establishment_deadline"]:
            flag.append(f"LATE for PQ key establishment by {p['nist']['pq_key_establishment_by']}")
        if w["after_disallowed"]:
            flag.append("after quantum-vulnerable algorithms are disallowed (2035)")
        lines.append(f"  wave {w['wave']}: {w['start']:.2f} → {w['end']:.2f} [computed from assumed efforts]  "
                     + ", ".join(t["id"] for t in w["tasks"]) + (f"   ⚠ {'; '.join(flag)}" if flag else "   on time"))
    lines.append(f"  All waves finish by {p['finish']:.2f} [computed]; NIST: deprecated after "
                 f"{p['nist']['deprecated_after']}, disallowed after {p['nist']['disallowed_after']} [measured]. "
                 "z (CRQC arrival) is a separate, user-set parameter.")
    return "\n".join(lines)


def demo(b: Broker, z_year: int | None = None) -> str:
    sep = "\n" + "─" * 100 + "\n"
    head = ("Mosca — which data quantum computers will read first, and the order to fix it\n"
            f"store: {b.path} (Relate, single file)")
    return sep.join([head, shipped_finding(b), q1(b, z_year), q2(b), q3(b, z_year), q4(b)]) + "\n"
