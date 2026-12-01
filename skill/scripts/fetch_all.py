#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""批量拉取飞书 70 页正文并缓存为 JSON。断点续跑：已存在的跳过。"""
import json
import pathlib
import subprocess
import sys
import time

BASE = pathlib.Path(__file__).parent
CACHE = BASE / "cache"
CACHE.mkdir(exist_ok=True)

CATS = [
    ("nodes_scenes.json", "场景"),
    ("nodes_general.json", "通用互动"),
    ("nodes_sss.json", "SSS儿歌"),
]

def main():
    items = []
    for fn, cat in CATS:
        d = json.load(open(BASE / fn))
        for n in d["data"]["nodes"]:
            items.append((n["node_token"], n["title"], cat))

    print(f"total {len(items)} pages", flush=True)
    ok = fail = skip = 0
    for i, (tok, title, cat) in enumerate(items, 1):
        out = CACHE / f"{tok}.json"
        if out.exists() and out.stat().st_size > 100:
            skip += 1
            continue
        try:
            r = subprocess.run(
                ["lark-cli", "docs", "+fetch", "--doc", tok, "--as", "user",
                 "--scope", "full", "--doc-format", "markdown"],
                capture_output=True, text=True, timeout=90,
            )
            if r.returncode != 0 or not r.stdout.strip():
                print(f"[FAIL] {i}/{len(items)} {title}: rc={r.returncode} {r.stderr[:100]}", flush=True)
                fail += 1
                continue
            data = json.loads(r.stdout)
            if not data.get("ok"):
                print(f"[FAIL] {i}/{len(items)} {title}: {str(data)[:150]}", flush=True)
                fail += 1
                continue
            out.write_text(json.dumps({"title": title, "category": cat, "ok": True,
                                       "content": data["data"]["document"]["content"]},
                                      ensure_ascii=False))
            ok += 1
            if i % 10 == 0:
                print(f"progress {i}/{len(items)} ok={ok} fail={fail} skip={skip}", flush=True)
            time.sleep(0.15)
        except Exception as e:
            print(f"[ERR] {i}/{len(items)} {title}: {e}", flush=True)
            fail += 1
    print(f"DONE ok={ok} fail={fail} skip={skip}", flush=True)

if __name__ == "__main__":
    main()
