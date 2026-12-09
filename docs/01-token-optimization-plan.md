# Token Optimization Plan

## Goal
ลด text token ต่อโพสต์ที่ผ่าน QA โดยไม่ลดคุณภาพภาพและเนื้อหา ลดงานซ้ำและการเรียก AI ที่ไม่จำเป็น โดยคง Hero + 3 parallel images และไม่แก้ main โดยตรง

## Status summary (2026-12-05)

| Task | Status |
|------|--------|
| T09 implementation and merge | **Completed** — merged to `main` (d0753a8) |
| T09 production pilot | **Completed** — BLOCKED; integration gaps found (see `reports/T09_P_PRODUCTION_PILOT_REPORT.md`) |
| T09-G production alignment | **Implemented — pending review** (branch `refactor/t09-production-alignment`) |
| T09 production integration | **Validated** — civago-cup migrated to new schema; structural QA PASS (0.129 s, 0 tokens) |
| T01-B online baseline | **Blocked (closed)** — Shopee server-side bot detection blocks headless; use bookmarklet → `--import` instead |
| T02–T07 optimizations | **Completed** — 52 new tests; 99/99 pass; see `reports/T08_FINAL_REVIEW_REPORT.md` |
| T08 final review | **Completed** — regression passed; report created; T05–T07 pending push |

---

### T09 — Deterministic QA and package assembly
Status: **Merged to main** (commit `d0753a8`, 2026-12-05; see `reports/T09_F_FINAL_REVIEW_REPORT.md`)
Goal: move rule-based checks and package assembly from agent loops to existing Python tooling, preserving visual QA and production gates.
- [x] Inspect existing QA, overlay and assembly scripts; reuse rather than duplicate.
- [x] Add a deterministic offline validation/assembly command with compact machine-readable results (pass/fail, error codes, failed checks, paths); nonzero exit on failure.
- [x] Validate exactly four distinct decodable square images, expected upload order (Hero, Close-up, Wide Angle, Context), required metadata/references, caption rules (three hashtags and CTA last), and file/path consistency using existing repository rules.
- [x] Automate existing callout rendering and preview/package assembly where deterministic; keep semantic callout placement and visual product fidelity, composition and readability under human/AI review.
- [x] Fail closed for missing inputs, invalid files or unverified live offer/commission/link; offline test output must stay isolated with publish_allowed=false. Do not weaken existing production gates.
- [x] Test with the existing T01-A Kades images and metadata; include negative tests (missing/duplicate/corrupt image, wrong order, invalid caption, unverified offer). Do not regenerate images or access Shopee.
- [x] Verify reruns are safe and do not overwrite production packages; preserve existing CLI compatibility and Hero + 3 parallel workflow.
- [x] Report test results, command examples, changed files, limitations and measured local execution time in reports/T09_QA_ASSEMBLY_REPORT.md; commit and push this branch, then stop for review.

#### T09-B — QA Hardening and Pipeline Integration
Status: **Implemented — pending review** (see `reports/T09_B_HARDENING_REPORT.md`)
- [x] Add perceptual dHash near-duplicate detection (manual PIL implementation; no new dependencies).
- [x] Near-duplicates reported as `near_duplicate_warnings` for visual review; not auto-rejected; threshold configurable via `--dhash-threshold` (default: 8 bits).
- [x] SHA-256 exact duplicate detection preserved unchanged.
- [x] Integrate `qa_assemble` into `pipeline.py` as explicit `qa` subcommand (opt-in); no default behavior changed.
- [x] `run_qa()` delegates entirely to `qa_assemble.run()`; production paths, gates, overlay, combine_preview, and publishing gates untouched.
- [x] 7 new dHash unit tests added; total 28 tests (6 pipeline gates + 22 qa_assemble) pass.
- [x] T01-A real images confirmed: no near-duplicate warnings at default threshold=8.
- [x] Measured execution time: check-only ~0.1 s, full assembly ~0.9 s.

