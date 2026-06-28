"""Orchestrate CAG stress scenarios and write ``results.csv``.

Usage::

    uv run python -m evals.stress.run --http http://localhost:8000
    uv run python -m evals.stress.run --scenarios growing --attachment-sizes 0,5 \\
        --repeats 1 --turns 3 --output evals/stress/results.csv

Default transport is in-process ``TestClient`` (no external server). Pass
``--http`` to hit a running estimator — the path used for the live exercise.
"""

from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import httpx
from fastapi.testclient import TestClient

from app.dependencies import get_session_store
from app.main import app
from app.schemas.observation import TurnObservation
from app.sessions.models import ProjectMetadata
from app.sessions.store import SessionStore
from evals.stress.fixtures.build_pdfs import build_all, pdf_path
from evals.stress.metrics import (
    CostBudgetMetric,
    LatencyBudgetMetric,
    MemoryDriftMetric,
    SessionSnapshot,
)
from evals.stress.scenarios import StressScenario, StressTurn, load_scenarios, parse_scenario_names


_DEFAULT_OUTPUT = Path(__file__).resolve().parent / "results.csv"


@dataclass
class RunContext:
    scenario: str
    attachment_size_kb: int
    repeat: int


class StressClient(Protocol):
    def create_session(self) -> str: ...

    def post_turn(
        self,
        *,
        session_id: str,
        turn: StressTurn,
        scenario: StressScenario,
        attachment_size_kb: int,
    ) -> TurnObservation: ...

    def fetch_snapshot(self, session_id: str) -> SessionSnapshot: ...


def _estimate_form(turn: StressTurn, scenario: StressScenario) -> dict[str, str]:
    return {
        "transcript": turn.transcript,
        "project_type": scenario.project_type,
        "detail_level": scenario.detail_level,
        "output_format": scenario.output_format,
    }


def _attachment_files(size_kb: int) -> list[tuple[str, tuple[str, bytes, str]]] | None:
    if size_kb == 0:
        return None
    path = pdf_path(size_kb)
    if not path.is_file():
        build_all(path.parent)
    content = path.read_bytes()
    return [("attachments", (path.name, content, "application/pdf"))]


def _observation_from_session_payload(payload: dict[str, Any]) -> TurnObservation:
    last_turn = payload.get("last_turn")
    if not last_turn:
        raise RuntimeError("session response missing last_turn observation")
    return TurnObservation.model_validate(last_turn)


def _snapshot_from_session_payload(payload: dict[str, Any]) -> SessionSnapshot:
    return SessionSnapshot(
        metadata=ProjectMetadata.model_validate(payload["metadata"]),
        summary=payload.get("summary"),
        anchor_texts=tuple(payload.get("anchor_texts") or ()),
    )


def _memory_drift_score(snapshot: SessionSnapshot, facts: list[str]) -> tuple[float, bool]:
    tracked = [f for f in facts if f.strip()]
    if not tracked:
        return 1.0, True
    results = [MemoryDriftMetric(f).evaluate(snapshot) for f in tracked]
    score = sum(r.score for r in results) / len(results)
    return score, score == 1.0


def _csv_fieldnames() -> list[str]:
    obs_fields = list(TurnObservation.model_fields.keys())
    return [
        "scenario",
        "attachment_size_kb",
        "repeat",
        *obs_fields,
        "latency_budget",
        "cost_budget",
        "memory_drift",
    ]


def _evaluate_row(
    *,
    observation: TurnObservation,
    snapshot: SessionSnapshot,
    facts_before: list[str],
    latency_budget_ms: int,
    cost_budget_usd: float,
) -> dict[str, float]:
    latency = LatencyBudgetMetric(latency_budget_ms).evaluate(observation)
    cost = CostBudgetMetric(cost_budget_usd).evaluate(observation)
    drift_score, drift_passed = _memory_drift_score(snapshot, facts_before)
    return {
        "latency_budget": latency.score,
        "cost_budget": cost.score,
        "memory_drift": drift_score if drift_passed else drift_score,
    }


def _post_estimate(
    client: httpx.Client | TestClient,
    *,
    session_id: str,
    turn: StressTurn,
    scenario: StressScenario,
    attachment_size_kb: int,
) -> None:
    kwargs: dict[str, Any] = {"data": _estimate_form(turn, scenario)}
    files = _attachment_files(attachment_size_kb)
    if files:
        kwargs["files"] = files
    response = client.post(f"/sessions/{session_id}/estimate", **kwargs)
    response.raise_for_status()


class HttpStressClient:
    def __init__(self, base_url: str) -> None:
        self._client = httpx.Client(base_url=base_url, timeout=180.0)

    def close(self) -> None:
        self._client.close()

    def create_session(self) -> str:
        response = self._client.post("/sessions")
        response.raise_for_status()
        return response.json()["session_id"]

    def post_turn(
        self,
        *,
        session_id: str,
        turn: StressTurn,
        scenario: StressScenario,
        attachment_size_kb: int,
    ) -> TurnObservation:
        _post_estimate(
            self._client,
            session_id=session_id,
            turn=turn,
            scenario=scenario,
            attachment_size_kb=attachment_size_kb,
        )
        payload = self._client.get(f"/sessions/{session_id}")
        payload.raise_for_status()
        return _observation_from_session_payload(payload.json())

    def fetch_snapshot(self, session_id: str) -> SessionSnapshot:
        response = self._client.get(f"/sessions/{session_id}")
        response.raise_for_status()
        return _snapshot_from_session_payload(response.json())


