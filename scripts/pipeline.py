"""
pipeline — orchestrate ทุก step ของ daily posting workflow

Usage:
    # 1. Claude Code: เตรียม handoff (pick + caption + verify + download refs)
    python scripts/pipeline.py prepare --date 2026-12-03 --count 2

    # 2. Codex: gen images จาก handoff
    python scripts/gen_images.py --handoff output/.handoff/handoff-20261203.json

    # 3. Claude Code: assemble packages หลัง Codex gen เสร็จ
    python scripts/pipeline.py assemble --handoff output/.handoff/handoff-20261203.json

    # ดู status
    python scripts/pipeline.py status

    # Lifecycle (0 AI tokens; launchd เรียกได้ — ดู ops/launchd/)
    python scripts/pipeline.py mark-scheduled --date 2026-12-12
    python scripts/pipeline.py mark-published --dry-run
    python scripts/pipeline.py check-ready --days 2 --notify
    python scripts/pipeline.py import-reports --notify

    # Deterministic offline QA + package assembly (opt-in; ไม่ modify production)
    python scripts/pipeline.py qa --source output/research/image-tests/T01-A-... --check-only
    python scripts/pipeline.py qa --source output/research/image-tests/T01-A-... --output output/research/image-tests/out
    python scripts/pipeline.py qa --source output/research/image-tests/T01-A-... --check-only --require-live
    python scripts/pipeline.py qa --source output/research/image-tests/T01-A-... --output output/research/image-tests/out --dhash-threshold 12
"""

import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.ab_variant import assign_variant
from scripts.ab_variant import print_report as ab_print_report
from scripts.prepare_assets import (
    REF_NAME,
    generate_sub_id_link,
    make_ref_512,
    queue_state,
    shop_id_from_url,
    write_skeleton,
)
from scripts.product_select import (
    ScoredProduct,
    commission_gate_pass,
    first_sale_gate_pass,
    image_gen_risk_screen,
    normal_gate_pass,
    rank_products,
)
from scripts.product_type import infer_type_family, type_key
from scripts.scrape import Product, download_images
from scripts.sub_id import generate_sub_id_fields
from scripts.verify_link import check_links_parallel

HANDOFF_DIR = Path("output/.handoff")
CANDIDATES_DIR = Path("output/research/02-candidates")
QA_PENDING_DIR = Path("output/research/03-qa-pending")
SCRAPES_DIR = Path("output/research/01-scrapes")
READY_DIR = Path("output/ready-to-post")
SCHEDULED_DIR = Path("output/scheduled")
PUBLISHED_DIR = Path("output/published")
ARCHIVE_DIR = Path("output/research/00-archive")
PUBLISHED_INDEX = Path("output/published_index.json")
POST_TIMES = ["12:00", "19:30"]
COOKIE_FILE = Path(".shopee_session.json")  # gitignored; export จาก Affiliate Portal
ALBUM_SIZE = 4


