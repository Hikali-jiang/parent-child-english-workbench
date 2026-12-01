#!/usr/bin/env node
/**
 * 无浏览器验证工作台的组句逻辑。
 *
 *   node test_page.js
 *
 * 为什么不用肉眼看：这个页面有 183 个场景 × 4 个年龄 + 5 首儿歌 × 4 个年龄
 * = 752 种组合。靠手点是点不完的，而"某几个组合只有 4 句"这种问题
 * 恰恰只在长尾组合里出现。
 *
 * 做法：抽出 <script>，用最小 document 桩在 vm 里跑，然后逐个组合断言。
 * 只验证逻辑，不验证样式——样式靠截眼看。
 */
const fs = require("fs");
const vm = require("vm");
const path = require("path");

const HTML = path.join(__dirname, "亲子口语工作台.html");
const html = fs.readFileSync(HTML, "utf8");
const m = html.match(/<script>([\s\S]*?)<\/script>/);
if (!m) throw new Error("找不到 script 块");
const code = m[1];

function mkEl(tag) {
  const e = {
    tagName: tag, children: [], style: {}, dataset: {}, _cls: "", _txt: "", _html: "",
    setAttribute(k, v) { this[k] = v; }, getAttribute(k) { return this[k]; },
    removeAttribute(k) { delete this[k]; },
    appendChild(c) { this.children.push(c); return c; },
    insertBefore(c) { this.children.push(c); return c; },
    removeChild() {},
    addEventListener() {}, removeEventListener() {},
    scrollIntoView() {}, select() {}, focus() {}, click() {},
    querySelector() { return mkEl("div"); },
    get lastChild() { return this.children[this.children.length - 1] || null; },
  };
  Object.defineProperty(e, "className", { get() { return this._cls; }, set(v) { this._cls = v; } });
  Object.defineProperty(e, "innerHTML", {
    get() { return this._html; },
    set(v) { this._html = v; if (v === "") e.children = []; },
  });
  Object.defineProperty(e, "textContent", { get() { return this._txt; }, set(v) { this._txt = v; } });
  return e;
}

const store = {};
const document = {
  getElementById(id) { if (!store[id]) store[id] = mkEl("div"); return store[id]; },
  createElement(t) { return mkEl(t); },
  /* 儿歌图标改用 createElementNS 构造（避开 innerHTML 的 XSS 检查），
     桩必须同口径实现，否则 renderSongs 一跑就 TypeError。 */
  createElementNS(ns, t) { const e = mkEl(t); e.namespaceURI = ns; return e; },
  /* renderSongs 用 querySelectorAll 同步"全部歌名"列表的选中态 */
  querySelectorAll() { return []; },
  body: mkEl("body"),
  addEventListener() {},
  execCommand() { return true; },
};

const ctx = {
  document,
  window: { speechSynthesis: null },
  navigator: {},
  setTimeout() {},
  console,
  JSON, Math, Date, String, Number, Array, Object, RegExp,
};
ctx.window.document = document;
vm.createContext(ctx);
vm.runInContext(code, ctx);

const { DATA, state, compose, TURNS } = ctx;
if (!DATA || !compose) throw new Error("script 未暴露 DATA / compose");

/* ---------- 逐组合断言 ---------- */
const bad = [];
let total = 0;
let minWords = 99, maxWords = 0, wordsSum = 0, wordCount = 0;
const brands = [];
const BRAND = ["sss", "super simple", "小小优趣", "小彼恩", "毛毛虫", "彩虹兔"];

