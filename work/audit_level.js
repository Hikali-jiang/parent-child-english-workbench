#!/usr/bin/env node
/**
 * 只回答一个问题：哪些场景的某一轮，拿到的不是"本场景自己的句子"。
 *
 *   node audit_level.js        # 全部 5 轮
 *   node audit_level.js 1      # 只看下标 1（给选择）
 *
 * test_page.js 保证 5 句不重复，但保证不了"这句是借来的"。
 * 借句本身是这个库的机制（儿歌只有 5 句也得凑够 5 轮），
 * 需要盯的是**借来了但贴不上题**——那只能一个个场景看清单。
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
  document, window: { speechSynthesis: null }, navigator: {}, setTimeout() {}, console,
  JSON, Math, Date, String, Number, Array, Object, RegExp,
};
ctx.window.document = document;
vm.createContext(ctx);
vm.runInContext(code, ctx);

const { DATA, state, compose } = ctx;
const want = process.argv[2] === undefined ? null : Number(process.argv[2]);
const hits = [];

DATA.s.forEach(function (sc) {
  state.scene = sc; state.song = -1; state.age = 2; state.variant = 0; state.used = {};
  const rows = (compose().rows || []).filter(Boolean);
  rows.forEach(function (r, i) {
    if (want !== null && i !== want) return;
    if (r.level === "同场景") return;
    hits.push((want === null ? DATA.t[i] + " " : "") + sc + "  ←" + r.level + "— " + r.en);
  });
});

console.log("借句统计：" + hits.length + " 处");
console.log(hits.join("\n"));
