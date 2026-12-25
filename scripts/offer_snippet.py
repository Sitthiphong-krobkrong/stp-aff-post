"""
offer_snippet — สร้าง console snippet ตัวเดียว: scrape + backfill rating + Sub ID link

STP paste ครั้งเดียวใน DevTools Console ของ affiliate.shopee.co.th (session จริง ไม่มี cookie ในไฟล์)
แล้วได้ offer-scrape-<date>.json ที่มีทั้ง products (import เข้า DB) และ links (ใส่ลง package)

Usage:
    python3 scripts/offer_snippet.py --link-date 2026-12-16 \\
        --force 28884751403:854443663:translator_earbuds:2026-12-15 | pbcopy
    python3 scripts/run_scrape.py --import ~/Downloads/offer-scrape-<date>.json
    python3 scripts/browser_link.py --apply ~/Downloads/offer-scrape-<date>.json --package <dir>
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.batch_link import GQL_QUERY, GQL_URL
from scripts.product_select import MIN_COMMISSION_THB, NORMAL_FILTERS, _parse_min_price
from scripts.sub_id import _pascal

TEMPLATE = Path(__file__).resolve().parent / "js" / "offer_scrape.js"
_CFG_RE = re.compile(r"/\*CFG\*/.*?/\*CFG\*/", re.DOTALL)

# หมวดที่ยังไม่เคยโพสต์ (รอบ 3) — [keyword ไทย, slug สำหรับ Sub ID]
DEFAULT_KEYWORDS = [
    ["ผ้าปูที่นอน", "Bedsheet"], ["ที่แขวนรองเท้า", "ShoeHanger"], ["อุปกรณ์ทำสวน", "GardenTool"],
    ["ของเล่นแมว", "CatToy"], ["ปลอกคอสุนัข", "DogCollar"], ["ม่านกันแสง", "Curtain"],
    ["ราวตากผ้า", "DryingRack"], ["ไม้ถูพื้น", "Mop"], ["กระบอกน้ำ", "WaterBottle"], ["กระจกแต่งหน้า", "Mirror"],
]
MIN_RATING = 4.5


def _backfill_items(limit: int, exclude: set[str]) -> list[list[str]]:
    """สินค้าเก่าใน DB ที่ยังไม่มี rating และน่าจะผ่าน normal gate → [item_id, คำค้น]"""
    from scripts import pipeline
    out = []
    for p in pipeline._load_pool():
        if p.rating is not None or str(p.item_id) in exclude:
            continue
        price = _parse_min_price(p.price_range or "") or 0
        if not (NORMAL_FILTERS["min_price"] <= price <= NORMAL_FILTERS["max_price"]):
            continue
        if (p.sales_count or 0) < NORMAL_FILTERS["min_sales"]:
            continue
        out.append((p.sales_count or 0, str(p.item_id), " ".join((p.name or "").split()[:4])[:40]))
    out.sort(reverse=True)
    return [[iid, q] for _, iid, q in out[:limit]]


def _force_backfill(force: list[list[str]]) -> list[list[str]]:
    """[item_id, คำค้น] ของสินค้า force จากชื่อใน product.json ของ pack (ค้นหา offer list แล้วจับคู่ด้วย item_id)"""
    names = {}
    for f in (Path("output") / "research" / "01-scrapes").glob("prepare-*/*/product.json"):
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        names[str(j.get("item_id"))] = j.get("name") or j.get("product_name") or ""
    out = []
    for spec in force:
        name = names.get(str(spec[0]), "")
        if name:
            out.append([str(spec[0]), " ".join(name.replace("[", " ").replace("]", " ").split()[:4])[:40]])
    return out


def _exclude_ids() -> set[str]:
    from scripts import pipeline
    veto_ids, _ = pipeline._load_veto()
    return set(map(str, pipeline._get_posted_item_ids() | pipeline._get_in_use_item_ids())) | veto_ids


def parse_force(spec: str, variant: str | None = None) -> list[str]:
    """item_id:shop_id:product_type:YYYY-MM-DD[:A|B|V] → [item_id, shop_id, Slug, FBYYYYMMDD, A|B|V] (field 5 = caption A/B หรือ V = FB Reels)"""
    from scripts.ab_variant import assign_variant
    parts = spec.split(":")
    iid, shop, ptype, d = parts[:4]
    spec_variant = parts[4].upper() if len(parts) > 4 and parts[4].upper() in ("A", "B", "V") else None  # field 5 ระบุ variant ตรงๆ ได้
    ch = "V" if spec_variant == "V" else (variant or spec_variant)  # V มาจาก spec เท่านั้น (ไม่ปนกับ ab_variant ของรูป)
    # assign_variant บันทึกลง ab_state — ห้ามเรียกกับ V เพราะ V ไม่ใช่ caption variant
    return [iid, shop, _pascal(ptype) or "Item", f"FB{date.fromisoformat(d):%Y%m%d}", ch or assign_variant(iid)]


def _pack_files(root: Path) -> list[Path]:
    from scripts.archive_pack import duplicate_prepare_copies
    dups = set(duplicate_prepare_copies(root))  # สำเนาของ pack ที่ published/scheduled แล้ว ไม่ต้องสร้าง link ซ้ำ
    return list((root / "ready-to-post").glob("*/product.json")) + \
        [f for f in (root / "research" / "01-scrapes").glob("prepare-*/*/product.json") if f.parent not in dups]


def packs_needing_refresh(root: Path = Path("output"), within_days: int | None = None,
                          today: date | None = None) -> tuple[list[list[str]], list[list[str]]]:
    """pack ที่ยังไม่ตั้งเวลาและ offer/link ยังไม่ผ่าน gate (หลักฐานไม่ใช่ของวันนี้ ฯลฯ)
    → (force specs, backfill [item_id, คำค้นจากชื่อ] เพื่อดึงราคา/คอม/สต็อกสดจาก list API)"""
    from scripts.offer_evidence import offer_problems
    force, backfill, seen = [], [], set()
    lo = today or date.today()
    hi = lo + timedelta(days=within_days) if within_days is not None else None
    for f in sorted(_pack_files(root)):
        j = json.loads(f.read_text(encoding="utf-8"))
        iid = str(j.get("item_id", ""))
        if not iid or iid in seen or not j.get("target_post_date") or not j.get("product_type") or not offer_problems(j):
            continue
        if hi is not None and not (lo <= date.fromisoformat(j["target_post_date"]) <= hi):
            continue  # โหมด --week: เฉพาะ pack ที่โพสต์ภายใน N วัน
        parts = (j.get("affiliate_link") or "").rstrip("/").split("/")
        shop = str(j.get("shop_id") or "") or (parts[-2] if len(parts) >= 2 else "")
        if not shop:
            continue  # ไม่มี shop_id และ link ว่าง (pack ที่ prepare ไม่สำเร็จ) — ข้าม ไม่ให้ทั้ง snippet พัง
        seen.add(iid)
        force.append(parse_force(f"{iid}:{shop}:{j['product_type']}:{j['target_post_date']}", j.get("ab_variant")))
        backfill.append([iid, " ".join(str(j.get("name", "")).split()[:4])[:40]])
    return force, backfill


def _video_pack_dirs(root: Path) -> list[Path]:
    return [p.parent for p in list((root / "ready-to-post").glob("*/product.json"))
            + list((root / "scheduled").glob("*/product.json"))
            + list((root / "research" / "01-scrapes").glob("prepare-*/*/product.json"))]


def video_packs_needing_link(root: Path = Path("output"), within_days: int | None = None,
                             today: date | None = None) -> list[list[str]]:
    """pack ที่ vss เลือกเป็น video candidate (video_recommended) หรือมีคลิปจริงแล้ว (reel_planned, reel_watch.py ตั้ง)
    แต่ยังไม่มี Sub ID -V → force spec (V)
    วันของ Sub ID = วันโพสต์ของ pack (Reel 20:30 วันเดียวกับรูป)"""
    out, seen = [], set()
    lo = today or date.today()
    hi = lo + timedelta(days=within_days) if within_days is not None else None
    for d in sorted(_video_pack_dirs(root)):
        j = json.loads((d / "product.json").read_text(encoding="utf-8"))
        iid = str(j.get("item_id", ""))
        if not iid or iid in seen or not (j.get("video_recommended") or j.get("reel_planned")) or j.get("video_sub_id") \
                or not j.get("target_post_date") or not j.get("product_type"):
            continue
        if not (lo <= date.fromisoformat(j["target_post_date"]) <= (hi or date.max)):
            continue
        seen.add(iid)
        shop = str(j.get("shop_id") or "") or j.get("affiliate_link", "").rstrip("/").split("/")[-2]
        out.append(parse_force(f"{iid}:{shop}:{j['product_type']}:{j['target_post_date']}:V"))
    return out


def save_snippet(js: str, name: str = "offer", out_dir: Path = Path("output/.handoff")) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{name}-{date.today():%Y-%m-%d}.js"
    path.write_text(js, encoding="utf-8")
    return path


def force_from_pick(alias: str, root: Path = Path("output")) -> list[str]:
    """--pick <product_type> → หา product.json ของ pack ที่ยังไม่ตั้งเวลา (ready-to-post / prepare-*) แล้วคืน force spec
    ใช้แทน item_id ยาวๆ ในคำสั่ง (แชทบาง client ซ่อนตัวเลขยาวเพราะดูเหมือนเลขบัตร)"""
    hits = {}
    for f in _pack_files(root):
        j = json.loads(f.read_text(encoding="utf-8"))
        if j.get("product_type") == alias:
            hits[str(j["item_id"])] = j
    if len(hits) != 1:
        raise SystemExit(f"--pick {alias}: เจอ {len(hits)} pack (ต้องเจอ 1)")
    j = next(iter(hits.values()))
    shop = str(j.get("shop_id") or "") or j.get("affiliate_link", "").rstrip("/").split("/")[-2]
    return parse_force(f"{j['item_id']}:{shop}:{alias}:{j['target_post_date']}", j.get("ab_variant"))


def _next_variant() -> str:
    from scripts.ab_variant import next_variant
    return next_variant()


def build_config(link_date: date | None, force: list[list[str]], keywords: list[list[str]],
                 backfill: list[list[str]], exclude: set[str], top_n: int) -> dict:
    link = None
    if link_date or force:
        link = {
            "url": GQL_URL, "query": GQL_QUERY, "top_n": top_n,
            "sub4": f"FB{(link_date or date.today()):%Y%m%d}",
            "min_price": NORMAL_FILTERS["min_price"], "max_price": NORMAL_FILTERS["max_price"],
            "min_sales": NORMAL_FILTERS["min_sales"], "min_commission_thb": MIN_COMMISSION_THB,
            "min_rating": MIN_RATING,
            "start_variant": _next_variant(),
        }
        if not link_date:
            link["top_n"] = 0  # สร้าง link เฉพาะตัว force
    return {"keywords": keywords, "exclude_ids": sorted(exclude), "backfill": backfill,
            "force": force, "link": link}


def build_snippet(cfg: dict) -> str:
    js = TEMPLATE.read_text(encoding="utf-8")
    cfg_js = "/*CFG*/" + json.dumps(cfg, ensure_ascii=False) + "/*CFG*/"
    out, n = _CFG_RE.subn(lambda _m: cfg_js, js, count=1)
    if n != 1:
        raise ValueError("ไม่พบ /*CFG*/ marker ใน offer_scrape.js")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Build the one-paste offer scrape + backfill + link snippet")
    ap.add_argument("--link-date", help="วันโพสต์ของ candidate ใหม่ (Sub_id4) — ไม่ใส่ = ไม่สร้าง link ให้ candidate")
    ap.add_argument("--force", nargs="*", default=[], help="item_id:shop_id:product_type:YYYY-MM-DD (pack ที่เลือกแล้ว)")
    ap.add_argument("--top-n", type=int, default=6, help="จำนวน candidate ที่สร้าง link ให้")
    ap.add_argument("--backfill-limit", type=int, default=40)
    ap.add_argument("--keywords", nargs="*", help="keyword:Slug (default = DEFAULT_KEYWORDS)")
    ap.add_argument("--pick", nargs="*", default=[], help="product_type ของ pack ที่เลือกแล้ว (แทน --force)")
    ap.add_argument("--verify-force", action="store_true",
                    help="ดึงราคา/คอม/สต็อก (ถ้า API ส่งมา) ของ --force ผ่าน offer list ในครั้งเดียวกับสร้างลิงก์")
    ap.add_argument("--pages", type=int, default=1,
                    help="จำนวนหน้า (x50 ชิ้น) ต่อ keyword/sort; หยุดเองเมื่อหน้าว่าง/ซ้ำ (default 1)")
    ap.add_argument("--sort-types", nargs="*", type=int, default=[1],
                    help="sort_type ของ offer list API (default 1; ลอง 1 2 เพื่อให้ได้ผลทั้งสองแบบ)")
    ap.add_argument("--packs", action="store_true",
                    help="รวม pack ที่ยังไม่ตั้งเวลาและ offer/link ไม่ผ่าน gate (link A/B + ราคา/คอม/สต็อก) ใน paste เดียว")
    ap.add_argument("--week", type=int, nargs="?", const=7, metavar="DAYS",
                    help="snippet เดียวสำหรับ pack ที่โพสต์ภายใน DAYS วัน (default 7) → links-snippet-week-<date>.js (ใช้แทน --packs)")
    ap.add_argument("--scrape", action="store_true", help="ใช้คู่ --packs: scrape หมวด DEFAULT_KEYWORDS ด้วย (ไม่ใส่ = เฉพาะ pack)")
    ap.add_argument("--videos", type=int, nargs="?", const=7, metavar="DAYS",
                    help="snippet สร้างลิงก์ -V (FB Reels) ให้ pack ที่ vss เลือกเป็นคลิปภายใน DAYS วัน (default 7) → links-snippet-video-<date>.js")
    ap.add_argument("--links-only", action="store_true", help="สร้าง link เฉพาะ --force ไม่ scrape/backfill (~5 วิ)")
    args = ap.parse_args()
    keywords = [k.split(":", 1) for k in args.keywords] if args.keywords else DEFAULT_KEYWORDS
    exclude = _exclude_ids()
    force = [parse_force(f) for f in args.force] + [force_from_pick(a) for a in args.pick]
    if args.videos:
        vf = video_packs_needing_link(within_days=args.videos)
        if not vf:
            print(f"ไม่มี pack ใน {args.videos} วันที่ video_recommended และยังไม่มีลิงก์ -V (รัน pipeline.py video-pick ก่อน)", file=sys.stderr)
            return 0
        print(f"video: {len(vf)} pack, วัน " + ", ".join(sorted({f[3][2:] for f in vf})), file=sys.stderr)
        return _emit(build_config(None, vf, [], [], exclude, 0), keywords,
                     sort_types=args.sort_types, name="links-snippet-video", pages=args.pages)
    if args.week:
        pf, pb = packs_needing_refresh(within_days=args.week)
        vf = video_packs_needing_link(within_days=args.week)  # ลิงก์ -V ของสินค้าที่เลือกทำคลิป: paste เดียวกับ A/B
        if not pf and not vf:
            print(f"ไม่มี pack ใน {args.week} วันข้างหน้าที่ต้องสร้าง/ต่ออายุ link — ไม่ต้อง paste", file=sys.stderr)
            return 0
        print(f"week: {len(pf)} pack + {len(vf)} ลิงก์ video(-V), วัน " + ", ".join(sorted({f[3][2:] for f in pf + vf})), file=sys.stderr)
        return _emit(build_config(None, force + pf + vf, [], pb, exclude, 0), keywords,
                     sort_types=args.sort_types, name="links-snippet-week", pages=args.pages)
    if args.packs:
        pf, pb = packs_needing_refresh()
        force += pf + video_packs_needing_link()
        if not (args.scrape or args.link_date):
            cfg = build_config(None, force, [], pb, exclude, 0)
            return _emit(cfg, keywords, sort_types=args.sort_types, pages=args.pages)
        backfill = _backfill_items(args.backfill_limit, exclude) + pb
        cfg = build_config(date.fromisoformat(args.link_date) if args.link_date else None,
                           force, keywords if args.scrape else [], backfill, exclude, args.top_n)
        return _emit(cfg, keywords, sort_types=args.sort_types, pages=args.pages)
    if args.links_only:
        cfg = build_config(None, force, [], _force_backfill(force) if args.verify_force else [], exclude, 0)
    else:
        cfg = build_config(date.fromisoformat(args.link_date) if args.link_date else None,
                           force, keywords,
                           _backfill_items(args.backfill_limit, exclude), exclude, args.top_n)
    return _emit(cfg, keywords, to_file=False, sort_types=args.sort_types, pages=args.pages)


def _emit(cfg: dict, keywords: list, to_file: bool = True, sort_types: list | None = None,
          name: str = "offer", pages: int = 1) -> int:
    cfg["sort_types"] = sort_types or [1]
    cfg["pages"] = max(1, min(int(pages or 1), 6))  # เพดาน 6 หน้า (300 ชิ้น/keyword/sort) กันยิงเยอะ
    js = build_snippet(cfg)
    if to_file:  # เซฟไฟล์เสมอ + พิมพ์คำสั่ง copy-paste บรรทัดเดียว (กฎ STP: ห้ามพึ่ง clipboard อย่างเดียว)
        path = save_snippet(js, name)
        print(f"pbcopy < {path}", file=sys.stdout)
        print("ต่อไป: เปิด affiliate.shopee.co.th > DevTools Console > Cmd+V > Enter แล้วรัน: "
              "python3 scripts/offer_apply.py", file=sys.stderr)
    else:
        sys.stdout.write(js)
    print(f"keywords={len(keywords)} backfill={len(cfg['backfill'])} force={len(cfg['force'])} "
          f"link_top_n={(cfg['link'] or {}).get('top_n', 0)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
