"""
auto_gen — ทำ caption/brief -> gen รูป -> pre-QA -> visual QA + callout -> review sheet แบบ background (ไม่ต้องมีคนเฝ้า)

เรียกต่อท้าย `pipeline.py auto-prepare --gen` (launchd 19:35) หรือรันเองได้:
    python3 scripts/auto_gen.py --handoff output/.handoff/handoff-2026-12-19.json [--no-ai]

แต่ละขั้นที่ใช้ AI = headless `claude -p` session ใหม่ 1 ครั้งต่อ stage ของทั้ง batch (ไม่ resume session เดิม
-> context เล็ก, cache read ต่ำ) และใช้ Sonnet; ขั้น script (gen/pre-QA/review sheet) ไม่ใช้ token
จบด้วย review sheet เข้ามือถือ (ntfy) ให้ STP approve; ไม่ตั้งเวลาโพสต์เอง

Flow:
    packs ใน handoff
      |- caption/brief ยังไม่ผ่าน  -> [claude sonnet #1] เขียนทุก pack -> lint-caption --sync / render-brief
      |- gen_images (parallel ทั้ง batch, timeout+retry, ntfy ถ้าล้ม 3 ครั้ง)
      |- pre_qa (script) -> ใบที่ flag gen ใหม่ 1 รอบ -> ยังไม่ผ่าน = ตัดออกจากรอบนี้ + ntfy
      |- [claude sonnet #2] visual QA + callout + overlay ทุก pack ที่ผ่าน pre-QA
      |- review_sheet --notify
      |- drive_sync: รูป generated/ 4 ใบ -> Google Drive (rclone, fail-soft)
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.notify import load_env_value

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "output" / "logs" / "auto_gen.jsonl"
AI_MODEL = os.environ.get("AUTO_GEN_MODEL", "sonnet")
AI_TIMEOUT_S = int(os.environ.get("AUTO_GEN_AI_TIMEOUT_S", "1500"))
# จำกัด Bash เฉพาะ script ที่ prompt สั่งใช้จริง (กัน prompt injection จากข้อความสินค้าที่ scrape มา
# รัน python3 อะไรก็ได้ / cat .env); ไม่มี cat เพราะ Read ครอบคลุมแล้ว
AI_TOOLS = " ".join([
    "Read", "Edit", "Write",
    "Bash(python3 scripts/pipeline.py:*)",
    "Bash(python3 scripts/overlay.py:*)",
    "Bash(python3 scripts/callout_lint.py:*)",
    "Bash(python3 scripts/callout_sets.py:*)",
    "Bash(python3 scripts/combined_preview.py:*)",
    "Bash(python3 scripts/pre_qa.py:*)",
    "Bash(ls:*)",
])
# ห้ามอ่าน/เขียนไฟล์ secret (FB token ใน .env, cookie Shopee) แม้ prompt ถูกแทรกคำสั่ง
AI_DENY = " ".join(f"{t}({f})" for f in ("./.env", "./.env.*", "./.shopee_session.json", "./config/local.toml")
                   for t in ("Read", "Edit", "Write"))
# โหลดเฉพาะ tool ที่ stage ใช้ (ไม่มี skill/agent list): context ตอนเริ่ม ~46k -> ~12k
# กลับแบบเดิม: ใส่ AUTO_GEN_FULL_TOOLS=1 ใน .env หรือ env จริง
AI_TOOLSET = "Bash,Read,Edit,Write"

CAPTION_BRIEF_PROMPT = """เขียน caption + brief.json ให้ pack ต่อไปนี้ (ทุก pack ในรอบเดียว ทำทีละ stage: caption ทุก pack ก่อน แล้ว brief ทุก pack):
{packs}

