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

关键修正（v3）：v2 还有漏网——双语行被 PDF 折行截断时，后半截也是纯中文短行。
例：
    Make sure there’s not toothpaste left in your mouth. 确定嘴里没有
    牙膏
「牙膏」是「确定嘴里没有牙膏」的后半截，不是标题。同类实测还有
「线」（我们过马路要走斑马/线）、「床」（还要给按摩按摩牙/床）、
「露洗掉」（我们把肥皂/沐浴/露洗掉）、「擦干」（让我用毛巾把你/擦干）。
这五个凭空造出来的场景，整站 5 句全靠借，是页面上最脏的入口。
判据用“上一段译文没有句末标点”，接完为止，最多 3 行。
"""
import re

EN = re.compile(r"[A-Za-z]")
CN = re.compile(r"[\u4e00-\u9fff]")
# 中译文结尾标点。用于判断一段译文是不是被折行截断了
CN_END = re.compile(r"[。！？!?…”\"'）)】」』～~.]$")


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


def cn_open(s):
    """这段中文有没有句末标点。没有 = 可能是被折行截断了。"""
    s = (s or "").strip()
    return bool(s) and not CN_END.search(s)


# 已核实的折行碎片：(上一段中文的结尾, 碎片)。
#
# 为什么不写通用规则：试过"上一段译文没有句末标点就把下一行接过来"，
# 结果吃掉 21 个真标题——因为**很多正常译文本来就不带句号**：
#   "Balance an egg 立鸡蛋"        + "国庆节"   ← 真标题
#   "Here we go 我们到了"          + "坐地铁"   ← 真标题
#   "把东西放进袋子里"              + "过马路"   ← 真标题
# 光看标点、字数、词数比例都分不开「确定嘴里没有 / 牙膏」（真碎片）
# 和「把东西放进袋子里 / 过马路」（真标题）——中文是不是断在半截，
# 只能靠读。所以这里只认人工核过的这几组，宁可漏、不可错吃。
#
# 新增书源时：跑一遍语料，用 work/audit_scene_quality.py 看有没有
# 「1-2 句 + 名字像半截话」的场景，有就人工核一行、往这里加一组。
TAIL_FRAGMENTS = {
    ("没有", "牙膏"),                    # 确定嘴里没有 + 牙膏
    ("斑马", "线"),                      # 我们过马路要走斑马 + 线
    ("按摩牙", "床"),                    # 还要给按摩按摩牙 + 床
    ("沐浴", "露洗掉"),                   # 我们把肥皂/沐浴 + 露洗掉
    ("把你", "擦干"),                    # 让我用毛巾把你 + 擦干
    # 下面 8 组是 2026-12-02 用 audit_scene_quality.py 扫出来后逐一核对原文补的。
    # 它们比前 5 个藏得深——因为多带了几句内容，没落进「0-1 句」那个筛子。
    ("有很多", "车来往。我们必须要小心"),      # 有很多 + 车来往
    ("把泡泡", "都洗掉"),                  # 把手洗干净，把泡泡 + 都洗掉
    ("湿的睡", "会臭的"),                  # 如果头发湿的睡，+ 会臭的
    ("你的脖子", "真脏，抬起下巴，我给你搓搓"),  # 你的脖子 + 真脏，抬起下巴…
    ("对你", "的背不好"),                  # 你不能这样懒散，对你 + 的背不好
    ("我们把", "它调正过来"),               # 我们把 + 它调正过来
    ("和旋", "转木马吧"),                  # 我们坐摩天轮和旋 + 转木马吧
    ("脚了", "你在这呢！"),                 # 我看见你的脚了，+ 你在这呢！
}


def absorb_tail(cn, lines, start):
    """把已核实的折行碎片接回译文，返回 (新 cn, 吃掉了几行)。

    只接一组：上一段以 TAIL_FRAGMENTS 里的前半截结尾、下一行正好是配对的碎片。
    接完不继续（碎片后面一定是新的英文行）。
    """
    if start >= len(lines):
        return cn, 0
    nxt = lines[start].strip()
    # 比尾部时要先把标点和空白剥掉：「如果头发湿的睡，」的尾三字是「湿的睡」，
    # 不剥的话拿到「的睡，」，跟白名单里的 key 对不上（会臭的/你在这呢！两组就栽在这）
    cleaned = re.sub(r"[，,。！？!?…”\"'）)】」』~～\s]+$", "", (cn or "").strip())
    tail = cleaned[-3:]
    for (end, frag) in TAIL_FRAGMENTS:
        if tail.endswith(end[-3:]) and nxt == frag:
            return (cn or "").strip() + nxt, 1
    return cn, 0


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
            cn, extra = absorb_tail(cn, lines, i + 1)
            rows.append({"scene": scene, "en": fix_ocr(en), "cn": cn})
            i += 1 + extra
            continue

        # 2) 纯英文行：紧跟的纯中文行一定是译文，无条件合并
        if is_pure_en(line):
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if nxt and is_pure_cn(nxt) and not is_vocab(nxt):
                cn, extra = absorb_tail(nxt, lines, i + 2)
                rows.append({"scene": scene, "en": fix_ocr(line), "cn": cn})
                i += 2 + extra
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
