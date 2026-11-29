"""หน้าบันทึกสถิติโพสต์จาก Facebook และ Shopee"""

import streamlit as st

from scripts.db.sqlite_repo import SQLiteProductRepository
from scripts.scrape import PostStats


def render(repo: SQLiteProductRepository):
    st.header("บันทึกสถิติ")

    # เฉพาะโพสต์ที่โพสต์แล้ว
    posted = repo.list_posts(status="posted")

    if not posted:
        st.info("ยังไม่มีโพสต์ที่โพสต์แล้ว — ต้องเปลี่ยนสถานะโพสต์เป็น 'posted' ก่อน")
        return

    # -- Select post --
    post_options = {p.id: f"Post #{p.id} — {p.caption[:40]}..." for p in posted}
    selected_id = st.selectbox(
        "เลือกโพสต์",
        list(post_options.keys()),
        format_func=lambda pid: post_options[pid],
    )

    post = repo.get_post(selected_id)
    if post:
        st.markdown(f"**Caption:** {post.caption[:100]}...")
        st.markdown(f"**โพสต์เมื่อ:** {post.posted_at[:19] if post.posted_at else 'N/A'}")
        if post.fb_post_id:
            st.caption(f"FB Post ID: {post.fb_post_id}")

    st.divider()

    # -- Stats form --
    with st.form("record_stats_form"):
        st.subheader("กรอกสถิติ")
        fc1, fc2, fc3 = st.columns(3)
        clicks = fc1.number_input("Clicks", min_value=0, step=1, value=0)
        orders = fc2.number_input("Orders", min_value=0, step=1, value=0)
        commission = fc3.number_input("Commission (baht)", min_value=0.0, step=0.01, value=0.0, format="%.2f")

        fc4, fc5 = st.columns(2)
        reach = fc4.number_input("Reach", min_value=0, step=1, value=0)
        engagement = fc5.number_input("Engagement", min_value=0, step=1, value=0)
        fc6, fc7 = st.columns(2)
        views = fc6.number_input("การรับชม (Views)", min_value=0, step=1, value=None)
        followers_gained = fc7.number_input("ผู้ติดตามที่เพิ่ม", min_value=0, step=1, value=None)
        source_note = st.text_input("แหล่งข้อมูล/หมายเหตุ", placeholder="เช่น ภาพสถิติ Facebook; ตัวเลขอื่นไม่ได้แสดง")

        submitted = st.form_submit_button("บันทึก")

    if submitted:
        stats = PostStats(
            post_id=selected_id,
            clicks=clicks,
            orders=orders,
            commission=commission,
            reach=reach,
            engagement=engagement,
            views=views,
            followers_gained=followers_gained,
            source_note=source_note,
        )
        stat_id = repo.record_stats(stats)
        st.success(f"บันทึกสำเร็จ (stat_id={stat_id})")

    # -- History --
    st.divider()
    st.subheader("ประวัติสถิติ")
    history = repo.get_post_stats(selected_id)
    if history:
        hist_data = [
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
            for s in history
        ]
        st.dataframe(hist_data, use_container_width=True, hide_index=True)
    else:
        st.info("ยังไม่มีสถิติ")
