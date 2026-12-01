#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 fonts.css（字体内嵌 base64），供 build_page.py 注入页面。

    python3 build_fonts.py      # 输出 fonts.css

为什么字体要内嵌而不是走 CDN：
  这页给妈妈们在手机上打开，很大比例是国内网络。fonts.googleapis.com 在国内
  不可达，外链字体等于没装——首屏会先渲染系统字体再跳，反而更难看。
  内嵌之后页面零外部请求，离线也能保持版式。

为什么要用 Google 的 text= 参数裁剪：
  Fraunces 完整 latin 子集 67KB、纸墨行完整包数 MB。用 text= 让 Google 按我们
  实际用到的字符返回子集：英文 75 字符约 20KB，中文 18 字约 7.6KB。
  英文句子全部来自语料库，字符集由 corpus.csv 现算，不用手写。

注意：
  裁剪是静态的。以后语料里出现新字符（比如新的标点），该字符回落到系统衬线体，
  不会变豆腐块，只是那一格字形不一致。改完语料重跑本脚本即可补齐。
"""
import base64
import csv
import pathlib
import re
import urllib.parse
import urllib.request

WORK = pathlib.Path(__file__).resolve().parent
SKILL = pathlib.Path.home() / ".workbuddy/skills/parent-child-phrase-generator"
OUT = WORK / "fonts.css"

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}

# 中文标题字体：站酷快乐体（ZCOOL KuaiLe）。
# 选型过程（2026-12-01 换下纸墨行）：用户要求「温暖可爱」。
#   站酷快乐体  圆润厚实、笔画有弹性 → 唯一真正「可爱」的，体积也最小（1.5KB/9字）
#   站酷庆科黄油体 复古海报感，笔画方，32px 下个别字变形
#   站酷小薇体  清雅楷宋，偏「雅」不偏「可爱」
#   霞鹜文楷    最温和，但不在 Google Fonts，分片下载标题 9 字要 234KB，性价比不成立
# 中文手写体只给一级标题用，字号 30-40px，圆体在这个尺寸下不会糊。
HAND_FAMILY = "ZCOOL+KuaiLe"
HAND_CHARS = "亲子英语智能库今天跟孩子说这5句每日口语选一个场景或儿歌就好"

# 英文衬线只给句子本身用。这个页面里英文就是主体内容，值得单独配字。
SERIF_FAMILY = "Fraunces:wght@400"


def latin_charset() -> str:
    """语料里真实出现过的 ASCII 字符，用于裁剪英文衬线体。"""
    chars = set()
    for fn, col in (("corpus.csv", "en_sentence"), ("fallback.csv", "en_sentence")):
        p = SKILL / "assets" / fn
        if not p.exists():
            continue
        for r in csv.DictReader(open(p, encoding="utf-8-sig")):
            for ch in r.get(col, ""):
                if ord(ch) < 128:
                    chars.add(ch)
    if not chars:
        raise SystemExit("语料读不到，检查 corpus.csv 路径")
    return "".join(sorted(chars))


def fetch(family: str, text: str) -> tuple:
    url = ("https://fonts.googleapis.com/css2?family=" + family +
           "&text=" + urllib.parse.quote(text))
    css = urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                 timeout=30).read().decode()
    urls = re.findall(r"url\((https://[^)]+)\)\s*format\('woff2'\)", css)
    if not urls:
        raise SystemExit(f"{family} 没拿到 woff2，返回内容：{css[:200]}")
    blobs = []
    for u in urls:
        blobs.append(urllib.request.urlopen(
            urllib.request.Request(u, headers=UA), timeout=30).read())
    return blobs


def face(name: str, blobs: list, weight: str = "400") -> str:
    src = ",\n       ".join(
        "url(data:font/woff2;base64," + base64.b64encode(b).decode() + ") format('woff2')"
        for b in blobs)
    return ("@font-face{font-family:'" + name + "';font-style:normal;font-weight:" +
            weight + ";font-display:swap;src:" + src + "}")


def main():
    latin = latin_charset()
    print(f"英文语料字符集 {len(latin)} 个")

    hand = fetch(HAND_FAMILY, HAND_CHARS)
    serif = fetch(SERIF_FAMILY, latin)
    print(f"标题体 {sum(len(b) for b in hand)/1024:.1f}KB  "
          f"Fraunces {sum(len(b) for b in serif)/1024:.1f}KB")

    css = ("/* 由 build_fonts.py 生成，不要手改 */\n" +
           face("HandCN", hand) + "\n" +
           face("SerifEN", serif) + "\n")
    OUT.write_text(css, encoding="utf-8")
    print(f"fonts.css {len(css)/1024:.0f}KB -> {OUT}")


if __name__ == "__main__":
    main()
