"""Build readable Shopee Sub IDs for one Facebook post."""

from datetime import date, datetime


def generate_sub_id_fields(product_label: str, *, post_date: date) -> tuple[str, str]:
    """Return the two alphanumeric fields entered in Shopee's advanced link form."""
    product_token = "".join(ch for ch in product_label if ch.isascii() and ch.isalnum())
    if not product_token:
        raise ValueError("product_label must contain ASCII letters or digits")
    campaign = f"{product_token}FB{post_date:%Y%m%d}"
    if len(campaign) > 50:
        raise ValueError("Sub_id 2 exceeds Shopee's 50-character limit")
    return "STPPicks", campaign


def generate_sub_id(product_label: str, *, now: datetime | None = None) -> str:
    """Return the report display form; enter each part in a separate Shopee field."""
    fields = generate_sub_id_fields(product_label, post_date=(now or datetime.now()).date())
    return "-".join(fields)