function check(kind, label, scene, song, age) {
  total++;
  state.scene = scene || "";
  state.song = song;
  state.age = age;
  state.variant = 0;
  state.used = {};
  const res = compose();
  const rows = (res.rows || []).filter(Boolean);

  if (rows.length !== 5) {
    bad.push(kind + " " + label + " " + DATA.a[age] + " → 只有 " + rows.length + " 句");
    return;
  }
  const turns = rows.map(r => r.turn);
  if (new Set(turns).size !== 5) {
    bad.push(kind + " " + label + " " + DATA.a[age] + " → 轮次重复 " + turns.join("/"));
  }
  const ens = rows.map(r => (r.en || "").trim());
  if (ens.some(e => !e)) bad.push(kind + " " + label + " " + DATA.a[age] + " → 有空英文句");
  if (new Set(ens.map(e => e.toLowerCase())).size !== 5) {
    bad.push(kind + " " + label + " " + DATA.a[age] + " → 有重复句");
  }
  rows.forEach(r => {
    const w = (r.en || "").trim().split(/\s+/).filter(Boolean).length;
    if (w) { minWords = Math.min(minWords, w); maxWords = Math.max(maxWords, w); wordsSum += w; wordCount++; }
    // 只查句中省略号。句末的「…」是合法的拖音（如「让我们一起数泡泡 123…」），
    // 早先按"含省略号"一刀切，把这类正常句子误判成截断。
    if (r.cn && /…/.test(r.cn) && !/…$/.test(r.cn)) {
      bad.push(kind + " " + label + " → 中文句中省略号：" + r.cn);
    }
    const low = (r.en || "").toLowerCase();
    BRAND.forEach(b => { if (low.indexOf(b) >= 0) brands.push(b + " @ " + r.en); });
  });
}

DATA.s.forEach(function (sc) {
  for (let a = 0; a < DATA.a.length; a++) check("场景", sc, sc, -1, a);
});
/* 歌名本身也是 DATA.s 里的一项，上面那一轮已经按"场景"跑过；这里再按
   state.song 跑一遍，验证的是走歌单入口时取句的下标对得上（歌单里存的是
   scene 下标，串了就会出成另一首歌的句子） */
DATA.songs.forEach(function (t, i) {
  for (let a = 0; a < DATA.a.length; a++) check("儿歌", t[0], "", i, a);
});

/* 儿歌有两个入口：点歌单（state.song >= 0）和按名字搜（state.scene = 歌名）。
   2026-12-02 之前这两条路走两套取句阶梯，同一首歌出不同句子——从搜索进去会
   跨场景借句（「Red Light, Green Light」拿到「Are you ready to take a bath?」）。
   现在合流了，这条断言把它钉住：任何一边以后被改回去，这里立刻红。 */
const drift = [];
DATA.songs.forEach(function (t, i) {
  for (let a = 0; a < DATA.a.length; a++) {
    state.scene = ""; state.song = i; state.age = a; state.variant = 0; state.used = {};
    const byRail = (compose().rows || []).filter(Boolean).map(r => r.en).join(" ‖ ");
    state.scene = t[0]; state.song = -1; state.age = a; state.variant = 0; state.used = {};
    const bySearch = (compose().rows || []).filter(Boolean).map(r => r.en).join(" ‖ ");
    if (byRail !== bySearch) {
      drift.push(t[0] + " " + DATA.a[a] + "\n     歌单：" + byRail + "\n     搜索：" + bySearch);
    }
  }
});
if (drift.length) {
  console.log("\n✗ 儿歌两个入口出的句子不一致 " + drift.length + " 处：");
  drift.forEach(d => console.log("  " + d));
  process.exit(1);
}

console.log("组合总数：" + total);
console.log("句长：最短 " + minWords + " 词 / 最长 " + maxWords + " 词 / 平均 " +
  (wordsSum / wordCount).toFixed(1) + " 词");
if (brands.length) console.log("⚠ 检出品牌词 " + brands.length + " 处：" + brands.slice(0, 5).join("; "));

if (bad.length) {
  console.log("\n✗ 失败 " + bad.length + " 条（共 " + total + " 组合）：");
  bad.slice(0, 25).forEach(b => console.log("  " + b));
  if (bad.length > 25) console.log("  ... 其余 " + (bad.length - 25) + " 条省略");
  process.exit(1);
}
console.log("\n✓ 全部 " + total + " 个组合都生成 5 句、5 种不同轮次、无空句、无重复");
