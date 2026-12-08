# Image generation workflow

Use one visual direction across the set, while keeping each deliverable a separate full-frame image.

## Four-image UGC album

Create exactly four separate square 1:1 Authentic Commercial UGC images for every post. Image 1 is the Hero: a clear view of the exact product in a clean believable real-home setting. Images 2–4 show other verified angles or visible details of the same product, in one consistent room. Record each image's role, prompt, source image and QA result in `image-generation.md`. Never add an unsupported feature just to fill the set.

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

1. Select the original product image from the research or post package.
2. Call the `image_gen` tool with that image as the reference and the shared visual direction in the prompt.
3. Review the generated output. The image is created by Codex and does not appear in ChatGPT web history.
4. Copy the generated file from the tool's output location (commonly `~/.codex/generated_images/<session>/`) into `output/research/02-candidates/YYYY-MM-dd/<item-id>-<product>/generated/` for a selected candidate (date = target post date in Asia/Bangkok). Use `output/research/image-tests/` for isolated tests. Move the package to `ready-to-post` only after its required checks pass.
5. Record `Codex image_gen`, prompt, reference path, generation time, tool-returned model/version if available, and filenames in `image-generation.md`. Do not invent a model/version value if the tool does not report one.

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
