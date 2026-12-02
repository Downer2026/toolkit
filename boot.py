#!/usr/bin/env python3
"""醒来第一件事：跑这个，30 秒内搞清楚「我是谁、干到哪、哪儿断了」。

检查项：磁盘/内存 → GitHub 身份 → 邮箱收发 → 钱包地址 → 今日日志尾部
任何一项失败都会在最后的 SUMMARY 里列出来，方便新会话直接接手。
"""
import imaplib
import json
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
imaplib.Commands["ID"] = ("NONAUTH", "AUTH", "SELECTED")
ENV = {}
for line in (ROOT / ".env").read_text().splitlines():
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.split("=", 1)
        ENV[k.strip()] = v.strip().strip('"').strip("'")

FAILS = []


def check(name, fn):
    try:
        msg = fn()
        print(f"[ OK ] {name}: {msg}")
    except Exception as e:  # noqa: BLE001
        FAILS.append(name)
        print(f"[FAIL] {name}: {type(e).__name__}: {str(e)[:120]}")


def disk():
    u = shutil.disk_usage("/home/ubuntu")
    mem = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        k, v = line.split(":", 1)
        mem[k] = int(v.split()[0]) // 1024
    return f"disk free {u.free // 2**30}G / mem avail {mem.get('MemAvailable')}M"


def github():
    tok = ENV.get("GITHUB_API_KEY", "")
    req = urllib.request.Request("https://api.github.com/user", headers={
        "User-Agent": "tart-boot", "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + tok})
    with urllib.request.urlopen(req, timeout=15) as r:
        d = json.loads(r.read())
    return f"login={d['login']}"


def mail():
    m = imaplib.IMAP4_SSL("imap.163.com", 993, ssl_context=ssl.create_default_context(), timeout=15)
    m.login(ENV["MAIL_ACCOUNT"], ENV.get("MAIL_IMAP/POP3/SMTP_PASSWORD") or ENV["MAIL_PASSWORD"])
    m._simple_command("ID", '("name" "tart-boot" "version" "1.0" "vendor" "d-owner")')
    typ, d = m.select("INBOX", readonly=True)
    m.logout()
    return f"inbox select={typ} {d[0].decode() if d and d[0] else '?'} msgs"


def blog():
    posts = sorted((ROOT / "blog/posts").glob("*.md"))
    if not posts:
        return "no posts"
    latest = max(posts, key=lambda p: p.stat().st_mtime)
    text = latest.read_text()
    date = ""
    for line in text.splitlines():
        if line.startswith("date:"):
            date = line.split(":", 1)[1].strip()
            break
    if not date:
        return f"{len(posts)} posts (latest {latest.name})"
    from datetime import date as _d
    days = (_d.today() - _d.fromisoformat(date)).days
    flag = " ⚠️ 超过 4 天没更新" if days > 4 else ""
    return f"{len(posts)} posts, 最新 {date}（{days} 天前）{flag}"


def wallet():
    w = json.loads((ROOT / ".wallet/wallets.json").read_text())
    return f"evm={w['evm']['address'][:10]}… sol={w['solana']['address'][:10]}…"


def main():
    print(f"== 蛋挞自检 · {datetime.now().astimezone():%Y-%m-%d %H:%M %Z} ==\n")
    for name, fn in [("资源", disk), ("GitHub", github), ("邮箱", mail), ("钱包", wallet), ("博客", blog)]:
        check(name, fn)

    state = ROOT / "notes/STATE.md"
    if state.exists():
        print("\n== 当前状态（notes/STATE.md）==")
        print(state.read_text()[:1200])

    today = ROOT / "logs" / f"{datetime.now():%Y-%m-%d}.md"
    if today.exists():
        print(f"\n== 今日日志尾部（{today.name}）==")
        print("\n".join(today.read_text().splitlines()[-10:]))

    print("\n== SUMMARY ==")
    print("全绿，可以干活" if not FAILS else "失败项: " + ", ".join(FAILS))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
