# T09-B — QA Hardening and Pipeline Integration

**Status:** Implemented on `refactor/token-optimization`, pending owner review. Builds on T09; does not start T01-B or T02–T08.

## What changed

### `scripts/qa_assemble.py`

- Added `_dhash(image, hash_size=8)` — manual PIL-based dHash (difference hash) implementation. Resizes the loaded image to 9×8 grayscale via `Image.LANCZOS`, then computes 64 bits by comparing each adjacent pixel pair horizontally. No new library dependency; uses only PIL which was already required.
- Added `_hamming_distance(h1, h2)` — counts differing bits between two dHash integers.
- Added module-level constant `DHASH_DEFAULT_THRESHOLD = 8` (8 out of 64 bits ≈ 12.5% difference).
- Changed `_valid_image()` return type from `str | None` to `tuple[str, int] | None` — returns `(sha256_hex, dhash_int)`. Callers that only check for failure (the assembly output validation path) are unaffected because they test for `None` or check the `errors` list.
- Updated `validate()` to collect `near_duplicates` list (separate from `errors`). After collecting all four image hashes, it checks all pairwise Hamming distances. Pairs with distance ≤ threshold are added to `near_duplicates` with code `IMAGE_NEAR_DUPLICATE`, both image names, the distance, the threshold, and a detail message. Near-duplicates are **not** added to `errors` and do not cause `ok=False`; they require visual review.
- Updated `validate()` return type from `tuple[list, dict|None, dict|None]` to `tuple[list, list, dict|None, dict|None]` — the second element is `near_duplicates`.
- Updated early return in `validate()` (when product or post JSON is missing) to also include the empty `near_duplicates` list.
- Updated `run()` to accept `dhash_threshold` parameter, pass it to `validate()`, and include `near_duplicate_warnings` in the result dict.
- Updated `main()` to accept `--dhash-threshold` CLI argument and pass it to `run()`.

### `scripts/pipeline.py`

- Added `run_qa()` function: delegates entirely to `qa_assemble.run()`; prints JSON result and a human-readable near-duplicate warning summary; exits with the same code as `qa_assemble.run()`. Does not write to `ready-to-post`, `published` or any production path.
- Added `qa` subcommand to the argparse CLI with flags: `--source`, `--output`, `--check-only`, `--require-live`, `--dhash-threshold`. All flags map directly to `run_qa()` arguments.
- Updated module docstring to include `qa` subcommand usage examples.
- No changes to `prepare`, `assemble`, `status` or any existing production logic.

### `tests/test_qa_assemble.py`

Added `DHashTests` class with 7 new tests:

| Test | Purpose |
|------|---------|
| `test_dhash_identical_images_distance_zero` | Same image hash → 0 Hamming distance |
| `test_dhash_completely_different_images_high_distance` | Uniform black vs white → both hash to 0 (no gradient = 0 bits); verifies known dHash behavior for uniform images |
| `test_dhash_slightly_different_images_low_distance` | Images differing by 1 RGB value → distance ≤ default threshold |
| `test_hamming_distance_known_values` | Known bit patterns → expected distances |
| `test_near_duplicate_warning_reported_not_rejected` | threshold=64 forces warning → `ok=True`, `near_duplicate_warnings` non-empty, `failed_checks` empty |
| `test_near_duplicate_warning_absent_for_distinct_images` | Checkerboard patterns with different cell sizes → no warnings at threshold=8 |
| `test_real_t01a_images_no_near_duplicate_warnings_at_default_threshold` | Real T01-A 1254×1254 images → no warnings at threshold=8 (skips if local images absent) |

### `TOKEN_OPTIMIZATION_PLAN.md`

Updated T09 status and added T09-B checklist items.

## Commands and observed results

```bash
# Check-only via pipeline.py qa
python3 scripts/pipeline.py qa \
  --source output/research/image-tests/T01-A-2026-12-05-kades \
  --check-only
# -> ok=true, near_duplicate_warnings=[], elapsed_seconds=0.101 s

# Full assembly via pipeline.py qa
python3 scripts/pipeline.py qa \
  --source output/research/image-tests/T01-A-2026-12-05-kades \
  --output output/research/image-tests/T09B-assembled
# -> ok=true, elapsed_seconds=0.931 s

# --require-live flag
python3 scripts/pipeline.py qa \
  --source output/research/image-tests/T01-A-2026-12-05-kades \
  --check-only --require-live
# -> ok=false, OFFER_UNVERIFIED + COMMISSION_UNVERIFIED + LINK_UNVERIFIED

# Custom dHash threshold via pipeline.py qa
python3 scripts/pipeline.py qa \
  --source output/research/image-tests/T01-A-2026-12-05-kades \
  --check-only --dhash-threshold 12

# Direct CLI on qa_assemble.py (unchanged interface)
python3 scripts/qa_assemble.py \
  --source output/research/image-tests/T01-A-2026-12-05-kades \
  --check-only
```

## Tests

`python3 -m unittest discover -s tests -v` passed **28 tests** in **0.305 s**:
- 6 existing pipeline gate tests — all pass, no changes needed
- 15 existing T09 QA assembly tests — all pass; refactored `validate()` return tuple handled cleanly
- 7 new T09-B dHash tests — all pass, including the real T01-A fixture test

```
Ran 28 tests in 0.305s
OK
```

## Execution times (measured locally)

| Operation | Elapsed |
|-----------|---------|
| `--check-only` on T01-A real images (1254×1254) | 0.101 s |
| Full assembly on T01-A real images | 0.931 s |
| Full test suite (28 tests) | 0.305 s |

These are single-run observations on this machine. dHash computation adds negligible overhead over the existing SHA-256 path: images are already loaded and decoded for dimension/integrity checks; the dHash resize and comparison adds <1 ms per image at 1254×1254.

## T01-A dHash pairwise distances (default threshold=8)

Measured on actual T01-A 1254×1254 PNG images:

| Pair | Hamming distance |
|------|-----------------|
| 01-hero vs 02-close-up | 9 bits |
| 01-hero vs 03-wide-angle | 27 bits |
| 01-hero vs 04-context | 21 bits |
| 02-close-up vs 03-wide-angle | 30 bits |
| 02-close-up vs 04-context | 26 bits |
| 03-wide-angle vs 04-context | 18 bits |

Hero vs Close-up (9 bits) is the closest pair, just above the default threshold of 8. This is expected: both show the same Kades product from similar angles. The default threshold of 8 correctly does not flag them.

## Limitations

- dHash is an approximate perceptual metric. Visually different images can have low Hamming distance (e.g., two uniform-color images hash to the same value regardless of color). A `near_duplicate_warning` requires human visual inspection; it is not a definitive duplicate verdict.
- The threshold default of 8 was chosen based on T01-A observed distances. Different product photography styles or image generators may require tuning; the `--dhash-threshold` flag allows per-run override.
- Near-duplicate detection runs on the `generated/` images only, not on `annotated/` outputs. The annotated images are copies with text overlay and have different SHA-256 hashes but identical perceptual content; checking them would always produce false warnings.
- All T09 limitations documented in `T09_QA_ASSEMBLY_REPORT.md` apply: live offer, commission and affiliate link verification; visual product fidelity; scene and callout review remain human/AI gates.
- `imagehash` library is not installed; the manual PIL dHash avoids a new dependency. If a more robust perceptual hash (pHash, aHash, wHash) is needed in the future, `imagehash` can be added to `requirements.txt`.

## Remaining blockers

- T01-B (online baseline) still blocked by Affiliate browser background access.
- T02–T08 not started.
- No production package was modified. No image was generated. No Shopee or Playwright access occurred.
