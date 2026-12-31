
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const links = require("../js/insurer-people-link.js");
const data = JSON.parse(fs.readFileSync(new URL("../data/insurer_entity_map.json", import.meta.url), "utf8"));

test("insurer links use stored people IDs and canonical URLs", () => {
  const index = links.createIndex(data);
  for (const row of data.insurers) {
    assert.equal(index.find(row.insurer_id, null), row);
    assert.equal(index.find(null, row.name), row);
    assert.ok(links.html(row).includes('href="https://pyw31337.github.io/people/org.html?id=' + row.people_org_id + '"'));
  }
  assert.equal(links.url(index.find("001", null)), "https://pyw31337.github.io/people/org.html?id=org-7ba1691e2d7a");
});

test("null or invalid people IDs produce no link", () => {
  assert.equal(links.html(null), "");
  assert.equal(links.url({ name: "보험사", people_org_id: null }), null);
  assert.equal(links.html({ name: "보험사", people_org_id: null }), "");
  assert.equal(links.html({ name: "보험사", people_org_id: "javascript:alert(1)" }), "");
  assert.equal(links.createIndex(data).find(null, null), null);
});
