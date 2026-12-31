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
