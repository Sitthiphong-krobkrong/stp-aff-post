# Offline case 001 — XTEP running shoe

Status: prompt planning only; no image_gen call or production asset edit. Inspected exact-item `output/ready-to-post/2026-12-11_1200-xtep-running-shoes/original/ref-raw.webp`, existing `generated/combined-preview.png`, individual raw/final frames and `stp-image-qa` v0.1.1 case. Source item ID in product.json: 46904662362. Existing `image-generation.md` gives scene summary but not complete per-frame prompts, so the reproducible baseline is `scripts.image.build_gen_prompt`.

## Product and scene plan
- Visible source truth: white textured/mesh-looking upper, red wedge-shaped overlay on the left of the top view, white laces, XTEP tongue mark, brown insole with XTEPACE lettering, white heel collar. The source is a marketing top view; its price graphics and background are not scene evidence.
- Unverified: exact lateral logo shape, side model text, sole cross-section, performance, breathability and fit. Avoid a side-profile close-up or a claim that foam behavior is demonstrated.
- Existing set QA: black bag dominates some frames, close-up includes distracting grocery/soiled sock props, overlay covers product in frames 1/2/4. Apparent close-up scale is uncertain; do not encode “shoe is physically too large” as fact. Floor colors may be one connected entryway.
- New shared scene: one tidy apartment entryway with medium gray floor tile, matte brown door, low oak shoe rack at frame-left, narrow beige doormat, daylight from a window at frame-left. No gym bag, loose laundry or grocery bag. Same shoe position near the mat; camera moves around that position. Genuine product marks visible in the reference remain. No generated overlay text.
- Reference mode A: attach `original/ref-512.webp` to each call; listing is product truth. Mode B remains an unrun experiment.

## Before / after
The actual `build_gen_prompt` Hero output names the product and category, says “same shape, color, material and visible features,” “same identifiable room,” “No text, watermarks, logos, or brand labels,” and “Square 1:1.” It does not specify which XTEP details are visible, a usable camera position, room anchors, product hierarchy or a text-safe area. Its no-logo line conflicts with the genuine XTEP marks in the reference.

| Check | Baseline | Skill-assisted draft |
|---|---|---|
| Product truth | generic exact-match instruction | top-view invariant list; side/sole unknown |
| Physical plausibility | unspecified | camera height/depth, believable floor contact; no forced scale |
| Scene and continuity | “same room” only | fixed door, rack, tile, mat and daylight |
| Commercial focus | role label only | shoe remains visually dominant in every role |
| Callout planning | none | quiet wall/floor area, never over upper/markings |
| Unsupported features | “invent nothing” | explicitly avoids side text, breathability and performance depiction |

## Four final prompt drafts — not executed

**01-hero.png**

> Create one square 1:1 Authentic Commercial UGC smartphone photo. Attach the verified XTEP listing image as the product source. Show one complete shoe from a gentle above-front three-quarter view so its white textured upper, red top-view wedge, white laces, XTEP tongue mark and heel collar are recognizable. Keep hidden lateral and sole details unobtrusive; do not fabricate readable side text. Place it naturally on medium gray entryway tile beside a narrow beige doormat. The same matte brown door and low oak shoe rack sit behind it; daylight enters from the left. Camera at standing waist height, normal phone perspective, credible floor contact and shadow. Shoe is the clear hero; leave quiet upper-right wall/floor space for a later callout. Tidy lived-in home, sharp useful detail. No gym bag, laundry, grocery bag, generated words, watermark, artificial logo, dirt, blur or studio lighting. Preserve genuine visible marks.

**02-close-up.png**

> Create one square 1:1 Authentic Commercial UGC smartphone photo of the same exact shoe and same entryway. Use the attached listing image as product truth. Move the phone closer from above at a moderate angle to show the verified red wedge, white textured upper, laces and genuine tongue mark together; keep the heel and toe in plausible proportion without stretching the shoe. Medium gray tile, the edge of the beige mat, matte brown door and left daylight remain consistent; only a small part of the oak rack may enter the background. Place no comparison sock or unrelated prop beside the shoe. Keep a quiet tile region at lower right for later text, clear of the upper. Natural contact shadow, competent sharp phone framing. Do not invent side construction, performance, words or branding.

**03-wide-angle.png**

> Create one square 1:1 Authentic Commercial UGC smartphone photo in the same entryway. Use the attached listing reference for the exact shoe: white textured upper, red top-view wedge, white laces and genuine visible tongue mark. Camera steps back only enough to show the shoe beside the beige doormat, with medium gray tile, matte brown door, low oak rack at left and daylight from left. Keep the shoe immediately recognizable and larger in visual importance than any rack or door detail; no large bag or extra merchandise. Preserve floor contact and realistic phone perspective. Leave a quiet upper-left wall area for a later callout. No copied listing graphics, promotional text, fake logos, dirt, deliberate shake or ad staging.

**04-context.png**

> Create one square 1:1 Authentic Commercial UGC smartphone photo of the same XTEP shoe ready by the apartment door, without a person claiming actual wear. Use the attached listing image as the primary product reference; keep the verified white/red top view, laces and genuine marks visible. Show the shoe beside the narrow beige mat with the matte brown door, medium gray tile and oak rack at left under the same left-side daylight. Camera looks down from a natural standing position; keep believable shoe size relative to the mat and tile, stable contact and shadow. Make the shoe the main subject; leave quiet floor at frame-right for later text without obscuring it. No invented side text, extra accessories, advertising text, watermarks, blur or artificial clutter.

## Offline validation and limits
All four drafts are square, separate, reference-grounded and use canonical names. Scene anchors repeat without demanding every anchor appear in a crop. The new prompts remove generation-stage distractions and preserve space for overlays. **Instruction consistency is pending:** they intentionally omit the current AGENTS/CLAUDE mandatory `natural handheld shake` and `cluttered` wording because the requested quality direction forbids deliberate shake and clutter; reconcile those repository instructions before production use. They cannot prove that image_gen will follow them or that the product side is accurate. Obtaining a same-listing side view is a stronger fidelity improvement than adding more prose. Do not replace existing production images with these drafts.
