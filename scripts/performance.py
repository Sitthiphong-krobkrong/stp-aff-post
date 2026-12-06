"""
performance — โหลดและ lookup ข้อมูล performance จริงจาก Shopee Affiliate report
"""
import json
from pathlib import Path

PERFORMANCE_PATH = Path(__file__).resolve().parent.parent / "data" / "performance.json"


def load_performance() -> dict[str, dict]:
    """โหลด performance data จาก data/performance.json
    คืน dict keyed by item_id (string); คืน {} ถ้าไม่มีหรืออ่านไม่ได้
    """
    if not PERFORMANCE_PATH.exists():
        return {}
    try:
        return json.loads(PERFORMANCE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def get_performance_score(item_id: str, perf_data: dict[str, dict]) -> float:
    """คำนวณ performance score (0-100) จากข้อมูลจริง
    - ไม่มีข้อมูล → 50 (neutral; ไม่ลงโทษสินค้าใหม่)
    - clicks มาก + conversion rate ดี → คะแนนสูง

    Scoring:
        click_score  = min(clicks / 50, 1.0) * 100   # 50 clicks = perfect
        cvr_score    = min(cvr / 0.03, 1.0) * 100    # 3% CVR = perfect
        final        = click_score * 0.4 + cvr_score * 0.6
    """
    data = perf_data.get(str(item_id))
    if not data:
        return 50.0

    clicks = int(data.get("clicks", 0))
    orders = int(data.get("orders", 0))

    click_score = min(clicks / 50.0, 1.0) * 100

    if clicks > 0:
        cvr = orders / clicks
        cvr_score = min(cvr / 0.03, 1.0) * 100
    else:
        cvr_score = 50.0

    return round(click_score * 0.4 + cvr_score * 0.6, 1)
