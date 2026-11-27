"""หน้าสินค้า — browse + filter + search"""

from dataclasses import asdict

import streamlit as st

from scripts.db.sqlite_repo import SQLiteProductRepository


def render(repo: SQLiteProductRepository):
    st.header("สินค้า")

    # -- Filters --
    with st.expander("ตัวกรอง", expanded=True):
        fc1, fc2, fc3, fc4 = st.columns(4)
        min_comm = fc1.number_input("Commission ขั้นต่ำ (%)", min_value=0.0, step=0.5, value=0.0)
        min_sales = fc2.number_input("ยอดขายขั้นต่ำ", min_value=0, step=10, value=0)
        category = fc3.text_input("หมวดหมู่")
        keyword = fc4.text_input("ค้นหาชื่อ/ร้าน")

    limit = st.slider("จำนวนผลลัพธ์", 10, 200, 50)

    products = repo.search_products(
        min_commission=min_comm if min_comm > 0 else None,
        min_sales=min_sales if min_sales > 0 else None,
        category=category or None,
        keyword=keyword or None,
        limit=limit,
    )

    if not products:
        st.info("ไม่พบสินค้า — ลองปรับตัวกรอง หรือยังไม่มีข้อมูล scrape")
        return

    st.caption(f"แสดง {len(products)} รายการ")

    # -- Product table --
    table_data = []
    for p in products:
        table_data.append({
            "ชื่อสินค้า": p.name,
            "ร้าน": p.shop_name,
            "Commission (%)": p.commission_rate or 0,
            "ยอดขาย": p.sales_count or 0,
            "หมวดหมู่": p.category,
            "ราคา": p.price_range,
            "Scrape": p.scraped_at[:10],
        })

    st.dataframe(
        table_data,
        use_container_width=True,
        hide_index=True,
    )

    # -- Product detail --
    st.divider()
    st.subheader("รายละเอียดสินค้า")

    product_names = [f"{p.item_id or i} — {p.name[:40]}" for i, p in enumerate(products)]
    selected_idx = st.selectbox("เลือกสินค้า", range(len(products)), format_func=lambda i: product_names[i])

    if selected_idx is not None:
        p = products[selected_idx]

        dc1, dc2 = st.columns(2)
        with dc1:
            st.markdown(f"**ชื่อ:** {p.name}")
            st.markdown(f"**ร้าน:** {p.shop_name}")
            st.markdown(f"**หมวดหมู่:** {p.category}")
            st.markdown(f"**Commission:** {p.commission_rate}%")
            st.markdown(f"**ยอดขาย:** {p.sales_count}")
            st.markdown(f"**ราคา:** {p.price_range}")
            st.markdown(f"**Item ID:** {p.item_id}")
            if p.affiliate_link:
                st.markdown(f"[Affiliate Link]({p.affiliate_link})")

        with dc2:
            if p.image_urls:
                st.markdown("**รูปสินค้า:**")
                for url in p.image_urls[:4]:
                    try:
                        st.image(url, width=150)
                    except Exception:
                        st.caption(f"โหลดรูปไม่ได้: {url[:60]}...")

        # -- Product history --
        if p.item_id:
            history = repo.get_product_history(p.item_id)
            if len(history) > 1:
                st.markdown("**History (ข้าม batch):**")
                hist_data = [
                    {
                        "Commission (%)": h.commission_rate or 0,
                        "ยอดขาย": h.sales_count or 0,
                        "Scrape": h.scraped_at[:19],
                    }
                    for h in history
                ]
                st.dataframe(hist_data, use_container_width=True, hide_index=True)
