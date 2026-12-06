"""Per-step and final metrics for one trial, plus aggregation across seeds."""
from __future__ import annotations

import statistics
from dataclasses import dataclass, field


@dataclass
class Recorder:
    series: list[dict] = field(default_factory=list)
    false_done: int = 0
    refused_completions: int = 0
    refused_claims: int = 0
    duplicate_steps: int = 0
    duplicate_tasks: int = 0
    work_steps: int = 0
    strict_set: int = 0
    strict_held: int = 0
    strict_reverted: int = 0

    def record(self, step: int, obs: dict) -> None:
        self.series.append({"step": step, **obs})

    def summary(self, condition: str, seed: int, p_strict: float, max_steps: int) -> dict:
        broken = [s["broken"] for s in self.series]
        exp = [s["exposure_true"] for s in self.series]
        zero = next((s["step"] for s in self.series if s["exposure_true"] == 0), None)
        all_done = next((s["step"] for s in self.series if s["tasks_done"] == s["tasks_total"]), None)
        # pad to fixed length so curves average cleanly
        last = self.series[-1]
        padded = self.series + [{**last, "step": i} for i in range(last["step"] + 1, max_steps + 1)]
        return {
            "condition": condition, "seed": seed, "p_strict": p_strict,
            "broken_peak": max(broken), "broken_integral": sum(s["broken"] for s in padded),
            "false_done": self.false_done, "refused_completions": self.refused_completions,
            "refused_claims": self.refused_claims, "duplicate_steps": self.duplicate_steps,
            "duplicate_tasks": self.duplicate_tasks, "work_steps": self.work_steps,
            "strict_set": self.strict_set, "strict_held": self.strict_held, "strict_reverted": self.strict_reverted,
            "exposure_initial": exp[0], "exposure_final": exp[-1],
            "exposure_integral": round(sum(s["exposure_true"] for s in padded), 6),
            "steps_to_zero_exposure": zero, "steps_to_all_done": all_done,
            "curve_broken": [s["broken"] for s in padded],
            "curve_exposure": [s["exposure_true"] for s in padded],
        }


SCALARS = ["broken_peak", "broken_integral", "false_done", "refused_completions", "refused_claims",
           "duplicate_steps", "duplicate_tasks", "work_steps", "strict_set", "strict_held", "strict_reverted",
           "exposure_final", "exposure_integral",
           "steps_to_zero_exposure", "steps_to_all_done"]


def aggregate(trials: list[dict]) -> dict:
    out = {"n": len(trials)}
    for k in SCALARS:
        vals = [t[k] for t in trials if t[k] is not None]
        missing = len(trials) - len(vals)
        out[k] = {"mean": round(statistics.fmean(vals), 4) if vals else None,
                  "sd": round(statistics.stdev(vals), 4) if len(vals) > 1 else 0.0,
                  "missing": missing}
    for k in ("curve_broken", "curve_exposure"):
        curves = [t[k] for t in trials]
        out[k + "_mean"] = [round(statistics.fmean(c[i] for c in curves), 4) for i in range(len(curves[0]))]
    return out
