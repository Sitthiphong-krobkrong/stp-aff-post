# Image generation workflow

Use one visual direction across the set, while keeping each deliverable a separate full-frame image.

## Per-product shot brief — read before generating

Every candidate folder contains `image-generation.md` with two purposes:
1. **Input spec** — must be read *before* calling `image_gen`
2. **Provenance log** — filled *after* generating

Before building any prompt, open `image-generation.md` and extract:
- **Product shape** — exact visible features, colors, logo placement
- **Grounding** — required positive phrase (`resting firmly on…, casting soft shadow`) and negative block to prevent floating/scale issues
- **Scene** — the one consistent room/setting to use across all 4 images
- **4 shots** — specific description of what each image must distinctly show

Build each prompt from those fields. Do not use a generic product name alone.

If the candidate has no per-product brief yet, apply the default roles below.

### Default shot roles (when no per-product brief exists)

| File | Role | What it must distinctly show |
|------|------|------------------------------|
| `01-hero` | Full product view | Complete product in scene — full shape, all key colors, logo visible. Medium shot. Product grounded on surface. |
| `02-close-up` | Tight detail | Camera significantly **closer** than hero. Focus on one specific feature: a dial, logo, texture, button, or joint visible in the reference. Must look clearly different from hero. |
| `03-wide-angle` | Room context | Wider frame than hero — room elements (furniture, window, floor) visible alongside product. Product still dominant; not a room photo with a tiny product in the corner. |
| `04-context` | Use in action | Product being used or showing what it does: food inside a cooker, a person near a fan, spray being applied, a bag being packed. Must be the most different shot from hero. |

---

## Four-image UGC album

Create exactly four separate square 1:1 Authentic Commercial UGC images for every post. Image 1 is the Hero: a clear view of the exact product in a clean believable real-home setting. Images 2–4 each play a distinct role (close-up / wide-angle / context) as defined in the per-product brief or default roles above — they must be visually different from each other and from the hero. Record each image's role, prompt, source image and QA result in `image-generation.md`. Never add an unsupported feature just to fill the set.

Keep the product or intended product detail as the clear subject of every frame, including the wide-angle image. Use the room and a few everyday objects for context without letting them dominate. Describe the same room landmarks, light, palette, and key props in all four prompts; change the camera angle or distance to vary the shots. Avoid rigid product-size percentages that could make real-world proportions look wrong.

After the four separate album images, create `combined-preview.png` as a plain 2×2 grid for QA. Do not create `combined-preview-with-callouts.png`. The preview is not a Facebook album image. Preserve the product and scene from each source frame and record the preview filename in `image-generation.md`.

When source evidence is ambiguous, keep selected post work under `output/research/03-qa-pending/` until four faithful images can pass QA. Do not use a listing image as a publishable frame or claim that a three-image set is ready.

## Claude Code

1. Access the logged-in Chrome session through Chrome MCP only if it can run in the background without opening, focusing, or switching a visible browser window or tab. Otherwise record the image step as blocked; do not fall back to a visible browser unless STP explicitly requests it for that run.
2. Use ChatGPT web in that background session and upload the selected product's original image as reference.
3. Generate new product photos, review each one, then download the chosen files.
4. For a selected product intended for a future post, save the images under `output/research/02-candidates/YYYY-MM-dd/<item-id>-<product>/generated/` (the target post date in Asia/Bangkok) beside its `original/`, `product.json`, caption draft, and `image-generation.md`. Store the research start date in metadata. Use `output/research/image-tests/` for isolated tests. Move the package to `ready-to-post` only after its required checks pass.
5. Record the ChatGPT conversation URL, prompt, reference path, generation time, and downloaded filenames in `image-generation.md`.

## Codex

