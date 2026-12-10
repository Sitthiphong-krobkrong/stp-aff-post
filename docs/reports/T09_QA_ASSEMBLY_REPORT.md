# T09 — Deterministic offline QA and package assembly

**Status:** Implemented on `refactor/token-optimization`, pending owner review. T01 remains partially completed; T01-B and T02–T08 were not started.

## What changed

- `scripts/qa_assemble.py` adds an offline CLI with JSON results (`ok`, `failed_checks` with codes/paths, `pending_checks`, `publish_allowed`, output path and elapsed seconds). Failures exit 1. It reads an existing test package and writes a new isolated package under `output/research/image-tests/` only.
- The command checks four named images in Hero, Close-up, Wide Angle and Context order. It decodes each image, checks square dimensions and SHA-256 distinctness, and rejects extra image files. It checks item/name/link/Sub ID consistency, listing and resized reference files, exactly three hashtags before the final CTA, matching captions, and one structurally valid callout per image.
- Assembly copies validated inputs to a staging directory, calls the existing `build_grid` and `overlay_package` functions, verifies the produced images, then renames the completed directory to its new test path. Existing output returns `OUTPUT_EXISTS`; the command does not overwrite it. The result stays `offline_test_only`, `publish_allowed=false`, with live and manual visual checks pending.
- `--require-live` makes recorded same-day offer, social commission and affiliate link evidence mandatory. It fails on the T01-A snapshot with `OFFER_UNVERIFIED`, `COMMISSION_UNVERIFIED` and `LINK_UNVERIFIED`. This flag does not promote any package to production.

## Commands and observed results

```bash
python3 scripts/qa_assemble.py \
  --source output/research/image-tests/T01-A-2026-12-05-kades \
  --check-only

python3 scripts/qa_assemble.py \
  --source output/research/image-tests/T01-A-2026-12-05-kades \
  --output output/research/image-tests/T09-2026-12-05-kades-assembled

python3 scripts/qa_assemble.py \
  --source output/research/image-tests/T01-A-2026-12-05-kades \
  --check-only --require-live
```

The first command returned `ok=true` and checked 4 images. The second created 4 generated album images, 4 annotated images, a plain preview, caption, product metadata and `post.json` with `publish_allowed=false`; its own `elapsed_seconds` was **0.925 s** on this machine. Running the second command again exited 1 with `OUTPUT_EXISTS` and left the existing output intact. The third command exited 1 with the three live-verification errors above; it wrote nothing. These are local execution observations, not token or cost savings.

## Tests

`python3 -m unittest discover -s tests -v` passed **21 tests**: 6 existing pipeline tests and 15 new T09 tests. The new tests cover the local T01-A Kades full-image fixture, synthetic offline assembly, missing/duplicate/corrupt/non-square/extra images, wrong order, missing/escaping reference, invalid caption, unverified live data, unsafe publish flag, output outside the test root and safe rerun. `python3 -m py_compile scripts/qa_assemble.py` passed. The real full-image fixture is ignored by Git, so that one test skips when those local files are absent; the synthetic tests remain runnable in a clean checkout.

## Gates and limits

The command deliberately leaves visual product fidelity, scene consistency, callout meaning/placement and readability for human/AI review. SHA-256 detects identical files, not visually near-duplicate images. Recorded live checks cannot by themselves prove Shopee data is current; T01-B still requires background Affiliate access. No `ready-to-post` or `published` directory is a valid output target, and no publishing action exists in this command. Existing `pipeline.py`, `package.py`, `overlay.py`, `combined_preview.py` CLIs and Hero + 3 parallel image generation are unchanged. No image generation calls or Shopee/Playwright access occurred in T09.

## Changed files

`scripts/qa_assemble.py`, `tests/test_qa_assemble.py`, `TOKEN_OPTIMIZATION_PLAN.md`, this report, and a shared-memory handoff note. The local T09 output under `output/research/image-tests/` is ignored by Git; production packages and the existing untracked `stp_picks.db` were not modified.
