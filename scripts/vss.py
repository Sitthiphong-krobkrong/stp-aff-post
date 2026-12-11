"""
vss — Video Suitability Score ตาม videos/PRODUCT_SELECTION.md (0 AI tokens)

VSS = Visual*0.25 + Reference*0.25 + Consistency*0.20 + Lifestyle*0.15 + Independence*0.15
Tier: S 90-100, A 80-89, B 60-79, C 0-59

ถ้า product.json มี "vss": {visual, reference, consistency, lifestyle, independence} (AI/STP ให้คะแนนเอง)
จะใช้สูตรเต็ม; ถ้าไม่มี ใช้ category baseline จาก keyword (heuristic เท่านั้น ไม่ใช่ผลจริง)

pick_daily(): เลือก 1 ตัว/วันที่ VSS สูงสุด → เขียน video-candidate.md + อัปเดต product.json
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, asdict
from zoneinfo import ZoneInfo
from datetime import datetime
from pathlib import Path

WEIGHTS = {"visual": 0.25, "reference": 0.25, "consistency": 0.20, "lifestyle": 0.15, "independence": 0.15}

# (category, baseline, keywords) — เรียงจาก demonstration-dependent ก่อน เพื่อให้ match ก่อน category กว้าง
CATEGORIES: tuple[tuple[str, int, tuple[str, ...]], ...] = (
    ("Demonstration-dependent", 45, (
        "vacuum", "blender", "clean", "deodor", "unclog", "drain", "spray", "adhesive", "glue", "tape",
        "exercise", "fitness", "kettlebell", "dumbbell", "weight loss", "slim", "mite",
    )),
    ("Everyday Carry", 98, ("flashlight", "wallet", "keychain", "edc", "pocket knife")),
    ("Gadget & Desk Setup", 96, (
        "mouse", "keyboard", "cable", "phone stand", "phone mount", "powerbank", "power bank", "charger",
        "gps", "tracker", "headphone", "earphone", "speaker", "hub",
    )),
    ("Home Decor", 95, ("lamp", "clock", "tray", "organizer", "mirror", "rack", "table", "shelf", "pillow")),
    ("Everyday Essentials", 94, ("bottle", "tumbler", "mug", "cup", "storage", "box", "tissue", "pot")),
    ("Hand Tools", 92, ("screwdriver", "wrench", "plier", "hammer", "tool")),
    ("Camping & Travel", 87, ("camping", "tent", "travel", "luggage")),
    ("Cosmetics & Perfume", 85, ("perfume", "cosmetic", "lipstick", "serum", "cream")),
    ("Fashion", 82, ("shirt", "dress", "shoe", "bag", "hat", "fashion")),
    ("Watches & Jewelry", 80, ("watch", "ring", "necklace", "bracelet", "jewelry")),
)
UNKNOWN_BASELINE = 70


@dataclass
class VssResult:
    score: int
    tier: str
    category: str
    method: str  # "criteria" | "baseline"

    def to_dict(self) -> dict:
        return asdict(self)


def tier_of(score: float) -> str:
    if score >= 90:
        return "S"
    if score >= 80:
        return "A"
    if score >= 60:
        return "B"
    return "C"


def categorize(text: str) -> tuple[str, int]:
    t = re.sub(r"[_\-]+", " ", (text or "").lower())
    for name, base, keywords in CATEGORIES:
        if any(k in t for k in keywords):
            return name, base
    return "Unknown", UNKNOWN_BASELINE


def score_product(product: dict) -> VssResult:
    criteria = product.get("vss")
    category, base = categorize(f"{product.get('product_type', '')} {product.get('product_name', '')}")
    if isinstance(criteria, dict) and all(k in criteria for k in WEIGHTS):
        total = sum(float(criteria[k]) * w for k, w in WEIGHTS.items())
        return VssResult(round(total), tier_of(total), category, "criteria")
    return VssResult(base, tier_of(base), category, "baseline")


def _packages_for(date_str: str, dirs: list[Path]) -> list[Path]:
    out = []
    for d in dirs:
        if d.exists():
            out += sorted(p for p in d.glob(f"{date_str}_*") if (p / "product.json").exists())
    return out


def _candidate_md(pkg: Path, product: dict, res: VssResult, ranked: list[tuple[Path, VssResult]]) -> str:
    lines = [
        f"# Video candidate — {pkg.name}",
        "",
        f"- product: {product.get('product_name', '')}",
        f"- VSS: {res.score} (Tier {res.tier}, {res.category}, method={res.method})",
        f"- picked_at: {datetime.now(ZoneInfo("Asia/Bangkok")).replace(tzinfo=None).isoformat(timespec='minutes')}",
        "- slot: Facebook Reels 22:00 (manual Google Flow, 9:16, 10-15s) — ดู rules/video.md",
        "",
        "## Ranking",
    ]
    lines += [f"- {p.name}: {r.score} ({r.tier}, {r.method})" for p, r in ranked]
    if res.method == "baseline":
        lines += ["", "หมายเหตุ: คะแนนจาก category baseline (heuristic) — ใส่ \"vss\" ใน product.json เพื่อให้คะแนนละเอียด"]
    return "\n".join(lines) + "\n"


def pick_daily(date_str: str, dirs: list[Path], dry_run: bool = False) -> dict:
    """เลือก 1 package ต่อวันที่ VSS สูงสุด; คืน report (all_below_b = ต้องแจ้ง STP)"""
    pkgs = _packages_for(date_str, dirs)
    if not pkgs:
        return {"date": date_str, "picked": None, "ranking": [], "all_below_b": False, "reason": "no_package"}
    ranked: list[tuple[Path, VssResult, dict]] = []
    for p in pkgs:
        product = json.loads((p / "product.json").read_text(encoding="utf-8"))
        ranked.append((p, score_product(product), product))
    ranked.sort(key=lambda x: x[1].score, reverse=True)
    best_pkg, best_res, best_product = ranked[0]
    all_below_b = best_res.score < 60
    if not dry_run:
        for p, r, product in ranked:
            product["video_suitability_tier"] = r.tier
            product["vss_score"] = r.score
            product["video_recommended"] = p == best_pkg and not all_below_b
            (p / "product.json").write_text(json.dumps(product, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if p != best_pkg:
                (p / "video-candidate.md").unlink(missing_ok=True)
        if not all_below_b:
            (best_pkg / "video-candidate.md").write_text(
                _candidate_md(best_pkg, best_product, best_res, [(p, r) for p, r, _ in ranked]), encoding="utf-8")
    return {
        "date": date_str,
        "picked": None if all_below_b else best_pkg.name,
        "ranking": [{"package": p.name, **r.to_dict()} for p, r, _ in ranked],
        "all_below_b": all_below_b,
    }


def video_candidate_for(date_str: str, dirs: list[Path]) -> str | None:
    for p in _packages_for(date_str, dirs):
        if (p / "video-candidate.md").exists():
            return p.name
    return None
