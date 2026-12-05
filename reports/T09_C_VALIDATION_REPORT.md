# T09-C — Validation Hardening and Benchmark Preparation

**Status:** Implemented on `refactor/token-optimization`, pending owner review. Builds on T09-B; does not start T01-B or T02–T08.

## What changed

### `scripts/qa_assemble.py`

- Added `_validate_threshold(value)`: raises `ValueError` if `value` is not a plain `int` in `[0, 64]`. Rejects `bool` subclasses (Python `True`/`False` are `int` subclasses; accepting them silently would be misleading).
- `validate()` now calls `_validate_threshold(dhash_threshold)` before any other work. Callers that pass an invalid value receive a clear `ValueError` instead of silent wrong behavior.
- `run()` validates the threshold before building the full result dict. Invalid threshold → early return with `ok=False`, `INVALID_THRESHOLD` in `failed_checks`, nonzero exit code, and a machine-readable JSON response with the same shape as a normal run result.
- Added `_cli_threshold_type(value)` argparse type function. Passes `argparse.ArgumentTypeError` with the `0–64` range message on invalid input; `argparse` exits with code 2.
- `main()` changed `--dhash-threshold` from `type=int` to `type=_cli_threshold_type`.

### `scripts/pipeline.py`

- Removed `from scripts.qa_assemble import DHASH_DEFAULT_THRESHOLD` from the top of `main()`. Previously, every call to `pipeline.py` (including `prepare`, `assemble`, `status`) triggered an unconditional import of `qa_assemble`, which in turn imports `PIL` and other modules. Now `qa_assemble` is imported only inside the `qa` branch.
- Added local constant `_QA_DHASH_DEFAULT = 8` with a comment requiring it to stay in sync with `qa_assemble.DHASH_DEFAULT_THRESHOLD`. Used as the default for `--dhash-threshold` in the `qa` subparser.
- Added `_qa_threshold_type(value)` argparse validator (identical logic to `qa_assemble._cli_threshold_type`). The duplicate is intentional: it keeps the validator self-contained inside `main()` without importing `qa_assemble` for `prepare`/`assemble`/`status`.
- Changed `--dhash-threshold` in `qa_parser` from `type=int` to `type=_qa_threshold_type`.

### `tests/test_qa_assemble.py`

**Renamed test:**

| Old name | New name |
|----------|----------|
| `test_dhash_completely_different_images_high_distance` | `test_dhash_uniform_images_always_hash_to_zero` |

The old name was misleading: the test documented that uniform solid-color images (black, white) produce a dHash of 0 — not a high distance. The old docstring incorrectly stated "ต้องมี dHash distance สูง (> 32 bits)". The new name and docstring correctly describe the dHash edge case: uniform images have zero horizontal gradient in every row, so every bit is 0 regardless of the image's overall brightness. Added explicit assertions for `h_black == 0` and `h_white == 0`.

**Added `ThresholdValidationTests` (7 tests):**

| Test | What it checks |
|------|----------------|
| `test_threshold_minus_one_raises_value_error` | `validate()` raises `ValueError` for threshold=-1 |
| `test_threshold_zero_accepted` | threshold=0 is valid; `INVALID_THRESHOLD` absent from result |
| `test_threshold_eight_is_default` | `DHASH_DEFAULT_THRESHOLD == 8` |
| `test_threshold_sixtyfour_accepted` | threshold=64 is valid; `INVALID_THRESHOLD` absent |
| `test_threshold_sixtyfive_raises_value_error` | `validate()` raises `ValueError` for threshold=65 |
| `test_run_invalid_threshold_returns_error_dict_nonzero_exit` | `run()` returns `ok=False`, `INVALID_THRESHOLD`, exit 1, JSON-serializable result |
| `test_run_invalid_threshold_boolean_rejected` | `run()` with `threshold=True` (bool) returns `INVALID_THRESHOLD` |

**Added `JsonOutputTests` (2 tests):**

| Test | What it checks |
|------|----------------|
| `test_json_output_parseable_with_near_duplicate_warnings` | Result with threshold=64 (forces warnings) is JSON-serializable; warnings have required fields |
| `test_json_output_parseable_when_ok` | Result of a passing run is JSON-serializable; `ok=True`, `failed_checks=[]` |

**Added `BackwardCompatTests` (3 tests):**

| Test | What it checks |
|------|----------------|
| `test_pipeline_status_runs_without_importing_qa_assemble` | `pipeline.py status` does not raise `ImportError` or `ModuleNotFoundError` |
| `test_pipeline_qa_invalid_threshold_exits_nonzero` | `pipeline.py qa --dhash-threshold 99` exits nonzero |
| `test_pipeline_qa_threshold_out_of_range_argparse_error` | `pipeline.py qa --dhash-threshold -1` exits nonzero and stderr contains `0–64` |

### `TOKEN_OPTIMIZATION_PLAN.md`

Updated T09-B section to reconcile test count (28 total across both files). Added T09-C checklist.

## Regression test results

```
tests/test_pipeline_gates.py  ......    6/6
tests/test_qa_assemble.py     ........  34/34
Total: 40 passed, 0 failed in 0.67 s
```

Previous count reconciliation:
- T09 original report: test count not explicitly stated.
- T09-B commit message: "7 new DHashTests (22 total)" — this counted only `test_qa_assemble.py`. The T09-B report correctly cited 28 total (6 pipeline gates + 22 qa_assemble).
- T09-C: 12 new tests (ThresholdValidationTests ×7, JsonOutputTests ×2, BackwardCompatTests ×3). Total: 6 + 34 = **40 tests**.

## Backward compatibility

| Command | Before T09-C | After T09-C | Result |
|---------|-------------|-------------|--------|
| `pipeline.py status` | Loaded qa_assemble | Does not load qa_assemble | Identical output, faster import |
| `pipeline.py prepare ...` | Loaded qa_assemble | Does not load qa_assemble | Unchanged behavior |
| `pipeline.py assemble ...` | Loaded qa_assemble | Does not load qa_assemble | Unchanged behavior |
| `pipeline.py qa --check-only ...` | No threshold validation | Validates 0–64 | Rejects out-of-range before running |
| `qa_assemble.py --dhash-threshold -1` | Argparse accepted (int); wrong behavior | Argparse rejects, exit 2 | Correct rejection |
| `qa_assemble.validate(..., dhash_threshold=99)` | No validation | `ValueError` | Correct rejection |

## Limitations

Same as T09-B. No new limitations introduced.

## Remaining blockers

- Token benchmark (`reports/T09_TOKEN_BENCHMARK_PLAN.md`) prepared but not executed. Requires a comparable AI-driven run against the same T01-A inputs.
- T01-B still blocked by Affiliate browser background access.
- T02–T08 not started.
- No production package was modified. No image was generated. No Shopee or Playwright access occurred.
