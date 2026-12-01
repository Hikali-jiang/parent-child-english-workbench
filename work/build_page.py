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
THEMES = [
    ("洗澡 · 身体部位", "洗香香", ["hygiene", "bath"]),
    ("睡前歌", "说晚安", ["sleep", "bedtime"]),
    ("食物歌", "吃饭", ["food", "mealtime"]),
    ("社交 · 礼貌", "", ["social", "turn-taking"]),
    ("身体小动作", "", ["movement"]),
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
        "themes": [[n, sc, tg] for n, sc, tg in THEMES],
    }
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":"))

    html = TEMPLATE.replace("/*__DATA__*/", "var DATA=" + blob + ";")
    OUT.write_text(html, encoding="utf-8")
    print(f"scenes={len(scenes)} tags={len(tags)} rows={len(rows)} fallback={len(fb)}")
    print(f"data={len(blob)/1024:.0f}KB  html={OUT.stat().st_size/1024:.0f}KB  -> {OUT}")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#FDF6EF">
<title>亲子口语 · 今天说这 5 句</title>
<style>
:root{
  --bg:#FDF6EF; --card:#FFFFFF; --ink:#2E2A26; --ink2:#6E655C; --ink3:#9C948B;
  --line:#EFE3D6; --accent:#E0764B; --accent-soft:#FBE8DE; --ok:#4F8A6B;
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;padding:0}
body{
  background:var(--bg); color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
  line-height:1.6; -webkit-font-smoothing:antialiased;
  padding:0 0 env(safe-area-inset-bottom);
}
img{max-width:100%;height:auto}
.wrap{max-width:600px;margin:0 auto;padding:22px 18px 40px}
.head h1{font-size:clamp(21px,5.4vw,27px);line-height:1.3;margin:0 0 6px;letter-spacing:-.2px}
.head p{margin:0;color:var(--ink2);font-size:14px}
.block{margin-top:24px}
.label{font-size:13px;color:var(--ink2);margin:0 0 10px;letter-spacing:.3px}
.label b{color:var(--ink);font-weight:600}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{
  border:1px solid var(--line);background:var(--card);color:var(--ink);
  border-radius:999px;padding:8px 15px;font-size:14px;cursor:pointer;
  font-family:inherit;transition:.16s;line-height:1.2;
}
.chip:hover{border-color:#DFC9B4}
.chip[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);color:#fff;font-weight:600}
.search{
  width:100%;border:1px solid var(--line);background:var(--card);border-radius:12px;
  padding:11px 14px;font-size:14px;font-family:inherit;color:var(--ink);outline:none;
}
.search:focus{border-color:var(--accent)}
.scene-panel{display:none;margin-top:10px;max-height:270px;overflow:auto;
  border:1px solid var(--line);border-radius:14px;background:var(--card);padding:12px}
.scene-panel.open{display:block}
.line-btn{
  background:none;border:none;color:var(--accent);font-size:13px;font-family:inherit;
  cursor:pointer;padding:8px 0 0;text-decoration:underline;text-underline-offset:3px;
}
.go{
  width:100%;margin-top:26px;border:none;border-radius:16px;padding:17px;
  background:var(--accent);color:#fff;font-size:17px;font-weight:600;
  font-family:inherit;cursor:pointer;letter-spacing:.5px;
  box-shadow:0 6px 18px rgba(224,118,75,.28);
}
.go:active{transform:translateY(1px)}
.hint{margin:12px 0 0;font-size:12.5px;color:var(--ink2);text-align:center}
.result{margin-top:26px}
.rhead{display:flex;align-items:baseline;justify-content:space-between;gap:10px;margin-bottom:12px}
.rhead h2{font-size:15px;margin:0;font-weight:600}
.rhead span{font-size:12.5px;color:var(--ink2)}
.card{
  background:var(--card);border:1px solid var(--line);border-radius:16px;
  padding:15px 16px;margin-bottom:11px;position:relative;
}
.card .top{display:flex;align-items:center;gap:8px;margin-bottom:7px}
.num{
  width:21px;height:21px;border-radius:50%;background:var(--accent-soft);color:var(--accent);
  font-size:12px;font-weight:700;display:flex;align-items:center;justify-content:center;flex:none;
}
.turn{font-size:12px;color:var(--ink2);letter-spacing:.3px}
.say{
  margin-left:auto;border:1px solid var(--line);background:#fff;border-radius:9px;
  width:31px;height:31px;font-size:14px;cursor:pointer;color:var(--accent);
  display:flex;align-items:center;justify-content:center;flex:none;padding:0;
}
.say:hover{background:var(--accent-soft)}
.en{font-size:19px;line-height:1.45;margin:0 0 6px;letter-spacing:-.1px;font-weight:500}
.cn{font-size:13.5px;color:var(--ink2);margin:0}
.acts{display:flex;gap:10px;margin-top:16px}
.acts button{
  flex:1;border:1px solid var(--line);background:var(--card);border-radius:13px;
  padding:13px;font-size:14.5px;font-family:inherit;color:var(--ink);cursor:pointer;font-weight:500;
}
.acts button.primary{background:var(--accent);border-color:var(--accent);color:#fff}
.acts button:active{opacity:.85}
.foot{margin-top:30px;padding-top:16px;border-top:1px solid var(--line);
  font-size:12px;color:var(--ink2);line-height:1.75}
.toast{
  position:fixed;left:50%;bottom:34px;transform:translateX(-50%) translateY(14px);
  background:rgba(46,42,38,.92);color:#fff;font-size:13.5px;padding:10px 18px;
  border-radius:11px;opacity:0;pointer-events:none;transition:.22s;z-index:9;white-space:nowrap;
}
.toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
@media (max-width:400px){
  .en{font-size:17.5px}
  .wrap{padding:18px 14px 34px}
}
</style>
</head>
<body>
<div class="wrap">

  <div class="head">
    <h1>今天跟孩子说这 5 句</h1>
    <p>选一个场景，或选一首儿歌的主题。句子来自真实口语库，不是现编的。</p>
  </div>

  <div class="block">
    <p class="label"><b>今天什么场景？</b></p>
    <div class="chips" id="quick"></div>
    <div style="margin-top:10px">
      <input class="search" id="q" type="search" placeholder="搜场景，比如：洗、剪、睡" autocomplete="off">
      <button class="line-btn" id="allBtn" type="button">看全部 183 个场景</button>
    </div>
    <div class="scene-panel" id="panel">
      <div class="chips" id="allScenes"></div>
    </div>
  </div>

  <div class="block">
    <p class="label"><b>或者按儿歌主题</b></p>
    <div class="chips" id="themes"></div>
  </div>

  <div class="block">
    <p class="label"><b>孩子多大</b></p>
    <div class="chips" id="ages"></div>
  </div>

  <button class="go" id="go" type="button">给我 5 句</button>
  <p class="hint">一句一句说，说完停 3 秒等反应。没反应就自己接下一句，不用追问。</p>

  <div class="result" id="result" style="display:none">
    <div class="rhead">
      <h2 id="rtitle"></h2>
      <span id="rmeta"></span>
    </div>
    <div id="cards"></div>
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

function renderThemes() {
  var box = document.getElementById("themes");
  box.innerHTML = "";
  DATA.themes.forEach(function (t, i) {
    box.appendChild(chip(t[0], state.theme === i, function () {
      state.theme = (state.theme === i ? -1 : i);
      state.scene = t[1] || "";
      state.variant = 0; state.used = {};
      renderQuick(); renderThemes(); renderAll(document.getElementById("q").value); lift();
    }));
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
