# T01 Baseline — 2026-12-05

**Status: Partially Completed.** This is a historical session/package baseline. Text token usage per product remains **Pending**. No fresh Affiliate session, source-code change, image regeneration or publishing was part of this run.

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

The Kades replay loaded its existing `product.json` and `original/ref-512.webp` and ran `build_all_prompts` for one product in memory. It produced four prompts of 755, 778, 778 and 778 characters. It wrote no files, called no AI tool and did not publish. This is a local code-path check, not an end-to-end live workload measurement.

## 3. Token Hotspots

- The measured session has 124 model usage records and 14.3 million input tokens, of which 14.1 million were cached. Repeated context is visible in the cumulative usage; the log does not attribute it to individual files or steps.
- Agent-driven offer checks, product interpretation, caption review and QA are outside the CLI telemetry, so their per-product token cost cannot be isolated from this session.
- Four image calls are required for the Kades album. The image tool did not return token usage, and reference-image input must not be assigned a guessed token count.
- `build_gen_prompt` repeats the product name, category and shared album rules in each of four prompts. This is a potential context reuse opportunity, not a measured saving.

## 4. Potential Optimization Opportunities

For later tasks only: measure product-level stages, reduce repeated agent context where safe, structure browser extraction, and resume individual failed images. No workflow or image-quality optimization was applied in T01.

## 5. Changed Files

`reports/T01_BASELINE_REPORT.md` and the T01 checklist/status in `TOKEN_OPTIMIZATION_PLAN.md`. No source code changed. Existing untracked `stp_picks.db` was left untouched.

## 6. Test Results and Reproduction

- `python3 scripts/pipeline.py status` succeeded; it reported 3 candidates for 2026-12-08, 7 ready packages, 30 DB pool products and 5 available products at the time of inspection.
- One-product read-only replay of `scripts.gen_images.build_all_prompts` succeeded with the Kades package and a present resized reference. Four prompts were produced, with no AI call or write.
- The historical Kades `image-generation.md` records Hero first, three parallel images, four selected outputs and QA. Matching Codex log tool calls and outputs show four successful `image_gen` invocations with no observed retry.
- To repeat the session-level text measurement, read `token_usage_record` entries in `/Users/stp/.codex/sessions/2026/12/04/rollout-2026-12-04T21-18-07-01a2416b-6622-7b03-ae21-5112a838d26a.jsonl` and take the final `thread_token_usage`; count distinct `response_id` values. Do **not** sum cumulative `event_msg.token_count` snapshots. Match `custom_tool_call` inputs containing `tools.image_gen__imagegen` to their `custom_tool_call_output` by `call_id` for image call counts and timing. Count each call inside `Promise.all` separately.

## 7. Blockers

Fresh offer/listing verification and a live end-to-end run were not attempted in this T01 scope. The saved Kades package permits a read-only replay and historical image measurement, but Codex session token counters cannot be attributed to Kades alone. Thus text tokens per product, per-product AI request count and comparable QA pass rate remain **Pending**. STP explicitly accepted committing this partial historical baseline without waiting for an Affiliate session.

## 8. Recommended Next Step

Review this partial T01 baseline on `refactor/token-optimization`. Measure a comparable full one-product run and text tokens per product when background Affiliate access and product-level telemetry are available. Keep the pending checklist item open; do not infer savings or start T02–T08 from this report.
