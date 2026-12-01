#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""组句器：按五轮结构从语料库拼出一组 5 句，确定性输出。

    python3 scripts/compose.py --scene 吃饭 --age 3-6y
    python3 scripts/compose.py --scene 洗香香 --age 24-36m --variant 2
    python3 scripts/compose.py --theme bath --age 3-6y
    python3 scripts/compose.py --scene 吃饭 --json

为什么要有这个脚本：让模型「自己挑 5 句」结果不可复现，且容易五句全落在一个话轮里。
这里把「检索 → 分轮 → 打分 → 取最优」固化成代码，模型只负责最后一道中文意图改写
和语法瑕疵修补。

取句阶梯（上一级有货就不往下走）：
  1. 同场景 + 同话轮
  2. 同主题跨场景 + 同话轮
  3. assets/fallback.csv 兜底（技能自带，非语料库内容）
"""
import argparse
import csv
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
BASE = HERE.parent
CORPUS = BASE / "assets" / "corpus.csv"
FALLBACK = BASE / "assets" / "fallback.csv"

TURN_ORDER = ["接住情境", "给选择", "动作指令", "回应示范", "收尾鼓励"]
AGE_ORDER = ["0-12m", "12-24m", "24-36m", "3-6y"]
TERM_CN = re.compile(r"[。！？!?…”\"'）)】」』~～]$")
TERM_EN = re.compile(r"[.!?…”\"'）)】]$")

# 场景名关键词 → 兜底组（场景优先于主题标签，避免「剪指甲」因为 hygiene 标签落到 bath 组，
# 结果拿到一句「Look at all the bubbles!」）
GROUP_BY_SCENE = [
    (("剪指甲", "梳头", "理发", "擦鼻子", "涂保湿", "剪头发"), "grooming"),
    (("洗", "泡", "刷牙", "洗脸"), "bath"),
    (("饭", "吃", "喝", "喂", "奶", "点心"), "mealtime"),
    (("睡", "晚安", "午觉", "闹觉", "哄睡", "起床"), "sleep"),
    (("穿", "衣", "鞋", "袜"), "dressing"),
    (("出门", "推车", "安全座椅", "超市", "地铁", "公交", "火车", "餐厅", "公园"), "outdoor"),
    (("玩", "玩具", "游戏", "绘本"), "play"),
    (("病", "药", "医院", "打针", "疫苗", "疼", "鼻涕", "咳嗽", "发烧", "嗝"), "health"),
    (("哭", "生气", "怕", "情绪", "难过"), "emotion"),
]

# 主题标签 → 兜底组
GROUP_BY_TAG = [
    (("food", "mealtime", "snack", "feeding", "drink"), "mealtime"),
    (("bath", "hygiene", "teeth", "grooming"), "bath"),
    (("sleep", "bedtime", "nap"), "sleep"),
    (("dressing", "self-care"), "dressing"),
    (("outdoor", "transport", "shopping", "safety"), "outdoor"),
    (("play", "toys", "peekaboo", "movement"), "play"),
    (("health", "medical", "medicine", "symptoms", "comfort"), "health"),
    (("emotion", "regulation", "disagreement", "agreement"), "emotion"),
]


def load(path):
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def norm(s):
    return re.sub(r"[\s（）()【】\[\]·、,，。.!?？!]+", "", (s or "")).lower()


def strip_suffix(s):
    return re.sub(r"[（(](小月龄|1|2|3|爬行期|玩具篇)[）)]", "", s).strip()


def match_scene(rows, scene):
    tgt = norm(scene)
    scenes = {r["scene"] for r in rows}
    hit = [s for s in scenes if norm(s) == tgt]
    if not hit:
        hit = [s for s in scenes if tgt and (tgt in norm(s) or norm(s) in tgt)]
    if not hit:
        hit = [s for s in scenes if norm(strip_suffix(s)) and tgt and
               (tgt in norm(strip_suffix(s)) or norm(strip_suffix(s)) in tgt)]
    keep = set(hit)
    return [r for r in rows if r["scene"] in keep], sorted(hit)


def group_for(tags: str, scene: str) -> str:
    for keys, g in GROUP_BY_SCENE:
        if any(k in scene for k in keys):
            return g
    flat = {t.strip() for t in tags.split(",")}
    for keys, g in GROUP_BY_TAG:
        if flat & set(keys):
            return g
    return "generic"


def score(r, age, prefer_audio=True):
    s = 0
    if r.get("_src") == "corpus":
        if age and r["age_band"] == age:
            s += 3
        elif age and abs(AGE_ORDER.index(r["age_band"]) - AGE_ORDER.index(age)) == 1:
            s += 1
        words = len(r["en_sentence"].split())
        if words <= 10:
            s += 2
        elif words <= 14:
            s += 1
        else:
            s -= 2
        if TERM_CN.search(r["cn_intent"].strip()):
            s += 1
        if r["audio_token"] and prefer_audio:
            s += 1
        if "/" in r["en_sentence"]:
            s -= 1          # mommy/daddy 这种斜杠写法优先度降低
        if "  " in r["en_sentence"]:
            s -= 1
    else:
        s -= 1              # 兜底句一律排在语料句之后
    return s


def pick(cands, age, variant):
    if not cands:
        return None
    ranked = sorted(cands, key=lambda r: (-score(r, age), r["en_sentence"]))
    top = ranked[:min(6, len(ranked))]
    return top[variant % len(top)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="")
    ap.add_argument("--theme", default="")
    ap.add_argument("--age", default="")
    ap.add_argument("--variant", type=int, default=0, help="换一组用，0/1/2…")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if not (a.scene or a.theme):
        sys.exit("至少给 --scene 或 --theme 之一")

    corpus = load(CORPUS)
    fb = load(FALLBACK)
    for r in corpus:
        r["_src"] = "corpus"
    for r in fb:
        r["_src"] = "fallback"
        r["age_band"] = ""
        r["audio_token"] = ""
        r["source"] = "技能兜底句库"

    if a.age and a.age not in AGE_ORDER:
        sys.exit(f"--age 只能是 {'/'.join(AGE_ORDER)}")

    scene_rows, hit = [], []
    if a.scene:
        scene_rows, hit = match_scene(corpus, a.scene)
        if not scene_rows:
            sys.exit(f"场景「{a.scene}」无命中，先跑 --list scenes 查真实场景名")

    tags = ""
    if scene_rows:
        ts = []
        for r in scene_rows:
            for t in r["theme_tags"].split(","):
                t = t.strip()
                if t and t not in ts:
                    ts.append(t)
        tags = ", ".join(ts)
    if a.theme:
        tags = a.theme if not tags else tags

    theme_keys = [t.strip().lower() for t in re.split(r"[,，]", tags) if t.strip()]
    if a.theme:
        theme_keys = [t.strip().lower() for t in re.split(r"[,，]", a.theme) if t.strip()]

    theme_rows = [r for r in corpus
                  if set(theme_keys) & {t.strip().lower() for t in r["theme_tags"].split(",")}]

    base_pool = scene_rows or theme_rows
    grp = group_for(tags, (hit[0] if hit else a.scene))

    out, notes = [], []
    for turn in TURN_ORDER:
        lvl, cands = "", []
        # 「回应示范 / 收尾鼓励」是套话轮次，句子里不该出现别场景的道具
        # （洗澡场景里冒出「牙齿刷得更干净了」就很怪）。所以这两轮的顺序是
        # 同场景 → 兜底句库 → 同主题跨场景，而 1-3 轮才优先跨场景找内容。
        formulaic = turn in ("回应示范", "收尾鼓励")

        def pick_fallback():
            c = [r for r in fb if r["turn_type"] == turn and r["group"] == grp]
            if not c:
                c = [r for r in fb if r["turn_type"] == turn and r["group"] == "generic"]
            return c

        c_same = [r for r in scene_rows if r["turn_type"] == turn]
        c_theme = [r for r in theme_rows if r["turn_type"] == turn]
        if c_same:
            lvl, cands = "同场景", c_same
        elif formulaic and pick_fallback():
            lvl, cands = "兜底句库", pick_fallback()
        elif c_theme:
            lvl, cands = "同主题跨场景", c_theme
        elif pick_fallback():
            lvl, cands = "兜底句库", pick_fallback()
        chosen = pick(cands, a.age, a.variant)
        if not chosen:
            notes.append(f"{turn} 无任何候选，需要人工处理")
            continue
        out.append({
            "turn_type": turn,
            "en_sentence": chosen["en_sentence"],
            "cn_intent": chosen.get("cn_intent", ""),
            "age_band": chosen["age_band"],
            "source": chosen["source"],
            "audio_token": chosen["audio_token"],
            "level": lvl,
            "id": chosen.get("id", ""),
        })
        if lvl == "兜底句库":
            notes.append(f"{turn} 用了技能兜底句（语料库该场景/主题下没有这一轮）")

    payload = {
        "scene": "、".join(hit) if hit else "",
        "age": a.age or "不限",
        "theme": tags,
        "rows": out,
        "notes": notes,
    }

    if a.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    print(f"**今天场景：{'、'.join(hit) if hit else a.scene or a.theme} ｜ 年龄：{a.age or '不限'}**\n")
    print("| # | 话轮 | 英文 | 中文意图 |")
    print("|---|---|---|---|")
    for i, r in enumerate(out, 1):
        print(f"| {i} | {r['turn_type']} | {r['en_sentence']} | {r['cn_intent']} |")
    print()
    print("取句来源：" + "；".join(
        f"{r['turn_type']}={r['level']}" + (f"({r['id']})" if r["id"] else "")
        for r in out))
    for n in notes:
        print("⚠ " + n)


if __name__ == "__main__":
    main()
