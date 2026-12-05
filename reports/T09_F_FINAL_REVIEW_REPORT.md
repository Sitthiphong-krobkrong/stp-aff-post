# T09-F — Final Technical Review and Merge Readiness

**Date:** 2026-12-05
**Branch:** `refactor/token-optimization`
**Model:** claude-sonnet-4-6
**Status:** Review complete — READY FOR MERGE

---

## 1. Code Review Findings

### Scope reviewed

Branch is 9 commits ahead of `main`. 25 files changed: +2,310 / -1 lines.

| Commit | Description |
|--------|-------------|
| docs: add token optimization implementation plan | TOKEN_OPTIMIZATION_PLAN.md |
| docs: record partial T01 historical token baseline | T01_BASELINE_REPORT.md |
| docs: measure T01-A offline token baseline | T01_BASELINE_REPORT.md update |
| Prioritize deterministic QA and package assembly | TOKEN_OPTIMIZATION_PLAN.md priority update |
| feat: add deterministic offline QA assembly for T09 | qa_assemble.py, pipeline.py, tests, reports |
| (T09-B through T09-E) | Additional reports, test count increases, benchmark results |

### New files

| File | Lines | Assessment |
|------|-------|------------|
| `scripts/qa_assemble.py` | 417 | Clean; constants, helpers, validate, assemble, run, CLI — all scoped correctly |
| `tests/test_qa_assemble.py` | 461 | 34 tests; full positive/negative coverage; real fixture skipped when absent |
| `tests/test_pipeline_gates.py` | 6 tests | Thin smoke tests for pipeline entry points |
| `reports/T09_*.md` | — | Accurate; benchmarks cite raw values; caveats documented |
| `reports/evidence/T01-A/stage_deltas.json` | — | Codex T01-A baseline evidence; no credentials |

### Modified files

| File | Change |
|------|--------|
| `scripts/pipeline.py` | +80 lines: `run_qa()`, `qa` subcommand, lazy import of qa_assemble |
| `README.md` | Architecture + Tech Stack sections added |
| `WORKFLOW.md` | Optimized Workflow flowchart, Responsibility Matrix, Production Gates, Feature Status |
| `TOKEN_OPTIMIZATION_PLAN.md` | T09–T09-E checklists with status and measured results |
| `AGENTS.md` | Step 5 (structural QA) added (this review) |
| `CLAUDE.md` | Step 5 (structural QA) added, HM REVIEW renumbered (this review) |

### No defects found in this review

No new defects found. Three defects from T09-C (now closed):
1. **Duplicate `result` dict in `run()`** — fixed in T09-C.
2. **`test_json_output_parseable_when_ok` uniform image false assertion** — fixed in T09-C.
3. **Misleading test name `test_dhash_completely_different_images_high_distance`** — renamed in T09-C.

---

## 2. Regression Test Results

```
tests/test_pipeline_gates.py  ......    6 / 6
tests/test_qa_assemble.py     ..........  34 / 34
Total: 40 passed, 0 failed — 0.83 s
```

All 40 tests pass on `refactor/token-optimization` branch as of this review.

---

## 3. Backward Compatibility

| Test | Result |
|------|--------|
| `prepare` subcommand does not import qa_assemble | PASS |
| `assemble` subcommand does not import qa_assemble | PASS |
| `status` subcommand does not import qa_assemble | PASS |
| qa_assemble importable as Python module (`from scripts.qa_assemble import run`) | PASS |
| qa_assemble CLI entry point (`python scripts/qa_assemble.py --help`) | PASS |
| pipeline.py existing subcommands unaffected | PASS |

Lazy import in `run_qa()` confirmed: qa_assemble (and PIL) load only when `pipeline.py qa` is explicitly called.

---

## 4. Production Safety Verification

All five safety gates confirmed by code inspection (`qa_assemble.py` lines 313–381):

| Gate | Mechanism | Verified |
|------|-----------|---------|
| Cannot publish offline packages | `publish_allowed: false` hardcoded in all result paths | YES |
| Cannot write to ready-to-post | `OUTPUT_NOT_ISOLATED`: output must be under `output/research/image-tests` | YES |
| Cannot write to published | `PROTECTED_OUTPUT` check on `output/published` | YES |
| Cannot read from production paths | `PROTECTED_SOURCE` check on `output/ready-to-post` and `output/published` | YES |
| Cannot overwrite existing packages | `FileExistsError` if output path exists before `staging.rename(output)` | YES |

