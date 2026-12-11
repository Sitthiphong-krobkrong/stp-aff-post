# STP Picks — Shared Rules (index)

> ทั้ง Claude และ Codex ใช้ rules ชุดเดียวกัน แยกไฟล์ตาม stage เพื่อลด token
> **อ่าน `rules/core.md` เสมอ + เฉพาะไฟล์ของ stage ที่กำลังทำ** — ไม่ต้องอ่านทุกไฟล์
> **ทางลัด:** `python3 scripts/pipeline.py rules <stage>` พิมพ์ core + กฎ stage + skill ในคำสั่งเดียว (`--list` ดูขนาด; stage: select|caption|brief|qa|schedule|video|files)
> ค่าตัวเลข/กฎแต่ละตัวมีที่อยู่เดียว: ถ้าเปลี่ยนให้แก้ที่ไฟล์ที่ระบุ (และโค้ดที่ไฟล์นั้นอ้างถึง)

| Stage | อ่านไฟล์ | โค้ดที่เป็น source of truth |
|---|---|---|
| ทุก stage | [`rules/core.md`](rules/core.md) — mission, flow, cadence, hard boundaries, file structure | `scripts/pipeline.py` |
| Scrape / Select / Link | [`rules/select.md`](rules/select.md) | `scripts/product_select.py`, `scripts/sub_id.py`, `scripts/verify_link.py` |
| Caption | [`rules/caption.md`](rules/caption.md) + `.claude/skills/stp-affiliate-caption/SKILL.md` | `scripts/caption_lint.py` |
| Image brief + gen | [`rules/image.md`](rules/image.md) + `.claude/skills/stp-image-brief/SKILL.md` | `scripts/brief.py` |
| QA / Overlay / Package | [`rules/qa-package.md`](rules/qa-package.md) + `.claude/skills/stp-qa-review/SKILL.md` | `scripts/qa_assemble.py`, `scripts/overlay.py` |
| Schedule / Publish / Performance | [`rules/lifecycle.md`](rules/lifecycle.md) | `scripts/lifecycle.py`, `scripts/import_performance.py` |
| Video | [`rules/video.md`](rules/video.md) | — |
| โครงไฟล์ / ที่เก็บ package | [`rules/files.md`](rules/files.md) | — |

## คำสั่งลด round-trip

- `pipeline.py brief-context --package <dir>` — ข้อมูลสินค้า + room zones + โครง brief.json (แทนอ่าน rules/image.md ทั้งไฟล์)
- `pipeline.py check-pack --package <dir> ...` — lint caption + validate brief ในคำสั่งเดียว (อ่านอย่างเดียว; gate เดิม ไม่เปลี่ยน)
