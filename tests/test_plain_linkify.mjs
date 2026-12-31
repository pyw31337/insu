import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";

const script = fs.readFileSync(process.env.PLAIN_LINKIFY_PATH || new URL("../js/plain-linkify.js", import.meta.url), "utf8");

class Node {
  constructor(doc) { this.ownerDocument = doc; this.parentNode = null; this.childNodes = []; }
  get firstChild() { return this.childNodes[0] || null; }
  get parentElement() { return this.parentNode instanceof Element ? this.parentNode : null; }
  get children() { return this.childNodes.filter(n => n instanceof Element); }
  appendChild(n) {
    if (n.parentNode) n.parentNode.removeChild(n);
    this.childNodes.push(n); n.parentNode = this; return n;
  }
  removeChild(n) {
    this.childNodes.splice(this.childNodes.indexOf(n), 1); n.parentNode = null; return n;
  }
  insertBefore(n, ref) {
    if (n.parentNode) n.parentNode.removeChild(n);
    const i = this.childNodes.indexOf(ref);
    if (i < 0) this.childNodes.push(n); else this.childNodes.splice(i, 0, n);
    n.parentNode = this; return n;
  }
  replaceChild(n, old) { this.insertBefore(n, old); this.removeChild(old); return old; }
  contains(n) { for (let p = n; p; p = p.parentNode) if (p === this) return true; return false; }
  descendants() {
    const out = [];
    const walk = n => { for (const c of n.childNodes) { out.push(c); walk(c); } };
    walk(this); return out;
  }
  get textContent() { return this.childNodes.map(c => c.textContent).join(""); }
  set textContent(v) {
    for (const c of this.childNodes) c.parentNode = null;
    this.childNodes = [];
    if (v) this.appendChild(new Text(this.ownerDocument, String(v)));
  }
  querySelectorAll(selector) { return this.descendants().filter(n => n instanceof Element && n.matches(selector)); }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
}

class Text extends Node {
  constructor(doc, value) { super(doc); this.nodeType = 3; this.nodeValue = value; }
  get textContent() { return this.nodeValue; }
  set textContent(v) { this.nodeValue = String(v); }
  splitText(i) {
    const rest = new Text(this.ownerDocument, this.nodeValue.slice(i));
    this.nodeValue = this.nodeValue.slice(0, i);
    const idx = this.parentNode.childNodes.indexOf(this);
    this.parentNode.childNodes.splice(idx + 1, 0, rest);
    rest.parentNode = this.parentNode;
    return rest;
  }
}

class Element extends Node {
  constructor(doc, tag, attrs = {}) {
    super(doc); this.nodeType = 1; this.tagName = tag.toUpperCase(); this.attrs = new Map(Object.entries(attrs));
    const data = name => "data-" + name.replace(/[A-Z]/g, c => "-" + c.toLowerCase());
    this.dataset = new Proxy({}, {
      get: (_, name) => this.attrs.get(data(String(name))),
      set: (_, name, value) => { this.attrs.set(data(String(name)), String(value)); return true; }
    });
  }
  getAttribute(n) { return this.attrs.has(n) ? this.attrs.get(n) : null; }
  setAttribute(n, v) { this.attrs.set(n, String(v)); }
  removeAttribute(n) { this.attrs.delete(n); }
  matches(selector) {
    return selector.split(",").some(raw => {
      const s = raw.trim();
      const attr = s.match(/^\[([^\]=]+)(?:="([^"]*)")?\]$/);
      if (attr) return this.attrs.has(attr[1]) && (attr[2] === undefined || this.attrs.get(attr[1]) === attr[2]);
      if (s.startsWith(".")) return (this.getAttribute("class") || "").split(/\s+/).includes(s.slice(1));
      if (s.startsWith("#")) return this.getAttribute("id") === s.slice(1);
      return this.tagName.toLowerCase() === s.toLowerCase();
    });
  }
  closest(selector) {
    for (let p = this; p instanceof Element; p = p.parentNode) if (p.matches(selector)) return p;
    return null;
  }
}

