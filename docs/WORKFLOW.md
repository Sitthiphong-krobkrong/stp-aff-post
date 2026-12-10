# Workflow: เตรียมโพสต์ Affiliate

AG = Agent, HM = คน (STP)

```mermaid
sequenceDiagram
    participant AG as AG (Agent)
    participant HM as HM (STP)
    participant FB as Facebook

    Note over AG: เริ่มจาก pipeline status และข้อมูลในเครื่อง
    Note over AG: ตรวจข้อมูลสดด้วย CLI หรือ browser เบื้องหลังเท่านั้น<br/>ไม่เปิดหรือสลับหน้าเว็บบนจอ STP

    alt เข้าถึง session Affiliate เบื้องหลังไม่ได้ หรือ QA ไม่ผ่าน
        Note over AG: เก็บเป็น 02-candidates หรือ 03-qa-pending<br/>บันทึกสิ่งที่ค้างและแจ้ง STP
    else ตรวจผ่าน
        Note over AG: 1. resize listing ref → 512×512
        Note over AG: 2. image_gen: 01-hero (seq)
        Note over AG: 3. image_gen: 02, 03, 04 (parallel)
        Note over AG: 4. combined_preview.py → combined-preview.png (QA)
        Note over AG: 5. overlay.py: copy 4 รูป + วาด callout → 4-text รูป
        Note over AG: 6. ตรวจลิงก์/variant ผ่านทุก gate → ready-to-post
        AG->>HM: ส่งแพ็กเกจ (4 รูปที่มี text)
        HM->>FB: ตั้งเวลาโพสต์
        FB-->>HM: ยืนยันเวลา
        HM->>FB: ตรวจโพสต์ก่อนเผยแพร่
        opt พบข้อผิดพลาด
            HM->>FB: แก้ไขหรือยกเลิก
        end
        alt เผยแพร่แล้ว
            FB-->>HM: โพสต์ตามเวลา
            HM-->>AG: แจ้งผลโพสต์
            Note over AG: บันทึก DB และย้ายไป published
        else ยกเลิก
            HM-->>AG: แจ้งผลยกเลิก
            Note over AG: บันทึกสถานะยกเลิก
        end
    end
```

## จุดส่งต่องาน

1. AG เริ่มด้วย `python3 scripts/pipeline.py status` และ DB/`output/research/`; ใช้ CLI หรือ browser แบบ headless/background ที่ไม่เปิดหรือสลับหน้าเว็บบนจอ STP เท่านั้น หาก session Affiliate ใช้เบื้องหลังไม่ได้ ให้บันทึกสิ่งที่ขาดและแจ้ง STP
2. AG เก็บสินค้าที่ยังไม่เลือกใน `output/research/02-candidates/`; package ที่ยังไม่ผ่านการตรวจอยู่ใน `output/research/03-qa-pending/` และยังไม่ส่งให้ HM ตั้งเวลา
3. **Image generation:** resize listing ref เป็น 512×512 → gen `01-hero` ก่อน (1 call) → gen `02`, `03`, `04` พร้อมกัน (parallel, 3 calls) → รวม 2 round trips; ทุก call ใช้ ref-512 เป็น reference
4. **Overlay:** copy 4 รูป clean → `scripts/overlay.py` วาด callout ภาษาไทย casual (font Mali-Italic/Sriracha, สไตล์ `output/แนวทาง.png`) → ได้ 4 รูปที่มี text สำหรับโพสต์; callout text มาจาก `post.json`; รูป clean เก็บไว้เป็น backup
5. AG ส่งแพ็กเกจจาก `output/ready-to-post/` ให้ HM หลังตรวจข้อมูลสินค้า ภาพ 4 รูป (มี text) แคปชัน ลิงก์ และความซ้ำครบแล้ว
6. HM ทำทั้ง **การตั้งเวลาโพสต์** และ **การตรวจ scheduled post ใน Facebook** ก่อนเผยแพร่
7. หลังโพสต์ HM แจ้งผลให้ AG; AG บันทึกข้อมูลใน DB และย้ายแพ็กเกจไป `output/published/`

## Package Lifecycle

```
research/02-candidates/     ← กำลังตรวจ/เลือก (ยังไม่มี package)
         03-qa-pending/     ← package มีรอบแล้ว รอ QA ภาพ/variant
                 ↓ ผ่าน structural QA + visual QA + all gates
ready-to-post/              ← package ผ่าน QA ครบ รอ STP ตั้งเวลา
                 ↓ STP ตั้งเวลาผ่าน Facebook
published/                  ← โพสต์แล้ว บันทึก DB + log
                 ↓ ไม่ผ่าน / ใช้ไม่ได้
research/00-archive/        ← จบแล้ว พร้อมเหตุผล
```

**Package types (post.json `package_type`):**

| ค่า | ใช้ตอนไหน | check-only | assembly |
|-----|-----------|-----------|----------|
| `production_qa_pending` | package สินค้าจริงใน 03-qa-pending/ | ✅ | ❌ |
| `offline_test_only` | test fixture ใน image-tests/ | ✅ | ✅ |

