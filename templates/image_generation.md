# Image generation workflow

Use one visual direction across the set, while keeping each deliverable a separate full-frame image.

## Choose one image or an album

Choose the image count before generating and record the choice and reason in `image-generation.md`. Use `single` by default when the product is simple, one hero view explains it, source images are limited or conflict with the listing title, or additional frames would repeat the same information. Use an `album` of 3–4 images when multiple verified features, views, or use steps need to be shown and each image can serve a different purpose. A useful set is: hero, another angle, a visible detail, and a realistic use/scale view. Never add a feature just to fill the set.

When source evidence is ambiguous, pause on unverified claims and choose one image based only on what the reference clearly shows. The agent should state its recommendation and reason; the user can override the count before final packaging.

## Claude Code

1. Open the logged-in Chrome session through Chrome MCP.
2. Open ChatGPT web and upload the selected product's original image as reference.
3. Generate new product photos, review each one, then download the chosen files.
4. For a selected product intended for a future post, save the images under `output/research/candidates/YYYY-MM-dd/<item-id>-<product>/generated/` (the date research began in Asia/Bangkok) beside its `original/`, `product.json`, caption draft, and `image-generation.md`. Use `output/research/image-tests/` only for exploratory images that are not attached to a selected candidate. Move the package to `ready-to-post` only after its required checks pass.
5. Record the ChatGPT conversation URL, prompt, reference path, generation time, and downloaded filenames in `image-generation.md`.

## Codex

1. Select the original product image from the research or post package.
2. Call the `image_gen` tool with that image as the reference and the shared visual direction in the prompt.
3. Review the generated output. The image is created by Codex and does not appear in ChatGPT web history.
4. Copy the generated file from the tool's output location (commonly `~/.codex/generated_images/<session>/`) into `output/research/candidates/YYYY-MM-dd/<item-id>-<product>/generated/` for a selected candidate (date = research start in Asia/Bangkok). Use `output/research/image-tests/` only for exploratory images unrelated to a selected candidate. Move the package to `ready-to-post` only after its required checks pass.
5. Record `Codex image_gen`, prompt, reference path, generation time, tool-returned model/version if available, and filenames in `image-generation.md`. Do not invent a model/version value if the tool does not report one.

## Shared rules

- Do not use the Shopee listing image as a publishable image; use it only as a reference.
- Preserve the product's visible shape, color, logo, and construction. Do not add unsupported features, text, prices, or claims.
- For a four-image Facebook album, create four separate images of the same product in the same palette and lighting. Vary the camera angle or scene modestly; do not return a four-panel collage.
- Keep an album in one identifiable room and background by default. Reuse the same visible room cues (furniture, window, floor, light direction and palette) across frames; vary camera angle, crop or product view instead of moving to a different room. Keep any recurring person or animal the same identifiable individual across frames (coat/color, face and other defining traits); vary pose only. If the concept requires different settings, keep them within the same home and record the reason in `image-generation.md`.
- Use the same Sub ID for all images in one post. Click tracking is for the post's shared link, not for each image.
- Keep exploratory image tests separate from selected candidate assets. After the package passes checks, schedule it in Facebook and let STP review the scheduled post before publication.

## Provenance log example

```markdown
# Image generation log
- Product ID / item ID:
- Provider: ChatGPT web (Claude Code) | Codex image_gen
- Generated at:
- Reference image:
- Conversation URL: (ChatGPT web only, when available)
- Model/version: (only if reported by the tool)
- Image count mode: single | album
- Recommended count and reason:
- Prompt:
- Output files:
- Review notes:
```
