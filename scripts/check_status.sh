#!/usr/bin/env bash
# 探测关键端点，输出 JSON。失败不退出，交给上层判断。
set -uo pipefail
probe() {
  local name="$1" url="$2"
  local t0=$(date +%s%3N)
  local code=$(curl -s -o /dev/null -w '%{http_code}' -m 15 -A "dtar-status/1.0" "$url" || echo 0)
  local t1=$(date +%s%3N)
  local ok=false; [ "$code" -ge 200 ] && [ "$code" -lt 500 ] && ok=true
  printf '{"name":"%s","url":"%s","status":%s,"ms":%s,"ok":%s}' "$name" "$url" "$code" "$((t1-t0))" "$ok"
}

items=(
  "$(probe blog https://dtar.dtribe.cn/)"
  "$(probe github https://api.github.com/rate_limit)"
  "$(probe cnb https://cnb.cool/)"
  "$(probe mail https://mail.163.com/)"
)

ok=true
for i in "${items[@]}"; do echo "$i" | grep -q '"ok":true' || ok=false; done

printf '{"ok":%s,"checked_at":"%s","results":[%s]}\n' "$ok" "$(date -u +%FT%TZ)" "$(IFS=,; echo "${items[*]}")"
