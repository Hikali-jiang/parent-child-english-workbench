#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析百度网盘口语书纯文本：英文句子 + 中文翻译，常为两行一组，也有同行。

实测结构：
- 中文小标题单独成行（如「剥鸡蛋」「换纸尿裤」）→ 作为 scene
- 英文行 + 中文行交替（译文紧跟英文）
- 部分行英文中文同行，中间可能有空格也可能没有
- 词表行如「ponytail:马尾 bangs:刘海」→ 跳过
- OCR 残留：句首 l / 1 被识别成 I

关键修正（v2）：纯中文行只有在“上一行不是英文句”时才算小标题。
原版会把紧跟英文句的中文译文误判成小标题，导致 scene 变成译文。
"""
import re

EN = re.compile(r"[A-Za-z]")
CN = re.compile(r"[\u4e00-\u9fff]")


def counts(s):
    return len(re.findall(r"[A-Za-z]", s)), len(re.findall(r"[\u4e00-\u9fff]", s))


def is_pure_en(s):
    le, lc = counts(s)
    return le >= 3 and lc == 0


def is_pure_cn(s):
    le, lc = counts(s)
    return lc > 0 and le == 0


def is_header(s):
    """短、纯中文、无句末标点 → 小标题"""
    s = s.strip()
    if not s or len(s) > 18:
        return False
    if not is_pure_cn(s):
        return False
    if re.search(r"[。!?？!，,；;：:]$", s):
        return False
    return True


def is_vocab(s):
    """词表行：a:b c:d 形式，冒号 >= 2"""
    return s.count(":") + s.count("：") >= 2


def split_inline(s):
    """把「English 中文」同行拆开（空格可有可无）"""
    m = re.search(r"[\u4e00-\u9fff]", s)
    if not m:
        return None, None
    idx = m.start()
    left, right = s[:idx].strip(), s[idx:].strip()
    if not left or not right:
        return None, None
    le, lc = counts(left)
    if le >= 3 and lc == 0:
        return left, right
    return None, None


def fix_ocr(s):
    """句首 OCR 错误：l am / 1 know → I am / I know"""
    s = re.sub(r"^(1|l)\s+(?=[a-z])", "I ", s)
    return s


def parse_text(text, book, default_scene="综合"):
    lines = [l.strip() for l in text.split("\n")]
    lines = [l for l in lines if l]
    rows = []
    scene = default_scene
    i = 0
    while i < len(lines):
        line = lines[i]

        if is_vocab(line):
            i += 1
            continue

        # 1) 同行英中
        en, cn = split_inline(line)
        if en:
            rows.append({"scene": scene, "en": fix_ocr(en), "cn": cn})
            i += 1
            continue

        # 2) 纯英文行：紧跟的纯中文行一定是译文，无条件合并
        if is_pure_en(line):
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if nxt and is_pure_cn(nxt) and not is_vocab(nxt):
                rows.append({"scene": scene, "en": fix_ocr(line), "cn": nxt})
                i += 2
            else:
                rows.append({"scene": scene, "en": fix_ocr(line), "cn": ""})
                i += 1
            continue

        # 3) 纯中文行：到这一步说明上一行不是英文句，视为小标题
        if is_header(line):
            scene = line
            i += 1
            continue

        # 4) 其余（孤立长译文、页眉页脚等）跳过
        i += 1

    # 去重
    seen, out = set(), []
    for r in rows:
        k = re.sub(r"[^a-z0-9]", "", r["en"].lower())
        if not k or k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


if __name__ == "__main__":
    import sys, pathlib
    p = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if p:
        rows = parse_text(p.read_text(), p.stem)
        print(f"{p.stem}: {len(rows)} rows, {sum(1 for r in rows if r['cn'])} with cn")
        for r in rows[:5]:
            print(" ", r["scene"], "|", r["en"], "|", r["cn"][:30])
