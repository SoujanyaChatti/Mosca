"""Run the A/B/C experiment (README: "Does the graph help agents?"): 30 seeds × conditions × p_strict sweep -> results/ + figures.

Deterministic: same config -> identical results/experiment.json (no timestamps inside).
Every trial works on a temp copy of store/mosca.rl; the committed store is never written.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mosca.agents.metrics import aggregate  # noqa: E402
from mosca.agents.simulator import run_trial  # noqa: E402
from mosca.analysis import counterfactual  # noqa: E402
from mosca.graph.broker import Broker  # noqa: E402
from mosca.graph.schema import STORE  # noqa: E402
from mosca.ingest import data_assets  # noqa: E402

COLORS = {"A": "#257de0", "B": "#f47230", "C": "#00b894"}   # categorical slots 1-3 (validated all-pairs)
NAMES = {"A": "A  isolated", "B": "B  graph-read", "C": "C  graph + transactions"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"


def priority_order(store: Path, z_year: int) -> tuple[list[str], dict]:
    """Agents B/C read the graph's own Q3 ranking once at the start of a trial."""
    with Broker.open(store, read_only=True) as b:
        r = counterfactual.rank(b, z_year)
        tasks = b.query("tasks")
    order: list[str] = []
    for c in r["counterfactual"]:
        for t in c["closure"]:
            if t not in order:
                order.append(t)
    order += sorted(t["id"] for t in tasks if t["id"] not in order)
    return order, r


def run_all(cfg: dict, store: Path = STORE, seeds: int | None = None) -> tuple[dict, dict]:
    A = data_assets.load()
    cfg = {**cfg, "z": cfg["z_year"] - A["base_year"]}
    n = seeds or cfg["seeds"]
    prio, q3 = priority_order(store, cfg["z_year"])
    trials = []
    for cond in cfg["conditions"]:
        for ps in cfg["p_strict_sweep"]:
            for seed in range(n):
                trials.append(run_trial(store, cond, seed, cfg, prio, ps))
    groups = {}
    for cond in cfg["conditions"]:
        for ps in cfg["p_strict_sweep"]:
            key = f"{cond}|p_strict={ps}"
            groups[key] = {"condition": cond, "p_strict": ps,
                           **aggregate([t for t in trials if t["condition"] == cond and t["p_strict"] == ps])}
    result = {
        "config": {k: v for k, v in cfg.items()}, "seeds": n, "priority_order": prio,
        "groups": groups,
        "trials": [{k: v for k, v in t.items() if not k.startswith("curve_")} for t in trials],
    }
    return result, q3


def headline(res: dict) -> list[str]:
    g = res["groups"]
    lines = []
    for ps in res["config"]["p_strict_sweep"]:
        row = []
        for c in res["config"]["conditions"]:
            x = g[f"{c}|p_strict={ps}"]
            row.append(f"{c}: broken peak {x['broken_peak']['mean']:.2f}±{x['broken_peak']['sd']:.2f}, "
                       f"false-done {x['false_done']['mean']:.2f}±{x['false_done']['sd']:.2f}, "
                       f"duplicate tasks {x['duplicate_tasks']['mean']:.2f}, "
                       f"steps to zero exposure {x['steps_to_zero_exposure']['mean']}")
        lines.append(f"p_strict={ps}: " + " | ".join(row))
    return lines


# --- figures -------------------------------------------------------------
def _axes(ax, title: str, ylabel: str, xlabel: str = "step"):
    ax.set_title(title, loc="left", fontsize=11, color=INK, pad=10)
    ax.set_ylabel(ylabel, color=INK2, fontsize=9)
    ax.set_xlabel(xlabel, color=INK2, fontsize=9)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#bdbdbd")
    ax.tick_params(colors=INK2, labelsize=8)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _lines(ax, res: dict, key: str, ps: float):
    g = res["groups"]
    for c in res["config"]["conditions"]:
        y = g[f"{c}|p_strict={ps}"][key]
        ax.plot(range(len(y)), y, color=COLORS[c], linewidth=2, label=NAMES[c])
    ax.legend(frameon=False, fontsize=8, loc="upper right")


