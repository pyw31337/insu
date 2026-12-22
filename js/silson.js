/* 실손의료비 세대별 예상 보험금 계산 — 약관 원문에서 확인한 규칙만 쓴다.
   원칙: 통원 공제는 '정액 공제'와 '자기부담률' 중 큰 금액이다. 둘을 더하지 않는다.
   SOURCES 의 sha 는 data/insu_document_index.json 의 문서 번호이고, 규칙을 바꾸면 tests/test_silson.mjs 도 함께 고친다. */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Silson = api;
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  // 도수치료 관리급여(2026-07-01 시행): 1회 43,850원 · 본인부담률 95%
  const DOSU = { from: "2026-07-01", fee: 43850, copay: 41658, copayRate: 0.95, perYear: 15 };

  const SOURCES = {
    "1": [{ sha: "705c438439", t: "롯데손해보험 선택형 할인 제도 특별약관 사업방법서 별표(1세대 담보 목록)" }],
    "2": [{ sha: "ea32d01046", t: "롯데손해보험 2013.01 실손의료보험" }, { sha: "4fda3e7f10", t: "롯데손해보험 2015.09 실손의료보험" }],
    "3": [{ sha: "8e083d5b1f", t: "롯데손해보험 2017.04 실손의료보험" }, { sha: "04b8c66444", t: "현대해상 Hi1704 실손의료비" }],
    "4": [{ sha: "a10269f07f", t: "흥국화재 2021.07 실손의료보험" }],
    "5": [{ sha: "8da5efeab9", t: "롯데손해보험 2026.05 let:safe 실손의료보험" }, { sha: "809bac6162", t: "AIG손해보험 5세대 실손의료보험" }]
  };

  /* in/out: 비급여 일반(3대 비급여 제외)
     rate 자기부담률 · min 통원 1회 최소 공제 · cap 통원 1회(일) 지급 한도 · yearSelfCap 입원 자기부담 연간 상한 · payCap 1회 입원 지급 한도 */
  const RULES = {
    "1": { in: { rate: 0 }, out: { rate: 0, min: 5000, cap: 300000 } },
    "2": { in: { rate: 0.2, yearSelfCap: 2000000 }, out: { rate: 0.2, min: 10000, cap: 250000 } },
    "3": { in: { rate: 0.2, yearSelfCap: 2000000 }, out: { rate: 0.2, min: 10000, cap: 250000 },
      dosu: { rate: 0.3, min: 20000, yearCap: 3500000, yearCount: 50 } },
    "4": { in: { rate: 0.3 }, out: { rate: 0.3, min: 30000, cap: 200000 },
      dosu: { rate: 0.3, min: 30000, yearCap: 3500000, yearCount: 50 },
      pay: { rate: 0.2, min: 10000, cap: 200000 } },
    "5": { in: { rate: 0.5, payCap: 3000000 }, out: { rate: 0.5, min: 50000, cap: 200000 },
      pay: { rate: 0.2, min: 10000, cap: 200000, useCopayRate: true } }
  };

  const NOTES = {
    "1": "1세대는 상품마다 다릅니다. 자기부담 없는 입원, 통원 5천원 공제, 1회 한도 30만원으로 계산했습니다. 10% 공제형이나 한도 10만~20만원 상품이면 줄어듭니다.",
    "2": "표준형과 선택형Ⅱ의 비급여 자기부담 20%로 계산했습니다. 2015년 8월 이전 선택형은 10%입니다.",
    "3": "비급여 자기부담 20%로 계산했습니다. 도수·주사·MRI는 별도 특약에 가입했을 때만 보장됩니다.",
    "4": "비급여 특약에 가입한 경우의 계산입니다.",
    "5": "중증(산정특례)이 아닌 경우의 비중증 비급여 특약 기준입니다. 중증이면 자기부담 30%가 적용됩니다."
  };
  const EXCLUDED_5 = {
    dosu: "비중증 비급여 특약은 근골격계 이학요법치료와 체외충격파치료에 든 의료비를 보상하지 않습니다.",
    inject: "비중증 비급여 특약은 항암제, 항생제, 희귀의약품을 제외한 주사료를 보상하지 않습니다."
  };
  const RIDER = "선택형 할인특약 유형Ⅰ을 고르면 근골격계 이학요법, 체외충격파, 비급여 주사료를 보상하지 않습니다.";
  const LENS = "안경, 콘택트렌즈 등을 대체하기 위한 시력교정술은 보상하지 않으며, 건강보험 대상이 아닌 치료재료를 쓴 부분은 시력교정술로 봅니다.";

  const won = (n) => Math.round(n).toLocaleString("ko-KR") + "원";
  const pct = (r) => Math.round(r * 100) + "%";

  function visitPay(amount, rule, copayRate) {
    const byRate = amount * Math.max(rule.rate, rule.useCopayRate ? (copayRate || 0) : 0);
    const self = Math.min(amount, Math.max(rule.min || 0, byRate));
    const before = amount - self;
    const paid = rule.cap ? Math.min(rule.cap, before) : before;
    return { self, paid, byRate, over: before - paid, flat: self === (rule.min || 0) && byRate < self };
  }

  /* o: { gen, visit:'in'|'out', kind:'general'|'dosu'|'lens', amount, count, era:'new'|'old' } */
  function calc(o) {
    const gen = String(o.gen), R = RULES[gen];
    const amount = Math.max(0, Number(o.amount) || 0);
    const count = Math.max(1, Math.floor(Number(o.count) || 1));
    const res = { claim: amount, self: 0, over: 0, paid: 0, excluded: false, rule: "", note: NOTES[gen], sources: SOURCES[gen] };
    const finish = () => { res.paid = Math.round(res.paid); res.self = Math.min(Math.round(res.self), amount - res.paid); res.over = amount - res.paid - res.self; return res; };
    const exclude = (why) => { res.excluded = true; res.rule = why; res.self = 0; res.over = amount; res.paid = 0; return res; };

    if (o.kind === "lens" && (gen === "4" || gen === "5")) return exclude(LENS);

    // 선택형 할인특약 세 유형을 모두 고른 경우: 유형Ⅰ 면책이 먼저, 나머지는 자기부담률 20% 이상(정액 공제와 비교해 큰 금액)
    if (o.rider && (o.kind === "dosu" || o.kind === "inject")) return exclude(RIDER);
    const floor = (r) => (o.rider ? Object.assign({}, r, { rate: Math.max(0.2, r.rate) }) : r);

    if (o.kind === "inject") {
      if (gen === "5") return exclude(EXCLUDED_5.inject);
      const v = visitPay(amount, R.dosu || R.out);   // 3·4세대 주사료 특약의 1회 공제는 도수 특약과 같다
      res.self = v.self; res.paid = v.paid;
      return finish();
    }

    if (o.kind === "dosu") {
      const each = amount / count;
      const isNew = o.era !== "old";
      let rule, n = count;
      if (isNew) {
        rule = R.pay || R.out;                    // 관리급여는 급여 통원 기준
        n = Math.min(count, DOSU.perYear);
      } else if (gen === "5") {
        return exclude(EXCLUDED_5.dosu);
      } else {
        rule = R.dosu || R.out;
        if (rule.yearCount) n = Math.min(count, rule.yearCount);
      }
      const v = visitPay(each, rule, DOSU.copayRate);
      res.self = v.self * n;
      res.paid = v.paid * n;
      if (rule.yearCap) res.paid = Math.min(rule.yearCap, res.paid);
      const parts = [];
      if (rule.min) parts.push(won(rule.min));
      if (rule.rate) parts.push(pct(rule.rate));
      if (rule.useCopayRate) parts.push("건강보험 본인부담률 " + pct(DOSU.copayRate));
      res.rule = `1회 ${won(each)}에서 ${parts.length > 1 ? parts.join(" · ") + " 중 큰 금액" : parts[0]}을 뺍니다. ${count}회 합계입니다.`;
      if (isNew) res.note = "2026년 7월부터 도수치료는 관리급여(1회 43,850원, 본인부담 95%, 연 15회)입니다. 급여 통원 기준으로 계산했으며 실제 처리는 보험사에 확인하세요. " + NOTES[gen];
      return finish();
    }

    if (o.visit === "out") {
      const out = floor(R.out), v = visitPay(amount, out);
      res.self = v.self; res.paid = v.paid;
      res.rule = (out.rate ? `${won(out.min)}과 ${pct(out.rate)} 중 큰 금액을 빼고` : `${won(R.out.min)}을 빼고`) + `, 1회 ${won(R.out.cap)}까지 지급합니다.`;
      return finish();
    }
    let self = amount * floor(R.in).rate;
    if (R.in.yearSelfCap) self = Math.min(self, R.in.yearSelfCap);
    let paid = amount - self;
    if (R.in.payCap) paid = Math.min(paid, R.in.payCap);
    res.self = self; res.paid = paid;
    res.rule = R.in.rate ? `입원 비급여 자기부담 ${pct(R.in.rate)}를 뺍니다.` : "입원 의료비를 가입금액 한도 안에서 전액 보상합니다.";
    if (R.in.yearSelfCap) res.rule += ` 자기부담은 연 ${won(R.in.yearSelfCap)}까지입니다.`;
    if (R.in.payCap) res.rule += ` 병·의원 입원은 1회 ${won(R.in.payCap)}까지 지급합니다.`;
    return finish();
  }

  /* 가입일 → 세대. 2013-03-31 이전 계약은 재가입 조건이 없는 상품이 대부분이라 전환 할인 대상 여부를 함께 돌려준다 */
  function genOf(date) {
    const d = String(date || "").slice(0, 10);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) return null;
    const gen = d < "2009-10-01" ? "1" : d < "2017-04-01" ? "2" : d < "2021-07-01" ? "3" : d < "2026-05-06" ? "4" : "5";
    return { gen, early: d <= "2013-03-31" };
  }

  return { calc, genOf, RULES, SOURCES, NOTES, DOSU, won };
});
