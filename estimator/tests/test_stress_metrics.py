"""Unit tests for stress-test metrics (Session 6)."""

from __future__ import annotations

from app.schemas.observation import TurnObservation
from app.sessions.models import ProjectMetadata
from evals.stress.metrics import (
    CostBudgetMetric,
    LatencyBudgetMetric,
    MemoryDriftMetric,
    SessionSnapshot,
)


def _observation(*, latency_ms: int = 1000, cost_usd: float = 0.001) -> TurnObservation:
    return TurnObservation(
        turn_index=1,
        session_id="test-session",
        enriched_transcript_chars=100,
        attachments_total_chars=0,
        messages_in_window=2,
        anchors_count=0,
        summary_chars=0,
        tokens_in=500,
        tokens_out=50,
        cost_usd=cost_usd,
        latency_ms=latency_ms,
        cache_hit_kind="none",
        last_resolved_tier="default",
    )


def test_latency_budget_passes_within_budget() -> None:
    metric = LatencyBudgetMetric(budget_ms=4000)
    result = metric.evaluate(_observation(latency_ms=3200))
    assert result.passed is True
    assert result.score == 1.0


def test_latency_budget_fails_over_budget() -> None:
    metric = LatencyBudgetMetric(budget_ms=4000)
    result = metric.evaluate(_observation(latency_ms=4001))
    assert result.passed is False
    assert result.score == 0.0


def test_latency_budget_boundary_is_pass() -> None:
    metric = LatencyBudgetMetric(budget_ms=4000)
    result = metric.evaluate(_observation(latency_ms=4000))
    assert result.passed is True


def test_cost_budget_fails_over_budget() -> None:
    metric = CostBudgetMetric(budget_usd=0.01)
    result = metric.evaluate(_observation(cost_usd=0.02))
    assert result.passed is False


def test_cost_budget_boundary_is_pass() -> None:
    metric = CostBudgetMetric(budget_usd=0.01)
    result = metric.evaluate(_observation(cost_usd=0.01))
    assert result.passed is True


def test_memory_drift_finds_fact_in_metadata() -> None:
    snapshot = SessionSnapshot(
        metadata=ProjectMetadata(project_name="Helios"),
    )
    result = MemoryDriftMetric("project name: Helios").evaluate(snapshot)
    assert result.passed is True


def test_memory_drift_missing_fact_fails() -> None:
    snapshot = SessionSnapshot(
        metadata=ProjectMetadata(project_name="Other"),
        summary="Unrelated conversation summary.",
    )
    result = MemoryDriftMetric("project name: Helios").evaluate(snapshot)
    assert result.passed is False


def test_memory_drift_finds_fact_in_summary_only() -> None:
    snapshot = SessionSnapshot(
        metadata=ProjectMetadata(),
        summary="Earlier turns agreed budget locked: 30000 EUR for Orion.",
    )
    metric = MemoryDriftMetric("budget locked: 30000 EUR", where=["summary"])
    result = metric.evaluate(snapshot)
    assert result.passed is True
