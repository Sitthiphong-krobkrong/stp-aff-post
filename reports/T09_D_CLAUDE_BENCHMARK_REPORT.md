# T09-D — Claude Code Token Benchmark

**Date:** 2026-12-05
**Branch:** `refactor/token-optimization`
**Status:** Benchmark executed; results recorded.

---

## 1. Objective

Measure the actual token and execution-time impact of replacing AI-driven QA and package assembly (T01-A workflow) with the T09 deterministic Python path, using the same T01-A product package as input.

## 2. Scope

This benchmark covers the **QA and package assembly phase only** — the stage after the four generated images and product metadata already exist. It does not cover:
- Product discovery or selection
- Caption writing
- Image generation (image_gen calls, image tokens)
- Live offer / commission / affiliate link verification

**Semantic and visual QA** (product fidelity, scene quality, callout readability) remains outside the scope of T09 deterministic checks and outside this benchmark. Those checks remain human or AI gates.

## 3. Inputs — same for both runs

| Input | Value |
|-------|-------|
| Source package | `output/research/image-tests/T01-A-2026-12-05-kades/` |
| Product | Kades กระดาษซับน้ำมัน, item ID 41208544581 |
| Generated images | 4 UGC PNG at 1254×1254 (01-hero, 02-close-up, 03-wide-angle, 04-context) |
| Listing reference | `original/listing-reference.webp` + `original/ref-512.webp` |
| Metadata | `product.json`, `post.json`, `caption.txt`, `image-generation.md` |
| Live offer required | No (`--require-live` not set) |

Acceptance criteria for both runs:
- 4 distinct decodable square images in correct upload order
- Caption: exactly 3 hashtags, CTA `พิกัด: <link>` on last line
- Metadata consistency: item ID, product name, affiliate link, Sub ID
- `publish_allowed=false`, `package_type=offline_test_only`
- No SHA-256 exact duplicate images
- No near-duplicate warnings at dHash threshold=8

## 4. Baseline — T01-A AI-driven QA and assembly (Codex, 2026-12-05)

Source: `reports/evidence/T01-A/stage_deltas.json` (measured from Codex session `01a24614-995d-7c42-9fde-6e904473d882`).

| Metric | Value |
|--------|-------|
| Model | Codex (o4-mini or equivalent; model ID not separately recorded in Codex log) |
| Total input tokens | 2,376,059 |
| Cached input tokens | 2,358,144 |
| Uncached input tokens | 17,915 |
| Output tokens | 4,565 (incl. 1,565 reasoning output tokens) |
| Model usage records | 17 |
| Execution time (wall) | 109.541 s |
| QA result | Pass |
| Package complete | Yes |
| Image gen calls | 0 (images already existed; this stage does not regenerate) |

**What the baseline AI did in this phase:**
- Visually inspected 4 generated images (~2.5 MB each; image token usage not exposed by the tool)
- Read product.json, post.json, caption.txt, image-generation.md (~1,120 estimated text tokens)
- Checked caption rules, metadata consistency, callout positions
- Called `overlay_package` and `build_grid` via tool calls
- Wrote `post.json` with callout adjustments, assembled the package
- Captured thread token snapshots at stage boundaries

The 2,376,059 input tokens include repeated conversation context, tool schemas, visual inspection tool outputs, and the full session context accumulated before the QA stage. The uncached 17,915 tokens represent the net new context added during this phase.

**Measurement caveat:** This is Codex model data, not Claude model data. Token counts are not directly comparable across models. This data is used as the reference for AI-driven QA cost, not as Claude-equivalent numbers. A true Claude Code baseline for this phase cannot be measured from within the current session, since there is no mechanism to isolate and read this session's API response.usage metadata from tool call results.

## 5. Optimized — T09 deterministic Python QA and assembly (Claude Code, 2026-12-05)

Executed via `scripts/pipeline.py qa` using the same T01-A source package.

### 5a. Check-only (validation, no assembly)

Command: `pipeline.py qa --source output/research/image-tests/T01-A-2026-12-05-kades --check-only`

| Metric | Run 1 | Run 2 | Run 3 |
|--------|-------|-------|-------|
| elapsed_seconds (JSON) | 0.101 | 0.101 | 0.101 |
| wall time (shell `time`) | 0.252 s | — | — |

| Metric | Value |
|--------|-------|
| AI model | None — zero AI calls |
| Total input tokens | **0** |
| Cached input tokens | **0** |
| Uncached input tokens | **0** |
| Output tokens | **0** |
| Model usage records | **0** |
| Execution time | **0.101 s** (measured; 3-run average) |
| QA result | **Pass** (`ok=true`, `failed_checks=[]`) |
| Package complete | N/A (check-only; no output written) |
| near_duplicate_warnings | `[]` |
| Image gen calls | 0 |

### 5b. Full assembly (validation + package assembly)

Command: `pipeline.py qa --source output/research/image-tests/T01-A-2026-12-05-kades --output output/research/image-tests/T09D-benchmark`

| Metric | Run 1 | Run 2 | Run 3 |
|--------|-------|-------|-------|
| elapsed_seconds (JSON) | 0.935 | 0.931 | 0.935 |

