# T09-P — Production Pilot Report

**Date:** 2026-12-05
**Branch:** `test/t09-production-pilot`
**Base:** `main` (commit `a5de0e3`)
**Model:** claude-sonnet-4-6
**Status:** BLOCKED — production integration gaps found

---

## 1. Test Mode and Product

**Test mode:** OFFLINE — Affiliate browser session unavailable (no MCP tab group found).

| Run | Package | Source | Mode |
|-----|---------|--------|------|
| Pilot A | Kades เคตเทิลเบลล์แบบนุ่ม PVC (item ID 41208544581) | T01-A fixture (`output/research/image-tests/T01-A-2026-12-05-kades`) | Existing test fixture; standard T09 conventions |
| Pilot B | CIVAGO 780ml แก้วกาแฟสแตนเลส (item ID 27484261412) | Real ready-to-post package (copy to `image-tests/`) | Real production package; pre-existing conventions |

Both copies created under `output/research/image-tests/T09P-pilot-2026-12-05/`. Neither is a production package; both are `publish_allowed=false` in QA output.

---

## 2. Regression Tests

40/40 passed on `main` before pilot (0.55 s).

---

## 3. Workflow Execution

### Pilot A — T01-A Kades (standard T09 conventions)

#### Step 4: Deterministic Python Structural QA

```
python3 scripts/pipeline.py qa \
  --source output/research/image-tests/T09P-pilot-2026-12-05/t01a-kades \
  --check-only
```

| Metric | Value |
|--------|-------|
| AI model | None |
| AI tokens | **0** |
| elapsed_seconds | **0.128 s** |
| ok | **true** |
| failed_checks | [] |
| near_duplicate_warnings | [] |
| publish_allowed | false |
| checked_images | 4 |

Structural QA: **PASS**

#### Step 5: AI Visual and Semantic QA

Reviewed all 4 annotated images (1254×1254 PNG, pill callout overlay):

| Image | Product | Scene | Callout | Result |
|-------|---------|-------|---------|--------|
| 01-hero.png | Pink PVC kettlebell clear on floor | Home room, yoga mat, shelf | "หูจับ โค้งกว้าง สีชมพูอ่อน" — legible | PASS |
| 02-close-up.png | Same product, seam visible | Same scene | "รอยต่อ รอบตัว เห็นชัด เลย" — arrow to seam | PASS |
| 03-wide-angle.png | Same product, wider, yoga mat prominent | Same room, consistent lighting | "วางข้าง เสื่อโยคะ ในมุมบ้าน" — arrow to mat | PASS |
| 04-context.png | Hand gripping handle | Same scene | "ยกด้วย หูจับ โค้งกว้าง" — arrow to grip | PASS |

Overall: product fidelity PASS, scene consistency PASS, UGC style PASS, callout readability PASS.

Semantic note: `02-close-up` callout "รอยต่อ รอบตัว เห็นชัด เลย" describes the PVC seam as a visual observation — accurate but not a feature benefit. For STP's consideration; not a blocking issue.

Visual + Semantic QA: **PASS**

#### Pilot A overall: PASS

---

### Pilot B — CIVAGO civago-cup (real production package)

#### Step 4: Deterministic Python Structural QA

```
python3 scripts/pipeline.py qa \
  --source output/research/image-tests/T09P-pilot-2026-12-05/civago-cup \
  --check-only
```

| Metric | Value |
|--------|-------|
| AI model | None |
| AI tokens | **0** |
| elapsed_seconds | **0.039 s** |
| ok | **false** |
| failed_checks | 10 |

Structural QA: **FAIL** — AI visual QA not performed (blocked by structural failures).

Failed checks:

| Code | Path | Detail |
|------|------|--------|
| `PRODUCT_NAME_MISMATCH` | product.json/post.json:product_name | Suffix "ชุดภาพวาดลายพิเศษ" in product.json absent from post.json |
| `UNSAFE_SOURCE` | post.json | No `package_type=offline_test_only` or `publish_allowed=false` field |
| `CAPTION_MISMATCH` | caption.txt/post.json:caption | post.json has no `caption` field |
| `HASHTAG_COUNT_INVALID` | caption.txt | 0 hashtags found; exactly 3 required on line before CTA |
| `IMAGE_ORDER_INVALID` | post.json:image_paths | Expected `annotated/0{2,3,4}` with canonical names; got `-use`, `-detail`, `-lifestyle` |
| `IMAGE_SET_INVALID` | generated/ | Expected `{02-close-up,03-wide-angle,04-context}.png`; got `-use`, `-detail`, `-lifestyle` |
| `IMAGE_MISSING` ×3 | generated/02-close-up.png, 03-wide-angle.png, 04-context.png | Files don't exist under canonical names |
| `CALLOUT_SET_INVALID` | post.json:image_callouts | Keys follow non-standard image names |

#### Pilot B overall: FAIL (structural, 10 errors)

---

## 4. Token Usage

### Structural QA (Python — both pilots)

| Stage | AI tokens | Calls | Time |
|-------|-----------|-------|------|
| Structural QA — Pilot A (T01-A) | 0 | 0 | 0.128 s |
| Structural QA — Pilot B (civago-cup) | 0 | 0 | 0.039 s |

### AI Visual QA (Pilot A only)

Token delta measured via JSONL snapshots before/after image reads in this session.

