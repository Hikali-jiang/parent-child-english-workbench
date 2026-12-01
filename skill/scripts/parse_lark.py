#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析飞书口语库页面正文，抽取中英对照句。

实测存在 5 种混排格式：
  A 互动卡:      **1. English.** — 中文
  B 旧版编号:    1. **English** 中文
  C 旧版列表:    - **English** 中文
  D 只有英文:    - **English**
  E 回应区:      - 中文：**English**

排除：中文指令粗体（先连接情境等）、纯中文列表、「音频文本：」行。
"""
import re
import json
import sys
import pathlib

EN_RE = re.compile(r"[A-Za-z]")
CN_RE = re.compile(r"[\u4e00-\u9fff]")
SKIP_KEYS = ("先连接情境", "说一句", "跟随孩子的回应", "需要时结束",
             "适用阶段", "今天练什么", "音频文本", "今日练习", "使用提醒")


def is_english(s: str) -> bool:
    if not s:
        return False
    s = s.strip()
    if len(s) < 2 or not EN_RE.search(s):
        return False
    letters = len(re.findall(r"[A-Za-z]", s))
    cjk = len(re.findall(r"[\u4e00-\u9fff]", s))
    return letters > cjk


def norm_key(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", s)
    return s


def clean(s: str) -> str:
    s = (s or "").strip()
    s = re.sub(r"^\*+|\*+$", "", s)
    s = s.replace("**", "")
    s = re.sub(r"^\d+\.\s*", "", s)
    return s.strip()


def find_token(lines, idx, lookahead=7):
    for j in range(idx + 1, min(idx + 1 + lookahead, len(lines))):
        m = re.search(r'token="([A-Za-z0-9]+)"', lines[j])
        if m:
            return m.group(1)
    return ""


def parse_content(content: str, title: str, category: str):
    lines = content.split("\n")
    scene = re.sub(r"[（(]小月龄[）)]", "", title).strip()

    # age_band：标题优先，其次正文适用阶段
    age_band = "12-24m"
    if "小月龄" in title:
        age_band = "0-12m"
    m = re.search(r"适用阶段[:：]\s*\**\s*(?:约\s*)?(\d+)\s*[–\-~到至]\s*(\d+)\s*个?月", content)
    if m:
        hi = int(m.group(2))
        if hi <= 12:
            age_band = "0-12m"
        elif hi <= 24:
            age_band = "12-24m"
        elif hi <= 36:
            age_band = "24-36m"
        else:
            age_band = "3-6y"
    if "小月龄" in title:
        age_band = "0-12m"

    theme = ""
    mt = re.search(r"^[-*\s]*主题[:：]\s*(.+)$", content, re.M)
    if mt:
        theme = mt.group(1).strip()

    # 音频映射：文本 -> token（SSS 页句子与音频分离）
    audio_by_text = {}
    for i, line in enumerate(lines):
        t = line.strip()
        m = re.match(r"^\*\*🔊\s*音频\d+[：:]\s*(.+?)\*\*\s*$", t)
        if m:
            label = m.group(1).strip()
            tok = find_token(lines, i)
            if tok:
                audio_by_text[norm_key(label)] = tok

    patterns = [
        (re.compile(r"^\*\*(\d+)\.\s*(.+?)\*\*\s*[—–\-]\s*(.+)$"), "A"),
        (re.compile(r"^(\d+)\.\s*\*\*(.+?)\*\*\s*[—–\-]?\s*(.+)$"), "B"),
        (re.compile(r"^-\s*\*\*(.+?)\*\*\s*[—–\-]?\s*(.+)$"), "C"),
        (re.compile(r"^-\s*\*\*(.+?)\*\*\s*$"), "D"),
        (re.compile(r"^-\s*(.+?)[：:]\s*\*\*(.+?)\*\*\s*$"), "E"),
    ]

    rows = []
    for i, line in enumerate(lines):
        t = line.strip()
        if not t or t.startswith("<") or t.startswith("!"):
            continue
        if any(k in t for k in ("音频文本", "今日练习", "使用提醒")):
            continue
        if any(k in t for k in ("先连接情境", "说一句", "跟随孩子的回应", "需要时结束")):
            continue

        en = cn = None
        for pat, kind in patterns:
            m = pat.match(t)
            if not m:
                continue
            g = m.groups()
            if kind == "A":
                en, cn = clean(g[1]), clean(g[2])
            elif kind == "B":
                en, cn = clean(g[1]), clean(g[2])
            elif kind == "C":
                en, cn = clean(g[0]), clean(g[1])
            elif kind == "D":
                en, cn = clean(g[0]), ""
            elif kind == "E":
                cn, en = clean(g[0]), clean(g[1])
            break

        # 后处理：英文字段里混进中文（`- **English 中文**` 形式）→ 就地拆开
        if en and CN_RE.search(en):
            m = re.search(r"[\u4e00-\u9fff]", en)
            left, right = en[:m.start()].strip(), en[m.start():].strip()
            le = len(re.findall(r"[A-Za-z]", left))
            lc = len(re.findall(r"[\u4e00-\u9fff]", left))
            if le >= 3 and lc == 0 and right:
                if not cn:
                    cn = right
                en = left

        if not en or not is_english(en):
            # 格式 F：纯文本行「English 中文」，无粗体无编号（小月龄页大量使用）
            if not en:
                m = re.search(r"[\u4e00-\u9fff]", t)
                if m and m.start() > 0:
                    left, right = t[:m.start()].strip(), t[m.start():].strip()
                    le = len(re.findall(r"[A-Za-z]", left))
                    lc = len(re.findall(r"[\u4e00-\u9fff]", left))
                    if le >= 3 and lc == 0 and EN_RE.search(left) and CN_RE.search(right):
                        en, cn = left.rstrip(" ：:").strip(), right
            if not en or not is_english(en):
                continue
        if cn and not CN_RE.search(cn):
            cn = ""
        en = en.strip().lstrip("-*•·").strip()
        if len(en) < 3:
            continue
        if en.endswith("...") or en.endswith("…"):
            continue  # 源页截断残句

        tok = find_token(lines, i) or audio_by_text.get(norm_key(en), "")
        rows.append({
            "scene": scene,
            "age_band": age_band,
            "cn_intent": cn,
            "en_sentence": en,
            "theme_tags": theme,
            "source": f"{title}（{category}）",
            "audio_token": tok,
        })

    seen, uniq = set(), []
    for r in rows:
        k = norm_key(r["en_sentence"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    return uniq


if __name__ == "__main__":
    base = pathlib.Path(__file__).parent
    samples = [
        ("sample_jiandao.json", "剪指甲", "场景"),
        ("sample_seat.json", "坐安全座椅", "场景"),
        ("sample_general.json", "引导输出", "通用互动"),
        ("sample_sss.json", "Are You Hungry?", "SSS儿歌"),
    ]
    for fn, title, cat in samples:
        p = base / fn
        if not p.exists():
            print(f"MISSING {fn}")
            continue
        c = json.load(open(p))["data"]["document"]["content"]
        rows = parse_content(c, title, cat)
        with_cn = sum(1 for r in rows if r["cn_intent"])
        with_audio = sum(1 for r in rows if r["audio_token"])
        print(f"{title:16s} 句数={len(rows):3d} 有中文={with_cn:3d} 有音频={with_audio:3d}")
        for r in rows[:3]:
            print(f"    {r['en_sentence'][:58]} | {r['cn_intent'][:26]} | {r['audio_token'][:12]}")
