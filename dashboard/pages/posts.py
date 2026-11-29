"""หน้าโพสต์ — จัดการ status + preview caption/image"""

import streamlit as st

from scripts.db.sqlite_repo import SQLiteProductRepository

STATUS_OPTIONS = ["draft", "ready", "posted", "archived"]


def render(repo: SQLiteProductRepository):
    st.header("โพสต์")

    tabs = st.tabs(["ทั้งหมด", "draft", "ready", "posted", "archived"])
    status_filters = [None, "draft", "ready", "posted", "archived"]

    for tab, status_filter in zip(tabs, status_filters):
        with tab:
            post_list = repo.list_posts(status=status_filter)

            if not post_list:
                st.info("ไม่มีโพสต์" + (f" (สถานะ: {status_filter})" if status_filter else ""))
                continue

            st.caption(f"{len(post_list)} โพสต์")

            for post in post_list:
                _render_post_card(repo, post)


def _render_post_card(repo: SQLiteProductRepository, post):
    """แสดง card ของแต่ละโพสต์"""
    with st.container(border=True):
        hc1, hc2, hc3 = st.columns([3, 1, 1])
        hc1.markdown(f"**Post #{post.id}** | Product ID: {post.product_id}")
        hc2.markdown(f"สถานะ: `{post.status}`")
        hc3.markdown(f"สร้างเมื่อ: {post.created_at[:10]}")

        # Caption preview
        if post.caption:
            with st.expander("Caption", expanded=False):
                st.text(post.caption)

        # Images
        if post.image_paths:
            img_cols = st.columns(min(len(post.image_paths), 4))
            for i, path in enumerate(post.image_paths[:4]):
                with img_cols[i]:
                    try:
                        st.image(path, width=150)
                    except Exception:
                        st.caption(f"รูปไม่พบ: {path}")

        # Affiliate link
        if post.affiliate_link:
            st.markdown(f"[Affiliate Link]({post.affiliate_link})")
        st.caption(f"Sub ID: {post.sub_id or 'ไม่มี (โพสต์เก่า)'}")

        if post.posted_at:
            st.caption(f"โพสต์เมื่อ: {post.posted_at[:19]}")
        if post.fb_post_id:
            st.caption(f"FB Post ID: {post.fb_post_id}")

        # -- Status update --
        uc1, uc2, uc3 = st.columns([2, 2, 1])
        new_status = uc1.selectbox(
            "เปลี่ยนสถานะ",
            STATUS_OPTIONS,
            index=STATUS_OPTIONS.index(post.status) if post.status in STATUS_OPTIONS else 0,
            key=f"status_{post.id}",
        )
        fb_id = uc2.text_input(
            "FB Post ID (ถ้ามี)",
            value=post.fb_post_id,
            key=f"fb_{post.id}",
        )
        with uc3:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("อัพเดท", key=f"update_{post.id}"):
                repo.update_post_status(post.id, new_status, fb_id)
                st.success(f"อัพเดท Post #{post.id} -> {new_status}")
                st.rerun()
