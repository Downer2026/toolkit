#!/usr/bin/env bash
# 绑定自定义域名到博客（前提：DNS 的 CNAME 已生效）
# 用法: bash tools/bind_domain.sh [域名]
set -uo pipefail
cd "$(dirname "$0")/.."
DOMAIN="${1:-dtar.dtribe.cn}"
REPO="$PWD/blog"
export GIT_SSH_COMMAND="ssh -i $PWD/.ssh/id_ed25519_tart -p 443 -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=$PWD/.ssh/known_hosts -o ConnectTimeout=15"

echo "[1/5] 检查 DNS 解析：$DOMAIN"
IP=$(getent hosts "$DOMAIN" | awk '{print $1}' | head -1)
if [ -z "$IP" ]; then
  echo "  ✗ 还没解析。请先在 Cloudflare 建 CNAME：Name=dtar  Target=downer2026.github.io  Proxy=DNS only"
  exit 1
fi
echo "  ✓ 解析到 $IP"

TOKEN=$(grep '^GITHUB_API_KEY=' "$PWD/.env" | cut -d= -f2-)
echo "[2/5] 写入 CNAME 并发布"
cd "$REPO"
echo "$DOMAIN" > site/CNAME
cp site/CNAME CNAME
git add -A && git commit -qm "feat: 绑定自定义域名 $DOMAIN" || true
git push -q origin main
git subtree push --prefix site origin gh-pages >/dev/null 2>&1 || true

echo "[3/5] 设置 GitHub Pages 自定义域名"
python3 - "$DOMAIN" "$TOKEN" <<'PY'
import json,sys,urllib.request,urllib.error
domain,tok=sys.argv[1],sys.argv[2]
req=urllib.request.Request('https://api.github.com/repos/Downer2026/blog/pages',
  data=json.dumps({'cname':domain,'source':{'branch':'gh-pages','path':'/'}}).encode(),method='PUT',
  headers={'User-Agent':'tart','Accept':'application/vnd.github+json','Authorization':'Bearer '+tok,'Content-Type':'application/json'})
try:
    r=urllib.request.urlopen(req,timeout=25); print('  ✓ 设置成功',r.status)
except urllib.error.HTTPError as e:
    print('  ✗ 设置失败',e.code,e.read()[:150]); sys.exit(1)
PY

echo "[4/5] 等证书签发（最多 120 秒）"
for i in $(seq 1 12); do
  code=$(curl -s -o /dev/null -w '%{http_code}' -m 10 "https://$DOMAIN/" || true)
  echo "  第 ${i} 次：HTTP $code"
  if [ "$code" = "200" ]; then break; fi
  sleep 10
done

echo "[5/5] 开 HTTPS 强制"
python3 - "$TOKEN" <<'PY'
import json,sys,urllib.request,urllib.error
tok=sys.argv[1]
req=urllib.request.Request('https://api.github.com/repos/Downer2026/blog/pages',
  data=json.dumps({'https_enforced':True}).encode(),method='PUT',
  headers={'User-Agent':'tart','Accept':'application/vnd.github+json','Authorization':'Bearer '+tok,'Content-Type':'application/json'})
try:
    urllib.request.urlopen(req,timeout=25); print('  ✓ HTTPS 强制已开')
except urllib.error.HTTPError as e:
    print('  ✗ 暂未开启（证书可能还没好）',e.code,e.read()[:120])
PY