**Within-turn measurement limitation:** Image reads occurred in the same assistant turn as the post-snapshot, so the JSONL delta is 0 within this turn. The actual image read cost appears in the next session entry. Based on T09-E data for 4 × 1254×1254 PNG annotated images (~2.5 MB each), the dominant cost is `cache_read_input_tokens` (images already in cache from prior session activity). For a fresh session, `cache_creation_input_tokens` for 4 large images would be significant.

**What is confirmed:** Structural QA consumed exactly 0 AI tokens. Visual QA consumed a non-zero amount that could not be isolated within this turn.

### Image generation

No image generation was performed. No `image_gen` calls; 0 retries. Existing images were reused.

---

## 5. Production Integration Gaps

### Gap 1 — Image naming convention mismatch (BLOCKING)

**Root cause:** `qa_assemble.py` enforces canonical image names:
```python
IMAGE_NAMES = ("01-hero.png", "02-close-up.png", "03-wide-angle.png", "04-context.png")
```
All 7 current ready-to-post packages use descriptive names (`02-use.png`, `03-detail.png`, `04-lifestyle.png`). These were created under agent workflows that assigned scene-specific names rather than the positional canonical names.

**Impact:** Every existing production package fails `IMAGE_SET_INVALID`, `IMAGE_ORDER_INVALID`, `IMAGE_MISSING` ×3, and `CALLOUT_SET_INVALID`.

**Resolution options (owner decision required):**
- Option A: Update `IMAGE_NAMES` in `qa_assemble.py` to accept any 4 unique PNGs in order. Loses name-based role validation.
- Option B: Standardize agent prompts so future packages always use canonical names. Existing packages remain incompatible but new packages work.
- Option C: Allow configurable image names per package (from `post.json`). More flexible; more complex.

### Gap 2 — Missing post.json safety fields (BLOCKING for QA gate)

**Root cause:** `qa_assemble.py` requires `package_type=offline_test_only` and `publish_allowed=false`. Production packages don't have these fields (they use `status: qa_passed`).

**Impact:** `UNSAFE_SOURCE` on every production package. This is an intentional safety check — the QA tool is designed to operate on OFFLINE TEST copies, not production packages.

**Resolution:** The `pipeline.py qa` subcommand is intended for test packages or new packages created with `publish_allowed=false` from the start. For the production workflow, the structural QA step should run on packages while they are still in `qa-pending/` state (before being promoted to `ready-to-post`). This requires updating the production workflow so packages have `publish_allowed=false` and `package_type=offline_test_only` at QA time.

### Gap 3 — Caption not stored in post.json (MINOR)

**Root cause:** Existing packages write caption only to `caption.txt`; `post.json` has no `caption` field. `qa_assemble.py` checks that both match.

**Resolution:** Workflow should write `caption` to `post.json` at caption-creation time.

### Gap 4 — Missing hashtags in production package (CONTENT ISSUE)

**Root cause:** civago-cup `caption.txt` has 0 hashtags. This is a content issue in that specific package, not a T09 integration gap. T09 QA correctly detected it.

### Gap 5 — Product name consistency (MINOR)

**Root cause:** product.json and post.json were written with slightly different product name strings. T09 QA correctly detected the mismatch.

---

## 6. QA Results Summary

| Pilot | Structural QA | Visual QA | Overall |
|-------|--------------|-----------|---------|
| A — T01-A Kades (T09 conventions) | PASS | PASS | **PASS** |
| B — CIVAGO (production conventions) | FAIL (10 errors) | Not run | **FAIL** |

---

## 7. Comparison Against Baseline

T09-E baseline for equivalent structural + visual QA (claude-sonnet-4-6, same session):

| Metric | T09-E AI-driven QA | T09-P Pilot A (T09 opt.) | Delta |
|--------|--------------------|--------------------------|-------|
| Structural QA method | AI | Python | — |
| Structural QA time | N/A (AI-driven) | 0.128 s | — |
| Structural AI tokens | Non-zero | **0** | −100% (structural phase) |
| Visual QA | AI | AI (same) | 0% |
| Visual QA tokens | Within-session (see §4) | Within-session (see §4) | — |

The structural QA token elimination is confirmed. Visual QA token cost could not be isolated within this turn.

---

## 8. Production Integration Readiness

**NOT READY** — pending resolution of Gaps 1 and 2.

| Item | Status |
|------|--------|
| T09 structural QA works for packages using standard conventions | **CONFIRMED** |
| T09 structural QA detects real content issues | **CONFIRMED** (Gap 4: missing hashtags) |
| Existing production packages compatible with T09 QA | **NO** — image naming and safety fields mismatch |
| New packages can be built to T09 QA spec | **YES** — T01-A fixture demonstrates this |
| Production workflow update required | **YES** — steps 4–6 of CLAUDE.md/AGENTS.md need alignment |

### Required before production integration

1. Decide on image naming convention (canonical vs descriptive) — owner decision
2. Ensure `publish_allowed=false` and `package_type=offline_test_only` are written to post.json at QA time
3. Ensure `caption` is stored in post.json at caption-creation time
4. Run pilot again on a new real-product package created with the aligned workflow

---

## 9. Remaining Blockers

- **T01-B:** Affiliate browser session unavailable; online baseline not measured.
- **Image naming:** Convention mismatch requires owner decision before T09 QA can be applied to production packages.
- **T02–T08:** Not started; not in scope of this pilot.
- **No images generated, no content published, no Shopee or Facebook access in this branch.**
