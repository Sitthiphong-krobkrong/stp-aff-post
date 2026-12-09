"""Deterministic offline QA and isolated test-package assembly.

This command never promotes a package to ready-to-post. Visual fidelity,
callout placement and live commercial checks remain separate review gates.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import re
import shutil
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, UnidentifiedImageError

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.combined_preview import build_grid
from scripts.overlay import overlay_package


IMAGE_NAMES = (
    "01-hero.png",
    "02-close-up.png",
    "03-wide-angle.png",
    "04-context.png",
)
OFFLINE_TEST_ROOT = Path("output/research/image-tests")
LIVE_PENDING = ("live_offer", "live_social_commission", "live_affiliate_link_destination")
MANUAL_PENDING = ("visual_product_fidelity", "scene_and_callout_review")
HASHTAG_RE = re.compile(r"(?<!\S)#[^\s#]+")

# dHash default threshold: จำนวน bits ที่ต่างกันมากกว่านี้ถือว่าไม่ซ้ำ
# 8 bits = ผิดพลาดได้ ~12.5% ของ 64 bits; ค่าเริ่มต้น conservative สำหรับ near-duplicate
DHASH_DEFAULT_THRESHOLD = 8

# Package types ที่ structural QA ยอมรับ — ทั้งคู่ต้องมี publish_allowed=false เสมอ
# offline_test_only: test fixture ถาวร ไม่เผยแพร่ได้; รองรับ check-only และ assembly
# production_qa_pending: package สินค้าจริงระหว่าง QA; รองรับ check-only เท่านั้น
PRODUCTION_QA_PENDING = "production_qa_pending"
VALID_PACKAGE_TYPES = frozenset({"offline_test_only", PRODUCTION_QA_PENDING})


def _validate_threshold(value: int) -> None:
    """ตรวจสอบ dhash_threshold ให้เป็น int อยู่ในช่วง 0–64 (inclusive)"""
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 64:
        raise ValueError(f"dhash_threshold ต้องเป็น integer 0–64, ได้รับ: {value!r}")


def _dhash(image: Image.Image, hash_size: int = 8) -> int:
    """คำนวณ dHash (difference hash) จาก PIL Image ที่โหลดแล้ว
    คืนค่า 64-bit integer (hash_size=8 -> 8x8 = 64 bits)
    """
    small = image.convert("L").resize((hash_size + 1, hash_size), Image.LANCZOS)
    pixels = list(small.tobytes())
    bits = 0
    for row in range(hash_size):
        for col in range(hash_size):
            left = pixels[row * (hash_size + 1) + col]
            right = pixels[row * (hash_size + 1) + col + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return bits


def _hamming_distance(h1: int, h2: int) -> int:
    """นับจำนวน bits ที่ต่างกันระหว่าง 2 hash"""
    return bin(h1 ^ h2).count("1")


def _error(code: str, path: str, detail: str = "") -> dict:
    return {"code": code, "path": path, "detail": detail}


def _read_json(path: Path, errors: list[dict]) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        errors.append(_error("INVALID_JSON", str(path), str(exc)))
        return None
    if not isinstance(data, dict):
        errors.append(_error("INVALID_JSON_OBJECT", str(path)))
        return None
    return data


def _inside(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def _valid_image(
    path: Path, errors: list[dict], *, square: bool
) -> tuple[str, int] | None:
    """ตรวจว่าไฟล์ภาพถูกต้อง คืนค่า (sha256_hex, dhash_int) หรือ None ถ้าล้มเหลว"""
    if not path.is_file():
        errors.append(_error("IMAGE_MISSING" if square else "REFERENCE_MISSING", str(path)))
        return None
    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            width, height = image.size
            image.load()
            dh = _dhash(image)
    except (OSError, ValueError, UnidentifiedImageError) as exc:
        errors.append(_error("IMAGE_DECODE_FAILED", str(path), str(exc)))
        return None
    if square and (width == 0 or width != height):
        errors.append(_error("IMAGE_NOT_SQUARE", str(path), f"{width}x{height}"))
    return hashlib.sha256(path.read_bytes()).hexdigest(), dh


def _source_file(source: Path, relative: str, errors: list[dict]) -> Path | None:
    path = source / relative
    if not _inside(path.resolve(), source):
        errors.append(_error("SOURCE_PATH_ESCAPE", str(path)))
        return None
    return path


def _check_live(product: dict, errors: list[dict], item_id: str) -> None:
    today = datetime.now(ZoneInfo("Asia/Bangkok")).date()
    for key, code in (
        ("offer_live_check", "OFFER_UNVERIFIED"),
        ("social_commission_live_check", "COMMISSION_UNVERIFIED"),
        ("affiliate_link_destination_check", "LINK_UNVERIFIED"),
    ):
        check = product.get(key)
        if not isinstance(check, dict):
            errors.append(_error(code, f"product.json:{key}", "missing check"))
            continue
        raw_date = check.get("checked_at")
        try:
            checked_at = datetime.fromisoformat(str(raw_date))
            check_date = checked_at.astimezone(ZoneInfo("Asia/Bangkok")).date() if checked_at.tzinfo else None
        except ValueError:
            check_date = None
        verified = check.get("verified") is True if key != "affiliate_link_destination_check" else (
            check.get("checked") is True and check.get("item_id_match") is True
            and check.get("sub_id_match") is True
        )
        if not verified or check_date != today or str(check.get("item_id", "")) != item_id:
            errors.append(_error(code, f"product.json:{key}", "requires same-day verified item evidence"))
    estimate = product.get("commission_estimate_at_offer_display_price_thb")
    if not isinstance(estimate, (int, float)) or isinstance(estimate, bool) or estimate < 20:
        errors.append(_error("COMMISSION_GATE_FAILED", "product.json:commission_estimate_at_offer_display_price_thb"))


def validate(
    source: Path,
    *,
    require_live: bool = False,
    dhash_threshold: int = DHASH_DEFAULT_THRESHOLD,
) -> tuple[list[dict], list[dict], dict | None, dict | None]:
    _validate_threshold(dhash_threshold)
    errors: list[dict] = []
    near_duplicates: list[dict] = []
    product = _read_json(source / "product.json", errors)
    post = _read_json(source / "post.json", errors)
    caption_path = source / "caption.txt"
    try:
        caption = caption_path.read_text(encoding="utf-8").rstrip("\r\n")
    except (OSError, UnicodeError) as exc:
        errors.append(_error("CAPTION_MISSING", str(caption_path), str(exc)))
        caption = None
    if product is None or post is None:
        return errors, near_duplicates, product, post

    item_id = str(product.get("item_id", ""))
    if not item_id.isdigit() or str(post.get("item_id", "")) != item_id:
        errors.append(_error("ITEM_ID_MISMATCH", "product.json/post.json:item_id"))
    if not product.get("product_name") or product.get("product_name") != post.get("product_name"):
        errors.append(_error("PRODUCT_NAME_MISMATCH", "product.json/post.json:product_name"))
    link = product.get("affiliate_link")
    if not isinstance(link, str) or not link.startswith("https://s.shopee.co.th/"):
        errors.append(_error("AFFILIATE_LINK_INVALID", "product.json:affiliate_link"))
    if not isinstance(product.get("sub_id"), str) or not product["sub_id"].strip():
        errors.append(_error("SUB_ID_MISSING", "product.json:sub_id"))
    # ตรวจ affiliate_link destination — ต้องผ่านก่อน ready-to-post
    # (เฉพาะ production packages; test fixtures ข้ามได้)
    if post.get("package_type") == PRODUCTION_QA_PENDING:
        dest_check = product.get("affiliate_link_destination_check")
        if not isinstance(dest_check, dict):
            errors.append(_error(
                "LINK_DESTINATION_UNCHECKED",
                "product.json:affiliate_link_destination_check",
                "run: python scripts/verify_link.py --package <dir> --update",
            ))
        else:
            # ยอมรับทั้งสองรูปแบบ:
            # - new (verify_link.py --update): matched=true
            # - legacy (manual check): checked=true + item_id_match=true
            dest_ok = dest_check.get("matched") is True or (
                dest_check.get("checked") is True and dest_check.get("item_id_match") is True
            )
            if not dest_ok:
                err_detail = dest_check.get("error") or f"found_item_id={dest_check.get('found_item_id', '?')!r}"
                errors.append(_error("LINK_DESTINATION_FAILED", "product.json:affiliate_link_destination_check", err_detail))
    if post.get("package_type") not in VALID_PACKAGE_TYPES or post.get("publish_allowed") is not False:
        errors.append(_error("UNSAFE_SOURCE", "post.json",
                             "package_type must be offline_test_only or production_qa_pending; "
                             "publish_allowed must be false"))
    if caption is not None:
        if caption != post.get("caption"):
            errors.append(_error("CAPTION_MISMATCH", "caption.txt/post.json:caption"))
        lines = caption.splitlines()
        if not lines or lines[-1] != f"พิกัดสินค้า: {link}":
            errors.append(_error("CTA_LAST_INVALID", str(caption_path)))
        hashtag_count = len(HASHTAG_RE.findall(caption))
        non_empty_before_cta = [l for l in lines[:-1] if l.strip()]
        hashtag_line = non_empty_before_cta[-1] if non_empty_before_cta else ""
        hashtag_line_count = len(HASHTAG_RE.findall(hashtag_line))
        if not (3 <= hashtag_count <= 7) or hashtag_line_count != hashtag_count:
            errors.append(_error("HASHTAG_COUNT_INVALID", str(caption_path), "3-7 hashtags all on one line before CTA"))
        if re.search(r"\[Style\s+[^\]]+\]", caption, re.IGNORECASE):
            errors.append(_error("STYLE_LABEL_PRESENT", str(caption_path)))

    image_paths = post.get("image_paths")
    expected_paths = [f"annotated/{name}" for name in IMAGE_NAMES]
    if image_paths != expected_paths:
        errors.append(_error("IMAGE_ORDER_INVALID", "post.json:image_paths", f"expected {expected_paths}"))
    generated_names = {
        path.name for path in (source / "generated").iterdir()
        if path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
        and path.name != "combined-preview.png"
    } if (source / "generated").is_dir() else set()
    if generated_names != set(IMAGE_NAMES):
        errors.append(_error("IMAGE_SET_INVALID", str(source / "generated"), f"expected {list(IMAGE_NAMES)}"))

    # ตรวจและเก็บ hash ของแต่ละภาพ — (sha256, dhash)
    image_hashes: list[tuple[str, int, str]] = []  # (sha256, dhash, name)
    for name in IMAGE_NAMES:
        path = _source_file(source, f"generated/{name}", errors)
        result = _valid_image(path, errors, square=True) if path else None
        if result is not None:
            sha_hex, dh = result
            image_hashes.append((sha_hex, dh, name))

    # SHA-256 exact duplicate — reject (เหมือนกันทุก byte)
    sha_values = [sha for sha, _, _ in image_hashes]
    if len(image_hashes) == 4 and len(set(sha_values)) != 4:
        errors.append(_error("IMAGE_DUPLICATE", "generated", "identical image bytes"))

    # dHash near-duplicate — report เพื่อ visual review (ไม่ reject อัตโนมัติ)
    for i, (_, dh_a, name_a) in enumerate(image_hashes):
        for j, (_, dh_b, name_b) in enumerate(image_hashes):
            if i >= j:
                continue
            dist = _hamming_distance(dh_a, dh_b)
            if dist <= dhash_threshold:
                near_duplicates.append({
                    "code": "IMAGE_NEAR_DUPLICATE",
                    "images": [name_a, name_b],
                    "hamming_distance": dist,
                    "threshold": dhash_threshold,
                    "detail": f"dHash distance {dist} <= {dhash_threshold}; requires visual review",
                })

    reference_rel = product.get("listing_reference_img_path")
    if not isinstance(reference_rel, str) or not reference_rel.startswith("original/") or ".." in Path(reference_rel).parts:
        errors.append(_error("REFERENCE_PATH_INVALID", "product.json:listing_reference_img_path"))
    else:
        path = _source_file(source, reference_rel, errors)
        if path:
            _valid_image(path, errors, square=False)
    resized = _source_file(source, "original/ref-512.webp", errors)
    if resized:
        _valid_image(resized, errors, square=False)
    if not product.get("listing_reference_img_url"):
        errors.append(_error("REFERENCE_URL_MISSING", "product.json:listing_reference_img_url"))

    callouts = post.get("image_callouts")
    if not isinstance(callouts, dict) or set(callouts) != set(IMAGE_NAMES):
        errors.append(_error("CALLOUT_SET_INVALID", "post.json:image_callouts"))
    else:
        for name in IMAGE_NAMES:
            entries = callouts[name]
            if not isinstance(entries, list) or len(entries) != 1 or not isinstance(entries[0], dict):
                errors.append(_error("CALLOUT_INVALID", f"post.json:image_callouts:{name}"))
                continue
            callout = entries[0]
            words = str(callout.get("text", "")).split()
            coords = ("x", "y")
            if not 2 <= len(words) <= 6 or any(
                not isinstance(callout.get(coord), (int, float))
                or isinstance(callout.get(coord), bool)
                or not 0 <= callout[coord] <= 1 for coord in coords
            ):
                errors.append(_error("CALLOUT_INVALID", f"post.json:image_callouts:{name}"))

    if require_live:
        _check_live(product, errors, item_id)
    return errors, near_duplicates, product, post


def assemble(source: Path, output: Path, product: dict, post: dict) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".qa-assemble-", dir=output.parent) as temporary:
        staging = Path(temporary) / "package"
        (staging / "generated").mkdir(parents=True)
        (staging / "original").mkdir()
        for name in IMAGE_NAMES:
            shutil.copy2(source / "generated" / name, staging / "generated" / name)
        reference_rel = product["listing_reference_img_path"]
        (staging / reference_rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / reference_rel, staging / reference_rel)
        shutil.copy2(source / "original" / "ref-512.webp", staging / "original" / "ref-512.webp")
        shutil.copy2(source / "product.json", staging / "product.json")
        shutil.copy2(source / "caption.txt", staging / "caption.txt")
        if (source / "image-generation.md").is_file():
            shutil.copy2(source / "image-generation.md", staging / "image-generation.md")
        prepared_post = dict(post)
        prepared_post["package_type"] = "offline_test_only"
        prepared_post["status"] = "deterministic_qa_pass_manual_review_pending"
        prepared_post["publish_allowed"] = False
        prepared_post["image_paths"] = [f"annotated/{name}" for name in IMAGE_NAMES]
        prepared_post["qa_pending_checks"] = list(dict.fromkeys((*LIVE_PENDING, *MANUAL_PENDING)))
        (staging / "post.json").write_text(json.dumps(prepared_post, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        build_grid([staging / "generated" / name for name in IMAGE_NAMES], staging / "generated")
        with contextlib.redirect_stdout(io.StringIO()):
            rendered = overlay_package(staging, prepared_post["image_callouts"])
        if len(rendered) != 4 or any(not path.is_file() for path in rendered):
            raise RuntimeError("overlay did not render all four images")
        output_errors: list[dict] = []
        for path in rendered:
            _valid_image(path, output_errors, square=True)
        _valid_image(staging / "generated" / "combined-preview.png", output_errors, square=True)
        if output_errors:
            raise RuntimeError(f"assembled files failed validation: {output_errors}")
        if output.exists():
            raise FileExistsError(str(output))
        staging.rename(output)
    return output


def run(
    source: Path,
    output: Path | None,
    *,
    check_only: bool,
    require_live: bool,
    dhash_threshold: int = DHASH_DEFAULT_THRESHOLD,
) -> tuple[dict, int]:
    start = time.perf_counter()
    source = source.resolve()
    try:
        _validate_threshold(dhash_threshold)
    except ValueError as exc:
        elapsed = round(time.perf_counter() - start, 3)
        return {
            "ok": False, "mode": "offline_test",
            "source": str(source), "output": str(output) if output else None,
            "failed_checks": [_error("INVALID_THRESHOLD", "--dhash-threshold", str(exc))],
            "near_duplicate_warnings": [],
            "pending_checks": [],
            "publish_allowed": False,
            "checked_images": None,
            "elapsed_seconds": elapsed,
        }, 1
    result = {
        "ok": False,
        "mode": "offline_test",
        "source": str(source),
        "output": str(output) if output else None,
        "failed_checks": [],
        "near_duplicate_warnings": [],
        "pending_checks": list(MANUAL_PENDING if require_live else (*LIVE_PENDING, *MANUAL_PENDING)),
        "publish_allowed": False,
    }
    if not source.is_dir():
        result["failed_checks"].append(_error("SOURCE_MISSING", str(source)))
    elif any(_inside(source, Path("output").resolve() / protected) for protected in ("ready-to-post", "scheduled", "published")):
        result["failed_checks"].append(_error("PROTECTED_SOURCE", str(source)))
    elif not check_only and output is None:
        result["failed_checks"].append(_error("OUTPUT_REQUIRED", "--output"))
    elif output is not None:
        target = output.resolve()
        repo_output = Path("output").resolve()
        if not _inside(target, OFFLINE_TEST_ROOT.resolve()):
            result["failed_checks"].append(_error("OUTPUT_NOT_ISOLATED", str(target)))
        for protected in (repo_output / "ready-to-post", repo_output / "scheduled", repo_output / "published"):
            if _inside(target, protected):
                result["failed_checks"].append(_error("PROTECTED_OUTPUT", str(target)))
        if _inside(target, source) or _inside(source, target):
            result["failed_checks"].append(_error("OUTPUT_OVERLAPS_SOURCE", str(target)))
        if target.exists() and not check_only:
            result["failed_checks"].append(_error("OUTPUT_EXISTS", str(target)))
    if not result["failed_checks"]:
        errors, near_duplicates, product, post = validate(
            source, require_live=require_live, dhash_threshold=dhash_threshold
        )
        result["failed_checks"].extend(errors)
        result["near_duplicate_warnings"] = near_duplicates
        if not errors and not check_only and output is not None:
            if post is not None and post.get("package_type") == PRODUCTION_QA_PENDING:
                result["failed_checks"].append(_error(
                    "PRODUCTION_ASSEMBLY_NOT_ALLOWED", str(source),
                    "production_qa_pending packages support --check-only only; "
                    "assembly is for offline_test_only packages",
                ))
            else:
                try:
                    result["output"] = str(assemble(source, output.resolve(), product, post))
                except FileExistsError:
                    result["failed_checks"].append(_error("OUTPUT_EXISTS", str(output)))
                except (OSError, ValueError, RuntimeError) as exc:
                    result["failed_checks"].append(_error("ASSEMBLY_FAILED", str(output), str(exc)))
    result["ok"] = not result["failed_checks"]
    result["checked_images"] = 4 if result["ok"] else None
    result["elapsed_seconds"] = round(time.perf_counter() - start, 3)
    return result, 0 if result["ok"] else 1


def _cli_threshold_type(value: str) -> int:
    """argparse type สำหรับ --dhash-threshold: ตรวจช่วง 0-64"""
    try:
        v = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"ต้องเป็น integer, ได้รับ: {value!r}")
    if not 0 <= v <= 64:
        raise argparse.ArgumentTypeError(f"ต้องอยู่ในช่วง 0–64, ได้รับ: {v}")
    return v


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="Existing offline test package")
    parser.add_argument("--output", type=Path, help="New isolated test-package path")
    parser.add_argument("--check-only", action="store_true", help="Validate without writing an output package")
    parser.add_argument("--require-live", action="store_true", help="Also require same-day offer, commission and link evidence")
    parser.add_argument(
        "--dhash-threshold", type=_cli_threshold_type, default=DHASH_DEFAULT_THRESHOLD,
        help=f"Hamming distance threshold for near-duplicate warning (default: {DHASH_DEFAULT_THRESHOLD}; range 0-64)",
    )
    args = parser.parse_args()
    result, code = run(
        args.source, args.output,
        check_only=args.check_only,
        require_live=args.require_live,
        dhash_threshold=args.dhash_threshold,
    )
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    raise SystemExit(code)


if __name__ == "__main__":
    main()
