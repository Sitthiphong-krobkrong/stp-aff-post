"""
reel_caption — format + lint ของ caption ช่อง Reel (FB, ลิงก์ -V) และ Shopee Video (CAPTION/SEARCH/LINK)

ค่า/กฎ format อยู่ที่ไฟล์นี้ที่เดียว (เหมือน caption_lint ของโพสต์รูป); ไม่ใช้ AI token
หลักร่วม: hook เดียวกับ caption.txt ของ pack (บรรทัดแรก) ทั้ง 3 ช่องทาง

Reel caption (reel-caption.txt) — ลิงก์ -V เท่านั้น:
    <hook = caption.txt บรรทัดแรก>

    <บรรทัดเนื้อหา 1 บรรทัด (<= REEL_DETAIL_MAX ตัว)>

    <hashtag 3-6 ตัว บรรทัดเดียว มี #STPPicks>

    พิกัดสินค้า: <video_affiliate_link>      (ยังไม่มีลิงก์ -V = เว้น {LINK_V} ห้ามแต่งลิงก์)

Shopee Video (shopee-caption.txt) — ไม่ใช้ Sub ID:
    CAPTION:
    <hook> <hashtag>
    SEARCH:
    <ชื่อ listing>
    LINK:
    <https://shopee.co.th/product/<shop_id>/<item_id>>

ไฟล์อยู่ที่ <pack>/ หรือ <pack>/reel-kit/ (หาในโฟลเดอร์ pack ก่อน)

Usage:
    python3 scripts/reel_caption.py lint <pack> [<pack> ...]      # exit 1 ถ้ามี error
    python3 scripts/reel_caption.py build <pack> [--write]        # สร้างจาก caption.txt + product.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.caption_lint import (
    BANNED_PHRASES,
    CTA_PREFIX,
    EMOJI_RE,
    HASHTAG_RE,
    PRICE_RE,
    URL_RE,
    caption_hook,
    same_hook,
)

LINK_V_PLACEHOLDER = "{LINK_V}"
REEL_FILE = "reel-caption.txt"
SHOPEE_FILE = "shopee-caption.txt"
KIT_DIR = "reel-kit"
REEL_TAG_MIN, REEL_TAG_MAX = 3, 6
REEL_REQUIRED_TAG = "#STPPicks"
REEL_DETAIL_MAX = 80          # ตัวอักษรของบรรทัดเนื้อหา (Reel ดูบนมือถือ ต้องสั้น)
SHOPEE_TAG_MAX = 5
SHOPEE_CAPTION_WARN = 150     # เกินนี้ = เตือน (ไม่รู้ limit จริงของ Shopee Video)
SHOPEE_LABELS = ("CAPTION", "SEARCH", "LINK")
SHOPEE_LINK_RE = re.compile(r"^https://shopee\.co\.th/product/(\d+)/(\d+)$")
# ลิงก์ affiliate/Sub ID ห้ามอยู่ใน Shopee Video
SHOPEE_BAD_LINK_RE = re.compile(r"s\.shopee|shp\.ee|utm_|affiliate", re.IGNORECASE)


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def kit_file(pack: Path, name: str) -> Path | None:
    """<pack>/<name> ก่อน แล้ว <pack>/reel-kit/<name>; ไม่มี = None"""
    for cand in (pack / name, pack / KIT_DIR / name):
        if cand.is_file():
            return cand
    return None


def is_reel_pack(pack: Path, product: dict | None = None) -> bool:
    """pack ที่ตั้งใจทำ Reel: vss เลือก (video_recommended) / มีคลิปจริง (reel_planned) / มี reel-caption.txt
    pack ที่ไม่มีสัญญาณเหล่านี้ไม่ถูกบังคับเรื่อง -V"""
    product = product if product is not None else _read(pack / "product.json")
    return bool(product.get("video_recommended") or product.get("reel_planned") or kit_file(pack, REEL_FILE))


def _common_text_errors(text: str, label: str) -> list[tuple[str, str]]:
    errors: list[tuple[str, str]] = []
    if EMOJI_RE.search(text):
        errors.append((f"{label}_EMOJI", "ห้ามมี emoji"))
    if any(ch in text for ch in ("•", "✨", "✅", "▪")) or any(l.lstrip().startswith(("- ", "* ")) for l in text.splitlines()):
        errors.append((f"{label}_BULLET", "ห้ามมี bullet"))
    banned = [p for p in BANNED_PHRASES if p in text]
    if banned:
        errors.append((f"{label}_BANNED_PHRASE", ", ".join(banned)))
    if PRICE_RE.search(text):
        errors.append((f"{label}_PRICE_EXACT", "ห้ามระบุราคาเป๊ะ (ใช้ช่วงคร่าวๆ เช่น 'หลักร้อย')"))
    return errors


# ---------- Reel (FB) ----------

def lint_reel_caption(text: str, hook: str, video_link: str, photo_link: str = "") -> list[tuple[str, str]]:
    """ตรวจ reel-caption.txt; video_link ว่าง/ยังเป็น {LINK_V} ใน product.json -> REEL_LINK_PENDING"""
    errors: list[tuple[str, str]] = _common_text_errors(text, "REEL")
    lines = text.rstrip("\r\n").splitlines()
    content = [l.strip() for l in lines if l.strip()]
    if not content:
        return [("REEL_EMPTY", "ไฟล์ว่าง")]

    if hook and not same_hook(content[0], hook):
        errors.append(("REEL_HOOK_MISMATCH", f"บรรทัดแรก {content[0]!r} ไม่ตรง hook ของ pack {hook!r}"))

    last = content[-1]
    if not last.startswith(CTA_PREFIX):
        errors.append(("REEL_CTA_LAST_INVALID", f"บรรทัดสุดท้ายต้องเป็น '{CTA_PREFIX}<ลิงก์ -V>'"))
    else:
        link_in_caption = last[len(CTA_PREFIX):].strip()
        if link_in_caption == LINK_V_PLACEHOLDER or LINK_V_PLACEHOLDER in text:
            errors.append(("REEL_LINK_PENDING", f"ยังเป็น {LINK_V_PLACEHOLDER} — ใส่ลิงก์ -V จริงก่อนโพสต์ Reel"))
        elif not video_link:
            errors.append(("REEL_LINK_PENDING", "product.json ยังไม่มี video_affiliate_link (ลิงก์ -V)"))
        elif link_in_caption != video_link:
            errors.append(("REEL_LINK_MISMATCH", "ลิงก์ในบรรทัดสุดท้ายไม่ตรง video_affiliate_link"))
        if photo_link and link_in_caption == photo_link:
            errors.append(("REEL_LINK_IS_PHOTO", "Reel ต้องใช้ลิงก์ -V ห้ามใช้ลิงก์โพสต์รูป"))
    if photo_link and photo_link in "\n".join(content[:-1]):
        errors.append(("REEL_LINK_IS_PHOTO", "พบลิงก์โพสต์รูปในเนื้อหา"))

    body = [l for l in content[1:-1]]
    tag_lines = [l for l in body if HASHTAG_RE.search(l)]
    tags = HASHTAG_RE.findall("\n".join(tag_lines))
    if len(tag_lines) != 1 or len(HASHTAG_RE.findall(tag_lines[0])) != len(tags) or body[-1:] != tag_lines:
        errors.append(("REEL_HASHTAG_LINE", "hashtag ต้องอยู่บรรทัดเดียว ก่อนบรรทัดพิกัด"))
    if not REEL_TAG_MIN <= len(tags) <= REEL_TAG_MAX:
        errors.append(("REEL_HASHTAG_COUNT", f"{REEL_TAG_MIN}-{REEL_TAG_MAX} hashtag (พบ {len(tags)})"))
    if REEL_REQUIRED_TAG not in tags:
        errors.append(("REEL_HASHTAG_REQUIRED", f"ต้องมี {REEL_REQUIRED_TAG}"))
    detail = [l for l in body if l not in tag_lines]
    if len(detail) != 1:
        errors.append(("REEL_DETAIL_LINES", f"ต้องมีบรรทัดเนื้อหา 1 บรรทัด ระหว่าง hook กับ hashtag (พบ {len(detail)})"))
    elif len(detail[0]) > REEL_DETAIL_MAX:
        errors.append(("REEL_DETAIL_TOO_LONG", f"บรรทัดเนื้อหาเกิน {REEL_DETAIL_MAX} ตัว ({len(detail[0])})"))
    if any(URL_RE.search(l) for l in content[:-1]):
        errors.append(("REEL_URL_IN_BODY", "ลิงก์ใส่ได้เฉพาะบรรทัดพิกัด"))
    return errors


def build_reel_caption(caption: str, video_link: str = "") -> str:
    """สร้าง reel-caption จาก caption.txt (hook + บรรทัดเนื้อหา 1 บรรทัด + hashtag + พิกัด -V); ไม่มีลิงก์ = {LINK_V}"""
    lines = [l.strip() for l in caption.splitlines() if l.strip()]
    if not lines:
        return ""
    hook = lines[0]
    tag_line = next((l for l in reversed(lines) if HASHTAG_RE.search(l) and not l.startswith(CTA_PREFIX)), REEL_REQUIRED_TAG)
    tags = [t for t in HASHTAG_RE.findall(tag_line) if t.lower() != "#shopeeaffiliate"][:REEL_TAG_MAX] or [REEL_REQUIRED_TAG]
    if REEL_REQUIRED_TAG not in tags:
        tags = [REEL_REQUIRED_TAG] + tags[: REEL_TAG_MAX - 1]
    detail = next((l.lstrip("• ") for l in lines[1:]
                   if not HASHTAG_RE.search(l) and not URL_RE.search(l) and not l.startswith(CTA_PREFIX)
                   and len(l) <= REEL_DETAIL_MAX), "")
    parts = [hook] + ([detail] if detail else []) + [" ".join(tags)]
    return "\n\n".join(parts) + f"\n\n{CTA_PREFIX}{video_link or LINK_V_PLACEHOLDER}\n"


# ---------- Shopee Video ----------

def parse_shopee_caption(text: str) -> dict[str, str]:
    """แยก CAPTION/SEARCH/LINK; รองรับทั้ง 'CAPTION:\\nข้อความ' และ 'CAPTION: ข้อความ'; label ซ้ำ/ขาด = key หาย"""
    out: dict[str, list[str]] = {}
    cur = None
    for raw in text.splitlines():
        m = re.match(r"^\s*(CAPTION|SEARCH|LINK)\s*:\s*(.*)$", raw)
        if m:
            cur = m.group(1)
            if cur in out:
                out[cur].append("\x00dup")
            out.setdefault(cur, [])
            if m.group(2).strip():
                out[cur].append(m.group(2).strip())
        elif cur and raw.strip():
            out[cur].append(raw.strip())
    return {k: " ".join(v) for k, v in out.items()}


def build_shopee_caption(caption: str, product: dict) -> str:
    """CAPTION (hook + hashtag, ไม่มี ShopeeAffiliate / ลิงก์) / SEARCH (ชื่อ listing) / LINK (URL สินค้า ไม่มี Sub ID)"""
    hook = caption_hook(caption) or str(product.get("product_name") or product.get("name") or "")
    tag_line = next((l.strip() for l in reversed(caption.splitlines()) if HASHTAG_RE.search(l) and not l.startswith(CTA_PREFIX)), "")
    tags = [t for t in HASHTAG_RE.findall(tag_line) if t.lower() != "#shopeeaffiliate"][:SHOPEE_TAG_MAX] or [REEL_REQUIRED_TAG]
    shop, item = str(product.get("shop_id") or ""), str(product.get("item_id") or "")
    link = f"https://shopee.co.th/product/{shop}/{item}" if shop and item else ""
    name = str(product.get("name") or product.get("product_name") or "")
    return f"CAPTION:\n{hook} {' '.join(tags)}\n\nSEARCH:\n{name}\n\nLINK:\n{link}\n"


def lint_shopee_caption(text: str, hook: str, product: dict) -> list[tuple[str, str]]:
    errors: list[tuple[str, str]] = _common_text_errors(text, "SHOPEE")
    parts = parse_shopee_caption(text)
    for label in SHOPEE_LABELS:
        if not parts.get(label):
            errors.append(("SHOPEE_SECTION_MISSING", f"ไม่มีหรือว่าง: {label}:"))
        elif "\x00dup" in parts[label]:
            errors.append(("SHOPEE_SECTION_DUP", f"{label}: ซ้ำ"))
    cap = parts.get("CAPTION", "")
    if cap:
        if hook and not same_hook(cap.split("#")[0], hook):
            errors.append(("SHOPEE_HOOK_MISMATCH", f"CAPTION ต้องเปิดด้วย hook ของ pack {hook!r}"))
        if "#shopeeaffiliate" in cap.lower():
            errors.append(("SHOPEE_HASHTAG_AFFILIATE", "ไม่ใส่ #ShopeeAffiliate ใน Shopee Video"))
        if len(HASHTAG_RE.findall(cap)) > SHOPEE_TAG_MAX:
            errors.append(("SHOPEE_HASHTAG_COUNT", f"hashtag เกิน {SHOPEE_TAG_MAX}"))
        if URL_RE.search(cap):
            errors.append(("SHOPEE_URL_IN_CAPTION", "CAPTION ห้ามมีลิงก์"))
    search = parts.get("SEARCH", "")
    names = {str(product.get(k) or "").strip() for k in ("name", "product_name")} - {""}
    if search and names and search.strip() not in names:
        errors.append(("SHOPEE_SEARCH_NOT_LISTING", "SEARCH ต้องเป็นชื่อ listing ตาม product.json"))
    link = parts.get("LINK", "")
    if link:
        m = SHOPEE_LINK_RE.match(link.strip())
        if SHOPEE_BAD_LINK_RE.search(link):
            errors.append(("SHOPEE_LINK_AFFILIATE", "LINK ต้องเป็น URL สินค้าเปล่า ห้ามลิงก์ affiliate/Sub ID"))
        elif not m:
            errors.append(("SHOPEE_LINK_INVALID", "LINK ต้องเป็น https://shopee.co.th/product/<shop_id>/<item_id>"))
        else:
            item, shop = str(product.get("item_id") or ""), str(product.get("shop_id") or "")
            if item and m.group(2) != item or shop and m.group(1) != shop:
                errors.append(("SHOPEE_LINK_ITEM_MISMATCH", "shop_id/item_id ใน LINK ไม่ตรง product.json"))
    return errors


# ---------- ต่อ pack ----------

def pack_hook(pack: Path) -> str:
    """hook ของ pack: caption.txt บรรทัดแรก (เป็นแหล่งเดียวกับที่โพสต์รูปใช้)"""
    f = pack / "caption.txt"
    return caption_hook(f.read_text(encoding="utf-8")) if f.exists() else ""


def reel_link_problem(pack: Path, product: dict | None = None) -> str | None:
    """pack ที่ตั้งใจทำ Reel แต่ยังไม่มีลิงก์ -V จริง -> ข้อความปัญหา; pack ที่ไม่ใช่ Reel / พร้อมแล้ว = None"""
    product = product if product is not None else _read(pack / "product.json")
    if not is_reel_pack(pack, product):
        return None
    vlink = str(product.get("video_affiliate_link") or "").strip()
    if not vlink:
        return "ตั้งใจทำ Reel แต่ video_affiliate_link (ลิงก์ -V) ว่าง"
    if LINK_V_PLACEHOLDER in vlink:
        return f"video_affiliate_link ยังเป็น {LINK_V_PLACEHOLDER}"
    f = kit_file(pack, REEL_FILE)
    if f and LINK_V_PLACEHOLDER in f.read_text(encoding="utf-8"):
        return f"{f.relative_to(pack)} ยังมี {LINK_V_PLACEHOLDER}"
    return None


def lint_pack(pack: Path) -> dict:
    """lint reel-caption.txt / shopee-caption.txt ของ pack (เฉพาะไฟล์ที่มี); ไม่มีไฟล์ทั้งคู่ = ok ว่าง"""
    product = _read(pack / "product.json")
    hook = pack_hook(pack)
    res: dict = {"ok": True, "reel": None, "shopee": None, "errors": []}
    rf = kit_file(pack, REEL_FILE)
    if rf:
        errs = lint_reel_caption(rf.read_text(encoding="utf-8"), hook,
                                 str(product.get("video_affiliate_link") or ""), str(product.get("affiliate_link") or ""))
        res["reel"] = [list(e) for e in errs]
        res["errors"] += [["reel", *e] for e in errs]
    sf = kit_file(pack, SHOPEE_FILE)
    if sf:
        errs = lint_shopee_caption(sf.read_text(encoding="utf-8"), hook, product)
        res["shopee"] = [list(e) for e in errs]
        res["errors"] += [["shopee", *e] for e in errs]
    res["ok"] = not res["errors"]
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("lint").add_argument("packs", nargs="+")
    b = sub.add_parser("build")
    b.add_argument("pack")
    b.add_argument("--write", action="store_true", help="เขียนไฟล์ลง <pack>/reel-kit/ (ไม่ทับไฟล์ที่มีอยู่)")
    args = ap.parse_args(argv)
    if args.cmd == "lint":
        rc = 0
        for p in args.packs:
            res = lint_pack(Path(p))
            print(json.dumps({"package": p, **res}, ensure_ascii=False, indent=2))
            rc = rc or (0 if res["ok"] else 1)
        return rc
    pack = Path(args.pack)
    product = _read(pack / "product.json")
    cap_f = pack / "caption.txt"
    if not cap_f.exists():
        print("ไม่พบ caption.txt", file=sys.stderr)
        return 1
    caption = cap_f.read_text(encoding="utf-8")
    outputs = {REEL_FILE: build_reel_caption(caption, str(product.get("video_affiliate_link") or "")),
               SHOPEE_FILE: build_shopee_caption(caption, product)}
    for name, text in outputs.items():
        if args.write:
            dest = pack / KIT_DIR / name
            if dest.exists() or (pack / name).exists():
                print(f"ข้าม {name}: มีอยู่แล้ว", file=sys.stderr)
                continue
            dest.parent.mkdir(exist_ok=True)
            dest.write_text(text, encoding="utf-8")
        else:
            print(f"--- {name}\n{text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
