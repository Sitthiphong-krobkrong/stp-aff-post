# T09 Token Benchmark Plan

**Status:** Benchmark executed — see `reports/T09_D_CLAUDE_BENCHMARK_REPORT.md`.

## Purpose

Compare token consumption between:

- **Baseline (original):** AI-driven QA and package assembly as measured in T01-A.
- **Optimized (T09):** Deterministic Python QA (`qa_assemble.py`) + package assembly, retaining semantic and visual QA for the same package.

The comparison uses the same T01-A inputs, acceptance criteria, and measurement methodology to isolate the effect of the T09 changes. Do not claim savings until both runs are executed and compared.

## Reference inputs (T01-A)

| Input | Value |
|-------|-------|
| Product | Kades กระดาษซับน้ำมัน (item ID in product.json) |
| Source package | `output/research/image-tests/T01-A-2026-12-05-kades/` |
| Generated images | 4 UGC images (01-hero, 02-close-up, 03-wide-angle, 04-context) at 1254×1254 |
| Listing reference | `original/listing-reference.webp` + `original/ref-512.webp` |
| Metadata | `product.json`, `post.json`, `caption.txt` |
| Acceptance | Same as T01-A: caption passes, 4 valid square images, correct order, no warnings at threshold=8 |

## Metrics to record

For each run, record all of the following:

| Metric | Description |
|--------|-------------|
| `total_input_tokens` | Sum of input tokens across all AI calls in the run |
| `cached_input_tokens` | Subset of input tokens served from prompt cache |
| `uncached_input_tokens` | `total_input_tokens - cached_input_tokens` |
| `output_tokens` | Sum of output tokens across all AI calls |
| `model_usage_records` | Count of individual model API calls (tool use, completions) |
| `execution_time_seconds` | Wall-clock time from start to QA-pass confirmation |
| `qa_result` | `pass` / `fail` / `warning` and specific failed/warned checks |
| `package_complete` | Whether all required files are present in the output package |
| `image_gen_calls` | Number of `image_gen` calls (Codex only) |
| `image_gen_retries` | Number of retries for image generation |

Record each metric for the QA and assembly phase only (after images are already generated) to isolate the T09 improvement scope. Also record the full-run total if available.

## Baseline values (T01-A — QA and assembly phase)

From `reports/T01_BASELINE_REPORT.md`:

| Metric | T01-A observed |
|--------|----------------|
| Total input tokens (QA+assembly phase) | See report §4 |
| Cached input tokens | 99.2% of total input was cached |
| Model usage records (QA+assembly) | 17 of 23 total |
| Execution time (QA+assembly) | See report §4 |
| QA result | Pass |
| Package complete | Yes |

Exact token counts are in the report. Reproduce from the same session log before comparing.

## Optimized run procedure (T09)

Execute against the same T01-A package:

```bash
# Check-only (validation only, no assembly)
time python scripts/pipeline.py qa \
  --source output/research/image-tests/T01-A-2026-12-05-kades \
  --check-only

# Full assembly (validation + assembly into isolated test package)
time python scripts/pipeline.py qa \
  --source output/research/image-tests/T01-A-2026-12-05-kades \
  --output output/research/image-tests/T09-benchmark-$(date +%Y%m%d-%H%M%S)
```

Expected: zero AI calls, zero tokens, QA pass, package complete.

Measure:
- `elapsed_seconds` from JSON output
- Wall-clock time from `time` command
- Confirm: `near_duplicate_warnings == []`, `failed_checks == []`, `ok == true`

## Comparison — measured results (T09-D)

Source: `reports/T09_D_CLAUDE_BENCHMARK_REPORT.md`

| Metric | Baseline (T01-A Codex) | Optimized (T09) | Delta |
|--------|----------------------|-----------------|-------|
| Total input tokens (QA+assembly) | 2,376,059 | **0** | −100% |
| Cached input tokens | 2,358,144 | **0** | −100% |
| Uncached input tokens | 17,915 | **0** | −100% |
| Output tokens | 4,565 | **0** | −100% |
| Model usage records | 17 | **0** | −100% |
| Execution time — full assembly | 109.541 s | 0.934 s | −99.1% |
| QA result | Pass | Pass | — |
| Package complete | Yes | Yes | — |

Scope: QA and assembly phase only; image generation excluded from both sides.
Baseline model: Codex. Optimized path: no AI model. Token counts not directly comparable across models; reduction to zero is model-independent.

## Comparability requirements

- Both runs use the same T01-A generated images and metadata (no new image generation).
- Both runs use the same acceptance criteria (four square images, correct order, caption valid, no live offer required).
- Record the model ID, context window, and any caching behavior differences.
- Do not adjust or summarize token counts; use raw values from session logs or API response metadata.
- If the baseline run was a different session than T01-A (re-measured), note the date, model, and any configuration differences.

## Limitations and caveats

- T09 eliminates AI calls for rule-based QA and assembly entirely. The token comparison will show 0 AI tokens for the optimized path; this is expected and correct.
- Semantic and visual QA (product fidelity, callout placement) remain human/AI gates and are not included in this benchmark scope.
- Cached vs uncached proportions depend on session history and prompt cache state. Compare uncached input tokens for a cache-independent measure.
- Image generation tokens are excluded from this benchmark (image gen runs before QA; T09 does not change that phase).
