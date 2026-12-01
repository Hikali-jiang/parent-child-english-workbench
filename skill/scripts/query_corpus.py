#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""语料检索器：按场景 / 主题 / 年龄 从语料库取候选句，按话轮分组输出。

用法：
  python3 query_corpus.py --scene 吃饭
  python3 query_corpus.py --scene 剪指甲 --age 24-36m --limit 8
  python3 query_corpus.py --theme "bath, body" --age 0-12m
  python3 query_corpus.py --list scenes
  python3 query_corpus.py --list themes
  python3 query_corpus.py --scene 吃饭 --json

设计要点：
1. 场景模糊匹配：先精确，再互相包含，再丢弃「(小月龄)」等后缀重试。
2. 年龄档兜底：目标档命中不足 min_rows 时，自动拉相邻档补足，并在输出里标注来源档。
   根因是飞书源页只标「0–12 个月」和「约12–36 个月」两档，12-24m 天然薄。
3. 只输出语料，不做改写。改写和组 5 句由 SKILL.md 的指令层完成。
"""
import argparse
import csv
import json
import os
import pathlib
import re
import sys

AGE_ORDER = ["0-12m", "12-24m", "24-36m", "3-6y"]
TURN_ORDER = ["接住情境", "给选择", "动作指令", "回应示范", "收尾鼓励"]

HERE = pathlib.Path(__file__).resolve().parent


def find_corpus() -> pathlib.Path:
    cands = [
        os.environ.get("PCW_CORPUS", ""),
        str(HERE.parent / "assets" / "corpus.csv"),
        str(HERE / "corpus.csv"),
        "/Users/linyun/WorkBuddy/2026-12-01-18-00-21/work/亲子口语语料库.csv",
    ]
    for c in cands:
        if c and pathlib.Path(c).exists():
            return pathlib.Path(c)
    sys.exit("找不到语料库 corpus.csv。用 PCW_CORPUS=<路径> 指定。")


def load():
    p = find_corpus()
    with open(p, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def norm(s: str) -> str:
    return re.sub(r"[\s（）()【】\[\]·、,，。.!?？!]+", "", (s or "")).lower()


def strip_suffix(s: str) -> str:
    return re.sub(r"[（(](小月龄|1|2|3|爬行期|玩具篇)[）)]", "", s).strip()


def match_scene(rows, scene: str):
    """三级匹配：精确 → 互相包含 → 去后缀后互相包含。"""
    tgt = norm(scene)
    if not tgt:
        return []
    scenes = {r["scene"] for r in rows}
    # 1 精确
    hit = [s for s in scenes if norm(s) == tgt]
    # 2 互相包含（≥1 个字）
    if not hit:
        hit = [s for s in scenes if tgt in norm(s) or norm(s) in tgt]
    # 3 去后缀
    if not hit:
        hit = [s for s in scenes
               if norm(strip_suffix(s)) and
               (tgt in norm(strip_suffix(s)) or norm(strip_suffix(s)) in tgt)]
    keep = set(hit)
    return [r for r in rows if r["scene"] in keep], hit


def match_theme(rows, theme: str):
    tags = [t.strip().lower() for t in re.split(r"[,，]", theme) if t.strip()]
    out = [r for r in rows
           if any(t in [x.strip().lower() for x in r["theme_tags"].split(",")] for t in tags)]
    return out


def age_filter(rows, age: str, min_rows: int):
    """目标档优先；数量不足或话轮不全时按相邻档补足。

    为什么看话轮：组 5 句要求五类话轮各有一句。实测「吃饭 + 3-6y」只有
    接住情境/给选择/动作指令三类，回应示范和收尾鼓励为空——只按数量判断
    会放过这种残缺结果，导致组不出 5 句。
    """
    if not age:
        return rows, "未限年龄"
    if age not in AGE_ORDER:
        return rows, f"未知年龄档 {age}，已忽略"
    exact = [r for r in rows if r["age_band"] == age]

    def complete(rs):
        have = {r["turn_type"] for r in rs}
        return len(set(TURN_ORDER) - have) == 0 and len(rs) >= min_rows

    picked = list(exact)
    used = [age] if exact else []
    if complete(picked):
        return picked, age

    i = AGE_ORDER.index(age)
    order = []
    for d in range(1, len(AGE_ORDER)):
        for j in (i - d, i + d):
            if 0 <= j < len(AGE_ORDER):
                order.append(AGE_ORDER[j])
    for band in order:
        if complete(picked):
            break
        add = [r for r in rows if r["age_band"] == band]
        if add:
            picked.extend(add)
            used.append(band)

    missing = sorted(set(TURN_ORDER) - {r["turn_type"] for r in exact})
    why = []
    if len(exact) < min_rows:
        why.append(f"仅 {len(exact)} 句")
    if missing:
        why.append("缺 " + "/".join(missing))
    note = " + ".join(used)
    if why:
        note += f"（{age} {'，'.join(why)}，已用相邻档补足）"
    return picked, note


def group(rows):
    g = {t: [] for t in TURN_ORDER}
    for r in rows:
        g.setdefault(r["turn_type"], []).append(r)
    return {k: v for k, v in g.items() if v}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="")
    ap.add_argument("--theme", default="")
    ap.add_argument("--age", default="")
    ap.add_argument("--turn", default="")
    ap.add_argument("--limit", type=int, default=6, help="每个话轮最多输出几条")
    ap.add_argument("--min-rows", type=int, default=8, help="目标年龄档低于此数则用相邻档补足")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--list", choices=["scenes", "themes", "ages"], default="")
    a = ap.parse_args()

    rows = load()

    if a.list == "ages":
        from collections import Counter
        for k, v in Counter(r["age_band"] for r in rows).most_common():
            print(f"{k:8s} {v:5d}")
        return
    if a.list == "themes":
        from collections import Counter
        c = Counter()
        for r in rows:
            for t in r["theme_tags"].split(","):
                c[t.strip()] += 1
        for k, v in c.most_common():
            print(f"{v:5d}  {k}")
        return
    if a.list == "scenes":
        from collections import Counter
        c = Counter(r["scene"] for r in rows)
        for k, v in c.most_common():
            bands = sorted({r["age_band"] for r in rows if r["scene"] == k})
            print(f"{v:5d}  {k:24s} {'/'.join(bands)}")
        return

    subset, label = rows, "全部语料"
    if a.scene:
        subset, hit = match_scene(rows, a.scene)
        if not subset:
            print(f"场景「{a.scene}」无命中。可用 --list scenes 查全部场景。", file=sys.stderr)
            sys.exit(2)
        label = "场景 " + "、".join(sorted(hit))
    if a.theme:
        t = match_theme(subset, a.theme)
        if not t:
            print(f"主题「{a.theme}」在{label}内无命中。可去掉 --scene 单独用主题检索。", file=sys.stderr)
            sys.exit(2)
        subset = t
        label += f" / 主题 {a.theme}"
    subset, age_note = age_filter(subset, a.age, a.min_rows)
    if a.turn:
        subset = [r for r in subset if r["turn_type"] == a.turn]

    # 同句去重，保留第一条
    seen, uniq = set(), []
    for r in subset:
        k = re.sub(r"[^a-z0-9]", "", r["en_sentence"].lower())
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    subset = uniq

    g = group(subset)

    if a.json:
        print(json.dumps({
            "label": label, "age": age_note, "total": len(subset),
            "by_turn": {k: v[: a.limit] for k, v in g.items()},
        }, ensure_ascii=False, indent=2))
        return

    print(f"# {label}")
    print(f"# 年龄：{age_note}    命中 {len(subset)} 句")
    for t in TURN_ORDER:
        if t not in g:
            continue
        print(f"\n## {t}  ({len(g[t])} 句，显示前 {min(a.limit, len(g[t]))})")
        for r in g[t][: a.limit]:
            print(f"[{r['id']}] {r['en_sentence']}")
            if r["cn_intent"]:
                print(f"      {r['cn_intent']}")
            print(f"      └ {r['age_band']} | {r['theme_tags']} | {r['source']}"
                  + (f" | 🔊{r['audio_token']}" if r["audio_token"] else ""))


if __name__ == "__main__":
    main()
