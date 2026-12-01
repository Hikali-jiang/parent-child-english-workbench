#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""场景质量体检：把「名字像半截话」或「句数少得可疑」的场景挑出来。

    python3 audit_scene_quality.py

为什么需要它：网盘书的 PDF 抽文本会把一句中英对照折成两行，中文的后半截
若短、纯中文、没标点，就会被 parse_disk 当成新场景。2026-12-02 修掉了 5 个
（牙膏/线/床/擦干/露洗掉），但那是逐个核对出来的，不是规则找出来的——
同类碎片只要多带两三句内容，就不会落进「0-1 句」这个筛子。

所以这个脚本不判断对错，只按「可疑度」排序供人核：
  1. 句数 ≤ 3                    —— 一个正常场景不该只有一两句
  2. 名字像半截话（见 guess）
  3. 名字里带句末标点 / 感叹号     —— 场景名不会是「们！」

核完的处理办法：
  · 若是折行碎片 → 往 parse_disk.TAIL_FRAGMENTS 加一组，重跑 build_corpus
  · 若是真场景但句子少 → 留着，进「补句项目」补内容
"""
import csv
import re
import pathlib
from collections import Counter

BASE = pathlib.Path(__file__).parent
CORPUS = BASE / "亲子口语语料库.csv"

# 场景名里的可疑特征。「的」开头、「过来」「不好」结尾、「了」「呢」「吧」收尾，
# 都是中文句子被切断后剩下的样子；正经场景名很少这样（「真脏，抬起下巴，
# 我给你搓搓」这种长标题是例外，所以还要配合句数一起看）。
SUSPECT_HEAD = re.compile(r"^(的|了|是|在|把|就|还|又|也|都)")
SUSPECT_TAIL = re.compile(r"(的|了|呢|吧|吗|过来|不好|啦|着)$")
SENTENCE_END = re.compile(r"[。！？!?，,；;]$")


def guess(name):
    hits = []
    if SUSPECT_HEAD.search(name):
        hits.append("像后半截")
    if SUSPECT_TAIL.search(name):
        hits.append("尾巴是虚词")
    if SENTENCE_END.search(name):
        hits.append("带句末标点")
    return hits


def main():
    rows = list(csv.DictReader(open(CORPUS, encoding="utf-8-sig")))
    by_scene = {}
    for r in rows:
        by_scene.setdefault(r["scene"], []).append(r)

    total = len(by_scene)
    print(f"语料 {len(rows)} 行 / {total} 个场景")
    print(f"句数分布：", end="")
    dist = Counter()
    for sc, rs in by_scene.items():
        n = len(rs)
        dist["1-3 句" if n <= 3 else ("4-10 句" if n <= 10 else "11 句以上")] += 1
    print("  ".join(f"{k} {v}" for k, v in dist.items()))

    suspects = []
    for sc, rs in by_scene.items():
        reasons = guess(sc)
        if len(rs) <= 3:
            reasons.insert(0, f"只有 {len(rs)} 句")
        if reasons:
            suspects.append((len(rs), sc, reasons, rs))

    suspects.sort()
    print(f"\n可疑场景 {len(suspects)} 个（按句数升序，句少的先看）：\n")
    for n, sc, reasons, rs in suspects:
        print(f"[{n:3d} 句] {sc}   ← {'、'.join(reasons)}")
        for r in rs[:3]:
            print(f"         · {r['en_sentence'][:62]}")
        if len(rs) > 3:
            print(f"         · …（共 {n} 句）")

    print("\n判读顺序：先看句子内容是不是另一个场景的（折行碎片），")
    print("再看是不是真场景只是句子少（那就进补句项目补内容，别删）。")


if __name__ == "__main__":
    main()