ขั้นตอน:
1. รัน `python3 scripts/pipeline.py rules caption` แล้ว `python3 scripts/pipeline.py rules brief` อ่านกฎ (อย่าอ่านไฟล์อื่นเพิ่ม)
2. ต่อ pack: `python3 scripts/pipeline.py brief-context --package <dir>` ดูข้อมูลสั้น ๆ
3. เขียน <dir>/caption.txt แล้ว `python3 scripts/pipeline.py lint-caption --package <dir> --sync` จนผ่าน
4. เติม <dir>/brief.json แล้ว `python3 scripts/pipeline.py render-brief --package <dir>` จนผ่าน
   pack ที่ product.json layout = ba-v1: brief ใช้ shots problem/product/in_use/result + edit_base + changes + size_lock
   (size_lock.product = ขนาดจริงจาก listing, size_lock.anchor = ของอ้างอิงในฉากพร้อมขนาดจริง ต้องมี cm/mm/m); กล้อง/ระยะเดียวกันทุกใบ
   brief ใหม่ (gen_mode edit-from-1, ดู BA_EDIT1_TEMPLATE): shots.problem (ฉากใบ 1) + used_for (สินค้าใช้ทำอะไร) + hook (TH, rules/hook-callout-guide.md) +
   changes.product/in_use/result (เฉพาะสิ่งที่เปลี่ยนจากใบ 1) + size_lock.relation/hand_scale (ความสัมพันธ์ในภาพ เช่น พอดีกรอบหน้าต่าง; ห้ามใช้ cm)
ห้าม gen รูป ห้าม commit/push ห้ามตั้งเวลาโพสต์ ห้ามแก้ไฟล์นอก pack ด้านบน จบด้วยสรุป 1 บรรทัดต่อ pack (OK/FAIL)"""

QA_PROMPT = """ทำ visual QA + callout ให้ pack ต่อไปนี้ (ผ่าน script pre-QA แล้ว; ทุก pack ในรอบเดียว):
{packs}

ขั้นตอน:
1. รัน `python3 scripts/pipeline.py rules qa` อ่านกฎ + checklist
2. ต่อ pack: `python3 scripts/pipeline.py qa --source <dir> --check-only` ต้อง ok=true
3. สร้างและดู combined-preview (scripts/combined_preview.py) 1 call; ใบ in-use (04-context / 3-in-use) เปิดรูปเต็ม; ตรวจ logo/ของซ้ำ/จัดวาง
   pack ba-v1: เทียบสัดส่วนสินค้ากับ size_lock ใน brief.json ทุกใบ + กล้อง/ระยะใบ 1-problem กับ 4-result ต้องเท่ากัน (pre-qa.json มี warnings scene_drift_warn = ดูเป็นพิเศษ)
4. PASS -> เขียน image_callouts ใน post.json (สไตล์ arrow ตามกฎ) แล้ว `python3 scripts/overlay.py --package <dir>`
   CALLOUT RULE v2 (pack ba-v1): บรรยายสิ่งที่เห็นในรูปตรงๆ 4-7 คำ ห้ามคำเสริม ห้ามแต่งปัญหาที่ไม่มีในรูป ห้ามขึ้นต้น "เลย"; ตรวจด้วย `python3 scripts/callout_lint.py <dir>` ต้องผ่านก่อน overlay
