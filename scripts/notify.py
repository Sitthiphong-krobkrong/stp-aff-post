"""
notify — ส่งแจ้งเตือนเข้ามือถือผ่าน ntfy.sh + fallback macOS notification

Env (.env git-ignored หรือ env จริง): NTFY_TOPIC (ชื่อสุ่มยาว ห้ามเข้า git), NTFY_SERVER (default https://ntfy.sh)
กติกา: ห้ามใส่ token / affiliate link ในข้อความ; ntfy fail ต้องไม่ทำให้ job พัง
"""
from __future__ import annotations

import os
import json
import re
import secrets
import subprocess
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

# ปิดแจ้งเตือนทั้งหมดไว้ก่อน (STP สั่งพัก 2026-12-22) เปิดกลับ: ใส่ NOTIFY_ENABLED=1 ใน .env หรือ env จริง
# ปิดอยู่ = ไม่ส่ง ntfy และไม่ส่ง macOS notification; ข้อความลง output/notify_log.jsonl แทน (job ทำงานเหมือนเดิม)
LOG_PATH = Path("output/notify_log.jsonl")
DEFAULT_SERVER = "https://ntfy.sh"
MAX_ATTACH = 15 * 1024 * 1024  # ntfy.sh จำกัด 15 MB
_OSASCRIPT = 'on run argv\ndisplay notification (item 2 of argv) with title (item 1 of argv)\nend run'
# กันหลุด: token / affiliate link / Shopee short-link
_SECRET_RE = re.compile(r"(EAA[A-Za-z0-9]{20,}|https?://\S*(?:shopee|shp\.ee|s\.shopee)\S*|an_redir\S*)", re.I)


def load_env_value(key: str, env_path: Path = Path(".env")) -> str:
    if os.environ.get(key):
        return os.environ[key].strip()
    try:
        for line in env_path.read_text(encoding="utf-8").splitlines():
            k, sep, v = line.partition("=")
            if sep and k.strip() == key:
                return v.strip().strip("'\"")
    except OSError:
        pass
    return ""


def scrub(text: str) -> str:
    return _SECRET_RE.sub("[redacted]", text)


def new_topic() -> str:
    return "stp-picks-" + secrets.token_urlsafe(24).replace("_", "x")[:40]


def build_request(topic: str, title: str, message: str, *, server: str = DEFAULT_SERVER, tags: str = "",
                  click: str = "", priority: str = "", image: Path | None = None) -> urllib.request.Request:
    params = {"title": scrub(title), "message": scrub(message)}
    if tags:
        params["tags"] = tags
    if click:
        params["click"] = click
    if priority:
        params["priority"] = priority
    body = None
    method = "POST"
    if image is not None:
        params["filename"] = "image" + (image.suffix.lower() if image.suffix.lower() in (".png", ".jpg", ".jpeg") else ".png")
        body = image.read_bytes()
        method = "PUT"
    url = f"{server.rstrip('/')}/{urllib.parse.quote(topic, safe='')}?{urllib.parse.urlencode(params)}"
    return urllib.request.Request(url, data=body if body is not None else b"", method=method)


def send_ntfy(title: str, message: str, *, tags: str = "", click: str = "", priority: str = "",
              image: str | Path | None = None) -> bool:
    topic = load_env_value("NTFY_TOPIC")
    if not topic:
        return False
    server = load_env_value("NTFY_SERVER") or DEFAULT_SERVER
    img = Path(image) if image else None
    if img is not None and not (img.is_file() and img.stat().st_size <= MAX_ATTACH):
        img = None
    try:
        req = build_request(topic, title, message, server=server, tags=tags, click=click, priority=priority, image=img)
        with urllib.request.urlopen(req, timeout=15) as r:  # noqa: S310 (https เท่านั้น)
            return 200 <= r.status < 300
    except Exception:  # noqa: BLE001 - ห้ามบล็อก job
        return False


def notify_mac(title: str, message: str) -> None:
    """osascript — ส่งข้อความเป็น argv กัน script injection"""
    if sys.platform != "darwin":
        return
    try:
        subprocess.run(["osascript", "-e", _OSASCRIPT, title, message], check=False, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        pass


def enabled() -> bool:
    return load_env_value("NOTIFY_ENABLED").lower() in ("1", "true", "on", "yes")


def log_suppressed(title: str, message: str, log_path: Path | None = None) -> None:
    """เก็บข้อความที่ไม่ได้ส่งลง log ในเครื่อง (scrub แล้ว) — ไม่ raise"""
    path = log_path or LOG_PATH
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        rec = {"ts": datetime.now().isoformat(timespec="seconds"), "title": scrub(title), "message": scrub(message)}
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


def notify(title: str, message: str, *, tags: str = "", click: str = "", priority: str = "",
           image: str | Path | None = None) -> None:
    """ntfy ก่อน; ถ้าไม่ได้ตั้งค่า/ส่งไม่ผ่าน fallback macOS — ไม่ raise; ปิดสวิตช์ = log อย่างเดียว"""
    if not enabled():
        log_suppressed(title, message)
        return
    if not send_ntfy(title, message, tags=tags, click=click, priority=priority, image=image):
        notify_mac(scrub(title), scrub(message))


def _init_env(env_path: Path = Path(".env")) -> str:
    """สร้าง NTFY_TOPIC สุ่มลง .env ถ้ายังไม่มี (ไม่ทับของเดิม) คืนชื่อ topic"""
    cur = load_env_value("NTFY_TOPIC", env_path)
    if cur:
        return cur
    topic = new_topic()
    with env_path.open("a", encoding="utf-8") as f:
        f.write(f"\nNTFY_TOPIC={topic}\n")
    try:
        env_path.chmod(0o600)
    except OSError:
        pass
    return topic


def main(argv: list[str] | None = None) -> int:
    cmd = (argv if argv is not None else sys.argv[1:])[:1]
    if cmd == ["init"]:
        print(_init_env())
        return 0
    if cmd == ["test"]:
        ok = send_ntfy("STP Picks", "ทดสอบแจ้งเตือน ntfy สำเร็จ", tags="white_check_mark")
        print("sent" if ok else "FAILED (ตรวจ NTFY_TOPIC / เน็ต)")
        return 0 if ok else 1
    print("usage: python3 scripts/notify.py init|test")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
