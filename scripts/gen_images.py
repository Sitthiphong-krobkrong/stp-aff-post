"""
gen_images — image generation จาก image-generation.md (render แล้วโดย scripts/brief.py)

Prompt ทุก shot มาจาก image-generation.md (ไม่สร้าง prompt เอง); ต่อท้ายเฉพาะคำ callout ของรูปนั้นจาก words-ok.json
เป็นความหมายที่ภาพต้องสื่อ พร้อมสั่งห้ามเขียนตัวหนังสือ (คำใส่ทีหลังด้วย overlay.py)

Usage:
    python scripts/gen_images.py --handoff output/.handoff/handoff-2026-12-12.json --json
    python scripts/gen_images.py --handoff ... --run [--resume]   # สั่ง `codex exec` gen ทีละ pack (headless)
"""

import json
import os
import re
import signal
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.brief import (
    BA_SHOTS,
    BA_WAVE2,
    EDIT1_BASE_FILE,
    EDIT1_FIRST,
    REF_PATH,
    is_edit_from_1,
    parse_final_prompts,
    parse_room_plate,
)
from scripts.offer_evidence import offer_problems
from scripts.pack_layout import BA_V1, gen_dir, image_names, layout_of
from scripts.release_gate import approved_words, words_problem
from scripts.run_log import add_tokens, parse_codex_tokens

ALBUM_SIZE = 4  # 4 UGC images ต่อ 1 post
# canonical image names (must match qa_assemble.IMAGE_NAMES)
CANONICAL_NAMES = ("01-hero.png", "02-close-up.png", "03-wide-angle.png", "04-context.png")
CODEX_TIMEOUT_S = int(os.environ.get("CODEX_TIMEOUT_S", "150"))  # ต่อรูป; ปกติ <= 90 วิ, ค้าง = kill + retry; codex เคยค้างเกิน 10 นาที
EDIT_TIMEOUT_S = int(os.environ.get("EDIT_TIMEOUT_S", "150"))  # wave 2 (edit จากรูป) ปกติ 40-120 วิ; ค้าง = kill + retry (STP 21 ธ.ค. ลดจาก 900)
GEN_RETRIES = int(os.environ.get("GEN_RETRIES", "2"))
GEN_PARALLEL = int(os.environ.get("GEN_PARALLEL", "4"))
MAX_REFUSALS = int(os.environ.get("MAX_REFUSALS", "2"))  # codex ปฏิเสธด้วยเหตุผลเดียวกันครบจำนวนนี้ = หยุด ไม่ retry
MAX_HANGS = int(os.environ.get("MAX_HANGS", "2"))  # ค้าง (timeout) ครบจำนวนนี้ใน 1 run = หยุด gen ที่เหลือ กัน quota รั่ว


def load_handoff(path: Path) -> dict:
    """โหลด handoff JSON จาก pipeline"""
    return json.loads(path.read_text(encoding="utf-8"))