#### T09-C — Validation Hardening and Benchmark Preparation
Status: **Implemented — pending review** (see `reports/T09_C_VALIDATION_REPORT.md`)
- [x] Add `_validate_threshold()` enforcing int in 0–64; raises `ValueError` from Python API, returns `INVALID_THRESHOLD` error from `run()`.
- [x] CLI `--dhash-threshold` validated by `_cli_threshold_type` in `qa_assemble.py` and `_qa_threshold_type` in `pipeline.py` (argparse exit 2 on invalid input).
- [x] `pipeline.py main()` lazy-imports `qa_assemble` only inside `qa` branch; `prepare`/`assemble`/`status` no longer pull in qa_assemble unnecessarily.
- [x] Fixed misleading test `test_dhash_completely_different_images_high_distance` → `test_dhash_uniform_images_always_hash_to_zero` with accurate docstring and assertions.
- [x] 12 new tests added (ThresholdValidationTests ×7, JsonOutputTests ×2, BackwardCompatTests ×3); total 40 tests all pass.
- [x] Reconciled test count: 6 pipeline gates + 34 qa_assemble = 40 total (T09-B report cited 28, which omitted new T09-C tests).
- [x] Token benchmark template prepared in `reports/T09_TOKEN_BENCHMARK_PLAN.md`; benchmark not yet executed.

#### T09-D — Claude Code Token Benchmark
Status: **Completed** (see `reports/T09_D_CLAUDE_BENCHMARK_REPORT.md`)
- [x] Executed optimized T09 benchmark on T01-A package; 3-run stable timing: check-only 0.101 s, full assembly 0.934 s.
- [x] Confirmed 0 AI tokens, 0 AI calls, 0 near-duplicate warnings for T09 path.
- [x] Assembled package verified: 4 annotated frames, `publish_allowed=false`, correct upload order.
- [x] T01-A Codex reference (QA+assembly): 2,376,059 input / 4,565 output / 17 model calls / 109.541 s.
- [x] Token reduction: 100% / execution time −99.1% for structural QA+assembly phase only. AI visual and semantic QA are not in T09 scope and still require AI; end-to-end token savings are non-zero.
- [x] Noted: Claude Code baseline token measurement not feasible from within session; cross-model comparison caveat documented. Reduction to zero (structural phase) is model-independent.
- [x] Updated benchmark plan with measured results; created `reports/T09_D_CLAUDE_BENCHMARK_REPORT.md`.

#### T09-F — Final Technical Review and Merge Readiness
Status: **Completed and merged** (see `reports/T09_F_FINAL_REVIEW_REPORT.md`)
- [x] Code review: 25 files, +2,310/-1 lines; no new defects found; 3 prior T09-C defects closed.
- [x] Regression tests: 40/40 passed (6 pipeline gates + 34 qa_assemble).
- [x] Backward compatibility: `prepare`/`assemble`/`status` confirmed unaffected; lazy import verified.
- [x] Production safety: all 5 gates verified by code inspection (`publish_allowed=false`, `OUTPUT_NOT_ISOLATED`, `PROTECTED_SOURCE`, `PROTECTED_OUTPUT`, `OUTPUT_EXISTS`).
- [x] AGENTS.md: added step 5 (structural QA — `pipeline.py qa --check-only`); CLAUDE.md synced.
- [x] Production pilot checklist prepared in report; not executed.
- [x] Merge readiness: **READY**.

