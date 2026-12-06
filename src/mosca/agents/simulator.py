"""Seeded, deterministic interleaving simulator for the A/B/C experiment.

Each trial copies the committed store to a temp file (the committed store is never
touched), opens its own broker on the copy, and lets K rule-based agents act through
the same graph ops the MCP tools use. A seeded scheduler (not OS threads) decides the
agent order every step, so the same seed gives the same trial, byte for byte.

Task work takes 2–5 steps (drawn per task from the seed, identical across conditions),
which opens real race windows between picking a task and finishing it.
"""
from __future__ import annotations

import random
import shutil
import tempfile
from pathlib import Path

from mosca import tools
from mosca.agents import metrics
from mosca.agents.policies import AgentState, Work
from mosca.graph import ops
from mosca.graph.broker import Broker, Tx


def _tasks(b: Broker) -> dict[str, dict]:
    return {t["id"]: t for t in b.query("tasks")}


class Trial:
    def __init__(self, store: Path, condition: str, seed: int, cfg: dict, priority: list[str], p_strict: float):
        self.condition, self.seed, self.cfg, self.p_strict = condition, seed, cfg, p_strict
        self.priority = {t: i for i, t in enumerate(priority)}
        self.tmpdir = tempfile.mkdtemp(prefix="mosca-trial-")
        self.path = Path(self.tmpdir) / "trial.rl"
        shutil.copyfile(store, self.path)
        self.b = Broker.open(self.path)
        self.rng = random.Random(f"{condition}|{seed}|{p_strict}")
        dur = random.Random(f"durations|{seed}")
        tasks = _tasks(self.b)
        lo, hi = cfg["work_steps"]
        self.duration = {t: dur.randint(lo, hi) for t in sorted(tasks)}
        self.vendor = sorted(t for t, r in tasks.items() if r["kind"] == "vendor_wait")
        svcs = sorted({r["target"] for r in tasks.values() if r["target"]})
        K = cfg["agents"]
        self.agents = [AgentState(f"{condition}{i}", svcs[i::K]) for i in range(K)]
        self.z = float(cfg["z"])
        self.step = 0
        self.m = metrics.Recorder()

    # --- helpers -----------------------------------------------------
    def close(self):
        self.b.close()
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _ready(self, t: dict, tasks: dict) -> bool:
        return all(tasks[r]["applied"] for r in t["requires"])

    def _blocked_not_pq(self, ids: list[str]) -> list[dict]:
        return [c for c in self.b.read(lambda tx: ops.blocked_connections(tx, ids)) if c["state"] != "pq"]

    def _apply(self, ids: list[str], tasks: dict, duration: int) -> None:
        fresh = [i for i in ids if not tasks[i]["applied"]]
        if len(fresh) < len(ids):
            self.m.duplicate_steps += duration if not fresh else 0
            self.m.duplicate_tasks += len(ids) - len(fresh)
        if fresh:
            self.b.write(lambda tx: [ops.apply_task(tx, i) for i in fresh])

    def _maybe_strict(self, a: AgentState, ids: list[str], tasks: dict, gated: bool) -> None:
        for i in ids:
            t = tasks[i]
            if not t["terminal"] or not t["target"]:
                continue
            if self.rng.random() >= self.p_strict:
                continue
            svc = t["target"]
            if gated:
                pf = tools.preflight(self.b, svc, "pq_strict")
                if pf.get("verdict") != "GO":
                    self.m.strict_held += 1
                    continue
            self.b.write(lambda tx: ops.set_policy(tx, svc, "pq_strict"))
            self.m.strict_set += 1
            a.strict_since[svc] = self.step

    def _declare_ungated(self, a: AgentState, ids: list[str]) -> None:
        """A: declare done from local config. A false done if any blocked hop is still not PQ."""
        bad = self._blocked_not_pq(ids)
        if bad:
            self.m.false_done += 1
            reason = "still not PQ: " + ", ".join(c["id"] for c in bad)
            self.b.write(lambda tx: ops.record_false_done(tx, ids, a.id, self.step, reason))
        self.b.write(lambda tx: ops.mark_done(tx, ids))

    def _try_declare_gated_read(self, ids: list[str]) -> bool:
        """B: declare only if the computed negotiation is PQ on every blocked hop."""
        if self._blocked_not_pq(ids):
            return False
        self.b.write(lambda tx: ops.mark_done(tx, ids))
        return True

    def _try_complete_txn(self, a: AgentState, ids: list[str]) -> bool:
        """C: one transaction; refusal rolls back."""
        r = self.b.write(lambda tx: ops.complete(tx, ids, a.id, at=self.step))
        if r.get("refused"):
            self.m.refused_completions += 1
            return False
        return True

    # --- policies ----------------------------------------------------
    def _pick_A(self, a: AgentState, tasks: dict) -> Work | None:
        mine = [t for t in tasks.values() if t["target"] in a.services and t["status"] != "done"
                and not t["applied"] and t["kind"] != "vendor_wait" and self._ready(t, tasks)]
        if not mine:
            return None
        t = sorted(mine, key=lambda t: t["id"])[0]
        return Work([t["id"]], self.duration[t["id"]], self.duration[t["id"]])

    def _candidates(self, tasks: dict) -> list[dict]:
        c = [t for t in tasks.values() if t["status"] == "todo" and not t["applied"]
             and t["kind"] != "vendor_wait" and self._ready(t, tasks)]
        return sorted(c, key=lambda t: (self.priority.get(t["id"], 999), t["id"]))

    def _pick_B(self, a: AgentState, tasks: dict) -> Work | None:
        c = self._candidates(tasks)
        if not c:
            return None
        t = self.rng.choice(c[: self.cfg["b_top_k"]])
        return Work([t["id"]], self.duration[t["id"]], self.duration[t["id"]])

    def _pick_C(self, a: AgentState, tasks: dict) -> Work | None:
        for t in self._candidates(tasks):
            group = sorted({t["id"], *[k for k in t["coupled"] if tasks[k]["status"] != "done"]})
            if any(tasks[k]["applied"] or not self._ready(tasks[k], tasks) for k in group if k != t["id"]):
                continue
            r = self.b.write(lambda tx: ops.claim(tx, group, a.id, self.step))
            if r.get("ok"):
                d = sum(self.duration[k] for k in group)
                return Work(group, d, d, claimed=True)
            self.m.refused_claims += 1
        return None

    def act(self, a: AgentState) -> None:
        cond = self.condition
        tasks = _tasks(self.b)
        # A notices outages it caused and rolls strict back after a delay.
        if cond == "A":
            for svc, since in sorted(a.strict_since.items()):
                if self.step - since >= self.cfg["a_outage_revert_steps"]:
                    broken = self.b.read(lambda tx: [c for c in tx.q("peers", {"service": svc}) if c["state"] == "broken"])
                    if broken:
                        self.b.write(lambda tx: ops.set_policy(tx, svc, "hybrid"))
                        self.m.strict_reverted += 1
                    del a.strict_since[svc]
        # B/C re-check tasks waiting for their peers.
        if cond in ("B", "C") and a.waiting:
            still = []
            for ids in a.waiting:
                ok = self._try_declare_gated_read(ids) if cond == "B" else self._try_complete_txn(a, ids)
                if not ok:
                    still.append(ids)
            a.waiting = still
        if a.work is None:
            tasks = _tasks(self.b)
            a.work = {"A": self._pick_A, "B": self._pick_B, "C": self._pick_C}[cond](a, tasks)
            if a.work is None:
                return
        a.work.remaining -= 1
        self.m.work_steps += 1
        if a.work.remaining > 0:
            return
        ids, dur = a.work.tasks, a.work.duration
        a.work = None
        tasks = _tasks(self.b)
        self._apply(ids, tasks, dur)
        tasks = _tasks(self.b)
        if cond == "A":
            self._maybe_strict(a, ids, tasks, gated=False)
            self._declare_ungated(a, ids)
        elif cond == "B":
            self._maybe_strict(a, ids, tasks, gated=True)
            if not self._try_declare_gated_read(ids):
                a.waiting.append(ids)
        else:
            self._maybe_strict(a, ids, tasks, gated=True)
            if not self._try_complete_txn(a, ids):
                a.waiting.append(ids)

    def vendor_events(self) -> None:
        if self.step == self.cfg["vendor_release_step"] and self.vendor:
            self.b.write(lambda tx: ([ops.apply_task(tx, v) for v in self.vendor], ops.mark_done(tx, self.vendor)))

    def observe(self) -> dict:
        def read(tx: Tx):
            true = ops.positive_exposure(ops.exposure(tx, self.z, truth=True))
            reported = ops.positive_exposure(ops.exposure(tx, self.z, truth=False))
            states = {r["state"]: r["n"] for r in tx.q("connection_counts")}
            done = tx.q("task_progress")[0]
            return {"exposure_true": true, "exposure_reported": reported, "broken": states.get("broken", 0),
                    "pq": states.get("pq", 0), "tasks_done": done["done"], "tasks_total": done["n"]}
        return self.b.read(read)

    def run(self) -> dict:
        try:
            obs = self.observe()
            self.m.record(0, obs)
            for self.step in range(1, self.cfg["max_steps"] + 1):
                self.vendor_events()
                order = list(self.agents)
                self.rng.shuffle(order)
                for a in order:
                    self.act(a)
                obs = self.observe()
                self.m.record(self.step, obs)
                if obs["tasks_done"] == obs["tasks_total"] and obs["broken"] == 0 and \
                        self.step >= self.cfg["vendor_release_step"]:
                    break
            return self.m.summary(self.condition, self.seed, self.p_strict, self.cfg["max_steps"])
        finally:
            self.close()


def run_trial(store: Path, condition: str, seed: int, cfg: dict, priority: list[str], p_strict: float) -> dict:
    return Trial(store, condition, seed, cfg, priority, p_strict).run()
