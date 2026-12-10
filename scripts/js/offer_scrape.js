/**
 * STP Picks — Offer scrape (paste ใน DevTools Console บน https://affiliate.shopee.co.th ที่ login แล้ว)
 *
 * เรียก offer list API ของหน้าเว็บเอง (session จริงของ STP, ไม่มี cookie ในไฟล์) ทีละ keyword แบบช้าๆ
 * → ดาวน์โหลด offer-scrape-<date>.json → python3 scripts/run_scrape.py --import <file>
 * เก็บ rating ถ้า API ส่งมา; ถ้าโครงสร้าง response ไม่ตรงที่คาด จะเก็บ sample ไว้ใน debug ให้แก้ต่อ
 */
(async () => {
  // v2: เลี่ยงประเภทที่โพสต์ไปแล้ว (สายชาร์จ กล่อง โคมไฟ ที่วางมือถือ ฯลฯ ติด dedup หมด)
  const KEYWORDS = [
    "ไขควง", "ชุดเครื่องมือช่าง", "หูฟังบลูทูธ", "ลำโพงบลูทูธ", "นาฬิกาปลุก",
    "ถุงสุญญากาศ", "พรมเช็ดเท้า", "ที่แขวนผนัง", "กรรไกร", "อุปกรณ์รถยนต์",
  ];
  const FOOD = /อาหาร|ขนม|น้ำพริก|ซอส|เครื่องปรุง|เครื่องดื่ม|กาแฟ|ชา |วิตามิน|อาหารเสริม/;
  const PAGE_LIMIT = 50;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  // หา key แบบ recursive (กันโครงสร้าง response ต่างจากที่คาด)
  const find = (obj, names, depth = 0) => {
    if (!obj || typeof obj !== "object" || depth > 4) return undefined;
    for (const n of names) if (obj[n] !== undefined && obj[n] !== null) return obj[n];
    for (const v of Object.values(obj)) {
      const r = find(v, names, depth + 1);
      if (r !== undefined) return r;
    }
    return undefined;
  };
  const money = (v) => {
    if (v === undefined || v === null || v === "") return null;
    const n = Number(v);
    if (!isFinite(n)) return null;
    return n >= 100000 ? n / 100000 : n; // Shopee API ส่งราคา x100000
  };
  const pct = (v) => {
    if (v === undefined || v === null) return null;
    const m = String(v).match(/([\d.]+)/);
    if (!m) return null;
    const n = parseFloat(m[1]);
    return n > 0 && n < 1 ? n * 100 : n;
  };

  const products = {};
  const debug = { requests: [], sample: null };
  for (const kw of KEYWORDS) {
    const url = `/api/v3/offer/product/list?list_type=0&sort_type=1&page_offset=0&page_limit=${PAGE_LIMIT}` +
      `&client_type=1&keyword=${encodeURIComponent(kw)}`;
    let status = 0, count = 0, err = null;
    try {
      const r = await fetch(url, { credentials: "include" });
      status = r.status;
      const raw = await r.text();
      let j = null;
      try { j = JSON.parse(raw); } catch (e) { err = "not_json: " + raw.slice(0, 200); }
      const list = (j && (find(j, ["list", "items", "nodes"]) || [])) || [];
      if (!Array.isArray(list) || !list.length) err = err || ("empty: " + raw.slice(0, 300));
      for (const it of Array.isArray(list) ? list : []) {
        if (!debug.sample) debug.sample = JSON.stringify(it).slice(0, 4000);
        const itemId = String(find(it, ["itemid", "item_id", "itemId"]) || "");
        const name = find(it, ["name", "item_name", "title"]) || "";
        if (!itemId || !name || FOOD.test(name) || products[itemId]) continue;
        const shopId = String(find(it, ["shopid", "shop_id", "shopId"]) || "");
        const pmin = money(find(it, ["price_min", "priceMin", "price"]));
        const pmax = money(find(it, ["price_max", "priceMax"])) || pmin;
        const ratingObj = find(it, ["item_rating", "itemRating"]);
        const rating = Number(find(ratingObj || it, ["rating_star", "ratingStar", "rating"])) || null;
        const rc = find(ratingObj || {}, ["rating_count"]);
        const img = find(it, ["image", "imageUrl", "image_url"]);
        products[itemId] = {
          item_id: itemId,
          shop_id: shopId,
          name,
          shop_name: find(it, ["shop_name", "shopName"]) || "",
          affiliate_link: shopId ? `https://shopee.co.th/product/${shopId}/${itemId}` : "",
          image_urls: img ? [String(img).startsWith("http") ? img : `https://down-th.img.susercontent.com/file/${img}`] : [],
          // v2: seller rate มักเป็น "0%" → ใช้ค่าสูงสุดของ default/seller/max (ไม่บวกกัน เพื่อไม่ประเมินเกิน)
          commission_rate: Math.max(0, ...["default_commission_rate", "seller_commission_rate", "max_commission_rate",
            "commission_rate", "commissionRate"].map((k) => pct(find(it, [k])) || 0)) || null,
          sales_count: Number(find(it, ["historical_sold", "sold", "sales", "historicalSold"])) || null,
          category: kw,
          price_range: pmin ? (pmax && pmax !== pmin ? `฿${Math.round(pmin)}-${Math.round(pmax)}` : `฿${Math.round(pmin)}`) : "",
          rating: rating && rating <= 5 ? Math.round(rating * 100) / 100 : null,
          review_count: Array.isArray(rc) ? Number(rc[0]) || null : Number(rc) || null,
        };
        count++;
      }
    } catch (e) { err = String(e); }
    debug.requests.push({ kw, status, count, err });
    console.log("STP scrape:", kw, status, count, err || "");
    await sleep(1500);
  }
  const out = { scraped_at: new Date().toISOString(), products: Object.values(products), debug };
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 2)], { type: "application/json" }));
  a.download = `offer-scrape-${new Date().toISOString().slice(0, 10)}.json`;
  document.body.appendChild(a); a.click(); a.remove();
  console.log("STP scrape done:", out.products.length, "products; with rating:",
    out.products.filter((p) => p.rating).length);
})();
