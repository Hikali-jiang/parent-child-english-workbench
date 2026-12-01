#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 references/场景主题索引.md（语料变更后重跑即可）。"""
import csv
import pathlib
from collections import Counter, defaultdict

BASE = pathlib.Path(__file__).resolve().parent.parent
rows = list(csv.DictReader(open(BASE / "assets" / "corpus.csv", encoding="utf-8-sig")))

by_scene = defaultdict(list)
for r in rows:
    by_scene[r["scene"]].append(r)
ordered = sorted(by_scene.items(), key=lambda kv: (-len(kv[1]), kv[0]))

out = ["# 场景索引（%d 个，按语料量降序）\n" % len(by_scene),
       "> 检索命令：`python3 scripts/query_corpus.py --scene <场景名>`\n",
       "| 场景 | 句数 | 年龄档 | 主题 | 来源 |",
       "|---|---|---|---|---|"]
for scene, rs in ordered:
    ages = "/".join(sorted({r["age_band"] for r in rs}))
    tags = "/".join(sorted({t.strip() for r in rs for t in r["theme_tags"].split(",")}))
    books = sorted({r["source"].split("（")[0] for r in rs})
    book = "/".join(b for b in books if "篇" in b) or "飞书"
    out.append(f"| {scene} | {len(rs)} | {ages} | {tags} | {book} |")

theme_count = Counter()
for r in rows:
    for t in r["theme_tags"].split(","):
        theme_count[t.strip()] += 1
out.append("\n## 主题标签（%d 个，检索用英文）\n" % len(theme_count))
out.append("| 标签 | 语料量 |")
out.append("|---|---|")
for k, v in theme_count.most_common():
    out.append(f"| `{k}` | {v} |")

(BASE / "references" / "场景主题索引.md").write_text("\n".join(out), encoding="utf-8")
print("场景", len(by_scene), "主题", len(theme_count))
