"""
สร้าง post package จากข้อมูลที่เตรียมไว้
ใช้เป็น helper สำหรับ Claude Code orchestration
"""

import json
from datetime import date
from pathlib import Path


def create_package(
    product_name: str,
    product_data: dict,
    caption: str,
    affiliate_link: str,
    sub_id: str,
    generated_images: list[Path],
    output_dir: Path | None = None,
) -> Path:
    """สร้าง post package; ต้องใช้ Sub ID เดียวกับที่ใส่ตอนสร้าง affiliate link"""
    if not isinstance(sub_id, str) or not sub_id.strip():
        raise ValueError("ต้องระบุ Sub ID ที่ใช้สร้าง Affiliate link ก่อนทำ package")
    if not isinstance(affiliate_link, str) or not affiliate_link.strip():
        raise ValueError("ต้องระบุ Affiliate link ที่สร้างพร้อม Sub ID")
    if output_dir is None:
        slug = product_name[:40].replace(" ", "-").lower()
        output_dir = Path("output") / "ready-to-post" / f"{date.today().isoformat()}-{slug}"

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "generated").mkdir(exist_ok=True)

    # product.json
    (output_dir / "product.json").write_text(
        json.dumps(product_data, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # caption.txt
    (output_dir / "caption.txt").write_text(caption, encoding="utf-8")

    # post.json — package สำเร็จ
    post = {
        "product_name": product_name,
        "caption": caption,
        "affiliate_link": affiliate_link,
        "sub_id": sub_id.strip(),
        "images": [str(p) for p in generated_images],
        "status": "ready_for_review",
    }
    (output_dir / "post.json").write_text(
        json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    return output_dir


if __name__ == "__main__":
    import sys

    print(f"Usage: import package.create_package() from Claude Code")
    sys.exit(0)
