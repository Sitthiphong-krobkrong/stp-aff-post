# T10 — Product Discovery & Workflow Optimization

Status: Planned | Updated: 2026-12-09 (ICT)
Baseline source: docs/02-workflow-optimization-plan.md and T01/T09 benchmark reports.

## Goal
ลดเวลา discovery และ affiliate link preparation ลด AI/browser tool calls โดยไม่ลดคุณภาพ content, visual QA หรือความถูกต้องของข้อมูลสินค้า

## Current state
- Multi-keyword/tab discovery: ~15 min; link modal for 7 items: ~28 min (reported estimates, not controlled benchmark).
- scripts/batch_link.py exists; integration and live reliability not yet verified.
- scripts/run_scrape.py primarily imports captured JSON; isolated headless SSO is unreliable.
- SQLite product pool exists. _load_pool() must retain latest snapshot rather than overwrite it with older batches.
- All proposed targets below require measurement; do not report them as achieved.

## Target architecture
```mermaid
flowchart TD
  A[Authorized background Shopee session] --> B[Batch discovery and normalization]
  B --> C[(SQLite product pool)]
  C --> D[Rank and select top 3]
  D --> E[Refresh selected offers and generate links]
  E --> F[Validate links and exact listing references]
  F --> G[Caption and image brief]
  F --> H[Image generation]
  G --> I[Visual and structural QA]
  H --> I
  I --> J[Ready to post]
  J --> K[STP manual Facebook scheduling]
```
Pipeline A: scheduled or on-demand discovery, proposed 1–2 runs/day; pool target 100–300 distinct items subject to authorized access and rate limits.
Pipeline B: on-demand selection; refresh selected offers before spending image tokens.
Pipeline C: Claude/Codex content generation; deterministic Python QA and assembly, plus visual/semantic QA.

## Implementation checklist
One task per commit; keep each change independently reviewable. Record evidence and status in this document or a linked report. Start with T10.1–T10.6; T10.10 is the release gate.

| ID | Priority | Task | Acceptance criteria |
|---|---|---|---|
| T10.1 | P0 | Baseline and timing instrumentation | Record wall-clock by stage, item counts, tool calls, retries, failures and text token usage separately from image calls. Record cold/warm session and sample size. |
| T10.2 | P0 | Session management | Verify authorized background session, bounded timeouts, explicit expired/blocked status, no visible browser without STP approval; never log or commit credentials. |
| T10.3 | P0 | Single-pass scraper | Collect configured categories/keywords in one controlled run, normalize and deduplicate real IDs; persist raw results; use condition-based waits and bounded pagination. Target <=3 min for agreed workload. |
| T10.4 | P0 | Incremental product pool | Latest snapshot wins; preserve history and timestamps; test duplicate IDs, stale snapshots, invalid records and corrupt dedup index; retain current scoring and eligibility gates. |
| T10.5 | P0 | Batch link integration | Integrate existing batch_link.py, declare dependencies, handle per-item errors/partial success, bounded retries, meaningful exit status, shared Sub ID helper; target <=1 min for 7 items. |
| T10.6 | P0 | Live offer and link validation | Refresh selected items' price, commission, availability and exact listing references; validate HTTPS, approved Shopee host, item identity, redirect and tracking fields. Block invalid or unverified items from ready-to-post; classify transient failures separately. |
| T10.7 | P1 | Combined-preview visual QA | Review 2x2 preview first; inspect individual full-resolution images when needed; retain fidelity, semantic and overlay checks. |
| T10.8 | P1 | Image brief template | Generate deterministic four-shot scaffold from product facts; preserve exact reference and provenance, agent fills product-specific details. |
| T10.9 | P2 | Cross-product image concurrency | Experiment with bounded concurrency; respect quotas/rate limits, preserve per-product dependency and quality; benchmark against sequential baseline; fallback if unreliable. |
| T10.10 | P0 | Regression and end-to-end benchmark | Run existing and new tests; compare same workloads before/after; report measured results, blockers, failed criteria and rollback notes. |

- [ ] T10.1 Baseline
- [ ] T10.2 Session
- [ ] T10.3 Scraper
- [ ] T10.4 Pool
- [ ] T10.5 Link integration
- [ ] T10.6 Live validation
- [ ] T10.7 Visual QA
- [ ] T10.8 Brief template
- [ ] T10.9 Concurrency experiment
- [ ] T10.10 Regression and benchmark

## KPI / proposed acceptance targets
| Metric | Target |
|---|---|
| Scraping | <=3 min for agreed discovery workload |
| Affiliate link generation | <=1 min / 7 items |
| Discovery + link generation | ~4 min versus reported ~43 min (~90.7% reduction); compare equivalent workloads |
| Ranking | <=5 s for agreed pool size |
| Structural QA / assembly | <=1 s per product (exclude visual/semantic QA) |
| Content production | <=8 min / 3 posts, 12 images, excluding full discovery and manual scheduling |
| Agent browser tool calls | >=80% reduction versus measured baseline |
| Link validation | 100% of ready packages pass required validation |

Benchmark cold and warm paths separately; report median and range over at least 3 comparable runs where feasible. If live access is blocked, label offline results separately and do not claim live acceptance. Keep safety/eligibility gates intact; historical data is not proof of a current offer.

## Out of scope
No database migration, full rewrite, new multi-agent framework, Facebook auto-publishing, scoring weight change, or reduction in image/QA quality. No bypass of authentication or access restrictions. Use supported or authorized interfaces only. No credentials in Git, logs or handoff artifacts.

## Release gate
All P0 tasks complete, regression suite passes, link checks and exact listing references validated, measured KPI report available, and STP retains manual publishing control. P1/P2 work must not block core discovery unless required for correctness. Preserve the existing workflow as fallback only when it meets the same validation gates.
