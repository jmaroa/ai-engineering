"""Stress-test metrics over turn observations and session snapshots.

These live beside ``evals/metrics.py`` (golden evals) because they depend on
``TurnObservation`` and session memory shape, not on ``EstimationResult``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.schemas.observation import TurnObservation
from app.sessions.models import ProjectMetadata
from evals.metrics import MetricResult

MemoryField = Literal["summary", "anchors", "metadata"]


@dataclass(frozen=True)
class SessionSnapshot:
    """Point-in-time session state for :class:`MemoryDriftMetric`.

    Populated from ``GET /sessions/{id}`` (plus summary/anchor text) after
    each turn in the stress runner.
    """

    metadata: ProjectMetadata
    summary: str | None = None
    anchor_texts: tuple[str, ...] = ()

    @classmethod
    def from_session(cls, session) -> SessionSnapshot:
        """Build from an in-process ``Session`` model."""
        return cls(
            metadata=session.metadata,
            summary=session.history.summary,
            anchor_texts=tuple(m.content for m in session.history.anchors),
        )


def _metadata_to_text(metadata: ProjectMetadata) -> str:
    parts: list[str] = []
    if metadata.project_name:
        parts.append(f"project name: {metadata.project_name}")
    if metadata.assumed_team_size is not None:
        parts.append(f"team size: {metadata.assumed_team_size}")
    if metadata.mentioned_technologies:
        parts.append("stack includes " + ", ".join(metadata.mentioned_technologies))
    if metadata.agreed_scope:
        parts.append(metadata.agreed_scope)
    return " ".join(parts)


class LatencyBudgetMetric:
    """1.0 if ``latency_ms`` ≤ ``budget_ms``; 0.0 otherwise."""

    name = "latency_budget"

    def __init__(self, budget_ms: int) -> None:
        if budget_ms < 0:
            raise ValueError("budget_ms must be >= 0")
        self.budget_ms = budget_ms

    def evaluate(self, observation: TurnObservation) -> MetricResult:
        passed = observation.latency_ms <= self.budget_ms
        score = 1.0 if passed else 0.0
        details = (
            f"latency_ms={observation.latency_ms} within budget {self.budget_ms}ms"
            if passed
            else f"latency_ms={observation.latency_ms} exceeds budget {self.budget_ms}ms"
        )
        return MetricResult(name=self.name, score=score, passed=passed, details=details)


class CostBudgetMetric:
    """1.0 if ``cost_usd`` ≤ ``budget_usd``; 0.0 otherwise."""

    name = "cost_budget"

    def __init__(self, budget_usd: float) -> None:
        if budget_usd < 0:
            raise ValueError("budget_usd must be >= 0")
        self.budget_usd = budget_usd

    def evaluate(self, observation: TurnObservation) -> MetricResult:
        passed = observation.cost_usd <= self.budget_usd
        score = 1.0 if passed else 0.0
        details = (
            f"cost_usd={observation.cost_usd} within budget {self.budget_usd}"
            if passed
            else f"cost_usd={observation.cost_usd} exceeds budget {self.budget_usd}"
        )
        return MetricResult(name=self.name, score=score, passed=passed, details=details)


class MemoryDriftMetric:
    """1.0 if ``fact`` appears in the session snapshot (case-insensitive).

    Searches ``summary``, ``anchor_texts`` and/or serialised ``metadata``
    depending on ``where``. Used to detect silent memory loss after
    compression: a fact declared at turn *k* should still be visible at
    turn *N* (with *N* > *k*).
    """

    name = "memory_drift"

    def __init__(
        self,
        fact: str,
        *,
        where: list[MemoryField] | None = None,
    ) -> None:
        if not fact.strip():
            raise ValueError("fact must be non-empty")
        self.fact = fact
        self.where = where or ["summary", "anchors", "metadata"]

    def evaluate(self, session_snapshot: SessionSnapshot) -> MetricResult:
        needle = self.fact.lower()
        haystacks: list[tuple[str, str]] = []

        if "summary" in self.where:
            haystacks.append(("summary", session_snapshot.summary or ""))
        if "anchors" in self.where:
            haystacks.append(("anchors", " ".join(session_snapshot.anchor_texts)))
        if "metadata" in self.where:
            haystacks.append(("metadata", _metadata_to_text(session_snapshot.metadata)))

        matched = [field for field, text in haystacks if needle in text.lower()]
        passed = bool(matched)
        score = 1.0 if passed else 0.0
        if passed:
            details = f"fact {self.fact!r} found in {matched}"
        else:
            searched = ", ".join(self.where)
            details = f"fact {self.fact!r} missing from {searched}"
        return MetricResult(name=self.name, score=score, passed=passed, details=details)
