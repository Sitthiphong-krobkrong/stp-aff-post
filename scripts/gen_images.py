"""
gen_images — Codex image generation helper
อ่าน handoff JSON แล้ว gen 4 UGC images ต่อสินค้า

Usage (Codex):
    python scripts/gen_images.py --handoff output/.handoff/handoff-20261202.json

ถ้ารันใน Claude Code (ไม่มี image_gen):
    python scripts/gen_images.py --handoff ... --prompts-only
    → output prompts + reference paths สำหรับ ChatGPT web
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.image import build_gen_prompt

ALBUM_SIZE = 4  # 4 UGC images ต่อ 1 post
# canonical image names (must match qa_assemble.IMAGE_NAMES)
CANONICAL_NAMES = ("01-hero.png", "02-close-up.png", "03-wide-angle.png", "04-context.png")


def load_handoff(path: Path) -> dict:
    """โหลด handoff JSON จาก pipeline"""
    return json.loads(path.read_text(encoding="utf-8"))


def build_all_prompts(handoff: dict, resume: bool = False) -> list[dict]:
    """สร้าง prompt ทุกรูปของทุกสินค้าจาก handoff
    resume=True: ข้ามรูปที่มีไฟล์ canonical อยู่แล้ว (สำหรับ retry เฉพาะงานที่ล้มเหลว)
    """
    from scripts.scrape import Product

    all_prompts = []
    for product in handoff.get("products", []):
        item_id = product["item_id"]
        name = product["name"]
        category = product.get("category", "")
        ref_images = product.get("reference_images", [])
        output_dir = product.get("output_dir", "")

        ref_image = ref_images[0] if ref_images else ""

        p = Product(
            name=name,
            shop_name=product.get("shop_name", ""),
            affiliate_link=product.get("affiliate_link", ""),
            category=category,
            item_id=item_id,
        )

        for idx in range(1, ALBUM_SIZE + 1):
            output_path = f"{output_dir}/generated/{CANONICAL_NAMES[idx - 1]}"
            if resume and Path(output_path).exists():
                continue  # ข้ามรูปที่มีอยู่แล้ว

            prompt = build_gen_prompt(p, image_index=idx)
            all_prompts.append({
                "item_id": item_id,
                "product_name": name,
                "image_index": idx,
                "prompt": prompt,
                "reference_image": ref_image,
                "output_path": output_path,
            })

    return all_prompts


def print_prompts(handoff: dict):
    """แสดง prompt ทั้งหมดสำหรับ manual gen (ChatGPT web)"""
    prompts = build_all_prompts(handoff)
    for i, p in enumerate(prompts, 1):
        print(f"\n{'='*60}")
        print(f"[{i}/{len(prompts)}] {p['product_name']} — image {p['image_index']}")
        print(f"Reference: {p['reference_image']}")
        print(f"Output:    {p['output_path']}")
        print(f"{'='*60}")
        print(p["prompt"])


def save_gen_log(handoff_path: Path, prompts: list[dict], results: list[dict]):
    """บันทึก image generation log"""
    log_dir = handoff_path.parent
    log_path = log_dir / f"gen-log-{datetime.now(ZoneInfo('Asia/Bangkok')).strftime('%H%M')}.json"
    log_data = {
        "generated_at": datetime.now(ZoneInfo("Asia/Bangkok")).isoformat(),
        "handoff": str(handoff_path),
        "prompt_count": len(prompts),
        "results": results,
    }
    log_path.write_text(json.dumps(log_data, ensure_ascii=False, indent=2), encoding="utf-8")
    return log_path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    import argparse

    parser = argparse.ArgumentParser(description="Generate UGC images from handoff")
    parser.add_argument("--handoff", required=True, help="Path to handoff JSON")
    parser.add_argument("--prompts-only", action="store_true",
                        help="Output prompts only (for ChatGPT web / manual gen)")
    parser.add_argument("--json", action="store_true", help="Output prompt list as JSON")
    parser.add_argument("--resume", action="store_true",
                        help="Skip images that already exist (resume partial gen run)")
    args = parser.parse_args()

    handoff_path = Path(args.handoff)
    if not handoff_path.exists():
        print(f"Handoff file not found: {handoff_path}", file=sys.stderr)
        sys.exit(1)

    handoff = load_handoff(handoff_path)
    prompts = build_all_prompts(handoff, resume=args.resume)

    if args.json:
        print(json.dumps(prompts, ensure_ascii=False, indent=2))
    elif args.prompts_only:
        print_prompts(handoff)
        print(f"\nTotal: {len(prompts)} images to generate")
    else:
        # Codex mode — agent จะเรียก image_gen เอง
        # script output handoff data ให้ agent อ่าน
        print(json.dumps({
            "mode": "codex",
            "prompts": prompts,
            "total_images": len(prompts),
            "products": len(handoff.get("products", [])),
        }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
