/**
 * STP Picks — Offer scrape v3 (paste ใน DevTools Console บน https://affiliate.shopee.co.th ที่ login แล้ว)
 *
 * paste ครั้งเดียวได้ 3 อย่าง (session จริงของ STP, ไม่มี cookie ในไฟล์, ยิงทีละ request แบบช้าๆ):
 *   1. scrape สินค้าตาม keyword
 *   2. backfill rating ของสินค้าเก่าใน DB (ค้นด้วยชื่อแล้ว match item_id)
 *   3. สร้าง Sub ID link ให้ตัวที่ผ่าน gate เบื้องต้นใน browser (top N) → ไม่ต้อง paste snippet link อีกรอบ
 * ใช้ผ่าน generator: python3 scripts/offer_snippet.py | pbcopy (ใส่ CFG ให้)
 * → offer-scrape-<date>.json → python3 scripts/run_scrape.py --import <file>
 */
(async () => {
  // CFG ถูกแทนที่โดย scripts/offer_snippet.py (ค่า default = scrape อย่างเดียว)
  const CFG = /*CFG*/{"keywords": [["ที่จัดระเบียบ", "Organizer"]], "exclude_ids": [], "backfill": [], "force": [], "link": null}/*CFG*/;
  const KEYWORDS = CFG.keywords;
  const FOOD = /อาหาร|ขนม|น้ำพริก|ซอส|เครื่องปรุง|เครื่องดื่ม|กาแฟ|ชา |วิตามิน|อาหารเสริม/;
  const PAGE_LIMIT = 50;
  // ชื่อสินค้าที่ต้องตัดออก (ประเภทที่เพิ่งโพสต์/veto); คำอังกฤษเทียบทั้งคำ
  const BANNED = (CFG.exclude_names || []).map((k) => /^[a-z0-9 ]+$/.test(k)
    ? new RegExp(`(^|[^a-z0-9])${k}($|[^a-z0-9])`) : k);
  const banned = (name) => { const n = name.toLowerCase(); return BANNED.some((k) => (typeof k === "string" ? n.includes(k) : k.test(n))); };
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
  const debug = { requests: [], sample: null, backfill: { asked: CFG.backfill.length, found: 0 }, links: [] };
  const parse = (it, category) => {
        const itemId = String(find(it, ["itemid", "item_id", "itemId"]) || "");
        const name = find(it, ["name", "item_name", "title"]) || "";
        if (!itemId || !name) return null;
        const shopId = String(find(it, ["shopid", "shop_id", "shopId"]) || "");
        const pmin = money(find(it, ["price_min", "priceMin", "price"]));
        const pmax = money(find(it, ["price_max", "priceMax"])) || pmin;
        const ratingObj = find(it, ["item_rating", "itemRating"]);
        const rating = Number(find(ratingObj || it, ["rating_star", "ratingStar", "rating"])) || null;
        const rc = find(ratingObj || {}, ["rating_count"]);
        const img = find(it, ["image", "imageUrl", "image_url"]);
        return {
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
          category,
          stock: Number(find(it, ["stock", "normal_stock", "current_stock"])) || null,
          price_range: pmin ? (pmax && pmax !== pmin ? `฿${Math.round(pmin)}-${Math.round(pmax)}` : `฿${Math.round(pmin)}`) : "",
          rating: rating && rating <= 5 ? Math.round(rating * 100) / 100 : null,
          review_count: Array.isArray(rc) ? Number(rc[0]) || null : Number(rc) || null,
          // ใช้พิสูจน์ stock ได้เฉพาะเมื่อ API ส่งค่ามาจริง (ไม่มี = null ห้ามเดา)
          stock: (() => { const v = find(it, ["stock", "normal_stock", "current_stock"]); return v === undefined ? null : Number(v); })(),
          item_status: find(it, ["item_status", "status"]) ?? null,
          // variant ต่อ model (ชื่อ/ราคา/สต็อก) เมื่อ API ส่งมาจริง; ไม่มี = [] ห้ามเดา
          models: (() => {
            const ms = find(it, ["models"]);
            if (!Array.isArray(ms)) return [];
            return ms.map((m) => ({ name: String(m.name || ""), price: money(m.price) , stock: Number(m.stock) || 0 }))
              .filter((m) => m.name && m.price);
          })(),
        };
  };
  // เรียก offer list API (endpoint เดียวกับที่หน้าเว็บใช้) → array ของ item ดิบ
  const offerList = async (keyword, limit, offset = 0, sortType = 1) => {
    const url = `/api/v3/offer/product/list?list_type=0&sort_type=${sortType}&page_offset=${offset}&page_limit=${limit}` +
      `&client_type=1&keyword=${encodeURIComponent(keyword)}`;
    const r = await fetch(url, { credentials: "include" });
    const raw = await r.text();
    let j = null;
    try { j = JSON.parse(raw); } catch (e) { return { status: r.status, list: [], err: "not_json: " + raw.slice(0, 200) }; }
    const list = find(j, ["list", "items", "nodes"]);
    if (!Array.isArray(list) || !list.length) return { status: r.status, list: [], err: "empty: " + raw.slice(0, 300) };
    return { status: r.status, list, err: null };
  };

  // 1) scrape ตาม keyword
  const slugOf = {};
  for (const [kw, slug] of KEYWORDS) {
    let status = 0, count = 0, err = null;
    try {
      for (const st of (CFG.sort_types || [1])) {
        // pages: เดินหน้าถัดไป (offset += PAGE_LIMIT) จนหมด/ครบจำนวน; หยุดทันทีถ้า error หรือหน้านั้นไม่มีของใหม่
        for (let pg = 0; pg < (CFG.pages || 1); pg++) {
          const res = await offerList(kw, PAGE_LIMIT, pg * PAGE_LIMIT, st);
          status = res.status; err = res.err;
          let fresh = 0;
          for (const it of res.list) {
            if (!debug.sample) debug.sample = JSON.stringify(it).slice(0, 4000);
            const p = parse(it, kw);
            if (!p || FOOD.test(p.name) || banned(p.name) || products[p.item_id]) continue;
            products[p.item_id] = p; slugOf[p.item_id] = slug; count++; fresh++;
          }
          if (res.err || res.list.length < PAGE_LIMIT || !fresh) break;
          await sleep(1500);
        }
        await sleep(800);
      }
    } catch (e) { err = String(e); }
    debug.requests.push({ kw, status, count, err });
    console.log("STP scrape:", kw, status, count, err || "");
    await sleep(1500);
  }

  // 2) backfill rating ของสินค้าเก่า: ค้นด้วยชื่อสั้นๆ แล้วเอาเฉพาะตัวที่ item_id ตรง
  for (const [itemId, query] of CFG.backfill) {
    if (products[itemId]) continue;
    try {
      // ลองหลายคำค้น/หลายหน้า จนเจอ item_id ที่ตรง (คำค้นสั้นลง = ผลกว้างขึ้น)
      const words = query.split(/\s+/);
      const qs = [query, words.slice(0, 3).join(" "), words.slice(0, 2).join(" ")].filter((x, i, a) => x && a.indexOf(x) === i);
      let hit = null;
      for (const q of qs) {
        for (const off of [0, 50]) {
          const res = await offerList(q, 50, off);
          hit = res.list.find((it) => String(find(it, ["itemid", "item_id", "itemId"]) || "") === String(itemId));
          if (hit || !res.list.length) break;
          await sleep(600);
        }
        if (hit) break;
      }
      if (hit) { const p = parse(hit, "backfill"); if (p) { products[itemId] = p; debug.backfill.found++; (debug.hits = debug.hits || {})[itemId] = JSON.stringify(hit).slice(0, 12000); } }
    } catch (e) { /* ข้ามตัวที่ error */ }
    await sleep(1000);
  }
  console.log("STP backfill:", debug.backfill.found, "/", debug.backfill.asked);

  // 3) Sub ID link ให้ตัวที่ผ่าน gate เบื้องต้น (เกณฑ์เดียวกับ normal mode; Python คัดซ้ำอีกรอบตอน shortlist)
  const links = {};
  const L = CFG.link;
  if (L) {
    const excl = new Set(CFG.exclude_ids.map(String));
    const minPrice = (p) => Number((p.price_range.match(/([\d.]+)/) || [])[1]) || 0;
    const cands = Object.values(products).filter((p) => p.category !== "backfill" && !excl.has(p.item_id)
      && minPrice(p) >= L.min_price && minPrice(p) <= L.max_price && (p.sales_count || 0) >= L.min_sales
      && minPrice(p) * (p.commission_rate || 0) / 100 >= L.min_commission_thb && (!p.rating || p.rating >= L.min_rating))
      .sort((a, b) => minPrice(b) * b.commission_rate * Math.log10(b.sales_count + 10)
        - minPrice(a) * a.commission_rate * Math.log10(a.sales_count + 10))
      .slice(0, L.top_n);
    const csrf = (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || "";
    // force = ตัวที่ STP เลือกแล้ว (มี pack รออยู่) [item_id, shop_id, slug, sub4] ทำก่อน
    // field 5 = caption A/B variant (force มาจาก product.json; candidate สลับ A/B เริ่มจาก start_variant)
    const alt = (i) => ((L.start_variant === "B") === (i % 2 === 0) ? "B" : "A");
    const jobs = (CFG.force || []).concat(cands.map((p, i) => [p.item_id, p.shop_id, slugOf[p.item_id] || "Item", L.sub4, alt(i)]));
    for (const [itemId, shopId, slug, sub4, sub5] of jobs) {
      const key = sub5 === "V" ? itemId + ":V" : itemId;  // ลิงก์ Reels (-V) แยก key จาก A/B ของสินค้าเดียวกัน
      if (links[key]) continue;
      const sub = ["STPPicks", slug, String(itemId), sub4].concat(sub5 ? [sub5] : []);
      const body = { operationName: "batchGetProductOfferLink", query: L.query, variables: {
        productOfferLinkParams: [{ itemId: String(itemId), shopId: Number(shopId) || shopId, trace: "" }],
        sourceCaller: "WEB_SITE_CALLER",
        advancedLinkParams: { subId1: sub[0], subId2: sub[1], subId3: sub[2], subId4: sub[3], subId5: sub[4] || "" } } };
      try {
        const r = await fetch(L.url, { method: "POST", credentials: "include",
          headers: { "Content-Type": "application/json", "x-csrftoken": csrf }, body: JSON.stringify(body) });
        const raw = await r.text();
        let j = null; try { j = JSON.parse(raw); } catch (e) {}
        const l = (((j || {}).data || {}).productOfferLinks || [])[0];
        const link = (l && l.productOfferLink) || null;
        links[key] = { link, sub_id: sub.join("-"), status: r.status, debug: link ? undefined : raw.slice(0, 500) };
      } catch (e) { links[key] = { link: null, sub_id: sub.join("-"), error: String(e) }; }
      await sleep(1000);
    }
    debug.links = Object.keys(links);
    console.log("STP links:", Object.values(links).filter((x) => x.link).length, "/", jobs.length);
  }

  // offers = ข้อมูลสดของ pack ที่เลือกแล้ว (ราคา/คอม/สต็อก) ให้ offer_apply.py บันทึก evidence แทนการกรอกเอง
  const offers = {};
  for (const f of CFG.force || []) {
    const p = products[String(f[0])];
    if (!p) { offers[f[0]] = { found: false }; continue; }
    const nums = (p.price_range.match(/[\d.]+/g) || []).map(Number);
    offers[f[0]] = { found: true, price_min: nums[0] || null, price_max: nums[nums.length - 1] || null,
      commission_rate: p.commission_rate, stock: p.stock, models: p.models || [] };
  }
  const out = { scraped_at: new Date().toISOString(), products: Object.values(products), links, offers, debug };
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 2)], { type: "application/json" }));
  a.download = `offer-scrape-${new Date().toISOString().slice(0, 10)}.json`;
  document.body.appendChild(a); a.click(); a.remove();
  console.log("STP scrape done:", out.products.length, "products; with rating:",
    out.products.filter((p) => p.rating).length);
})();
