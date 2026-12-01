#!/usr/bin/env node
/**
 * 取样抽查：把每个场景（和每首歌）实际会出的 5 句连同"来源层级"打出来。
 *
 *   node audit_page.js > audit_before.txt
 *
 * 存在的理由是 test_page.js 只管"结构对不对"（5 句、5 轮、不重复），
 * 管不了"这句话贴不贴题"。贴不贴题只能读，而 187 个场景逐个点开读
 * 不现实，所以先把结果落成文本，改代码前后各跑一次、直接 diff —
 * 这样"改了哪个场景、变成了什么"是看得见的，而不是靠猜。
 */
const fs = require("fs");
const vm = require("vm");
const path = require("path");

const html = fs.readFileSync(path.join(__dirname, "亲子口语工作台.html"), "utf8");
const code = html.match(/<script>([\s\S]*?)<\/script>/)[1];

function mkEl(tag) {
  const e = {
    tagName: tag, children: [], style: {}, dataset: {}, _cls: "", _txt: "", _html: "",
    setAttribute(k, v) { this[k] = v; }, getAttribute(k) { return this[k]; },
    removeAttribute(k) { delete this[k]; },
    appendChild(c) { this.children.push(c); return c; },
    insertBefore(c) { this.children.push(c); return c; },
    removeChild() {}, addEventListener() {}, removeEventListener() {},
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
  createElementNS(ns, t) { const e = mkEl(t); e.namespaceURI = ns; return e; },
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

const { DATA, state, compose } = ctx;

/* 年龄固定 24-36m：换年龄只改排序权重、不改来源层级，
   抽查要看的是"从哪个池子里拿的"，所以固定一档就够。 */
const AGE = 2;
const out = [];

function dump(kind, label, scene, song) {
  state.scene = scene || "";
  state.song = song;
  state.age = AGE;
  state.variant = 0;
  state.used = {};
  const res = compose();
  const rows = (res.rows || []).filter(Boolean);
  /* level 是 compose() 给的来源层级（同场景/同标签/兜底），
     兜底的就是没有场景内容的通用句、也是最容易"读起来不贴题"的那句 */
  const parts = rows.map(r => (r.level === "兜底" ? "「" : "") +
                               (r.en || "").trim() +
                               (r.level === "兜底" ? "」" : ""));
  out.push(kind + "｜" + label + "｜" + parts.join(" ‖ "));
}

DATA.s.forEach(function (sc) { dump("场景", sc, sc, -1); });
DATA.songs.forEach(function (t, i) { dump("儿歌", t[0], "", i); });

console.log(out.join("\n"));
