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
import csv
import json
import pathlib
import re

WORK = pathlib.Path(__file__).resolve().parent
SKILL = pathlib.Path.home() / ".workbuddy/skills/parent-child-phrase-generator"
CORPUS = SKILL / "assets/corpus.csv"
FALLBACK = SKILL / "assets/fallback.csv"
OUT = WORK / "亲子口语工作台.html"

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

# 儿歌主题入口：只用语料真的撑得起来的主题。
# 踩过的坑：counting / cognitive 两个标签全库只有 5 句（「这个给你/这个给我」），
# 挂成「颜色数字歌」会给出 4 句残缺卡。宁可不给入口，也不给半成品。
# 第 4 位是副标题：卡片式入口只有主标题会显得空，副标题顺带告诉妈妈
# 点进去大概会拿到什么词，比让她盲点更省事。
THEMES = [
    ("洗澡 · 身体部位", "洗香香", ["hygiene", "bath"], "洗、泡泡、身体部位"),
    ("睡前歌", "说晚安", ["sleep", "bedtime"], "晚安、关灯、盖被子"),
    ("食物歌", "吃饭", ["food", "mealtime"], "吃、喝、还要、饱了"),
    ("社交 · 礼貌", "", ["social", "turn-taking"], "谢谢、轮流、请"),
    ("身体小动作", "", ["movement"], "拍手、跺脚、跳一跳"),
]


def load_corpus():
    rows = list(csv.DictReader(open(CORPUS, encoding="utf-8-sig")))
    scenes, tags = [], []
    s_idx, g_idx = {}, {}
    out = []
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
        out.append([
            s_idx[sc],
            AGES.index(r["age_band"]) if r["age_band"] in AGES else 2,
            TURNS.index(r["turn_type"]) if r["turn_type"] in TURNS else 0,
            gi,
            en,
            cn,
        ])
    return scenes, tags, out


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
    scenes, tags, rows = load_corpus()
    groups, fb = load_fallback()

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
        "themes": [[n, sc, tg, sub] for n, sc, tg, sub in THEMES],
    }
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":"))

    # 字体由 build_fonts.py 单独生成（要联网裁字，不适合每次 build 都跑）。
    # fonts.css 缺失时不报错，页面回落到系统字体栈，版式不会崩。
    fonts_file = WORK / "fonts.css"
    fonts = fonts_file.read_text(encoding="utf-8") if fonts_file.exists() else ""

    html = TEMPLATE.replace("/*__FONTS__*/", fonts)
    html = html.replace("/*__DATA__*/", "var DATA=" + blob + ";")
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
<style>
/*__FONTS__*/
/* 设计说明见 project-docs/阶段3-视觉改版.md
   方向：温暖手账。纸、胶带、虚线、衬线英文，避免平铺卡片与系统默认字体。 */
:root{
  /* 色：奶油底 + 陶土橙。卡片不用纯白，压成 #FFFCF5 才像纸 */
  --bg:#FDF6EF; --paper:#FFFCF5;
  --ink:#2C2620; --ink2:#6B6157; --ink3:#8B8073;
  --line:#EBDCC9; --line-2:#F2E7D8;
  --accent:#DD6E42; --accent-deep:#B44E28; --accent-soft:#FAE3D5;
  --tape:rgba(226,178,124,.60);
  /* 字号 1.25 阶梯。原来是 12/12.5/13/13.5/14/14.5 六档差 0.5px，等于没分级 */
  --t-xs:12px; --t-sm:13.5px; --t-md:15px; --t-lg:17px;
  --t-xl:20px; --t-2xl:24px; --t-3xl:30px;
  /* 圆角原来散落 9/12/13/14/16 五种，收成三档 */
  --r-sm:8px; --r-md:12px; --r-lg:18px;
  /* 阴影带暖褐色，不用中性黑——中性黑影在奶油底上会发灰 */
  --sh-1:0 1px 2px rgba(120,84,52,.07);
  --sh-2:0 2px 4px rgba(120,84,52,.05), 0 9px 20px -9px rgba(120,84,52,.16);
  --sh-3:0 4px 10px rgba(120,84,52,.07), 0 20px 44px -18px rgba(120,84,52,.26);
  --ease:cubic-bezier(.22,.61,.36,1);
  --f-sans:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
  /* 英文句子用内嵌衬线体。这页的主体内容就是英文，值得单独配字 */
  --f-serif:"SerifEN","Iowan Old Style",Palatino,Georgia,"Songti SC",serif;
  --f-hand:"HandCN","Songti SC","STSong",serif;
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;padding:0}
body{
  background-color:var(--bg);
  /* 纸纹：feTurbulence 去饱和后极淡铺一层，避免大面积纯色发"数字感" */
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='180' height='180'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='4' stitchTiles='stitch'/%3E%3CfeColorMatrix type='saturate' values='0'/%3E%3C/filter%3E%3Crect width='180' height='180' filter='url(%23n)' opacity='.30'/%3E%3C/svg%3E");
  background-size:180px 180px;
  color:var(--ink); font-family:var(--f-sans);
  line-height:1.7; -webkit-font-smoothing:antialiased;
  padding:0 0 env(safe-area-inset-bottom);
}
img{max-width:100%;height:auto}
::selection{background:var(--accent-soft);color:var(--accent-deep)}
.wrap{max-width:620px;margin:0 auto;padding:26px 20px 56px}

