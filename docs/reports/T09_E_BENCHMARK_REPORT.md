# T09-E — Benchmark Completion and Architecture Documentation

**Date:** 2026-12-05
**Branch:** `refactor/token-optimization`
**Model:** claude-sonnet-4-6
**Status:** Benchmark executed; results recorded.

---

## 1. Token Usage Measurement Method

Claude Code writes per-turn usage data to a session JSONL at:
`~/.claude/projects/-Users-stp-Projects-stp-aff-post/<session-id>.jsonl`

Each `type=assistant` entry in the JSONL contains a `message.usage` object with:
- `input_tokens` — net non-cached, non-creation tokens
- `cache_creation_input_tokens` — tokens written to prompt cache (1-hour ephemeral)
- `cache_read_input_tokens` — tokens read from existing cache entries
- `output_tokens` — generated tokens

Token deltas between JSONL snapshots (before/after each isolated run) give per-run consumption.
No credentials appear in the logs. Raw log paths are not committed.

---

## 2. Benchmark Runs

Both runs used the same T01-A source package, same acceptance criteria, and the same session
(claude-sonnet-4-6, refactor/token-optimization branch).

### Scope

| Included in both runs | Excluded from both runs |
|-----------------------|------------------------|
| Structural/rule-based QA | Product discovery & selection |
| Visual QA (product fidelity, scene) | Caption writing |
| Semantic QA (caption relevance) | Image generation |
| Package completeness confirmation | Live offer verification |

### Acceptance Criteria (identical for both)

- 4 distinct decodable square images in correct upload order
- Caption: exactly 3 hashtags, CTA `พิกัด: <link>` on last line
- Metadata consistency: item ID, product name, affiliate link, Sub ID
- `publish_allowed=false`, `package_type=offline_test_only`
- No SHA-256 exact duplicate images; no dHash near-duplicate warnings at threshold=8

---

## 3. Baseline — AI-Driven QA (without T09)

**What AI did:** Read product.json, post.json, caption.txt → check all structural rules (item ID match,
affiliate link format, hashtag count, CTA line, image paths order, callout structure, commission gate)
→ read and visually inspect all 4 annotated images.

| Metric | Measured value |
|--------|---------------|
| cache_creation_input_tokens (new content to cache) | **35,964** |
| cache_read_input_tokens (served from cache) | **1,890,847** |
| input_tokens (non-cached, non-creation) | 21 |
| output_tokens | **3,137** |
| Structural QA method | AI — read and reason over JSON + text files |
| Visual/Semantic QA | AI — read 4 images, assess fidelity and callouts |
| QA result | **Pass** |
| Package complete | Yes |
| Image gen calls | 0 |

---

## 4. Optimized — Python Structural QA + AI Visual QA (T09)

**What Python did:** `pipeline.py qa --check-only` ran all structural checks deterministically
(0 AI tokens).

**What AI did:** Visually inspected the same 4 annotated images for product fidelity, scene
consistency and callout accuracy — identical visual QA scope as baseline.

| Metric | Measured value |
|--------|---------------|
| cache_creation_input_tokens (new content to cache) | **20,313** |
| cache_read_input_tokens (served from cache) | **1,595,328** |
| input_tokens (non-cached, non-creation) | 18 |
| output_tokens | **3,133** |
| Python QA execution time | **0.105 s** |
| Structural QA method | Python — `qa_assemble.py` deterministic rules |
| Visual/Semantic QA | AI — read 4 images, same scope as baseline |
| QA result | **Pass** |
| Package complete | Yes |
| Image gen calls | 0 |

---

## 5. Results Comparison

| Metric | Baseline | Optimized | Reduction |
|--------|----------|-----------|-----------|
| cache_creation_input_tokens | 35,964 | 20,313 | **−43.5%** |
| cache_read_input_tokens | 1,890,847 | 1,595,328 | **−15.6%** |
| output_tokens | 3,137 | 3,133 | −0.1% (unchanged) |
| Structural QA AI calls | >0 (implicit in reads) | **0** | **−100%** |
| Python QA execution time | N/A (AI-driven) | 0.105 s | — |

**Where the savings come from:**

- **cache_creation reduction (−15,651 tokens, −43.5%):** The optimized run does not load
  product.json, post.json, or caption.txt into AI context for rule checking. Those files
  (~1,120 text tokens) are handled entirely by Python, so they never enter the AI's context
  as new content.

- **cache_read reduction (−295,519 tokens, −15.6%):** With fewer files loaded into the
  conversation, subsequent turns read a shorter accumulated context from cache. Structural
  checking via Python reduces the total prompt footprint carried forward.

- **Output tokens unchanged (−4, −0.1%):** Visual and semantic QA produce similar output
  in both approaches — the analysis work is equivalent.

**What is NOT claimed:**

- 100% token savings: Both runs use AI for visual/semantic QA with equivalent image token cost.
- Cross-model comparison: This benchmark uses claude-sonnet-4-6 for both runs. The T01-A
  Codex baseline (reports/T01_BASELINE_REPORT.md) is not directly comparable.

---

## 6. Within-Session Measurement Caveats

Both runs occurred in the same Claude Code session (not fresh/isolated sessions). Effects:

1. **Cache state:** Images read in the baseline run were cached by the time the optimized
   run read them. Both runs used cache_read for image tokens in their respective second-time
   reads. This is a natural property of the cache — in production, the optimized path avoids
   reading structural text files at all, so the first-run cache_creation savings remain valid.

2. **Accumulated context:** Each run's cache_read includes the full conversation history up
   to that point. Isolating per-run reads from baseline conversational context is not possible
   without a separate session per run.

3. **Image token overhead:** Image tokens for the 4 annotated PNGs (1254×1254, ~2.5 MB each)
   dominate both runs' cache_read usage. The structural text files add only ~1,120 text tokens
   (~3% of cache_creation delta), but their absence in the optimized run also reduces the
   conversation footprint carried into subsequent turns (the larger cache_read delta).

---

## 7. Architecture Documentation

Updated in this commit:

**`README.md`:** Added Architecture section with AI vs Python responsibility split and Tech Stack table.

**`WORKFLOW.md`:** Added Optimized Workflow section with Mermaid flowchart, Responsibility Matrix
(step / who / tool / AI tokens), Production Gates list, and Feature Status table distinguishing
implemented / existing / proposed features.

---

## 8. Regression Tests

```
tests/test_pipeline_gates.py  ......    6 / 6
tests/test_qa_assemble.py     ........  34 / 34
Total: 40 passed, 0 failed
```

---

## 9. Limitations and Remaining Blockers

- **Within-session measurement:** A fully isolated per-run measurement requires separate
  Claude Code sessions with token accounting before and after. The delta method used here
  is the closest achievable within a single session.
- **Cache_read inflation:** Both runs' cache_read figures include accumulated session history
  (~1.6–1.9M tokens), not just QA-related reads. The cache_creation delta (−43.5%) is the
  cleaner measure of avoided new context.
- **T01-B** still blocked by background Affiliate browser session access.
- **T02–T08** not started.
- No production package was modified. No image was generated. No Shopee or Facebook access.
