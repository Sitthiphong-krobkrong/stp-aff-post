# Offline case 002 — SY coffee table

Status: prompt planning only; no image_gen call or production asset edit. Inspected `output/ready-to-post/2026-12-11_0700-sy-coffee-table/original/ref-raw.webp`, existing `generated/combined-preview.png`, final Hero and `stp-image-qa` furniture smoke test. Source item ID: 58151301003. Existing `image-generation.md` records a product-focus revision summary, not complete original prompts; baseline is `scripts.image.build_gen_prompt`.

## Product and scene plan
- Visible source truth: rounded rectangular white tabletop, lower white shelf, four angled pale wood legs. A wicker basket is shown on the lower shelf, but source does not prove it is included. Exact dimensions and wood composition cannot be verified visually; product.json lists size variants.
- Existing set overview: frames 1–2 show gray sofa/plain gray rug; frames 3–4 show light sofa/patterned rug. The one-room rule calls for a more stable room plan. Do not infer table geometry failure solely from the angle of its legs. The final Hero callout is above the table and should not be treated as a defect just because an overlay exists.
- New shared scene: a modest living room with muted sage sofa, warm gray woven rug, pale wall, low window at frame-left and soft daylight from left. White two-tier table centered on rug. A single mug and remote are recurring props; no basket as a product feature. Camera changes position around the table, not room.
- Reference mode A: attach `original/ref-512.webp` for all four calls. Do not copy the listing's cream sofa, patterned rug, laptop, flowers or camera composition.

## Before / after
The actual `build_gen_prompt` Hero output names the product and category, says to match the reference, asks for a casual phone photo and same room, forbids all logos/brand labels, and requests 1:1. It does not identify the two-tier structure or leg count, distinguish the basket as a prop, specify a consistent room, or reserve text space. The proposed drafts do.

| Check | Baseline | Skill-assisted draft |
|---|---|---|
| Product truth | generic exact-match line | white rounded top, lower shelf, four angled pale wood legs |
| Variant risk | not mentioned | no exact dimensions or unverified material claim |
| Scene continuity | “same room” only | sage sofa, gray rug, left window/light throughout |
| Shot roles | fixed labels | full table, tier detail, room scale, plausible placement |
| Product focus | unspecified | table remains recognizable in wide/context |
| Text-safe area | none | frame-specific quiet wall/rug, never across tabletop/legs |

## Four final prompt drafts — not executed

**01-hero.png**

> Create one square 1:1 Authentic Commercial UGC smartphone photo using the attached exact-item SY table reference as product truth. Show the complete rounded white tabletop, lower white shelf and four angled pale wood legs from a natural seated three-quarter viewpoint. Place the table centered on a warm gray woven rug in a modest living room with muted sage sofa, pale wall and low window at left; soft daylight comes from left. A mug and remote may sit modestly on the tabletop without hiding its shape. Keep the full table clearly dominant, with believable leg-to-floor support and shelf geometry. Reserve quiet pale wall above the sofa for later text. Do not copy the listing room, imply a basket is included, state a size/material, add branding, promotional text, clutter, blur or studio lighting.

**02-close-up.png**

> Create one square 1:1 Authentic Commercial UGC smartphone photo of the same SY table in the same sage-sofa living room. Use the listing reference to preserve the white rounded tabletop edge, lower white shelf and pale wood angled leg. Camera moves closer from seated height to show one rounded corner, one leg and the lower tier together without cropping away the construction relationship. Warm gray woven rug below, soft daylight from the left, pale wall and muted sage sofa softly behind. Keep realistic contact, thickness and perspective; do not invent drawers or extra braces. Leave a quiet upper-right wall patch for a later callout. No generated text, fake logo, deliberate blur or unnecessary props.

**03-wide-angle.png**

> Create one square 1:1 Authentic Commercial UGC smartphone photo of the same white two-tier SY table, still centered on the warm gray rug before the muted sage sofa. Use the listing image for rounded top, lower shelf and four angled pale wood legs. Camera steps back to a natural standing corner view showing the left window and pale wall, but the table remains the first recognizable subject and all four legs/supports remain plausible. Soft daylight from left. A mug and remote stay in their established places. Reserve quiet pale wall at upper right for later text. Do not make the room or sofa dominate, copy the listing decor, add an included basket claim, artificial branding or advertising look.

**04-context.png**

> Create one square 1:1 Authentic Commercial UGC smartphone photo of the same table in its fixed living room position: white rounded top, white lower shelf, four angled pale wood legs, warm gray rug, muted sage sofa, pale wall and left window light. A mug and remote on the table show ordinary use without claiming a size or tested strength. Camera looks from a slightly higher seated side angle; keep table construction and floor support legible, with table visually prominent. Leave an uncluttered wall/rug region at frame-left for a later callout, never across the tabletop edge or legs. No person, invented drawer, basket bundle implication, generated text, fake logo, blur, dirt or studio styling.

## Offline validation and limits
The drafts repeat one scene and preserve the visible two-tier structure while adapting the four canonical shot roles. They avoid the earlier room-shift risk without prescribing a footwear-specific rule. **Instruction consistency is pending** for the same mandatory `natural handheld shake` and `cluttered` phrases in AGENTS/CLAUDE; do not treat these drafts as production-ready until reconciled. Exact dimension, wood composition and accessory inclusion remain unverified; generated fidelity and final overlay placement still require actual QA.
