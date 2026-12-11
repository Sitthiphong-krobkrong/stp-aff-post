"""hook_report — คลิกต่อประเภท hook (read-only, 0 AI tokens)

join caption ของ pack (output/published, output/scheduled) กับ click report ผ่าน item ID ใน Sub ID
แล้วสรุป click ต่อ hook type พร้อม n; ต้องรันบน Mac เพราะ output/ ไม่อยู่ใน git

Usage:
    python3 scripts/analysis/hook_report.py [--min-n 3]
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.caption_lint import caption_hook, classify_hook  # noqa: E402

ITEM_RE = re.compile(r"(\d{8,})")


def load_self_ranges(path: Path) -> list[tuple[datetime, datetime]]:
    if not path.exists():
        return []
    fmt = "%Y-%m-%d %H:%M"
    return [(datetime.strptime(r["start"], fmt), datetime.strptime(r["end"], fmt))
            for r in json.loads(path.read_text(encoding="utf-8")).get("ranges", [])]


def load_clicks(csv_glob: str, self_ranges) -> dict[str, dict]:
    """item_id -> {clicks, fb}; ข้ามคลิกในช่วง self_clicks"""
    out: dict[str, dict] = defaultdict(lambda: {"clicks": 0, "fb": 0})
    for f in glob.glob(csv_glob):
        for r in list(csv.reader(open(f, encoding="utf-8-sig")))[1:]:
            m = ITEM_RE.search(r[3])
            if not m:
                continue
            t = datetime.strptime(r[1], "%Y-%m-%d %H:%M:%S")
            if any(a <= t <= b for a, b in self_ranges):
                continue
            out[m.group(1)]["clicks"] += 1
            out[m.group(1)]["fb"] += r[4] == "Facebook"
    return out


def load_packs(root: Path) -> list[dict]:
    packs = []
    for d in sorted(list(root.glob("output/published/*/")) + list(root.glob("output/scheduled/*/"))):
        try:
            post = json.loads((d / "post.json").read_text(encoding="utf-8"))
            prod = json.loads((d / "product.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        hook = caption_hook(post.get("caption", ""))
        item = str(prod.get("item_id") or "")
        if hook and item:
            packs.append({"folder": d.name, "item": item, "hook": hook, "type": classify_hook(hook),
                          "variant": prod.get("ab_variant")})
    return packs


def summarize(packs: list[dict], clicks: dict[str, dict]) -> dict[str, dict]:
    agg: dict[str, dict] = defaultdict(lambda: {"posts": 0, "clicks": 0, "fb": 0, "zero": 0})
    for p in packs:
        c = clicks.get(p["item"], {"clicks": 0, "fb": 0})
        a = agg[p["type"]]
        a["posts"] += 1
        a["clicks"] += c["clicks"]
        a["fb"] += c["fb"]
        a["zero"] += c["clicks"] == 0
    return agg


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-n", type=int, default=3, help="n ต่ำกว่านี้ติดป้าย 'n เล็ก'")
    ap.add_argument("--clicks", default=str(ROOT / "click-reports" / "*.csv"))
    args = ap.parse_args(argv)
    packs = load_packs(ROOT)
    if not packs:
        print("ไม่พบ pack ใน output/published|scheduled (ต้องรันบน Mac)")
        return 1
    clicks = load_clicks(args.clicks, load_self_ranges(ROOT / "data" / "self_clicks.json"))
    agg = summarize(packs, clicks)
    print(f"{'hook type':10} {'posts':>5} {'clicks':>6} {'fb':>4} {'avg/post':>8} {'zero':>4}")
    for t, a in sorted(agg.items(), key=lambda kv: -kv[1]["clicks"] / max(kv[1]["posts"], 1)):
        flag = "  (n เล็ก)" if a["posts"] < args.min_n else ""
        print(f"{t:10} {a['posts']:5} {a['clicks']:6} {a['fb']:4} {a['clicks'] / a['posts']:8.2f} {a['zero']:4}{flag}")
    print("\nต่อโพสต์:")
    for p in sorted(packs, key=lambda p: -clicks.get(p["item"], {"clicks": 0})["clicks"]):
        c = clicks.get(p["item"], {"clicks": 0})["clicks"]
        print(f"{c:4} {p['type']:9} {p['hook'][:50]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