def _load_published_index() -> list[dict]:
    """โหลด published_index.json — single authoritative source สำหรับ dedup"""
    if not PUBLISHED_INDEX.exists():
        return []
    try:
        return json.loads(PUBLISHED_INDEX.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []


def _get_published_product_types() -> set[str]:
    """ดึง type key (family) ที่ห้ามซ้ำ: published_index.json + package ที่ยังอยู่ใน pipeline
    (ready-to-post, scheduled, candidates, qa-pending) — normalize ผ่าน scripts.product_type
    เพื่อให้ portable_fan / standing_fan / "พัดลมตั้งโต๊ะ" นับเป็น fan เดียวกัน
    """
    keys = {type_key(str(e.get("product_type", ""))) for e in _load_published_index()}
    for base in (READY_DIR, SCHEDULED_DIR, CANDIDATES_DIR, QA_PENDING_DIR):
        if not base.exists():
            continue
        for pj in base.rglob("product.json"):
            try:
                data = json.loads(pj.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            name = data.get("name") or data.get("product_name") or ""
            keys.add(type_key(str(data.get("product_type") or ""), str(name)))
    keys.discard("")
    return keys


def _scan_item_ids(dirs: tuple) -> set[str]:
    """ดึง item_id จากไฟล์ product.json ใน directories ที่กำหนด"""
    ids: set[str] = set()
    for base in dirs:
        if not base.exists():
            continue
        for pj in base.rglob("product.json"):
            try:
                data = json.loads(pj.read_text(encoding="utf-8"))
                iid = str(data.get("item_id", ""))
                if iid:
                    ids.add(iid)
            except (OSError, json.JSONDecodeError):
                continue
    return ids


def _get_posted_item_ids() -> set[str]:
    """รวม item_id ที่โพสต์จริงแล้วหรือ commit แล้ว (PUBLISHED + READY + ARCHIVE + DB + published_index)
    ไม่รวม candidates และ qa-pending — ใช้ตรวจว่าสินค้าโพสต์ไปจริงหรือยัง"""
    ids = _scan_item_ids((READY_DIR, PUBLISHED_DIR, ARCHIVE_DIR))
    # published_index.json เป็น authoritative source — เพิ่มเข้า set เสมอ
    for entry in _load_published_index():
        iid = str(entry.get("item_id", ""))
        if iid:
            ids.add(iid)
    try:
        from scripts.db.sqlite_repo import SQLiteProductRepository
        repo = SQLiteProductRepository()
        ids |= repo.get_posted_item_ids()
        repo.close()
    except Exception as e:
        raise RuntimeError(f"DB error reading posted item IDs — cannot safely dedup: {e}") from e
    return ids


def _get_in_use_item_ids() -> set[str]:
    """รวม item_id ทุก stage รวม candidates และ qa-pending
    ใช้ใน prepare() เพื่อไม่ให้ pool หยิบสินค้าที่กำลังทำอยู่ซ้ำ"""
    ids = _scan_item_ids((READY_DIR, SCHEDULED_DIR, PUBLISHED_DIR, ARCHIVE_DIR, CANDIDATES_DIR, QA_PENDING_DIR))
    # published_index.json เป็น authoritative source — เพิ่มเข้า set เสมอ
    for entry in _load_published_index():
        iid = str(entry.get("item_id", ""))
        if iid:
            ids.add(iid)
    try:
        from scripts.db.sqlite_repo import SQLiteProductRepository
        repo = SQLiteProductRepository()
        ids |= repo.get_posted_item_ids()
        repo.close()
    except Exception as e:
        raise RuntimeError(f"DB error reading posted item IDs — cannot safely dedup: {e}") from e
    return ids


def _is_real_item_id(item_id: str) -> bool:
    """ตรวจว่า item_id เป็น Shopee ID จริง (ตัวเลข) ไม่ใช่ placeholder"""
    return bool(item_id and item_id.isdigit())


# keyword สำหรับ normalize ชื่อสินค้าเพื่อ dedup ตามประเภท
_STRIP_RE = re.compile(r"[^a-z0-9ก-๙]")


def _name_tokens(name: str) -> set[str]:
    """แปลงชื่อสินค้าเป็น token set สำหรับเทียบความคล้าย"""
    normalized = _STRIP_RE.sub(" ", name.lower())
    return {t for t in normalized.split() if len(t) > 1}


# คำทั่วไปใน e-commerce ที่ไม่บ่งบอกประเภทสินค้า
_STOP_TOKENS = {
    "พร้อมส่ง", "สินค้า", "ราคาถูก", "คุณภาพดี", "ของแท้", "ส่งฟรี",
    "ขายดี", "แนะนำ", "ยอดนิยม", "in", "the", "and", "for", "with",
    "2in1", "3in1", "mini", "pro", "max", "new", "hot", "sale",
    # สเปคความเข้ากันได้ของโทรศัพท์ — ไม่ใช่ประเภทสินค้า
    "iphone", "android", "samsung", "ipad",
    # คำทั่วไปที่เกี่ยวกับโทรศัพท์ — ปรากฏในทุกอุปกรณ์เสริมโทรศัพท์
    "phone",
    # คำ function ทั่วไปภาษาอังกฤษ — ปรากฏในหลายประเภท
    "holder", "liner",
    # ชื่อแบรนด์ที่มีหลายผลิตภัณฑ์ต่างประเภท — ป้องกัน false positive
    "seagull",
    # คุณสมบัติทั่วไป (attribute) ที่ไม่ระบุประเภทสินค้า
    "ติดผนัง", "กันน้ำ",
    # คุณสมบัติการเชื่อมต่อ — ปรากฏในหลายประเภท (เช่น หูฟังแปลภาษา vs เครื่องบดสับ "ไร้สาย")
    "ไร้สาย", "wireless", "bluetooth", "บลูทูธ", "usb",
    # คำทั่วไปในชื่อแบรนด์ (LUCKY HOME vs HOMEBERG)
    "home",
}

# keyword ประเภทสินค้าที่ใช้ตรวจ similarity ระดับ substring
# ถ้าทั้ง 2 ชื่อมี keyword เดียวกัน = สินค้าประเภทเดียวกัน
_PRODUCT_TYPE_KEYWORDS = [
    "โซฟา", "เก้าอี้", "โต๊ะ", "ชั้นวาง", "ตู้", "หมอน", "ที่นอน", "เบาะ", "ผ้าห่ม",
    "แก้ว", "ถ้วย", "จาน", "ชาม", "หม้อ", "กระทะ", "เครื่องปั่น", "เครื่องตี",
    "พัดลม", "แอร์", "เครื่องฟอก", "เครื่องดูด", "ไดร์",
    "หูฟัง", "ลำโพง", "คีย์บอร์ด", "เมาส์", "สายชาร์จ",
    "กระเป๋า", "รองเท้า", "นาฬิกา", "แว่น", "ร่ม",
    "ลับเล็บ", "น้ำพุ", "ชามอาหาร", "คอนโดแมว",
    "กล่องเก็บ", "ตะกร้า", "ที่แขวน", "ราวแขวน",
    "ขาตั้ง", "ไม้เซลฟี่", "เคสโทรศัพท์",
    "ครีมกันแดด", "เซรั่ม", "แชมพู", "สบู่",
    "sofa", "chair", "table", "shelf", "rack", "basket", "lamp", "fan",
    "mug", "cup", "frother", "blender", "fountain",
    "tripod", "selfie", "speaker", "keyboard", "mouse",
    "umbrella", "scratcher", "cat bed", "pet bowl",
]


def _names_similar(name_a: str, name_b: str) -> bool:
    """ตรวจว่าชื่อ 2 ตัวคล้ายกัน:
    - มี meaningful token (>= 5 chars, ไม่ใช่ stop word) ร่วมกัน >= 1 ตัว
    - หรือ Jaccard >= 0.25
    """
    tokens_a = _name_tokens(name_a)
    tokens_b = _name_tokens(name_b)
    if not tokens_a or not tokens_b:
        return False
    # meaningful tokens: ยาวพอ + ไม่ใช่ stop word (4 chars จับ Thai keywords เช่น โซฟา, หมอน)
    meaningful_a = {t for t in tokens_a if len(t) >= 4 and t not in _STOP_TOKENS}
    meaningful_b = {t for t in tokens_b if len(t) >= 4 and t not in _STOP_TOKENS}
    # exact token match
    if meaningful_a & meaningful_b:
        return True
    # substring match — จับกรณี token ติดกัน เช่น "แผ่นลับเล็บแมวพรมวงกลม" contains "แผ่นลับเล็บแมว"
    for ta in meaningful_a:
        for tb in meaningful_b:
            if len(ta) >= 8 and len(tb) >= 8 and (ta in tb or tb in ta):
                return True
    # whole-string substring — จับกรณี token ฝังใน string ตรงข้าม
    full_a = _STRIP_RE.sub("", name_a.lower())
    full_b = _STRIP_RE.sub("", name_b.lower())
    for ta in meaningful_a:
        if len(ta) >= 4 and ta in full_b:
            return True
    for tb in meaningful_b:
        if len(tb) >= 4 and tb in full_a:
            return True
    # product-type keyword — จับกรณี keyword สั้น (เช่น "โซฟา") ฝังใน token ใหญ่คนละตัว
    lower_a = name_a.lower()
    lower_b = name_b.lower()
    for kw in _PRODUCT_TYPE_KEYWORDS:
        if kw in lower_a and kw in lower_b:
            return True
    intersection = tokens_a & tokens_b
    union = tokens_a | tokens_b
    return len(intersection) / len(union) >= 0.25


def _folder_name_to_product_name(folder_name: str) -> str:
    """แปลงชื่อ folder (เช่น '2026-11-30-seagull-milk-frother') เป็นชื่อสินค้า"""
    # ตัด date prefix (YYYY-MM-DD-)
    parts = folder_name.split("-", 3)
    if len(parts) >= 4 and parts[0].isdigit():
        return parts[3].replace("-", " ")
    return folder_name.replace("-", " ")


def _get_posted_names() -> list[str]:
    """รวมชื่อสินค้าจากทุก stage (published, ready, scheduled, candidates, qa-pending) เพื่อ dedup ตามประเภท
    ถ้า product.json ไม่มีชื่อ ใช้ folder name แทน"""
    names: list[str] = []
    for base in (READY_DIR, PUBLISHED_DIR, SCHEDULED_DIR, CANDIDATES_DIR, QA_PENDING_DIR):
        if not base.exists():
            continue
        for pj in base.rglob("product.json"):
            try:
                data = json.loads(pj.read_text(encoding="utf-8"))
                name = data.get("name") or data.get("product_name", "")
                if not name:
                    name = _folder_name_to_product_name(pj.parent.name)
                if name:
                    names.append(name)
            except (OSError, json.JSONDecodeError):
                continue
    return names


def _load_pool() -> list[Product]:
    """โหลดสินค้าจาก DB เฉพาะที่มี real Shopee item_id
    dedup โดยเก็บ snapshot ล่าสุดต่อ item_id:
      - เปรียบ scraped_at (ISO string หรือ epoch float) ถ้ามี
      - ถ้าไม่มี scraped_at ให้ยึดลำดับ batch ที่อ่านตาม glob sort (batch ล่าสุดอยู่ท้าย)
    """
    from scripts.db.sqlite_repo import SQLiteProductRepository
    repo = SQLiteProductRepository()
    # list_batches เรียง id DESC — เรียง ASC ให้ batch ล่าสุดอยู่ท้ายตามที่ dedup ด้านล่างสมมติ
    batches = sorted(repo.list_batches(), key=lambda b: b["id"])

    # (batch_index, product) เพื่อ fallback เมื่อไม่มี scraped_at
    indexed: list[tuple[int, Product]] = []
    for batch_idx, b in enumerate(batches):
        for p in repo.get_batch(b["id"]):
            if _is_real_item_id(p.item_id):
                indexed.append((batch_idx, p))
    repo.close()

    # dedup: เก็บ record ที่มี scraped_at ใหม่กว่า (หรือ batch_index ใหญ่กว่า ถ้าไม่มี timestamp)
    seen: dict[str, tuple[int, str, Product]] = {}  # item_id → (batch_idx, scraped_at_str, product)
    for batch_idx, p in indexed:
        scraped_at = str(getattr(p, "scraped_at", "") or "")
        if p.item_id not in seen:
            seen[p.item_id] = (batch_idx, scraped_at, p)
        else:
            prev_idx, prev_ts, _ = seen[p.item_id]
            # เปรียบ scraped_at ก่อน (lexicographic ISO string เทียบได้ตรง)
            if scraped_at and prev_ts:
                if scraped_at > prev_ts:
                    seen[p.item_id] = (batch_idx, scraped_at, p)
            else:
                # fallback: batch_index ใหญ่กว่า = อ่านทีหลัง = ใหม่กว่า
                if batch_idx > prev_idx:
                    seen[p.item_id] = (batch_idx, scraped_at, p)
    return [entry[2] for entry in seen.values()]


@dataclass
class ShortlistEntry:
    product: "Product"
    score: float
    rank: int
    data_age_h: float   # ชั่วโมงนับจาก scraped_at (-1 ถ้าไม่มี timestamp)
    item_id: str


@dataclass
class ShortlistResult:
    primaries: "list[ShortlistEntry]"
    spares: "list[ShortlistEntry]"
    mode: str
    count_requested: int
    spares_requested: int
    total_pool: int
    elapsed_ms: float
    skip_summary: "dict[str, int]"   # reason → count
    insufficient: bool               # True ถ้า len(primaries) < count_requested

    def to_dict(self) -> dict:
        """JSON-serialisable dict สำหรับ print/handoff"""
        def _entry(e: "ShortlistEntry") -> dict:
            p = e.product
            return {
                "rank": e.rank,
                "item_id": e.item_id,
                "name": p.name[:60],
                "product_type": getattr(p, "product_type", ""),
                "price_range": p.price_range,
                "commission_rate": p.commission_rate,
                "sales_count": p.sales_count,
                "rating": p.rating,
                "image_url": (getattr(p, "image_urls", None) or [""])[0],
                "affiliate_link": getattr(p, "affiliate_link", ""),
                "score": round(e.score, 4),
                "data_age_h": round(e.data_age_h, 1) if e.data_age_h >= 0 else None,
            }
        return {
            "mode": self.mode,
            "count_requested": self.count_requested,
            "spares_requested": self.spares_requested,
            "total_pool": self.total_pool,
            "elapsed_ms": round(self.elapsed_ms, 1),
            "insufficient": self.insufficient,
            "primaries": [_entry(e) for e in self.primaries],
            "spares": [_entry(e) for e in self.spares],
            "skip_summary": self.skip_summary,
        }


VETO_PATH = Path("config/veto.json")
OVERRIDE_PATH = Path("config/gate_override.json")


def _load_override(section: str) -> set[str]:
    """item_id ที่ STP สั่งให้ข้าม gate รายตัว (section: commission / name_similar / image_gen_risk) มีเหตุผลกำกับในไฟล์"""
    if not OVERRIDE_PATH.exists():
        return set()
    return set(map(str, json.loads(OVERRIDE_PATH.read_text(encoding="utf-8")).get(section, {})))


def _load_commission_override() -> set[str]:
    return _load_override("commission")


ARCHIVE_INDEX_PATH = Path("output/archive/index.json")


def _archived_dropped_ids() -> set[str]:
    """item_id ของ pack ที่ถูก drop (archive-pack --reason dropped) — selection ไม่หยิบกลับมาอีก"""
    if not ARCHIVE_INDEX_PATH.exists():
        return set()
    try:
        rows = json.loads(ARCHIVE_INDEX_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return set()
    return {str(r["item_id"]) for r in rows if r.get("reason") == "dropped" and r.get("item_id")}


def _load_veto() -> tuple[set[str], list[str]]:
    dropped = _archived_dropped_ids()
    if not VETO_PATH.exists():
        return dropped, []
    v = json.loads(VETO_PATH.read_text(encoding="utf-8"))
    return set(map(str, v.get("item_ids", {}))) | dropped, [k.lower() for k in v.get("keywords", [])]


def shortlist(
    count: int = 2,
    spares: int = 2,
    mode: str = "normal",
    target_date: str | None = None,
    exclude_ids: set[str] | None = None,
    exclude_types: set[str] | None = None,
    only_ids: set[str] | None = None,
) -> ShortlistResult:
    """คัดสินค้าจาก SQLite pool offline — ไม่เปิด browser ไม่โหลดรูป ไม่สร้างลิงก์ ไม่เรียก AI
    exclude_ids / exclude_types: สินค้า/ประเภทที่ shortlist วันอื่นจองไว้แล้ว (กันซ้ำข้ามวัน)"""
    import time as _time
    t0 = _time.monotonic()

    pool = _load_pool()
    published_ids = _get_posted_item_ids()
    in_use_ids = _get_in_use_item_ids()
    published_types = _get_published_product_types()
    exclude_ids = exclude_ids or set()
    exclude_types = exclude_types or set()
    veto_ids, veto_keywords = _load_veto()
    commission_override = _load_commission_override()
    name_override = _load_override("name_similar")
    risk_override = _load_override("image_gen_risk")

    target = datetime.strptime(target_date, "%Y-%m-%d").date() if target_date else datetime.now(ZoneInfo("Asia/Bangkok")).date()  # noqa: F841

    skip_summary: dict[str, int] = {}

    def _skip(reason: str) -> None:
        skip_summary[reason] = skip_summary.get(reason, 0) + 1

    eligible: list[Product] = []
    if only_ids:  # STP เลือกตัวเองแล้ว (prepare --items) — gate อื่นยังทำงานครบ
        pool = [p for p in pool if str(p.item_id) in only_ids]
    for p in pool:
        if p.item_id in published_ids:
            _skip("already_published"); continue
        if p.item_id in in_use_ids:
            _skip("in_use"); continue
        if p.item_id in exclude_ids:
            _skip("picked_other_day"); continue
        if str(p.item_id) in veto_ids or any(k in (p.name or "").lower() for k in veto_keywords):
            _skip("vetoed"); continue
        # product_type dedup (family) — ใช้ product_type จาก DB ถ้ามี ไม่งั้น infer จากชื่อ
        ptype = type_key(str(getattr(p, "product_type", "") or ""), p.name)
        if ptype and ptype in published_types:
            _skip("product_type_dup"); continue
        if ptype and ptype in exclude_types:
            _skip("type_picked_other_day"); continue
        # commission / mode gate
        # first_sale ใช้ threshold ฿5 ของตัวเอง — ห้ามรัน commission_gate_pass (฿10) ก่อน
        if mode == "first_sale":
            ok, reason = first_sale_gate_pass(p)
            if not ok:
                _skip(reason); continue
        else:
            ok, reason = commission_gate_pass(p)
            if not ok and str(p.item_id) not in commission_override:
                _skip(reason); continue
            ok, reason = normal_gate_pass(p)
            if not ok:
                _skip(reason); continue
        # image_gen_risk
        risk_level, _risk_reason = image_gen_risk_screen(p)
        if risk_level == "red" and str(p.item_id) not in risk_override:
            _skip("image_gen_risk_red"); continue
        eligible.append(p)

    # name-similarity dedup (ใช้ posted_names เหมือน prepare)
    posted_names = _get_posted_names()
    posted_names += list(published_types)
    name_filtered: list[Product] = []
    posted_keys = [(pn, infer_type_family(pn)) for pn in posted_names]
    for p in eligible:
        p_family = infer_type_family(p.name)

        def _similar(pn: str, pn_family: str, p: Product = p, p_family: str = p_family) -> bool:
            # ทั้งคู่รู้ family และต่างกัน → ไม่ซ้ำ (กัน false positive เช่น "รองหม้อทอด" vs "หม้อไฟฟ้า")
            if p_family and pn_family and p_family != pn_family:
                return False
            return _names_similar(p.name, pn)

        if str(p.item_id) not in name_override and any(_similar(pn, fam) for pn, fam in posted_keys):
            _skip("name_similar"); continue
        name_filtered.append(p)

    need = count + spares
    scored = rank_products(name_filtered, posted_item_ids=published_ids, top_n=need, mode=mode)

    now_dt = datetime.now(ZoneInfo("Asia/Bangkok"))

    def _to_entry(sp: ScoredProduct, rank: int) -> ShortlistEntry:
        scraped_at_str = str(getattr(sp.product, "scraped_at", "") or "")
        try:
            st = datetime.fromisoformat(scraped_at_str)
            if st.tzinfo is None:
                st = st.replace(tzinfo=ZoneInfo("Asia/Bangkok"))
            age_h = (now_dt - st).total_seconds() / 3600
        except (ValueError, TypeError):
            age_h = -1.0
        return ShortlistEntry(
            product=sp.product,
            score=sp.score,
            rank=rank,
            data_age_h=age_h,
            item_id=sp.product.item_id,
        )

    all_entries = [_to_entry(sp, i + 1) for i, sp in enumerate(scored)]
    primaries = all_entries[:count]
    spares_list = all_entries[count:count + spares]

    elapsed = (_time.monotonic() - t0) * 1000
    return ShortlistResult(
        primaries=primaries,
        spares=spares_list,
        mode=mode,
        count_requested=count,
        spares_requested=spares,
        total_pool=len(pool),
        elapsed_ms=elapsed,
        skip_summary=skip_summary,
        insufficient=len(primaries) < count,
    )


def _attach_sub_id_link(pd: dict, verify_result) -> None:
    """สร้าง link พร้อม Sub ID → verify → อัปเดต pd; ทำไม่ได้ให้เก็บ link เดิมพร้อมเหตุผล (ไม่ block prepare)"""
    iid = pd["item_id"]
    shop_id = shop_id_from_url(getattr(verify_result, "final_url", ""), iid)
    if shop_id:
        pd["shop_id"] = shop_id
    # cookie GraphQL โดน anti-bot 403 ทุกครั้ง และกระตุ้นการตรวจ bot → default ใช้ link จาก offer_snippet แทน
    # (STP_COOKIE_LINK=1 เพื่อลองทางเดิม)
    if os.environ.get("STP_COOKIE_LINK") != "1":
        pd["affiliate_link_status"] = "pending_sub_id_link: use offer_snippet"
        return
    fields = (pd["sub_id_1"], pd["sub_id_2"], pd["sub_id_3"], pd["sub_id_4"])
    link, reason = generate_sub_id_link(iid, shop_id, fields, COOKIE_FILE)
    if not link:
        pd["affiliate_link_status"] = f"pending_sub_id_link: {reason}"
        return
    new_check = check_links_parallel([(link, iid)])
    result = new_check[0] if new_check else None
    if result is None or not result.matched:
        pd["affiliate_link_status"] = "sub_id_link_verify_failed"
        pd["sub_id_link_candidate"] = link
        return
    pd["affiliate_link"] = link
    pd["affiliate_link_destination_check"] = result.to_dict()
    pd["affiliate_link_status"] = "sub_id_link_ok"


def prepare(target_date: str, count: int = 2, mode: str = "normal", items: list[str] | None = None):
    """STEP 1 (Claude Code): pick + caption + download refs + verify links → handoff JSON
    mode: 'normal' (default, commission >= ฿10) หรือ 'first_sale' (hard filters: price 100-400 ฿, commission >= ฿5, rating >= 4.8, sales >= 5,000)
    ค่า gate จริงอยู่ที่ scripts/product_select.py (FIRST_SALE_FILTERS, MIN_COMMISSION_THB)
    count ต้องอยู่ในช่วง [1, len(POST_TIMES)] — ไม่รับค่านอกช่วง
    """
    import time as _time

    if not (1 <= count <= len(POST_TIMES)):
        raise ValueError(
            f"--count {count} ไม่ถูกต้อง: ต้องอยู่ระหว่าง 1–{len(POST_TIMES)} (จำนวน POST_TIMES ที่มี)"
        )
    target = date.fromisoformat(target_date)
    print(f"Preparing {count} packages for {target_date} [mode={mode}]")

    timing: dict = {
        "shortlist_ms": 0.0,
        "live_verify_ms": 0.0,
        "live_verify_count": 0,
        "live_verify_passed": 0,
        "live_verify_failed": 0,
        "live_verify_fail_reasons": {},
        "download_ms": 0.0,
        "total_ms": 0.0,
        "scrape_triggered": False,
        "scrape_blocked": False,
    }
    t_total = _time.monotonic()

    # Phase 1 (offline): shortlist primaries + spares
    t0 = _time.monotonic()
    sl = shortlist(count=count, spares=0 if items else min(count, 2), mode=mode, target_date=target_date,
                   only_ids=set(items) if items else None)
    timing["shortlist_ms"] = (_time.monotonic() - t0) * 1000
    print(f"Pool: {sl.total_pool} products (shortlist: {len(sl.primaries)} primary, {len(sl.spares)} spare)")
    if sl.skip_summary:
        print(f"  Skipped: {sl.skip_summary}")
    if sl.insufficient:
        print(f"WARNING: only {len(sl.primaries)} candidates available (shortlist), need {count}")

    # Phase 2 (live): verify affiliate links — primaries first, then spare fallback
    t0 = _time.monotonic()
    primary_items = [(e.product, e.item_id) for e in sl.primaries]
    spare_items = [(e.product, e.item_id) for e in sl.spares]

    # ตรวจ primaries พร้อมกัน
    primary_links = [(p.affiliate_link, iid) for p, iid in primary_items]
    primary_results = check_links_parallel(primary_links) if primary_links else []

    verify_result_map: dict[str, object] = {}   # item_id → LinkCheckResult
    fail_reasons: dict[str, int] = {}
    # สร้างตาราง: primary → result (ใช้สลับ spare ทีหลัง)
    primary_verify: list[tuple[Product, str, object]] = []  # (product, item_id, result)

    for (product, iid), result in zip(primary_items, primary_results):
        timing["live_verify_count"] += 1
        verify_result_map[iid] = result
        if result.matched:
            timing["live_verify_passed"] += 1
        else:
            timing["live_verify_failed"] += 1
            kind = str(result.error_kind.value) if hasattr(result.error_kind, "value") else str(result.error_kind)
            fail_reasons[kind] = fail_reasons.get(kind, 0) + 1
            print(f"  Link FAIL (primary): item_id={iid} error={result.error!r}")
        primary_verify.append((product, iid, result))

    # spare fallback — ตรวจ spare ที่จะมาแทน primary ที่ fail
    # สำหรับแต่ละ primary ที่ fail (ตามลำดับ): ดึง spare ถัดไปมาแทน
    spare_iter = iter(spare_items)
    spare_verify_cache: dict[str, object] = {}  # item_id → result สำหรับ spare ที่ตรวจแล้ว

    def _verify_next_spare() -> tuple[Product, str, object] | None:
        """ดึง spare ถัดไป ตรวจ link แล้วคืน (product, iid, result) หรือ None"""
        entry = next(spare_iter, None)
        if entry is None:
            return None
        s_product, s_iid = entry
        if s_iid in spare_verify_cache:
            return s_product, s_iid, spare_verify_cache[s_iid]
        spare_link = [(s_product.affiliate_link, s_iid)]
        spare_res_list = check_links_parallel(spare_link)
        s_result = spare_res_list[0] if spare_res_list else None
        if s_result is None:
            return None
        timing["live_verify_count"] += 1
        verify_result_map[s_iid] = s_result
        spare_verify_cache[s_iid] = s_result
        if s_result.matched:
            timing["live_verify_passed"] += 1
            print(f"  Spare promoted: item_id={s_iid}")
        else:
            timing["live_verify_failed"] += 1
            kind = str(s_result.error_kind.value) if hasattr(s_result.error_kind, "value") else str(s_result.error_kind)
            fail_reasons[kind] = fail_reasons.get(kind, 0) + 1
        return s_product, s_iid, s_result

    # สร้าง selected list: verified primary → keep; failed primary + have spare → ใช้ spare; failed + no spare → keep (unverified)
    selected_entries: list[tuple[Product, str, object]] = []  # (product, item_id, verify_result)
    for product, iid, result in primary_verify:
        if result.matched:
            selected_entries.append((product, iid, result))
        else:
            # หา spare ที่ผ่าน
            replaced = False
            while True:
                spare_entry = _verify_next_spare()
                if spare_entry is None:
                    break
                s_product, s_iid, s_result = spare_entry
                if s_result.matched:
                    selected_entries.append((s_product, s_iid, s_result))
                    replaced = True
                    break
                # spare ก็ fail — ลองต่อ
            if not replaced:
                # ไม่มี spare → เก็บ primary ที่ fail (unverified) ไว้ใน handoff เพื่อ manual review
                selected_entries.append((product, iid, result))

    timing["live_verify_fail_reasons"] = fail_reasons
    timing["live_verify_ms"] = (_time.monotonic() - t0) * 1000

    verified_count = sum(1 for _, _, r in selected_entries if r.matched)
    blocked_reason = ""
    if verified_count == 0:
        print("BLOCKED: no verified candidates — run scrape session to populate pool")
        timing["scrape_blocked"] = True
        blocked_reason = "no verified candidates"
    elif verified_count < count:
        print(f"WARNING: only {verified_count} candidates verified (need {count})")

    # Phase 3: generate caption + sub_id สำหรับทุก entry
    from scripts.auto_tune import (
        hook_plan,  # config/tune_active.json (ว่าง = ไม่มี target); ไม่กระทบการเลือกสินค้า
    )
    hook_targets = hook_plan(len(selected_entries), target.toordinal())
    products_data = []
    for i, (product, _iid, _result) in enumerate(selected_entries):
        slot_time = POST_TIMES[i] if i < len(POST_TIMES) else POST_TIMES[-1]
        s1, s2, s3, s4 = generate_sub_id_fields(
            product.product_type or product.item_id, product.item_id, post_date=target,
        )
        products_data.append({
            "item_id": product.item_id,
            "name": product.name,
            "product_type": type_key(product.product_type or "", product.name),
            "shop_name": product.shop_name,
            "affiliate_link": product.affiliate_link,
            "image_urls": product.image_urls,
            "commission_rate": product.commission_rate,
            "sales_count": product.sales_count,
            "category": product.category,
            "price_range": product.price_range,
            "target_post_date": target_date,
            "target_post_time": slot_time,
            "caption": "",  # AI เขียน caption.txt ใน package (lint-caption --sync)
            "sub_id_1": s1,
            "sub_id_2": s2,
            "sub_id_3": s3,
            "sub_id_4": s4,
            "sub_id": f"{s1}-{s2}-{s3}-{s4}",
            "selection_mode": mode,
            "hook_type_target": hook_targets[i] if i < len(hook_targets) else None,  # แนะนำ hook type ให้ AI เขียน caption
            "ab_variant": assign_variant(product.item_id, day=target, slot=i),  # caption A/B (sub id field 5) สลับรายวัน
            "reference_images": [],  # จะ populate หลัง download
            "output_dir": "",        # จะ populate หลัง download
        })

    # Phase 4: download reference images + write product.json (พร้อม link verify result)
    t0 = _time.monotonic()
    for pd, (_, _iid, verify_result) in zip(products_data, selected_entries):
        product = Product(
            name=pd["name"],
            shop_name=pd["shop_name"],
            affiliate_link=pd["affiliate_link"],
            image_urls=pd["image_urls"],
            category=pd["category"],
            item_id=pd["item_id"],
            price_range=pd["price_range"],
        )
        # ตัด path separator ออก (ชื่อแบบ "1/2 นิ้ว" เคยสร้าง folder ซ้อน)
        slug = re.sub(r"[/\\:]+", "-", product.name[:40]).replace(" ", "-").lower()
        # DB image URLs are leads, not proof of the current exact-item listing.
        # Keep automated downloads outside candidates until a person checks them.
        candidate_dir = SCRAPES_DIR / f"prepare-{target_date}" / f"{product.item_id}-{slug}"
        candidate_dir.mkdir(parents=True, exist_ok=True)

        saved = download_images(product, candidate_dir)
        pd["reference_images"] = [str(p) for p in saved]
        pd["output_dir"] = str(candidate_dir)
        pd["affiliate_link_destination_check"] = verify_result.to_dict()

        # ref-512.webp — input ของ image_gen (ลด token ~73%)
        if saved:
            try:
                make_ref_512(saved[0], candidate_dir / "original" / REF_NAME)
            except Exception as e:  # noqa: BLE001 — รูปเสีย: queue จะแสดง ref_512 pending
                print(f"  [WARN] ref-512 failed for {product.item_id}: {e}")

        # affiliate link + Sub ID 4 field แล้ว verify link ใหม่ (link เดิมใน DB ไม่มี Sub ID)
        _attach_sub_id_link(pd, verify_result)

        write_skeleton(candidate_dir, pd)
        status_label = "PASS" if verify_result.matched else "FAIL"
        print(
            f"  Downloaded {len(saved)} reference images for {product.item_id} "
            f"[link={status_label}] [sub_id_link={pd['affiliate_link_status']}]"
        )
    timing["download_ms"] = (_time.monotonic() - t0) * 1000
    timing["total_ms"] = (_time.monotonic() - t_total) * 1000

    # Phase 5: write handoff JSON (พร้อม timing dict)
    HANDOFF_DIR.mkdir(parents=True, exist_ok=True)
    handoff = {
        "created_at": datetime.now(ZoneInfo("Asia/Bangkok")).isoformat(),
        "target_date": target_date,
        "product_count": len(products_data),
        "post_times": POST_TIMES[:len(products_data)],
        "products": products_data,
        "status": "research_pending_manual_verification",
        # BLOCKED = ไม่มีลิงก์ผ่านเลย; auto-prepare อ่านค่านี้เพื่อตัดสินว่าห้าม mark_prepared
        "prepare_status": "blocked" if blocked_reason else "ok",
        "prepare_blocked_reason": blocked_reason,
        "timing": timing,
    }
    handoff_path = HANDOFF_DIR / f"handoff-{target_date}.json"
    handoff_path.write_text(json.dumps(handoff, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nHandoff saved: {handoff_path}")
    print(f"Next: python3 scripts/pipeline.py queue --date {target_date}  (AI เริ่มที่ caption/brief ที่ pending; เปิด ref-512 ยืนยันว่าตรง listing)")
    return handoff_path


def assemble(handoff_path: str):
    """STEP 3 (Claude Code): assemble packages หลัง image gen เสร็จ"""
    path = Path(handoff_path)
    handoff = json.loads(path.read_text(encoding="utf-8"))
    if handoff.get("status") != "approved_for_assemble":
        raise ValueError("handoff ยังไม่ผ่านการตรวจ offer, ลิงก์ในเบราว์เซอร์ และภาพ UGC; ห้ามสร้าง ready-to-post")
    print(f"Assembling {handoff['product_count']} packages for {handoff['target_date']}")

    from scripts.package import create_package

    for pd in handoff["products"]:
        output_dir = Path(pd["output_dir"])
        from scripts.pack_layout import gen_dir as _pack_gen_dir
        from scripts.pack_layout import image_names as _pack_image_names
        gen_dir = _pack_gen_dir(output_dir)

        # หารูปที่ gen แล้ว — ใช้ canonical names ตาม T09-G
        _IMAGE_NAMES = _pack_image_names(output_dir)
        gen_images = [gen_dir / n for n in _IMAGE_NAMES if (gen_dir / n).exists()] if gen_dir.exists() else []
        if len(gen_images) < ALBUM_SIZE:
            missing = [n for n in _IMAGE_NAMES if not (gen_dir / n).exists()] if gen_dir.exists() else list(_IMAGE_NAMES)
            print(f"  SKIP {pd['item_id']}: {len(gen_images)}/{ALBUM_SIZE} images — missing: {missing}")
            continue

        # สร้าง ready-to-post package
        try:
            pkg_dir = create_package(
                product_name=pd["name"],
                product_data=pd,
                caption=pd["caption"],
                affiliate_link=pd["affiliate_link"],
                sub_id=pd["sub_id"],
                generated_images=gen_images[:ALBUM_SIZE],
            )
            print(f"  Package ready: {pkg_dir}")
        except Exception as e:
            print(f"  ERROR {pd['item_id']}: {e}")

    # update handoff status
    handoff["status"] = "packages_assembled"
    handoff["assembled_at"] = datetime.now(ZoneInfo("Asia/Bangkok")).isoformat()
    path.write_text(json.dumps(handoff, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nDone! Packages in {READY_DIR}/")


def _print_pack_plan() -> None:
    try:
        from scripts.pack_status import render as _render_plan
        print(_render_plan() + "\n")
    except Exception as exc:  # noqa: BLE001 - แผนล้มเหลวต้องไม่ทำให้ status เดิมพัง
        print(f"(pack plan unavailable: {exc})\n")


def _print_stale_jobs() -> None:
    for j in stale_jobs():
        print(f"WARNING: launchd job ไม่รันเกิน {HEARTBEAT_MAX_HOURS} ชม.: {j}\n")


def _print_handoffs() -> None:
    print("=== Handoff Files ===")
    if not HANDOFF_DIR.exists():
        print("  (none)")
        return
    for f in sorted(HANDOFF_DIR.glob("handoff-*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        print(f"  {f.name}: {data['product_count']} products, status={data.get('status', '?')}")


def _print_candidates(today: str) -> None:
    """นับ candidate รายวัน + แจ้ง stale (วันผ่านแล้ว) และ orphan (ไม่มี product.json)"""
    print("\n=== Candidates ===")
    if not CANDIDATES_DIR.exists():
        print("  (none)")
        return
    stale: list[str] = []
    orphans: list[str] = []
    for day_dir in sorted(CANDIDATES_DIR.iterdir()):
        if not day_dir.is_dir() or day_dir.name.startswith("."):
            continue
        items = [d for d in day_dir.iterdir() if d.is_dir()]
        if not items:
            continue
        is_past = day_dir.name < today
        tag = " [STALE — archive or reschedule]" if is_past else ""
        print(f"  {day_dir.name}: {len(items)} candidates{tag}")
        for item_dir in items:
            if not (item_dir / "product.json").exists():
                orphans.append(f"02-candidates/{day_dir.name}/{item_dir.name}")
            elif is_past:
                stale.append(f"02-candidates/{day_dir.name}/{item_dir.name}")
    if stale:
        print("  Stale:")
        for s in stale:
            print(f"    {s}")
    if orphans:
        print("  Orphan stubs (no product.json — safe to delete):")
        for o in orphans:
            print(f"    {o}")


def _print_qa_pending() -> None:
    print("\n=== QA Pending ===")
    packages = sorted(p for p in QA_PENDING_DIR.iterdir() if p.is_dir()) if QA_PENDING_DIR.exists() else []
    if not packages:
        print("  (none)")
        return
    for package in packages:
        post_path = package / "post.json"
        checks = json.loads(post_path.read_text(encoding="utf-8")).get("qa_pending_checks", []) if post_path.exists() else []
        print(f"  {package.name}: {len(checks)} checks pending")


def _print_ready() -> None:
    print("\n=== Ready to Post ===")
    if not READY_DIR.exists():
        print("  (none)")
        return
    for pkg in sorted(READY_DIR.iterdir()):
        if pkg.is_dir() and not pkg.name.startswith("."):
            from scripts.pack_layout import gen_dir as _pack_gen_dir
            _g = _pack_gen_dir(pkg)
            has_images = _g.exists() and any(_g.iterdir())
            has_caption = (pkg / "caption.txt").exists()
            status_icon = "ready" if (has_images and has_caption) else "incomplete"
            print(f"  {pkg.name}: {status_icon}")


def _print_reels() -> None:
    """Reel 20:30 (เฉพาะ pack ที่เป็น video candidate)"""
    from scripts.video_ingest import stage as video_stage
    print("\n=== Reel 20:30 ===")
    reel_rows = [(p.name, video_stage(p)) for d in (READY_DIR, SCHEDULED_DIR) if d.exists()
                 for p in sorted(d.iterdir()) if p.is_dir() and video_stage(p) != "none"]
    for name, st in reel_rows:
        print(f"  {name}: {st}")
    if not reel_rows:
        print("  (none)")


def _print_scheduled(today: str) -> None:
    print("\n=== Scheduled (ตั้งเวลาแล้ว รอโพสต์) ===")
    pkgs = (
        sorted(p for p in SCHEDULED_DIR.iterdir() if p.is_dir() and not p.name.startswith("."))
        if SCHEDULED_DIR.exists() else []
    )
    if not pkgs:
        print("  (none)")
        return
    for pkg in pkgs:
        is_past = pkg.name[:10] < today if len(pkg.name) >= 10 else False
        tag = " [PAST — confirm published or move back]" if is_past else ""
        print(f"  {pkg.name}{tag}")


def _print_published(limit: int = 6) -> None:
    print("\n=== Published (recent) ===")
    if not PUBLISHED_DIR.exists():
        print("  (none)")
        return
    for pkg in sorted(PUBLISHED_DIR.iterdir())[-limit:]:
        if pkg.is_dir():
            print(f"  {pkg.name}")


def _print_pool() -> None:
    posted_ids = _get_in_use_item_ids()
    try:
        pool = _load_pool()
        available = [p for p in pool if p.item_id and p.item_id not in posted_ids]
        print("\n=== Pool ===")
        print(f"  Total in DB: {len(pool)}")
        print(f"  Already used: {len(posted_ids)}")
        print(f"  Available: {len(available)}")
    except Exception:
        print("\n=== Pool ===")
        print("  DB not available")


def status():
    """แสดง status ปัจจุบัน"""
    today = datetime.now(ZoneInfo("Asia/Bangkok")).date().isoformat()

    _print_pack_plan()
    _print_stale_jobs()
    _print_handoffs()
    _print_candidates(today)
    _print_qa_pending()
    _print_ready()
    _print_reels()
    _print_scheduled(today)
    _print_published()
    _print_pool()


# ---------------------------------------------------------------------------
# QA subcommand — delegates to qa_assemble; never touches production packages
# ---------------------------------------------------------------------------

def run_qa(
    source: str,
    output: str | None,
    *,
    check_only: bool,
    require_live: bool,
    dhash_threshold: int,
) -> None:
    """Deterministic offline QA + isolated package assembly (opt-in).

    ไม่เขียนอะไรไปยัง ready-to-post หรือ published; ผลลัพธ์จะอยู่ใน
    output/research/image-tests/ เท่านั้น; production gates ไม่เปลี่ยนแปลง
    """
    import json
    from pathlib import Path as _Path

    from scripts.qa_assemble import run as qa_run

    result, code = qa_run(
        _Path(source),
        _Path(output) if output else None,
        check_only=check_only,
        require_live=require_live,
        dhash_threshold=dhash_threshold,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result.get("near_duplicate_warnings"):
        print(
            f"\nWARNING: {len(result['near_duplicate_warnings'])} near-duplicate image pair(s) detected "
            f"(dHash threshold={dhash_threshold}). Visual review required."
        )
    raise SystemExit(code)


# ---------------------------------------------------------------------------
# check-candidate — ตรวจ item_id + product_type ก่อนสร้าง candidate folder
# ---------------------------------------------------------------------------

def check_candidate(item_id: str, product_type: str) -> bool:
    """ตรวจ item_id และ product_type กับ published_index + ทุก pipeline stage
    คืนค่า True ถ้าผ่าน (ไม่ซ้ำ), False ถ้าซ้ำ
    """
    ok = True

    # 1. item_id conflict
    in_use = _get_in_use_item_ids()
    if item_id in in_use:
        print(f"CONFLICT item_id: {item_id} พบแล้วใน pipeline")
        ok = False

    # 2. product_type family ซ้ำกับ published หรือ package ที่อยู่ใน pipeline
    pub_types = _get_published_product_types()
    ptype = type_key(product_type)
    if ptype and ptype in pub_types:
        print(f"CONFLICT product_type: '{product_type}' (family={ptype}) ซ้ำกับ published/in-pipeline")
        ok = False

    if ok:
        print(f"OK: {item_id} / {product_type} — ไม่ซ้ำ")
    return ok


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Lifecycle subcommands — delegates to scripts/lifecycle.py (0 AI tokens)
# ---------------------------------------------------------------------------

LIFECYCLE_COMMANDS = ("mark-scheduled", "mark-published", "check-ready", "import-reports")
IMPORT_STATE_PATH = Path("output/.state/imported_reports.json")


HEARTBEAT_PATH = Path("output/logs/last_run.json")
HEARTBEAT_MAX_HOURS = 26  # job รายวัน: เก่ากว่านี้ = launchd ไม่ได้รัน


def _heartbeat(job: str) -> None:
    """บันทึกเวลารัน job สำเร็จล่าสุด (launchd ล้มเงียบ -> status เตือน)"""
    HEARTBEAT_PATH.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(HEARTBEAT_PATH.read_text(encoding="utf-8")) if HEARTBEAT_PATH.exists() else {}
    data[job] = datetime.now(ZoneInfo("Asia/Bangkok")).isoformat(timespec="seconds")
    HEARTBEAT_PATH.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def stale_jobs(now: datetime | None = None) -> list[str]:
    if not HEARTBEAT_PATH.exists():
        return []
    now = now or datetime.now(ZoneInfo("Asia/Bangkok"))
    out = []
    for job, ts in json.loads(HEARTBEAT_PATH.read_text(encoding="utf-8")).items():
        if job in ("check-ready", "mark-published") and now - datetime.fromisoformat(ts) > timedelta(hours=HEARTBEAT_MAX_HOURS):
            out.append(f"{job} (last {ts})")
    return out


def run_lifecycle(args) -> int:
    """คืน exit code: 0 = ปกติ, 1 = ต้องให้ STP ดู (ขาด package / มีรายการถูกข้าม)"""
    from scripts import lifecycle

    if args.command == "mark-scheduled":
        res = lifecycle.mark_scheduled(args.date, READY_DIR, SCHEDULED_DIR, dry_run=args.dry_run)
        print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
        return 1 if res.skipped else 0

    if args.command == "mark-published":
        res = lifecycle.mark_published(
            SCHEDULED_DIR, PUBLISHED_DIR, PUBLISHED_INDEX,
            grace_minutes=args.grace_minutes, dry_run=args.dry_run,
        )
        print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
        if args.notify and not args.dry_run and (res.moved or res.skipped):
            parts = []
            if res.moved:
                parts.append(f"ย้ายไป published {len(res.moved)}: " + ", ".join(res.moved))
            if res.skipped:
                parts.append(f"ข้าม {len(res.skipped)} (ดู log)")
            lifecycle.notify("STP Picks: mark-published", " | ".join(parts))
        return 1 if res.skipped else 0

    if args.command == "check-ready":
        rep = lifecycle.check_ready(READY_DIR, SCHEDULED_DIR, POST_TIMES, days=args.days,
                                    image_end=lifecycle.IMAGE_POSTS_END)
        # คลิป Reel (2-ready หรือ video candidate เดิม) — เตือนอย่างเดียว ไม่ทำให้ ok=false
        from scripts.reel_ready import check_reels
        from scripts.vss import video_candidate_for
        reels = check_reels(list(rep["slots"]), rep["today"])
        rep["video"] = {d: reels["video"][d] or video_candidate_for(d, [READY_DIR, SCHEDULED_DIR]) for d in rep["slots"]}
        rep["shopee_caption_warnings"] = reels["warnings"]
        # ช่วงที่ยังมีโพสต์รูปไม่ต้องมี Reel ทุกวัน
        rep["video_missing"] = [d for d, v in rep["video"].items()
                                if v is None and d > lifecycle.IMAGE_POSTS_END.isoformat()]
        # โพสต์ที่ตั้งผ่าน API แต่ STP ยังไม่ปักตะกร้า / ใส่ป้าย AI — เตือนอย่างเดียว
        from scripts.fb_post import manual_pending
        rep["fb_manual_pending"] = manual_pending([READY_DIR, SCHEDULED_DIR])
        # เกิน 2 image posts/วัน (นับ package ใน ready + scheduled)
        rep["over_limit"] = {}
        for d in rep["slots"]:
            n = len([1 for x in (READY_DIR, SCHEDULED_DIR) if x.exists() for _ in x.glob(f"{d}_*")])
            if n > len(POST_TIMES):
                rep["over_limit"][d] = n
        if args.check_cookie:
            from scripts.prepare_assets import check_cookie, find_probe_item
            ok, reason = check_cookie(COOKIE_FILE, find_probe_item([SCHEDULED_DIR, PUBLISHED_DIR]))
            rep["cookie"] = {"ok": ok, "reason": reason}
            rep["ok"] = rep["ok"] and ok
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        if args.notify and rep["missing"]:
            lifecycle.notify(
                "STP Picks: package ไม่ครบ",
                f"ขาด {len(rep['missing'])} รอบ: " + ", ".join(rep["missing"]),
            )
        if args.notify and not rep.get("cookie", {"ok": True})["ok"]:
            lifecycle.notify("STP Picks: cookie Shopee ใช้ไม่ได้", f"{rep['cookie']['reason']} — export .shopee_session.json ใหม่")
        if args.notify and rep["fb_manual_pending"]:
            lifecycle.notify("STP Picks: ยังไม่ปักตะกร้า",
                             f"เปิด Business Suite กด ปรับแต่ง รวดเดียว {len(rep['fb_manual_pending'])} โพสต์: "
                             + ", ".join(rep["fb_manual_pending"]))
        if args.notify and rep["video_missing"]:
            lifecycle.notify("STP Picks: ยังไม่มีคลิป Reel",
                             "ไม่มี final.mp4 ใน 2-ready: " + ", ".join(rep["video_missing"]))
        if args.notify and rep["shopee_caption_warnings"]:
            lifecycle.notify("STP Picks: caption Shopee Video ต้องแก้",
                             "; ".join(f"{k}: {', '.join(v)}" for k, v in rep["shopee_caption_warnings"].items())[:300])
        return 0 if rep["ok"] else 1

    if args.command == "import-reports":
        res = lifecycle.import_new_reports(Path(args.dir), IMPORT_STATE_PATH)
        print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
        if args.notify and (res.moved or res.skipped):
            msg = f"import {len(res.moved)} ไฟล์" + (f", error {len(res.skipped)}" if res.skipped else "")
            lifecycle.notify("STP Picks: import report", msg)
        return 1 if res.skipped else 0

    raise ValueError(f"unknown lifecycle command: {args.command}")


def run_video_pick(args) -> int:
    from scripts import lifecycle
    from scripts.vss import pick_daily
    rep = pick_daily(args.date, [READY_DIR, SCHEDULED_DIR], dry_run=args.dry_run)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if args.notify and rep["all_below_b"]:
        lifecycle.notify("STP Picks: video", f"{args.date} ทุกตัว VSS < 60 — เลือกเองหรือข้าม Reels")
    return 1 if rep["all_below_b"] or not rep["ranking"] else 0


def _entry_type(e: dict) -> str:
    return type_key(str(e.get("product_type") or ""), e.get("name") or "")


def _reserved_from_shortlists(today: date, skip_date: str | None = None) -> tuple[set[str], set[str]]:
    """สินค้า/ประเภทที่ shortlist ของวันอื่น (วันนี้เป็นต้นไป) จองไว้แล้ว"""
    ids: set[str] = set()
    types: set[str] = set()
    for f in sorted(HANDOFF_DIR.glob("shortlist-*.json")) if HANDOFF_DIR.exists() else []:
        d = f.stem.removeprefix("shortlist-")
        if d == skip_date or d < today.isoformat():
            continue
        for e in json.loads(f.read_text(encoding="utf-8")).get("primaries", []):
            ids.add(str(e.get("item_id")))
            t = _entry_type(e)
            if t:
                types.add(t)
    return ids, types


def _date_filled(d: str) -> bool:
    return len([1 for x in (READY_DIR, SCHEDULED_DIR) if x.exists() for _ in x.glob(f"{d}_*")]) >= len(POST_TIMES)


def run_daily_shortlist(args) -> int:
    """shortlist ทุกวันที่ยังว่างใน today+1 .. today+days_ahead → shortlist-<date>.json + notify ให้ STP veto
    สินค้า/ประเภทไม่ซ้ำข้ามวัน; วันที่มี shortlist อยู่แล้วข้าม (ยกเว้น --force); ไม่ prepare เอง"""
    from datetime import timedelta

    from scripts import lifecycle
    today = datetime.now(ZoneInfo("Asia/Bangkok")).date()
    dates = [(today + timedelta(days=o)).isoformat() for o in range(1, args.days_ahead + 1)]
    if getattr(args, "min_days_left", 0):  # โหมด batch: รันเฉพาะเมื่อวันที่เติมแล้วติดกันจาก today+1 เหลือน้อยกว่า N วัน
        covered = 0
        for d in dates:
            if not (_date_filled(d) or (HANDOFF_DIR / f"shortlist-{d}.json").exists()):
                break
            covered += 1
        if covered >= args.min_days_left:
            print(json.dumps({"skipped": "enough_days_covered", "covered": covered}, ensure_ascii=False))
            return 0
    report: list[dict] = []
    insufficient = False
    for d in dates:
        out = HANDOFF_DIR / f"shortlist-{d}.json"
        if _date_filled(d):
            report.append({"date": d, "skipped": "already_filled"}); continue
        if out.exists() and not args.force:
            report.append({"date": d, "skipped": "shortlist_exists", "file": str(out)}); continue
        ex_ids, ex_types = _reserved_from_shortlists(today, skip_date=d)
        res = shortlist(count=args.count, spares=args.spares, mode=args.mode, target_date=d,
                        exclude_ids=ex_ids, exclude_types=ex_types)
        data = res.to_dict()
        # กันประเภทซ้ำกันเองในวันเดียว: เลื่อน spare ขึ้นแทน
        picks, seen = [], set()
        for e in data["primaries"] + data["spares"]:
            t = _entry_type(e)
            if t and t in seen:
                continue
            seen.add(t)
            picks.append(e)
        data["primaries"], data["spares"] = picks[:args.count], picks[args.count:]
        data["insufficient"] = len(data["primaries"]) < args.count
        insufficient |= data["insufficient"]
        if not data["primaries"]:
            # ไม่เขียนไฟล์ว่าง — ไม่งั้นรอบถัดไปจะข้ามวันนี้ (shortlist_exists) ทั้งที่ยังไม่มีสินค้า
            report.append({"date": d, "insufficient": True, "primaries": []}); continue
        if getattr(args, "veto_hours", None):
            from scripts import auto_pick
            auto_pick.stamp_deadline(data, args.veto_hours)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        grid = None
        try:  # grid รูปผู้สมัคร: ล้มเหลวต้องไม่ทำให้ shortlist พัง
            from scripts.candidate_grid import build_grid
            grid = str(build_grid(data, out.with_suffix(".png"), title=d))
        except Exception as exc:  # noqa: BLE001
            print(f"grid skipped {d}: {exc}", file=sys.stderr)
        report.append({"date": d, "file": str(out), "grid": grid, "insufficient": data["insufficient"],
                       "primaries": [{k: e.get(k) for k in ("item_id", "name", "product_type", "price_range",
                                                            "commission_rate", "sales_count", "rating")}
                                     for e in data["primaries"]]})
    batch_grid = None
    try:  # grid รวมทุกวัน: ตอบเลขครั้งเดียว
        from scripts.candidate_grid import build_grid, merge_batch
        days = [(r["date"], json.loads(Path(r["file"]).read_text(encoding="utf-8"))) for r in report if r.get("file")]
        if len(days) > 1:
            batch_grid = str(build_grid(merge_batch(days), HANDOFF_DIR / f"shortlist-batch-{today.isoformat()}.png",
                                        title=f"batch {days[0][0]}..{days[-1][0]}"))
            report.append({"batch_grid": batch_grid})
    except Exception as exc:  # noqa: BLE001
        print(f"batch grid skipped: {exc}", file=sys.stderr)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    picked = [r for r in report if "primaries" in r]
    if args.notify and picked:
        msg = " | ".join(f"{r['date'][5:]}: " + ", ".join(str(e["name"])[:20] for e in r["primaries"]) for r in picked)
        grids = [r["batch_grid"] for r in report if "batch_grid" in r] or [r.get("grid") for r in picked if r.get("grid")]
        lifecycle.notify("STP Picks: shortlist (veto ได้)", msg + " | veto ได้ถึง 19:30", tags="shopping_cart", image=grids[0] if grids else None)
    if getattr(args, "veto_hours", None) and picked:
        from scripts import auto_pick
        print(f"\n# ระบบเลือกให้แล้ว — ไม่ veto = prepare อัตโนมัติหลัง {args.veto_hours:g} ชม. (auto-prepare)")
        for r in picked:
            print("\n".join(auto_pick.veto_hint(r["date"], r["primaries"])))
    return 1 if insufficient else 0


def run_veto(args) -> int:
    from scripts import auto_pick
    res = auto_pick.veto(HANDOFF_DIR, args.date, args.which, reason=args.reason or "")
    print(json.dumps(res, ensure_ascii=False))
    return 0


def run_auto_prepare(args) -> int:
    """prepare เฉพาะ primaries ของ shortlist ที่พ้น veto_deadline (ไม่ถูก veto) — ข้ามวันที่ prepare ไปแล้ว"""
    from scripts import auto_pick
    if getattr(args, "gen", False) and not args.dry_run:  # รอบ 19:35: จัดโฟลเดอร์ Reel บน Drive แม้ไม่มีงาน prepare (fail-soft)
        from scripts import drive_sync
        print(json.dumps({"drive": drive_sync.housekeeping()}, ensure_ascii=False))
    files = auto_pick.due_files(HANDOFF_DIR)
    if not files:
        print(json.dumps({"skipped": "nothing_due"}))
        return 0
    rc = 0
    prepared: list[Path] = []
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        date_s = f.stem.removeprefix("shortlist-")
        ids = [str(e["item_id"]) for e in d["primaries"]]
        print(f"auto-prepare {date_s}: {ids}")
        if args.dry_run:
            continue
        try:
            handoff_path = prepare(date_s, len(ids), mode=d.get("mode", "first_sale"), items=ids)
        except (SystemExit, ValueError) as exc:  # prepare ล้ม — ไม่ mark เพื่อให้รอบหน้าลองใหม่
            auto_pick.record_attempt(f, ok=False, reason=f"prepare error: {exc}")
            print(f"auto-prepare {date_s} failed: {exc}", file=sys.stderr); rc = 1
            continue
        ok, reason = auto_pick.prepare_outcome(handoff_path)
        auto_pick.record_attempt(f, ok=ok, reason=reason)
        if ok:
            auto_pick.mark_prepared(f)
            prepared.append(Path(handoff_path))
        else:  # BLOCKED/ไม่มีลิงก์ผ่าน: handoff ถูกเขียนแล้วแต่ยังไม่นับว่าเสร็จ — status คง pending ลองใหม่รอบหน้า
            print(f"auto-prepare {date_s} BLOCKED (not marked prepared): {reason}", file=sys.stderr); rc = 1
    if getattr(args, "gen", False) and prepared:  # gen + pre-QA + QA ใน background แล้ว ntfy review sheet
        from scripts import auto_gen
        res = auto_gen.run(prepared)
        print(json.dumps({"auto_gen": res}, ensure_ascii=False))
        rc = rc or (1 if res.get("error") else 0)
    return rc


# ---------------------------------------------------------------------------
# AI work queue + caption/brief helpers (0 AI tokens)
# ---------------------------------------------------------------------------

def _queue_packages(target_date: str | None) -> list[Path]:
    """package ที่อยู่ใน handoff (output_dir) — แหล่งเดียวกับที่ gen_images / assemble ใช้"""
    pattern = f"handoff-{target_date}.json" if target_date else "handoff-*.json"
    dirs: list[Path] = []
    for f in sorted(HANDOFF_DIR.glob(pattern)) if HANDOFF_DIR.exists() else []:
        for pd in json.loads(f.read_text(encoding="utf-8")).get("products", []):
            if pd.get("output_dir") and Path(pd["output_dir"]).is_dir():
                dirs.append(Path(pd["output_dir"]))
    return dirs


def run_ai_helpers(args) -> int:
    from scripts.brief import render_package
    from scripts.caption_lint import lint_package

    if args.command == "archive-pack":
        from scripts.archive_pack import main as archive_main
        return archive_main((["--duplicates"] if args.duplicates else []) + list(args.packs)
                            + (["--reason", args.reason] if args.reason else []) + (["--apply"] if args.apply else []))
    if args.command in ("approve-words", "approve-images"):
        from scripts import release_gate
        try:
            if args.command == "approve-words":
                release_gate.approve_words(Path(args.package), args.line)
                print(f"บันทึก STP OK คำ: {args.package}")
            else:
                for p in args.packs:
                    print(f"บันทึก STP OK รูป {release_gate.approve_images(Path(p))} ใบ: {p}")
        except (ValueError, OSError) as exc:
            print(f"ไม่สำเร็จ: {exc}", file=sys.stderr)
            return 1
        return 0
    if args.command == "queue":
        states = [queue_state(p) for p in _queue_packages(args.date)]
        print(json.dumps(states, ensure_ascii=False, indent=2))
        return 0
    results: dict[str, dict] = {}
    for pkg in args.package:
        if args.command == "lint-caption":
            results[pkg] = lint_package(Path(pkg), sync=args.sync)
        else:
            results[pkg] = render_package(Path(pkg))
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0 if all(r["ok"] for r in results.values()) else 1


def main():
    import argparse

    # qa_assemble imported lazily inside the qa branch to avoid loading it for
    # prepare / assemble / status (backward compat)
    _QA_DHASH_DEFAULT = 8  # must stay in sync with qa_assemble.DHASH_DEFAULT_THRESHOLD

    def _qa_threshold_type(value: str) -> int:
        try:
            v = int(value)
        except ValueError:
            raise argparse.ArgumentTypeError(f"ต้องเป็น integer, ได้รับ: {value!r}")
        if not 0 <= v <= 64:
            raise argparse.ArgumentTypeError(f"ต้องอยู่ในช่วง 0–64, ได้รับ: {v}")
        return v

    parser = argparse.ArgumentParser(description="Daily posting pipeline")
    sub = parser.add_subparsers(dest="command")

    # prepare
    prep = sub.add_parser("prepare", help="Pick + caption + verify + handoff")
    prep.add_argument("--date", required=True, help="Target post date (YYYY-MM-DD)")
    prep.add_argument("--items", nargs="+", help="item_id ที่ STP เลือกแล้ว (จำกัด pool เฉพาะตัวนี้ gate ยังทำงาน)")
    prep.add_argument("--count", type=int, default=2, help="Number of packages (default: 2, max: len(POST_TIMES))")
    prep.add_argument(
        "--mode", choices=["normal", "first_sale"], default="normal",
        help="Selection mode: normal (commission >= ฿10) or first_sale (price 100-400 ฿, commission >= ฿5, rating >= 4.8, sales >= 5,000)",
    )

    # assemble
    asm = sub.add_parser("assemble", help="Assemble packages after image gen")
    asm.add_argument("--handoff", required=True, help="Path to handoff JSON")

    # status
    sub.add_parser("status", help="Show current pipeline status")

    dr = sub.add_parser("doctor", help="เช็ค token/cookie/launchd/คิว/pack ค้าง ในคำสั่งเดียว (read-only; exit 1 ถ้ามี FAIL)")
    dr.add_argument("--days", type=int, default=4, help="horizon ของคิวที่ต้องครบ (default 4)")
    dr.add_argument("--json", action="store_true")
    vq = sub.add_parser("validate-queue", help="ตรวจกฎทั้งคิว ready+scheduled รอบเดียวก่อนตั้งเวลา (read-only; exit 1 ถ้ามี FAIL)")
    vq.add_argument("--json", action="store_true")

    sub.add_parser("build-pack", add_help=False,
                   help="หลังได้ brief: gen > pre-QA > callout > lint > dry-run > preview (ไม่ยิง FB; ดู build-pack --help)")

    sub.add_parser("schedule-batch", add_help=False,
                   help="หลัง STP OK รูป: ตั้งเวลา FB + ป้าย AI + verify ทุก pack (dry-run default; ดู schedule-batch --help)")

    aw = sub.add_parser("approve-words", help="บันทึกว่า STP OK คำ 4 บรรทัดของ pack (ก่อน gen รูป)")
    aw.add_argument("--package", required=True)
    aw.add_argument("--line", action="append", required=True, help="ใส่ 4 ครั้ง ตามลำดับรูป")
    ai_ = sub.add_parser("approve-images", help="บันทึกว่า STP OK รูปที่จะโพสต์ (ก่อน schedule-batch --live)")
    ai_.add_argument("packs", nargs="+")

    # check-candidate — ตรวจ item_id + product_type ก่อนสร้าง candidate folder
    chk = sub.add_parser("check-candidate", help="ตรวจ item_id + product_type ว่าซ้ำหรือไม่")
    chk.add_argument("--item-id", required=True, help="Shopee item ID")
    chk.add_argument("--product-type", required=True, help="product_type สั้นๆ เช่น tumbler, parcel_basket")

    # shortlist — offline candidate preview (ไม่เปิด browser ไม่ verify link ไม่ gen รูป)
    sl_parser = sub.add_parser(
        "shortlist",
        help="Offline candidate shortlist — no browser, no link verify, no image gen",
    )
    sl_parser.add_argument(
        "--mode", choices=["normal", "first_sale"], default="normal",
        help="Selection mode (default: normal)",
    )
    sl_parser.add_argument("--count", type=int, default=2, help="Number of primary candidates (default: 2)")
    sl_parser.add_argument("--spares", type=int, default=2, help="Number of spare candidates (default: 2)")
    sl_parser.add_argument("--date", dest="target_date", default=None, help="Target date YYYY-MM-DD (default: today)")

    # qa — deterministic offline QA and isolated package assembly
    qa_parser = sub.add_parser(
        "qa",
        help="Deterministic offline QA + isolated package assembly (opt-in; never touches production)",
    )
    qa_parser.add_argument("--source", required=True, help="Existing offline test package directory")
    qa_parser.add_argument("--output", help="New isolated test-package path (omit for --check-only)")
    qa_parser.add_argument("--check-only", action="store_true", help="Validate without assembling an output package")
    qa_parser.add_argument("--require-live", action="store_true", help="Require same-day offer, commission and link evidence")
    qa_parser.add_argument(
        "--dhash-threshold", type=_qa_threshold_type, default=_QA_DHASH_DEFAULT,
        metavar="BITS",
        help=f"Hamming distance threshold for near-duplicate warning (default: {_QA_DHASH_DEFAULT}; range 0-64)",
    )

    # lifecycle — ย้าย package / เช็คความพร้อม / import report (scripts/lifecycle.py)
    ms = sub.add_parser("mark-scheduled", help="ย้าย ready-to-post/<date>_* -> scheduled/ หลัง STP ตั้งเวลาแล้ว")
    ms.add_argument("--date", required=True, help="วันโพสต์ YYYY-MM-DD")
    ms.add_argument("--dry-run", action="store_true", help="แสดงผลอย่างเดียว ไม่ย้ายไฟล์")

    mp = sub.add_parser("mark-published", help="ย้าย scheduled/ ที่เลยเวลาโพสต์ -> published/ + อัปเดต published_index.json")
    mp.add_argument("--dry-run", action="store_true", help="แสดงผลอย่างเดียว ไม่ย้ายไฟล์")
    mp.add_argument("--grace-minutes", type=int, default=10, help="รอหลังเวลาโพสต์กี่นาทีก่อนย้าย (default: 10)")
    mp.add_argument("--notify", action="store_true", help="แจ้ง macOS notification เมื่อมีการย้าย/ข้าม")

    cr = sub.add_parser("check-ready", help="เช็คว่าทุกรอบโพสต์ N วันข้างหน้ามี package แล้ว")
    cr.add_argument("--days", type=int, default=2, help="จำนวนวันข้างหน้าที่ตรวจ (default: 2)")
    cr.add_argument("--notify", action="store_true", help="แจ้ง macOS notification ถ้าขาด")
    cr.add_argument("--check-cookie", action="store_true", help="ตรวจ .shopee_session.json ว่ายังสร้าง link ได้ (GraphQL 1 call)")

    ir = sub.add_parser("import-reports", help="import CSV ใหม่ใน click-reports/ (จำ hash ไฟล์ที่ import แล้ว)")
    ir.add_argument("--dir", default="click-reports", help="โฟลเดอร์ report (default: click-reports)")
    ir.add_argument("--notify", action="store_true", help="แจ้ง macOS notification เมื่อ import")

    sub.add_parser("ab-report", help="สรุป click ตาม caption variant A/B (join click-reports/)")

    # AI work queue + deterministic helpers ของ caption/brief
    ov = sub.add_parser("offer-verify", help="บันทึกหลักฐาน offer สด (ราคา variant/สต็อก/คอม) ลง product.json ของ pack")
    ov.add_argument("--package", required=True)
    ov.add_argument("--mode", required=True, choices=["normal", "first_sale"], help="selection mode ของ pack นี้")
    ov.add_argument("--price", type=float, required=True, help="ราคา variant ที่จะโปรโมต")
    ov.add_argument("--variant", required=True, help="variant ที่จะโปรโมต (ชื่อ/ตัวเลือกบนหน้า offer)")
    ov.add_argument("--in-stock", action="store_true", help="ยืนยันว่ามีสต็อก")
    ov.add_argument("--commission-rate", type=float, required=True, help="อัตราคอม social สดจากหน้า offer (เปอร์เซ็นต์)")

    vf = sub.add_parser("video-flow", help="สร้าง video-flow.md (Flow prompt + shot list + ข้อความบนจอ) ใน pack")
    vf.add_argument("pack", help="path ของ pack (มี caption.txt + annotated/)")

    vp2 = sub.add_parser("video-prompt", help="สร้าง video-prompt.md (Flow prompt A universal + B adaptive) จาก pack หรือ --date")
    vp2.add_argument("pack", nargs="?", help="path ของ pack")
    vp2.add_argument("--date", help="YYYY-MM-DD: ทุก video candidate ของวันนั้น")

    q = sub.add_parser("queue", help="แสดงว่า package ไหนรออะไร (AI caption/brief, Codex, STP)")
    q.add_argument("--date", help="วันโพสต์ YYYY-MM-DD (default: ทุก handoff)")

    ap_ = sub.add_parser("archive-pack", help="ย้าย pack ที่ไม่ใช้ไป output/archive/<reason>/ (ไม่ลบ; default dry-run)")
    ap_.add_argument("packs", nargs="*")
    ap_.add_argument("--reason", choices=("duplicate", "dropped", "stale"))
    ap_.add_argument("--duplicates", action="store_true", help="สำเนา prepare-* ของ pack ที่ published/scheduled แล้ว")
    ap_.add_argument("--apply", action="store_true", help="ย้ายจริง")

    lc = sub.add_parser("lint-caption", help="ตรวจ format caption.txt (CTA, hashtag, banned, emoji)")
    lc.add_argument("--package", required=True, nargs="+", help="package dir(s)")
    lc.add_argument("--sync", action="store_true", help="แก้บรรทัดพิกัดให้ตรง link ล่าสุด + เขียน caption เข้า post.json เมื่อผ่าน")

    rl_ = sub.add_parser("rules", help="พิมพ์กฎของ stage เดียว (core + stage + skill) เพื่อลด token; --list ดูขนาด")
    rl_.add_argument("stage", nargs="?", help="select|caption|brief|qa|schedule|video|files")
    rl_.add_argument("--list", action="store_true")

    bc = sub.add_parser("brief-context", help="ข้อมูลสั้น ๆ + โครงที่ต้องเติมใน brief.json (แทนอ่าน rules/image.md ทั้งไฟล์)")
    bc.add_argument("--package", required=True)

    cp = sub.add_parser("check-pack", help="lint caption + validate brief ในคำสั่งเดียว (อ่านอย่างเดียว ไม่ sync)")
    cp.add_argument("--package", required=True, nargs="+", help="package dir(s)")

    rb = sub.add_parser("render-brief", help="render image-generation.md จาก brief.json")
    rb.add_argument("--package", required=True, nargs="+", help="package dir(s)")

    rp = sub.add_parser("room-plates", help="room library: gen plate ห้องเปล่า (codex) + review.jpg ให้ STP approve")
    rp.add_argument("rooms", nargs="*", help="room id (default: ทุกห้องใน config/room_plates.json)")
    rp.add_argument("--force", action="store_true", help="gen ใหม่แม้มีไฟล์ (ของเดิมเข้า archive/)")
    rp.add_argument("--dry-run", action="store_true", help="แสดง prompt อย่างเดียว")
    rp.add_argument("--approve", nargs="+", metavar="ROOM", help="STP OK แล้ว: room id หรือ all -> บันทึก hash")

    rc = sub.add_parser("room-check", help="เทียบรูป 4 ใบกับ room plate + กันเอง (histogram/warmth) flag ใบที่ฉากหลุด")
    rc.add_argument("--package", required=True, nargs="+", help="package dir(s)")

    dsy = sub.add_parser("drive-sync", help="อัปรูป 4 ใบไม่มีตัวหนังสือของ pack ขึ้น Google Drive (rclone) ไว้ทำ Reel จากมือถือ")
    dsy.add_argument("--package", nargs="+", help="package dir(s)")
    dsy.add_argument("--all-pending", action="store_true", help="ทุก pack ใน ready-to-post/scheduled ที่ยังไม่ถึงวันโพสต์")
    dsy.add_argument("--days", type=int, default=7)
    dsy.add_argument("--housekeeping", action="store_true", help="มีคลิป -> 2-ready, Reel ขึ้น FB แล้ว -> _done")
    dsy.add_argument("--watch", action="store_true", help="ต่อคลิปใหม่ + ย้าย 2-ready")
    dsy.add_argument("--migrate", action="store_true", help="list โฟลเดอร์แบบเก่าที่จะย้ายเข้าโครงใหม่")
    dsy.add_argument("--apply", action="store_true", help="ใช้กับ --migrate: ย้ายจริง")
    dsy.add_argument("--dry-run", action="store_true")
    dsy.add_argument("--check", action="store_true", help="ทดสอบ rclone + remote")

    vp = sub.add_parser("video-pick", help="เลือก video candidate 1 ตัว/วันด้วย VSS → video-candidate.md")
    vp.add_argument("--date", required=True, help="วันโพสต์ YYYY-MM-DD")
    vp.add_argument("--dry-run", action="store_true")
    vp.add_argument("--notify", action="store_true", help="แจ้งถ้าทุกตัว VSS < 60")

    ds = sub.add_parser("daily-shortlist", help="shortlist ทุกวันที่ว่างถึง today+N → output/.handoff/shortlist-<date>.json + notify")
    ds.add_argument("--force", action="store_true", help="ทำ shortlist ใหม่แม้มีไฟล์อยู่แล้ว")
    ds.add_argument("--days-ahead", type=int, default=4)
    ds.add_argument("--min-days-left", type=int, default=0,
                    help="ข้ามถ้าวันที่เติมแล้วติดกันจาก today+1 >= N (ใช้กับ job 07:30 ให้รันเมื่อเหลือ <N วัน)")
    ds.add_argument("--count", type=int, default=2)
    ds.add_argument("--spares", type=int, default=2)
    ds.add_argument("--mode", choices=["normal", "first_sale"], default="normal")
    ds.add_argument("--notify", action="store_true")
    ds.add_argument("--veto-hours", type=float, default=None,
                    help="auto-pick: ตั้ง veto_deadline = ตอนนี้ + N ชม. (หลังนั้น auto-prepare จะ prepare ให้เอง)")
    vt = sub.add_parser("veto", help="veto สินค้าที่ auto-pick เลือก → สลับ spare ขึ้นแทน")
    vt.add_argument("date", help="วันโพสต์ YYYY-MM-DD")
    vt.add_argument("which", help="เลขลำดับ (1,2) | item_id | product_type")
    vt.add_argument("--reason", default="")
    ap_ = sub.add_parser("auto-prepare", help="prepare shortlist ที่พ้น veto_deadline แล้ว (ไม่ถูก veto)")
    ap_.add_argument("--dry-run", action="store_true")
    ap_.add_argument("--gen", action="store_true",
                     help="หลัง prepare: caption/brief (claude sonnet) -> gen -> pre-QA -> QA -> ntfy review sheet (background)")

    rl = sub.add_parser("run-log", help="สรุปเวลา + token ของแต่ละรอบที่รัน (output/logs/run_log.jsonl)")
    rl.add_argument("--days", type=int, default=7)

    st = sub.add_parser("stats", help="สรุป token + เวลา ต่อวัน/สัปดาห์ (Claude session JSONL + run-log) -> data/usage_log.jsonl")
    st.add_argument("--by", choices=["day", "week"], default="day")
    st.add_argument("--days", type=int, default=14)
    st.add_argument("--projects-dir", help="default ~/.claude/projects")

    ho = sub.add_parser("handoff", help="สร้าง docs/HANDOFF.md สรุปสถานะให้ session ใหม่ (ส่วน MANUAL เก็บไว้ตอนรันซ้ำ)")
    ho.add_argument("--commit", action="store_true", help="commit เฉพาะ docs/HANDOFF.md (ไม่ push)")

    wr = sub.add_parser("weekly-report", help="รายงานรายสัปดาห์ (ภาษาไทย): FB insights + Shopee clicks + A/B -> output/reports/")
    wr.add_argument("--days", type=int, default=7)
    wr.add_argument("--fetch", action="store_true", help="ดึง FB insights ใหม่ก่อน (ต้องมี token ใน .env; GET only)")
    wr.add_argument("--daily", action="store_true", help="สรุปสั้นรายวัน (เมื่อวาน-วันนี้) + token/เวลา -> output/reports/daily-<date>.md")
    wr.add_argument("--notify", action="store_true", help="แจ้ง macOS notification เมื่อเสร็จ")

    tn = sub.add_parser("tune", help="auto-tune hook mix + slot: show | propose | apply | revert (apply ต้อง STP สั่งเอง)")
    tn.add_argument("action", nargs="?", default="show", choices=["show", "propose", "apply", "revert"])

    if sys.argv[1:2] == ["build-pack"]:  # option ของ build-pack อยู่ใน scripts/build_pack.py
        from scripts.build_pack import main as build_pack_main
        raise SystemExit(build_pack_main(sys.argv[2:]))
    if sys.argv[1:2] == ["schedule-batch"]:  # option อยู่ใน scripts/schedule_batch.py
        from scripts.schedule_batch import main as schedule_batch_main
        raise SystemExit(schedule_batch_main(sys.argv[2:]))
    args = parser.parse_args()

    if args.command == "tune":
        from scripts.auto_tune import run as run_tune
        raise SystemExit(run_tune(args.action))
    if args.command == "stats":
        from scripts.usage_stats import run as run_stats
        print(run_stats(by=args.by, days=args.days, projects_dir=Path(args.projects_dir) if args.projects_dir else None))
        raise SystemExit(0)
    if args.command == "handoff":
        from scripts.handoff import run as run_handoff
        raise SystemExit(run_handoff(commit=args.commit))
    if args.command == "weekly-report":
        from scripts.weekly_report import run as run_weekly
        raise SystemExit(run_weekly(days=args.days, fetch=args.fetch, notify=args.notify, daily=args.daily, usage=args.daily))
    if args.command in ("doctor", "validate-queue"):
        from scripts import doctor
        raise SystemExit(doctor.main(queue_only=args.command == "validate-queue",
                                     days=getattr(args, "days", 4), as_json=args.json))
    if args.command == "run-log":
        from scripts.run_log import summarize
        print(json.dumps(summarize(args.days), ensure_ascii=False, indent=2))
        raise SystemExit(0)
    if args.command == "room-plates":
        from scripts.room_plates import run as run_room_plates
        args.rooms = args.rooms or None
        raise SystemExit(run_room_plates(args))
    if args.command == "room-check":
        from scripts.room_check import check_package
        results = {pkg: check_package(Path(pkg)) for pkg in args.package}
        print(json.dumps(results, ensure_ascii=False, indent=2))
        raise SystemExit(0 if all(r["ok"] for r in results.values()) else 1)
    if args.command == "video-pick":
        raise SystemExit(run_video_pick(args))
    if args.command == "veto":
        raise SystemExit(run_veto(args))
    if args.command == "auto-prepare":
        raise SystemExit(run_auto_prepare(args))
    if args.command == "daily-shortlist":
        raise SystemExit(run_daily_shortlist(args))
    if args.command in ("rules", "brief-context", "check-pack"):
        from scripts import stage_rules
        if args.command == "rules":
            if args.list or not args.stage:
                print(json.dumps(stage_rules.sizes(), ensure_ascii=False, indent=2))
            else:
                print(stage_rules.bundle(args.stage))
            return 0
        if args.command == "brief-context":
            print(json.dumps(stage_rules.brief_context(Path(args.package)), ensure_ascii=False, indent=2))
            return 0
        results = [stage_rules.check_pack(Path(p)) for p in args.package]
        print(json.dumps(results, ensure_ascii=False, indent=2))
        raise SystemExit(0 if all(r["ok"] for r in results) else 1)
    if args.command in ("queue", "archive-pack", "lint-caption", "render-brief", "approve-words", "approve-images"):
        raise SystemExit(run_ai_helpers(args))
    if args.command == "ab-report":
        ab_print_report()
        return 0
    if args.command == "offer-verify":
        from scripts.prepare_assets import record_offer_check
        p = record_offer_check(Path(args.package), mode=args.mode, variant=args.variant, variant_price=args.price,
                               in_stock=args.in_stock, commission_rate=args.commission_rate)
        print(json.dumps(p["offer_live_check"], ensure_ascii=False))
        return 0

    if args.command == "video-prompt":
        from scripts import video_prompt
        if not (args.pack or args.date):
            raise SystemExit("ระบุ pack หรือ --date")
        sys.argv = ["video_prompt"] + ([args.pack] if args.pack else ["--date", args.date])
        raise SystemExit(video_prompt.main())
    if args.command == "drive-sync":
        from scripts import drive_sync
        argv_ = ["--days", str(args.days)] + (["--package", *args.package] if args.package else [])
        argv_ += [f for f, on in (("--all-pending", args.all_pending), ("--dry-run", args.dry_run), ("--check", args.check),
                                    ("--housekeeping", args.housekeeping), ("--migrate", args.migrate), ("--watch", args.watch), ("--apply", args.apply)) if on]
        raise SystemExit(drive_sync.main(argv_))
    if args.command == "video-flow":
        from scripts.video_flow import write as write_video_flow
        print(write_video_flow(Path(args.pack)))
        return 0

    if args.command in LIFECYCLE_COMMANDS:
        code = run_lifecycle(args)
        _heartbeat(args.command)
        raise SystemExit(code)
    if args.command == "check-candidate":
        passed = check_candidate(args.item_id, args.product_type)
        raise SystemExit(0 if passed else 1)
    elif args.command == "shortlist":
        result = shortlist(
            count=args.count,
            spares=args.spares,
            mode=args.mode,
            target_date=args.target_date,
        )
        import sys as _sys
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        print(
            f"shortlist: {len(result.primaries)} primary, {len(result.spares)} spare"
            f" | elapsed={result.elapsed_ms:.1f}ms | pool={result.total_pool}"
            f" | skipped={result.skip_summary}",
            file=_sys.stderr,
        )
        if result.insufficient:
            print(
                f"WARNING: insufficient primaries ({len(result.primaries)}/{result.count_requested})",
                file=_sys.stderr,
            )
    elif args.command == "prepare":
        prepare(args.date, args.count, mode=args.mode, items=args.items)
    elif args.command == "assemble":
        assemble(args.handoff)
    elif args.command == "status":
        status()
    elif args.command == "qa":
        run_qa(
            args.source,
            args.output,
            check_only=args.check_only,
            require_live=args.require_live,
            dhash_threshold=args.dhash_threshold,
        )
    else:
        parser.print_help()


if __name__ == "__main__":
    from scripts.run_log import run_logged
    run_logged("pipeline", main)
