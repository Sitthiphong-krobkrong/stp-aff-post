---
name: stp-image-gen
description: Plan and draft reference-grounded prompts for four consistent commercial UGC product images before image_gen, and target generation-stage corrections from visual QA.
---

# STP Picks Image Generation
Version: 0.1.0

## Role and boundary
Create an evidence-based image plan and four prompt drafts for the existing STP affiliate workflow. Do not run image_gen, edit production assets, bypass QA, or publish merely because this skill was invoked. Follow explicit user authorization for those actions. The listing reference is product truth; a generated frame is never proof of an unverified detail. Read current repository instructions before production use and record conflicts rather than silently overriding them.

## Workflow
1. Inspect the actual same-item listing image, product metadata and any additional verified views. Use [product analysis](references/product-analysis.md) to list visible invariants, unknowns, variant risk and unsupported claims. Stop planning an unsupported angle or feature; request more evidence or choose an evidence-safe view.
2. Build one clean, believable home scene using [scene design](references/scene-design.md) and [photography principles](references/photography-principles.md). Authentic Commercial UGC means natural smartphone photography with competent framing and light. Do not add dirt, clutter, blur, shake or awkward crops merely to look casual. Do not copy the listing background or composition.
3. Plan four separate square frames with canonical roles using [shot planning](references/shot-planning.md). Adapt intent to product geometry while keeping filenames and output structure fixed. Define product hierarchy, camera/depth relationship, recurring anchors and a plausible text-safe area per frame. Keep actual image pixels free of generated text; overlay is a later stage.
4. Stress-test scale, perspective, gravity, support, human use and scene layout using [physical plausibility](references/physical-plausibility.md). Preserve real logos/markings visible in the listing; prohibit new branding, watermarks, promotional text and invented components.
5. Choose reference mode using [reference strategy](references/reference-strategy.md). Current production rule is listing reference in all four calls, Hero first then 02–04 in parallel. Hero-as-scene-reference is a controlled experiment proposal only until repository rules change. The listing always outranks Hero for product details.
6. Fill [image plan](templates/image-plan.md) and four [generation prompts](templates/generation-prompt.md). Keep one shared scene specification and vary only verified shot content. Use [correction prompt](templates/correction-prompt.md) only for confirmed generation defects; overlay-only defects should be fixed in composition, not regenerated.
7. After generation is separately authorized, inspect raw frames and final annotated assets with `stp-image-qa`; preserve structural and publishing gates. Log actual prompt, reference, output, selection and QA result in the existing `image-generation.md`.

## Compatibility
Exactly four full-frame 1:1 images: `01-hero.png`, `02-close-up.png`, `03-wide-angle.png`, `04-context.png`. Keep `original/`, `generated/`, `annotated/`, `combined-preview.png`, `product.json`, `post.json`, resume behavior and existing scripts unchanged. Do not present a prompt draft or a visually appealing frame as QA approval. STP remains the publishing approver.

## Learning
Use confirmed QA findings as constraints and uncertain findings as hypotheses to test. [XTEP](cases/case-001-xtep.md) and [coffee table](cases/case-002-coffee-table.md) are offline examples, not universal product rules.
