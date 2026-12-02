#!/usr/bin/env python3
"""Probe each provider in a DSH model-pool config with a minimal chat completion.

Usage: python3 tools/test_model_pool.py <config.json> [--timeout 20]
Keys are read from the config and never printed. Exit 0 if at least one model answers.
"""
import json, sys, time, urllib.request, urllib.error

def probe(m, timeout):
    body = json.dumps({
        "model": m["id"],
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 8, "temperature": 0,
    }).encode()
    req = urllib.request.Request(m["url"], data=body, method="POST", headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer " + m["apiKey"],
    })
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode())
        ms = int((time.time() - t0) * 1000)
        text = ""
        try:
            text = data["choices"][0]["message"].get("content") or ""
        except Exception:
            pass
        return True, f"HTTP 200 · {ms}ms · reply={text[:40]!r}"
    except urllib.error.HTTPError as e:
        ms = int((time.time() - t0) * 1000)
        snippet = e.read()[:200].decode("utf-8", "replace").replace("\n", " ")
        return False, f"HTTP {e.code} · {ms}ms · {snippet}"
    except Exception as e:
        ms = int((time.time() - t0) * 1000)
        return False, f"ERR {type(e).__name__} · {ms}ms · {e}"

def main():
    cfg_path = sys.argv[1]
    timeout = 20
    if "--timeout" in sys.argv:
        timeout = int(sys.argv[sys.argv.index("--timeout") + 1])
    cfg = json.load(open(cfg_path))
    models = sorted(cfg.get("models", []), key=lambda m: m.get("priority", 99))
    ok = 0
    for m in models:
        good, detail = probe(m, timeout)
        ok += good
        print(f"[{'PASS' if good else 'FAIL'}] {m['id']:<32} {m.get('vendor',''):<16} {detail}")
    print(f"\n{ok}/{len(models)} reachable")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
