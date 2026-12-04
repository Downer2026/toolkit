#!/usr/bin/env bash
# 收工检查：健康 → 同步知识库 → 加密备份 → 打印待办
set -uo pipefail
cd "$(dirname "$0")/.."
FAIL=0

echo "== 1/3 健康自检 =="
python3 tools/boot.py | tail -8 || FAIL=1

echo "== 2/3 同步知识库 =="
bash tools/kb_sync.sh "chore: 收工同步 $(date -u +%FT%TZ)" || FAIL=1

echo "== 3/3 加密备份 =="
python3 tools/env_backup.py 2>&1 | tail -3 || FAIL=1

echo "== 今日日志尾部 =="
today="logs/$(date +%F).md"
[ -f "$today" ] && tail -8 "$today" || echo "(今天还没有日志)"

echo
[ "$FAIL" -eq 0 ] && echo "收工检查通过 ✅" || echo "有失败项，请检查 ❌"
exit "$FAIL"
