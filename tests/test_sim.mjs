import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
const C = createRequire(import.meta.url)("../js/sim.js");
const S = C.calc || C, M = 10000, E = 100000000;

test("금액 읽기", () => {
  assert.equal(S.parseWon("1억 5천만원"), 1.5 * E);
  assert.equal(S.parseWon("7천만원"), 7000 * M);
  assert.equal(S.parseWon("20,200원"), 20200);
  assert.equal(S.parseWon("없음"), 0);
  assert.equal(S.wonText(3.2 * E), "3억 2,000만원");
});
test("나이 보험료: 표 값은 그대로, 사이는 추정, 밖은 없음", () => {
  const r = [[30, 100, 90], [40, 200, 180]];
  assert.deepEqual(S.premiumAt(r, 40, "f"), { v: 180, est: false });
  const m = S.premiumAt(r, 35, "m");
  assert.ok(m.est && m.v > 100 && m.v < 200);
  assert.equal(S.premiumAt(r, 29, "m"), null);
});
test("풍수해 약관 지급식", () => {
  assert.equal(S.stormPay({ area: 50, house: "a", damage: "flood" }).house, 800 * M);
  assert.equal(S.stormPay({ area: 60, house: "a", damage: "flood" }).house, 890 * M);
  assert.equal(S.stormPay({ area: 50, house: "d", damage: "half" }).house, 2500 * M);
  assert.equal(S.stormPay({ area: 60, house: "a", damage: "flood", ext: true }).more, 890 * M);
});
test("화재 80% 비례보상과 실손", () => {
  const o = { value: E, insured: 0.4 * E, loss: 0.2 * E };
  assert.equal(S.firePay({ ...o, rule: "80" }), 0.1 * E);
  assert.equal(S.firePay({ ...o, rule: "real" }), 0.2 * E);
  assert.equal(S.firePay({ value: E, insured: 0.8 * E, loss: E, rule: "80" }), 0.8 * E);
});