/* ---------- 头部 ---------- */
.hero{position:relative;padding:6px 0 0}
.tape{
  position:absolute;top:-13px;left:-8px;width:92px;height:25px;
  background:linear-gradient(104deg,var(--tape),rgba(214,150,102,.46));
  clip-path:polygon(4% 12%,96% 0,100% 88%,0 100%);
  transform:rotate(-4deg);pointer-events:none;
}
.eyebrow{
  margin:0 0 9px;font-size:11.5px;font-weight:600;letter-spacing:2.6px;
  color:var(--accent);text-transform:uppercase;
}
.hero h1{
  font-family:var(--f-hand);font-weight:400;
  font-size:clamp(30px,8.2vw,40px);line-height:1.34;
  margin:0 0 10px;letter-spacing:.5px;color:var(--ink);
}
.hero p.sub{margin:0;color:var(--ink2);font-size:var(--t-sm);line-height:1.75;max-width:26em}

/* ---------- 分段 ---------- */
.block{margin-top:30px}
.step{display:flex;align-items:center;gap:9px;margin:0 0 12px}
.step .dot{
  width:21px;height:21px;border-radius:50%;flex:none;
  background:var(--accent);color:#fff;font-size:11.5px;font-weight:700;
  display:flex;align-items:center;justify-content:center;
  box-shadow:0 2px 6px rgba(221,110,66,.34);
}
.step b{font-size:var(--t-md);font-weight:600;letter-spacing:.2px}
.step span.tip{margin-left:auto;font-size:var(--t-xs);color:var(--ink2)}