def build_all_prompts(handoff: dict, resume: bool = False) -> list[dict]:
    """อ่าน final prompt ของทุกสินค้าจาก <output_dir>/image-generation.md
    pack ที่ยังไม่มี brief จะได้ entry error=brief_missing (ห้าม gen ด้วย prompt default)
    resume=True: ข้ามรูปที่มีไฟล์ canonical อยู่แล้ว
    """
    all_prompts = []
    for product in handoff.get("products", []):
        item_id = product["item_id"]
        output_dir = Path(product.get("output_dir", ""))
        pj = output_dir / "product.json"
        try:
            pdata = json.loads(pj.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            all_prompts.append({"item_id": item_id, "output_dir": str(output_dir), "error": "product_json_unreadable"})
            continue
        problems = offer_problems(pdata)
        if problems:  # หลักฐาน offer/ลิงก์ไม่ครบ = ห้ามเริ่ม gen (เกณฑ์เดียวกับ qa --require-live)
            all_prompts.append({"item_id": item_id, "output_dir": str(output_dir),
                                "error": "offer_unverified", "problems": [c for c, _ in problems]})
            continue
        brief_md = output_dir / "image-generation.md"
        brief_text = brief_md.read_text(encoding="utf-8") if brief_md.exists() else ""
        prompts = parse_final_prompts(brief_text)
        room_plate = parse_room_plate(brief_text)  # plate ที่ approve ตอน render-brief (relative repo root)
        if len(prompts) < ALBUM_SIZE:
            all_prompts.append({"item_id": item_id, "output_dir": str(output_dir), "error": "brief_missing"})
            continue
        nothing_to_gen = resume and all((gen_dir(output_dir) / n).exists() for n in image_names(output_dir))
        why = "" if nothing_to_gen else words_problem(output_dir)
        if why:  # STP ยังไม่ OK คำ = ห้ามเสีย gen
            all_prompts.append({"item_id": item_id, "output_dir": str(output_dir),
                                "error": "words_not_ok", "problems": [why]})
            continue
        ba = layout_of(output_dir) == BA_V1
        words = approved_words(output_dir)  # บรรทัดเรียงตามลำดับรูป
        for idx, name in enumerate(image_names(output_dir), 1):
            output_path = gen_dir(output_dir) / name
            if resume and output_path.exists():
                continue
            wave_info = _wave_info(output_dir, name) if ba else {}
            all_prompts.append({**wave_info,
                "item_id": item_id,
                "product_name": product.get("name", ""),
                "image_index": idx,
                "prompt": _with_meaning(prompts[name], words[idx - 1] if words else ""),
                "reference_image": str(output_dir / REF_PATH),
                "room_plate": room_plate,
                "output_path": str(output_path),
            })
    return all_prompts


MEANING_TEMPLATE = (
    "MEANING: the picture itself must show this idea (Thai caption, meaning only): \"{words}\". "
    "Do NOT write, draw or render these words or any other text, letters, captions, labels or arrows in the image; "
    "the caption is added later by a separate step. Printing that is physically on the real product stays as in the reference."
)


def _with_meaning(prompt: str, words: str) -> str:
    words = " ".join(words.split()).replace('"', "'")
    return f"{prompt} {MEANING_TEMPLATE.format(words=words)}" if words else prompt


def _wave_info(output_dir: Path, name: str) -> dict:
    """layout ba-v1: โหมดเดิม wave 1 = 2-product/3-in-use (gen จาก ref); wave 2 = 1-problem/4-result (edit จากรูป edit_base);
    gen_mode edit-from-1: wave 1 = 1-problem (ไม่แนบ ref/plate); wave 2 = 2-4 edit จาก 1-problem ขนาน (แนบ ref ด้วย)"""
    try:
        brief = json.loads((output_dir / "brief.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        brief = {}
    if is_edit_from_1(brief):
        if name == EDIT1_FIRST[1]:
            return {"wave": 1, "no_ref": True}
        return {"wave": 2, "base_image": str(gen_dir(output_dir) / EDIT1_BASE_FILE), "attach_ref": True}
    if name not in BA_WAVE2:
        return {"wave": 1}
    base_key = brief.get("edit_base") or "in_use"
    base_file = next((f for k, f, _r, _kw in BA_SHOTS if k == base_key), "3-in-use.png")
    return {"wave": 2, "base_image": str(gen_dir(output_dir) / base_file)}


GEN_PREAMBLE = ("This is a self-contained image call. Do NOT read AGENTS.md rules, rules/, image-generation.md or "
                "any brief file, and do NOT run pipeline.py status/queue. The PROMPT below is the final prompt already "
                "rendered from the pack's image-generation.md: generate immediately. "
                "To save, COPY the file image_gen produced to OUTPUT (cp / file copy); never pass image data or base64 "
                "on a command line or inline in a script (argument list too long loses the image). ")


def _pack_note(output_dir: Path) -> str:
    """บอก path ของ pack ให้ codex (รันที่ -C repo root) กันไปหา image-generation.md เองแล้วหาไม่เจอ"""
    return f" Pack folder: {output_dir}."


_URL_RE = re.compile(r"https?://\S+")
_TOKEN_RE = re.compile(r"\b(?:sk|pk|ghp|gho|xox[a-z])[-_][A-Za-z0-9_\-]{8,}|\b[A-Za-z0-9_\-]{32,}\b|(?i:bearer\s+\S+)")


def redact(text: str) -> str:
    """ตัด link/token ออกจากข้อความที่จะลง log (กัน secret รั่ว)"""
    return _TOKEN_RE.sub("<redacted>", _URL_RE.sub("<link>", text or ""))


def _read_last(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def _tail(text: str, n: int = 400) -> str:
    text = (text or "").strip()
    return text[-n:]


def refusal_key(message: str) -> str:
    """สรุปเหตุผลที่ codex ปฏิเสธให้เทียบกันได้ (ตัด path/ตัวเลข/เว้นวรรค) เพื่อนับว่า 'เหตุผลเดียวกัน' ซ้ำกี่ครั้ง"""
    m = re.sub(r"[`'\"*]", "", message or "")
    m = re.sub(r"\S*/\S*", "<path>", m)
    m = re.sub(r"\d+", "#", m)
    return re.sub(r"\s+", " ", m).strip().lower()[:160]


def _edit_command(output_dir: Path, item: dict) -> list[str]:
    """argv ของ `codex exec` สำหรับรูป wave 2: แนบรูปฐานเป็น -i (ไม่แนบ ref-512), -o แยกต่อรูป กันชนกันตอนรันขนาน"""
    text = (f"{GEN_PREAMBLE}Use image_gen to EDIT the attached image. Send the prompt verbatim, unedited. "
            f"Save to the exact output path. Touch no other files. Reply: OK, or FAIL with the exact reason.{_pack_note(output_dir)}\n\nOUTPUT: {item['output_path']}\n"
            f"PROMPT:\n{item['prompt']}")
    last = gen_dir(output_dir) / f"codex-last-{Path(item['output_path']).stem}.txt"
    images = ["-i", item["base_image"]] + (["-i", item["reference_image"]] if item.get("attach_ref") and item.get("reference_image") else [])
    return ["codex", "exec", "-C", str(Path.cwd()), "-s", "workspace-write", "--ephemeral",
            "-c", "model_reasoning_effort=low", *images, "-o", str(last), text]


def _first_command(output_dir: Path, item: dict) -> list[str]:
    """argv ของ `codex exec` สำหรับ 1-problem (edit-from-1): gen ฉากใหม่จากข้อความ ไม่แนบ ref/plate"""
    text = (f"{GEN_PREAMBLE}Use image_gen to create the image. Send the prompt verbatim, unedited. "
            f"Save to the exact output path. Touch no other files. Reply: OK, or FAIL with the exact reason.{_pack_note(output_dir)}\n\nOUTPUT: {item['output_path']}\n"
            f"PROMPT:\n{item['prompt']}")
    last = gen_dir(output_dir) / f"codex-last-{Path(item['output_path']).stem}.txt"
    return ["codex", "exec", "-C", str(Path.cwd()), "-s", "workspace-write", "--ephemeral",
            "-c", "model_reasoning_effort=low", "-o", str(last), text]


def codex_command(output_dir: Path, items: list[dict]) -> list[str]:
    """argv ของ `codex exec` สำหรับ 1 pack: 01-hero ก่อน แล้ว 02-04 parallel; ref-512 (+ room plate) แนบทุก call"""
    if len(items) == 1 and items[0].get("base_image"):
        return _edit_command(output_dir, items[0])
    if len(items) == 1 and items[0].get("no_ref"):
        return _first_command(output_dir, items[0])
    ref = output_dir / REF_PATH
    plate = next((it.get("room_plate") for it in items if it.get("room_plate")), "")
    plate_note = (f" Also attach the room plate ({plate}) to EVERY call as the environment reference." if plate else "")
    lines = [
        (f"{GEN_PREAMBLE}Use image_gen with the attached reference ({REF_PATH}).{plate_note} Send each prompt verbatim, unedited. "
        f"Save to the exact output path. Touch no other files. Reply per path: OK, or FAIL with the exact reason.{_pack_note(output_dir)}"),
    ]
    for it in items:
        lines += ["", f"OUTPUT: {it['output_path']}", "PROMPT:", it["prompt"]]
    images = ["-i", str(ref)] + (["-i", str(Path.cwd() / plate)] if plate else [])
    # 1 รูปต่อ call (รันขนาน) ต้องมีไฟล์ -o ของตัวเอง: ไฟล์ร่วมชนกัน (codex เปิดไฟล์ไม่ได้) และอ่านเหตุผลล้มไม่ได้
    last_file = (gen_dir(output_dir) / f"codex-last-{Path(items[0]['output_path']).stem}.txt"
                 if len(items) == 1 else gen_dir(output_dir) / "codex-last-message.txt")
    return [
        "codex", "exec", "-C", str(Path.cwd()), "-s", "workspace-write", "--ephemeral",
        "-c", "model_reasoning_effort=low",
        *images, "-o", str(last_file),
        "\n".join(lines),
    ]


def _run_killable(argv: list[str], timeout: int, **_kw) -> subprocess.CompletedProcess:
    """รัน argv ใน process group ของตัวเอง; timeout = kill ทั้งกลุ่มที่เราเริ่มเท่านั้น (ไม่แตะ process อื่น)"""
    proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=True)  # stdin ปิด: codex exec ไม่รอ stdin (เคยค้าง 21 ธ.ค.)
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        out, err = proc.communicate()  # เก็บ output ที่ได้ก่อนถูก kill ไว้ใน exception เพื่อ log สาเหตุ
        exc = subprocess.TimeoutExpired(argv, timeout, output=out, stderr=err)
        raise exc from None
    return subprocess.CompletedProcess(argv, proc.returncode, out, err)


class _HangCounter:
    """นับ timeout ทั้ง run; ครบ limit = หยุดเรียก codex เพิ่ม (thread-safe)"""

    def __init__(self, limit: int):
        self.limit, self.count, self._lock = limit, 0, threading.Lock()

    def add(self) -> None:
        with self._lock:
            self.count += 1

    @property
    def tripped(self) -> bool:
        return self.limit > 0 and self.count >= self.limit


class _RefusalCounter:
    """นับ codex ปฏิเสธด้วยเหตุผลเดียวกัน (ทั้ง run); ครบ limit = หยุดเรียกเพิ่ม ไม่ retry ซ้ำ (thread-safe)"""

    def __init__(self, limit: int):
        self.limit, self.reasons, self._lock = limit, {}, threading.Lock()

    def add(self, key: str) -> int:
        if not key:
            return 0
        with self._lock:
            self.reasons[key] = self.reasons.get(key, 0) + 1
            return self.reasons[key]

    def tripped(self, key: str = "") -> bool:
        with self._lock:
            if key:
                return self.limit > 0 and self.reasons.get(key, 0) >= self.limit
            return self.limit > 0 and any(c >= self.limit for c in self.reasons.values())


def _gen_one(out: Path, item: dict, runner, timeout: int, retries: int, hangs: "_HangCounter | None" = None,
             refusals: "_RefusalCounter | None" = None) -> dict:
    """gen 1 รูป: timeout ต่อครั้ง, retry อัตโนมัติถ้าไม่ได้ไฟล์, log ทุก timeout/retry; ค้างครบ MAX_HANGS = หยุด"""
    target = Path(item["output_path"])
    if item.get("base_image") and not Path(item["base_image"]).exists():
        print(f"[gen] SKIP {target.name}: base image {Path(item['base_image']).name} missing (wave 1 ไม่ผ่าน)", file=sys.stderr)
        return {"output_path": item["output_path"], "exists": target.exists(), "codex_exit": "skipped_no_base",
                "pack_tokens": None, "attempts": 0}
    code, tokens, reason = None, None, ""
    attempt = 0
    last_file = gen_dir(out) / f"codex-last-{target.stem}.txt"
    for attempt in range(1, retries + 2):
        if hangs is not None and hangs.tripped:
            print(f"[gen] STOP {target.name}: codex ค้างครบ {hangs.limit} ครั้ง หยุด gen ที่เหลือ", file=sys.stderr)
            code = "aborted_hangs"
            attempt -= 1
            break
        if refusals is not None and refusals.tripped():
            print(f"[gen] STOP {target.name}: codex ปฏิเสธด้วยเหตุผลเดียวกันครบ {refusals.limit} ครั้ง หยุด gen ที่เหลือ",
                  file=sys.stderr)
            code = "aborted_refusal"
            attempt -= 1
            break
        last_file.unlink(missing_ok=True)  # กันอ่านข้อความเก่าของรอบก่อนเป็นเหตุผลรอบนี้
        err_text = ""
        try:
            proc = runner(codex_command(out, [item]), capture_output=True, text=True, timeout=timeout)
            code = proc.returncode
            tokens = parse_codex_tokens(f"{proc.stdout or ''}\n{proc.stderr or ''}")
            err_text = _as_text(proc.stderr)
        except subprocess.TimeoutExpired as exc:
            code = "TimeoutExpired"
            err_text = _as_text(getattr(exc, "stderr", None)) or _as_text(getattr(exc, "output", None))
            if hangs is not None:
                hangs.add()
            print(f"[gen] TIMEOUT {target.name} attempt {attempt}/{retries + 1} after {timeout}s (killed)", file=sys.stderr)
        except OSError as exc:
            code = type(exc).__name__
            err_text = str(exc)
            print(f"[gen] ERROR {target.name} attempt {attempt}/{retries + 1}: {code}", file=sys.stderr)
        if target.exists():
            reason = ""
            break
        last_msg = _read_last(last_file)
        reason = redact(last_msg)[:600]
        print(f"[gen] FAIL {target.name} attempt {attempt}/{retries + 1} exit={code}\n"
              f"      codex last message: {reason or '(none)'}\n"
              f"      stderr tail: {redact(_tail(err_text)) or '(none)'}", file=sys.stderr)
        if (code != "TimeoutExpired" and last_msg and refusals is not None
                and refusals.add(refusal_key(last_msg)) >= refusals.limit > 0):
            print(f"[gen] STOP {target.name}: เหตุผลเดียวกันครบ {refusals.limit} ครั้ง ไม่ retry", file=sys.stderr)
            code = "aborted_refusal"
            break
        if attempt <= retries:
            print(f"[gen] RETRY {target.name} (attempt {attempt + 1}/{retries + 1})", file=sys.stderr)
    return {"output_path": item["output_path"], "exists": target.exists(), "codex_exit": code,
            "pack_tokens": tokens, "attempts": attempt, "reason": reason}


def _as_text(v) -> str:
    if isinstance(v, bytes):
        return v.decode("utf-8", errors="replace")
    return v if isinstance(v, str) else ""


def run_codex(prompts: list[dict], runner=_run_killable, timeout: int | None = None,
              retries: int | None = None, parallel: int | None = None, edit_timeout: int | None = None) -> list[dict]:
    """gen ทุกรูปแบบขนาน (default 4): codex exec ต่อรูป, timeout ต่อรูป, retry อัตโนมัติ, kill เฉพาะ process ที่เราเริ่ม
    แล้วเช็คไฟล์ที่ได้จริง (ผลเรียงตาม prompts)"""
    timeout = CODEX_TIMEOUT_S if timeout is None else timeout
    retries = GEN_RETRIES if retries is None else retries
    parallel = GEN_PARALLEL if parallel is None else parallel
    edit_timeout = EDIT_TIMEOUT_S if edit_timeout is None else edit_timeout
    jobs: list[tuple[Path, dict]] = []
    for it in prompts:
        if "error" in it:
            continue
        out = Path(str(Path(it["output_path"]).parent.parent))
        gen_dir(out).mkdir(parents=True, exist_ok=True)
        jobs.append((out, it))
    results: list[dict | None] = [None] * len(jobs)
    hangs = _HangCounter(MAX_HANGS)
    refusals = _RefusalCounter(MAX_REFUSALS)
    with ThreadPoolExecutor(max_workers=max(1, parallel)) as pool:
        # wave 1 (หรือ legacy ทั้งหมด) ก่อน แล้วค่อย wave 2: edit ต้องรอรูปฐานเกิดจริง
        for wave in sorted({j[1].get("wave", 1) for j in jobs}):
            idx = [i for i, j in enumerate(jobs) if j[1].get("wave", 1) == wave]
            tmo = edit_timeout if wave > 1 else timeout
            done = pool.map(lambda i, tmo=tmo: _gen_one(jobs[i][0], jobs[i][1], runner, tmo, retries, hangs, refusals), idx)
            for i, r in zip(idx, done):
                results[i] = r
    for r in results:
        add_tokens(r["pack_tokens"])
    return results


def alert_failures(results: list[dict], retries: int | None = None, notify_fn=None) -> list[str]:
    """รูปที่ล้มจนใช้ attempt ครบ (default 3 ครั้ง) -> ntfy 1 ข้อความรวม; คืนชื่อไฟล์ที่ล้ม
    (ไม่ใส่ link/token ในข้อความ)"""
    need = (GEN_RETRIES if retries is None else retries) + 1
    failed = [r for r in results if not r["exists"] and (r.get("attempts", need) >= need or r.get("codex_exit") in ("aborted_hangs", "aborted_refusal"))]
    names = [f"{Path(r['output_path']).parent.parent.name[:28]}/{Path(r['output_path']).name}" for r in failed]
    if names:
        if notify_fn is None:
            from scripts.notify import notify as notify_fn
        notify_fn("STP Picks: gen รูปล้ม", f"{len(names)} รูปล้มครบ {need} ครั้ง: " + ", ".join(names[:6]),
                  tags="warning", priority="high")
    return names


def print_prompts(handoff: dict):
    """แสดง prompt ทั้งหมดสำหรับ manual gen"""
    prompts = [p for p in build_all_prompts(handoff) if "error" not in p]
    for i, p in enumerate(prompts, 1):
        print(f"\n{'='*60}")
        print(f"[{i}/{len(prompts)}] {p['product_name']} — image {p['image_index']}")
        print(f"Reference: {p['reference_image']}")
        print(f"Output:    {p['output_path']}")
        print(f"{'='*60}")
        print(p["prompt"])


def save_gen_log(handoff_path: Path, prompts: list[dict], results: list[dict]):
    """บันทึก image generation log"""
    log_dir = handoff_path.parent
    log_path = log_dir / f"gen-log-{datetime.now(ZoneInfo('Asia/Bangkok')).strftime('%H%M')}.json"
    log_data = {
        "generated_at": datetime.now(ZoneInfo("Asia/Bangkok")).isoformat(),
        "handoff": str(handoff_path),
        "prompt_count": len(prompts),
        "results": results,
    }
    log_path.write_text(json.dumps(log_data, ensure_ascii=False, indent=2), encoding="utf-8")
    return log_path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    import argparse

    parser = argparse.ArgumentParser(description="Generate UGC images from image-generation.md")
    parser.add_argument("--handoff", required=True, help="Path to handoff JSON")
    parser.add_argument("--prompts-only", action="store_true", help="แสดง prompt สำหรับ gen แบบ manual")
    parser.add_argument("--json", action="store_true", help="Output prompt list as JSON")
    parser.add_argument("--run", action="store_true", help="สั่ง codex exec gen รูปทีละ pack (headless)")
    parser.add_argument("--resume", action="store_true", help="Skip images that already exist")
    args = parser.parse_args()

    handoff_path = Path(args.handoff)
    if not handoff_path.exists():
        print(f"Handoff file not found: {handoff_path}", file=sys.stderr)
        sys.exit(1)

    handoff = load_handoff(handoff_path)
    prompts = build_all_prompts(handoff, resume=args.resume)
    missing = [p for p in prompts if "error" in p]
    if missing:
        for m in missing:
            print(f"WARNING: ข้าม {m['output_dir']}: {m['error']} {' '.join(m.get('problems', []))}", file=sys.stderr)

    if args.run:
        results = run_codex(prompts)
        log_path = save_gen_log(handoff_path, prompts, results)
        alert_failures(results)
        print(json.dumps({"results": results, "log": str(log_path)}, ensure_ascii=False, indent=2))
        sys.exit(0 if results and all(r["exists"] for r in results) and not missing else 1)
    elif args.prompts_only:
        print_prompts(handoff)
    else:
        print(json.dumps(prompts, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    from scripts.run_log import run_logged
    run_logged("gen_images", main)
