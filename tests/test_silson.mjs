// 실행: node --test tests/test_silson.mjs  — 기대값은 약관 문구로 손계산한 값이다.
import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
const { calc, genOf } = createRequire(import.meta.url)("../js/silson.js");

const paid = (o) => calc(o).paid;
test("입원: 정액 공제를 더하지 않는다", () => {
  const b = { visit: "in", kind: "general", amount: 1200000 };
  assert.deepEqual(["1", "2", "3", "4", "5"].map((gen) => paid({ ...b, gen })), [1200000, 960000, 960000, 840000, 600000]);
});
test("입원 자기부담 연 200만원 상한(2·3세대)과 5세대 300만원 한도", () => {
  const b = { visit: "in", kind: "general", amount: 20000000 };
  assert.equal(paid({ ...b, gen: "2" }), 18000000);
  assert.equal(paid({ ...b, gen: "4" }), 14000000);
  assert.equal(paid({ ...b, gen: "5" }), 3000000);
});
test("통원: 큰 금액 하나만 공제하고 1회 한도를 지킨다", () => {
  assert.equal(paid({ gen: "4", visit: "out", amount: 50000 }), 20000);   // max(3만, 1.5만)
  assert.equal(paid({ gen: "4", visit: "out", amount: 200000 }), 140000); // max(3만, 6만)
  assert.equal(paid({ gen: "4", visit: "out", amount: 1200000 }), 200000);
  assert.equal(paid({ gen: "5", visit: "out", amount: 80000 }), 30000);
  assert.equal(paid({ gen: "4", visit: "out", amount: 20000 }), 0);
});
test("도수치료 2026년 7월 이전", () => {
  const b = { kind: "dosu", era: "old", amount: 1680000, count: 10 };
  assert.deepEqual(["1", "2", "3", "4"].map((gen) => paid({ ...b, gen })), [1630000, 1344000, 1176000, 1176000]);
  assert.equal(calc({ ...b, gen: "5" }).excluded, true);
});
test("도수치료 관리급여", () => {
  const b = { kind: "dosu", era: "new", amount: 416580, count: 10 };
  assert.equal(paid({ ...b, gen: "4" }), 316580);
  assert.equal(paid({ ...b, gen: "5" }), 20829);
  assert.equal(paid({ ...b, gen: "1" }), 366580);
});
test("다초점렌즈: 4·5세대 제외", () => {
  for (const gen of ["4", "5"]) assert.equal(calc({ gen, visit: "in", kind: "lens", amount: 3200000 }).excluded, true);
  assert.equal(paid({ gen: "2", visit: "in", kind: "lens", amount: 3200000 }), 2560000);
});
test("선택형 할인특약(세 유형 모두)", () => {
  assert.equal(paid({ gen: "1", rider: true, visit: "in", amount: 2000000 }), 1600000);
  assert.equal(paid({ gen: "1", rider: true, visit: "out", amount: 200000 }), 160000);
  assert.equal(calc({ gen: "1", rider: true, kind: "inject", amount: 100000 }).excluded, true);
});
test("비급여 주사료", () => {
  assert.deepEqual(["1", "2", "3", "4", "5"].map((gen) => paid({ gen, kind: "inject", amount: 100000 })), [95000, 80000, 70000, 70000, 0]);
});
test("청구액 = 지급 + 자기부담 + 한도초과·제외", () => {
  for (const gen of "12345") for (const visit of ["in", "out"]) for (const kind of ["general", "lens", "dosu"]) for (const amount of [0, 9999, 333333, 9000000]) {
    const r = calc({ gen, visit, kind, amount, count: 10 });
    assert.equal(r.paid + r.self + r.over, r.claim); assert.ok(r.paid >= 0 && r.over >= 0, JSON.stringify(r));
  }
});
test("가입일로 세대 판별", () => {
  assert.deepEqual(genOf("2009-09-30"), { gen: "1", early: true });
  assert.deepEqual(genOf("2013-04-01"), { gen: "2", early: false });
  assert.equal(genOf("2017-04-01").gen, "3"); assert.equal(genOf("2026-05-06").gen, "5"); assert.equal(genOf("x"), null);
});
