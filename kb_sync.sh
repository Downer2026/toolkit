#!/usr/bin/env bash
# 把 notes/ 与 logs/ 同步进知识库仓库 Downer2026/kb 并推送。
# 用法: bash tools/kb_sync.sh ["提交说明"]
set -uo pipefail
cd "$(dirname "$0")/.."
REPO="$PWD"
KB_DIR="${KB_DIR:-/tmp/kb}"
export GIT_SSH_COMMAND="ssh -i $REPO/.ssh/id_ed25519_tart -p 443 -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=$REPO/.ssh/known_hosts -o ConnectTimeout=15"

if [ ! -d "$KB_DIR/.git" ]; then
  rm -rf "$KB_DIR"
  git clone -q ssh://git@ssh.github.com:443/Downer2026/kb.git "$KB_DIR" || { echo "clone failed"; exit 1; }
else
  git -C "$KB_DIR" pull -q --rebase || true
fi

mkdir -p "$KB_DIR/logs" "$KB_DIR/notes"
cp -f "$REPO"/notes/*.md "$KB_DIR/notes/" 2>/dev/null || true
cp -f "$REPO"/notes/immunefi_programs.json "$KB_DIR/notes/" 2>/dev/null || true
cp -f "$REPO"/logs/*.md "$KB_DIR/logs/" 2>/dev/null || true
cp -f "$REPO"/notes/STATE.md "$KB_DIR/state.md" 2>/dev/null || true

cd "$KB_DIR"
git config user.name "蛋挞" >/dev/null
git config user.email "downer2026@163.com" >/dev/null
if [ -z "$(git status --porcelain)" ]; then
  echo "no changes"
  exit 0
fi
git add -A
git commit -qm "${1:-sync: notes & logs $(date -u +%FT%TZ)}"
git push -q origin main && echo "kb synced: $(git log --oneline -1)"
