/**
 * Shopee Affiliate Dashboard Scraper — Bookmarklet
 *
 * วิธีใช้:
 * 1. เปิด Chrome → login Shopee affiliate dashboard
 * 2. ไปหน้า https://affiliate.shopee.co.th/offer/product-link
 * 3. เปิด DevTools console (F12 → Console)
 * 4. copy-paste code นี้ทั้งหมด แล้วกด Enter
 * 5. JSON จะถูก download เป็นไฟล์อัตโนมัติ
 */
(function () {
  const products = [];

  // Strategy 1: table rows
  document.querySelectorAll("table tbody tr").forEach((row) => {
    const cells = Array.from(row.querySelectorAll("td"));
    if (cells.length < 3) return;

    const texts = cells.map((c) => c.innerText.trim());
    const img = row.querySelector("img");
    const link = row.querySelector("a[href*='shp.ee'], a[href*='shopee']");

    // หา commission (ตัวเลข%)
    let commission = null;
    for (const t of texts) {
      const m = t.match(/(\d+\.?\d*)%/);
      if (m) {
        commission = parseFloat(m[1]);
        break;
      }
    }

    // หาชื่อ (cell ยาวสุดที่ไม่ใช่ตัวเลข)
    const name = texts
      .filter((t) => t.length > 5 && !/^\d[\d.,%]*$/.test(t))
      .sort((a, b) => b.length - a.length)[0] || texts[0] || "";

    if (!name) return;

    products.push({
      name: name,
      shop_name: "",
      affiliate_link: link ? link.href : "",
      image_urls: img ? [img.src] : [],
      commission_rate: commission,
      sales_count: null,
      category: "",
      item_id: "",
      price_range: "",
    });
  });

  // Strategy 2: card elements (ถ้า table ไม่มี)
  if (products.length === 0) {
    document
      .querySelectorAll(
        "[class*='product-card'], [class*='item-card'], [class*='ProductItem'], [class*='offer-item']"
      )
      .forEach((card) => {
        const text = card.innerText.trim();
        if (!text || text.length < 5) return;

        const img = card.querySelector("img");
        const link = card.querySelector("a[href]");

        let commission = null;
        const m = text.match(/(\d+\.?\d*)%/);
        if (m) commission = parseFloat(m[1]);

        const lines = text.split("\n").filter((l) => l.trim().length > 0);
        const name =
          lines.find((l) => l.trim().length > 5) ||
          (lines[0] ? lines[0].trim() : "");

        products.push({
          name: name,
          shop_name: "",
          affiliate_link: link ? link.href : "",
          image_urls: img ? [img.src] : [],
          commission_rate: commission,
          sales_count: null,
          category: "",
          item_id: "",
          price_range: "",
        });
      });
  }

  // Strategy 3: ทุก link ที่มี shopee
  if (products.length === 0) {
    document
      .querySelectorAll("a[href*='shopee'], a[href*='shp.ee']")
      .forEach((link) => {
        const text = link.innerText.trim();
        if (!text || text.length < 5) return;
        // skip help/footer links
        if (
          text.includes("ช่วยเหลือ") ||
          text.includes("นโยบาย") ||
          text.includes("Help")
        )
          return;

        const parent = link.parentElement;
        const img = parent ? parent.querySelector("img") : null;

        products.push({
          name: text.substring(0, 100),
          shop_name: "",
          affiliate_link: link.href,
          image_urls: img ? [img.src] : [],
          commission_rate: null,
          sales_count: null,
          category: "",
          item_id: "",
          price_range: "",
        });
      });
  }

  // Download เป็น JSON file
  const data = {
    scraped_at: new Date().toISOString(),
    source_url: window.location.href,
    product_count: products.length,
    products: products,
  };

  const blob = new Blob([JSON.stringify(data, null, 2)], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `shopee-scrape-${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(url);

  console.log(
    `[STP Scraper] ดึงได้ ${products.length} สินค้า — download JSON แล้ว`
  );
  alert(`ดึงได้ ${products.length} สินค้า\nJSON ถูก download แล้ว`);
})();
