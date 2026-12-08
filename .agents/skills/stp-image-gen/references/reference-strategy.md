# Reference strategy: two testable modes

## A — listing only (current production)
Use the verified `original/ref-512.webp` for Hero and each of 02–04. Hero first; 02–04 may run in parallel. Product identity has a direct source in every call, and calls need no Hero dependency beyond the plan. Continuity depends on a precise repeated scene specification; output may drift.

## B — listing plus approved Hero as scene reference (experiment only)
After Hero passes product and visual review, supply the listing as **primary product truth** and the Hero as **secondary scene/camera anchor** for 02–04. Explicitly tell the model to copy room landmarks/light only from Hero; never copy Hero's uncertain product details over the listing. This may improve continuity but can propagate Hero errors, reduce shot diversity, increase input cost and remove simple 02–04 parallelism until Hero is approved.

Current `AGENTS.md` and `CLAUDE.md` explicitly require A and forbid sending Hero as the 02–04 reference. Do not use B in production without a separate approved rule/integration change. No evidence yet establishes which mode is better. A controlled A/B should keep item, listing reference, scene plan, shot roles and image_gen settings matched; vary only the secondary Hero reference. Judge product fidelity, physical plausibility, scene continuity, commercial appeal, QA revisions and resource usage. Stop if B harms fidelity or copies Hero defects.

## Proposed controlled A/B (not executed)
Use two different product types with verified listing references, such as the XTEP shoe and SY table, in an isolated image-test area. For each item, make one Hero from the listing and independently QA it. Then generate 02–04 twice: A with listing only and B with the same listing plus the approved Hero as a secondary scene reference. That is 7 calls per item, 14 calls for two items if every planned frame is generated once; record actual usage because retries and provider behavior can change cost. Keep the wording, aspect ratio, shot intent and scene plan identical across arms except for the secondary reference instruction. Image_gen has no documented seed control here, so random generation remains a limitation.

Blind the filenames for independent `stp-image-qa` review. Compare per-image product fidelity, physical plausibility, set continuity, commercial quality, revision count, input/output resource use and time. Treat any confirmed wrong product detail as a hard failure even if continuity improves. A reviewer should also inspect the approved Hero for errors that B might copy. Decide whether to adopt B only after comparing both categories and documenting trade-offs; human approval and repository instruction changes are prerequisites to production use.