function setup({ markRoots = false } = {}) {
  const document = new Node(null);
  document.readyState = "complete";
  document.createElement = tag => new Element(document, tag);
  Object.defineProperties(document, {
    documentElement: { get: () => document.children[0] },
    body: { get: () => document.children[0]?.children.find(e => e.tagName === "BODY") || null },
    head: { get: () => document.children[0]?.children.find(e => e.tagName === "HEAD") || null }
  });
  const add = (parent, tag, attrs = {}, ...children) => {
    const el = new Element(document, tag, attrs);
    parent.appendChild(el);
    for (const c of children) el.appendChild(typeof c === "string" ? new Text(document, c) : c);
    return el;
  };

  const html = add(document, "html", { lang: "ko", "data-product": "6a843a4e6bae56" });
  const head = add(html, "head");
  const body = add(html, "body");
  const main = add(body, "main", { "data-insurer": "삼성화재" });
  const section = add(main, "section", { "data-product": "6a843a4e6bae56" }, "짧은 영역");
  const emptySection = add(main, "div", { class: "product-name" }, "상품 카드");
  const wrapper = add(main, "span", { class: "company-name" });
  const inner = add(wrapper, "b", {}, "화");
  const explicit = add(main, "article", { "data-lets-entity": "insu_insurer", "data-name": "삼성생명" }, "구조 영역");
  const nested = add(main, "span", { "data-lets-entity": "insu_insurer", "data-name": "한화생명" });
  add(nested, "div", {}, "블록 포함");
  if (markRoots) {
    html.setAttribute("data-lets-entity", "insu_product");
    html.setAttribute("data-name", "6a843a4e6bae56");
    body.setAttribute("data-lets-entity", "insu_insurer");
    body.setAttribute("data-name", "삼성화재");
  }
  const insurer = add(main, "span", { "data-insurer": "현대해상" }, "현대해상");
  const product = add(main, "strong", { "data-product": "6a843a4e6bae56" }, "상품");
  const company = add(main, "em", { class: "company-name" }, "메리츠화재");
  const paragraph = add(main, "p", {}, "보험사는 DB손해보험 입니다.");
  const existing = add(main, "a", { href: "./terms.html", "data-lets-entity": "insu_insurer", "data-name": "교보생명", id: "existing" }, "교보생명");
  const people = add(main, "a", { href: "https://pyw31337.github.io/people/org.html?id=org-7ba1691e2d7a", class: "insurer-people-link", id: "people" }, "렛츠피플 기관 정보");

  document.createTreeWalker = root => {
    const nodes = root.descendants().filter(n => n instanceof Text);
    let i = -1;
    return {
      currentNode: null,
      nextNode() { this.currentNode = nodes[++i] || null; return this.currentNode; }
    };
  };
  let observer;
  document.addEventListener = () => {};
  const LetsEntity = {
    enhance(root) {
      const nodes = root.querySelectorAll("[data-lets-entity]");
      for (let i = 0; i < nodes.length; i++) {
        const el = nodes[i];
        if (el.tagName === "A") continue;
        const a = document.createElement("a");
        const kind = el.getAttribute("data-lets-entity");
        a.setAttribute("data-entity", kind);
        a.setAttribute("href", kind === "insu_product"
          ? "https://pyw31337.github.io/insu/"
          : "https://pyw31337.github.io/insu/terms.html?insurer=" + encodeURIComponent(el.getAttribute("data-name")));
        while (el.firstChild) a.appendChild(el.firstChild);
        el.parentNode.replaceChild(a, el);
      }
    }
  };
  const window = { LetsEntity };
  vm.runInNewContext(script, {
    window, document, NodeFilter: { SHOW_TEXT: 4 },
    MutationObserver: class { constructor(cb) { observer = cb; } observe() {} disconnect() {} },
    setTimeout: () => 0
  });
  return { document, html, body, main, section, emptySection, wrapper, inner, explicit, nested, insurer, product, company, paragraph, existing, people, add, mutate: () => observer() };
}

function assertStructure(t) {
  assert.equal(t.document.documentElement, t.html);
  assert.equal(t.document.documentElement.tagName, "HTML");
  assert.equal(t.document.body, t.body);
  assert.equal(t.html.getAttribute("lang"), "ko");
  for (const el of [t.html, t.body, t.main, t.section, t.emptySection, t.wrapper, t.explicit, t.nested]) {
    assert.equal(el.parentNode !== null, true, el.tagName + " must remain attached");
  }
}

test("product root and structural containers are never marked or replaced", () => {
  const t = setup();
  assertStructure(t);
  for (const el of [t.html, t.body, t.main, t.section, t.emptySection, t.wrapper]) {
    assert.equal(el.getAttribute("data-lets-entity"), null, el.tagName);
  }
});

test("already marked roots and structural containers are not passed to the SDK", () => {
  const t = setup({ markRoots: true });
  assertStructure(t);
});

test("inline entities are linked and repeated mutations do not duplicate them", () => {
  const t = setup();
  const links = () => t.body.querySelectorAll("a").filter(a => a.getAttribute("data-entity"));
  const summary = () => links().map(a => a.getAttribute("data-entity") + ":" + a.textContent).sort();
  const expected = [
    "insu_insurer:DB손해보험",
    "insu_insurer:메리츠화재",
    "insu_insurer:현대해상",
    "insu_product:상품"
  ].sort();
  assert.deepEqual(summary(), expected);
  assert.equal(t.paragraph.textContent, "보험사는 DB손해보험 입니다.");
  assert.equal(t.document.querySelector("#existing"), t.existing);
  assert.equal(t.existing.getAttribute("href"), "./terms.html");
  assert.equal(t.people.getAttribute("href"), "https://pyw31337.github.io/people/org.html?id=org-7ba1691e2d7a");
  t.mutate();
  assert.deepEqual(summary(), expected);
  t.add(t.main, "p", {}, "추가: 삼성화재");
  t.mutate();
  assert.equal(links().length, expected.length + 1);
  assertStructure(t);
});
