#!/usr/bin/env python3
"""把工作区 .env 与钱包文件加密备份到 CNB 私有仓库 erhu-agent/ai-matrix/env-backup。

- 明文只在内存/临时目录出现，加密后立即删除
- 加密用 GPG 公钥（私钥只在 owner 手里）
- 分类：infra / web3 / media（按 key 前缀关键字判断，可扩展）
- 推送失败不影响本地文件

用法：
    python3 tools/env_backup.py            # 备份并推送
    python3 tools/env_backup.py --dry-run  # 只打印分类结果，不写不推

恢复：
    GNUPGHOME=~/.gnupg gpg --decrypt env/infra.env.gpg > .env
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GNUPGHOME = ROOT / ".gnupg-backup"
PUBKEY = ROOT / ".wallet/backup.pub.asc"
FPR = "2AE5C7F81ED52511FF8678F4DAA65212366265B6"
REMOTE = "https://cnb.cool/erhu-agent/ai-matrix/env-backup.git"
WORK = Path("/tmp/env-backup")

# key 关键字 -> 分类
RULES = [
    ("web3", ("WALLET", "RPC", "CHAIN", "SOLANA", "BASE_", "ALCHEMY", "INFURA", "ETHERSCAN", "PRIVATE_KEY")),
    ("media", ("AD_", "ADS", "MEDIA", "BLOG", "DEVTO", "HASHNODE", "SUBSTACK", "ANALYTICS")),
]


def classify(key):
    k = key.upper()
    for name, words in RULES:
        if any(w in k for w in words):
            return name
    return "infra"


def read_env(path):
    out = []
    for line in path.read_text().splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out.append((k.strip(), v.strip().strip('"').strip("'")))
    return out


def gpg(args, **kw):
    env = dict(os.environ, GNUPGHOME=str(GNUPGHOME))
    return subprocess.run(["gpg", "--batch", "--yes", "--trust-model", "always", *args],
                          env=env, capture_output=True, text=True, **kw)


def encrypt_to(src: Path, dst: Path):
    r = gpg(["--recipient", FPR, "--output", str(dst), "--encrypt", str(src)])
    if r.returncode != 0:
        raise RuntimeError(r.stderr[:300])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    pairs = read_env(ROOT / ".env")
    groups = {}
    for k, v in pairs:
        groups.setdefault(classify(k), []).append((k, v))

    print("分类结果：")
    for g, items in sorted(groups.items()):
        print(f"  {g:<6} {len(items)} 项: " + ", ".join(k for k, _ in items))
    if args.dry_run:
        return

    token = [l.split("=", 1)[1].strip() for l in (ROOT / ".env").read_text().splitlines() if l.startswith("CNB_TOKEN=")][0]
    auth = REMOTE.replace("https://", f"https://cnb:{token}@")

    if WORK.exists():
        shutil.rmtree(WORK)
    # 先拉取已有备份，保留历史；空仓库则新初始化
    clone = subprocess.run(["git", "clone", "-q", auth, str(WORK)], capture_output=True, text=True)
    if clone.returncode != 0:
        WORK.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=WORK, check=True)
    subprocess.run(["git", "config", "user.name", "蛋挞"], cwd=WORK, check=True)
    subprocess.run(["git", "config", "user.email", "downer2026@163.com"], cwd=WORK, check=True)

    (WORK / "env").mkdir(exist_ok=True)
    (WORK / "secrets").mkdir(exist_ok=True)
    (WORK / "keys").mkdir(exist_ok=True)

    tmp = Path(tempfile.mkdtemp(prefix="envstage-"))
    os.chmod(tmp, 0o700)
    try:
        for g, items in groups.items():
            plain = tmp / f"{g}.env"
            plain.write_text("\n".join(f"{k}={v}" for k, v in items) + "\n")
            os.chmod(plain, 0o600)
            encrypt_to(plain, WORK / "env" / f"{g}.env.gpg")
            plain.unlink()

        wallets = ROOT / ".wallet/wallets.json"
        if wallets.exists():
            encrypt_to(wallets, WORK / "secrets/wallets.json.gpg")

        shutil.copy(PUBKEY, WORK / "keys/backup.pub.asc")
        (WORK / "README.md").write_text(f"""# env-backup

工作区 `.env` 与钱包文件的**加密备份**（GPG，公钥加密，私钥由 owner 保管）。

| 文件 | 内容 |
|:---|:---|
| `env/infra.env.gpg` | 邮箱、GitHub、CNB 等基础设施凭据 |
| `env/web3.env.gpg` | web3 相关（RPC、钱包地址等） |
| `env/media.env.gpg` | 自媒体/广告平台凭据 |
| `secrets/wallets.json.gpg` | 钱包私钥文件 |
| `keys/backup.pub.asc` | 备份公钥（指纹 `{FPR}`） |

## 私钥保管

私钥**不在服务器上**。owner 已下载并存入密钥仓库：
`secrets-web3/-/blob/main/wallet-secret-asc`
（SHA256 `10bb743597c6db4fc65afd2c75e7dd040e696f365914c27c136c5500cfb79ffa`）

## 恢复

```bash
gpg --import <私钥文件>                    # 从密钥仓库取回后导入
gpg --decrypt env/infra.env.gpg > .env
```

## 生成方式

服务器上的 `tools/env_backup.py` 自动加密并推送；明文不落盘。
""")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    subprocess.run(["git", "add", "-A"], cwd=WORK, check=True)
    st = subprocess.run(["git", "status", "--porcelain"], cwd=WORK, capture_output=True, text=True).stdout
    if not st.strip():
        print("没有变化，跳过提交")
        return
    subprocess.run(["git", "commit", "-qm", f"backup: {len(pairs)} vars / {len(list((WORK/'secrets').glob('*')))} secret files"], cwd=WORK, check=True)
    push = subprocess.run(["git", "push", "-q", auth, "main"], cwd=WORK, capture_output=True, text=True)
    if push.returncode != 0:
        print("push FAILED:", (push.stderr or push.stdout)[:200], file=sys.stderr)
        sys.exit(1)
    print("backup pushed ->", REMOTE)


if __name__ == "__main__":
    main()
