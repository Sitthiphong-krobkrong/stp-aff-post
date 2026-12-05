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

### T09-D (Codex model vs Python — structural QA+assembly phase only)

**Scope difference:** The T01-A Codex baseline covered structural checks, visual image inspection, and package assembly. The T09 Python path covers structural checks and assembly only. AI visual and semantic QA (product fidelity, scene, callout readability) remain separate gates not replaced by T09. These figures do not represent equivalent end-to-end QA.

| Metric | T01-A Codex baseline | T09 Python (structural+assembly) | Delta |
|--------|---------------------|----------------------------------|-------|
| Total input tokens | 2,376,059 | 0 | −100% (structural+assembly phase only) |
| Output tokens | 4,565 | 0 | −100% (structural+assembly phase only) |
| Model calls | 17 | 0 | −100% (structural+assembly phase only) |
| Wall-clock time | 109.541 s | 0.934 s | −99.1% (structural+assembly only; visual QA not timed) |

**Caveats:**
- For equivalent end-to-end QA (structural + visual + semantic), T09 still requires AI for visual/semantic review; total AI tokens are non-zero.
- Cross-model comparison: baseline is Codex, T09 path uses no AI; counts are not directly comparable across models.
- Reduction to zero for the structural phase is model-independent by construction.
- These figures do not represent overall workflow savings or subscription quota reduction.

### T09-E (Claude Code — same session delta measurement, structural+visual QA)

Both runs included structural checks and AI visual/semantic QA. Only the structural check method differed (AI vs Python).

| Metric | AI-driven QA (baseline) | Python structural + AI visual (T09) | Delta |
|--------|------------------------|-------------------------------------|-------|
| cache_creation_input_tokens | 35,964 | 20,313 | −43.5% |
| cache_read_input_tokens | 1,890,847 | 1,595,328 | −15.6% |
| output_tokens | 3,137 | 3,133 | −0.1% (unchanged) |
| Python QA time | N/A | 0.105 s | — |

Both runs: QA Pass, same acceptance criteria. Within-session measurement; both runs' cache_read includes accumulated session history. cache_creation delta (−43.5%) is the cleaner measure: structural text files no longer loaded into AI context. These percentages do not represent overall workflow or subscription quota savings.

---

## 6. Production Pilot Checklist

**Purpose:** guide first real-product run on `main` after merge. NOT to be executed on this branch.

```
Pre-merge
[ ] Squash or rebase 9 commits to a clean history (optional — owner decision)
[ ] Confirm tests pass on target Python version (3.15+)

Isolated pilot test (before first use in production flow)
  NOTE: PROTECTED_SOURCE gate blocks using ready-to-post or published packages as source.
  Use a qa-pending package (output/research/03-qa-pending/) or the existing T01-A fixture.

[ ] Copy a real qa-pending package to an isolated test directory:
      cp -r output/research/03-qa-pending/<package>/ \
            output/research/image-tests/pilot-<date>/
[ ] Run structural QA check-only on the copy:
      python scripts/pipeline.py qa \
        --source output/research/image-tests/pilot-<date>/ \
        --check-only
[ ] Confirm exit code 0 and `ok: true`; review near_duplicate_warnings if any
[ ] Negative test: corrupt one file in a second copy; confirm exit code 1 and
    failed_checks non-empty
[ ] Remove pilot copies after testing; the copies are non-publishable
    (publish_allowed=false, package_type=offline_test_only) and must not be
    promoted to ready-to-post

Production workflow integration
[ ] Run `pipeline.py qa --check-only` on each new package BEFORE AI visual QA
[ ] AI visual and semantic QA (product fidelity, scene, callout) proceeds only
    after structural QA pass; total QA = structural (Python) + visual (AI)
[ ] Record: elapsed_seconds, failed_checks, near_duplicate_warnings per run
[ ] If near_duplicate_warnings non-empty: review images manually; adjust
    --dhash-threshold only if false positives occur on real product images
[ ] `--output` (assembly) is for test packages only; production packages use
    the existing assemble/overlay/ready-to-post flow unchanged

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
