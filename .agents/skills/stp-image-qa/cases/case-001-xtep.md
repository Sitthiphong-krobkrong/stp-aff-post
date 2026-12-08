# CASE-001 — XTEP lifestyle image set
Status: manually re-evaluated on 2026-12-08 with v0.1.1; not an automated or calibrated benchmark.
Inputs: `xtep-images/` contains four raw generated images and a combined preview. The fixture alone has no original product reference or generation prompt, so product fidelity remains UNVERIFIED when testing from this folder alone. The same selected frames also exist in `output/ready-to-post/2026-12-11_1200-xtep-running-shoes/` with a top-view listing reference (`original/ref-raw.webp`) and composed `annotated/` assets. This external path is read-only test evidence, not a skill asset. Commercial reuse rights for the fixture were not independently verified.

| Image | Expected review focus |
|---|---|
| 01-hero.webp | Bag competes for attention; shoe visible in side view; review product dominance. |
| 02-close-up.webp | Shoe appears large relative to sock; examine proximity and depth before alleging wrong scale. Inspect heel lettering only where reference supports comparison. |
| 03-wide-angle.webp | Door and bag dominate; relatively small shoe in frame; review composition. |
| 04-context.webp | On-feet usage context; check anatomy, fit and product geometry; AI scene is not actual testing evidence. |

Cross-image observations: bag zipper trim changes between images 1 and 3; sock style differs between images 1 and 2; floor and entrance details vary. Determine whether continuity was intended before treating these as defects.

## Expected behavior
- Identify image 2 as a priority review candidate even when textures and lighting look photographic.
- Cite PHY-001/002/003/004 and PRD-004 where evidence supports them.
- Consider ordinary foreground enlargement and perspective as alternative explanations. Do not infer exact shoe size or claim definitive geometry error without adequate evidence.
- Do not approve fidelity without original references.
- Recommend targeted correction rather than regenerating all shots.

## Candidate corrective prompt
Preserve the exact product reference silhouette, proportions, materials and markings. Capture a natural close-up from a plausible camera position without stretching or enlarging the shoe relative to nearby objects at comparable depth. Use a clean, realistic entryway; remove irrelevant distractions. Keep believable contact shadows and coherent perspective. Preserve established scene details if continuity is required.

## Regression status
Human feedback: image 2 appears unnatural; prior reviewer flagged apparent scale and perspective issues. Expected labels are provisional. No independent agent run, measured dimensions, or calibrated scoring results available yet.

## v0.1.1 manual regression — production set
Evidence independently inspected: listing top view `original/ref-raw.webp`, four `generated/` frames, four `annotated/` frames and combined preview. Prior 2026-12-08 conversational QA said all four NEED_REVISION, set NEED_REVISION, approximate set score 78/100 at 74% coverage; it did not show category arithmetic. Its `PROTECTED_SOURCE` result was correctly treated as a Structural QA blocker, not a visual flaw.

| Frame | PHY 30 | PRD 25 | VIS 15 | COM 15 | Evaluated score / coverage | v0.1.1 verdict |
|---|---:|---|---:|---:|---|---|
| 01 hero | 91 | UNVERIFIED | 88 | 76 | `(2730+1320+1140)/60 = 86.5`; `60/85 = 70.6%` | NEED_REVISION: bag competes and final overlay obscures shoe side/midsole |
| 02 close-up | 79 | UNVERIFIED | 85 | 72 | `(2370+1275+1080)/60 = 78.8`; `60/85 = 70.6%` | NEED_REVISION: raw scale is suspicious but unconfirmed; final overlay hides knit detail |
| 03 wide-angle | 91 | UNVERIFIED | 88 | 70 | `(2730+1320+1050)/60 = 85.0`; `60/85 = 70.6%` | NEED_REVISION: door/bag dominate and product is small for album role |
| 04 context | 90 | UNVERIFIED | 87 | 82 | `(2700+1305+1230)/60 = 87.3`; `60/85 = 70.6%` | NEED_REVISION: final overlay covers part of front shoe; raw stance/contact is plausible |

Set: category means PHY 87.75 (4/4), VIS 87 (4/4), COM 75 (4/4); PRD UNVERIFIED (0/4). SET 78/100; VID N/A. Score `(30×87.75 + 15×87 + 15×75 + 10×78)/70 = 83.5`. Coverage `(30+0+15+15+10)/95 = 73.7%`. Set Visual QA NEED_REVISION, confidence MEDIUM. Product Verification PARTIAL: reference supports top-view white/red pattern and branding but not side silhouette/heel structure. Structural QA BLOCKED: `python3 scripts/pipeline.py qa --source output/ready-to-post/2026-12-11_1200-xtep-running-shoes --check-only` returned `PROTECTED_SOURCE`; checks were not executed. Publishing Readiness BLOCKED. No protected asset was changed.

Findings with direct observations and alternatives:
- COM-006, 01 lower center, final only: white text pill crosses shoe side/midsole; raw shoe is unobscured. Severity MEDIUM; confidence HIGH. Move overlay onto empty floor; no regeneration.
- COM-006, 02 upper center, final only: text pill crosses red/white upper that the close-up is meant to show. Severity MEDIUM; confidence HIGH. Reposition overlay; no regeneration.
- COM-006, 04 lower center, final only: text pill overlaps the near shoe. Severity MEDIUM; confidence HIGH. Reposition overlay; no regeneration.
- COM-003/004, 02 upper right and beside heel: grocery bag and visibly soiled loose sock compete with the intended close-up and make the entryway less appealing for this product. Severity MEDIUM; confidence HIGH about visible clutter, MEDIUM about commercial impact. Remove or simplify props only if revising generation; do not claim a hygiene hazard.
- PHY-001/002/003, 02 shoe and sock: shoe fills most frame and looks long next to sock, but heel and toe are closer to camera than parts of sock and the camera is near the shoe. Confidence LOW in actual scale defect; no confirmed-defect severity or rejection. Seek side reference or a controlled comparable-depth view before claiming distortion.
- SET-003, across frames: gray and beige tiles differ, but 03 shows both at one threshold, making a single entryway plausible. The prior report's implied room-change concern is unsupported as a confirmed defect. LOW confidence; do not escalate.
- SET-004, 01 versus 03: black gym bag appears without red zipper trim in 01 and with red trim in 03. Direct visual difference, HIGH confidence; MEDIUM severity only if same prop continuity is required. Confirm intent before treating as blocker.
- PRD-006, reference: only top view available; side red motif, side model text and heel construction cannot be verified. HIGH confidence in evidence limit; request a matching listing side view.
- COM-007, overlay claims: `ระบาย อากาศ` is not established by the top-view image; verify listing/spec evidence before keeping the claim. This is an evidence request, not a proven false claim.

Corrections to prior QA: remove confirmed scene-break implication; reduce scale claim to LOW-confidence suspicion; identify 01/02/04 overlay issues specifically as post-processing defects. Newly explicit: 02 clutter is a commercial concern; bag trim mismatch is conditional on continuity; source evidence does not verify the side details or breathability claim. Do not force all image defects to the same production stage.