1. **Read `image-generation.md` in the candidate folder first.** Extract Product shape, Grounding (positive phrase + negative block), Scene, and 4 shot descriptions. If the file has no shot brief section yet, use the default shot roles table above.
2. Select `original/ref-512.webp` as the reference image (must be max 512×512; resize with `sips` or PIL if only a larger file exists).
3. Build a prompt for each shot using the brief + 3-part UGC template: (1) scene authenticity — include 1–2 casual everyday objects suggesting the space is lived-in (e.g. a glass of water, remote, book, chopsticks, small plate), (2) `natural smartphone photo, clear product, believable scale and perspective, realistic contact and light, product resting firmly on surface with soft shadow underneath, one-directional natural light from window or single ambient source creating realistic uneven shadows`, (3) negative block `NOT studio lighting, NOT advertising style, NOT artificial clutter, NOT dirt, NOT deliberate blur or camera shake, NOT invented product details, NOT fake logos or promotional text, NOT floating, NOT hovering above surface, NOT unrealistic scale, NOT showroom, NOT interior design magazine photo, NOT CGI, NOT 3D render, NOT perfectly even lighting, NOT symmetrical composition`. Include the surface-specific grounding phrase from the brief in every prompt. For electric/wired appliances, include in every shot: `power cord visible exiting from [base/back] of the [product], running naturally along the [floor/counter] and off-frame toward an outlet` — never hide the cord. For 04-context, include every prop/person the brief specifies (food inside a cooker, person near a fan, etc.) — do not generate another hero shot with a different label. Do not force a product size percentage; use `clearly visible, medium shot` instead.
4. Generate 01-hero first (1 call), then 02/03/04 together in parallel (3 calls). All 4 use ref-512 as reference — do not use the hero image as reference for 02-04.
5. Review each output: product shape/color/logo matches reference; each shot is visually distinct from the others; no floating/scale issues.
6. Copy accepted files into `generated/`.
7. Record `Codex image_gen`, prompt used for each shot, reference path, generation time, model/version if reported by the tool, and output filenames in `image-generation.md`. Do not invent a model/version value.

## Shared rules

- Do not use the Shopee listing image as a publishable image; use it only as a reference.
- Treat any listing or user-provided reference photo as evidence for the product only. Preserve its visible product details and genuine logos, but do not reproduce its setting, background, camera angle, or composition. Create a distinct UGC scene that follows STP's requested time of day and mood, and keep that new scene consistent across the album.
- Preserve the product's visible shape, color, genuine logo, and construction. Do not add unsupported features, fake logos, text, prices, or claims. Use natural phone perspective and believable contact/light; do not deliberately add dirt, clutter, blur or shake to imitate UGC. Plan a quiet text-safe area without rendering text into the generated image.
- For every Facebook album, create four separate UGC images of the same product in the same palette and lighting. Put the Hero first in `post.json` and in the Facebook upload order. Vary the camera angle or crop modestly; do not use the combined preview as an album image.
- Keep an album in one identifiable room and background by default. Reuse the same visible room cues (furniture, window, floor, light direction and palette) across frames; vary camera angle, crop or product view instead of moving to a different room. Keep any recurring person or animal the same identifiable individual across frames (coat/color, face and other defining traits); vary pose only. If the concept requires different settings, keep them within the same home and record the reason in `image-generation.md`.
- Use the same Sub ID for all images in one post. Click tracking is for the post's shared link, not for each image.
- Keep exploratory image tests separate from selected candidate assets. After the package passes checks, give it to STP to schedule and review in Facebook before publication.

## Provenance log example

```markdown
# Image generation log
- Product ID / item ID:
- Provider: ChatGPT web (Claude Code) | Codex image_gen
- Generated at:
- Reference image:
- Conversation URL: (ChatGPT web only, when available)
- Model/version: (only if reported by the tool)
- Image count mode: four separate square UGC album images plus one plain `combined-preview.png` for QA
- Image roles: 1 Hero; 2–4 verified angles or details
- Prompt for each image:
- Output files in upload order:
- Review notes:
```
