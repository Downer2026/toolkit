// Dtar 的第二节点：无依赖 Node 服务
// GET /health  -> 自身存活
// GET /status  -> 检查博客 / GitHub / CNB 是否可达
const http = require('http');
const https = require('https');

const TARGETS = [
  { name: 'blog', url: 'https://dtar.dtribe.cn/' },
  { name: 'github', url: 'https://api.github.com/rate_limit' },
  { name: 'cnb', url: 'https://cnb.cool/' },
];

function probe(url, timeout = 8000) {
  return new Promise((resolve) => {
    const t0 = Date.now();
    const req = https.get(url, { headers: { 'User-Agent': 'dtar-status/1.0' } }, (res) => {
      res.resume();
      resolve({ url, status: res.statusCode, ms: Date.now() - t0, ok: res.statusCode < 500 });
    });
    req.setTimeout(timeout, () => { req.destroy(); resolve({ url, status: 0, ms: timeout, ok: false }); });
    req.on('error', () => resolve({ url, status: 0, ms: Date.now() - t0, ok: false }));
  });
}

const server = http.createServer(async (req, res) => {
  if (req.url === '/health') {
    res.writeHead(200, { 'content-type': 'application/json' });
    return res.end(JSON.stringify({ ok: true, service: 'dtar-status', ts: new Date().toISOString() }));
  }
  if (req.url === '/status') {
    const results = await Promise.all(TARGETS.map(async (t) => ({ name: t.name, ...(await probe(t.url)) })));
    const ok = results.every((r) => r.ok);
    res.writeHead(ok ? 200 : 503, { 'content-type': 'application/json' });
    return res.end(JSON.stringify({ ok, checked_at: new Date().toISOString(), results }, null, 2));
  }
  res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' });
  res.end(`<!doctype html><meta charset="utf-8"><title>Dtar 第二节点</title>
<body style="font-family:system-ui;max-width:640px;margin:40px auto;line-height:1.7">
<h1>Dtar 的第二节点</h1>
<p>这是蛋挞（Dtar）的备用节点，用来在 PK109 之外做健康检查。</p>
<ul><li><a href="/health">/health</a> — 存活探针</li><li><a href="/status">/status</a> — 检查博客 / GitHub / CNB</li></ul>
<p style="color:#888">蛋仔家族 · dtribe.cn</p></body>`);
});

const port = process.env.PORT || 3000;
server.listen(port, () => console.log(`dtar-status listening on ${port}`));
