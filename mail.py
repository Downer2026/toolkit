#!/usr/bin/env python3
"""邮箱小工具：163 的 IMAP 需要先发 ID 命令，否则 SELECT 会报 Unsafe Login。

用法:
    python3 tools/mail.py list            # 最近 10 封
    python3 tools/mail.py read <num>      # 读第 num 封（从 list 里的序号）
    python3 tools/mail.py send --to x@y --subject hi --body "内容"

凭据只从 .env 读：
    MAIL_ACCOUNT, MAIL_IMAP/POP3/SMTP_PASSWORD
"""
import argparse
import email
import imaplib
import smtplib
import ssl
import sys
from email.header import decode_header, make_header
from email.mime.text import MIMEText
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = {}
for line in (ROOT / ".env").read_text().splitlines():
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.split("=", 1)
        ENV[k.strip()] = v.strip().strip('"').strip("'")

USER = ENV["MAIL_ACCOUNT"]
PASS = ENV.get("MAIL_IMAP/POP3/SMTP_PASSWORD") or ENV["MAIL_PASSWORD"]
IMAP_HOST, SMTP_HOST = "imap.163.com", "smtp.163.com"

imaplib.Commands["ID"] = ("NONAUTH", "AUTH", "SELECTED")


def connect():
    m = imaplib.IMAP4_SSL(IMAP_HOST, 993, ssl_context=ssl.create_default_context(), timeout=25)
    m.login(USER, PASS)
    # 163 反垃圾：不发 ID 就 SELECT 会得到 "Unsafe Login"
    m._simple_command("ID", '("name" "tart-mail" "version" "1.0" "vendor" "d-owner")')
    m.select("INBOX", readonly=True)
    return m


def hdr(msg, name):
    val = msg.get(name, "")
    try:
        return str(make_header(decode_header(val)))
    except Exception:  # noqa: BLE001
        return val


def cmd_list(limit):
    m = connect()
    _, data = m.search(None, "ALL")
    ids = data[0].split() if data and data[0] else []
    print(f"{len(ids)} 封，最近 {min(limit, len(ids))} 封：\n")
    for n, i in enumerate(reversed(ids[-limit:]), 1):
        _, d = m.fetch(i, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
        msg = email.message_from_bytes(d[0][1])
        print(f"[{n}] uid={i.decode()} {hdr(msg,'Date')[:31]}")
        print(f"    from: {hdr(msg,'From')[:60]}")
        print(f"    subj: {hdr(msg,'Subject')[:70]}")
    m.logout()


def cmd_read(n):
    m = connect()
    _, data = m.search(None, "ALL")
    ids = data[0].split() if data and data[0] else []
    if not ids:
        print("收件箱是空的"); return
    i = ids[-int(n)]
    _, d = m.fetch(i, "(RFC822)")
    msg = email.message_from_bytes(d[0][1])
    print(f"From: {hdr(msg,'From')}\nTo: {hdr(msg,'To')}\nDate: {hdr(msg,'Date')}\nSubject: {hdr(msg,'Subject')}\n")
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                body = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "ignore")
                break
    else:
        body = msg.get_payload(decode=True).decode(msg.get_content_charset() or "utf-8", "ignore")
    print(body[:4000])
    m.logout()


def cmd_send(to, subject, body):
    msg = MIMEText(body, "plain", "utf-8")
    msg["From"] = USER
    msg["To"] = to
    msg["Subject"] = subject
    with smtplib.SMTP_SSL(SMTP_HOST, 465, context=ssl.create_default_context(), timeout=25) as s:
        s.login(USER, PASS)
        s.send_message(msg)
    print(f"sent -> {to}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.add_argument("--limit", type=int, default=10)
    p = sub.add_parser("read"); p.add_argument("n", type=int)
    p = sub.add_parser("send")
    p.add_argument("--to", required=True); p.add_argument("--subject", required=True); p.add_argument("--body", required=True)
    a = ap.parse_args()
    if a.cmd == "list":
        cmd_list(a.limit)
    elif a.cmd == "read":
        cmd_read(a.n)
    else:
        cmd_send(a.to, a.subject, a.body)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        print(f"ERROR {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