#### T09-E — Benchmark Completion and Architecture Documentation
Status: **Completed** (see `reports/T09_E_BENCHMARK_REPORT.md`)
- [x] Confirmed Claude Code session JSONL logs at `~/.claude/projects/.../session.jsonl` contain per-turn `cache_creation_input_tokens`, `cache_read_input_tokens`, `input_tokens`, `output_tokens`.
- [x] Measured token deltas via JSONL snapshots before/after each isolated QA run (same session, claude-sonnet-4-6).
- [x] Baseline (AI structural + visual QA): cache_creation 35,964 / cache_read 1,890,847 / output 3,137 tokens.
- [x] Optimized (Python structural + AI visual QA): cache_creation 20,313 / cache_read 1,595,328 / output 3,133 tokens.
- [x] cache_creation reduction: −43.5% (structural text files no longer loaded into AI context).
- [x] cache_read reduction: −15.6% (shorter conversation footprint carried forward).
- [x] Output tokens unchanged: −0.1% (equivalent visual/semantic QA work in both runs).
- [x] Python structural QA execution: 0.105 s.
- [x] Both runs: QA Pass, same acceptance criteria.
- [x] Updated README.md: added Architecture + Tech Stack sections.
- [x] Updated WORKFLOW.md: added Optimized Workflow flowchart, Responsibility Matrix, Production Gates, Feature Status.
- [x] 40 regression tests pass.

Acceptance: existing offline fixture passes deterministic checks; negative cases fail safely; visual QA remains required; no new image calls, publishing, main changes or unrelated refactor. Do not claim token savings until a comparable agent run is measured. Keep reference inputs explicit in future comparisons (T01-A used Hero plus resized listing reference, unlike the standing repo rule). T01 remains Partially Completed.

#### T09-P — Production Pilot
Status: **Completed — BLOCKED** (see `reports/T09_P_PRODUCTION_PILOT_REPORT.md`)
- [x] Pilot A (T01-A fixture): structural PASS (0.128 s, 0 tokens) + visual PASS. T09 workflow validated on offline fixture.
- [x] Pilot B (civago-cup real package): 10 structural errors from 5 root causes — non-canonical image names, missing safety fields (`package_type`, `publish_allowed`), `caption` not in `post.json`, missing hashtags in `post.json`, `product_name` mismatch.
- [x] Root cause: pre-T09 packages created before naming and schema requirements were defined. T09 structural QA correctly detected all gaps.
- [x] Integration gap documented; addressed in T09-G.

#### T09-G — Production Workflow Alignment
Status: **Implemented — pending review** (branch `refactor/t09-production-alignment`)
Goal: align package schema and image naming so structural QA passes on new real-product packages.
- [x] Canonical image names (`01-hero.png`, `02-close-up.png`, `03-wide-angle.png`, `04-context.png`) enforced by `IMAGE_NAMES` tuple; `IMAGE_SET_INVALID` on mismatch.
- [x] `production_qa_pending` added as valid `package_type` in `VALID_PACKAGE_TYPES`; `UNSAFE_SOURCE` gate requires either `offline_test_only` or `production_qa_pending` with `publish_allowed=false`.
- [x] Assembly (`--output`) blocked for `production_qa_pending`; returns `PRODUCTION_ASSEMBLY_NOT_ALLOWED`; check-only remains available.
- [x] 7 new tests added (ProductionQAPendingTests ×5, QAAssembleTests ×2); 47/47 pass.
- [x] AGENTS.md, CLAUDE.md: canonical names and package schema fields documented for all new packages.
- [x] WORKFLOW.md: Package Lifecycle section and Feature Status updated.
- [x] README.md: Package Schema section added.
- [x] `reports/T09_G_PRODUCTION_ALIGNMENT_REPORT.md` created.

Acceptance: new packages using `production_qa_pending` + canonical names pass structural QA check-only; negative cases (unknown type, missing fields, non-canonical names) fail correctly; existing `offline_test_only` test fixture unaffected; no production data modified; no image generation.

## Checklist

### T01 — Baseline
Goal: วัดต้นทุนเดิมก่อนปรับ
Status: **Partially Completed** — T01-A Offline Baseline เสร็จ; T01-B Online Baseline ยัง Pending เพราะ Affiliate browser session (ดู `reports/T01_BASELINE_REPORT.md`)
- [ ] บันทึก input/output tokens, calls, retries, latency และจำนวนโพสต์ผ่าน QA
- [x] บันทึก input/cached input/output tokens และ model usage records ระดับ Codex session จาก log จริง
- [x] บันทึก image calls, retry ที่สังเกตได้, เวลาของ image phase และผล QA ของ historical package 1 สินค้า
- [ ] วัด text tokens, AI calls, retries, execution time และ QA pass rate ต่อสินค้าใน workflow ที่รันครบจริง
- [x] แยก image generation usage จาก text usage; ไม่ประมาณเป็นค่าจริงเมื่อไม่มี telemetry
Acceptance: มี baseline และวิธีวัดซ้ำได้

