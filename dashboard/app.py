"""
STP Picks Affiliate Dashboard
streamlit run dashboard/app.py
"""

import streamlit as st

from scripts.db.sqlite_repo import SQLiteProductRepository

from dashboard.pages import (
    image_gen,
    overview,
    performance,
    posts,
    products,
    record_stats,
    select_caption,
)

st.set_page_config(
    page_title="STP Picks Dashboard",
    page_icon="S",
    layout="wide",
)


@st.cache_resource
def get_repo() -> SQLiteProductRepository:
    return SQLiteProductRepository()


def main():
    repo = get_repo()

    st.sidebar.title("STP Picks")
    page = st.sidebar.radio(
        "เมนู",
        ["ภาพรวม", "เลือก & สร้าง Caption", "Gen รูปใหม่", "สินค้า", "โพสต์", "ผลลัพธ์", "บันทึกสถิติ"],
    )

    if page == "ภาพรวม":
        overview.render(repo)
    elif page == "เลือก & สร้าง Caption":
        select_caption.render(repo)
    elif page == "Gen รูปใหม่":
        image_gen.render(repo)
    elif page == "สินค้า":
        products.render(repo)
    elif page == "โพสต์":
        posts.render(repo)
    elif page == "ผลลัพธ์":
        performance.render(repo)
    elif page == "บันทึกสถิติ":
        record_stats.render(repo)


if __name__ == "__main__":
    main()
