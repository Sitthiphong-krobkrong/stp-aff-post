"""Build Shopee Sub IDs for one Facebook post — 4-field advanced format."""

from datetime import date, datetime


def _pascal(product_type: str) -> str:
    """Convert product_type (snake_case or slug) to PascalCase alphanumeric token."""
    token = "".join(
        w.capitalize()
        for w in product_type.replace("-", "_").split("_")
        if w.isascii() and w.isalnum()
    )
    return token[:40]  # Shopee limit per field


def generate_sub_id_fields(
    product_type: str, item_id: str, *, post_date: date
) -> tuple[str, str, str, str]:
    """Return (sub1, sub2, sub3, sub4) for Shopee advanced link form.

    sub1 = STPPicks        (campaign)
    sub2 = VegetableSlicer (product type, human-readable)
    sub3 = 26235515484     (item_id, machine-trackable)
    sub4 = FB20261213      (channel + date)

    Report display: STPPicks-VegetableSlicer-26235515484-FB20261213---
    """
    slug = _pascal(product_type)
    if not slug:
        raise ValueError(f"product_type '{product_type}' produced empty slug")
    if not item_id or not str(item_id).strip():
        raise ValueError("item_id is required")
    channel_date = f"FB{post_date:%Y%m%d}"
    return "STPPicks", slug, str(item_id).strip(), channel_date


def generate_sub_id(
    product_type: str, item_id: str, *, now: datetime | None = None
) -> str:
    """Return report display form (fields joined by '-')."""
    fields = generate_sub_id_fields(
        product_type, item_id, post_date=(now or datetime.now()).date()
    )
    return "-".join(fields)
