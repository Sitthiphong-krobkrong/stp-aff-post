"""หน้าผลลัพธ์ — top posts + drill-down charts"""

import pandas as pd
import streamlit as st

from scripts.db.sqlite_repo import SQLiteProductRepository


def render(repo: SQLiteProductRepository):
    st.header("ผลลัพธ์")

    # -- Top posts --
    sc1, sc2 = st.columns(2)
    order_by = sc1.selectbox(
        "เรียงตาม",
        ["clicks", "orders", "commission", "reach", "engagement", "views", "followers_gained"],
    )
    limit = sc2.slider("จำนวน", 5, 50, 10)

    top = repo.top_posts(order_by=order_by, limit=limit)

    if not top:
        st.info("ยังไม่มีข้อมูลโพสต์/สถิติ")
        return

    st.subheader(f"Top {len(top)} โพสต์ (by {order_by})")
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
            "views": "Views",
            "followers_gained": "ผู้ติดตามที่เพิ่ม",
        },
        use_container_width=True,
        hide_index=True,
    )

    st.divider()

    # -- Drill-down --
    st.subheader("สถิติรายโพสต์")
    post_ids = [row["post_id"] for row in top]
    post_labels = {row["post_id"]: f"Post #{row['post_id']} — {row['product_name'][:30]}" for row in top}

    selected_id = st.selectbox(
        "เลือกโพสต์",
        post_ids,
        format_func=lambda pid: post_labels.get(pid, str(pid)),
    )

    if selected_id is None:
        return

    stats = repo.get_post_stats(selected_id)
    if not stats:
        st.info("ยังไม่มีสถิติสำหรับโพสต์นี้")
        return

    # สร้าง DataFrame สำหรับ chart
    df = pd.DataFrame([
        {
            "วันที่": s.recorded_at[:19],
            "Clicks": s.clicks,
            "Orders": s.orders,
            "Commission": s.commission,
            "Reach": s.reach,
            "Engagement": s.engagement,
            "Views": s.views,
            "ผู้ติดตามที่เพิ่ม": s.followers_gained,
            "หมายเหตุ": s.source_note,
        }
        for s in reversed(stats)  # oldest first สำหรับ chart
    ])
    df = df.set_index("วันที่")

    # -- Charts --
    cc1, cc2 = st.columns(2)
    with cc1:
        st.markdown("**Clicks & Orders**")
        st.line_chart(df[["Clicks", "Orders"]])

    with cc2:
        st.markdown("**Commission**")
        st.bar_chart(df[["Commission"]])

    st.markdown("**Reach & Engagement**")
    st.line_chart(df[["Reach", "Engagement"]])

    st.markdown("**Views & Followers gained**")
    st.line_chart(df[["Views", "ผู้ติดตามที่เพิ่ม"]])

    # -- Raw data --
    with st.expander("ข้อมูลดิบ"):
        st.dataframe(df.reset_index(), use_container_width=True, hide_index=True)