/* ---------- 胶囊 ---------- */
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{
  border:1px solid var(--line);background:var(--paper);color:var(--ink);
  border-radius:999px;padding:9px 15px;font-size:var(--t-sm);cursor:pointer;
  font-family:inherit;transition:transform .16s var(--ease),box-shadow .16s var(--ease),
    border-color .16s var(--ease),background .16s var(--ease);
  line-height:1.2;box-shadow:var(--sh-1);
}
.chip:hover{border-color:#DCC4A9;transform:translateY(-1px);box-shadow:var(--sh-2)}
.chip:active{transform:translateY(0)}
.chip[aria-pressed="true"]{
  background:var(--accent);border-color:var(--accent);color:#fff;font-weight:600;
  box-shadow:0 4px 12px -4px rgba(221,110,66,.55);
}

/* ---------- 搜索 ---------- */
.search{
  width:100%;border:1px solid var(--line);background:var(--paper);
  border-radius:var(--r-md);padding:12px 15px;font-size:var(--t-sm);
  font-family:inherit;color:var(--ink);outline:none;
  transition:border-color .16s,box-shadow .16s;box-shadow:var(--sh-1);
}
.search::placeholder{color:var(--ink3)}
.search:focus{border-color:var(--accent);box-shadow:0 0 0 3px rgba(221,110,66,.13)}
.line-btn{
  background:none;border:none;color:var(--accent-deep);font-size:var(--t-xs);
  font-family:inherit;cursor:pointer;padding:9px 0 0;font-weight:600;
  text-decoration:underline;text-underline-offset:3px;text-decoration-thickness:1px;
  text-decoration-color:rgba(180,78,40,.35);
}
.scene-panel{
  display:none;margin-top:11px;max-height:280px;overflow:auto;
  border:1px solid var(--line);border-radius:var(--r-md);background:var(--paper);
  padding:14px;box-shadow:var(--sh-2);
}
.scene-panel.open{display:block}

/* ---------- 儿歌主题：卡片式，取代平铺胶囊 ---------- */
.theme-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.tcard{
  display:flex;flex-direction:column;align-items:flex-start;gap:1px;
  background:var(--paper);border:1px solid var(--line);border-radius:var(--r-md);
  padding:14px 14px 13px;cursor:pointer;text-align:left;font-family:inherit;
  box-shadow:var(--sh-1);position:relative;
  transition:transform .18s var(--ease),box-shadow .18s var(--ease),
    border-color .18s var(--ease),background .18s var(--ease);
}
.tcard:hover{transform:translateY(-2px);box-shadow:var(--sh-2);border-color:#DCC4A9}
.tcard .ic{color:var(--accent);margin-bottom:7px;display:flex}
.tcard .tn{font-size:var(--t-sm);font-weight:600;color:var(--ink);line-height:1.4}
.tcard .ts{font-size:11.5px;color:var(--ink2);line-height:1.5}
.tcard[aria-pressed="true"]{
  background:var(--accent-soft);border-color:var(--accent);
  box-shadow:0 0 0 2px rgba(221,110,66,.15),var(--sh-2);
}
.tcard[aria-pressed="true"] .ic{color:var(--accent-deep)}
/* 5 个卡片两列排会剩单数，让最后一个占满整行，避免右侧留空 */
.theme-grid > .tcard:last-child:nth-child(odd){grid-column:1 / -1}

/* ---------- 年龄：分段控件 ---------- */
.seg{
  display:flex;flex-wrap:nowrap;gap:4px;
  background:#F5EADC;border:1px solid var(--line);border-radius:999px;padding:4px;
}
.seg .chip{
  flex:1 1 0;min-width:0;
  border:none;background:transparent;box-shadow:none;border-radius:999px;
  padding:9px 2px;font-size:var(--t-sm);color:var(--ink2);justify-content:center;
}
.seg .chip:hover{transform:none;box-shadow:none;background:rgba(255,255,255,.55)}
.seg .chip[aria-pressed="true"]{
  background:var(--paper);color:var(--ink);font-weight:600;
  box-shadow:0 1px 3px rgba(120,84,52,.18);
}

/* ---------- 主按钮 ---------- */
.go{
  width:100%;margin-top:36px;border:none;border-radius:var(--r-lg);padding:18px;
  background:linear-gradient(135deg,#E8845A 0%,#CD5C2D 100%);color:#fff;
  font-size:var(--t-lg);font-weight:600;font-family:inherit;cursor:pointer;
  letter-spacing:.6px;position:relative;overflow:hidden;
  box-shadow:0 10px 24px -8px rgba(205,92,45,.55),0 2px 6px rgba(205,92,45,.22);
  transition:transform .16s var(--ease),box-shadow .16s var(--ease);
}
.go::before{
  content:"";position:absolute;inset:0;
  background:linear-gradient(180deg,rgba(255,255,255,.20),rgba(255,255,255,0) 58%);
}
.go:active{transform:translateY(1px) scale(.995)}
.hint{
  margin:13px auto 0;font-size:var(--t-xs);color:var(--ink2);
  text-align:center;line-height:1.8;max-width:25em;text-wrap:pretty;
}

/* ---------- 结果：一张纸 + 虚线分隔 ---------- */
.result{margin-top:34px;position:relative}
.rhead{display:flex;align-items:baseline;justify-content:space-between;gap:10px;margin-bottom:13px}
.rhead h2{font-size:var(--t-md);margin:0;font-weight:600;letter-spacing:.2px}
.rhead span{font-size:var(--t-xs);color:var(--ink2);flex:none}
.sheet{
  position:relative;background:var(--paper);border:1px solid var(--line);
  border-radius:var(--r-lg);padding:4px 18px;box-shadow:var(--sh-3);
}
/* 胶带压住纸的上沿，是"手账"感最省成本的一笔 */
.sheet::before{
  content:"";position:absolute;top:-11px;left:50%;width:96px;height:23px;
  transform:translateX(-50%) rotate(-1.6deg);
  background:linear-gradient(100deg,var(--tape),rgba(214,150,102,.44));
  clip-path:polygon(2% 14%,98% 0,100% 86%,0 100%);
  pointer-events:none;
}
.card{
  padding:15px 0;border-bottom:1px dashed var(--line);position:relative;
  animation:rise .42s var(--ease) both;
}
.card:last-child{border-bottom:none}
@keyframes rise{from{opacity:0;transform:translateY(9px)}to{opacity:1;transform:none}}
.card .top{display:flex;align-items:center;gap:8px;margin-bottom:8px}
.num{
  width:22px;height:22px;border-radius:7px;background:var(--accent-soft);
  color:var(--accent-deep);font-size:var(--t-xs);font-weight:700;
  display:flex;align-items:center;justify-content:center;flex:none;
}
.turn{
  font-size:11.5px;color:var(--ink2);letter-spacing:.2px;
  background:#F6EDE1;border-radius:999px;padding:2px 9px;
}
.say{
  margin-left:auto;border:1px solid var(--line);background:var(--paper);
  border-radius:var(--r-sm);width:32px;height:32px;cursor:pointer;color:var(--accent-deep);
  display:flex;align-items:center;justify-content:center;flex:none;padding:0;
  transition:background .16s,transform .16s var(--ease);
}
.say:hover{background:var(--accent-soft)}
.say:active{transform:scale(.94)}
.en{
  font-family:var(--f-serif);font-size:20px;line-height:1.5;
  margin:0 0 6px;letter-spacing:-.1px;color:var(--ink);
}
.cn{font-size:var(--t-sm);color:var(--ink2);margin:0;line-height:1.7}

.acts{display:flex;gap:10px;margin-top:18px}
.acts button{
  flex:1;border:1px solid var(--line);background:var(--paper);border-radius:var(--r-md);
  padding:14px;font-size:var(--t-sm);font-family:inherit;color:var(--ink);
  cursor:pointer;font-weight:600;box-shadow:var(--sh-1);
  transition:transform .16s var(--ease),box-shadow .16s var(--ease);
}
.acts button:hover{transform:translateY(-1px);box-shadow:var(--sh-2)}
.acts button.primary{
  background:var(--ink);border-color:var(--ink);color:#FFF9F1;
  box-shadow:0 8px 18px -8px rgba(44,38,32,.5);
}
.acts button:active{transform:translateY(0);opacity:.9}

.foot{
  margin-top:44px;padding-top:18px;border-top:1px solid var(--line-2);
  font-size:var(--t-xs);color:var(--ink2);line-height:1.9;
}
.toast{
  position:fixed;left:50%;bottom:36px;transform:translateX(-50%) translateY(14px);
  background:rgba(44,38,32,.94);color:#FFF9F1;font-size:var(--t-sm);
  padding:11px 19px;border-radius:var(--r-md);opacity:0;pointer-events:none;
  transition:.22s var(--ease);z-index:9;white-space:nowrap;
  box-shadow:0 12px 28px -10px rgba(44,38,32,.6);
}
.toast.show{opacity:1;transform:translateX(-50%) translateY(0)}

:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:4px}
@media (min-width:620px){.block{margin-top:44px}}
/* 320-360px（iPhone SE 一线）：两列卡片会把副标题挤成两行，降单列 */
@media (max-width:360px){
  .theme-grid{grid-template-columns:1fr}
  .theme-grid > .tcard:last-child:nth-child(odd){grid-column:auto}
}
@media (max-width:400px){
  .en{font-size:18.5px}
  .wrap{padding:22px 16px 46px}
  .theme-grid{gap:9px}
  .tcard{padding:12px 12px 11px}
}
@media (prefers-reduced-motion:reduce){
  *{animation-duration:.01ms !important;transition-duration:.01ms !important}
}
</style>
</head>
<body>
<div class="wrap">

  <div class="hero">
    <span class="tape"></span>
    <p class="eyebrow">Daily Phrases · 亲子口语</p>
    <h1>今天跟孩子说这 5 句</h1>
    <p class="sub">每天1个场景+5句话，亲子口语超轻松</p>
  </div>

  <div class="block">
    <div class="step"><span class="dot">1</span><b>今天在做什么？</b></div>
    <div class="chips" id="quick"></div>
    <div style="margin-top:12px">
      <input class="search" id="q" type="search" placeholder="搜场景，比如：洗、剪、睡" autocomplete="off">
      <button class="line-btn" id="allBtn" type="button">看全部场景</button>
    </div>
    <div class="scene-panel" id="panel">
      <div class="chips" id="allScenes"></div>
    </div>
  </div>

  <div class="block">
    <div class="step"><span class="dot">2</span><b>或者按儿歌主题</b><span class="tip">可选</span></div>
    <div class="theme-grid" id="themes"></div>
  </div>

  <div class="block">
    <div class="step"><span class="dot">3</span><b>孩子多大</b></div>
    <div class="chips seg" id="ages"></div>
  </div>

  <button class="go" id="go" type="button">给我 5 句</button>
  <p class="hint">一句一句说，说完停 3 秒等反应。没反应就自己接下一句，不用追问。</p>

  <div class="result" id="result" style="display:none">
    <div class="rhead">
      <h2 id="rtitle"></h2>
      <span id="rmeta"></span>
    </div>
    <div class="sheet"><div id="cards"></div></div>
    <div class="acts">
      <button type="button" id="again">换一组</button>
      <button type="button" class="primary" id="copy">复制这 5 句</button>
    </div>
  </div>

  <div class="foot" id="foot"></div>
</div>
<div class="toast" id="toast"></div>

<script>
/*__DATA__*/

var AGE_LABEL = ["0-1 岁", "1-2 岁", "2-3 岁", "3-6 岁"];
var TERM_CN = /[。！？!?…”"'）)】」』~～]$/;

var state = { scene: "", theme: -1, age: 2, variant: 0, used: {} };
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

function themeKeys() {
  if (state.theme < 0) return null;
  return DATA.themes[state.theme][2];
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

  /* 1. 场景池 */
  var sc = state.scene ? matchScene(state.scene) : { rows: [], names: [] };
  var sceneRows = sc.rows;
  var sceneName = sc.names.length ? sc.names[0] : "";

  /* 2. 标签池：优先用场景自带的标签；纯主题模式下用主题指定的标签。
        这个池子不管有没有选主题都要建——第 1～3 轮缺句时靠它跨场景借。 */
  var tagSet = {}, tagList = [];
  var themeTags = themeKeys() || [];
  if (themeTags.length) {
    for (i = 0; i < themeTags.length; i++) tagSet[themeTags[i]] = 1;
  }
  for (i = 0; i < sceneRows.length; i++) {
    for (j = 0; j < sceneRows[i].g.length; j++) tagSet[DATA.g[sceneRows[i].g[j]]] = 1;
  }
  for (var t in tagSet) if (tagSet.hasOwnProperty(t)) tagList.push(t);

  var themeRows = rowsWithTags(tagList);
  if (!sceneRows.length) sceneRows = themeRows;

  var grp = groupFor(tagList, sceneName || (state.scene || ""));

  var out = [], notes = 0, turn, level, cands, same, fbk, chosen, ordered, top, idx;

  for (turn = 0; turn < 5; turn++) {
    same = [];
    for (i = 0; i < sceneRows.length; i++) if (sceneRows[i].t === turn) same.push(sceneRows[i]);

    var them = [];
    for (i = 0; i < themeRows.length; i++) if (themeRows[i].t === turn) them.push(themeRows[i]);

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

    /* 第 4、5 轮是套话，兜底比跨场景更贴；第 1～3 轮必须带场景内容，跨场景排在兜底前 */
    var formulaic = turn >= 3;
    if (same.length) { level = "同场景"; cands = same; }
    else if (formulaic && fbk.length) { level = "兜底"; cands = fbk; }
    else if (them.length) { level = "同主题"; cands = them; }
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
    title: sc.names.length ? sc.names.join("、") :
           (state.theme >= 0 ? DATA.themes[state.theme][0] : (state.scene || "")),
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
    box.appendChild(chip(name, state.scene === name && state.theme < 0, function () {
      state.scene = name; state.theme = -1; state.variant = 0; state.used = {};
      renderQuick(); renderThemes(); renderAll(""); lift();
    }));
  });
}

/* 主题图标：手绘细线，1.7 描边，与纸面质感一致。
   顺序必须和 THEMES 一致，对不上会串图（第 N 个主题拿第 N 个图标）。 */
var ICON = [
  '<path d="M12 3.6c3.3 3.7 5.6 6.5 5.6 9.1a5.6 5.6 0 0 1-11.2 0c0-2.6 2.3-5.4 5.6-9.1z"/>',
  '<path d="M20.2 14.6A8.2 8.2 0 0 1 9.4 3.8 8.6 8.6 0 1 0 20.2 14.6z"/>',
  '<path d="M4 11.5h16c0 4.4-3.6 8-8 8s-8-3.6-8-8z"/><path d="M9.2 8.4c.9-.9.4-1.8 0-2.6"/>',
  '<path d="M4.2 5.4h11.6v7.9H9.4L4.2 16.6z"/><path d="M8 9.2h4.2"/>',
  // 原来这里是「圆头 + 一条弧」，缩到 20px 糊成一个小圆点，读起来像字母 i。
  // 换成四肢张开的火柴人，小尺寸下轮廓仍然成立。
  '<circle cx="12" cy="4.6" r="2.1"/><path d="M12 7.6v5.2"/><path d="M12 9.2 8.6 11.4"/>' +
    '<path d="M12 9.2 15.4 11.4"/><path d="M12 12.8 9.6 19"/><path d="M12 12.8 14.4 19"/>'
];

function themeCard(t, i) {
  var b = el("button", "tcard");
  b.type = "button";
  b.setAttribute("aria-pressed", state.theme === i ? "true" : "false");
  var ic = el("span", "ic");
  ic.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" ' +
    'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" ' +
    'stroke-linejoin="round">' + (ICON[i] || ICON[0]) + '</svg>';
  b.appendChild(ic);
  var parts = t[0].split(" · ");
  b.appendChild(el("span", "tn", parts[0]));
  b.appendChild(el("span", "ts", t[3] || parts[1] || ""));
  b.addEventListener("click", function () {
    state.theme = (state.theme === i ? -1 : i);
    state.scene = t[1] || "";
    state.variant = 0; state.used = {};
    renderQuick(); renderThemes(); renderAll(document.getElementById("q").value); lift();
  });
  return b;
}

function renderThemes() {
  var box = document.getElementById("themes");
  box.innerHTML = "";
  DATA.themes.forEach(function (t, i) {
    box.appendChild(themeCard(t, i));
  });
}

function renderAges() {
  var box = document.getElementById("ages");
  box.innerHTML = "";
  AGE_LABEL.forEach(function (lab, i) {
    box.appendChild(chip(lab, state.age === i, function () {
      state.age = i; state.variant = 0; state.used = {};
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
    box.appendChild(chip(name.replace(/（.*?）/g, ""), state.scene === name && state.theme < 0, function () {
      state.scene = name; state.theme = -1; state.variant = 0; state.used = {};
      renderQuick(); renderThemes(); renderAll(document.getElementById("q").value); lift();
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

function speak(text, btn) {
  if (!window.speechSynthesis) return;
  try {
    window.speechSynthesis.cancel();
    var u = new SpeechSynthesisUtterance(text);
    u.lang = "en-US";
    u.rate = 0.88;
    var vs = window.speechSynthesis.getVoices() || [];
    for (var i = 0; i < vs.length; i++) {
      if (vs[i].lang && vs[i].lang.indexOf("en-US") === 0) { u.voice = vs[i]; break; }
    }
    window.speechSynthesis.speak(u);
    if (btn) { btn.textContent = "⏵"; }
  } catch (e) {}
}

var last = null;

function draw() {
  var res = compose();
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
    sp.title = "读一遍";
    sp.setAttribute("aria-label", "朗读第 " + (i + 1) + " 句");
    sp.addEventListener("click", function () { speak(r.en, sp); });
    top.appendChild(sp);
    c.appendChild(top);
    c.appendChild(el("p", "en", r.en));
    if (r.cn) c.appendChild(el("p", "cn", r.cn));
    box.appendChild(c);
  });

  document.getElementById("rtitle").textContent = res.title || "";
  var meta = res.hits + " 句候选";
  if (res.notes) meta += " · " + res.notes + " 句通用句式";
  document.getElementById("rmeta").textContent = meta;
  document.getElementById("result").style.display = "block";
  document.getElementById("foot").textContent = "共 " + ROWS.length +
    " 句口语，来自 " + DATA.s.length + " 个生活场景。念着不顺口就按自己的说法改，孩子听的是你的语气。";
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
renderQuick();
renderThemes();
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
  if (!state.scene && state.theme < 0) { state.scene = "吃饭"; renderQuick(); }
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
