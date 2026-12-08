# Adaptive four-shot plan

Canonical filenames and order stay fixed; the role is an intent, not a mandatory camera angle:

1. `01-hero.png`: immediate product recognition, whole verified form, clean background hierarchy. A wearable may be off-body or worn if identity remains clear.
2. `02-close-up.png`: one verified construction/material/control detail. If only a single reference view exists, crop into that visible region instead of inventing the hidden side.
3. `03-wide-angle.png`: show the product in an understandable room or scale context, still visually prominent. Avoid a room shot with a tiny product.
4. `04-context.png`: plausible use or placement. Do not imply measured performance, actual user experience or an included accessory without evidence.

For every frame specify camera viewpoint and depth, product visible area, verified feature, scene anchors, props, text-safe zone and forbidden invention. The safe zone is a planning hint for `overlay.py`, not generated text. Check that a typical 3–6-word callout at the proposed location would not hide the named detail, face, logo, port or silhouette. Validate placement on final annotated image.

Keep four separate square 1:1 outputs. A 2×2 preview is QA-only and never substitutes for album images. Preserve canonical names even when shot intent adapts.
