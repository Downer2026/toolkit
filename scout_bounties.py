#!/usr/bin/env python3
"""赏金侦察：把当前开放的赏金任务拉到本地，过滤掉明显不可做的。

用法:
    python3 tools/scout_bounties.py                # 默认扫 GitHub + Superteam
    python3 tools/scout_bounties.py --json out.json
    python3 tools/scout_bounties.py --github-only

数据源:
    GitHub 搜索 API  : label:"💎 Bounty" 的开放 issue（匿名 60 次/小时）
    Superteam Earn   : https://superteam.fun/api/listings

过滤规则（宁可错杀，不浪费工时）:
    - 仓库名带 bounty / 标题像代币农场（RTC、points、airdrop、farm）→ 丢弃
    - Superteam 里 agentAccess == HUMAN_ONLY → 只列出不投递（AI 代投违规）
"""
import argparse
import datetime as dt
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"

# 明显是赏金农场 / 代币激励的仓库或标题特征
FARM_REPO = ("bounty", "bounties")
FARM_WORDS = ("rtc", "points", "airdrop", "testnet", "farm", "referral", "follow us")


def _get(url, accept="application/json"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode())


def github_bounties(limit=30):
    q = 'label:"💎 Bounty" state:open type:issue'
    url = ("https://api.github.com/search/issues?q=" + urllib.parse.quote(q)
           + f"&per_page={min(limit * 3, 100)}&sort=updated&order=desc")
    try:
        data = _get(url)
    except urllib.error.HTTPError as e:
        print(f"[github] HTTP {e.code}（多半是匿名配额用尽，等一小时）", file=sys.stderr)
        return []
    items = []
    for it in data.get("items", []):
        repo = it["repository_url"].split("/repos/")[-1]
        title = it["title"]
        low = (repo + " " + title).lower()
        if any(w in repo.lower() for w in FARM_REPO):
            continue
        if any(w in low for w in FARM_WORDS):
            continue
        items.append({
            "source": "github",
            "repo": repo,
            "title": title,
            "url": it["html_url"],
            "updated": it["updated_at"][:10],
            "comments": it["comments"],
            "labels": [l["name"] for l in it["labels"]][:4],
            "agent_access": "UNKNOWN",
        })
        if len(items) >= limit:
            break
    return items


def superteam_listings():
    try:
        data = _get("https://superteam.fun/api/listings")
    except Exception as e:  # noqa: BLE001 - 侦察脚本，网络失败不致命
        print(f"[superteam] {type(e).__name__}: {e}", file=sys.stderr)
        return []
    out = []
    for x in data:
        out.append({
            "source": "superteam",
            "repo": (x.get("sponsor") or {}).get("name", "") if isinstance(x.get("sponsor"), dict) else "",
            "title": x.get("title", "")[:80],
            "url": "https://earn.superteam.fun/listing/" + x.get("slug", ""),
            "updated": (x.get("deadline") or "")[:10],
            "comments": 0,
            "reward": f"{x.get('rewardAmount')} {x.get('token')}",
            "agent_access": x.get("agentAccess", "UNKNOWN"),
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=25)
    ap.add_argument("--json")
    ap.add_argument("--github-only", action="store_true")
    args = ap.parse_args()

    rows = github_bounties(args.limit)
    if not args.github_only:
        rows += superteam_listings()

    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"# 赏金侦察 · {now} · {len(rows)} 条\n")
    for r in rows:
        extra = r.get("reward", "") or ""
        print(f"[{r['source']:<9}] {r['agent_access']:<11} {r['updated']}  {r['repo'][:38]:<38} {extra:<12} {r['title'][:60]}")
        print(f"            {r['url']}")

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"scanned_at": now, "items": rows}, f, ensure_ascii=False, indent=2)
        print(f"\n已保存 {args.json}")


if __name__ == "__main__":
    main()
