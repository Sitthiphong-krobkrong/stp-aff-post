# T09-G — Production Workflow Alignment

**Date:** 2026-12-05
**Branch:** `refactor/t09-production-alignment`
**Status:** Implemented — pending review.

---

## 1. Background

T09-P Production Pilot found that all existing real-product packages fail structural QA with
10 errors across 5 root causes:

| Root Cause | Error Codes |
|------------|-------------|
| Non-canonical image names (`02-use.png`, `03-detail.png`, `04-lifestyle.png`) | `IMAGE_SET_INVALID`, `IMAGE_ORDER_INVALID`, `IMAGE_MISSING`×3, `CALLOUT_SET_INVALID` |
| Missing `package_type` field | `UNSAFE_SOURCE` |
| Missing `publish_allowed: false` | `UNSAFE_SOURCE` |
| `caption` null in `post.json` | `CAPTION_MISSING` |
| `product_name` in `post.json` ≠ `product.json` | `PRODUCT_NAME_MISMATCH` |

These packages were created before T09 defined naming and schema requirements. T09 structural QA
correctly detected all gaps; the fix is to enforce requirements on new packages going forward,
not to retroactively fix existing ones.

---

## 2. Changes

### 2.1 `scripts/qa_assemble.py`

**New constants** (after `DHASH_DEFAULT_THRESHOLD = 8`):
```python
PRODUCTION_QA_PENDING = "production_qa_pending"
VALID_PACKAGE_TYPES = frozenset({"offline_test_only", PRODUCTION_QA_PENDING})
```

**`UNSAFE_SOURCE` check** — now accepts both `offline_test_only` and `production_qa_pending`:
```python
if post.get("package_type") not in VALID_PACKAGE_TYPES or post.get("publish_allowed") is not False:
    errors.append(_error("UNSAFE_SOURCE", "post.json",
                         "package_type must be offline_test_only or production_qa_pending; "
                         "publish_allowed must be false"))
```

**Assembly block for `production_qa_pending`** — returns `PRODUCTION_ASSEMBLY_NOT_ALLOWED` if
assembly (`--output`) is requested on a `production_qa_pending` package:
```python
if post is not None and post.get("package_type") == PRODUCTION_QA_PENDING:
    result["failed_checks"].append(_error(
        "PRODUCTION_ASSEMBLY_NOT_ALLOWED", str(source),
        "production_qa_pending packages support --check-only only; "
        "assembly is for offline_test_only packages",
    ))
```

**`IMAGE_NAMES` tuple** — canonical names enforced by existing `IMAGE_SET_INVALID` check:
```python
IMAGE_NAMES = ("01-hero.png", "02-close-up.png", "03-wide-angle.png", "04-context.png")
```

### 2.2 `tests/test_qa_assemble.py`

**+2 tests to `QAAssembleTests`:**
- `test_product_name_mismatch_fails` — `product_name` mismatch → `PRODUCT_NAME_MISMATCH`
- `test_noncanonical_image_names_fail` — renamed image (`02-use.png`) → `IMAGE_SET_INVALID`

**+5 tests in new `ProductionQAPendingTests` class:**
- `test_production_qa_pending_check_only_passes` — valid `production_qa_pending` check-only passes
- `test_production_qa_pending_assembly_rejected` — `--output` on `production_qa_pending` → `PRODUCTION_ASSEMBLY_NOT_ALLOWED`
- `test_production_qa_pending_requires_publish_allowed_false` — missing `publish_allowed` → `UNSAFE_SOURCE`
- `test_missing_package_type_fails_unsafe_source` — no `package_type` → `UNSAFE_SOURCE`
- `test_unknown_package_type_fails_unsafe_source` — unknown type → `UNSAFE_SOURCE`

### 2.3 Documentation

| File | Change |
|------|--------|
| `AGENTS.md` | Added canonical image names and package schema fields to step 4 |
| `CLAUDE.md` | Added `## Package schema` section with required fields table |
| `WORKFLOW.md` | Added `## Package Lifecycle` section with state diagram, package types, required fields, and canonical names; updated Feature Status table |
| `README.md` | Added `## Package Schema` section with fields table and enforcement note |
| `TOKEN_OPTIMIZATION_PLAN.md` | Added T09-P and T09-G status entries; updated status summary table |

---

## 3. Regression Tests

```
tests/test_pipeline_gates.py  ......    6 / 6
tests/test_qa_assemble.py     .........  41 / 41
Total: 47 passed, 0 failed
```

Previous total: 40 (T09-C). New tests: +7.

---

## 4. Backward Compatibility

- **`offline_test_only` packages**: unaffected — still accepted by `UNSAFE_SOURCE` gate and
  still support assembly (`--output`).
- **`prepare` / `assemble` / `status` subcommands**: not changed; lazy import of `qa_assemble`
  unchanged.
- **Existing test fixture** (`reports/evidence/T01-A/test-package/`): `package_type=offline_test_only`;
  all 40 prior tests still pass.
- **CLI interface**: no new required flags; `--dhash-threshold` unchanged.

---

## 5. What Is NOT Changed

- Existing production packages in `output/ready-to-post/` and `output/published/` are not modified.
- `PROTECTED_SOURCE` gate (blocking ready-to-post and published as QA source) is unchanged.
- Visual QA remains AI-driven; `production_qa_pending` check-only validates structural rules only.
- No images were generated. No Shopee or Facebook access. No publishing gates weakened.

---

## 6. Known Limitations

- Existing ready-to-post packages created before T09-G still use non-canonical image names.
  They will fail structural QA. These require manual migration or separate handling outside T09 scope.
- `production_qa_pending` check-only validates all structural rules but cannot verify affiliate
  link live redirect or social-channel commission (live offer verification remains T01-B scope).
- Token measurement for T09-G workflow changes (new packages) requires a live pilot with a
  real-product package using the new schema; not executed in this branch.

---

## 7. Files Changed

```
AGENTS.md                  |  +5
CLAUDE.md                  | +11
README.md                  | +17
TOKEN_OPTIMIZATION_PLAN.md | +26 / -2
WORKFLOW.md                | +31
scripts/qa_assemble.py     | +31 / -5
tests/test_qa_assemble.py  | +88
7 files changed, 199 insertions(+), 10 deletions(-)
```
