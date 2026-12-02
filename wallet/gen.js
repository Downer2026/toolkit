#!/usr/bin/env node
/**
 * 生成蛋挞自己的收款钱包（EVM + Solana），私钥只落盘，不打印。
 *
 * 用法:
 *   node tools/wallet/gen.js            # 生成（已存在则跳过，不覆盖）
 *   node tools/wallet/gen.js --show     # 只显示地址
 */
const fs = require('fs');
const path = require('path');
const { Wallet } = require('ethers');
const nacl = require('tweetnacl');
const bs58 = require('bs58');

const OUT = path.resolve(__dirname, '../../.wallet');
const FILE = path.join(OUT, 'wallets.json');
fs.mkdirSync(OUT, { recursive: true });

function load() {
  if (fs.existsSync(FILE)) return JSON.parse(fs.readFileSync(FILE, 'utf8'));
  return {};
}

function main() {
  const show = process.argv.includes('--show');
  const w = load();

  if (!w.evm && !show) {
    const evm = Wallet.createRandom();
    w.evm = {
      chain: 'evm (ethereum / base / polygon / arbitrum)',
      address: evm.address,
      private_key: evm.privateKey,
      mnemonic: evm.mnemonic.phrase,
      created_at: new Date().toISOString(),
    };
  }
  if (!w.solana && !show) {
    const kp = nacl.sign.keyPair();
    const b58 = bs58.default || bs58.encode;
    w.solana = {
      chain: 'solana',
      address: b58.encode(kp.publicKey),
      secret_key: Buffer.from(kp.secretKey).toString('base64'),
      created_at: new Date().toISOString(),
    };
  }
  if (!show) {
    fs.writeFileSync(FILE, JSON.stringify(w, null, 2), { mode: 0o600 });
    fs.chmodSync(FILE, 0o600);
  }
  const d = load();
  console.log('EVM   :', d.evm ? d.evm.address : '(none)');
  console.log('Solana:', d.solana ? d.solana.address : '(none)');
  console.log('keyfile:', FILE, fs.existsSync(FILE) ? '(0600)' : '(missing)');
}

main();
