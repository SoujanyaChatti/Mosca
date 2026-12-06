"""Mosca MCP server (stdio). The same domain functions the CLI and the simulator use.

Run:  python -m mosca.mcp_server --store store/mosca.rl
Claude Code:  claude mcp add mosca -- python -m mosca.mcp_server --store store/mosca.rl

The MCP SDK runs sync tools on worker threads; Relate connections are thread-affine and
single-writer. Every tool therefore goes through the broker, which owns the only
connection on its own thread (see docs/DECISIONS.md, "single-writer graph broker").
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from mosca import tools
from mosca.graph.broker import Broker
from mosca.graph.schema import STORE

INSTRUCTIONS = """Mosca is a context graph of a microservice system's TLS key exchange.
Before changing any service's TLS or crypto configuration, call `peers` and `preflight`.
Never set a PQ-only (strict) policy unless `preflight(service, "pq_strict")` returns GO.
Claim coupled tasks together with `claim`; `complete` refuses unless the post-change
negotiation is post-quantum on every connection the task was meant to fix.
Numbers carry provenance: measured, computed, or assumed. Never present assumed as measured."""


def build_server(store: Path) -> MCPServer:
    mcp = MCPServer("mosca", instructions=INSTRUCTIONS)
    broker = Broker.open(store)

    @mcp.tool()
    def exposure_report(z_year: int = 2033, top: int = 10) -> dict:
        """Q1: data assets ranked by Mosca exposure x + y − z, y computed per asset from the graph,
        with the hop and upgrade chain that set y and the provenance of each number."""
        return tools.exposure_report(broker, z_year, top)

    @mcp.tool()
    def explain(asset_or_connection: str) -> dict:
        """Explain a data asset, a connection id ('client->server') or a task id in plain words."""
        return tools.explain(broker, asset_or_connection)

    @mcp.tool()
    def peers(service: str) -> dict:
        """Connections touching a service: each side's TLS library, offered/accepted groups, negotiated group."""
        return tools.peers(broker, service)

    @mcp.tool()
    def preflight(service: str, change: str) -> dict:
        """Check a change before making it. change ∈ {enable_hybrid, pq_strict, upgrade:<task_id>}.
        Returns GO / HOLD / COORDINATE with a path-based reason. Never writes."""
        return tools.preflight(broker, service, change)

    @mcp.tool()
    def claim(task_ids: list[str], agent: str) -> dict:
        """Atomically claim tasks: all or none. Coupled tasks must be claimed together."""
        return tools.claim(broker, task_ids, agent)

    @mcp.tool()
    def complete(task_id: str, agent: str, evidence: str = "computed") -> dict:
        """Mark a task done only if every connection it blocks now negotiates a PQ group.
        Otherwise refuses and records a FalseDone attempt."""
        return tools.complete(broker, task_id, agent, evidence)

    @mcp.tool()
    def whatif(task_ids: list[str], z_year: int = 2033) -> dict:
        """Exposure delta if these tasks (with prerequisites) were done; computed in a rolled-back transaction."""
        return tools.whatif(broker, task_ids, z_year)

    @mcp.tool()
    def next_best_upgrade(z_year: int = 2033) -> dict:
        """Q3: rank upgrades by exposure removed (counterfactual) and compare with naive degree ranking."""
        return tools.next_best_upgrade(broker, z_year)

    @mcp.tool()
    def waves() -> dict:
        """Q4: migration waves respecting prerequisites and coupled pairs, checked against NIST IR 8547 dates."""
        return tools.migration_waves(broker)

    @mcp.tool()
    def cypher_read(query: str) -> dict:
        """Read-only Cypher over the graph (write keywords rejected; transaction always rolled back)."""
        return tools.cypher_read(broker, query)

    return mcp


def session_store(store: Path, reset: bool = False) -> Path:
    """Agent claims/completions write to a session copy so the committed store stays the
    reproducible baseline for `make demo` (docs/DECISIONS.md)."""
    work = store.with_name(store.stem + ".session.rl")
    if reset or not work.exists():
        shutil.copyfile(store, work)
    return work


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--store", default=str(STORE), help="source store (default: store/mosca.rl)")
    ap.add_argument("--in-place", action="store_true", help="write claims into --store itself")
    ap.add_argument("--reset", action="store_true", help="recreate the session copy from --store")
    args = ap.parse_args(argv)
    store = Path(args.store)
    build_server(store if args.in_place else session_store(store, args.reset)).run("stdio")


if __name__ == "__main__":
    main()
