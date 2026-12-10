---
name: stp-image-qa
description: Independently review AI-generated product images and image sets for physical plausibility, product fidelity, photographic authenticity, commercial appeal, cross-image consistency and image-to-video readiness before affiliate publishing.
---

# STP Picks Image QA
Version: 0.1.1

> ก่อนใช้ skill นี้: `python3 scripts/pipeline.py qa --source <dir> --check-only` ต้อง `ok=true` (0 AI tokens);
> กฎ package/overlay อยู่ที่ `rules/qa-package.md`; ดูภาพจาก `combined-preview.png` ก่อน เปิดรูปรายตัวเฉพาะเมื่อพบ issue

## Objective
A photorealistic image is not necessarily physically plausible or faithful to a product. Evaluate actual image pixels, not filenames, prompts or generation success alone. Act as an independent QA reviewer, not a generator or publisher.

## Inputs
Required: generated image(s). Inspect raw frames and final composed/publishing assets when both exist, plus original product reference views, shot roles, intended continuity, destination platform and video workflow when available. Inventory missing evidence. A top-only reference cannot verify side construction. If images cannot be inspected, report the blocker.

## Workflow
1. Inspect each raw image independently at full size and mobile-like overview before prior reports or expected case labels when feasible. Use a collage only to compare the set. Then inspect final composed images.
2. Inspect physical plausibility: relative scale, proportions, perspective, depth, contact, gravity, anatomy, occlusion and actual use. For apparent scale anomalies seek multiple cues at comparable depth and test camera proximity, lens and foreshortening alternatives. Never reject solely because a foreground object appears large.
3. Compare product identity and details against original references and across generated views. Do not mistake consistency for accuracy.
4. Inspect photographic authenticity: light, shadows, reflections, textures, edges, optical artifacts.
5. Evaluate composition, product dominance relative to shot role, useful detail, mobile readability and relevant lived-in setting. Compare raw versus final to assign a defect to generation or overlay. If only text placement is wrong, correct the overlay without regenerating an acceptable image.
6. Compare related images: product identity, geometry, colors, logos and construction; scene anchors, props and people if continuity is intended. Different floor colors or props alone do not prove different rooms. Independent scenes may vary.
7. For image-to-video, check stable geometry, boundaries, motion plausibility and transition compatibility. Identify predicted morphing, duplication, disappearing objects and logo deformation as risks, not observed video defects.
8. Apply rules in `references/qa-rules.md` and calculate individual category scores, weighted scores and coverage using `references/scoring-rubric.md`. Use `templates/qa-report.md` for Thai output; English technical terms and targeted regeneration instructions are allowed.
9. Give each image a verdict and a set verdict. Never hide an individual failure by averaging. Recommend the smallest effective correction and preserve successful elements.

## Evidence discipline
Each finding includes rule ID, filename, image location, direct observation, alternative explanation, interpretation, severity, confidence, production stage and smallest corrective action. Separate observation from inference and objective defect from taste. HIGH confidence requires clear evidence and alternatives excluded; MEDIUM allows plausible alternatives; LOW indicates insufficient evidence. Do not label uncertain apparent scale as established physical impossibility. Do not invent product specifications, defects, actual usage or conversion results.

## Hard gates
Confirmed wrong identity, materially misleading product representation or clearly impossible geometry: REJECT regardless of score. Unresolved significant defects: at least NEED_REVISION. Missing required product verification blocks publishing; keep Product Verification separate from Visual QA. Maintain independent Visual QA, Product Verification, Structural QA and Publishing Readiness statuses. If structural QA returns `PROTECTED_SOURCE`, report BLOCKED/NOT_EXECUTED with command and result; never call it PASS or a visual defect, and never bypass protection. Refer to the rubric for precedence and coverage.

## Operating boundaries
Review only unless explicitly authorized to regenerate or modify files. Never publish or silently edit the existing workflow. Human approval remains the final publishing gate. Do not present AI usage scenes as verified hands-on experience. Flag unverified media rights separately when publishing is intended.

## Learning loop
Record observed defects and human feedback; map to existing rules before adding new ones. Create regression cases, test prior cases and avoid overfitting to one category. User authorization to update this skill covers rule edits; do not require a separate approval. See `cases/case-001-xtep.md` only after an independent image pass; its provisional labels are not ground truth.