Additional: `mode: "offline_test"` in all outputs; `package_type: "offline_test_only"` in assembled packages.

Existing production gates (overlay, combined_preview, publishing gates) are **untouched**. `qa_assemble.py` calls `overlay_package` and `build_grid` as read-only helpers; it does not modify any production path.

---

## 5. Benchmark Summary

### T09-D (Codex model vs Python — QA+assembly phase)

| Metric | T01-A Codex baseline | T09 (Python) | Delta |
|--------|---------------------|--------------|-------|
| Total input tokens | 2,376,059 | 0 | −100% |
| Output tokens | 4,565 | 0 | −100% |
| Model calls | 17 | 0 | −100% |
| Wall-clock time | 109.541 s | 0.934 s | −99.1% |

Caveat: Codex vs Python comparison; models not equivalent. Reduction to zero is model-independent.

### T09-E (Claude Code — same session delta measurement)

| Metric | AI-driven QA | Python structural + AI visual | Delta |
|--------|-------------|-------------------------------|-------|
| cache_creation_input_tokens | 35,964 | 20,313 | −43.5% |
| cache_read_input_tokens | 1,890,847 | 1,595,328 | −15.6% |
| output_tokens | 3,137 | 3,133 | −0.1% |
| Python QA time | N/A | 0.105 s | — |

Both QA runs: Pass. Within-session measurement; image tokens dominate cache_read; cache_creation delta is the cleaner measure.

---

## 6. Production Pilot Checklist

**Purpose:** guide first real-product run on `main` after merge. NOT to be executed on this branch.

```
Pre-merge
[ ] Squash or rebase 9 commits to a clean history (optional — owner decision)
[ ] Confirm tests pass on target Python version (3.15+)

Before first production use
[ ] Run `python scripts/pipeline.py qa --source <real-package> --check-only`
    on a real ready-to-post package to confirm no false positives
[ ] Confirm exit code 0 and `ok: true` before proceeding to AI visual QA
[ ] Confirm exit code 1 and failed_checks when a file is missing/corrupt

First production package
[ ] Run structural QA (check-only) BEFORE AI visual QA
[ ] Record: elapsed_seconds, failed_checks, near_duplicate_warnings
[ ] If near_duplicate_warnings non-empty: review images manually; adjust
    --dhash-threshold only if false positives occur in real images
[ ] If PROTECTED_SOURCE error: package is in ready-to-post or published
    — do not use qa subcommand on production packages
[ ] AI visual QA proceeds only after structural QA pass
[ ] Package assembly (`--output`) only needed for test packages;
    production packages go through the existing assemble/overlay flow

Post-merge monitoring
[ ] No regressions in existing pipeline subcommands (prepare, assemble, status)
[ ] T01-B online baseline: unblock when Affiliate browser session accessible
[ ] T02–T08: not started; plan separately
```

---

## 7. Limitations and Remaining Blockers

- **Within-session token measurement:** T09-E delta method is the closest achievable in a single session; isolated per-run sessions would give cleaner separation.
- **T01-B:** blocked by Affiliate browser session access. Online baseline (product discovery, selection, offer verification) not measured.
- **T02–T08:** not started per explicit plan constraint.
- **dHash uniform images:** solid-color images all hash to 0; near-duplicate warnings trigger for such fixtures. Acknowledged and documented in test `test_dhash_uniform_images_always_hash_to_zero`.
- **No production package modified.** No image generated. No Shopee or Facebook access in this branch.

---

## 8. Merge Readiness

**READY FOR MERGE**

| Criterion | Status |
|-----------|--------|
| 40/40 tests pass | YES |
| No new defects | YES |
| Backward compatible | YES |
| Production safety gates verified | YES |
| Documentation updated (README, WORKFLOW, AGENTS, CLAUDE) | YES |
| Benchmark results recorded with caveats | YES |
| Production pilot checklist prepared | YES |
| No production paths modified | YES |
| No secrets in commits | YES |