def figures(res: dict, q3: dict, outdir: Path) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "svg.hashsalt": "mosca", "path.simplify": False})
    outdir.mkdir(parents=True, exist_ok=True)
    meta = {"Software": None, "Creation Time": None}  # stable bytes
    paths = []
    ps_max = max(res["config"]["p_strict_sweep"])

    fig, ax = plt.subplots(figsize=(7.5, 3.6), dpi=150)
    _lines(ax, res, "curve_broken_mean", ps_max)
    _axes(ax, f"Broken connections, mean of {res['seeds']} seeds, p_strict={ps_max} (B and C stay at 0)",
          "broken connections")
    fig.tight_layout(); p = outdir / "broken_over_time.png"; fig.savefig(p, metadata=meta); plt.close(fig); paths.append(p)

    fig, ax = plt.subplots(figsize=(7.5, 3.6), dpi=150)
    _lines(ax, res, "curve_exposure_mean", ps_max)
    _axes(ax, f"Positive exposure remaining (true), mean of {res['seeds']} seeds, p_strict={ps_max}",
          "Σ max(0, x+y−z) asset-years")
    fig.tight_layout(); p = outdir / "exposure_remaining.png"; fig.savefig(p, metadata=meta); plt.close(fig); paths.append(p)

    fig, ax = plt.subplots(figsize=(7.5, 3.6), dpi=150)
    sweep = res["config"]["p_strict_sweep"]
    conds = res["config"]["conditions"]
    w = 0.26
    for i, c in enumerate(conds):
        means = [res["groups"][f"{c}|p_strict={ps}"]["false_done"]["mean"] for ps in sweep]
        sds = [res["groups"][f"{c}|p_strict={ps}"]["false_done"]["sd"] for ps in sweep]
        xs = [j + (i - 1) * (w + 0.02) for j in range(len(sweep))]
        ax.bar(xs, means, width=w, color=COLORS[c], label=NAMES[c], yerr=sds, ecolor=INK2, capsize=2,
               edgecolor="white", linewidth=1)
        for x, m in zip(xs, means):
            ax.annotate(f"{m:.1f}", (x, m), xytext=(0, 3), textcoords="offset points", ha="center",
                        fontsize=7, color=INK)
    ax.set_xticks(range(len(sweep)), [f"p_strict={ps}" for ps in sweep])
    _axes(ax, f"False 'done' reports per trial (done, but still classical) — mean ± sd, {res['seeds']} seeds",
          "false-done reports", "")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(); p = outdir / "false_done.png"; fig.savefig(p, metadata=meta); plt.close(fig); paths.append(p)

    fig, ax = plt.subplots(figsize=(7.5, 3.8), dpi=150)
    singles = [r for r in q3["counterfactual"] if not r.get("coupled")]
    deg = {d["task"]: d["degree"] for d in q3["degree"]}
    singles = sorted(singles, key=lambda r: (-deg.get(r["label"], 0), r["label"]))
    ys = list(range(len(singles)))[::-1]
    ax.barh(ys, [r["removed"] for r in singles], color=COLORS["A"], height=0.55, edgecolor="white")
    ax.set_yticks(ys, [f"{r['label']}  (degree {deg.get(r['label'], 0)})" for r in singles], fontsize=8)
    for y, r in zip(ys, singles):
        ax.annotate(f"{r['removed']:.2f}y", (r["removed"], y), xytext=(4, 0), textcoords="offset points",
                    va="center", fontsize=8, color=INK)
    _axes(ax, f"Exposure removed per single upgrade vs naive degree (z={q3['z_year']})",
          "", "exposure removed (asset-years)")
    ax.grid(axis="x", color=GRID, linewidth=0.8); ax.grid(axis="y", visible=False)
    fig.tight_layout(); p = outdir / "degree_vs_counterfactual.png"; fig.savefig(p, metadata=meta); plt.close(fig); paths.append(p)
    return paths


def main(config: Path = ROOT / "experiments" / "config.yaml", out: Path = ROOT / "results", seeds: int | None = None):
    cfg = yaml.safe_load(Path(config).read_text())
    res, q3 = run_all(cfg, seeds=seeds)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "experiment.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    figs = figures(res, q3, out / "figures")
    text = "\n".join(headline(res))
    print(text)
    print(f"wrote {out / 'experiment.json'} and {len(figs)} figures in {out / 'figures'}")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "experiments" / "config.yaml"))
    ap.add_argument("--out", default=str(ROOT / "results"))
    ap.add_argument("--seeds", type=int, default=None)
    a = ap.parse_args()
    main(Path(a.config), Path(a.out), a.seeds)
