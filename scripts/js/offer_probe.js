/**
 * Offer page probe — ดูว่าหน้า offer ของ Shopee Affiliate มี rating ให้ดึงไหม (ไม่ส่งข้อมูลออกไปไหน)
 *
 * วิธีใช้: เปิด https://affiliate.shopee.co.th/offer/product_offer (login แล้ว) → F12 → Console → paste → Enter
 * ได้ไฟล์ offer-probe.json ใน Downloads: ข้อความของการ์ดสินค้า 3 ใบแรก + รายชื่อ API ที่หน้าเรียก (ไม่มี cookie)
 */
(function () {
  const cards = [];
  const seen = new Set();
  document.querySelectorAll('img[src*="susercontent"]').forEach((img) => {
    if (cards.length >= 3) return;
    let el = img;
    for (let i = 0; i < 4 && el.parentElement; i++) el = el.parentElement;
    const text = (el.innerText || "").trim();
    if (!text || seen.has(text)) return;
    seen.add(text);
    cards.push({ text: text.slice(0, 600), html_classes: el.className || "" });
  });
  const apis = performance
    .getEntriesByType("resource")
    .map((e) => e.name.split("?")[0])
    .filter((u) => u.includes("/api/"));
  const out = { url: location.pathname, cards, apis: Array.from(new Set(apis)).slice(0, 30) };
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 2)], { type: "application/json" }));
  a.download = "offer-probe.json";
  document.body.appendChild(a);
  a.click();
  a.remove();
  console.log("offer probe:", out);
})();
