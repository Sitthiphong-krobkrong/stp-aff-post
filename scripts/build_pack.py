"""
build_pack — คำสั่งเดียวหลังได้ brief: gen -> pre-QA -> callout/overlay -> lint caption -> dry-run -> preview sheet

    python3 scripts/pipeline.py build-pack <pack...> [--no-gen] [--accept-pre-qa] [--out sheet.jpg]

- ไม่มีทางยิง/ตั้งเวลา FB: ใช้เฉพาะฟังก์ชันตรวจกับสร้าง plan ของ fb_post (ไม่ใช้ network)
- stdout ไม่เกิน MAX_LINES บรรทัด; รายละเอียดทั้งหมดลง output/logs/build_pack-<เวลา>.log
- callout: ใช้ post.json image_callouts / callouts.json ที่มี; ไม่มี = apply ชุด recommended จาก callout-options.json
- --no-gen: ห้ามเรียก Codex (รูปไม่ครบ = FAIL); --accept-pre-qa: ดูรูปแล้ว ยอมรับ flag ทำต่อโดยไม่ gen ใหม่
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
import traceback
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import auto_gen, callout_lint, callout_sets, caption_lint, fb_post, gen_images, overlay, review_sheet
from scripts.pack_layout import gen_dir, image_names

TZ = ZoneInfo("Asia/Bangkok")
MAX_LINES = 15
ABORTED = ("aborted_refusal", "aborted_hangs")


def _short(text: str, limit: int = 160) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _missing(pack: Path) -> list[str]:
    return [n for n in image_names(pack) if not (gen_dir(pack) / n).is_file()]


def _gen(packs: list[Path], runner=None) -> dict[Path, str]:
    """gen รูปที่ขาดของทุก pack ใน run_codex รอบเดียว (ตัวนับ refusal/hang ใช้ร่วมกัน); คืน {pack: เหตุผลที่ล้ม}"""
    products = []
    for p in packs:
        try:
            data = json.loads((p / "product.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        products.append({"item_id": str(data.get("item_id", "")), "name": data.get("name", ""), "output_dir": str(p)})
    prompts = gen_images.build_all_prompts({"products": products}, resume=True)
    failed: dict[Path, str] = {}
    for it in prompts:
        if "error" in it:
            extra = f" {it['problems']}" if it.get("problems") else ""
            failed[Path(it["output_dir"])] = f"gen: {it['error']}{extra}"
    results = gen_images.run_codex(prompts, **({"runner": runner} if runner else {}))
    print(json.dumps(results, ensure_ascii=False, indent=2))
    aborted = sorted({r.get("codex_exit") for r in results if r.get("codex_exit") in ABORTED})
    for p in packs:
        lost = _missing(p)
        if lost and p not in failed:
            failed[p] = f"gen: ไม่ได้รูป {', '.join(lost)}" + (f" ({', '.join(aborted)} หยุดแล้ว)" if aborted else "")
    return failed


def _pre_qa(pack: Path, *, can_regen: bool, accept: bool, runner=None) -> str:
    """คืน '' = ผ่าน; ไม่ผ่าน = เหตุผล (can_regen = gen ใบที่ flag ใหม่ 1 รอบ แบบเดียวกับ auto_gen)"""
    regen = None
    if can_regen and not accept:
        def regen(ps):
            _gen(ps, runner)
    _, bad = auto_gen.stage_pre_qa([pack], regen)
    if not bad or accept:
        return ""
    if _missing(pack):
        return f"pre-qa: gen ใหม่ไม่ได้รูป {', '.join(_missing(pack))}"
    res = json.loads((pack / "pre-qa.json").read_text(encoding="utf-8")) if (pack / "pre-qa.json").exists() else {}
    codes = [f"{f.get('image') or '-'}={f.get('code')}" for f in res.get("flags", [])]
    return "pre-qa: " + (", ".join(codes) or "ไม่ผ่าน") + " (ดูรูปแล้วรับได้ = --accept-pre-qa)"


def _callouts(pack: Path) -> str:
    """เขียน annotated/ จาก callout ที่มีอยู่ (หรือชุด recommended); คืน '' = สำเร็จ"""
    callouts = callout_lint._load_callouts(pack)
    if callouts:
        lint = callout_lint.lint_package(pack)
        if not lint["ok"]:
            return "callout lint: " + "; ".join(lint["errors"])
        overlay.overlay_package(pack, callouts)
    else:
        options = pack / callout_sets.OPTIONS
        if not options.exists():
            return "callout: ไม่มี image_callouts และ callout-options.json"
        label = json.loads(options.read_text(encoding="utf-8")).get("recommended")
        res = callout_sets.apply_set(pack, label)
        if not res["ok"]:
            return "callout: " + "; ".join(res["errors"])
    lost = [n for n in image_names(pack) if not (pack / "annotated" / n).is_file()]
    return f"callout: ไม่มี annotated {', '.join(lost)}" if lost else ""


def _dry_run(pack: Path) -> str:
    """กฎโพสต์ + plan ของ fb_post แบบ offline; ไม่เรียก Graph API"""
    errors = fb_post.check_posting_rules(pack)
    if errors:
        return "dry-run: " + "; ".join(errors)
    fb_post.photo_plan(pack, "<FB_PAGE_ID>", "v27.0")
    return ""


def build(packs: list[Path], *, use_gen: bool = True, accept_pre_qa: bool = False, sheet: Path, runner=None) -> dict:
    """คืน {"packs": {pack: '' หรือเหตุผล}, "sheet": Path|None}; pack ที่ล้มไม่ทำขั้นถัดไป"""
    status: dict[Path, str] = {p: "" for p in packs}

    def step(pack: Path, name: str, fn) -> None:
        if status[pack]:
            return
        print(f"--- {pack.name}: {name}")
        try:
            status[pack] = fn(pack)
        except Exception as exc:  # noqa: BLE001 - pack เดียวพังต้องไม่ล้มทั้ง batch
            traceback.print_exc(file=sys.stdout)
            status[pack] = f"{name}: {type(exc).__name__}: {exc}"

    def precheck(p: Path) -> str:
        if not p.is_dir():
            return "ไม่พบ pack"
        if fb_post.already_scheduled(p, "photos"):
            return "ตั้งเวลาแล้ว ไม่แตะ pack นี้"
        return ""

    def caption(p: Path) -> str:
        res = caption_lint.lint_package(p, sync=True)
        return "" if res["ok"] else "caption: " + "; ".join(map(str, res.get("errors", [])))

    for p in packs:
        step(p, "precheck", precheck)
    # lint caption ก่อน gen: caption ไม่ผ่านจะได้ไม่เสีย Codex call
    for p in packs:
        step(p, "caption", caption)

    ready = [p for p in packs if not status[p]]
    aborted = False
    if use_gen and any(_missing(p) for p in ready):
        for p, reason in _gen(ready, runner).items():
            status[p] = reason
            aborted = aborted or any(a in reason for a in ABORTED)
    for p in packs:
        step(p, "images", lambda x: f"รูปไม่ครบ {', '.join(_missing(x))}" if _missing(x) else "")
        step(p, "pre-qa", lambda x: _pre_qa(x, can_regen=use_gen and not aborted, accept=accept_pre_qa, runner=runner))
        step(p, "callout", _callouts)
        step(p, "dry-run", _dry_run)

    shown = [p for p in packs if p.is_dir() and (p / "annotated").is_dir()
             and all((p / "annotated" / n).is_file() for n in image_names(p)) and not status[p]]
    out = None
    if shown:
        out = review_sheet.build_sheet(shown, sheet, annotated=True, tile=512)
    return {"packs": status, "sheet": out}


def report(result: dict, log: Path) -> list[str]:
    status = result["packs"]
    passed = sum(1 for v in status.values() if not v)
    head = [f"build-pack: ผ่าน {passed}/{len(status)}"]
    tail = [f"preview: {result['sheet'] or '-'}", f"log: {log}"]
    rows = [f"  {'OK  ' if not why else 'FAIL'} {p.name}" + (f" - {_short(why)}" if why else "")
            for p, why in sorted(status.items(), key=lambda kv: not kv[1])]   # FAIL ขึ้นก่อน
    room = MAX_LINES - len(head) - len(tail)
    if len(rows) > room:
        rows = rows[: room - 1] + [f"  ... อีก {len(rows) - room + 1} pack ดูใน log"]
    return head + rows + tail


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("packs", nargs="+", type=Path)
    ap.add_argument("--no-gen", action="store_true", help="ห้ามเรียก Codex")
    ap.add_argument("--accept-pre-qa", action="store_true", help="ทำต่อแม้ pre-QA flag (หลังดูรูปแล้ว)")
    ap.add_argument("--out", type=Path, help="path ของ preview sheet")
    args = ap.parse_args(argv)

    now = datetime.now(TZ)
    stamp = f"{now:%Y%m%d-%H%M%S}"
    log = Path("output/logs") / f"build_pack-{stamp}.log"
    sheet = args.out or Path("output/previews") / f"build-pack-{stamp}.jpg"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w", encoding="utf-8") as f, contextlib.redirect_stdout(f), contextlib.redirect_stderr(f):
        result = build(args.packs, use_gen=not args.no_gen, accept_pre_qa=args.accept_pre_qa, sheet=sheet)
        print("\n".join(f"{p}: {why or 'OK'}" for p, why in result["packs"].items()))
    print("\n".join(report(result, log)))
    return 0 if all(not why for why in result["packs"].values()) else 1


if __name__ == "__main__":
    from scripts.run_log import run_logged

    def _entry() -> None:
        raise SystemExit(main())

    run_logged("build_pack", _entry)
