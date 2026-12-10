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

    # Deterministic offline QA + package assembly (opt-in; ไม่ modify production)
    python scripts/pipeline.py qa --source output/research/image-tests/T01-A-... --check-only
    python scripts/pipeline.py qa --source output/research/image-tests/T01-A-... --output output/research/image-tests/out
    python scripts/pipeline.py qa --source output/research/image-tests/T01-A-... --check-only --require-live
    python scripts/pipeline.py qa --source output/research/image-tests/T01-A-... --output output/research/image-tests/out --dhash-threshold 12
"""

import json
import re
import shutil
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.caption import generate_caption
from scripts.scrape import Product, download_images
from scripts.product_select import commission_gate_pass, first_sale_gate_pass, image_gen_risk_screen, rank_products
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
POST_TIMES = ["12:00", "21:00"]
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
    """ดึง product_type ทั้งหมดจาก published_index.json (lowercase)"""
    return {
        str(e.get("product_type", "")).lower().strip()
        for e in _load_published_index()
        if e.get("product_type")
    }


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
    """รวมชื่อสินค้าจาก published, ready-to-post และ qa-pending เพื่อ dedup ตามประเภท
    ถ้า product.json ไม่มีชื่อ ใช้ folder name แทน"""
    names: list[str] = []
    for base in (READY_DIR, PUBLISHED_DIR, QA_PENDING_DIR):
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
    batches = repo.list_batches()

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


def prepare(target_date: str, count: int = 2, mode: str = "normal"):
    """STEP 1 (Claude Code): pick + caption + download refs + verify links → handoff JSON
    mode: 'normal' (default, commission >= ฿20) หรือ 'first_sale' (hard filters: price 49-199 ฿, commission >= ฿5, rating >= 4.7, sales >= 100)
    count ต้องอยู่ในช่วง [1, len(POST_TIMES)] — ไม่รับค่านอกช่วง
    """
    if not (1 <= count <= len(POST_TIMES)):
        raise ValueError(
            f"--count {count} ไม่ถูกต้อง: ต้องอยู่ระหว่าง 1–{len(POST_TIMES)} (จำนวน POST_TIMES ที่มี)"
        )
    target = date.fromisoformat(target_date)
    print(f"Preparing {count} packages for {target_date} [mode={mode}]")

    # 1. Load pool + dedup
    pool = _load_pool()
    posted_ids = _get_in_use_item_ids()
    print(f"Pool: {len(pool)} products, {len(posted_ids)} already used")

    # filter หมวดอาหารออก (default rule) + item_id dedup
    food_keywords = ["อาหาร", "ขนม", "เครื่องดื่ม", "food", "snack", "drink"]
    filtered = [
        p for p in pool
        if p.item_id and p.item_id not in posted_ids
        and not any(kw in (p.category or "").lower() or kw in p.name.lower() for kw in food_keywords)
    ]

    # commission/eligibility gate — gate ต่างกันตาม mode
    gate_passed = []
    for p in filtered:
        if mode == "first_sale":
            passed, reason = first_sale_gate_pass(p)
            gate_label = "first_sale gate"
        else:
            passed, reason = commission_gate_pass(p)
            gate_label = "commission gate"
        if not passed:
            print(f"  SKIP ({gate_label}): {p.item_id} {p.name[:50]} — {reason}")
        else:
            gate_passed.append(p)
    filtered = gate_passed

    # image_gen risk screen — skip RED (เสียทั้ง package), flag YELLOW
    risk_filtered = []
    for p in filtered:
        level, reason = image_gen_risk_screen(p)
        if level == "red":
            print(f"  SKIP (image_gen_risk_high): {p.item_id} {p.name[:50]} — {reason}")
            continue
        if level == "yellow":
            print(f"  WARN (image_gen_risk_yellow): {p.item_id} {p.name[:50]} — {reason}")
        risk_filtered.append(p)
    filtered = risk_filtered

    # product_type dedup — ตัดสินค้าที่มี product_type ซ้ำกับ published_index.json
    published_types = _get_published_product_types()
    type_filtered = []
    for p in filtered:
        ptype = str(getattr(p, "product_type", "") or "").lower().strip()
        if ptype and ptype in published_types:
            print(f"  SKIP (product_type ซ้ำ '{ptype}'): {p.item_id} {p.name[:50]}")
            continue
        type_filtered.append(p)
    filtered = type_filtered

    # name similarity dedup — ตัดสินค้าที่ชื่อคล้ายกับที่โพสต์/ready แล้ว
    # รวม product_type จาก published_index เข้า posted_names ด้วย (เป็น fallback)
    posted_names = _get_posted_names()
    posted_names += list(published_types)
    name_filtered = []
    for p in filtered:
        if any(_names_similar(p.name, pn) for pn in posted_names):
            print(f"  SKIP (similar to posted): {p.item_id} {p.name[:50]}")
            continue
        name_filtered.append(p)
    filtered = name_filtered
    print(f"After dedup + filter: {len(filtered)} candidates")

    if len(filtered) < count:
        print(f"WARNING: only {len(filtered)} candidates available, need {count} — proceeding with {len(filtered)}")

    # 2. Score + rank
    ranked = rank_products(filtered, posted_ids, top_n=count * 2, mode=mode)
    # diversity filter — ไม่ให้เลือกสินค้าประเภทเดียวกันซ้ำในวันเดียว
    selected: list[Product] = []
    for s in ranked:
        if len(selected) >= count:
            break
        if any(_names_similar(s.product.name, sel.name) for sel in selected):
            print(f"  SKIP (similar in batch): {s.product.item_id} {s.product.name[:50]}")
            continue
        selected.append(s.product)
    print(f"Selected {len(selected)} products:")
    for i, p in enumerate(selected, 1):
        print(f"  {i}. [{p.item_id}] {p.name[:50]} (comm={p.commission_rate}%)")

    # 3. Generate captions + sub IDs
    products_data = []
    for i, product in enumerate(selected):
        slot_time = POST_TIMES[i] if i < len(POST_TIMES) else POST_TIMES[-1]
        caption = generate_caption(product)
        s1, s2, s3, s4 = generate_sub_id_fields(
            product.product_type or product.item_id, product.item_id, post_date=target,
        )

        products_data.append({
            "item_id": product.item_id,
            "name": product.name,
            "shop_name": product.shop_name,
            "affiliate_link": product.affiliate_link,
            "image_urls": product.image_urls,
            "commission_rate": product.commission_rate,
            "sales_count": product.sales_count,
            "category": product.category,
            "price_range": product.price_range,
            "target_post_date": target_date,
            "target_post_time": slot_time,
            "caption": caption,
            "sub_id_1": s1,
            "sub_id_2": s2,
            "sub_id_3": s3,
            "sub_id_4": s4,
            "sub_id": f"{s1}-{s2}-{s3}-{s4}",
            "reference_images": [],  # จะ populate หลัง download
            "output_dir": "",        # จะ populate หลัง download
        })

    # 4. Download reference images (parallel-friendly via threading)
    for pd in products_data:
        product = Product(
            name=pd["name"],
            shop_name=pd["shop_name"],
            affiliate_link=pd["affiliate_link"],
            image_urls=pd["image_urls"],
            category=pd["category"],
            item_id=pd["item_id"],
            price_range=pd["price_range"],
        )
        slug = product.name[:40].replace(" ", "-").lower()
        # DB image URLs are leads, not proof of the current exact-item listing.
        # Keep automated downloads outside candidates until a person checks them.
        candidate_dir = SCRAPES_DIR / f"prepare-{target_date}" / f"{product.item_id}-{slug}"
        candidate_dir.mkdir(parents=True, exist_ok=True)

        # download reference images
        saved = download_images(product, candidate_dir)
        pd["reference_images"] = [str(p) for p in saved]
        pd["output_dir"] = str(candidate_dir)
        (candidate_dir / "product.json").write_text(
            json.dumps(pd, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"  Downloaded {len(saved)} reference images for {product.item_id}")

    # 5. Verify affiliate links (parallel)
    links_to_check = [(pd["affiliate_link"], pd["item_id"]) for pd in products_data]
    verify_results = check_links_parallel(links_to_check)
    for pd, result in zip(products_data, verify_results):
        pd["affiliate_link_destination_check"] = result.to_dict()
        (Path(pd["output_dir"]) / "product.json").write_text(
            json.dumps(pd, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        status = "PASS" if result.matched else "FAIL"
        print(f"  Link verify [{status}] item_id={pd['item_id']}")

    # 6. Write handoff JSON
    HANDOFF_DIR.mkdir(parents=True, exist_ok=True)
    handoff = {
        "created_at": datetime.now(ZoneInfo("Asia/Bangkok")).isoformat(),
        "target_date": target_date,
        "product_count": len(products_data),
        "post_times": POST_TIMES[:len(products_data)],
        "products": products_data,
        "status": "research_pending_manual_verification",
    }
    handoff_path = HANDOFF_DIR / f"handoff-{target_date}.json"
    handoff_path.write_text(json.dumps(handoff, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nHandoff saved: {handoff_path}")
    print("Next: verify exact listing image, offer, social commission, Sub ID and link in the browser before creating candidates or images")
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
        gen_dir = output_dir / "generated"

        # หารูปที่ gen แล้ว — ใช้ canonical names ตาม T09-G
        from scripts.qa_assemble import IMAGE_NAMES as _IMAGE_NAMES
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


def status():
    """แสดง status ปัจจุบัน"""
    today = datetime.now(ZoneInfo("Asia/Bangkok")).date().isoformat()

    # Handoff files
    print("=== Handoff Files ===")
    if HANDOFF_DIR.exists():
        for f in sorted(HANDOFF_DIR.glob("handoff-*.json")):
            data = json.loads(f.read_text(encoding="utf-8"))
            print(f"  {f.name}: {data['product_count']} products, status={data.get('status', '?')}")
    else:
        print("  (none)")

    # Candidates
    print(f"\n=== Candidates ===")
    stale: list[str] = []
    orphans: list[str] = []
    if CANDIDATES_DIR.exists():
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
    else:
        print("  (none)")

    # Packages with remaining QA gates
    print("\n=== QA Pending ===")
    packages = sorted(p for p in QA_PENDING_DIR.iterdir() if p.is_dir()) if QA_PENDING_DIR.exists() else []
    if packages:
        for package in packages:
            post_path = package / "post.json"
            checks = json.loads(post_path.read_text(encoding="utf-8")).get("qa_pending_checks", []) if post_path.exists() else []
            print(f"  {package.name}: {len(checks)} checks pending")
    else:
        print("  (none)")

    # Ready to post
    print(f"\n=== Ready to Post ===")
    if READY_DIR.exists():
        for pkg in sorted(READY_DIR.iterdir()):
            if pkg.is_dir() and not pkg.name.startswith("."):
                has_images = (pkg / "generated").exists() and any((pkg / "generated").iterdir())
                has_caption = (pkg / "caption.txt").exists()
                status_icon = "ready" if (has_images and has_caption) else "incomplete"
                print(f"  {pkg.name}: {status_icon}")
    else:
        print("  (none)")

    # Scheduled
    print(f"\n=== Scheduled (ตั้งเวลาแล้ว รอโพสต์) ===")
    if SCHEDULED_DIR.exists():
        pkgs = sorted(p for p in SCHEDULED_DIR.iterdir() if p.is_dir() and not p.name.startswith("."))
        if pkgs:
            for pkg in pkgs:
                is_past = pkg.name[:10] < today if len(pkg.name) >= 10 else False
                tag = " [PAST — confirm published or move back]" if is_past else ""
                print(f"  {pkg.name}{tag}")
        else:
            print("  (none)")
    else:
        print("  (none)")

    # Published today
    print(f"\n=== Published (recent) ===")
    if PUBLISHED_DIR.exists():
        for pkg in sorted(PUBLISHED_DIR.iterdir())[-6:]:
            if pkg.is_dir():
                print(f"  {pkg.name}")
    else:
        print("  (none)")

    # Pool stats
    posted_ids = _get_in_use_item_ids()
    try:
        pool = _load_pool()
        available = [p for p in pool if p.item_id and p.item_id not in posted_ids]
        print(f"\n=== Pool ===")
        print(f"  Total in DB: {len(pool)}")
        print(f"  Already used: {len(posted_ids)}")
        print(f"  Available: {len(available)}")
    except Exception:
        print(f"\n=== Pool ===")
        print(f"  DB not available")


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

    from scripts.qa_assemble import DHASH_DEFAULT_THRESHOLD, run as qa_run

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

    # 2. product_type exact match กับ published_index (product_type เป็น slug สั้น — exact match เพียงพอ)
    pub_types = _get_published_product_types()
    ptype = product_type.lower().strip()
    if ptype and ptype in pub_types:
        print(f"CONFLICT product_type: '{product_type}' ซ้ำกับ published")
        ok = False

    if ok:
        print(f"OK: {item_id} / {product_type} — ไม่ซ้ำ")
    return ok


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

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
    prep.add_argument("--count", type=int, default=2, help="Number of packages (default: 2, max: len(POST_TIMES))")
    prep.add_argument(
        "--mode", choices=["normal", "first_sale"], default="normal",
        help="Selection mode: normal (commission >= ฿20) or first_sale (price 49-199 ฿, commission >= ฿5)",
    )

    # assemble
    asm = sub.add_parser("assemble", help="Assemble packages after image gen")
    asm.add_argument("--handoff", required=True, help="Path to handoff JSON")

    # status
    sub.add_parser("status", help="Show current pipeline status")

    # check-candidate — ตรวจ item_id + product_type ก่อนสร้าง candidate folder
    chk = sub.add_parser("check-candidate", help="ตรวจ item_id + product_type ว่าซ้ำหรือไม่")
    chk.add_argument("--item-id", required=True, help="Shopee item ID")
    chk.add_argument("--product-type", required=True, help="product_type สั้นๆ เช่น tumbler, parcel_basket")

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

    args = parser.parse_args()

    if args.command == "check-candidate":
        passed = check_candidate(args.item_id, args.product_type)
        raise SystemExit(0 if passed else 1)
    elif args.command == "prepare":
        prepare(args.date, args.count, mode=args.mode)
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
    main()
