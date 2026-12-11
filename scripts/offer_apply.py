"""
offer_apply — ใช้ผลของ console snippet ตัวเดียว: import สินค้า + ใส่ link A/B ลง pack + บันทึก offer evidence

Usage:
    python3 scripts/offer_apply.py [offer-scrape-<date>.json]   # ไม่ใส่ = ไฟล์ล่าสุดใน ~/Downloads
evidence จะบันทึกเฉพาะ pack ที่ราคาเดียว (ไม่มีหลาย variant) + สต็อกยืนยัน + คอม > 0 + มี selection_mode
ที่เหลือพิมพ์คำสั่ง offer-verify ให้ copy-paste (ต้องเลือก variant เอง)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def latest_download(downloads: Path | None = None) -> Path:
    d = downloads or Path.home() / "Downloads"
    files = sorted(d.glob("offer-scrape-*.json"), key=lambda p: p.stat().st_mtime)
    if not files:
        raise SystemExit(f"ไม่พบ offer-scrape-*.json ใน {d}")
    return files[-1]


def evidence_for(offer: dict | None) -> tuple[dict | None, str]:
    """offer จาก snippet → (kwargs ของ record_offer_check | None, เหตุผลที่ทำอัตโนมัติไม่ได้)"""
    if not offer or not offer.get("found"):
        return None, "ไม่พบใน list API"
    lo, hi = offer.get("price_min"), offer.get("price_max")
    if not lo:
        return None, "ไม่มีราคา"
    # มีข้อมูล model จริงจาก API: เลือก variant ที่ถูกสุดและมีสต็อก (ชื่อ+ราคาต้องตรงกับที่โชว์ในรูป/caption)
    models = [m for m in (offer.get("models") or []) if m.get("name") and m.get("price") and (m.get("stock") or 0) > 0]
    if models and (offer.get("commission_rate") or 0) > 0:
        best = min(models, key=lambda m: m["price"])
        return {"variant": best["name"], "variant_price": float(best["price"]), "in_stock": True,
                "commission_rate": float(offer["commission_rate"])}, ""
    if hi and hi != lo:
        return None, f"หลาย variant ราคา {lo:g}-{hi:g} (API ไม่ส่งรายชื่อ model)"
    if not (offer.get("stock") or 0) > 0:
        return None, "สต็อกไม่ยืนยัน"
    if not (offer.get("commission_rate") or 0) > 0:
        return None, "ไม่มีค่าคอม"
    return {"variant": "default", "variant_price": float(lo), "in_stock": True,
            "commission_rate": float(offer["commission_rate"])}, ""


def apply(data: dict, packs: list[Path], file: Path, verify=None, video_only: set[str] | None = None) -> dict[str, dict]:
    from scripts.browser_link import apply_links
    from scripts.prepare_assets import record_offer_check
    links = apply_links(file, packs, verify=verify, video_only=video_only)
    offers = data.get("offers") or {}
    out: dict[str, dict] = {}
    for pkg in packs:
        pj = json.loads((pkg / "product.json").read_text(encoding="utf-8"))
        res = {"link": links.get(pkg.name, "skipped"), "evidence": "skipped"}
        if f"{pkg.name}#V" in links:
            res["video"] = links[f"{pkg.name}#V"]
        lk = data.get("links") or {}
        if f"{pj.get('item_id')}:V" in lk and str(pj.get("item_id")) not in lk:  # มีแต่ลิงก์ -V: ไม่เกี่ยวกับ offer evidence ของโพสต์รูป
            res["evidence"] = "n/a (video link only)"
            out[pkg.name] = res
            continue
        kw, why = evidence_for(offers.get(str(pj.get("item_id"))))
        mode = pj.get("selection_mode")
        if kw and not mode:
            kw, why = None, "pack ไม่มี selection_mode"
        if kw:
            record_offer_check(pkg, mode=mode, **kw)
            res["evidence"] = "ok"
        else:
            res["evidence"] = f"manual: {why}"
            res["cmd"] = (f"python3 scripts/pipeline.py offer-verify --package {pkg} --mode {mode or 'first_sale'} "
                          f"--price <ราคา> --variant <ชื่อ variant> --in-stock --commission-rate <คอม%>")
        out[pkg.name] = res
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?")
    args = ap.parse_args()
    from scripts import run_scrape
    from scripts.offer_snippet import _pack_files
    file = Path(args.file) if args.file else latest_download()
    data = json.loads(file.read_text(encoding="utf-8"))
    run_scrape.import_json(str(file))
    packs = sorted({f.parent for f in _pack_files(Path("output"))})
    lk = data.get("links") or {}
    sel = [p for p in packs if (iid := str(json.loads((p / "product.json").read_text(encoding="utf-8")).get("item_id")))
           in lk or f"{iid}:V" in lk]
    sched = Path("output") / "scheduled"
    vonly = []
    for f_ in sorted(sched.glob("*/product.json")) if sched.exists() else []:  # pack ที่ตั้งเวลาแล้ว: รับเฉพาะลิงก์ -V
        iid = str(json.loads(f_.read_text(encoding="utf-8")).get("item_id"))
        if f"{iid}:V" in lk and f_.parent not in sel:
            vonly.append(f_.parent)
    res = apply(data, sel + vonly, file, video_only={p.name for p in vonly})
    for name, r in res.items():
        print(f"{name}: link={r['link']} video_link={r.get('video', '-')} evidence={r['evidence']}")
        if r.get("cmd"):
            print(f"  {r['cmd']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
