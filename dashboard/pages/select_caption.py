"""หน้าเลือกสินค้า + gen caption — SELECT & CAPTION flow"""

from dataclasses import replace

import streamlit as st

from scripts.caption import generate_caption_draft
from scripts.db.sqlite_repo import SQLiteProductRepository
from scripts.scrape import Post
from scripts.select import rank_products
from scripts.sub_id import generate_sub_id


def render(repo: SQLiteProductRepository):
    st.header("เลือกสินค้า & สร้าง Caption")

    # -- เลือก batch --
    batches = repo.list_batches()
    if not batches:
        st.info("ยังไม่มีข้อมูล scrape — ต้อง scrape ก่อน")
        return

    batch_options = {b["id"]: f"Batch #{b['id']} — {b['name']} ({b['product_count']} สินค้า, {b['scraped_at'][:10]})" for b in batches}
    selected_batch = st.selectbox(
        "เลือก Batch",
        list(batch_options.keys()),
        format_func=lambda bid: batch_options[bid],
    )

    products = repo.get_batch(selected_batch)
    if not products:
        st.info("Batch นี้ไม่มีสินค้า")
        return

    # -- Ranking --
    st.divider()
    st.subheader("Ranking สินค้า")

    max_display = max(len(products), 1)
    top_n = st.slider("จำนวนสินค้าที่แสดง", 1, min(20, max_display), min(5, max_display)) if max_display > 1 else len(products)
    posted_ids = repo.get_posted_item_ids()
    ranked = rank_products(products, posted_ids, top_n=top_n)

    # แสดงตาราง ranking
    ranking_data = []
    for i, sp in enumerate(ranked, 1):
        p = sp.product
        ranking_data.append({
            "#": i,
            "Score": sp.score,
            "สินค้า": p.name[:40],
            "ร้าน": p.shop_name,
            "Commission": f"{p.commission_rate}%",
            "ยอดขาย": p.sales_count or 0,
            "โพสต์แล้ว": "ใช่" if p.item_id in posted_ids else "ยัง",
        })

    st.dataframe(ranking_data, use_container_width=True, hide_index=True)

    # -- เลือกสินค้าเพื่อ gen caption --
    st.divider()
    st.subheader("สร้าง Caption")

    product_options = {i: f"#{i+1} [{sp.score}] {sp.product.name[:40]}" for i, sp in enumerate(ranked)}
    selected_idx = st.selectbox(
        "เลือกสินค้าที่จะสร้าง caption",
        list(product_options.keys()),
        format_func=lambda i: product_options[i],
    )

    sp = ranked[selected_idx]
    p = sp.product

    # แสดงรายละเอียดสินค้า
    with st.expander("รายละเอียดสินค้า", expanded=False):
        dc1, dc2 = st.columns(2)
        dc1.markdown(f"**ชื่อ:** {p.name}")
        dc1.markdown(f"**ร้าน:** {p.shop_name}")
        dc1.markdown(f"**Commission:** {p.commission_rate}%")
        dc1.markdown(f"**ยอดขาย:** {p.sales_count}")
        dc2.markdown(f"**หมวดหมู่:** {p.category}")
        dc2.markdown(f"**Score breakdown:** {sp.breakdown}")

    # Create a stable ID per product selection before the affiliate link is generated.
    sub_id_key = f"sub_id_{p.item_id or p.name}"
    link_key = f"affiliate_link_{p.item_id or p.name}"
    confirmed_key = f"sub_id_confirmed_{p.item_id or p.name}"
    caption_key = f"caption_{p.item_id or p.name}"
    caption_link_key = f"caption_link_{p.item_id or p.name}"
    used_sub_ids = st.session_state.setdefault("used_sub_ids", [])
    if sub_id_key not in st.session_state or st.session_state[sub_id_key] in used_sub_ids:
        for key in (link_key, confirmed_key, caption_key, caption_link_key):
            st.session_state.pop(key, None)
        st.session_state[sub_id_key] = generate_sub_id(p.item_id)
    sub_id = st.session_state[sub_id_key]
    if st.button("สร้าง Sub ID ใหม่", key=f"new_sub_id_{p.item_id or p.name}"):
        st.session_state.pop(sub_id_key, None)
        for key in (link_key, confirmed_key, caption_key, caption_link_key):
            st.session_state.pop(key, None)
        st.rerun()
    st.markdown("**Sub ID สำหรับโพสต์นี้**")
    st.code(sub_id)
    st.caption(
        "นำ Sub ID นี้ไปใส่ใน Shopee Affiliate > ลิงก์ที่กำหนดเอง > Get Link "
        "แล้วค่อยนำลิงก์ที่ได้มาใส่ด้านล่าง"
    )

    affiliate_link = st.text_input(
        "Affiliate link ที่สร้างด้วย Sub ID นี้",
        value="",
        key=link_key,
    )
    link_confirmed = st.checkbox(
        "ยืนยันว่าใส่ Sub ID ข้างต้นตอนสร้างลิงก์ใน Shopee แล้ว",
        key=confirmed_key,
    )

    # Generate caption using the new affiliate URL, never the scraped legacy link.
    post_product = replace(p, affiliate_link=affiliate_link.strip())
    draft = generate_caption_draft(post_product)
    if st.session_state.get(caption_link_key) != affiliate_link.strip():
        st.session_state[caption_key] = draft["caption"]
        st.session_state[caption_link_key] = affiliate_link.strip()

    st.markdown("**Caption ที่สร้างได้:**")
    caption_text = st.text_area(
        "แก้ไข caption ได้ก่อน save",
        value=draft["caption"],
        height=150,
        key=caption_key,
    )

    cc1, cc2 = st.columns(2)
    cc1.caption(f"ตัวอักษร: {len(caption_text)} | บรรทัด: {len(caption_text.strip().splitlines())}")
    cc2.caption(f"Keyword: {draft['keyword']} | Features: {', '.join(draft['features'])}")

    # -- Save เป็น Post --
    if st.button("บันทึกเป็นโพสต์ (draft)", disabled=not link_confirmed):
        if not affiliate_link.strip():
            st.error("กรุณาใส่ Affiliate link ที่สร้างพร้อม Sub ID")
            return
        product_db_id = repo.get_product_db_id(p.item_id)
        if product_db_id is None:
            st.error("ไม่พบสินค้าใน DB")
            return

        post = Post(
            product_id=product_db_id,
            caption=caption_text,
            affiliate_link=affiliate_link.strip(),
            sub_id=sub_id,
        )
        post_id = repo.create_post(post)
        used_sub_ids.append(sub_id)
        st.success(f"สร้าง Post #{post_id} สำเร็จ (status: draft)")
