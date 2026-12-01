#!/usr/bin/env node
/**
 * 生成补句待办的原始清单：场景｜本场景句数｜借来的句子。
 *
 *   node audit_list.js [轮次下标]
 *
 * 只出事实，不判好坏。好坏的分类由人和 docs 做——
 * 「洗澡借了数泡泡」和「春节借了看月亮上的影子」在这张表里长得一样。
 *
 * 默认 1（给选择）。0=接住情境 1=给选择 2=动作指令 3=回应示范 4=收尾鼓励。
 * 3/4 两轮本来就是「组级兜底」设计，借句是常态不算问题，不用查。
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
const TURN = process.argv[2] === undefined ? 1 : Number(process.argv[2]);

/* 每个 scene 有多少句：直接数 DATA.r，免得再去读 csv */
const count = {};
DATA.r.forEach(function (r) { count[DATA.s[r[0]]] = (count[DATA.s[r[0]]] || 0) + 1; });

console.log("场景\t本场景句数\t借来的句子");
DATA.s.forEach(function (sc) {
  state.scene = sc; state.song = -1; state.age = 2; state.variant = 0; state.used = {};
  const rows = (compose().rows || []).filter(Boolean);
  const r = rows[TURN];
  if (!r || r.level === "同场景") return;
  console.log(sc + "\t" + (count[sc] || 0) + "\t" + r.en);
});
