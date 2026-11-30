"""Generate per-post Sub IDs for Shopee affiliate tracking."""

from datetime import datetime
from uuid import uuid4


def generate_sub_id(item_id: str = "", *, now: datetime | None = None) -> str:
    """Return a readable, practically unique ID to enter when generating a link."""
    stamp = (now or datetime.now()).strftime("%y%m%d")
    product_token = "".join(ch for ch in str(item_id) if ch.isalnum())[-6:]
    suffix = uuid4().hex[:8]
    parts = ["fb", stamp]
    if product_token:
        parts.append(product_token)
    parts.append(suffix)
    # Shopee's advanced Sub_id fields accept letters and digits only.
    # Keep the date, item suffix, and random component while removing separators.
    return "".join(parts).upper()
