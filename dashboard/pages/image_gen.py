"""หน้า Gen รูปใหม่ — ดูรูป original, copy prompt, จัดการรูปที่ gen"""

import streamlit as st

from scripts.db.sqlite_repo import SQLiteProductRepository
from scripts.image import (
    build_gen_prompt,
    get_output_dir,
    list_generated_images,
    validate_generated_image,
)


def render(repo: SQLiteProductRepository):
    st.header("Gen รูปใหม่")

    # -- เลือก product --
    batches = repo.list_batches()
    if not batches:
        st.info("ยังไม่มีข้อมูล scrape")
        return

    batch_options = {b["id"]: f"Batch #{b['id']} — {b['name']} ({b['scraped_at'][:10]})" for b in batches}
    selected_batch = st.selectbox("เลือก Batch", list(batch_options.keys()), format_func=lambda bid: batch_options[bid])

    products = repo.get_batch(selected_batch)
    if not products:
        st.info("Batch นี้ไม่มีสินค้า")
        return

    product_options = {i: f"{p.name[:50]} ({p.shop_name})" for i, p in enumerate(products)}
    selected_idx = st.selectbox("เลือกสินค้า", list(product_options.keys()), format_func=lambda i: product_options[i])

    product = products[selected_idx]

    st.divider()

    # -- Product info + original images --
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("ข้อมูลสินค้า")
        st.markdown(f"**ชื่อ:** {product.name}")
        st.markdown(f"**ร้าน:** {product.shop_name}")
        st.markdown(f"**หมวดหมู่:** {product.category}")

        if product.image_urls:
            st.markdown("**รูป original (reference เท่านั้น):**")
            for url in product.image_urls[:4]:
                try:
                    st.image(url, width=200)
                except Exception:
                    st.caption(f"โหลดรูปไม่ได้: {url[:50]}...")
        else:
            st.warning("ไม่มีรูป original — ต้อง scrape ใหม่")

    with col2:
        st.subheader("Prompt สำหรับ ChatGPT")
        prompt = build_gen_prompt(product)
        st.text_area(
            "Copy prompt นี้ไปใช้ใน ChatGPT",
            value=prompt,
            height=250,
            key="gen_prompt",
        )
        st.caption("วิธีใช้: copy prompt → เปิด ChatGPT → upload รูป original + paste prompt → download รูปที่ gen")

    st.divider()

    # -- Generated images --
    st.subheader("รูปที่ Gen แล้ว")

    output_dir = get_output_dir(product)
    gen_images = list_generated_images(product)

    if gen_images:
        img_cols = st.columns(min(len(gen_images), 4))
        for i, img_path in enumerate(gen_images[:4]):
            with img_cols[i]:
                validation = validate_generated_image(img_path)
                st.image(str(img_path), width=200)
                st.caption(img_path.name)
                if not validation["valid"]:
                    for issue in validation["issues"]:
                        st.error(issue)
                elif validation["issues"]:
                    for issue in validation["issues"]:
                        st.warning(issue)
                else:
                    st.success("OK")
    else:
        st.info(f"ยังไม่มีรูปที่ gen — save รูปที่ gen จาก ChatGPT ไปที่:\n`{output_dir / 'generated/'}`")

    # -- Upload generated image --
    st.divider()
    st.subheader("Upload รูปที่ Gen")
    uploaded = st.file_uploader(
        "Upload รูปที่ gen จาก ChatGPT",
        type=["jpg", "jpeg", "png", "webp"],
        accept_multiple_files=True,
        key="upload_gen",
    )

    if uploaded:
        gen_dir = output_dir / "generated"
        gen_dir.mkdir(parents=True, exist_ok=True)
        existing_count = len(gen_images)

        for i, file in enumerate(uploaded):
            ext = file.name.rsplit(".", 1)[-1] if "." in file.name else "png"
            dest = gen_dir / f"gen-{existing_count + i}.{ext}"
            dest.write_bytes(file.read())
            st.success(f"บันทึก: {dest}")

        st.rerun()
