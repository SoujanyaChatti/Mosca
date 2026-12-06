"""Agent policies for the A/B/C experiment (rule-based, no LLM).

A — isolated:  a competent coding agent with full access to its own repos and no
                cross-service context. Works its own services' tasks in prerequisite
                order, applies the change, sometimes goes PQ-strict "to be safe", and
                declares done from local config.
B — graph-read: reads the graph before acting (peers/preflight). Never goes strict unless
                preflight says GO. Declares done only when the computed negotiation is PQ
                on every connection the task blocks. No claims, so agents can collide.
C — graph+txn:  B plus atomic claims of coupled pairs and `complete` gated in one
                transaction (refusal + rollback when the negotiation is not PQ).
"""
from __future__ import annotations

from dataclasses import dataclass, field

CONDITIONS = ("A", "B", "C")


@dataclass
class Work:
    tasks: list[str]
    remaining: int
    duration: int
    claimed: bool = False


@dataclass
class AgentState:
    id: str
    services: list[str]
    work: Work | None = None
    waiting: list[list[str]] = field(default_factory=list)   # applied, not yet declared done
    strict_since: dict[str, int] = field(default_factory=dict)  # service -> step strict was set (A)
