"""mosca CLI (typer). Plain aligned text; every number carries its provenance tag."""
from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional

import typer

from mosca import report, tools
from mosca.graph.broker import Broker
from mosca.graph.schema import STORE

app = typer.Typer(add_completion=False, no_args_is_help=True,
                  help="Mosca: which data quantum computers will read first, and the order to fix it.")
StoreOpt = typer.Option(STORE, "--store", help="Relate store (.rl)")
ZOpt = typer.Option(None, "--z", help="CRQC arrival year (z preset: 2030/2033/2035; default 2033)")


def _open(store: Path) -> Broker:
    # Read-only: a writer open rewrites the .rl file even when nothing is committed, and every
    # CLI query (including Q3 and whatif, which roll back) only reads. Keeps the committed
    # store byte-identical (tests/test_store_untouched.py, CI).
    return Broker.open(store, read_only=True)


def _print(obj) -> None:
    typer.echo(json.dumps(obj, indent=2, default=str))


@app.command()
def demo(store: Path = StoreOpt, z: Optional[int] = ZOpt, out: Optional[Path] = typer.Option(None, help="also write to file")):
    """Q1–Q4 from the committed store."""
    with _open(store) as b:
        text = report.demo(b, z)
    typer.echo(text)
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text)


@app.command()
def exposure(store: Path = StoreOpt, z: Optional[int] = ZOpt):
    """Q1: data assets ranked by Mosca exposure (x + y − z), y computed from the graph."""
    with _open(store) as b:
        typer.echo(report.q1(b, z))


@app.command()
def fallback(store: Path = StoreOpt):
    """Q2: connections that silently fall back to classical key exchange."""
    with _open(store) as b:
        typer.echo(report.q2(b))


@app.command("best-upgrade")
def best_upgrade(store: Path = StoreOpt, z: Optional[int] = ZOpt, top: int = 6):
    """Q3: counterfactual best single upgrade vs naive degree ranking."""
    with _open(store) as b:
        typer.echo(report.q3(b, z, top))


@app.command()
def waves(store: Path = StoreOpt):
    """Q4: migration waves checked against NIST IR 8547 dates."""
    with _open(store) as b:
        typer.echo(report.q4(b))


@app.command()
def explain(item: str, store: Path = StoreOpt):
    """Explain a data asset, a connection (client->server) or a task."""
    with _open(store) as b:
        r = tools.explain(b, item)
    if r.get("refused"):
        typer.echo(f"refused: {r['reason']}")
        raise typer.Exit(1)
    typer.echo("\n".join(r["plain"]))


@app.command()
def peers(service: str, store: Path = StoreOpt):
    """Connections touching a service, both sides' capabilities, negotiated group."""
    with _open(store) as b:
        r = tools.peers(b, service)
    if r.get("refused"):
        typer.echo(f"refused: {r['reason']}")
        raise typer.Exit(1)
    for p in r["peers"]:
        typer.echo(f"{p['connection']:<34} {p['my_role'].lower():<6} peer={p['peer']:<16} {p['state']:<9} "
                   f"{p['negotiated'] or '-':<16} [computed]  peer lib {p['peer_lib']} [measured]")


@app.command()
def preflight(service: str, change: str, store: Path = StoreOpt):
    """GO / HOLD / COORDINATE for enable_hybrid | pq_strict | upgrade:<task_id> (never writes)."""
    with _open(store) as b:
        r = tools.preflight(b, service, change)
    typer.echo(f"{r.get('verdict', 'REFUSED')}: {r.get('reason')}")


@app.command()
def whatif(tasks: List[str], store: Path = StoreOpt, z: Optional[int] = ZOpt):
    """Exposure delta if these tasks (and their prerequisites) were done. Rolled back."""
    with _open(store) as b:
        r = tools.whatif(b, tasks, z or 2033)
    if r.get("refused"):
        typer.echo(f"refused: {r['reason']}")
        raise typer.Exit(1)
    typer.echo(f"tasks (with prerequisites): {', '.join(r['tasks'])}")
    typer.echo(f"exposure removed: {r['exposure_removed']:.2f}y [computed, rolled back]")
    typer.echo(f"connections now PQ: {', '.join(r['connections_now_pq']) or 'none'} [computed]")
    for (a, before), (_, after) in zip(r["before"], r["after"]):
        fmt = lambda v: "none" if v is None else f"{v:+.2f}y"
        typer.echo(f"  {a:<14} {fmt(before):>8} → {fmt(after):>8} [computed]")


@app.command()
def query(cypher: str, store: Path = StoreOpt):
    """Read-only Cypher (keyword-guarded, always rolled back)."""
    with _open(store) as b:
        r = tools.cypher_read(b, cypher)
    _print(r)
    if r.get("refused"):
        raise typer.Exit(1)


@app.command()
def rebuild(store: Path = StoreOpt):
    """Full pipeline: raw data → model → fresh store (temp file + atomic move)."""
    from mosca.graph.schema import build
    s = build(store)
    typer.echo(f"rebuilt {store}: {s['services']} services, {s['connections']} connections, {s['tasks']} tasks, "
               f"{s['crypto_assets']} crypto-asset groups [measured/computed]")
    for r in s["states"]:
        typer.echo(f"  {r['state']:<10} {r['n']}")


@app.command()
def experiment(config: Path = typer.Option(Path("experiments/config.yaml")), out: Path = typer.Option(Path("results")),
               seeds: Optional[int] = typer.Option(None, help="override seeds per condition")):
    """Run the A/B/C agent experiment (seeded, deterministic) → results/ + figures."""
    from experiments.run import main as run_main
    run_main(config, out, seeds)


@app.command()
def explorer(store: Path = StoreOpt, out: Path = typer.Option(Path("explorer/index.html"))):
    """Export the graph and Q1–Q4 into one self-contained, offline HTML page."""
    from mosca.explorer import build
    s = build(store, out)
    typer.echo(f"wrote {out}: {len(s['services'])} services, {len(s['connections'])} connections, "
               f"z presets {', '.join(map(str, s['meta']['z_presets']))} [computed from {store}]")
    typer.echo(f"open it: open {out}   (macOS)  |  xdg-open {out}   (Linux)")


@app.command("verify-handshake")
def verify_handshake(store: Path = StoreOpt, out: Path = typer.Option(Path("results/handshakes.json"))):
    """Run real OpenSSL ≥ 3.5 s_server/s_client handshakes for a sample of pairs."""
    from mosca.verify.handshake import run as hs_run
    hs_run(store, out)


if __name__ == "__main__":
    app()
