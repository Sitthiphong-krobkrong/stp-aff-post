# T01-A offline QA — test package only

**Visual QA:** PASS for this offline experiment. Four distinct square 1254×1254 generated frames; Hero shows the entire product; close-up, wider view and hand-held context vary distance/use. Product remains pastel pink with broad rounded open handle, rounded body and visible seam against the saved listing reference. All frames share the same wood floor, cream wall, gray mat and morning light. No listing image was substituted for a generated frame. One visible-detail Thai callout appears on each annotated frame. Plain `combined-preview.png` was inspected.

**Caption/package checks:** PASS. `caption.txt` equals `post.json.caption`, contains exactly three hashtags and ends with `พิกัด: <saved affiliate link>`. `post.json.image_paths` lists the four existing annotated images in album order. `package_type=offline_test_only`, `publish_allowed=false`; no Facebook action occurred.

**Commercial QA:** PENDING. Offer, selected variant price, social-channel commission and affiliate short-link destination were **not checked live** in T01-A. The source `product.json` contains a historical 2026-12-04 check only. This test package must not enter `ready-to-post`.