#### T01-A — Offline Baseline
- [x] เลือกสินค้าเดิม 1 รายการที่มี product JSON และ reference image จริง
- [x] จับ Codex token counter ก่อนและหลัง caption/prompt, Hero, 3 parallel images และ QA/test package
- [x] สร้าง caption, Hero และภาพอีก 3 ใบ; ตรวจภาพและประกอบ test package แยกจาก production
- [x] บันทึก input, cached input, output, model usage records, image calls, retry ที่สังเกตได้และเวลา โดยไม่สมมติ image token
- [x] สรุป hotspot พร้อมขอบเขตของข้อมูลที่วัดได้ในรายงาน

#### T01-B — Online Baseline
Status: **BLOCKED** — Shopee Affiliate ปิดกั้น Playwright headless ระดับ server-side; redirect ไป `verify/traffic/error?is_logged_in=false` ทันที; auth cookies ไม่ถ่ายทอดจาก Chrome จริงมายัง isolated profile ได้ (HttpOnly/SameSite); ใช้ bookmarklet → `--import` เป็น workflow หลักแทน
- [~] ตรวจ Affiliate session แบบ background — blocked; `--check-session` ทำงานได้แต่ session ไม่ผ่าน bot detection
- [~] วัด Product Discovery, Selection/Deduplication และ Offer Verification ต่อสินค้าใน live workflow — blocked
- [~] เปรียบเทียบกับ offline baseline — blocked; T09-E benchmark ใช้เป็น structural baseline แทน

### T02 — Product extraction
Goal: ลด browser context ที่ส่งให้ AI
- [x] ตรวจ scraper และ session handling เดิม — scraper.py + bookmarklet ดึง structured JSON โดยไม่ผ่าน AI context แล้ว
- [x] ให้ Python/Playwright ดึง structured data โดยไม่ใช้ AI ควบคุมทุกคลิก — implemented ใน scraper.py + run_scrape.py --import
- [x] หยุดและแจ้งเมื่อ session หมดอายุ — `run_scrape.py --check-session` คืน JSON + exit code (0=active, 1=blocked); check_session() เพิ่มใน scraper.py
- [x] 7 tests สำหรับ import_json() และ session availability ใน test_run_scrape.py; 54/54 pass
Acceptance: ทดสอบ extraction และ login expiry ได้ ✓

### T03 — SQLite deduplication
Goal: ไม่สร้างงานซ้ำ
- [x] ตรวจ schema และสถานะ posts เดิม — dedup ด้วย item_id + name similarity ครอบทุก stage แล้ว
- [x] ใช้ shop ID + product ID เป็น identity และตรวจประวัติก่อนสร้างภาพ — `_get_posted_item_ids()` scan ทุก stage + DB
- [x] ป้องกัน concurrent duplicate และไม่กลืน DB errors — DB error raise RuntimeError แทน silent pass; 9 tests ใน test_pipeline_dedup.py; 63/63 pass
Acceptance: สินค้าเดียวกันต่าง affiliate URL ไม่สร้างงานซ้ำ ✓; DB error หยุดอย่างปลอดภัย ✓

### T04 — Commission filter
Goal: ไม่ใช้ AI กับสินค้าที่ไม่ผ่านเกณฑ์
- [x] บังคับ estimated commission > 20 THB ก่อน ranking และ AI calls — `commission_gate_pass()` ใน select.py; ใช้ min price (conservative); กรองใน prepare() ก่อน rank_products
- [x] ทดสอบ boundary และข้อมูลค่าคอมที่ไม่ครบ — 14 tests ใน test_commission_gate.py (above/at/below threshold, missing rate, missing price, unparseable price); 77/77 pass
Acceptance: 20 บาทหรือต่ำกว่าไม่ผ่าน ✓; ข้อมูลไม่ครบไม่ถูกเลือกโดยอัตโนมัติ ✓