5. REGEN -> เขียนไฟล์ <dir>/regen.json {{"images": ["<ชื่อรูปตาม layout ของ pack>", ...], "reason": "..."}} และไม่ทำ callout ให้ pack นั้น
ห้าม commit/push ห้ามตั้งเวลาโพสต์ จบด้วยสรุป 1 บรรทัดต่อ pack (PASS/REGEN + เหตุผลสั้น ๆ)"""


def ensure_path() -> None:
    """launchd PATH สั้น: เติมที่อยู่ของ claude (~/.local/bin) และ codex (nvm) ถ้ายังไม่มี"""
    home = Path.home()
    extra = [home / ".local" / "bin", *sorted((home / ".nvm" / "versions" / "node").glob("*/bin"), reverse=True)]
    cur = os.environ.get("PATH", "").split(os.pathsep)
    os.environ["PATH"] = os.pathsep.join([str(d) for d in extra if d.is_dir() and str(d) not in cur] + cur)


def now_iso() -> str:
    return datetime.now(ZoneInfo("Asia/Bangkok")).isoformat(timespec="seconds")


def log_event(stage: str, **fields) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"at": now_iso(), "stage": stage, **fields}, ensure_ascii=False) + "\n")


def run_claude(prompt: str, label: str, *, timeout: int | None = None) -> dict:
    """headless claude session ใหม่ 1 ครั้ง (Sonnet) — คืน {ok, seconds, usage, result}; ไม่ raise"""
    argv = ["claude", "-p", prompt, "--model", AI_MODEL, "--permission-mode", "acceptEdits",
            "--allowedTools", AI_TOOLS, "--disallowedTools", AI_DENY, "--output-format", "json"]
    if load_env_value("AUTO_GEN_FULL_TOOLS", ROOT / ".env") != "1":
        argv += ["--tools", AI_TOOLSET]
    t0 = time.time()
    try:
        proc = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, timeout=timeout or AI_TIMEOUT_S, check=False)
    except (subprocess.TimeoutExpired, OSError) as exc:
        log_event(label, ok=False, error=type(exc).__name__, seconds=round(time.time() - t0))
        return {"ok": False, "error": type(exc).__name__}
    usage, result = {}, ""
    try:
        data = json.loads(proc.stdout)
        usage, result = data.get("usage", {}), str(data.get("result", ""))[:2000]
    except (json.JSONDecodeError, TypeError):
        result = (proc.stdout or proc.stderr or "")[:2000]
    out = {"ok": proc.returncode == 0, "seconds": round(time.time() - t0), "usage": usage, "result": result}
    log_event(label, **{k: v for k, v in out.items() if k != "result"}, model=AI_MODEL)
    return out


def handoff_packs(handoff: Path) -> list[Path]:
    data = json.loads(handoff.read_text(encoding="utf-8"))
    return [Path(p["output_dir"]) for p in data.get("products", []) if p.get("output_dir") and Path(p["output_dir"]).is_dir()]


def _checks(pack: Path) -> dict:
    from scripts.prepare_assets import queue_state
    return queue_state(pack)["checks"]


def _list(packs: list[Path]) -> str:
    return "\n".join(f"- {p}" for p in packs)


def stage_write(packs: list[Path], ai=run_claude) -> list[Path]:
    """pack ที่ caption/brief ยังไม่ผ่าน -> claude session เดียว; คืน pack ที่ยังไม่พร้อม gen"""
    todo = [p for p in packs if not (_checks(p)["caption"] and _checks(p)["brief"])]
    if todo:
        ai(CAPTION_BRIEF_PROMPT.format(packs=_list(todo)), "ai_write")
    return [p for p in todo if not (_checks(p)["caption"] and _checks(p)["brief"])]


def stage_gen(handoff: Path, runner=None) -> list[str]:
    """gen ทุกรูปที่ขาดของทั้ง batch แบบ parallel; คืนชื่อรูปที่ล้มครบ attempt (แจ้ง ntfy แล้ว)"""
    from scripts import gen_images
    handoff_data = gen_images.load_handoff(handoff)
    prompts = gen_images.build_all_prompts(handoff_data, resume=True)
    for it in prompts:
        if "error" in it:
            log_event("gen_skipped", pack=Path(it["output_dir"]).name, reason=it["error"])
    results = gen_images.run_codex(prompts, **({"runner": runner} if runner else {}))
    failed = gen_images.alert_failures(results)
    log_event("gen", images=len(results), failed=failed)
    return failed


def stage_pre_qa(packs: list[Path], regen=None) -> tuple[list[Path], list[Path]]:
    """pre-QA script; ใบที่ flag ถูกย้ายเข้า generated/archive/ แล้ว gen ใหม่ 1 รอบ (regen callable(packs));
    คืน (ผ่าน, ไม่ผ่านหลัง regen)"""
    from scripts import pre_qa
    from scripts.pack_layout import gen_dir
    bad = []
    for p in packs:
        res = pre_qa.check_package(p)
        if not res["ok"]:
            bad.append((p, res))
    if bad and regen:
        for p, res in bad:
            arch = gen_dir(p) / "archive"
            arch.mkdir(parents=True, exist_ok=True)
            for name in res.get("regen", []):
                src = gen_dir(p) / name
                if src.exists():
                    src.replace(arch / f"{Path(name).stem}_pre{int(time.time())}.png")
        regen([p for p, _ in bad])
        still = [p for p, _ in bad if not pre_qa.check_package(p)["ok"]]
    else:
        still = [p for p, _ in bad]
    ok = [p for p in packs if p not in still]
    log_event("pre_qa", passed=len(ok), failed=[p.name for p in still])
    return ok, still


def stage_qa(packs: list[Path], ai=run_claude) -> list[Path]:
    """claude session เดียว: visual QA + callout + overlay; คืน pack ที่ overlay เสร็จ (มี annotated/ ครบ ไม่มี regen.json)"""
    if not packs:
        return []
    ai(QA_PROMPT.format(packs=_list(packs)), "ai_qa")
    from scripts.pack_layout import image_names
    return [p for p in packs if not (p / "regen.json").exists()
            and all((p / "annotated" / n).exists() for n in image_names(p))]


def _drive_upload(packs: list[Path], notify_fn, drive_fn=None) -> None:
    """อัปรูปไม่มีตัวหนังสือขึ้น Drive (fail-soft: ห้ามกระทบ pipeline)"""
    try:
        if drive_fn is None:
            from scripts.drive_sync import sync_packs as drive_fn
        drive_fn(packs, notify_fn=notify_fn)
    except Exception as exc:  # noqa: BLE001
        log_event("drive_sync", ok=False, error=f"{type(exc).__name__}: {exc}"[:200])


def run(handoffs: list[Path], *, use_ai: bool = True, ai=run_claude, notify_fn=None, gen_runner=None, drive_fn=None) -> dict:
    """pipeline ทั้งชุด; ไม่ raise (job background) — คืนสรุปให้ log"""
    if notify_fn is None:
        from scripts.notify import notify as notify_fn
    summary = {"packs": 0, "reviewed": 0, "held": []}
    ensure_path()
    try:
        for h in handoffs:
            packs = handoff_packs(h)
            summary["packs"] += len(packs)
            if use_ai:
                held = stage_write(packs, ai)
                summary["held"] += [f"{p.name}: caption/brief" for p in held]
                packs = [p for p in packs if p not in held]
            stage_gen(h, gen_runner)

            def regen(ps, _h=h):
                stage_gen(_h, gen_runner)
            ready = [p for p in packs if _checks(p)["images"]]
            ok, bad = stage_pre_qa(ready, regen)
            summary["held"] += [f"{p.name}: pre-QA" for p in bad]
            done = stage_qa(ok, ai) if use_ai else []
            summary["held"] += [f"{p.name}: QA regen" for p in ok if use_ai and p not in done]
            if done:
                from scripts.review_sheet import build_sheet
                sheet = build_sheet(done, ROOT / "output" / ".handoff" / f"review-{h.stem.removeprefix('handoff-')}.jpg")
                notify_fn("STP Picks: รอ approve รูป", f"{len(done)} pack พร้อมรีวิว ตอบ ok หรือเลขแถวที่ต้องแก้",
                          tags="frame_with_picture", image=sheet)
                summary["reviewed"] += len(done)
                _drive_upload(done, notify_fn, drive_fn)
        if summary["held"]:
            notify_fn("STP Picks: pack ที่ค้าง", "; ".join(summary["held"])[:300], tags="warning")
    except Exception as exc:  # noqa: BLE001 - background job: แจ้งแล้วจบ ไม่ crash launchd
        log_event("run", ok=False, error=f"{type(exc).__name__}: {exc}"[:200])
        notify_fn("STP Picks: auto-gen พัง", f"{type(exc).__name__}: {exc}"[:200], tags="rotating_light", priority="high")
        summary["error"] = str(exc)
    log_event("run", **summary)
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--handoff", nargs="+", required=True, type=Path)
    ap.add_argument("--no-ai", action="store_true", help="ข้าม claude stage (เฉพาะ gen + pre-QA) — ใช้ตอนเขียน caption/brief/QA เอง")
    args = ap.parse_args(argv)
    res = run(args.handoff, use_ai=not args.no_ai)
    print(json.dumps(res, ensure_ascii=False))
    return 1 if res.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(main())
