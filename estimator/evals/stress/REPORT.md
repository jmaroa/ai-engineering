# CAG Stress Test — Baseline Report

**Run:** `uv run python -m evals.stress.run --http http://localhost:8000 --scenarios growing,pivot,contradiction --attachment-sizes 0,5 --repeats 3 --turns 3 --output evals/stress/results.csv`

**Date:** 2026-06-27  
**Model:** gpt-4o-mini (conversational path, cache disabled)  
**Budgets under test:** latency ≤ 4000 ms, cost ≤ 0.05 USD/turn  
**Rows collected:** 35 / 54 planned (19 turns aborted with HTTP 502 — Instructor schema retries exhausted)

---

## 1. Summary table

P50/P95 latency, mean memory-drift score, and latency-budget pass rate per scenario × attachment size.  
`cost_usd` was 0.0 in all `turn_observed` events (wrapper telemetry gap); cache hit rate is 0% on the conversational path by design (`cache_hit_kind=none`).

| Scenario | Attach KB | N | P50 latency (ms) | P95 latency (ms) | Total cost USD | Cache hit rate | Mean memory drift |
|---|---:|---:|---:|---:|---:|---:|---:|
| growing | 0 | 8 | 3 320 | 11 707 | 0.00 | 0% | 1.00 |
| growing | 5 | 3 | 2 594 | 2 908 | 0.00 | 0% | 1.00 |
| pivot | 0 | 3 | 13 219 | 28 828 | 0.00 | 0% | 1.00 |
| pivot | 5 | 3 | 10 979 | 15 924 | 0.00 | 0% | 0.83 |
| contradiction | 0 | 9 | 2 438 | 15 654 | 0.00 | 0% | 0.83 |
| contradiction | 5 | 9 | 2 239 | 3 216 | 0.00 | 0% | 0.83 |

**Latency budget (4000 ms):** pass rate 62% (growing/0), 0% (pivot/0), 78% (contradiction/0).  
**Cost budget:** 100% pass (all `cost_usd=0` in telemetry).

---

## 2. Three curves (tables)

### 2a. Latency vs tokens_in (all scenarios, median per turn)

| Turn | Median tokens_in | Median latency_ms | P95 latency_ms |
|---:|---:|---:|---:|
| 1 | 4 170 | 2 150 | 15 885 |
| 2 | 5 976 | 2 730 | 13 372 |
| 3 | 14 515 | 2 976 | 17 999 |

Tokens_in roughly **3.5×** from turn 1 → 3; median latency stays ~2–3 s but **P95 spikes to 18–30 s** when Instructor re-prompts on schema validation (502 failures).

### 2b. Cumulative tokens_in vs turn (attachment 0 KB, median per scenario)

Proxy for cost curve while `cost_usd` telemetry is flat at 0.

| Turn | growing (cum.) | pivot (cum.) | contradiction (cum.) |
|---:|---:|---:|---:|
| 1 | 2 170 | 27 993 | 2 158 |
| 2 | 7 865 | 34 223 | 4 488 |
| 3 | 12 353 | 41 271 | 6 988 |

Pivot turn 1 alone injects **27 993 tokens_in** (first estimate with long assistant JSON in history on retries). Growing/contradiction stay under 7k cumulative at turn 3.

### 2c. Memory drift vs turn (mean score across repeats)

| Turn | growing | pivot | contradiction |
|---:|---:|---:|---:|
| 1 | 1.00 | 1.00 | 1.00 |
| 2 | 1.00 | 1.00 | 1.00 |
| 3 | 1.00 | 0.75 | 0.50 |

At turn 3, **contradiction** recalls only half of tracked facts (typically `budget locked: 30000 EUR` lost while `80000 EUR` or project name survives). **Growing** still recalls `project name: Helios` at 100% in this short window.

---

## 3. Reading (two paragraphs)

**Where it breaks:** With only three turns, the CAG does not yet show window/summary compression failure — `summary_chars` stayed 0 throughout. Degradation appears instead on two other axes: (1) **latency tail** — P95 exceeds the 4000 ms SLA on 22% of rows, driven by Instructor re-prompts when phase costs do not sum to `total_cost_eur` (502); pivot turn 1 hit **30.6 s** once. (2) **silent memory drift** — on turn 3, `MemoryDriftMetric` drops to **0.50** for `contradiction` and **0.75** for `pivot` even without compression, meaning contradictory or superseded facts are already partially lost in `ProjectMetadata`/summary. Hard failures (502) are easier to detect than drift; the latter would not trip schema-based CI.

**What dominates and when to prefer RAG:** In this baseline, **latency variance and schema retries** dominate short runs; **fact recall** dominates logical stress (`contradiction` > `pivot` > `growing`). A 5 KB attachment adds ~19k chars to the prompt but did not worsen latency vs 0 KB on median (turn 1 pivot: 30 s without PDF vs 2 s with PDF — variance from LLM retries, not attachment size). A case that would justify RAG: **turn 20 + 100 KB attachment + contradiction profile**, where context exceeds `MAX_ATTACHMENT_CHARS`, sliding window evicts turn-1 anchors, and metadata can no longer hold conflicting budgets — retrieval would fetch the authoritative clause instead of stuffing everything into prompt. Next step: extend `--turns` to 10–20 on a single scenario to observe `summary_chars > 0` and name-recall decay.

---

## 4. Run notes

- Several cells stopped early (502); re-run failed `(scenario, repeat)` pairs if ≥50 rows are required for submission.
- Memory drift uses case-insensitive substring match on `GET /sessions/{id}` snapshot (`metadata`, `summary`, `anchor_texts`).
- Full CSV: `evals/stress/results.csv`
