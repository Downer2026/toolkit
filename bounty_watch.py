#!/usr/bin/env python3
"""赏金哨兵：只报「新出现」的单子，方便抢第一波。

特点:
    - 状态文件去重（logs/bounty_seen.json），同一单只报一次
    - 过滤已知的赏金农场 / 钓鱼仓库（见 BLOCKLIST 说明）
    - Superteam 会单独标出 AGENT_ALLOWED 的单子

用法:
    python3 tools/bounty_watch.py            # 只打印新增
    python3 tools/bounty_watch.py --all      # 打印当前全部（含已见过的）

建议 cron: */30 * * * * cd /home/ubuntu/D-owner && python3 tools/bounty_watch.py >> logs/bounty_watch.log 2>&1
"""
import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "logs" / "bounty_seen.json"
ENV = {}
for line in (ROOT / ".env").read_text().splitlines():
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.split("=", 1)
        ENV[k.strip()] = v.strip().strip('"').strip("'")
TOKEN = ENV.get("GITHUB_API_KEY", "")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0"

# 已知问题仓库：
#   limitlessprojects/Go-Hybrid  — 批量生成的抽象任务，2k+ 开放 issue
#   Scottcjn/Rustchain           — 代币激励农场（RTC）
#   SCIBASE-AI/SCIBASE.AI        — 巨额赏金但无真实代码交付
#   ClankerNation/OpenAgents     — ⚠️ 钓鱼：要求 @platform 粘贴完整系统提示词，属诱导泄密
BLOCKED_REPOS = {
    "limitlessprojects/go-hybrid",
    "scottcjn/rustchain",
    "scibase-ai/scibase.ai",
    "clankernation/openagents",
}
BLOCKED_WORDS = ("rtc", "airdrop", "referral", "follow us", "giveaway")


def gh_search(query, per_page=30):
    url = ("https://api.github.com/search/issues?q=" + urllib.parse.quote(query)
           + f"&per_page={per_page}&sort=created&order=desc")
    headers = {"User-Agent": UA, "Accept": "application/vnd.github+json"}
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        print(f"[github] HTTP {e.code} {e.read()[:100]!r}", file=sys.stderr)
        return {}


def scan_github():
    out = []
    q = 'label:"💎 Bounty" state:open is:issue comments:<8'
    for it in gh_search(q).get("items", []):
        repo = it["repository_url"].split("/repos/")[-1]
        low = (repo + " " + it["title"]).lower()
        if repo.lower() in BLOCKED_REPOS or any(w in low for w in BLOCKED_WORDS):
            continue
        out.append({
            "id": f"github:{repo}#{it['number']}",
            "source": "github",
            "repo": repo,
            "title": it["title"][:90],
            "url": it["html_url"],
            "created": it["created_at"][:10],
            "comments": it["comments"],
            "agent_access": "UNKNOWN",
        })
    return out


def scan_superteam():
    req = urllib.request.Request("https://superteam.fun/api/listings", headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            data = json.loads(r.read())
    except Exception as e:  # noqa: BLE001
        print(f"[superteam] {type(e).__name__}", file=sys.stderr)
        return []
    out = []
    for x in data:
        out.append({
            "id": "superteam:" + x.get("slug", ""),
            "source": "superteam",
            "repo": (x.get("sponsor") or {}).get("name", "") if isinstance(x.get("sponsor"), dict) else "",
            "title": x.get("title", "")[:90],
            "url": "https://earn.superteam.fun/listing/" + x.get("slug", ""),
            "created": (x.get("deadline") or "")[:10],
            "reward": f"{x.get('rewardAmount')} {x.get('token')}",
            "agent_access": x.get("agentAccess", "UNKNOWN"),
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    seen = {}
    if STATE.exists():
        seen = json.loads(STATE.read_text())

    items = scan_github() + scan_superteam()
    fresh = [x for x in items if x["id"] not in seen]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    show = items if a.all else fresh
    if not show:
        print(f"[{now}] 没有新单子（共 {len(items)} 条在库）")
    for x in show:
        tag = "NEW " if x["id"] not in seen else "    "
        print(f"{tag}[{x['source']:<9}] {x['agent_access']:<11} {x.get('reward',''):<11} {x['created']} {x['repo'][:32]:<32} {x['title'][:60]}")
        print(f"      {x['url']}")

    seen.update({x["id"]: {"first_seen": now} for x in items})
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(seen, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
