import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const LawLink = require("../js/law-ledger-link.js");

test("shardOf matches ledger-link-contract 256-bucket hash", () => {
  for (const s of ["삼성화재", "상법", "2023다250746", "  약관의  규제에 관한 법률 "]) {
    const norm = s.normalize("NFKC").toLowerCase().trim().replace(/\s+/g, " ");
    let h = 0;
    for (const ch of norm) h = (h * 31 + ch.codePointAt(0)) % 256;
    const expected = h.toString(16).padStart(2, "0");
    assert.equal(LawLink.shardOf(s), expected);
  }
});

test("buildLawUrl produces canonical URLs and rejects invalid/deprecated inputs", () => {
  assert.equal(
    LawLink.buildLawUrl("statute", { id: "1702" }),
    "https://pyw31337.github.io/law/statutes.html?law=001702"
  );
  assert.equal(
    LawLink.buildLawUrl("precedent", { id: "630253", y: "2026", t: "prec" }),
    "https://pyw31337.github.io/law/cases.html?t=prec&id=630253&y=2026"
  );
  assert.equal(LawLink.buildLawUrl("precedent", { id: "630253" }), null);
  assert.equal(LawLink.buildLawUrl("statute", { id: "상법" }), null);
});

test("resolve returns plain-text fallback when law/ledger/index.json is 404", async () => {
  LawLink.clearCache();
  const mockFetch = async () => ({ ok: false, status: 404, json: async () => ({}) });
  const r = await LawLink.resolve("precedent", "2023다250746", { fetch: mockFetch, noCache: true });
  assert.equal(r.ok, false);
  assert.equal(r.url, null);
});

test("resolve promotes exact 1 candidate and refuses ambiguous multi-candidate", async () => {
  LawLink.clearCache();
  const precShard = LawLink.shardOf("2023다250746");
  const statShard = LawLink.shardOf("상법");
  const ambigShard = LawLink.shardOf("민법");

  const mockFetch = async (url) => {
    if (url.endsWith("ledger/index.json")) {
      return {
        ok: true,
        json: async () => ({
          schema: "lets.ledger_index.v1",
          owner: "law",
          kinds: {
            precedent: { shard_template: "ledger/name-shards/precedent/{shard}.json", buckets: 256 },
            statute: { shard_template: "ledger/name-shards/statute/{shard}.json", buckets: 256 },
          },
        }),
      };
    }
    if (url.endsWith("precedent/" + precShard + ".json")) {
      return { ok: true, json: async () => ({ "2023다250746": [{ id: "601234", y: "2025", t: "prec" }] }) };
    }
    if (url.endsWith("statute/" + statShard + ".json")) {
      return { ok: true, json: async () => ({ "상법": [{ id: "001702", label: "상법" }] }) };
    }
    if (url.endsWith("statute/" + ambigShard + ".json")) {
      return { ok: true, json: async () => ({ "민법": [{ id: "001706" }, { id: "009999" }] }) };
    }
    return { ok: false, status: 404, json: async () => ({}) };
  };

  const r1 = await LawLink.resolve("precedent", "2023다250746", { fetch: mockFetch, noCache: true });
  assert.equal(r1.ok, true);
  assert.equal(r1.url, "https://pyw31337.github.io/law/cases.html?t=prec&id=601234&y=2025");

  const r2 = await LawLink.resolve("statute", "상법", { fetch: mockFetch, noCache: true });
  assert.equal(r2.ok, true);
  assert.equal(r2.url, "https://pyw31337.github.io/law/statutes.html?law=001702");

  const r3 = await LawLink.resolve("statute", "민법", { fetch: mockFetch, noCache: true });
  assert.equal(r3.ok, false);
  assert.equal(r3.url, null);
});

test("extractStatutes and extractCaseNo find expected references", () => {
  assert.equal(LawLink.extractCaseNo("대법원 2023다250746 판결"), "2023다250746");
  assert.deepEqual(
    LawLink.extractStatutes("상법 제651조 고지의무 및 약관의 규제에 관한 법률 위반"),
    ["약관의 규제에 관한 법률", "상법"]
  );
});

