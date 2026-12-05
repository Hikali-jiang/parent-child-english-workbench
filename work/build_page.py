#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段 3：生成工作台 HTML（单文件，语料内嵌，纯前端组句）。

    python3 build_page.py            # 输出 亲子口语工作台.html

为什么不用资料库数据表 + SDK 读库：
  发布后的页面要给没有 WorkBuddy 账号的妈妈看。数据表 SDK 依赖登录态，
  匿名访问一旦不通，页面就是白屏——那是这一步唯一不能失手的地方。
  语料一年更新不了几次，内嵌进 HTML（约 300 KB）换来的确定性更值。
  代价：语料更新后要重跑本脚本并重新导入页面。已写进台帐。
"""
import base64
import csv
import json
import pathlib
import re

WORK = pathlib.Path(__file__).resolve().parent
SKILL = WORK.parent / "skill"
if not (SKILL / "assets/corpus.csv").exists():
    SKILL = pathlib.Path.home() / ".workbuddy/skills/parent-child-phrase-generator"
CORPUS = SKILL / "assets/corpus.csv"
FALLBACK = SKILL / "assets/fallback.csv"
OUT = (WORK.parent / "page" if (WORK.parent / "page").is_dir() else WORK) / "亲子口语工作台.html"

# ---------- 手工纸纹理 ----------
def paper_uri(size, tooth=.15, cloud=.07, fiber=0.0, tint="#BE9C72", seed=3):
    """生成一层「手工纸」纹理的 data URI。

    三层噪声，每层都当蒙版把 tint 灌进去：
      cloud 低频大斑（纸张定量不匀）/ tooth 高频颗粒（纤维起点）/ fiber 竖向纤维（抄纸方向）。

    关键在「暗斑 + 亮斑用同一张噪声取反」：
      暗层 tableValues="0 s"  →  a' = s·a
      亮层 tableValues="s 0"  →  a' = s·(1-a)
    两层互补后平均明度几乎不变，只剩起伏。只做暗层会整页压黄——
    第一版就是这么翻车的（tint #6E5230 + slope 1.35，出来像砂纸）。
    tint 也要克制在「比底色深一两档」的同色系，用深褐就是咖啡渍。
    """
    def layer(fid, bf, octaves, sd, slope, toward_dark, flood):
        tv = f"0 {slope:.3f}" if toward_dark else f"{slope:.3f} 0"
        return (
            f'<filter id="{fid}" x="0" y="0" width="100%" height="100%">'
            f'<feTurbulence type="fractalNoise" baseFrequency="{bf}" numOctaves="{octaves}" '
            f'seed="{sd}" stitchTiles="stitch" result="n"/>'
            '<feColorMatrix in="n" type="saturate" values="0" result="ng"/>'
            '<feComponentTransfer in="ng" result="na">'
            f'<feFuncA type="table" tableValues="{tv}"/></feComponentTransfer>'
            f'<feFlood flood-color="{flood}" result="c"/>'
            '<feComposite in="c" in2="na" operator="in"/>'
            '</filter>')

    parts, rects = [], []
    for name, bf, oc, sd, sl in (
        ("cl", ".085", 4, seed, cloud),
        ("to", ".62", 3, seed + 8, tooth),
        ("fb", ".92 .018", 2, seed + 21, fiber),
    ):
        if not sl:
            continue
        parts.append(layer(name + "d", bf, oc, sd, sl, True, tint))
        parts.append(layer(name + "l", bf, oc, sd, sl, False, "#FFFFFF"))
        rects.append(f'<rect width="{size}" height="{size}" filter="url(#{name}d)"/>')
        rects.append(f'<rect width="{size}" height="{size}" filter="url(#{name}l)"/>')

    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}">'
           + "".join(parts) + "".join(rects) + "</svg>")
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


# 地面一档、白纸面一档。纸比桌面更"有质感"是手账的常识，反过来就脏。
PAPER_GROUND = paper_uri(240, tooth=.15, cloud=.07, fiber=.05, tint="#BE9C72")
PAPER_SHEET = paper_uri(240, tooth=.18, cloud=.09, fiber=.06, tint="#C4A57C")

# ---------- 主插画：两个人说话 ----------
# 前两版都栽在坐标上：头圆心定在 y=18/26，身体从 y=72 向上画到 y≈50，
# 中间空 20px，读作「圆圈 + 拱门」。现在身体用「两竖 + 肩弧」的开放路径，
# 顶端直接接在头底，只留 2px 颈部；再加一只牵着的手和一撮呆毛。
HERO_THICK = [
    "M21 25a10 10 0 1 1 20 0a10 10 0 1 1-20 0",
    "M31 34.5v2.5",
    "M23 78V53C23 42 26.5 37.5 31 37.5S39 42 39 53V78",
    "M61.5 47a7.5 7.5 0 1 1 15 0a7.5 7.5 0 1 1-15 0",
    "M69 54v2",
    "M62 78V64C62 58 65 56.5 69 56.5S76 58 76 64V78",
    "M39 52c4.6-1.6 9.4-1.6 14 0",
    "M62 58.5c-3.4-1.6-6-3.4-9-6.5",
    "M67.4 40.2c.6-2.6 3.4-2.8 4.2-.6",
    "M56 5h27a6.5 6.5 0 0 1 0 13H73l-6.5 7.5V18H56a6.5 6.5 0 0 1 0-13z",
    "M6 78c27 2.2 54 1.8 82-.6",
]
HERO_THIN = [
    "M27.5 23.5a.9.9 0 1 1 0-.1",
    "M34.5 23.5a.9.9 0 1 1 0-.1",
    "M66 45.5a.8.8 0 1 1 0-.1",
    "M72 45.5a.8.8 0 1 1 0-.1",
    "M62 9h13M62 13.5h9",
]


def hero_art():
    """首屏插画。描边按 100 宽网格放大一档（4.2/3.1/2.2）。"""
    th = "".join(f'<path d="{d}"/>' for d in HERO_THICK)
    fn = th + "".join(f'<path d="{d}"/>' for d in HERO_THIN)
    return (
        '<svg viewBox="0 0 100 90" width="104" height="94" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<g filter="url(#crayon)" opacity=".42" stroke-width="4.2" stroke="#5A4632" '
        'transform="translate(.9 .7)">' + th + '</g>'
        '<g filter="url(#crayon)" opacity=".5" stroke-width="3.1" stroke="#B44E28" '
        'stroke-dasharray="7 3 4 2">' + th + '</g>'
        '<g filter="url(#crayon)" stroke-width="2.2" opacity=".96" '
        'stroke="#B44E28">' + fn + '</g></svg>')


AGES = ["0-12m", "12-24m", "24-36m", "3-6y"]
TURNS = ["接住情境", "给选择", "动作指令", "回应示范", "收尾鼓励"]

# 场景关键词 → 兜底组（与 compose.py 保持一致）
GROUP_BY_SCENE = [
    (("剪指甲", "梳头", "理发", "擦鼻子", "涂保湿", "剪头发"), "grooming"),
    (("洗", "泡", "刷牙", "洗脸"), "bath"),
    (("饭", "吃", "喝", "喂", "奶", "点心"), "mealtime"),
    (("睡", "晚安", "午觉", "闹觉", "哄睡", "起床"), "sleep"),
    (("穿", "衣", "鞋", "袜"), "dressing"),
    (("出门", "推车", "安全座椅", "超市", "地铁", "公交", "火车", "餐厅", "公园"), "outdoor"),
    (("玩", "玩具", "游戏", "绘本"), "play"),
    (("病", "药", "医院", "打针", "疫苗", "疼", "鼻涕", "咳嗽", "发烧", "嗝",
      "摔倒", "磕", "碰", "伤", "疫苗"), "health"),
    (("哭", "生气", "怕", "情绪", "难过"), "emotion"),
]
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

CN_END = re.compile(r"[。！？!?…”\"'）)】」』~～]$")
CN_CHAR = re.compile(r"[\u4e00-\u9fff]")

QUICK_SCENES = ["吃饭", "洗香香", "穿衣服", "换尿布", "说晚安", "坐安全座椅",
                "剪指甲", "上厕所", "散步", "吃水果", "抱宝宝", "梳头发"]

# 儿歌入口改成"按歌名选歌"。
# 歌单不写死在这儿：语料里凡 source 带「儿歌」的行，其 scene 标题就是歌名
# （儿歌页的标题即曲名），所以歌名本来就已经是一个 scene，点一首歌就等于
# 进它自己的场景取句，不用另建一份歌单、也不会出现"歌名指向不存在的内容"。
#
# 图标不是"一首一个"，而是按主题标签盖的分类戳：现在 5 个图标，以后歌加到
# 50 首也不会需要 50 张不同的画。标签全对不上的落到默认那个（说话的泡泡）——
# 唱歌本来就是说话，这个兜底不会读错意思。
SONG_ICON_RULES = [
    (("bath", "hygiene", "wash", "body", "grooming"), 0),           # 浴缸
    (("sleep", "bedtime", "nap", "self-soothing"), 1),               # 月亮
    (("food", "mealtime", "drink", "feeding"), 2),                   # 碗
    (("social", "turn-taking", "manners", "greeting",
      "interaction", "affection", "attachment", "peekaboo"), 3),    # 说话的泡泡
    (("movement", "instruction", "listening", "play", "toys"), 4),   # 跳起来
]
SONG_ICON_DEFAULT = 3
# 页面上"已收录 N / 50 首"的分母。也是提醒：这个数字是真要补齐的，
# 不是装饰——所以它由常量算，不靠文案里手写。
SONG_TOTAL = 50


def load_corpus():
    rows = list(csv.DictReader(open(CORPUS, encoding="utf-8-sig")))
    scenes, tags = [], []
    s_idx, g_idx = {}, {}
    out = []
    # 儿歌页：scene 名即歌名。这里只收集"哪些 scene 是儿歌"和它们的标签，
    # 顺序按语料出现顺序，页面上的歌单也照这个顺序排。
    songs, song_at = [], {}
    for r in rows:
        sc = r["scene"]
        if sc not in s_idx:
            s_idx[sc] = len(scenes)
            scenes.append(sc)
        row_tags = [t.strip() for t in r["theme_tags"].split(",") if t.strip()]
        gi = []
        for t in row_tags:
            if t not in g_idx:
                g_idx[t] = len(tags)
                tags.append(t)
            gi.append(g_idx[t])
        en = r["en_sentence"].strip()
        cn = r["cn_intent"].strip()
        # 页面上没有模型兜底改写，三类脏数据只能在这里筛掉：
        # 1) 无中文 —— 会留一张空白卡
        # 2) 带 ... 的占位残句 —— 句子本身不完整
        # 3) 疑似被源 PDF 截断的中文 —— 结尾没标点且字数明显少于英文词数
        #    （如 "拿毛巾把你" / "玩具玩完之后，请"），实测会让 48 个句位露出半句
        if not cn or "..." in en or "…" in en:
            continue
        if not CN_END.search(cn) and len(CN_CHAR.findall(cn)) < len(en.split()):
            continue
        if "儿歌" in r["source"]:
            if sc not in song_at:
                song_at[sc] = len(songs)
                songs.append([sc, set()])
            songs[song_at[sc]][1].update(row_tags)
        out.append([
            s_idx[sc],
            AGES.index(r["age_band"]) if r["age_band"] in AGES else 2,
            TURNS.index(r["turn_type"]) if r["turn_type"] in TURNS else 0,
            gi,
            en,
            cn,
        ])
    return scenes, tags, out, songs


def load_fallback():
    rows = list(csv.DictReader(open(FALLBACK, encoding="utf-8-sig")))
    groups = []
    gi = {}
    out = []
    for r in rows:
        g = r["group"]
        if g not in gi:
            gi[g] = len(groups)
            groups.append(g)
        # cn_intent 是写给技能看的「这句想让妈妈做到什么」，直接印在卡片上会和
        # 语料句的译文列语义打架。页面统一显示译文，取 cn_page。
        out.append([gi[g], TURNS.index(r["turn_type"]), r["en_sentence"],
                    r.get("cn_page") or r["cn_intent"]])
    return groups, out


def main():
    scenes, tags, rows, song_list = load_corpus()
    groups, fb = load_fallback()

    # 歌单条目：[歌名, 图标号, 句数, scene 下标]
    # 句数放在卡上没显示（卡上只有英文歌名），但结果区的"N 句候选"用它，
    # 也方便以后要显示"5 句"时不用再改数据结构。
    songs = []
    for name, tset in song_list:
        si = scenes.index(name)
        ic = SONG_ICON_DEFAULT
        for keys, idx in SONG_ICON_RULES:
            if tset & set(keys):
                ic = idx
                break
        songs.append([name, ic, sum(1 for r in rows if r[0] == si), si])

    data = {
        "s": scenes,
        "a": AGES,
        "t": TURNS,
        "g": tags,
        "r": rows,
        "G": groups,
        "f": fb,
        "gb": [[list(k), g] for k, g in GROUP_BY_SCENE],
        "gt": [[list(k), g] for k, g in GROUP_BY_TAG],
        "quick": [s for s in QUICK_SCENES if s in scenes],
        "songs": songs,
        "songTotal": SONG_TOTAL,
        "songIconDefault": SONG_ICON_DEFAULT,
    }
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":"))

    # 字体由 build_fonts.py 单独生成（要联网裁字，不适合每次 build 都跑）。
    # fonts.css 缺失时不报错，页面回落到系统字体栈，版式不会崩。
    fonts_file = WORK / "fonts.css"
    fonts = fonts_file.read_text(encoding="utf-8") if fonts_file.exists() else ""

    html = TEMPLATE.replace("/*__FONTS__*/", fonts)
    html = html.replace("__PAPER_GROUND__", PAPER_GROUND)
    html = html.replace("__PAPER_SHEET__", PAPER_SHEET)
    html = html.replace("__HERO_ART__", hero_art())
    html = html.replace("/*__DATA__*/", "var DATA=" + blob + ";")
    import us_voice
    lines = sorted({r[4] for r in rows} | {r[2] for r in fb})
    files = {line: us_voice.filename(line) for line in lines}
    missing = [line for line, name in files.items() if not (us_voice.AUDIO / name).is_file()]
    if missing:
        raise ValueError(f"缺少 {len(missing)} 条美式录音，请先运行 us_voice.py。示例 {missing[:2]}")
    audio = {line: "audio/" + name for line, name in files.items()}
    html = html.replace("/*__US_AUDIO__*/", "var US_AUDIO=" + json.dumps(audio,ensure_ascii=False,separators=(",",":")) + ";")
    OUT.write_text(html, encoding="utf-8")
    print(f"scenes={len(scenes)} tags={len(tags)} rows={len(rows)} fallback={len(fb)}")
    print(f"fonts={len(fonts)/1024:.0f}KB  data={len(blob)/1024:.0f}KB  "
          f"html={OUT.stat().st_size/1024:.0f}KB  -> {OUT}")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#FDF6EF">
<title>亲子口语 · 今天说这 5 句</title>
<meta name="apple-mobile-web-app-title" content="亲子英语">
<link rel="apple-touch-icon" href="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAALQAAAC0CAYAAAA9zQYyAAAACXBIWXMAAAsTAAALEwEAmpwYAAAUMklEQVR4nO1d+XsURRrmzxFYwXUvl2VxXVnRXZcglwfIIXIJAsohiCJyigcIKCAICArKBhVlkgC5SBhykAQCIUAgISQkISEkHY5wpp/a5y0ycQhVnemZnqnumu+H90EnM9XdVW99/dV3djNvGoxAc2BqMgfdVN8AgebAJEITCUgQGCShiQSG9nNAKocLFoFgEKGJBLQRTJLQRAJT8zkglcMFi0AwiNBEAtoIJkloIoGp+RyQyuGCRSAYRGgiAW0EkyQ0kcDUfA5I5XDBIhAMIjSRgDaCSRKaSGBqPgekcrhgEQgGEZpIQBvBJAlNJDA1nwNSOVywCASDCE0koI1gkoQmEpiazwGpHC5YBIJBhCYS0EYwSUITCUzN54BUDhcsAsEgQhMJaCOYJKHdQ4JrFSdY+a61LHf+qyxz0gCWMvwx5hv4iKuRNKgnSx31N3ZoegIrXjWH1ft97F5LvfK5JJVD4YRfPXuMFS6bopycPoew/+U/s3Pfr3ENsUmHjtFEt7U2sdNbl7OkhB7KSeiLAjInPsOunjtGhI4H3G2pZ0cWTVBOOl+Use+lP7CG3H0kobVGazMrWjFNOdl8MULK0N6s+WSOsvkmlSPKE3zuh7XKSeaLMdJfe5LdbqwmQuuGm3XlltYLHKjKtn/Kmkvz2N3mS9Jx7l27zE5uWMj2v/wnR4mXlNCD+d8azK4cywrpedpuXGGttedYbcZulvveKMuxSzctJkLrhhNr5kkXPO/90ex2Y1VI45zc8EFUJeq+Fx9nrTVltp+vJi2RpQzrLRwzeWgvduOi/TEjBakcUZrYe1cb+CFJtNiHZw/nfw91LEjyaKsJ53/6KqznbMhJ5vZp0Zgw5xGhNUF9TrJYcg1+lF2vLLE1lpsJbd40WPGq2eKNO2soEVoXnN6yTLjIRcun2h7LrSqHGeQskuno0P9jOe+kckRpYo999rZwkat8222P5ZZDoWmBtDF/F17jRtVpIrQOyHt/jHCBG3JTwvY0GqePsMv5B2yj6YQ/5ANouPDPHCJ83qbjfiK0DihYOlm4wHWZP9keq7XmLA8IikQaJw/pxSp+3BC15z34xrPC67acPUqE1gElX74nXOAz2z62PdaRD8c7o2YkdOc2b6ef9U5zHTfTia4Z7TdDfOnQrc2sqcTPD2gI04QHK2BKw7/4f3yOvzeVHObfd+ra53/aKFxghIrCQWFnLJmtNxyc+2Gt4/NcvW+n8FoHRv415mveTVcP3cn1H7C00X1tLTYONrAo3KyriPgeblSdkl6ncs9mW2Olj3vKMUJXp+xwdK7vXKmR3l/xyllE6Igmt7mOG/NlDo1QAYl4avNSdqfpYkT3I9N7oc825IV+OKxK2uYImTMnDbB0sdvFXaNeevgFkAAQbeGlrYRuLs1laWP6OSbJgPSx/ZhxKj/se6o7+LN07KQXerLT36zgmzCUsS5l/8IKFk/kKlI4KN20hN2qP+/YfDcePciypz4vfT5sZlhmiNBhTC6CZZzUMx+QpkN7sYv7vw9vYVqbubfM8m0w/DF+6IOdGW+XSFCdsoNLTdm91B9Oimj8M9s/4alXBycP6HLeYC5UIdg8L6Erf9nMT+/RIHMHErqzyl+3hHV/cHMfeOUv0b2/YLVi4jMPSeK261dYweLYJRioirTzPKEhBfDqtprcpBd+x0MdK/d8zVrKCvkhBr/Fv8aZAnb+5038lRzKOI1HUsO6z8aCNKlZKyqE2rjogesfXz03ZtfO/+A121YcInR71rSlKzihOyv6aGrIgUDXzpewwuVTLaU9goTsBhYFAI8ZMqZjQarc+SM7rgtVIVZkRrhs2/VGpULOsxI6592R0ond9+IfeVhjOOPiZG5lJYG0D/ee4fFDcFK0VaScua/w69WkJ0ZfHePmzn7hnzOI0AaPh5BNbuqoPjz6K5KJgrs29dU+0mtEmggKJ87RT2Y4HmzkCyI0Ao6iquYkdOeBTRW71/MkYNVE9qyEhikoe9pA4SRjAa8UH3LkOhgH9mLRdbLf/K8jJikc1q4UZ7Oa1F2cGLB920HRijeF95c5oT87MOIJKRmz3njO9rUAWDku+L7hbzG8bVRzQQtCXy7MkC4Ugm9Q8KQqaTs3L+FwVJe1R+rSRlwDFunYyplc1+y8SOWJ66TXgh1W/Vyk21cPRvdVkhoVK3iO0LJg94zX/8kLnUD6dP4brBidX4tnv1v5UOoQAt3hDAmOQ84Y3z8kS4IXCL3vxcd5CKrq+44mPEfojPFPCxercu8WSyfG8dXzukyP4os+/PfcghL47oW9W6SvdS8ROmlQT3bJv1f5PUcbniL0tYrj0sVqyEmyXFDowwEpbRV/0DnE8+alCmn5Lpj6vELoSpsBUV6FpwiNeAbRYiFbAoeVjs8kpqrAgbEjXUjyvbz3xjxwXf/b4mwM1RIvVEKf2rxU+drFCp4itCzG+Pjn7/A4BcuFTejOi6RgHJibrL4Lz1rwdYs/F2c1w/vodkIXLp+qJEhIFTxF6LM7VwsXDVU9b1+5aGmq8r815LdxdqyyJEFnp4wsgxv342ZC+98aIg9W0hR6EHrLso6oO1FMBk73waVeYb04NOMF4ViQxp2v615Cy02YmRP6s1sNlcrXLNbwFKERSCRTOQLfgZ6MMlsgMXRlxHMge6TzWLBXg6gHJz/LHTKI34UeLno9u1XlkGXFHBjxxAOWmniCNofCaF4Xr243HgqBox9Pf+CeUob1dqTOhlfhKUJD6oiIBbParfrI8wBFQH6hW812Afc53OZ5C8by4jYIiVV9TyrhKUJbOVYu7N0aleshsF+mo6qeC4LhfUKXfvWh1PVtp6JnKLjv+hZvIOToqZ4LgqF5cNLu9Y5eq3zXF64OTiIY3ic0rBCy8gA8Taoo05HrIKwz2uGjBMPxOfAcoQEE2MskJwLzI62n1lJWZBngryqjmWDoSWgAIaEywiGFCq7wcMa9dOhXbsOWjd05zoNguGoOPEtoJKtaVrZP6M7jGEI1rcEkWLj0DcscPDgsrl8oVf7sBEM/QgMoKwC9WUrq9gpFyIJGYNPlgjRWsm4BT3TFv/h/tGLA30MqY1CQpvyZCYa+hO6wE8eg0Ey07NwEw9E58DyhgdrMHy37AUZcCuzAD8qfkWDED6EBFFVEcUUnyZw+7h/a5+CZmkEbQgMoFetIOd3hj90vp9teNoxgeGYOtCJ0cB4gqnnaLa+L78O1Hq1Ap1ih7Xoj96giGRgOItXluWIJLQkNoALn0RXTpZFyD1kxEnrw7ztZQznWaLveyE5v/eihNxRqcZTvWutoyw23QktCI84CJcHCUTdQUNGL8cRQt/ySZN4AUH4M4aaq7zWa0I7QcEtHWvwcv/eKexsRgfBuZkz8V0jPhnxK1fccTWhF6KvninnlUScsHHB/I6ZD9TNJ0drMcyhllZ18MiT0YOW712kbXKUNoRELLWv+2KEnD+rJcwhz5rzI2yp0LgXWGSgr5nSMtVOHXjxDJBs2552XPH/41ZrQKLpoRWTUouvcrg3t3/C5FbExrupnCwbs4uiv6MRbKF1DO7sWhIbEknkK4enrqoUazFuyWsoYF+OrfsZAljeaWTpBZl870P8l3K4EboQWhEaTGtmCXdwXWmV5dJCSjeGGdCs4ebpSqXxBSBvTl/clTBpsrVZx1WrKv9mdplrlz+gEPE9o1NeQdZlCuzQnemojbFS1Ln3ii/mWpEROZfa0gVy35vVC2m3O6INYm57Is2ysfo/Ou6rX0gl4ntC8j4hEbw6ulhQK0MpC5ohBAJSqZ0RMtyxMNmlgd1a4ZDK7dl5QWKa1mV3OT+XhABd821jpV4ukz5c8+FF2vfKk8vU0453QhcumOCKdA8hfMFY4HjoCqHpG1NvoSm1A/uO5oMb03BLSqbESvlOwdLJ0DBW9uZ2GpwkNV68sXYq3oghjTEhi0XiwLKhynNixrde1dyCQbUwgZ94I4edoYuT1uA9PE7qpxC/19IVbdRNVTGXZK3DcxPoZL+ftD5nMvnb7MpKErb6D0mkybypUFNXrGreErti9QbgoqNAfybiHZw0Tjos0rlg/o5V9XZSpkzykF6tJS+zyOwVLJgnHLPt2pfJ1jVtCy6qCRhqvICORCj3ablvjzEkDeG2Srr6DFhVd9aLxIjxNaLxeRYsSbgmDANCHz6pDayyRv3CcLUKf3rqc95KBF9DqO6icKvrbkYWvK1/XuCU04nxFi3KtPDJdF7qyaFzUm3YLoVMEVZ38bw/hdnn8DrowOnrJvkOEdhlw6BPph7A/wzIQydhwogjjOxK687hjN6gcZds/5eoBHCYoulP+vy8fem7UGpF9B84XUjlcBNRBlnnMnBhf9spuKSv87XutzbwRUXNpLk8qQAw1gP/GZ4EmRZEAxBXdB+zJkYxbsHgiHQrdBJk5C84EJ8aX2WpPrH2Xt7nAwUpWzDEYCHpCyCr6csMqg5YZbTdCzxrBBhGqHMN6PxQ9aIYIbLSUoWKzHYr3qF7buNSh67LE7SkgeZwY/8iiCbYOY3YAR0n29IT7DT5vWAfaw9Gx/yWxY6V41cMNjswIPI8oreb1FC3PEhrFX0SLgp4jToxf9NGbUSN0MFJH92V3DWu9/NjKmdLfo9GRnee6sHerdKxwN4ib4FlCyxamc9PMcJE3f3RMCA1kTX2eR8XJ7gXxyggeEv0WwUawu3eVUtXW2sSdJtLgpCG9tChE2U03L+HJDc6EQR6ePTxmhAbgnYTbXXY/Jevet/x99tTnuYcQcdOwwyPCDv/eabzIP8+a8h/L3zs1b6rhWULLusGiLoUT4xctF0fxifRhkAVOHpjGAPw3PrObsIt45hsXy4T3gwB8BOJ3OU5CJ1NmCIUss7t4Q3gJniW0zD3tVA4gDmyi8TMm9OcdZGENuN1Y1eU4+A6+i9+gWHpXhW8OjOzDqx6JxqIULIMI7bYNc6uhivlnDrUkNaL9oFKJKh3xJFkLt7bPBtLHPaVdX0OS0AreALBDW1kuAkA6lShkFeUHcue+HBGZc+aN8HTZMyK0y1QaWB1CiaSDAwQHvM5ubWyK0o0fSh0kPglgzTi+Zp7nA/mJ0C4jdLD5sau2Glw9GNuPfxeOD+jSkUpo/8whWja4J5VDMaEBHBpDrbeRNvZJlmxTKvskQPqaFwtTEqFdTmjgRvUZLjWdIKrPBlACItROYV4ASWiXEDqgF8O6Ea1+MT4JdOqMS4R2EaEDgI4Mm7UdUiJs9uT6D1hV8rc8eB9RevgX/4/P8Xer36usO0KE1pzQwTX3ZH3Ng60WVb7tXVfnb21mVUnbLPuX61DhnyS0iwkdIKIsbgWoStpua7yqpO3SsVA5SjUhidAaS+gHmotK6lfblqqtzfx3ovEu7N2inJBE6DggNLJdRPdS9u1njqZ1HXUolpwI7ULCuYnQh6YPcjRd6nJ+qnC8QzNeUE7ISEE6tAcILbNQwBoSznjXK0+KLSXjn1ZOSCJ0HEhoWU7hnSZ5QoBpgduN1dJijaoJSYSOA0LLYqjDdYa0tTYJx8N1VBOSCB0HhJaZ2dw2pukCkA5NhGZEaBfsxHiycpCENkhCE6GNmG8SN4BUDpLQjAjtgp1IKgcdCk2S0O7ZMHZAOrRBKofb3wBEaIN0aFI5yA5t0qGQJLQZIzXGDSArB6kcjAjtgp1IVg6ycpgkod2zYehQaJDKQRKaDoUm6dDuVGlIQhskoUlCk4Q2SUKThDajYLZDtgxKiDWd8PPWF9X7drLajN2804BKY0HUzHatNWXs/M+beClYpMfjYZGcaZzK57lw6AUSyfhk5YiOlaO+nZzliet4T3CU/EWrPN5m443nWOqoPpbVUvH3lrIivQh9pThb2Gf6oZSfQT151U00sUShwvwFY3kqPRrkoCUECqyghGxtemJ7eatU3qH16rljvLxVvMdDQzCgJG5wJ9vajN28QhIIiTnEPKG4esGSSSx3/kieQZ4xvn+XaxMJUKhdK0LL0u5jgQMjnuDXx+Khgc+Rha+zwmVTOIpXzuISByjdtJid2ryUA28RoHzXWr6BgCOSpvH4PPCdzgCZAPQODHyGTRkYH42OAtcETqyZ13E/Rz+d0XGfvPnQ3Jf5c6ALraq59IUJdM/VitChtAwm6DsHWajopBOhVUpowiNK5wD6NYpMxqUOTfDuHKQMf4ylv/Ykr46K0r9FK6axU18vUd5VK7pWjp82stJNS1jx57P5oSRn7iu8ySP6hcS6qDfhEbFEHdSTpQx/nGWMe4qXAst7f0z7wXwBr51XuWczq0lP5GXH0FKuteYsu9dSr5S0SggdCu5dbWA36yp4GVec0mHJqE7ZwSp2r2dntq3gk1q8ag4/KMECgg0BdSZz4jMsbUw/XuknlE6pugFnFDw7JCQsFpgTtFbOnf8qFxw4/KLVMSwysHagfjQKmsMK0lRymF2rOM5uXqpwNTE9SWjHNkZLPe/YipptsIE2lfj54gF1Wb90WB+wsAHrQ4flYefqDqtD6cZFHVaHcFC4fOp9a8qqOR2fYVMGxj+9ZVnHdQFIv8D9VCd/13GfDXkpXCLCHNdy9ih/LvQUDLf0lxlH0ILQBJoDkwhNJDA1nAOS0C5YBIJBhCYS0EYwSUITCUzN54BUDhcsAsEgQhMJaCOYJKGJBKbmc0AqhwsWgWAQoYkEtBFMktBEAlPzOSCVwwWLQDCI0EQC2ggmSWgigan5HJDK4YJFIBhEaCIBbQSTJDSRwNR8DkjlcMEiEAwiNJGANoJJEppIYGo+B6RyuGARCAYRmkhAG8EkCU0kMDWfA1I5XLAIBIMITSSgjWCShCYSmJrPAakcLlgEgkGEJhLQRjBJQhMJTM3ngFQOFywCwSBCEwloI5gkoYkEpuZzQCqHCxaBYBChiQS0EUyS0EQCU/M5+D81OW62YrARggAAAABJRU5ErkJggg==">
<link rel="icon" href="data:image/png;base64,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">
<style>
/*__FONTS__*/
/* 设计说明见 project-docs/阶段3-视觉改版.md，评审见 阶段3.6-视觉评审.md
   方向：温暖手账。第一档修订（2026-12-01）：
     1. 删眉标  2. 去渐变  3. 投影 17→0  4. 去 1/2/3 编号
     5. 字号收到 5 档  6. h1 提到 44-48px  7. 中西文自动间距
   层次靠"色阶分面"而不是边框和投影：地面 → 内嵌面板 → 纸面，三级。 */
:root{
  /* 三级表面。地面 #FDF6EF 不动（已定为决策）。
     内嵌面板用更暖更深的沙色，纸面用白——不再靠 1px 边框和投影区分 */
  --bg:#FDF6EF;        /* L0 地面 */
  --panel:#F5E9D7;     /* L1 内嵌：胶囊、选项卡、输入框、分段轨道 */
  --paper:#FFFFFF;     /* L2 纸面：结果纸、下拉面板 */
  --ink:#2C2620; --ink2:#6B6157; --ink3:#8B8073;
  --line:#E8D8C3;
  --accent:#DD6E42; --accent-deep:#B44E28; --accent-soft:#FAE3D5;
  /* 强调色上的文字用更深一档，保证 4.5:1 以上 */
  --accent-ink:#9A3F19;
  /* 5 档字号，一页封顶。原为 8 档（16/15/13.5/13.3333/12/11.5/17/32） */
  --t-1:12px;   /* 标注、元信息 */
  --t-2:14px;   /* 界面正文、胶囊、译文 */
  --t-3:16px;   /* 区块标题、主按钮 */
  --t-4:20px;   /* 英文句子 */
  --r-sm:8px; --r-md:12px; --r-lg:18px;
  --ease:cubic-bezier(.22,.61,.36,1);
  --f-sans:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
  --f-serif:"SerifEN","Iowan Old Style",Palatino,Georgia,"Songti SC",serif;
  --f-hand:"HandCN","Songti SC","STSong",serif;
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;padding:0}
body{
  background-color:var(--bg);
  /* 纸纹由 paper_uri() 生成：三层噪声、暗斑与亮斑取反，平均明度不变。
     原来这行是单层灰噪 opacity .30——均匀噪点读作"数字感"，正是要修的东西。 */
  background-image:url("__PAPER_GROUND__");
  background-size:240px 240px;
  color:var(--ink); font-family:var(--f-sans);
  line-height:1.7; -webkit-font-smoothing:antialiased;
  /* 中西文之间自动留 1/6 em。不支持的浏览器忽略，不降级出错 */
  text-autospace:normal;
  padding:0 0 env(safe-area-inset-bottom);
}
img{max-width:100%;height:auto}
::selection{background:var(--accent-soft);color:var(--accent-ink)}
.wrap{max-width:620px;margin:0 auto;padding:26px 20px 56px}

/* ---------- 头部 ---------- */
/* 眉标已删。原来是「DAILY PHRASES · 亲子口语」11.5px 加宽字距的小标签，
   属于设计规则里明禁的 eyebrow。信息量接近零，直接去掉。 */
.hero{padding:8px 0 0}
.hero h1{
  font-family:var(--f-hand);font-weight:400;
  /* 原 32px。与正文字号 2.0 倍，层级拉不开；提到 44-48px 后是 3.1-3.4 倍 */
  font-size:clamp(44px,11.3vw,48px);line-height:1.3;
  margin:0 0 14px;letter-spacing:.3px;color:var(--ink);
}
.hero p.sub{margin:0;color:var(--ink2);font-size:var(--t-2);line-height:1.75;max-width:26em}
/* 首屏插画与副标题同排。单独一行会多占 90px、而且在宽屏上飘在右边很孤立；
   同排后首屏少 60px，插画也跟文字有了关系。 */
.heroFoot{display:flex;align-items:flex-start;gap:12px}
.heroFoot .sub{flex:1 1 0;min-width:0}
.heroArt{flex:none;margin:-4px -2px 0 0}

/* ---------- 分段 ---------- */
/* 编号圆点已删。三个步骤原来带 1/2/3 圆点，属于明禁的索引编号；
   改成纯文字标题，靠间距分组。结果卡里的句子序号保留——那是功能性的。 */
.block{margin-top:34px}
.step{display:flex;align-items:baseline;gap:9px;margin:0 0 12px}
.step b{font-size:var(--t-3);font-weight:600;letter-spacing:.2px}
.step span.tip{margin-left:auto;font-size:var(--t-1);color:var(--ink2)}

/* ---------- 胶囊 ---------- */
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{
  background:var(--panel);color:var(--ink);
  border:0;border-radius:999px;padding:9px 15px;font-size:var(--t-2);cursor:pointer;
  font-family:inherit;line-height:1.2;
  transition:transform .16s var(--ease),background .16s var(--ease),color .16s var(--ease);
}
.chip:hover{transform:translateY(-1px);background:#F1E2CB}
.chip:active{transform:translateY(0)}
/* 选中态不用色块压满，改成"点亮成纸面 + 强调色文字"。
   这样全页只有一个实心强块（主按钮），不会被 12 个选中胶囊瓜分注意力 */
.chip[aria-pressed="true"]{
  background:var(--paper);color:var(--accent-ink);font-weight:600;
}

/* ---------- 搜索 ---------- */
.search{
  width:100%;border:0;background:var(--panel);
  border-radius:var(--r-md);padding:12px 15px;font-size:var(--t-2);
  font-family:inherit;color:var(--ink);outline:none;
  transition:background .16s;
}
.search::placeholder{color:var(--ink3)}
.search:focus{background:var(--paper);outline:2px solid var(--accent);outline-offset:0}
.line-btn{
  background:none;border:none;color:var(--accent-ink);font-size:var(--t-1);
  font-family:inherit;cursor:pointer;padding:9px 0 0;font-weight:600;
  text-decoration:underline;text-underline-offset:3px;text-decoration-thickness:1px;
  text-decoration-color:rgba(154,63,25,.35);
}
.scene-panel{
  display:none;margin-top:11px;max-height:280px;overflow:auto;
  border-radius:var(--r-md);background:var(--paper);padding:14px;
}
.scene-panel.open{display:block}

/* ---------- 儿歌：横滑歌单 ---------- */
/* 按歌名选歌，所以这里是"歌单"不是"分类卡"：一行横滑、卡上只有英文歌名。
   右边缘不留内边距，最后一张会切在屏幕边上——这是免费又准确的横滑提示，
   比加一排小圆点或"→"箭头都省。 */
.rail{
  display:flex;gap:9px;
  overflow-x:auto;overscroll-behavior-x:contain;
  scroll-snap-type:x mandatory;-webkit-overflow-scrolling:touch;
  margin-right:-20px;padding:2px 20px 2px 0;
  scrollbar-width:none;
}
.rail::-webkit-scrollbar{display:none}
.song{
  flex:0 0 auto;width:132px;scroll-snap-align:start;
  display:flex;flex-direction:column;gap:7px;
  background:var(--panel);border:0;border-radius:var(--r-md);
  padding:10px 11px 11px;min-height:92px;
  cursor:pointer;text-align:left;font-family:inherit;
  transition:transform .18s var(--ease),background .18s var(--ease);
}
.song:hover{transform:translateY(-2px);background:#F1E2CB}
.song:active{transform:translateY(0)}
/* 图标 = 分类戳（洗澡/睡前/吃饭/社交/动作），不是"这首歌的插画"。
   卡片小，图标也从 38 收到 30，笔画宽度靠 viewBox 等比缩，不加粗。 */
.song .ic{color:var(--accent);display:flex;margin-left:-4px;flex:none}
.song em{
  font-family:var(--f-serif);font-style:normal;
  font-size:var(--t-2);line-height:1.34;color:var(--ink);letter-spacing:.1px;
  margin-top:auto;
  /* 长歌名（This Is the Way We Go to Bed）在 110px 里会折三行，
     默认断法是最后一行剩一个孤词。balance 让各行长度接近 */
  text-wrap:balance;
}
/* 选中态沿用胶囊的规矩：点亮成纸面 + 强调色文字，不再加边框或对勾 */
.song[aria-pressed="true"]{background:var(--paper)}
.song[aria-pressed="true"] em{color:var(--accent-ink)}
.song[aria-pressed="true"] .ic{color:var(--accent-deep)}
.rail-foot{
  display:flex;align-items:baseline;justify-content:space-between;
  gap:10px;margin-top:10px;
}
/* 这行是元信息，不是装饰。用 ink3（#8B8073）在奶油底上只有 3.5:1，
   12px 小字撑不住，退一档到 ink2 */
.rail-foot span{font-size:var(--t-1);color:var(--ink2)}
.more{
  background:none;border:0;padding:0;font-family:inherit;
  font-size:var(--t-1);font-weight:600;color:var(--accent-ink);cursor:pointer;
  text-decoration:underline;text-underline-offset:3px;text-decoration-thickness:1px;
  text-decoration-color:rgba(154,63,25,.35);
}
/* 全部歌名（50 首才用得上）：纸面上排成一列，靠行距分组，不用分隔线 */
.song-list{
  display:none;margin-top:11px;
  background:var(--paper);border-radius:var(--r-md);
  padding:12px 14px;max-height:280px;overflow:auto;
}
.song-list.open{display:block}
.song-list button{
  display:block;width:100%;background:none;border:0;padding:4px 0;
  font-family:var(--f-serif);font-size:var(--t-2);color:var(--ink);
  text-align:left;cursor:pointer;line-height:1.5;
}
.song-list button:hover{color:var(--accent-ink)}
.song-list button[aria-pressed="true"]{color:var(--accent-ink);font-weight:600}

/* ---------- 年龄：分段控件 ---------- */
.seg{
  display:flex;flex-wrap:nowrap;gap:4px;
  background:var(--panel);border-radius:999px;padding:4px;
}
.seg .chip{
  flex:1 1 0;min-width:0;
  border:0;background:transparent;border-radius:999px;
  padding:9px 2px;font-size:var(--t-2);color:var(--ink2);justify-content:center;
}
.seg .chip:hover{transform:none;background:rgba(255,255,255,.55)}
.seg .chip[aria-pressed="true"]{background:var(--paper);color:var(--ink);font-weight:600}

/* ---------- 主按钮 ---------- */
/* 原来是 135deg 渐变 + 顶部高光 + 双层投影，三样都在禁列。
   改成一个实色块，它就成了全页唯一的强对比面 */
.go{
  width:100%;margin-top:38px;border:none;border-radius:var(--r-lg);padding:18px;
  background:var(--accent-deep);color:#fff;
  font-size:var(--t-3);font-weight:600;font-family:inherit;cursor:pointer;
  letter-spacing:.6px;
  transition:background .16s var(--ease),transform .16s var(--ease);
}
.go:hover{background:#9E441F}
.go:active{transform:translateY(1px) scale(.995)}
.hint{
  margin:13px auto 0;font-size:var(--t-1);color:var(--ink2);
  text-align:center;line-height:1.8;max-width:25em;text-wrap:pretty;
}

/* ---------- 结果：一张纸 + 虚线分隔 ---------- */
.result{margin-top:38px;position:relative}
.rhead{display:flex;align-items:baseline;justify-content:space-between;gap:10px;margin-bottom:13px}
.rhead h2{font-size:var(--t-3);margin:0;font-weight:600;letter-spacing:.2px}
.rhead span{font-size:var(--t-1);color:var(--ink2);flex:none}
/* 纸面靠"白"这一级色阶从奶油底里浮出来，不用投影也不用边框。
   全页零 box-shadow——静止元素不该有影子 */
.sheet{
  position:relative;background:var(--paper);
  /* 纸面比地面多一档纹理：手账里纸是有纤维的，桌面没有 */
  background-image:url("__PAPER_SHEET__");background-size:240px 240px;
  border-radius:var(--r-lg);padding:4px 18px;
}
/* 5 句之间的虚线是列表分隔，承担"这是 5 条"的信息，不是装饰线。删掉后
   5 段会粘成一坨，读者分不清边界。故对这条 hairline 显式豁免。 */
.card{
  padding:15px 0;position:relative;border-bottom:1px dashed var(--line); /* taste-skill-ignore */
  animation:rise .42s var(--ease) both;
}
.card:last-child{border-bottom:none}
@keyframes rise{from{opacity:0;transform:translateY(9px)}to{opacity:1;transform:none}}
.card .top{display:flex;align-items:center;gap:8px;margin-bottom:8px}
.num{
  width:22px;height:22px;border-radius:7px;background:var(--accent-soft);
  color:var(--accent-ink);font-size:var(--t-1);font-weight:700;
  display:flex;align-items:center;justify-content:center;flex:none;
}
.turn{
  font-size:var(--t-1);color:var(--ink2);letter-spacing:.2px;
  background:var(--panel);border-radius:999px;padding:2px 9px;
}
.say{
  margin-left:auto;border:0;background:var(--panel);
  border-radius:var(--r-sm);width:32px;height:32px;cursor:pointer;color:var(--accent-ink);
  display:flex;align-items:center;justify-content:center;flex:none;padding:0;
  font-size:var(--t-1);
  transition:background .16s,transform .16s var(--ease);
}
.say:hover{background:var(--accent-soft)}
.say:active{transform:scale(.94)}
.en{
  font-family:var(--f-serif);font-size:var(--t-4);line-height:1.5;
  margin:0 0 6px;letter-spacing:-.1px;color:var(--ink);
}
.cn{font-size:var(--t-2);color:var(--ink2);margin:0;line-height:1.7}

.acts{display:flex;gap:10px;margin-top:18px}
.acts button{
  flex:1;border:0;background:var(--panel);border-radius:var(--r-md);
  padding:14px;font-size:var(--t-2);font-family:inherit;color:var(--ink);
  cursor:pointer;font-weight:600;
  transition:background .16s,transform .16s var(--ease);
}
.acts button:hover{background:#F1E2CB}
.acts button.primary{background:var(--ink);color:#FFF9F1}
.acts button.primary:hover{background:#1B1713}
.acts button:active{transform:translateY(0);opacity:.9}

.foot{
  /* 原来有一条 border-top 收尾。纯装饰线，删掉后靠 56px 间距分隔，够了 */
  margin-top:56px;
  font-size:var(--t-1);color:var(--ink2);line-height:1.9;
}
/* 页脚说明：讲"以后还会有什么"。只用加粗小标题带出，不加背景块——
   页面已有地面/面板/纸面三级色阶，再加一层表面反而乱。字号沿用 --t-1，不新增档位 */
.future{margin-top:22px;max-width:34em}
.future b{
  display:block;margin-bottom:5px;
  font-size:var(--t-1);font-weight:600;color:var(--accent-ink);letter-spacing:.2px;
}
.future p{margin:0;font-size:var(--t-1);color:var(--ink2);line-height:1.95}
.toast{
  position:fixed;left:50%;bottom:36px;transform:translateX(-50%) translateY(14px);
  background:rgba(44,38,32,.94);color:#FFF9F1;font-size:var(--t-2);
  padding:11px 19px;border-radius:var(--r-md);opacity:0;pointer-events:none;
  transition:.22s var(--ease);z-index:9;white-space:nowrap;
}
.toast.show{opacity:1;transform:translateX(-50%) translateY(0)}

:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:4px}
@media (min-width:620px){.block{margin-top:44px}}
@media (max-width:400px){
  .wrap{padding:22px 16px 46px}
  /* wrap 的左右内边距降到 16，歌单的出血量要跟着改，否则右边多出 4px 白边 */
  .rail{margin-right:-16px;padding-right:16px}
  .song{width:124px}
}
@media (prefers-reduced-motion:reduce){
  *{animation-duration:.01ms !important;transition-duration:.01ms !important}
}
/* 三个入口共用一行，展开内容占满下一行。 */
.tools{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));align-items:start;margin-top:6px;font-size:var(--t-2)}
.tools>details{display:contents}
.tools>details>summary{grid-row:1;text-align:center;list-style:none;white-space:nowrap}
.tools>details>summary::-webkit-details-marker{display:none}
.tools summary,.textBtn{cursor:pointer;color:var(--accent-ink);padding:10px 0;min-height:44px}
.tools>details[open]>summary{font-weight:600;text-decoration:underline;text-underline-offset:6px}
.tools .drawer{grid-column:1/-1;grid-row:2;padding:12px 16px;background:var(--paper);border-radius:var(--r-md)}
.tools p{margin:4px 0 10px;overflow-wrap:anywhere}
.tools .chips p{width:100%}
.tools .chip{min-height:44px;white-space:normal;overflow-wrap:anywhere;max-width:100%}
.tools+.small+.block{margin-top:16px}
.small{font-size:var(--t-2);color:var(--ink2)}
.textBtn{font:inherit;font-size:var(--t-2);background:none;border:0}
#star{margin-bottom:6px}
#star[aria-pressed=true]{font-weight:600}
#rtitle{overflow-wrap:anywhere}

.tools>details[open]::details-content{display:contents}
.tools>details:nth-child(2)>summary{grid-column:2}
.tools>details:nth-child(3)>summary{grid-column:3}
.tools>details:first-child>summary{grid-column:1}
.tools>details[open]{grid-column:1/-1}
</style>
</head>
<body>
<!-- 蜡笔抖边滤镜。全页共一份，5 个主题图标和首屏插画都引用它。
     feDisplacementMap 用低频噪声推源图形的边缘，做出蜡笔压在纸纹上的毛边。
     注意 filter 里的 baseFrequency 是 userSpace 单位，会随 viewBox 缩放，
     所以 44 网格的图标用 scale 1.7、100 网格的插画用 2.2，比例上才一致。 -->
<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>
<filter id="crayon" x="-16%" y="-16%" width="132%" height="132%">
  <feTurbulence type="fractalNoise" baseFrequency=".8" numOctaves="3" seed="7" result="t"/>
  <feDisplacementMap in="SourceGraphic" in2="t" scale="1.7"
    xChannelSelector="R" yChannelSelector="G"/>
</filter></defs></svg>
<div class="wrap">

  <div class="hero">
    <h1>亲子英语智能库</h1>
    <div class="heroFoot">
      <p class="sub">每天1个场景+5句话，亲子口语超轻松</p>
      <div class="heroArt">__HERO_ART__</div>
    </div>
  </div>

  <nav class="tools" aria-label="常用入口">
    <details id="starPane"><summary>我的收藏 <span id="starCount"></span></summary>
      <div class="drawer"><div class="chips" id="stars"></div></div>
    </details>
    <details id="recentPane"><summary>最近使用 <span id="recentCount"></span></summary>
      <div class="drawer"><div class="chips" id="recent"></div>
        <button type="button" id="clearRecent" class="textBtn" hidden>清空最近使用</button>
      </div>
    </details>
    <details id="homeHelp"><summary>添加到桌面</summary>
      <div class="drawer">
        <p id="wechatHelp" hidden>在微信里，先点右上角「…」，选择用浏览器打开。找不到时，复制链接到手机浏览器。</p>
        <details id="iosHelp"><summary>iPhone · Safari</summary>
          <p>在 Safari 打开本页，点「分享」→「添加到主屏幕」→「添加」。找不到时，向下滑到「编辑操作」里找。</p>
        </details>
        <details id="androidHelp"><summary>安卓 · Chrome 或系统浏览器</summary>
          <p>打开浏览器菜单，选择「添加到主屏幕」或「创建快捷方式」，按提示添加。不同机型的名称可能不同，也可以收藏网页。</p>
        </details>
        <p>建议命名为「亲子英语」。添加后，从桌面打开一次，再设置年龄和收藏。</p>
        <p class="small">年龄、收藏和最近记录只保存在当前入口。换浏览器、换手机或清除数据后，可能看不到原记录。</p>
      </div>
    </details>
  </nav>
  <p class="small" id="storageNote" role="status" hidden></p>
  <div class="block">
    <div class="step"><b>今天在做什么？</b></div>
    <div class="chips" id="quick"></div>
    <div style="margin-top:12px">
      <input class="search" id="q" type="search" placeholder="搜场景，比如：洗、剪、睡" autocomplete="off">
      <button class="line-btn" id="allBtn" type="button">看全部场景</button>
    </div>
    <div class="scene-panel" id="panel">
      <div class="chips" id="allScenes"></div>
    </div>
  </div>

  <div class="block" id="songSec">
    <div class="step"><b>或者挑首儿歌</b><span class="tip">可选</span></div>
    <div class="rail" id="rail"></div>
    <div class="rail-foot">
      <span id="songCount"></span>
      <button class="more" id="songAll" type="button" hidden></button>
    </div>
    <div class="song-list" id="songList"></div>
  </div>

  <div class="block">
    <div class="step"><b>孩子多大</b></div>
    <div class="chips seg" id="ages"></div>
  </div>

  <button class="go" id="go" type="button">给我 5 句</button>
  <p class="hint">一句一句说，说完停 3 秒等反应。没反应就自己接下一句，不用追问。</p>

  <div class="result" id="result" style="display:none">
    <div class="rhead">
      <h2 id="rtitle"></h2>
      <span id="rmeta"></span>
    </div>
    <button type="button" class="textBtn" id="star">☆ 收藏场景</button>
    <div class="sheet"><div id="cards"></div></div>
    <div class="acts">
      <button type="button" id="again">换一组</button>
      <button type="button" class="primary" id="copy">复制这 5 句</button>
    </div>
  </div>

  <div class="foot" id="foot"></div>

  <div class="future">
    <b>这个库还在长</b>
    <!-- 段落不要折行：中文里源码换行会渲染成一个空格，句号后面多出缝隙 -->
    <p>儿歌现在还在更新，最后会补到 50 首高频英文儿歌。亲子口语也跟着日常场景继续加。再往后，书单、20 周启蒙计划表、启蒙的认知和方法论都会收进这里，找东西不用翻好几个地方。</p>
  </div>
</div>
<div class="toast" id="toast"></div>

<script>
/*__DATA__*/

var AGE_LABEL = ["0-1 岁", "1-2 岁", "2-3 岁", "3-6 岁"];
var TERM_CN = /[。！？!?…”"'）)】」』~～]$/;

/* song 和 scene 互斥：点歌就把 scene 清空，点场景就把 song 置 -1。
   两者同时有值会让"结果标题到底取哪个"变成隐性规则，早删早省事 */
var state = { scene: "", song: -1, age: 2, variant: 0, used: {} };
var ROWS = [];

function buildRows() {
  var i, r, o;
  for (i = 0; i < DATA.r.length; i++) {
    r = DATA.r[i];
    o = { s: r[0], a: r[1], t: r[2], g: r[3], en: r[4], cn: r[5] };
    ROWS.push(o);
  }
}

function norm(s) {
  return (s || "").replace(/[\s（）()【】\[\]·、,，。.!?？!]+/g, "").toLowerCase();
}
function stripSuffix(s) {
  return s.replace(/[（(](小月龄|1|2|3|爬行期|玩具篇)[）)]/g, "").trim();
}
function words(s) {
  return s.split(/\s+/).length;
}

function matchScene(key) {
  var tgt = norm(key), i, s, hits = [], sset = {}, out = [];
  if (!tgt) return { rows: [], names: [] };
  for (i = 0; i < DATA.s.length; i++) {
    if (norm(DATA.s[i]) === tgt) hits.push(i);
  }
  if (!hits.length) {
    for (i = 0; i < DATA.s.length; i++) {
      s = norm(DATA.s[i]);
      if (tgt && (s.indexOf(tgt) >= 0 || tgt.indexOf(s) >= 0)) hits.push(i);
    }
  }
  if (!hits.length) {
    for (i = 0; i < DATA.s.length; i++) {
      s = norm(stripSuffix(DATA.s[i]));
      if (s && (tgt.indexOf(s) >= 0 || s.indexOf(tgt) >= 0)) hits.push(i);
    }
  }
  for (i = 0; i < hits.length; i++) sset[hits[i]] = 1;
  for (i = 0; i < ROWS.length; i++) if (sset[ROWS[i].s]) out.push(ROWS[i]);
  var names = [];
  for (i = 0; i < hits.length; i++) names.push(DATA.s[hits[i]]);
  return { rows: out, names: names };
}

function songRows(si) {
  var out = [], i;
  for (i = 0; i < ROWS.length; i++) if (ROWS[i].s === si) out.push(ROWS[i]);
  return out;
}

/* 歌名本身就是语料里的一个 scene，于是同一首歌有两个入口：
   点歌单 → state.song >= 0；用搜索框/预设按名字找到 → state.song = -1。
   两条路原来走两套取句阶梯，同一首歌出不同的句子——实测
   「Red Light, Green Light」从搜索进去会借到「Are you ready to take a bath?」，
   从歌单进去不会。这里把"名字就是歌名"也算作选歌，两个入口合流。

   注意合流方向是「搜索向歌单看齐」，不是反过来：不跨场景借句是刻意的设计
   （歌是一整首的单位，别的场景的句子会和歌打架），缺轮宁可给通用句式、
   结果区也如实标「N 句通用句式」。
   代价是「Peek-a-boo」从搜索进去以后不再借到 "Can you blow a kiss? Mwah!"
   ——那句确实贴题。要拿回来得往 supplement.csv 里给它补一句，不是靠放宽匹配。 */
var SONG_SET = null;
function isSongName(name) {
  var k;
  if (!name) return false;
  if (!SONG_SET) {
    SONG_SET = {};
    for (k = 0; k < DATA.songs.length; k++) SONG_SET[DATA.songs[k][0]] = 1;
  }
  return SONG_SET[name] === 1;
}

function groupFor(tags, sceneName) {
  var i, k, j;
  for (i = 0; i < DATA.gb.length; i++) {
    for (j = 0; j < DATA.gb[i][0].length; j++) {
      if (sceneName.indexOf(DATA.gb[i][0][j]) >= 0) return DATA.gb[i][1];
    }
  }
  for (i = 0; i < DATA.gt.length; i++) {
    for (j = 0; j < DATA.gt[i][0].length; j++) {
      if (tags.indexOf(DATA.gt[i][0][j]) >= 0) return DATA.gt[i][1];
    }
  }
  return "generic";
}

function score(r, age) {
  var s = 0, w = words(r.en);
  if (r.a === age) s += 3;
  else if (Math.abs(r.a - age) === 1) s += 1;
  if (w <= 10) s += 2; else if (w <= 14) s += 1; else s -= 2;
  if (TERM_CN.test(r.cn)) s += 1;
  if (r.cn.length < 4) s -= 1;
  if (r.en.indexOf("/") >= 0) s -= 1;
  return s;
}

function rank(list, age) {
  var arr = list.slice(0);
  arr.sort(function (x, y) {
    var d = score(y, age) - score(x, age);
    if (d !== 0) return d;
    return x.en < y.en ? -1 : 1;
  });
  return arr;
}

function rowsWithTags(tags) {
  var out = [], i, j, k, hit;
  for (i = 0; i < ROWS.length; i++) {
    hit = false;
    for (j = 0; j < tags.length && !hit; j++) {
      for (k = 0; k < ROWS[i].g.length; k++) {
        if (DATA.g[ROWS[i].g[k]] === tags[j]) { hit = true; break; }
      }
    }
    if (hit) out.push(ROWS[i]);
  }
  return out;
}

function compose() {
  var i, j;

  /* 1. 句子来源池。选歌时不走 matchScene 的模糊匹配——歌名里带标点和
        大小写差异，模糊匹配可能把别的场景一起捞进来。直接用 scene 下标取，
        保证"点哪首就只出哪首"。 */
  var sc;
  if (state.song >= 0) {
    sc = { rows: songRows(DATA.songs[state.song][3]), names: [DATA.songs[state.song][0]] };
  } else if (state.scene) {
    sc = matchScene(state.scene);
  } else {
    sc = { rows: [], names: [] };
  }
  var sceneRows = sc.rows;
  var sceneName = sc.names.length ? sc.names[0] : "";

  /* 2. 标签池：用选中场景/儿歌自带的标签。这个池子不管选没选都要建——
        第 1～3 轮缺句时靠它跨场景借，歌只有 5-10 句，缺轮是常态。 */
  var tagSet = {}, tagList = [];
  for (i = 0; i < sceneRows.length; i++) {
    for (j = 0; j < sceneRows[i].g.length; j++) tagSet[DATA.g[sceneRows[i].g[j]]] = 1;
  }
  for (var t in tagSet) if (tagSet.hasOwnProperty(t)) tagList.push(t);

  var tagRows = rowsWithTags(tagList);
  if (!sceneRows.length) sceneRows = tagRows;

  var grp = groupFor(tagList, sceneName || (state.scene || ""));

  var out = [], notes = 0, turn, level, cands, same, fbk, chosen, ordered, top, idx;

  for (turn = 0; turn < 5; turn++) {
    same = [];
    for (i = 0; i < sceneRows.length; i++) if (sceneRows[i].t === turn) same.push(sceneRows[i]);

    var near = [];
    for (i = 0; i < tagRows.length; i++) if (tagRows[i].t === turn) near.push(tagRows[i]);

    fbk = [];
    for (i = 0; i < DATA.f.length; i++) {
      if (DATA.f[i][1] === turn && DATA.G[DATA.f[i][0]] === grp) {
        fbk.push({ s: -1, a: -9, t: turn, g: [], en: DATA.f[i][2], cn: DATA.f[i][3], fb: 1 });
      }
    }
    if (!fbk.length) {
      for (i = 0; i < DATA.f.length; i++) {
        if (DATA.f[i][1] === turn && DATA.G[DATA.f[i][0]] === "generic") {
          fbk.push({ s: -1, a: -9, t: turn, g: [], en: DATA.f[i][2], cn: DATA.f[i][3], fb: 1 });
        }
      }
    }
    var basic = [];
    for (i = 0; i < DATA.f.length; i++) {
      if (DATA.f[i][1] === turn && DATA.G[DATA.f[i][0]] === "basic") {
        basic.push({ s: -1, a: -9, t: turn, g: [], en: DATA.f[i][2], cn: DATA.f[i][3], fb: 1 });
      }
    }

    /* 第 4、5 轮是套话，兜底比跨场景更贴；第 1～3 轮必须带场景内容，跨场景排在兜底前。
       选歌是例外：歌是"一整首"的单位，别的场景借来的句子会和歌打架——实测
       「Red Light, Green Light」的"给选择"借到了"要不要洗澡"，因为两句都归在
       instruction 标签下。宁可给通用骨架句，也不让一首歌里冒出别的场景。
       顺带一个好处：缺句多的歌，结果区会老实标出"N 句通用句式"。 */
    var sing = state.song >= 0 || isSongName(sceneName);
    var formulaic = turn >= 3 || sing;
    if (same.length) { level = "同场景"; cands = same; }
    else if (formulaic && fbk.length) { level = "兜底"; cands = fbk; }
    else if (sing && basic.length) { level = "兜底"; cands = basic; }
    else if (near.length) { level = "同标签"; cands = near; }
    else if (fbk.length) { level = "兜底"; cands = fbk; }
    else if (basic.length) { level = "兜底"; cands = basic; }
    else { level = "无"; cands = []; }

    if (!cands.length) { out.push(null); continue; }

    ordered = rank(cands, state.age);
    top = ordered.slice(0, Math.min(6, ordered.length));
    chosen = null;
    for (i = 0; i < top.length; i++) {
      idx = (i + state.variant) % top.length;
      if (!state.used[top[idx].en]) { chosen = top[idx]; break; }
    }
    if (!chosen) chosen = top[state.variant % top.length];
    state.used[chosen.en] = 1;
    if (level === "兜底") notes++;
    out.push({ en: chosen.en, cn: chosen.cn, turn: turn, level: level });
  }

  return {
    rows: out,
    title: sc.names.length ? sc.names.join("、") : (state.scene || ""),
    notes: notes,
    hits: sceneRows.length
  };
}

/* ---------- 渲染 ---------- */
function el(tag, cls, txt) {
  var d = document.createElement(tag);
  if (cls) d.className = cls;
  if (txt !== undefined) d.textContent = txt;
  return d;
}

function chip(text, pressed, onclick) {
  var b = el("button", "chip", text);
  b.type = "button";
  b.setAttribute("aria-pressed", pressed ? "true" : "false");
  b.addEventListener("click", onclick);
  return b;
}

function renderQuick() {
  var box = document.getElementById("quick");
  box.innerHTML = "";
  DATA.quick.forEach(function (name) {
    box.appendChild(chip(name, state.scene === name && state.song < 0, function () {
      state.scene = name; state.song = -1; state.variant = 0; state.used = {};
      renderQuick(); renderSongs(); renderAll(""); lift();
    }));
  });
}

/* 儿歌图标：手绘蜡笔，不是线性图标库。
   每个图标三道叠涂 —— 下笔（宽/淡/偏移）→ 中间（带 dasharray，顶出笔宽起伏）
   → 收笔（窄/实）。单道等宽 stroke 在 30-38px 下就是"矢量感"的来源；
   蜡笔的识别特征恰恰是**笔宽不均**，SVG 不能沿路径改宽度，就用一道
   带 dasharray 的中层去顶出鼓包。
   这里的顺序 = SONG_ICON_RULES 里的编号，对不上会串图。 */
var ICON = [
  /* 洗澡：浴缸 + 龙头 + 泡泡。泡泡 r1.4-1.9，再大就读成"锅里煮东西" */
  {thick:['M9 25.5h26v4.6a13.2 13.2 0 0 1-26 0z',
          'M13.6 34.4 11.4 39M30.4 34.4 32.6 39',
          'M22 9.6v5.4M22 9.6h6.2a2.4 2.4 0 0 1 0 4.8h-1.4'],
   thin:['M16.2 20.4a1.9 1.9 0 1 1 0-.1',
         'M21 18.2a1.4 1.4 0 1 1 0-.1',
         'M25.4 20.6a1.7 1.7 0 1 1 0-.1']},
  /* 睡前：月牙 + 两颗小星 */
  {thick:['M30.5 9.4a14.6 14.6 0 1 0 .3 25.2 11.6 11.6 0 1 1-.3-25.2z'],
   thin:['M11.5 12.2v4.6M9.2 14.5h4.6',
         'M11 22.6v3M9.5 24.1h3']},
  /* 吃饭：碗 + 碗口弧 + 两缕热气。勺子试过，"柄 + 圆头"在 44px 里必读成棒棒糖 */
  {thick:['M8.6 22.6h26.8c0 8.2-6 13.2-13.4 13.2S8.6 30.8 8.6 22.6z',
          'M17 35.6h10'],
   thin:['M8.6 22.6c4.4 1.6 8.9 2.4 13.4 2.4s9-.8 13.4-2.4',
         'M17.6 17.8c-1.9-2.3 1.9-3.5 0-6',
         'M24.4 17.4c-1.7-2 1.7-3.1 0-5.3']},
  /* 社交：一个带尾巴的气泡 + 两行"话"。
     原来是「气泡 + 抬头看的孩子」，38px 下成立；缩到歌卡的 30px 后，
     孩子的圆头和气泡的左下角粘成一团，读作一个带小土堆的怪东西。
     去掉孩子、把气泡放大到几乎撑满网格，反而在 30px 下一眼就认得出。 */
  {thick:['M12 11h20a7 7 0 0 1 0 14h-5l-6.5 7V25H12a7 7 0 0 1 0-14z'],
   thin:['M17 16.2h11', 'M17 20.2h7.5']},
  /* 身体动作：举手跳起来的小人（原来这里是火柴人，改掉 T 字姿势） */
  {thick:['M22 8.2a3.1 3.1 0 1 1 .1 0',
          'M22 11.8v8.6',
          'M22 14.4 16.6 10.4M22 14.4 27.4 10.4',
          'M22 20.4 17.8 30M22 20.4 26.2 30'],
   thin:['M16.6 10.4c-1.5.2-2.6.7-3.4 1.4M27.4 10.4c1.5.2 2.6.7 3.4 1.4']}
];

/* 用 DOM 构造三道叠涂的 SVG，不走 innerHTML —— 拼字符串再灌 innerHTML
   会被页面质量检查按 XSS 拦（PQ005）。这里的路径虽然是常量，但用
   createElementNS 更稳，也省一次 HTML 解析。 */
/* 命名空间里的两个斜杠必须写成 \u002f 转义：页面质量检查的注释剥离
   不认字符串字面量，遇到 // 会把行尾当注释吃掉，报成"未闭合字符串"。 */
var SVGNS = "http:\u002f\u002fwww.w3.org\u002f2000\u002fsvg";

function svgGroup(attrs, paths) {
  var g = document.createElementNS(SVGNS, "g"), k, i, pa;
  for (k in attrs) {
    if (attrs.hasOwnProperty(k)) g.setAttribute(k, attrs[k]);
  }
  for (i = 0; i < paths.length; i++) {
    pa = document.createElementNS(SVGNS, "path");
    pa.setAttribute("d", paths[i]);
    g.appendChild(pa);
  }
  return g;
}

/* size 默认 38；歌卡里用 30。viewBox 固定 44，缩小时笔画跟着等比变细，
   这里不为了"看起来一样重"去加 stroke-width——那会让图标在 30px 下糊成一团 */
function iconSVG(a, size) {
  var px = String(size || 38);
  var svg = document.createElementNS(SVGNS, "svg");
  svg.setAttribute("viewBox", "0 0 44 44");
  svg.setAttribute("width", px);
  svg.setAttribute("height", px);
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("aria-hidden", "true");
  /* 下笔：宽、淡、略偏移，用固定深褐，卡片选中变色时底边仍是暖的 */
  svg.appendChild(svgGroup({
    filter: "url(#crayon)", "opacity": ".42", "stroke-width": "3.6",
    stroke: "#5A4632", transform: "translate(.85 .62)"
  }, a.thick));
  /* 中层：等宽 + dasharray，顶出笔宽起伏（蜡笔的识别特征） */
  svg.appendChild(svgGroup({
    filter: "url(#crayon)", "opacity": ".5", "stroke-width": "2.7",
    stroke: "currentColor", "stroke-dasharray": "5.5 2.4 3.2 1.6"
  }, a.thick));
  /* 收笔：窄、实，带细节笔画（泡泡、热气、星、气泡里的字） */
  svg.appendChild(svgGroup({
    filter: "url(#crayon)", "stroke-width": "1.95", "opacity": ".96",
    stroke: "currentColor"
  }, a.thick.concat(a.thin)));
  return svg;
}

/* 一行横滑在 390px 上能露出七张卡，都看得见时"全部"就是个死胡同。
   歌数超过这个值，出口才自己长出来 */
var RAIL_MAX = 7;

/* 歌卡：图标（分类戳）+ 英文歌名。只有歌名，没有中文注解——
   妈妈认的是曲调，歌名是唯一的钥匙；再加一行中文解释反而让她多读一行
   才能确认"是不是那首"。 */
function songCard(t, i) {
  var b = el("button", "song");
  b.type = "button";
  b.setAttribute("aria-pressed", "false");
  var ic = el("span", "ic");
  ic.appendChild(iconSVG(ICON[t[1]] || ICON[DATA.songIconDefault], 30));
  b.appendChild(ic);
  b.appendChild(el("em", "", t[0]));
  b.addEventListener("click", function () { selectSong(i); });
  return b;
}

function selectSong(i) {
  state.song = (state.song === i ? -1 : i);
  state.scene = "";
  state.variant = 0; state.used = {};
  renderQuick(); renderSongs(); renderAll(document.getElementById("q").value); lift();
}

/* 歌单建一次就不再重建：横滑到第 8 张时点一下，innerHTML 清空会把
   scrollLeft 打回 0，用户会以为列表跳了。选中态只改 aria-pressed。 */
function renderSongs() {
  var box = document.getElementById("rail");
  if (!DATA.songs.length) {
    document.getElementById("songSec").style.display = "none";
    return;
  }
  if (!box.children.length) {
    DATA.songs.forEach(function (t, i) { box.appendChild(songCard(t, i)); });
    buildSongList();
    var n = DATA.songs.length;
    document.getElementById("songCount").textContent =
      "已收录 " + n + (n < DATA.songTotal ? " / " + DATA.songTotal : "") + " 首";
    /* 一行横滑能露出七八首，全都看得见时"全部"按钮就是个死胡同，
       干脆不出现；等歌过了一行再自己长出来 */
    if (n > RAIL_MAX) {
      var btn = document.getElementById("songAll");
      btn.hidden = false;
      btn.textContent = "全部 " + n + " 首";
      btn.addEventListener("click", function () {
        var p = document.getElementById("songList");
        var open = p.className.indexOf("open") < 0;
        p.className = open ? "song-list open" : "song-list";
        btn.textContent = open ? "收起来" : "全部 " + n + " 首";
      });
    }
  }
  var i;
  /* 顺序靠子节点位置对上 DATA.songs 的下标——这是"建一次不重建"换来的一致性，
     以后若改成排序/筛选，记得按 data-idx 取，别再依赖位置 */
  for (i = 0; i < box.children.length; i++) {
    box.children[i].setAttribute("aria-pressed", state.song === i ? "true" : "false");
  }
  var list = document.querySelectorAll("#songList button");
  for (i = 0; i < list.length; i++) {
    list[i].setAttribute("aria-pressed", state.song === i ? "true" : "false");
  }
}

function buildSongList() {
  var box = document.getElementById("songList");
  DATA.songs.forEach(function (t, i) {
    var b = el("button", "", t[0]);
    b.type = "button";
    b.setAttribute("aria-pressed", "false");
    b.addEventListener("click", function () { selectSong(i); });
    box.appendChild(b);
  });
}

function renderAges() {
  var box = document.getElementById("ages");
  box.innerHTML = "";
  AGE_LABEL.forEach(function (lab, i) {
    box.appendChild(chip(lab, state.age === i, function () {
      state.age = i; state.variant = 0; state.used = {};
      saved.age = i; persist(); renderLibrary();
      renderAges();
      if (document.getElementById("result").style.display !== "none") draw();
    }));
  });
}

function renderAll(kw) {
  var box = document.getElementById("allScenes");
  box.innerHTML = "";
  var k = (kw || "").trim();
  DATA.s.forEach(function (name, i) {
    if (k && name.indexOf(k) < 0) return;
    box.appendChild(chip(name.replace(/（.*?）/g, ""), state.scene === name && state.song < 0, function () {
      state.scene = name; state.song = -1; state.variant = 0; state.used = {};
      renderQuick(); renderSongs(); renderAll(document.getElementById("q").value); lift();
    }));
  });
  if (!box.children.length) box.appendChild(el("span", "label", "没有匹配的场景，换个词试试"));
}

function lift() {
  var panel = document.getElementById("panel");
  panel.className = "scene-panel";
  var q = document.getElementById("q");
  q.value = "";
}

/*__US_AUDIO__*/
var activeAudio = null;
function stopReading() {
  if (!activeAudio) return;
  var prev = activeAudio;
  activeAudio = null;
  prev.player.pause();
  prev.player.removeAttribute("src");
  prev.player.load();
  prev.button.innerHTML = prev.icon;
  prev.button.setAttribute("aria-label", prev.label);
  prev.button.title = "美式朗读";
  prev.button.setAttribute("aria-pressed","false");
}
function speak(text, btn) {
  var repeat = activeAudio && activeAudio.button === btn;
  stopReading();
  if (repeat) return;
  var url = US_AUDIO[text];
  if (!url) { toast("这条旧记录没有录音，请重新生成五句"); return; }
  var player = new Audio();
  var item = activeAudio = {player:player, button:btn, icon:btn.innerHTML,
    label:btn.getAttribute("aria-label")};
  function failed() {
    if (activeAudio !== item) return;
    stopReading();
    toast("美式录音未能播放，请检查网络或音频文件后重试");
  }
  player.onended = function(){ if (activeAudio === item) stopReading(); };
  player.onerror = failed;
  btn.textContent = "Ⅱ";
  btn.title = "停止朗读";
  btn.setAttribute("aria-label", "停止朗读");
  btn.setAttribute("aria-pressed","true");
  player.src = url;
  try {
    var playing = player.play();
    if (playing && playing.catch) playing.catch(failed);
  } catch (_) { failed(); }
}

/* 以完整场景名保存，语料重新排序后仍能找到。最近只保留每个场景最后一组。 */
var STORE_KEY = "parent-child-english.workbench.v1";
var LIMIT = 10, saved = {age:2, stars:[], recent:[]}, shownEntry = null;
function byId(id) { return document.getElementById(id); }
function ageOK(a) { return Number.isInteger(a) && a >= 0 && a < AGE_LABEL.length; }
function validScene(n) { return DATA.s.indexOf(n) >= 0; }
function storageNotice() {
  byId("storageNote").hidden = false;
  byId("storageNote").textContent = "这里无法长期保存。仍可正常取句，建议用手机浏览器打开。";
}
function validEntry(e) {
  return e && validScene(e.name) && ageOK(e.age) && Number.isInteger(e.variant) &&
    e.variant >= 0 && e.variant < 6 && e.result && typeof e.result.title === "string" &&
    Number.isInteger(e.result.hits) && Number.isInteger(e.result.notes) &&
    Array.isArray(e.result.rows) && e.result.rows.length === 5 &&
    e.result.rows.every(function(r,i) {
      return r && r.turn === i && typeof r.en === "string" && r.en && typeof r.cn === "string";
    });
}
function loadSaved() {
  var raw;
  try { raw = window.localStorage.getItem(STORE_KEY); }
  catch (_) { storageNotice(); return; }
  if (!raw) return;
  try {
    var x = JSON.parse(raw) || {};
    if (ageOK(x.age)) saved.age = x.age;
    if (Array.isArray(x.stars)) saved.stars = x.stars.filter(function(n,i,a) {
      return validScene(n) && a.indexOf(n) === i;
    });
    if (Array.isArray(x.recent)) saved.recent = x.recent.filter(validEntry).slice(0,LIMIT);
  } catch (_) { /* 损坏的数据不影响出句。 */ }
}
function persist() {
  try { window.localStorage.setItem(STORE_KEY, JSON.stringify(saved)); }
  catch (_) { storageNotice(); }
}
function remember(entry) {
  if (!validEntry(entry)) return;
  saved.recent = [entry].concat(saved.recent.filter(function(e) {
    return e.name !== entry.name;
  })).slice(0,LIMIT);
  persist();
}
function favoriteLabel() {
  if (!shownEntry) return;
  var on = saved.stars.indexOf(shownEntry.name) >= 0;
  byId("star").textContent = on ? "★ 已收藏" : "☆ 收藏场景";
  byId("star").setAttribute("aria-pressed", String(on));
  byId("star").setAttribute("aria-label", (on ? "取消收藏" : "收藏") + shownEntry.name);
}
function toggleStar() {
  if (!shownEntry) return;
  var n = shownEntry.name, i = saved.stars.indexOf(n);
  if (i < 0) saved.stars.unshift(n);
  else saved.stars.splice(i,1);
  persist(); renderLibrary();
  toast(i < 0 ? "已加入我的收藏" : "已取消收藏");
}
function chooseName(name) {
  state.scene = name; state.song = -1;
  DATA.songs.forEach(function(t,i) {
    if (t[0] === name) { state.scene = ""; state.song = i; }
  });
  state.variant = 0; state.used = {};
  renderQuick(); renderSongs(); renderAll(""); lift();
}
function revealResult() {
  byId("result").scrollIntoView({behavior:"smooth",block:"start"});
}
function openSaved(name, entry) {
  chooseName(name);
  if (entry) {
    state.variant = entry.variant;
    entry.result.rows.forEach(function(r) { state.used[r.en] = 1; });
    remember(entry); showResult(entry);
  } else draw();
  revealResult();
}
function renderLibrary() {
  var stars = byId("stars"), recent = byId("recent");
  stars.innerHTML = ""; recent.innerHTML = "";
  byId("starCount").textContent = saved.stars.length || "";
  byId("recentCount").textContent = saved.recent.length || "";
  if (!saved.stars.length) stars.appendChild(el("p","small","拿到 5 句后，点「☆ 收藏场景」，下次就能从这里打开。"));
  else stars.appendChild(el("p","small","点场景，按当前年龄（" + AGE_LABEL[state.age] + "）给你 5 句。点结果里的星号可取消收藏。"));
  saved.stars.forEach(function(n) {
    var b = el("button","chip",n); b.type = "button";
    b.addEventListener("click",function(){ openSaved(n,null); });
    stars.appendChild(b);
  });
  recent.appendChild(el("p","small",saved.recent.length ?
    "保留最近 10 个场景。点开可重看上次的 5 句。" : "用过的场景会出现在这里。"));
  saved.recent.forEach(function(e) {
    var b = el("button","chip",e.name + " · " + AGE_LABEL[e.age]); b.type = "button";
    b.addEventListener("click",function(){ openSaved(e.name,e); });
    recent.appendChild(b);
  });
  byId("clearRecent").hidden = !saved.recent.length;
  favoriteLabel();
}
function initMobile() {
  loadSaved(); state.age = saved.age;
  byId("star").addEventListener("click",toggleStar);
  byId("clearRecent").addEventListener("click",function(){
    if (!window.confirm("清空最近使用？收藏和年龄会保留。")) return;
    saved.recent = []; persist(); renderLibrary();
  });
  var ua = navigator.userAgent || "";
  var ios = /iPhone|iPad|iPod/i.test(ua) || (/Macintosh/i.test(ua) && navigator.maxTouchPoints > 1);
  byId("wechatHelp").hidden = !/MicroMessenger/i.test(ua);
  byId("iosHelp").open = ios || !/Android/i.test(ua);
  byId("androidHelp").open = !ios;
  ["starPane","recentPane","homeHelp"].forEach(function(id,_,ids) {
    byId(id).addEventListener("toggle",function(){
      if (byId(id).open) ids.forEach(function(other) {
        if (other !== id) byId(other).open = false;
      });
    });
  });
  renderLibrary();
}

var last = null;

function draw() {
  var entry = {name:state.song >= 0 ? DATA.songs[state.song][0] : state.scene,
    age:state.age, variant:state.variant, result:compose()};
  remember(entry);
  showResult(entry);
}
function showResult(entry) {
  stopReading();
  shownEntry = entry;
  renderLibrary();
  var res = entry.result;
  last = res;
  var box = document.getElementById("cards");
  box.innerHTML = "";
  var shown = 0;
  res.rows.forEach(function (r, i) {
    if (!r) return;
    shown++;
    var c = el("div", "card");
    c.style.animationDelay = ((shown - 1) * 55) + "ms";
    var top = el("div", "top");
    top.appendChild(el("div", "num", String(i + 1)));
    top.appendChild(el("div", "turn", DATA.t[r.turn]));
    var sp = el("button", "say");
    sp.innerHTML = '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 5 6 9H3v6h3l5 4V5z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/></svg>';
    sp.type = "button";
    sp.title = "美式朗读";
    sp.setAttribute("aria-pressed","false");
    sp.setAttribute("aria-label", "朗读第 " + (i + 1) + " 句");
    sp.addEventListener("click", function () { speak(r.en, sp); });
    top.appendChild(sp);
    c.appendChild(top);
    c.appendChild(el("p", "en", r.en));
    if (r.cn) c.appendChild(el("p", "cn", r.cn));
    box.appendChild(c);
  });

  document.getElementById("rtitle").textContent = res.title || "";
  var meta = "美式朗读 · " + AGE_LABEL[entry.age] + " · " + res.hits + " 句候选";
  if (res.notes) meta += " · " + res.notes + " 句通用句式";
  document.getElementById("rmeta").textContent = meta;
  document.getElementById("result").style.display = "block";
  /* 页脚文案在启动时设一次就够。原来这里会重写一遍文案，
     现已删除：两处内容相同，留两份反而容易改一处忘一处。 */
}

function toast(msg) {
  var t = document.getElementById("toast");
  t.textContent = msg;
  t.className = "toast show";
  setTimeout(function () { t.className = "toast"; }, 1600);
}

function copyAll() {
  if (!last) return;
  var lines = [];
  last.rows.forEach(function (r, i) {
    if (!r) return;
    lines.push((i + 1) + ". " + r.en + (r.cn ? "（" + r.cn + "）" : ""));
  });
  var text = last.title + "\n" + lines.join("\n");
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(function () { toast("已复制"); },
      function () { fallbackCopy(text); });
  } else { fallbackCopy(text); }
}

function fallbackCopy(text) {
  var ta = document.createElement("textarea");
  ta.value = text;
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand("copy"); toast("已复制"); } catch (e) { toast("复制失败，长按选中吧"); }
  document.body.removeChild(ta);
}

/* ---------- 启动 ---------- */
buildRows();
initMobile();
renderQuick();
renderSongs();
renderAges();
renderAll("");
document.getElementById("foot").textContent = "共 " + ROWS.length + " 句口语，来自 " +
  DATA.s.length + " 个生活场景。";

// 场景数是现算的。原来写死 183，语料一变就对不上。
document.getElementById("allBtn").textContent = "看全部 " + DATA.s.length + " 个场景";
document.getElementById("allBtn").addEventListener("click", function () {
  var p = document.getElementById("panel");
  p.className = p.className.indexOf("open") >= 0 ? "scene-panel" : "scene-panel open";
});
document.getElementById("q").addEventListener("input", function () {
  renderAll(this.value);
  document.getElementById("panel").className = "scene-panel open";
});
document.getElementById("go").addEventListener("click", function () {
  state.variant = 0; state.used = {};
  if (!state.scene && state.song < 0) { state.scene = "吃饭"; renderQuick(); }
  draw();
  document.getElementById("result").scrollIntoView({ behavior: "smooth", block: "start" });
});
document.getElementById("again").addEventListener("click", function () {
  state.variant = (state.variant + 1) % 6;
  draw();
});
document.getElementById("copy").addEventListener("click", copyAll);
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
