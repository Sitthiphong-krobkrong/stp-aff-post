# T01-A offline image generation — Kades 41208544581

- Purpose: controlled **test only**; never schedule or publish this package.
- Source product and listing reference: `output/ready-to-post/2026-12-06_0700-kades-soft-kettlebell/product.json` and its `original/listing-reference.webp`.
- Input reference: `original/ref-512.webp` (512×512). Reference fixes product identity only; a new room and camera composition were used.
- Provider: Codex `image_gen`; the tool did not report image token usage or model version.
- 01 Hero: one call using resized listing reference; tool execution 19.4 s; selected `generated/01-hero.png`.
- 02 Close-up, 03 Wide Angle, 04 Context: three calls in one `Promise.all` using resized listing reference **and Hero** for continuity, as explicitly requested for T01-A; batch tool execution 69.5 s. All three selected in album order.
- Generated 4, selected 4, observed image retries 0. No listing image used as an upload image.
- Shared visual direction and intended per-image roles: `image-prompts.md`. Exact submitted text is retained in the Codex session log `01a24614-995d-7c42-9fde-6e904473d882`.
- `generated/combined-preview.png` is a plain 2×2 QA artifact only. `annotated/` holds the four test upload-order images after `scripts/overlay.py`.
- This T01-A prompt setup differs from the standing AGENTS.md reference rule (which uses only `ref-512.webp` for images 02–04) because the latest task explicitly requested Hero as an additional reference. Keep that difference when comparing future runs.
