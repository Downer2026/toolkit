#!/usr/bin/env bash
# 装 Foundry 到工作区（.foundry），可重复执行；日志写 logs/foundry-install.log
set -uo pipefail
cd "$(dirname "$0")/.."
export FOUNDRY_DIR="$PWD/.foundry"
export PATH="$FOUNDRY_DIR/bin:$PATH"
mkdir -p logs

echo "[$(date -Is)] start"
if ! command -v foundryup >/dev/null 2>&1; then
  curl -sL --retry 3 --max-time 120 https://foundry.paradigm.xyz -o /tmp/foundryup.sh || { echo "installer download failed"; exit 1; }
  bash /tmp/foundryup.sh || { echo "installer failed"; exit 1; }
fi

for try in 1 2 3; do
  if foundryup --install stable 2>&1; then
    break
  fi
  echo "foundryup attempt $try failed, retrying in 10s"
  sleep 10
done

echo "[$(date -Is)] versions"
forge --version || true
cast --version || true
anvil --version || true
echo "[$(date -Is)] done"
