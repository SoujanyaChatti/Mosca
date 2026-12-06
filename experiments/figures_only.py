"""Re-draw figures from results/experiment.json without re-running trials."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT))
from experiments.run import figures, priority_order  # noqa: E402
from mosca.graph.schema import STORE  # noqa: E402
res = json.loads((ROOT / "results" / "experiment.json").read_text())
_, q3 = priority_order(STORE, res["config"]["z_year"])
print(figures(res, q3, ROOT / "results" / "figures"))