| Metric | Value |
|--------|-------|
| AI model | None — zero AI calls |
| Total input tokens | **0** |
| Cached input tokens | **0** |
| Uncached input tokens | **0** |
| Output tokens | **0** |
| Model usage records | **0** |
| Execution time | **0.934 s** (3-run average) |
| QA result | **Pass** (`ok=true`, `failed_checks=[]`) |
| Package complete | **Yes** |
| near_duplicate_warnings | `[]` |
| Image gen calls | 0 |

**Assembled output verification:**
- 4 annotated frames in `annotated/` (01-hero, 02-close-up, 03-wide-angle, 04-context)
- `combined-preview.png` in `generated/`
- `post.json`: `publish_allowed=false`, `package_type=offline_test_only`, `status=deterministic_qa_pass_manual_review_pending`
- `image_paths` points to `annotated/` frames in correct order

## 6. Comparison

### Token usage (QA + assembly phase)

| Metric | Baseline (T01-A Codex) | Optimized (T09) | Reduction |
|--------|----------------------|-----------------|-----------|
| Total input tokens | 2,376,059 | **0** | **100%** |
| Cached input tokens | 2,358,144 | **0** | **100%** |
| Uncached input tokens | 17,915 | **0** | **100%** |
| Output tokens | 4,565 | **0** | **100%** |
| Model usage records | 17 | **0** | **100%** |

### Execution time

| Operation | Baseline (T01-A) | Optimized (T09) | Reduction |
|-----------|-----------------|-----------------|-----------|
| Check-only | Not separately measured | 0.101 s | — |
| Full assembly | 109.541 s | 0.934 s | **−99.1%** |

### Cross-model caveat

The baseline token counts are from the Codex model. Claude and Codex tokenize differently and charge differently. The 100% token reduction for T09 is factually correct regardless of which AI model performs the baseline: T09 uses zero AI calls, so the reduction from any non-zero baseline to zero is always 100%.

The execution time comparison (109.541 s → 0.934 s) is model-independent because it is wall-clock time.

## 7. Baseline context size analysis

To characterize what a Claude Code baseline would load (without fabricating token counts), the text files that a manual AI-driven QA would read were measured:

| File | Characters | Approximate tokens (chars ÷ 4) |
|------|-----------|-------------------------------|
| `product.json` | 1,296 | ~324 |
| `post.json` | 1,372 | ~343 |
| `caption.txt` | 279 | ~69 |
| `image-generation.md` | 1,534 | ~383 |
| **Total text** | **4,481** | **~1,120** |

Additional AI context not measured here:
- 4 generated images at 1254×1254 PNG (~2.5 MB each; Claude image token usage depends on detail mode and is not measured in this session)
- System prompt / CLAUDE.md rules / tool schemas
- Accumulated conversation history up to QA phase

The T01-A uncached input (17,915 tokens) is a Codex-measured proxy for the net new text context. Claude usage for the same task would differ but would be non-zero; T09 is zero.

## 8. Limitations

1. **No Claude Code token baseline.** Token usage metadata (`response.usage`) is not accessible from within a Claude Code session's tool call results. A true Claude Code baseline requires a separate API-instrumented run, which was not executed to avoid fabricating numbers or contaminating this session.

2. **Cross-model comparison.** The baseline is Codex; the optimized run is model-free. The token numbers are not directly comparable, but the direction (any non-zero to zero) and the wall-time reduction are valid.

3. **Visual and semantic QA not benchmarked.** T09 handles rule-based checks only. Product fidelity, scene quality, and callout placement remain human/AI gates outside this scope. A complete benchmark including those gates would require additional AI calls in both paths.

4. **Cache state not controlled.** The T01-A baseline had 99.2% cache hit rate due to prior session context. A fresh Claude Code baseline would have a lower cache hit rate and therefore higher uncached token cost, making T09's 0-token result relatively more valuable.

5. **Single product.** Results are from one T01-A product package. Other packages may have different file sizes and QA complexity, though the deterministic path is O(n files) with low per-file cost.

## 9. Conclusion

The T09 deterministic Python QA path eliminates AI token consumption and AI model calls entirely for the rule-based QA and package assembly phase. For the T01-A reference workload:

- **Token reduction:** 2,376,059 → 0 input tokens; 4,565 → 0 output tokens; 17 → 0 model calls (100% reduction in each metric, regardless of model)
- **Execution time:** 109.541 s → 0.934 s (−99.1%)
- **QA outcome:** Identical acceptance criteria satisfied (4 valid square images, correct order, caption rules, metadata consistency, `publish_allowed=false`)
- **Safety:** No production package modified; output isolated to `output/research/image-tests/T09D-benchmark/`

The token reduction is by construction: the optimized path makes no AI calls. What was verified here is that the deterministic checks are sufficient to satisfy the same acceptance criteria that the AI-driven approach satisfied in T01-A, and that the execution time is well below 1 second for validation and under 1 second for full assembly.

Semantic and visual QA remain AI gates and are not changed by T09.

## 10. Assembled evidence

| Artifact | Path |
|----------|------|
| T01-A stage deltas | `reports/evidence/T01-A/stage_deltas.json` |
| T01-A counter snapshots | `reports/evidence/T01-A/counters.jsonl` |
| T09D assembled benchmark output | `output/research/image-tests/T09D-benchmark/` (local, not committed) |
| Test suite (40 tests, all pass) | `tests/test_qa_assemble.py`, `tests/test_pipeline_gates.py` |