class InProcessStressClient:
    def __init__(self, store: SessionStore) -> None:
        self._store = store
        self._client = TestClient(app)

    def close(self) -> None:
        self._client.close()

    def create_session(self) -> str:
        response = self._client.post("/sessions")
        response.raise_for_status()
        return response.json()["session_id"]

    def post_turn(
        self,
        *,
        session_id: str,
        turn: StressTurn,
        scenario: StressScenario,
        attachment_size_kb: int,
    ) -> TurnObservation:
        _post_estimate(
            self._client,
            session_id=session_id,
            turn=turn,
            scenario=scenario,
            attachment_size_kb=attachment_size_kb,
        )
        session = self._store.get_or_404(session_id)
        if session.last_turn_observation is None:
            raise RuntimeError("session missing last_turn_observation after estimate")
        return session.last_turn_observation

    def fetch_snapshot(self, session_id: str) -> SessionSnapshot:
        session = self._store.get_or_404(session_id)
        return SessionSnapshot.from_session(session)


def _parse_int_csv(raw: str) -> list[int]:
    return [int(part.strip()) for part in raw.split(",") if part.strip()]


def run_stress_pass(
    *,
    client: StressClient,
    scenarios: list[StressScenario],
    attachment_sizes_kb: list[int],
    repeats: int,
    turns: int,
    latency_budget_ms: int,
    cost_budget_usd: float,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    for scenario in scenarios:
        script = scenario.turns_up_to(turns)
        for size_kb in attachment_sizes_kb:
            for repeat in range(repeats):
                session_id = client.create_session()
                facts_so_far: list[str] = []
                ctx = RunContext(scenario=scenario.name, attachment_size_kb=size_kb, repeat=repeat)

                for turn in script:
                    try:
                        observation = client.post_turn(
                            session_id=session_id,
                            turn=turn,
                            scenario=scenario,
                            attachment_size_kb=size_kb,
                        )
                    except Exception as exc:  # noqa: BLE001
                        print(
                            f"ERROR {ctx.scenario} size={size_kb}K repeat={repeat} "
                            f"turn={turn.turn_index}: {type(exc).__name__}: {str(exc)[:200]}",
                            file=sys.stderr,
                        )
                        break

                    snapshot = client.fetch_snapshot(session_id)
                    metrics = _evaluate_row(
                        observation=observation,
                        snapshot=snapshot,
                        facts_before=list(facts_so_far),
                        latency_budget_ms=latency_budget_ms,
                        cost_budget_usd=cost_budget_usd,
                    )
                    if turn.fact.strip():
                        facts_so_far.append(turn.fact)

                    row = {
                        "scenario": ctx.scenario,
                        "attachment_size_kb": ctx.attachment_size_kb,
                        "repeat": ctx.repeat,
                        **observation.model_dump(),
                        **metrics,
                    }
                    rows.append(row)
                    print(
                        f"{ctx.scenario} size={size_kb}K repeat={repeat} "
                        f"turn={observation.turn_index} "
                        f"latency={observation.latency_ms}ms "
                        f"drift={metrics['memory_drift']:.2f}"
                    )

    return rows


def write_csv(rows: list[dict[str, Any]], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = _csv_fieldnames()
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--http", default=None, help="Base URL (e.g. http://localhost:8000)")
    parser.add_argument(
        "--scenarios",
        default=",".join(["growing", "pivot", "contradiction"]),
        help="Comma-separated scenario names",
    )
    parser.add_argument(
        "--attachment-sizes",
        default="0,5,20,50,100",
        help="Attachment sizes in KiB (0 = none)",
    )
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument(
        "--turns",
        type=int,
        default=20,
        help="Turns per scenario run (max 20 in the scripts)",
    )
    parser.add_argument("--output", type=Path, default=_DEFAULT_OUTPUT)
    parser.add_argument("--latency-budget-ms", type=int, default=4000)
    parser.add_argument("--cost-budget-usd", type=float, default=0.05)
    parser.add_argument(
        "--ensure-pdfs",
        action="store_true",
        help="Regenerate attach_*.pdf fixtures before running",
    )
    args = parser.parse_args()

    if args.ensure_pdfs or any(s > 0 for s in _parse_int_csv(args.attachment_sizes)):
        build_all()

    scenarios = load_scenarios(parse_scenario_names(args.scenarios))
    attachment_sizes = _parse_int_csv(args.attachment_sizes)

    eval_store = SessionStore(max_turns=6)
    app.dependency_overrides[get_session_store] = lambda: eval_store

    client: StressClient
    if args.http:
        client = HttpStressClient(args.http)
    else:
        client = InProcessStressClient(eval_store)

    try:
        rows = run_stress_pass(
            client=client,
            scenarios=scenarios,
            attachment_sizes_kb=attachment_sizes,
            repeats=args.repeats,
            turns=args.turns,
            latency_budget_ms=args.latency_budget_ms,
            cost_budget_usd=args.cost_budget_usd,
        )
    finally:
        client.close()
        app.dependency_overrides.pop(get_session_store, None)

    write_csv(rows, args.output)
    print(f"\nWrote {len(rows)} rows to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
