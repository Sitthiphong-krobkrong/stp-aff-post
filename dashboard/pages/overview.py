"""หน้าภาพรวม — metric cards + latest batch + top posts"""

import streamlit as st

from scripts.db.sqlite_repo import SQLiteProductRepository


def render(repo: SQLiteProductRepository):
    st.header("ภาพรวม")

    batches = repo.list_batches()
    all_posts = repo.list_posts()
    posted = repo.list_posts(status="posted")

    total_products = sum(b["product_count"] for b in batches)

    # -- Metric cards --
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Batches", len(batches))
    c2.metric("สินค้าทั้งหมด", total_products)
    c3.metric("โพสต์ทั้งหมด", len(all_posts))
    c4.metric("โพสต์แล้ว", len(posted))

    st.divider()

    # -- Latest batch --
    result = repo.latest_batch()
    if result:
        batch_id, products = result
        batch_info = next((b for b in batches if b["id"] == batch_id), None)
        st.subheader("Batch ล่าสุด")
        if batch_info:
            bc1, bc2, bc3 = st.columns(3)
            bc1.metric("Batch ID", batch_info["id"])
            bc2.metric("จำนวนสินค้า", batch_info["product_count"])
            bc3.metric("วันที่ scrape", batch_info["scraped_at"][:10])
    else:
        st.info("ยังไม่มีข้อมูล scrape")

    st.divider()

    # -- Top posts --
    st.subheader("Top 5 โพสต์ (by commission)")
    top = repo.top_posts(order_by="commission", limit=5)
    if top:
        st.dataframe(
            top,
            column_config={
                "post_id": "ID",
                "product_name": "สินค้า",
                "status": "สถานะ",
                "posted_at": "โพสต์เมื่อ",
                "clicks": "Clicks",
                "orders": "Orders",
                "commission": st.column_config.NumberColumn("Commission", format="%.2f"),
                "reach": "Reach",
                "engagement": "Engagement",
            },
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("ยังไม่มีข้อมูลโพสต์")
