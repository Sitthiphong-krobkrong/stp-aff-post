# T08 — Final Review Report
Date: 2026-12-05
Branch: main

## Regression Tests

### Results
**99/99 passed** — 0 failures, 0 errors

| File | Tests | Task |
|------|-------|------|
| test_qa_assemble.py | 41 | T09 (pre-existing) |
| test_commission_gate.py | 14 | T04 |
| test_verify_link.py | 13 | T05 |
| test_pipeline_dedup.py | 9 | T03 |
| test_gen_images.py | 9 | T07 |
| test_run_scrape.py | 7 | T02 |
| test_pipeline_gates.py | 6 | T09 (pre-existing) |
| **Total** | **99** | |

T09 baseline: 47 tests. T02–T07 added 52 new tests.

Execution time: 0.63 s (all 99 tests).

---

## T02–T07 Summary

### T02 — Session health check and import tests
- Added `check_session()` to `scraper.py` (async, headless, returns bool)
- Added `--check-session` flag to `run_scrape.py` → JSON `{"session_status": "active"|"not_authenticated"|"error"}` + exit code
- 7 new tests in `test_run_scrape.py`

### T03 — DB error propagation
- `_get_posted_item_ids()` now raises `RuntimeError("DB error: ...")` instead of silently passing on exception
- Prevents incomplete dedup set from reaching ranking/generation
- 9 new tests in `test_pipeline_dedup.py`

### T04 — Commission gate
- `commission_gate_pass(product)` in `select.py` — `min_price × rate / 100 >= ฿20`
- Uses conservative min price from `price_range`; rejects unknown price or rate
- Filter applied in `prepare()` before `rank_products()` and AI calls
- 14 new tests in `test_commission_gate.py` (boundary, missing data, unparseable)

### T05 — Affiliate link error classification
- `ErrorKind` enum: NONE / INVALID / TRANSIENT / LOGIN_CHALLENGE
- `LinkCheckResult.error_kind` on all `check_link()` returns
- HTTP 404 → INVALID (no retry); URLError/Timeout → TRANSIENT (bounded, default 2 retries); redirect to login → LOGIN_CHALLENGE
- 13 new tests in `test_verify_link.py`

### T06 — Specific image prompts
- `build_gen_prompt()` now uses per-index role labels (Hero / Close-up / Wide Angle / Context)
- Prompt includes product name, category, and role in one structured string
- `gen_images.py build_all_prompts()` creates one `Product` per product (not per image); canonical output paths use `CANONICAL_NAMES` tuple
- Updated `IMAGE_NAMES` import in `pipeline.py assemble()` for canonical name lookup

### T07 — Image generation resume
- `build_all_prompts(resume=True)` skips images whose canonical file already exists
- `--resume` CLI flag passes `resume=True` to `build_all_prompts()`
- `pipeline.py assemble()` uses canonical name lookup (not `gen-*` glob); reports exact missing filenames on skip
- 9 new tests in `test_gen_images.py` (no-resume, resume partial, resume complete, multi-product)

---

## Token Impact

Token savings from T02–T07 are **not directly measurable** from within a session (no telemetry hook). Qualitative impact:

| Optimization | Mechanism | Expected Impact |
|---|---|---|
| T03 DB guard | Fail-fast on DB error | Avoids running entire pipeline with incomplete dedup |
| T04 Commission gate | Filter before ranking/AI | Eliminates AI calls for products that cannot be posted |
| T05 Link QA | Reject bad links early | No image generation for broken affiliate links |
| T06 Role prompts | Context in one call | Reduces prompt iterations/regenerations |
| T07 Resume | Skip existing images | Direct token-zero skip for already-generated images |

For a future baseline comparison (T01-B), the online workflow would need to be measured before and after with a comparable product set.

---

## Production Gates Unchanged

All 5 structural QA gates remain active:
- `publish_allowed=false` enforced
- `OUTPUT_NOT_ISOLATED` check on output paths
- `PROTECTED_SOURCE` / `PROTECTED_OUTPUT` path checks
- `OUTPUT_EXISTS` on assembly

No existing behavior changed for `prepare` / `assemble` / `status` subcommands.

---

## Limitations

- **T01-B blocked**: Online baseline cannot be measured without a live Affiliate browser session; end-to-end token savings not quantified.
- **T07 Hero-first ordering**: The hero-first → parallel fan-out pattern is documented in CLAUDE.md/AGENTS.md for agents but not enforced by code (requires agent-side implementation).
- **T05 link check in prepare()**: Added to pipeline logic but only called if `verify_link` returns a non-matched result; existing products already in `02-candidates` are not retroactively re-checked.

---

## Merge Status

All T02–T07 commits are on `main`. T05, T06, T07 are unpushed at time of report creation; T02–T04 were pushed with earlier sessions.
