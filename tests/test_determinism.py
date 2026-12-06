"""Same seed -> identical results; rebuild twice -> identical query outputs."""
import json

import yaml

from experiments.run import ROOT, run_all
from mosca.analysis import counterfactual, exposure
from mosca.graph.broker import Broker
from mosca.graph.schema import build


def test_experiment_same_seed_identical(store_copy):
    cfg = yaml.safe_load((ROOT / "experiments" / "config.yaml").read_text())
    cfg["p_strict_sweep"] = [0.5]
    a, _ = run_all(cfg, store=store_copy, seeds=2)
    b, _ = run_all(cfg, store=store_copy, seeds=2)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    g = a["groups"]
    assert g["A|p_strict=0.5"]["false_done"]["mean"] > 0
    assert g["C|p_strict=0.5"]["false_done"]["mean"] == 0 and g["C|p_strict=0.5"]["broken_peak"]["mean"] == 0


def test_rebuild_is_deterministic(tmp_path):
    outs = []
    for i in range(2):
        p = tmp_path / f"r{i}.rl"
        build(p)
        with Broker.open(p) as b:
            outs.append(json.dumps({"q1": exposure.report(b, 2033)["rows"], "q2": b.query("fallback"),
                                    "q3": counterfactual.rank(b, 2033)["counterfactual"], "tasks": b.query("tasks")},
                                   sort_keys=True, default=str))
    assert outs[0] == outs[1]