### T05 — Affiliate link QA
Goal: ลดการสร้างภาพให้ลิงก์เสีย
- [x] ตรวจ redirect และ product identity ก่อน generation — `check_link()` ใน verify_link.py follow redirect + match item_id; ใช้ใน prepare() ก่อน handoff
- [x] แยก invalid link จาก transient error และ login challenge — เพิ่ม `ErrorKind` enum (NONE/INVALID/TRANSIENT/LOGIN_CHALLENGE); HTTP 404→INVALID (no retry); timeout/URLError→TRANSIENT (bounded retry); redirect to login→LOGIN_CHALLENGE
- [x] 13 tests ใน test_verify_link.py (error classification, retry logic, login challenge detection); 90/90 pass
Acceptance: ลิงก์เสียไม่เข้าสู่ image generation ✓; transient error มี bounded retry ✓ (default 2 retries)

### T06 — Agent context
Goal: ลด prompt/context ซ้ำ
- [x] ตรวจ AGENTS.md, CLAUDE.md, MEMORY.md และ prompt templates — AGENTS.md/CLAUDE.md ไม่ share context (คนละ agent); MEMORY.md 13 บรรทัด concise แล้ว; ไม่มี real duplicate token ระหว่างไฟล์
- [x] แยก task-specific context โดยรักษากฎสำคัญ — `gen_images.py build_all_prompts()` อ่าน product context 1 ครั้ง → gen 4 prompts
- [x] สร้าง prompt ทั้ง 4 ภาพจาก product context เดียวเมื่อเหมาะสม — implemented แล้วใน gen_images.py; อัปเดต `build_gen_prompt()` ให้ใช้ product features + image role (Hero/Close-up/Wide/Context); อัปเดต gen_images.py output paths เป็น canonical names
Acceptance: 90 tests pass; prompt มี specific role และ product context — ลด regeneration; token measurement ต้องวัดในงาน production จริง

### T07 — Image generation and resume
Goal: ลด regeneration โดยคงคุณภาพ
- [x] คง Hero ก่อน แล้ว Close-up, Wide Angle, Context แบบ parallel (documented in CLAUDE.md / AGENTS.md)
- [x] เก็บสถานะรายภาพและ resume เฉพาะงานที่ล้มเหลว — `build_all_prompts(resume=True)` ข้ามรูปที่มี canonical name อยู่แล้ว; `--resume` flag ใน CLI
- [ ] ตรวจ Hero เทียบ reference จริงก่อน fan-out (ต้องทำด้วย agent/manual review — ไม่ใช่ automated)
Acceptance: resume ได้โดยไม่สร้างภาพที่ผ่าน QA ซ้ำ — 99 tests pass (9 tests ใหม่ใน test_gen_images.py)

### T08 — Testing and review
Goal: ยืนยันผลก่อน merge
- [x] รัน regression tests — 99/99 passed (52 tests ใหม่จาก T02–T07 + 47 จาก T09); execution 0.63 s
- [x] รายงาน token impact และข้อจำกัดใน `reports/T08_FINAL_REVIEW_REPORT.md` — ไม่อ้างเปอร์เซ็นต์โดยไม่มีข้อมูล; T01-B ยัง blocked
- [x] push T05–T07 ขึ้น main (129c17d..aab8669); รอ STP review ใน git log / report
Acceptance: มีหลักฐานผลทดสอบและข้อจำกัด ไม่อ้างเปอร์เซ็นต์ประหยัดโดยไม่มีข้อมูล

## Execution rules
ทำทีละ task; ติ๊ก checklist เมื่อมีหลักฐานเท่านั้น; บันทึกผลและ blockers; ไม่เปลี่ยน architecture หรือย้าย VPS ในรอบนี้; ไม่ auto-publish ระหว่างทดสอบ
