# STP Picks dashboard (read-only monitor)

```
Mac (launchd 08:15)                  Cloudflare
scripts/dashboard_sync.py --POST /api/sync (SYNC_TOKEN)--> Worker --> D1
                                         browser --GET /api/data (DASH_TOKEN)--> Worker --> D1
                                         browser --> static UI (public/index.html, ไม่มีข้อมูลในหน้า)
```
ไม่มี endpoint สั่งงาน (read-only). snapshot ผ่าน whitelist + scrub: ไม่มี FB token, affiliate URL, fb post id, path เครื่อง

## A. ลองบนเครื่องก่อน (ไม่ต้องมี Cloudflare account)
```bash
cd dashboard
npm install
cp .dev.vars.example .dev.vars
npm run db:local
npm run dev            # http://localhost:8787  (token = dev-view-token)
# อีก terminal (ที่ root repo):
python3 scripts/dashboard_sync.py --out /tmp/snap.json --dry-run
curl -X POST -H "Authorization: Bearer dev-sync-token" --data @/tmp/snap.json localhost:8787/api/sync
```
Test: `npm test` (Worker) และ `python3 -m pytest tests/test_dashboard_sync.py` (sync/sanitize)

## B. Signup + deploy (ทำครั้งเดียว ~10 นาที)
1. สมัครฟรีที่ https://dash.cloudflare.com/sign-up (Workers + D1 free tier พอ ไม่ต้องใส่บัตร)
2. ที่ `dashboard/`:
```bash
npx wrangler login
npx wrangler d1 create stp-picks-dashboard      # copy database_id ที่ได้ ใส่ wrangler.jsonc (d1_databases[0].database_id)
npm run db:remote                               # ตอบ y
openssl rand -hex 24 > /tmp/dash_token && npx wrangler secret put DASH_TOKEN < /tmp/dash_token   # ครั้งแรกจะถามสร้าง Worker -> y
openssl rand -hex 24 > /tmp/sync_token && npx wrangler secret put SYNC_TOKEN < /tmp/sync_token
cat /tmp/dash_token                             # จดไว้/เก็บใน password manager แล้วลบ: rm /tmp/dash_token
npm run deploy                                  # ได้ URL https://stp-picks-dashboard.<subdomain>.workers.dev
```
3. DASH_TOKEN = รหัสเข้าหน้าเว็บ (ค่าที่ cat ไว้ข้างบน)
4. ใส่ใน `.env` บน Mac (ไฟล์นี้ gitignored):
```bash
printf 'DASH_URL=https://stp-picks-dashboard.<subdomain>.workers.dev\nDASH_SYNC_TOKEN=%s\n' "$(cat /tmp/sync_token)" >> .env && rm /tmp/sync_token
python3 scripts/dashboard_sync.py     # ต้องขึ้น sync -> HTTP 200
scripts/install_launchd.sh            # ติดตั้ง job dashboard-sync (08:15 ทุกวัน)
```
5. เปิด URL ในมือถือ ใส่ DASH_TOKEN (เก็บใน localStorage ของเครื่องนั้น)

## Auth + ความเสี่ยง
- repo เป็น public: token อยู่ใน Cloudflare secret + .env เท่านั้น ห้าม commit. หน้า HTML ไม่มีข้อมูล ข้อมูลอยู่หลัง `/api/data`
- ถ้าอยากแน่นขึ้น: Cloudflare Zero Trust > Access > Applications ครอบ hostname นี้ (free ถึง 50 users, login ด้วย Google) ใช้ร่วมกับ token ได้; อย่าครอบ `/api/sync` (Mac ส่งไม่ได้)
- ยังไม่มี rate limit ที่ token (random 48 hex เดาไม่ได้); เพิ่ม WAF rate-limit rule ได้ภายหลัง
- เปลี่ยน token: `wrangler secret put ...` ใหม่ + แก้ `.env` (sync token)
