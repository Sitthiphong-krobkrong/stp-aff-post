"""
secret_scan — ตรวจ secret ก่อน commit / ใน CI (repo เป็น public)
ไม่พึ่ง binary ภายนอก; ใช้ regex เฉพาะ stack นี้ (FB / Shopee / ntfy / generic)

Usage:
    python3 scripts/secret_scan.py --staged        # pre-commit: เฉพาะไฟล์ที่ stage
    python3 scripts/secret_scan.py --tree          # ทุกไฟล์ที่ git track (CI)
    python3 scripts/secret_scan.py --history       # ทุก commit (รายงานเท่านั้น ไม่แก้ history)
    python3 scripts/secret_scan.py --paths a b     # ระบุไฟล์

Allowlist บรรทัด: ใส่ `# secret-scan: ignore` ท้ายบรรทัดนั้น
exit 1 เมื่อเจอ; output แสดงเฉพาะ rule + ไฟล์:บรรทัด + ค่าที่ mask (ไม่พิมพ์ secret เต็ม)
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

IGNORE_MARK = "secret-scan: ignore"
MAX_FILE_BYTES = 2_000_000
SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".ttf", ".pdf", ".ico", ".zip", ".db"}
# ไฟล์ที่ต้องไม่ถูก track เด็ดขาด (ชื่อไฟล์เอง = ความเสี่ยง)
FORBIDDEN_PATHS = re.compile(r"(^|/)(\.env|\.shopee_session\.json|local\.toml|[^/]+\.key|[^/]+\.pem)$")
ALLOWED_PATHS = {".env.example"}

RULES: list[tuple[str, re.Pattern]] = [
    # Facebook / Meta access token (user/page): EAA... ยาว
    ("fb-access-token", re.compile(r"\bEAA[A-Za-z0-9]{40,}\b")),
    ("fb-app-secret-assign", re.compile(r"(?i)\b(FB_APP_SECRET|APP_SECRET|FB_PAGE_TOKEN|FB_USER_TOKEN|FB_ACCESS_TOKEN)\b\s*[=:]\s*['\"]?([A-Za-z0-9_\-]{20,})")),
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{50,}\b")),
    ("anthropic-key", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}")),
    ("openai-key", re.compile(r"\bsk-(proj-)?[A-Za-z0-9_\-]{32,}")),
    ("slack-token", re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}")),
    # Shopee session cookie ที่ export มา (SPC_EC / SPC_ST ค่ายาว)
    ("shopee-cookie", re.compile(r"\bSPC_(EC|ST|U|F)\b[\"'\s:=,]+(value[\"'\s:=]+)?[\"']?[A-Za-z0-9+/=._\-]{24,}")),
    ("cookie-header", re.compile(r"(?i)\bcookie\s*:\s*[^\n]*\b(SPC_|c_user=|xs=)[^\n]{20,}")),
    ("fb-session-cookie", re.compile(r"\b(c_user|xs)=[A-Za-z0-9%:_\-]{12,}")),
    # ntfy topic ที่เป็น secret ของ STP ไม่ควรโผล่ใน URL เต็มใน repo public (ตรวจแบบกว้าง: query token)
    ("url-token-param", re.compile(r"(?i)[?&](access_token|token|app_secret|client_secret)=[A-Za-z0-9_\-|.]{20,}")),
    ("generic-secret-assign", re.compile(r"(?i)\b[A-Z0-9_]*(SECRET|PASSWORD|API_KEY|PRIVATE_KEY)[A-Z0-9_]*\b\s*[=:]\s*['\"]([A-Za-z0-9_\-/+=]{24,})['\"]")),
]
PLACEHOLDER = re.compile(r"(?i)(xxx|your[_-]|example|placeholder|changeme|<[^>]+>|\.\.\.|dummy|fake|test)")


@dataclass(frozen=True)
class Finding:
    rule: str
    where: str
    line: int
    masked: str


def _mask(s: str) -> str:
    return s[:4] + "…" + f"({len(s)} chars)" if len(s) > 8 else "***"


def scan_text(text: str, where: str = "<text>") -> list[Finding]:
    out: list[Finding] = []
    for no, line in enumerate(text.splitlines(), 1):
        if IGNORE_MARK in line or len(line) > 5000:
            continue
        for rule, rx in RULES:
            m = rx.search(line)
            if not m:
                continue
            if PLACEHOLDER.search(m.group(0)):
                continue
            out.append(Finding(rule, where, no, _mask(m.group(0))))
            break  # หนึ่ง finding ต่อบรรทัด
    return out


def scan_path_name(path: str) -> list[Finding]:
    if path in ALLOWED_PATHS or Path(path).name in ALLOWED_PATHS:
        return []
    if FORBIDDEN_PATHS.search(path):
        return [Finding("forbidden-file", path, 0, Path(path).name)]
    return []


def scan_file(path: Path, display: str | None = None) -> list[Finding]:
    name = display or str(path)
    found = scan_path_name(name)
    if path.suffix.lower() in SKIP_SUFFIXES or not path.is_file() or path.stat().st_size > MAX_FILE_BYTES:
        return found
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return found
    return found + scan_text(text, name)


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True, encoding="utf-8", errors="replace").stdout


def scan_history() -> list[Finding]:
    """ไล่ทุก commit (เฉพาะบรรทัดที่เพิ่ม) — รายงานเท่านั้น"""
    out: list[Finding] = []
    seen: set[tuple[str, str, str]] = set()
    log = _git("log", "--all", "-p", "--no-color", "--format=@@COMMIT %H", "--no-ext-diff", "-U0")
    commit = file = ""
    for line in log.splitlines():
        if line.startswith("@@COMMIT "):
            commit = line.split()[1][:10]
        elif line.startswith("+++ b/"):
            file = line[6:]
            for f in scan_path_name(file):
                key = (f.rule, file, "")
                if key not in seen:
                    seen.add(key)
                    out.append(Finding(f.rule, f"{commit}:{file}", 0, f.masked))
        elif line.startswith("+") and not line.startswith("+++"):
            for f in scan_text(line[1:], f"{commit}:{file}"):
                key = (f.rule, file, f.masked)
                if key not in seen:
                    seen.add(key)
                    out.append(f)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--staged", action="store_true")
    g.add_argument("--tree", action="store_true")
    g.add_argument("--history", action="store_true")
    g.add_argument("--paths", nargs="+")
    a = ap.parse_args(argv)

    if a.history:
        findings = scan_history()
    else:
        if a.staged:
            names = _git("diff", "--cached", "--name-only", "--diff-filter=ACMR").splitlines()
        elif a.tree:
            names = _git("ls-files").splitlines()
        else:
            names = a.paths
        findings = [f for n in names for f in scan_file(Path(n), n)]

    for f in findings:
        loc = f"{f.where}:{f.line}" if f.line else f.where
        print(f"[secret-scan] {f.rule}: {loc}  {f.masked}")
    if findings:
        print(f"[secret-scan] พบ {len(findings)} จุด -- ห้าม commit/push; ถ้าเป็นค่าตัวอย่างใส่ '# {IGNORE_MARK}' ท้ายบรรทัด", file=sys.stderr)
        return 1
    print("[secret-scan] clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
