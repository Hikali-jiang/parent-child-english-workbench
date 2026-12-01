#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段 1 主脚本：把飞书 70 页 + 网盘 12 本书合成《亲子口语语料库.csv》。

字段严格按《阶段0-边界契约》契约 4：
  id, scene, age_band, cn_intent, en_sentence, turn_type, theme_tags, source, audio_token

turn_type 按契约 5 的 5 类话轮做规则映射，优先级见 classify_turn()。
去重策略：页内去重已在 parse_lark 完成；跨源（网盘 vs 飞书）重复句丢弃网盘侧，
          飞书各页之间不去重（同一句在不同场景反复出现是库的原有结构）。
"""
import csv
import json
import pathlib
import re

import parse_lark
import parse_disk

BASE = pathlib.Path(__file__).parent
OUT = BASE / "亲子口语语料库.csv"
TPR = BASE / "tpr.csv"   # build_tpr.py 生成
SUPPLEMENT = BASE / "supplement.csv"   # 人工补句，见 load_supplement()

# ── 网盘 12 本书 → 主题标签 ────────────────────────────────
BOOK_THEME = {
    "问候篇": "greeting, social",
    "洗嗽篇": "bath, hygiene, morning-routine",
    "拉撒篇": "diaper, potty",
    "睡觉篇": "sleep, bedtime",
    "吃穿篇": "food, dressing, mealtime",
    "生病篇": "health, symptoms, comfort",
    "节日篇": "festival, culture, family",
    "外出篇": "outdoor, transport, shopping",
    "玩乐篇": "play, toys, outdoor",
    "教育篇": "behavior, emotion, rules",
    "学习篇": "study, focus, literacy",
    "其他篇": "daily, emotion, comfort",
}

# 网盘书无年龄元数据：默认对齐目标人群 3-6y，仅把强低龄场景回落到 0-12m
DISK_AGE_OVERRIDE = {
    "换纸尿裤": "0-12m", "尿尿": "0-12m", "拉粑粑": "0-12m", "洗屁屁": "0-12m",
    "喂奶": "0-12m", "拍嗝": "0-12m",
}

# 主题标签：中文关键词 → 英文主题标签（场景名与页面「主题」行共用一张表）
THEME_KW = [
    ("饥饿", "food, mealtime"), ("食物", "food, mealtime"), ("用餐", "food, mealtime"),
    ("吃点心", "food, snack"), ("吃饭", "food, mealtime"), ("早餐", "food, mealtime"),
    ("喝", "food, drink"), ("喂", "feeding, care"), ("拍嗝", "feeding, care"),
    ("睡前", "sleep, bedtime"), ("道晚安", "sleep, bedtime"), ("晚安", "sleep, bedtime"),
    ("午觉", "sleep, nap"), ("闹觉", "sleep, emotion"), ("安静下来", "sleep, regulation"),
    ("洗澡", "bath, body"), ("洗", "hygiene, bath"), ("刷", "hygiene, teeth"),
    ("梳", "hygiene, grooming"), ("剪指甲", "hygiene, grooming"), ("涂保湿", "hygiene, body"),
    ("尿", "diaper, potty"), ("马桶", "potty"), ("便", "potty"),
    ("穿", "dressing, self-care"), ("衣", "dressing, self-care"), ("鞋", "dressing"),
    ("安全座椅", "safety, transport"), ("推车", "safety, transport"),
    ("打疫苗", "health, medical"), ("医院", "health, medical"), ("吃药", "health, medicine"),
    ("生病", "health, comfort"), ("打嗝", "health, symptoms"), ("摔倒", "safety, comfort"),
    ("冷热", "body, sensory, care"), ("吃手", "habit, self-soothing, body"),
    ("味觉", "sensory, body"), ("听觉", "sensory, body"), ("触觉", "sensory, body"),
    ("嗅觉", "sensory, body"), ("感官", "sensory, body"),
    ("指令", "instruction, listening"), ("动作提示", "instruction, listening, movement"),
    ("听懂", "instruction, listening"), ("基本互动", "interaction, social"),
    ("引导输出", "language, output, prompt"), ("回应发声", "language, interaction"),
    ("回应笑", "interaction, emotion"), ("逗", "play, affection"), ("抱宝宝", "care, affection"),
    ("表达支持", "emotion, agreement, social"), ("表达不同意", "emotion, disagreement"),
    ("表达疑惑", "emotion, curiosity"), ("表达感谢", "social, manners"),
    ("表达抱歉", "social, manners"), ("表达爱意", "emotion, affection"),
    ("轮流", "social, turn-taking"), ("数数", "counting, cognitive"),
    ("躲藏", "peekaboo, interaction"), ("亲密关系", "affection, attachment"),
    ("分享", "social, sharing"), ("排队", "social, rules"), ("打招呼", "greeting, social"),
    ("收拾", "routine, tidy"), ("整理", "routine, tidy"), ("帮忙", "routine, cooperation"),
    ("出门", "outdoor, transition"), ("回家", "outdoor, transition"),
    ("玩", "play, toys"), ("绘本", "reading, literacy"), ("读", "reading, literacy"),
    ("唱", "song, music"), ("歌", "song, music"), ("运动", "movement, body"),
    ("走", "movement"), ("跑", "movement"), ("睡", "sleep, bedtime"),
    ("哭", "emotion, comfort"), ("生气", "emotion, regulation"), ("怕", "emotion, comfort"),
    ("情绪", "emotion, regulation"), ("行为", "behavior, rules"), ("规则", "behavior, rules"),
    ("学习", "study, focus"), ("专心", "study, focus"), ("分心", "study, focus"),
    ("节日", "festival, culture, family"), ("春节", "festival, culture, family"),
    ("问好", "greeting, social"), ("安慰", "emotion, comfort"),
]

# ── 话轮分类 ──────────────────────────────────────────────
SOCIAL_FORMULA = ("i'm sorry", "i am sorry", "thank you", "you're welcome", "excuse me",
                  "i love you", "good morning", "good afternoon", "good evening",
                  "good night", "hello", "hi there", "bye", "see you", "that's okay",
                  "that's ok", "it's okay", "it's ok", "never mind", "no problem",
                  "you're right", "i don't know", "let me see")
CLOSE_WORDS = ("good job", "well done", "all done", "you did it", "high five",
               "good girl", "good boy", "that's my", "nice work", "great job",
               "let's stop here", "time to stop", "that's all for today",
               "you made it", "we're done", "we are done", "finished")
REACT_WORDS = ("wow", "mmm", "yummy", "oops", "oh no", "uh-oh", "aha", "oh",
               "great", "nice", "cool", "awesome", "yay", "hooray", "ouch",
               "look at that", "how nice", "so cute", "poor thing", "really",
               "sure", "okay", "yes", "no way", "well done", "bravo")
IMPERATIVE = ("let's", "let us", "put", "take", "give", "come", "go", "look",
              "show", "hold", "open", "close", "try", "sit", "stand", "wash",
              "brush", "eat", "drink", "wear", "pick", "clean", "help", "say",
              "tell", "wait", "stop", "turn", "move", "touch", "point", "bring",
              "find", "choose", "count", "sing", "read", "hug", "kiss", "smile",
              "blow", "wipe", "push", "pull", "climb", "jump", "walk", "run",
              "listen", "watch", "share", "throw", "catch", "cut", "pour",
              "spit", "rinse", "flush", "shake", "stretch", "breathe", "don't",
              "do not", "never", "be ", "have ", "keep", "leave", "remember",
              "follow", "check", "use", "wear", "hang", "tidy", "pick up")
YESNO_AUX = ("do ", "does ", "did ", "are ", "is ", "was ", "were ", "can ",
             "could ", "would ", "will ", "shall ", "have ", "has ", "am ",
             "may ", "should ", "anybody", "anyone")


def norm_apostrophe(s: str) -> str:
    return s.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')


CLOSE_START = re.compile(
    r"^(all done|finished|we're done|we are done|good job|great job|well done|"
    r"you did it|you made it|that's all|nice work|high five)")


def find_word(s: str, words):
    """按词边界找词，避免 no 命中 now、oh 命中 shoe 这类子串误判。"""
    for w in words:
        if " " in w:
            if w in s:
                return w
        elif re.search(r"\b" + re.escape(w) + r"\b", s):
            return w
    return None


def classify_turn(en: str) -> str:
    """按契约 5 的 5 类话轮打标。

    优先级：收尾词打头 > 二选一/是非问句 > 收尾词句中 > 祈使句 > 社交套语/短反应 > 陈述
    说明：是非问句归「给选择」——点头/摇头本身就是两个选项，功能是降低回应门槛；
          开放问句（what/why/how…）归「接住情境」，用于开启话题。
    """
    s = norm_apostrophe(en).lower().strip()
    body = s.rstrip(" .!")
    q = "?" in s

    # 1 打头的收尾词，即使后面带问句也算收尾（"All done! Want to play now?"）
    if CLOSE_START.match(s):
        return "收尾鼓励"
    # 2 二选一 / 是非问句
    if q and (re.search(r"\bor\b", s) or re.search(r"\bwhich\b", s)):
        return "给选择"
    if q and any(body.startswith(a.strip() + " ") or body.startswith(a) for a in YESNO_AUX):
        return "给选择"
    # 3 句中出现收尾词，但问句不算（"No more? You're all done?" 是核对不是收尾）
    if not q and find_word(s, CLOSE_WORDS):
        return "收尾鼓励"
    # 4 祈使句
    first = re.sub(r"^[^a-z']+", "", s).split(" ")[0] if s else ""
    if first in IMPERATIVE or s.startswith("if ") or s.startswith("let's"):
        return "动作指令"
    # 5 社交套语与短反应
    if any(s.startswith(w) or s == w for w in SOCIAL_FORMULA):
        return "回应示范"
    if not q and len(body) <= 40 and find_word(s, REACT_WORDS):
        return "回应示范"
    return "接住情境"


def theme_for(raw: str, scene: str = "") -> str:
    """先按页面「主题」行原文匹配，再退回场景名匹配，最后兜底 daily。"""
    for text in (raw, scene):
        if not text:
            continue
        if re.match(r"^[a-z,\s\-]+$", text.strip()):
            return text.strip()
        hits = []
        for kw, tag in THEME_KW:
            if kw in text:
                for t in tag.split(", "):
                    if t not in hits:
                        hits.append(t)
        if hits:
            return ", ".join(hits[:4])
    return "daily"


def load_feishu():
    cat_map = [
        ("nodes_scenes.json", "场景"),
        ("nodes_general.json", "通用互动"),
        ("nodes_sss.json", "SSS儿歌"),
    ]
    rows, stats = [], []
    for fn, category in cat_map:
        d = json.load(open(BASE / fn))
        for node in d["data"]["nodes"]:
            tok, title = node["node_token"], node["title"]
            p = BASE / "cache" / f"{tok}.json"
            if not p.exists():
                continue
            c = json.load(open(p))
            content = c.get("content") or c.get("data", {}).get("document", {}).get("content", "")
            got = parse_lark.parse_content(content, title, category)
            for r in got:
                r["category"] = category
            rows.extend(got)
            stats.append((category, title, len(got)))
    return rows, stats


def load_disk():
    rows, stats = [], []
    for p in sorted((BASE / "disk").glob("*.txt")):
        book = p.stem.replace("亲子英语口语", "")
        got = parse_disk.parse_text(p.read_text(), p.stem)
        theme = BOOK_THEME.get(book, "daily")
        for r in got:
            r["cn_intent"] = r.pop("cn")
            r["en_sentence"] = r.pop("en")
            r["age_band"] = DISK_AGE_OVERRIDE.get(r["scene"], "3-6y")
            r["theme_tags"] = theme
            r["source"] = f"{book}（网盘）"
            r["audio_token"] = ""
            r["category"] = "网盘书"
        rows.extend(got)
        stats.append(("网盘书", book, len(got)))
    return rows, stats


def load_tpr():
    """第三方来源：TPR 指令（百度网盘两份 PDF，经 build_tpr.py 清洗去重后落成 tpr.csv）。

    这批数据的价值和别处不一样：它全是祈使句，正好补「动作指令」这一档。
    tpr.csv 缺了也不报错——语料库仍然能建，只是少了这一块。
    """
    if not TPR.exists():
        return [], []
    rows = list(csv.DictReader(open(TPR, encoding="utf-8-sig")))
    out = []
    for r in rows:
        out.append({
            "scene": r["scene"].strip(),
            "age_band": r["age_band"].strip(),
            "cn_intent": r["cn_intent"].strip(),
            "en_sentence": r["en_sentence"].strip(),
            "theme_tags": r["theme_tags"].strip(),
            "source": r["source"].strip(),
            "audio_token": "",
            "category": "TPR指令",
        })
    return out, [("TPR指令", "tpr.csv", len(out))]


def load_supplement():
    """人工补的句子。目前全是「给选择」这一轮的二选一/是非问句。

    为什么单独一个文件，而不是塞进 fallback.csv：
      fallback.csv 是**组**级兜底（bath / play / sleep…），一个组里七八个场景
      会拿到同一句。实测「给选择」有 62 个场景在借句、其中 11 个共用
      "Can you count the bubbles?"——组级兜底救不了这个，补句必须落到**场景**级。

    为什么不改源头：语料是三份来源（飞书 / 网盘 / TPR）生成的，改不了原始页面；
    而且「某场景缺一种话轮」是长期存在的结构问题，不是某一份数据的错。

    theme_tags 不在这里写：merge 时取该场景已有句子里最常见的那条标签，
    保证补句和同场景其它句子归进同一个标签池，不会自己漂到别的组去。
    age_band 按词数推，和 TPR 一个口径（≤3 词 12-24m、≤6 词 24-36m、更长 3-6y）。

    文件不存在不报错：这只是一层增量，缺了语料照样能建。
    """
    if not SUPPLEMENT.exists():
        return []
    return list(csv.DictReader(open(SUPPLEMENT, encoding="utf-8-sig")))


def age_for(en):
    """和 build_tpr.py 保持一致，两处口径别分叉。"""
    n = len(re.findall(r"[A-Za-z']+", en))
    if n <= 3:
        return "12-24m"
    if n <= 6:
        return "24-36m"
    return "3-6y"


def main():
    fs_rows, fs_stats = load_feishu()
    dk_rows, dk_stats = load_disk()

    # 跨源去重：网盘侧撞飞书已有句则丢
    fs_keys = {parse_lark.norm_key(r["en_sentence"]) for r in fs_rows}
    dk_kept, dk_drop = [], 0
    for r in dk_rows:
        if parse_lark.norm_key(r["en_sentence"]) in fs_keys:
            dk_drop += 1
            continue
        dk_kept.append(r)

    tpr_rows, tpr_stats = load_tpr()

    # TPR 只做「同场景内」去重：同一句在一个场景里出现两次才是真重复
    # （结果卡本来就会去重，但重复占池位、也让句数虚高）。
    # 不跨场景去重、也不和飞书/网盘比：同一句话挂在「刷牙」和挂在「说晚安」
    # 是两种用法，这正是这个库原有结构，删了反而把入口弄空。
    have = {}
    for r in fs_rows + dk_kept:
        have.setdefault(r["scene"].strip(), set()).add(parse_lark.norm_key(r["en_sentence"]))
    tpr_kept, tpr_drop = [], 0
    for r in tpr_rows:
        k = parse_lark.norm_key(r["en_sentence"])
        bucket = have.setdefault(r["scene"], set())
        if k in bucket:
            tpr_drop += 1
            continue
        bucket.add(k)
        tpr_kept.append(r)

    merged = fs_rows + dk_kept + tpr_kept

    # ── 人工补句：挂到指定场景上 ──
    # 标签不能手写，否则同一场景里的补句会和原句分到两个标签池，
    # 结果就是"补的句子在，但借句时借不到它"。这里取该场景出现最多的那条标签。
    sup_rows = load_supplement()
    sup_kept, sup_drop, sup_orphan = [], 0, []
    if sup_rows:
        tag_cnt = {}
        for r in merged:
            key = (r["scene"].strip(), (r.get("theme_tags") or "").strip())
            tag_cnt[key] = tag_cnt.get(key, 0) + 1
        scene_tag = {}
        for (sc, tg), n in tag_cnt.items():
            if sc not in scene_tag or n > scene_tag[sc][1]:
                scene_tag[sc] = (tg, n)
        for r in sup_rows:
            sc = r["scene"].strip()
            en = r["en_sentence"].strip()
            cn = r["cn_intent"].strip()
            if sc not in scene_tag:
                sup_orphan.append(f"{sc} / {en}")
                continue
            k = parse_lark.norm_key(en)
            bucket = have.setdefault(sc, set())
            if k in bucket:
                sup_drop += 1
                continue
            bucket.add(k)
            sup_kept.append({
                "scene": sc,
                "age_band": age_for(en),
                "cn_intent": cn,
                "en_sentence": en,
                "theme_tags": scene_tag[sc][0],
                "source": "补充问句（人工）",
                "audio_token": "",
                "category": "补充问句",
            })
        merged = merged + sup_kept

    out = []
    for i, r in enumerate(merged, 1):
        scene = r["scene"].strip()
        theme = theme_for(r.get("theme_tags", ""), scene)
        out.append({
            "id": f"{i:04d}",
            "scene": scene,
            "age_band": r["age_band"],
            "cn_intent": r["cn_intent"].strip(),
            "en_sentence": r["en_sentence"].strip(),
            "turn_type": classify_turn(r["en_sentence"]),
            "theme_tags": theme,
            "source": r["source"],
            "audio_token": r.get("audio_token", ""),
        })

    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["id", "scene", "age_band", "cn_intent",
                                          "en_sentence", "turn_type", "theme_tags",
                                          "source", "audio_token"])
        w.writeheader()
        w.writerows(out)

    # ── 报告 ──
    print("=" * 62)
    print(f"飞书页数 {len(fs_stats)}  句子 {len(fs_rows)}")
    print(f"网盘书数 {len(dk_stats)}  句子 {len(dk_rows)}  跨源去重丢 {dk_drop}  实际入池 {len(dk_kept)}")
    print(f"TPR 指令   {len(tpr_rows)}  同场景去重丢 {tpr_drop}  实际入池 {len(tpr_kept)}")
    print(f"人工补句   {len(sup_rows)}  同场景去重丢 {sup_drop}  实际入池 {len(sup_kept)}"
          + (f"  ⚠ 场景不存在 {len(sup_orphan)}" if sup_orphan else ""))
    for x in sup_orphan:
        print(f"    找不到场景: {x}")
    print(f"合计入池 {len(out)} 行 → {OUT.name}")
    print("=" * 62)
    with_cn = sum(1 for r in out if r["cn_intent"])
    print(f"带中文 {with_cn} ({with_cn/len(out)*100:.1f}%)")
    print(f"带音频 {sum(1 for r in out if r['audio_token'])}")
    from collections import Counter
    print("\n话轮分布:")
    for k, v in Counter(r["turn_type"] for r in out).most_common():
        print(f"  {k:6s} {v:5d}  {v/len(out)*100:5.1f}%")
    print("\n年龄分布:")
    for k, v in Counter(r["age_band"] for r in out).most_common():
        print(f"  {k:8s} {v:5d}")
    print("\n主题 Top12:")
    for k, v in Counter(r["theme_tags"] for r in out).most_common(12):
        print(f"  {k:34s} {v:5d}")
    print(f"\n场景数 {len(set(r['scene'] for r in out))}")
    print("\n三条样本页句数核对:")
    for cat, title, n in fs_stats:
        if title in ("剪指甲", "坐安全座椅", "吃饭", "引导输出", "Are You Hungry?"):
            print(f"  {title:18s} {n:3d}")


if __name__ == "__main__":
    main()
