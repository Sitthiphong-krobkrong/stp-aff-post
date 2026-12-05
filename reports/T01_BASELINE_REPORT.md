# T01 Baseline — 2026-12-05

**Status: Partially Completed.** T01-A now measures one controlled offline product run; T01-B live discovery and offer verification remain pending. The earlier historical baseline below is retained for comparison. No Shopee/Playwright access, workflow source-code change or Facebook publishing occurred in T01-A.

## 1. Current Workflow

`scripts/pipeline.py status` reads handoffs, candidate/package folders and the SQLite pool. Product discovery uses saved DB/research data or an authenticated Shopee Affiliate session in the background. `scripts/run_scrape.py --import` imports captured product JSON; `pipeline.py prepare` deduplicates and ranks DB leads, creates a template caption and Sub ID fields, downloads reference images into `01-scrapes`, checks links, and writes a handoff requiring manual verification. Offer, variant, social commission, exact listing image and affiliate redirect must be verified before generation. `scripts/gen_images.py` prepares four prompts; the agent calls Codex `image_gen` for Hero, then three images in parallel using the resized reference. QA, preview, callouts and package assembly follow. STP alone schedules and checks Facebook posts.

The CLI caption and prompt builders use templates and make **zero AI calls**. Live discovery, factual content review and image generation happen in the agent/browser/tool layer; the repository does not record their text-model usage per product.

## 2. Token Usage Baseline

| Evidence scope | Input tokens | Cached input tokens | Output tokens | Text AI calls | Image calls | Retries | Execution time | QA result |
| --- | ---: | ---: | ---: | --- | ---: | ---: | --- | --- |
| Codex session `01a2416b-6622-7b03-ae21-5112a838d26a`, 2026-12-04 14:18:42–14:58:16 UTC; **multiple products and tasks** | 14,305,726 | 14,137,856 (included in input) | 48,989 | 124 distinct model usage records; provider request count unknown | Not a single-product count | Not separable by product | 39m 34s session wall time | Mixed outcomes; no session-wide pass rate |
| Kades item `41208544581`, image phase in that session | Unknown | Unknown | Unknown | Unknown | **4**: Hero 1, parallel 3 | **0 observed** image retries | Hero 21.4s; parallel batch 73.9s; 95.3s total tool execution | Existing four-image package records QA pass |
| Kades read-only prompt replay, 2026-12-05 | 0 | 0 | 0 | 0 | 0 | 0 | 0.000202s local prompt construction | Prompt construction only; no new content QA |

The session total is **not tokens per post**: it includes research, browser work and several products. The Codex log records text-model token usage, but no per-image token or billing usage. Image generation is therefore reported as calls and tool duration, separately from text tokens. Output tokens include reasoning output tokens in the log; reasoning is not added a second time. The Kades package is one historical QA-passed example, not a measured QA pass rate.

The earlier Kades read-only replay loaded its existing `product.json` and `original/ref-512.webp` and ran `build_all_prompts` for one product in memory. It produced four prompts of 755, 778, 778 and 778 characters. It wrote no files, called no AI tool and did not publish. This row is historical context, not the new T01-A image run.

### T01-A controlled offline run — Kades 41208544581

The run reused the saved product JSON and original/resized listing references. Preparation, source review and test-folder setup happened **before** the `start` counter. The start cumulative counter was 4,159,233 input, 4,056,832 cached input, 20,165 output and 54 model usage records; it includes earlier session activity and is excluded from the table. The four stage deltas below come from five captured `thread_token_usage` snapshots in the same Codex session, not from estimated prompt length.

| Measured stage window | Input | Cached input (included in input) | Output | Model usage records | Wall window |
| --- | ---: | ---: | ---: | ---: | ---: |
| Caption and four image prompts | 241,068 | 240,640 | 1,184 | 2 | 16.166 s |
| Hero generation and copy | 245,551 | 242,944 | 809 | 2 | 35.415 s |
| Close-up, Wide Angle, Context in parallel | 254,239 | 249,472 | 874 | 2 | 89.529 s |
| Visual QA, callouts and test package assembly | 2,376,059 | 2,358,144 | 4,565 | 17 | 109.541 s |
| **T01-A measured total** | **3,116,917** | **3,091,200** | **7,432** | **23** | **250.651 s** |

The 7,432 output tokens include 2,550 reasoning output tokens. Uncached input is 25,717 (input minus cached input). These are **Codex agent model counters for the measured offline window**, including tool orchestration and visual review; they are not a pure caption-only cost and do not expose the separate image generation service's token usage. A model usage record is not asserted to equal one provider API request. Preparation-only tokens cannot be isolated from earlier activity in the same session; the start snapshot cleanly excludes all pre-start activity from the measured total.

**Image usage, separate from Codex model counters:** 4 `image_gen` calls (Hero 1, then 3 in one parallel batch), 0 observed image retries, Hero tool 19.4 s, parallel batch tool 69.5 s. The tool exposed no image-token count or model version. The wall windows include agent work and counter capture in addition to tool execution. The generated four-image album passed offline visual QA (one of one test packages); live commercial QA remains pending. The T01-A instruction used Hero **and** resized listing reference for images 02–04. This differs from the standing repo rule that uses the resized listing reference alone, so future comparisons must keep reference inputs explicit.