**Required fields ใน post.json สำหรับทุก package ใหม่:**
- `package_type`: `"production_qa_pending"` (สินค้าจริง) หรือ `"offline_test_only"` (test)
- `publish_allowed`: `false` — บังคับทุก package; STP เปิดการเผยแพร่ผ่าน Facebook เท่านั้น
- `caption`: ข้อความเดียวกับ `caption.txt` — เขียนพร้อมกันจากแหล่งเดียว
- `product_name`: ต้องตรงกับ `product.json` ทุกตัวอักษร

**Canonical image names (บังคับสำหรับทุก package ใหม่):**
`01-hero.png`, `02-close-up.png`, `03-wide-angle.png`, `04-context.png`

## โครงสร้าง research folders

```
output/research/
├── 00-archive/     — จบแล้ว (ใช้แล้ว/ซ้ำ/ตกรอบ)
├── 01-scrapes/     — raw data จาก scrape ยังไม่ตรวจ
├── 02-candidates/  — กำลังตรวจ/เลือก
└── 03-qa-pending/  — package เสร็จแล้ว รอ QA
```

รอบเป้าหมาย: 07:00, 12:00 และ 18:00 ตามเวลา `Asia/Bangkok` อย่างละหนึ่งสินค้า

---

## Optimized Workflow (T09 — Implemented)

แทนที่ AI-driven structural QA ด้วย deterministic Python เพื่อลด token และเวลา

```mermaid
flowchart TD
    A([AG: pipeline status + DB]) --> B{มี package\nที่ผ่านแล้วพอ?}
    B -- ใช่ --> Z([ส่ง package ให้ HM])
    B -- ไม่ --> C[AG: เลือกสินค้า + caption + affiliate link]

    C --> D[AG: image_gen / ChatGPT\n4 UGC images]
    D --> E[Python: overlay.py\nวาด callout + combined_preview]

    E --> F["Python: pipeline.py qa --check-only\n(Structural QA — zero AI tokens)"]
    F --> G{Structural\nQA pass?}
    G -- Fail --> X([Fix / archive])
    G -- Pass --> H[AI: Visual + Semantic QA\nproduct fidelity, scene, callout]
    H --> I{Visual/Semantic\nQA pass?}
    I -- Fail --> X
    I -- Pass --> J["Python: pipeline.py qa --output\n(Package assembly — zero AI tokens)"]
    J --> Z
    Z --> K[HM: ตั้งเวลา + ตรวจใน Facebook]
    K --> L([publish])
```

### Responsibility Matrix

| Step | Who | Tool | AI Tokens |
|------|-----|------|-----------|
| Product discovery & scoring | AI | DB + pipeline.py | Yes |
| Caption writing | AI | — | Yes |
| Affiliate link creation | HM | Shopee Affiliate | — |
| Image generation | AI | Codex image_gen / ChatGPT | Yes (image) |
| Callout rendering | Python | overlay.py | **0** |
| Preview grid | Python | combined_preview.py | **0** |
| Structural QA | Python | qa_assemble.py | **0** |
| Visual + Semantic QA | AI | Read images | Yes |
| Package assembly | Python | qa_assemble.py | **0** |
| Facebook scheduling | HM | Facebook | — |
| Facebook review | HM | Facebook | — |
| Result recording | AI | DB | Yes |

### Production Gates (unchanged)

ห้ามโปรโมท package ไป `ready-to-post/` จนกว่าจะผ่านทุก gate:
1. `publish_allowed=false` จนกว่า STP จะตั้งเวลาผ่าน Facebook
2. Structural QA: `qa_assemble.py` exit 0 (zero failed_checks)
3. Visual QA: AI ยืนยัน product fidelity, scene consistency, callout readability
4. Live offer verification: `--require-live` สำหรับ production packages
5. Commission gate: estimated commission ≥ ฿20/order

### Feature Status

| Feature | Status |
|---------|--------|
| Structural QA (`qa_assemble.py`) | **Implemented** |
| dHash near-duplicate detection | **Implemented** |
| `pipeline.py qa` subcommand | **Implemented** |
| Deterministic package assembly | **Implemented** |
| `production_qa_pending` package type | **Implemented (T09-G)** |
| Canonical image name enforcement | **Implemented (T09-G)** |
| AI visual + semantic QA | Existing (not changed) |
| Live offer verification | Existing gate (T01-B pending) |
| T02–T08 optimizations | Proposed — not started |

## Active Experiments

ดู `experiments/` สำหรับ pilot ที่กำลังรันอยู่ — selection mode และ KPI tracking อาจต่างจาก Normal Mode ในช่วงทดสอบ

| Experiment | ช่วงวันที่ | สถานะ |
|------------|-----------|-------|
| [First Sale Mode](experiments/first-sale-pilot.md) | 11–12 ธ.ค. 2026 | Planned |