function setupCacheTest(t) {
  const savedStorage = Object.getOwnPropertyDescriptor(globalThis, "sessionStorage");
  const originalNow = Date.now;
  const store = new Map();
  const storage = {
    getItem: key => store.has(key) ? store.get(key) : null,
    setItem: (key, value) => store.set(key, String(value)),
    removeItem: key => store.delete(key)
  };
  Object.defineProperty(globalThis, "sessionStorage", { value: storage, configurable: true, writable: true });
  let now = 1800000000000;
  Date.now = () => now;
  const modulePath = require.resolve("../js/law-ledger-link.js");
  const reload = () => {
    delete require.cache[modulePath];
    return require(modulePath);
  };
  let api = reload();

  const base = "https://pyw31337.github.io/law/";
  const caseNo = "2023다250746";
  const indexKey = "insu.law.ledger.v1.idx:" + base;
  const shardKey = "insu.law.ledger.v1.sh:" + base + "ledger/name-shards/precedent/" + api.shardOf(caseNo) + ".json";
  const state = { indexFailure: null, shardFailure: null, calls: { index: 0, shard: 0 } };

  async function mockFetch(url) {
    const type = url.endsWith("ledger/index.json") ? "index" : "shard";
    state.calls[type]++;
    const failure = type === "index" ? state.indexFailure : state.shardFailure;
    if (failure === "404") return { ok: false, status: 404, json: async () => ({}) };
    if (failure === "network") throw new Error("network error");
    if (failure === "json") return { ok: true, json: async () => { throw new SyntaxError("invalid JSON"); } };
    if (failure === "null") return { ok: true, json: async () => null };
    return {
      ok: true,
      json: async () => type === "index"
        ? { kinds: { precedent: { shard_template: "ledger/name-shards/precedent/{shard}.json", buckets: 256 } } }
        : { [caseNo]: [{ id: "601234", y: "2025", t: "prec" }] }
    };
  }

  t.after(() => {
    Date.now = originalNow;
    api.clearCache();
    delete require.cache[modulePath];
    require(modulePath);
    if (savedStorage) Object.defineProperty(globalThis, "sessionStorage", savedStorage);
    else delete globalThis.sessionStorage;
  });

  return {
    store, storage, indexKey, shardKey, state,
    resolve: () => api.resolve("precedent", caseNo, { fetch: mockFetch }),
    reload: () => { api = reload(); },
    advance: ms => { now += ms; },
    now: () => now
  };
}

for (const type of ["index", "shard"]) {
  for (const failure of ["404", "network", "json", "null"]) {
    test(type + " " + failure + " failure is retried after 10 minutes", async t => {
      const h = setupCacheTest(t);
      h.state[type + "Failure"] = failure;
      assert.equal((await h.resolve()).ok, false);
      const key = type === "index" ? h.indexKey : h.shardKey;
      assert.equal(JSON.parse(h.storage.getItem(key)).failed_at, h.now());

      h.state[type + "Failure"] = null;
      h.advance(10 * 60 * 1000 - 1);
      assert.equal((await h.resolve()).ok, false);
      assert.equal(h.state.calls[type], 1);

      h.advance(1);
      const recovered = await h.resolve();
      assert.equal(recovered.ok, true);
      assert.equal(h.state.calls[type], 2);
      assert.equal(JSON.parse(h.storage.getItem(key)).__insuLawFetchFailure, undefined);
    });
  }

  test(type + " negative session cache expires across page reloads", async t => {
    const h = setupCacheTest(t);
    h.state[type + "Failure"] = "404";
    assert.equal((await h.resolve()).ok, false);
    h.state[type + "Failure"] = null;

    h.reload();
    h.advance(9 * 60 * 1000);
    assert.equal((await h.resolve()).ok, false);
    assert.equal(h.state.calls[type], 1);

    h.advance(60 * 1000);
    assert.equal((await h.resolve()).ok, true);
    assert.equal(h.state.calls[type], 2);

    h.state[type + "Failure"] = "404";
    h.storage.setItem(type === "index" ? h.indexKey : h.shardKey, JSON.stringify({
      __insuLawFetchFailure: true, failed_at: h.now() - 10 * 60 * 1000
    }));
    h.reload();
    h.state[type + "Failure"] = null;
    assert.equal((await h.resolve()).ok, true);
    assert.equal(h.state.calls[type], 3);
  });

  test(type + " legacy null session entry is ignored", async t => {
    const h = setupCacheTest(t);
    const key = type === "index" ? h.indexKey : h.shardKey;
    if (type === "shard") {
      assert.equal((await h.resolve()).ok, true);
      h.reload();
    }
    h.storage.setItem(key, "null");
    const before = h.state.calls[type];
    assert.equal((await h.resolve()).ok, true);
    assert.equal(h.state.calls[type], before + 1);
    assert.notEqual(h.storage.getItem(key), "null");
  });
}

test("successful index and shard results remain cached in memory and sessionStorage", async t => {
  const h = setupCacheTest(t);
  assert.equal((await h.resolve()).ok, true);
  assert.deepEqual(h.state.calls, { index: 1, shard: 1 });

  h.state.indexFailure = "404";
  h.state.shardFailure = "404";
  h.advance(24 * 60 * 60 * 1000);
  assert.equal((await h.resolve()).ok, true);
  h.reload();
  assert.equal((await h.resolve()).ok, true);
  assert.deepEqual(h.state.calls, { index: 1, shard: 1 });
  assert.ok(JSON.parse(h.storage.getItem(h.indexKey)).kinds.precedent);
  assert.equal(JSON.parse(h.storage.getItem(h.shardKey))["2023다250746"][0].id, "601234");
});