Evidence: [counter snapshots](evidence/T01-A/counters.jsonl), [stage deltas](evidence/T01-A/stage_deltas.json), [image call timing](evidence/T01-A/image_calls.json), [test package manifest](evidence/T01-A/test_package_manifest.json), [QA preview](evidence/T01-A/combined-preview.jpg), and [test package text snapshot](evidence/T01-A/test-package/qa.md). The full 1254×1254 images remain in the local ignored `output/research/image-tests/T01-A-2026-12-05-kades/` test package, never in `ready-to-post/`. The committed compact preview is QA evidence only; it is not an album frame.

## 3. Token Hotspots

- The measured session has 124 model usage records and 14.3 million input tokens, of which 14.1 million were cached. Repeated context is visible in the cumulative usage; the log does not attribute it to individual files or steps.
- Agent-driven offer checks, product interpretation, caption review and QA are outside the CLI telemetry, so their per-product token cost cannot be isolated from this session.
- Four image calls are required for the Kades album. The image tool did not return token usage, and reference-image input must not be assigned a guessed token count.
- `build_gen_prompt` repeats the product name, category and shared album rules in each of four prompts. This is a potential context reuse opportunity, not a measured saving.
- In T01-A, the QA/test assembly window accounted for 2,376,059 of 3,116,917 measured input tokens (76.2%) and 17 of 23 model usage records. It includes visual inspection/tool outputs and cannot be assigned solely to the QA algorithm. Cached input was 3,091,200 of 3,116,917 (99.2%); cache use is observed, not a measured cost saving.

## 4. Potential Optimization Opportunities

For later tasks only: measure product-level stages, reduce repeated agent context where safe, structure browser extraction, and resume individual failed images. No workflow or image-quality optimization was applied in T01.

## 5. Changed Files

`reports/T01_BASELINE_REPORT.md`, the T01 checklist/status in `TOKEN_OPTIMIZATION_PLAN.md`, `reports/evidence/T01-A/` (counter snapshots, computed deltas, image call timing, manifest, compact QA preview, test package text snapshot), and a T01-A handoff note in shared `MEMORY.md`. The full image test package is local under ignored `output/research/image-tests/`. No workflow source code changed. Existing untracked `stp_picks.db` was left untouched.

## 6. Test Results and Reproduction

- `python3 scripts/pipeline.py status` succeeded; it reported 3 candidates for 2026-12-08, 7 ready packages, 30 DB pool products and 5 available products at the time of inspection.
- One-product read-only replay of `scripts.gen_images.build_all_prompts` succeeded with the Kades package and a present resized reference. Four prompts were produced, with no AI call or write.
- The historical Kades `image-generation.md` records Hero first, three parallel images, four selected outputs and QA. Matching Codex log tool calls and outputs show four successful `image_gen` invocations with no observed retry.
- To repeat the session-level text measurement, read `token_usage_record` entries in `/Users/stp/.codex/sessions/2026/12/04/rollout-2026-12-04T21-18-07-01a2416b-6622-7b03-ae21-5112a838d26a.jsonl` and take the final `thread_token_usage`; count distinct `response_id` values. Do **not** sum cumulative `event_msg.token_count` snapshots. Match `custom_tool_call` inputs containing `tools.image_gen__imagegen` to their `custom_tool_call_output` by `call_id` for image call counts and timing. Count each call inside `Promise.all` separately.
- For T01-A, subtract adjacent counters in `reports/evidence/T01-A/counters.jsonl` in stage order. `stage_deltas.json` preserves the resulting arithmetic and wall windows. The source log is `/Users/stp/.codex/sessions/2026/12/05/rollout-2026-12-05T19-01-24-01a24614-995d-7c42-9fde-6e904473d882.jsonl`. The manifest records SHA-256 hashes of all 17 local test files, including the four generated and four annotated frames.
- Offline package checks passed: 4 distinct square 1254×1254 annotated frames, full product in Hero, consistent room, exact 3 hashtags in both caption files, CTA last, four upload-order paths, two saved reference files, `publish_allowed=false`. Preview and callouts were visually inspected. No image regeneration retry was needed; three callout pointer positions were corrected in `post.json` and overlaid again without an AI call.

## 7. Blockers

T01-B remains blocked by background Affiliate browser session access. T01-A used historical product data only: offer, variant price, social-channel commission and affiliate redirect were **not verified live**. The offline experiment does not measure Product Discovery, Selection/Deduplication or Offer Verification, and its test package is not eligible for production scheduling. Image generation service token usage and exact provider request count are unavailable from the tool/log. The earlier multi-product session cannot be compared directly to this one-product offline window.

## 8. Recommended Next Step

Review the T01-A offline measurements and QA evidence on `refactor/token-optimization`. Resume T01-B only when a background Affiliate session is available; keep T01 partially completed and do not start T02–T08 before review.
