/* 내 조건으로 계산해 보기 — 요약서·약관에 적힌 값만 쓴다. 적힌 값 사이를 이은 숫자는 화면에 '추정'이라고 쓴다.
   계산식(LISim.calc)은 tests/test_sim.mjs 에서 검사한다. */
(function (root) {
  const MAN = 10000, EOK = 100000000;

  /* ---------------------------------------------------------------- 계산식 */
  function parseWon(s) {
    let t = String(s || "").replace(/[,\s원]/g, ""), n = 0;
    if (!/\d/.test(t)) return 0;
    const e = /^(\d+(?:\.\d+)?)억/.exec(t);
    if (e) { n += Number(e[1]) * EOK; t = t.slice(e[0].length); }
    const m = /^(\d+)(천)?(백)?만/.exec(t);
    if (m) { n += Number(m[1]) * (m[2] ? 1000 : 1) * (m[3] ? 100 : 1) * MAN; t = t.slice(m[0].length); }
    return n + (/^\d+$/.test(t) ? Number(t) : 0);
  }
  function wonText(v) {
    const n = Math.round(v), e = Math.floor(n / EOK), m = Math.floor((n % EOK) / MAN), r = n % MAN;
    return [e ? `${e}억` : "", m ? `${m.toLocaleString("ko-KR")}만` : "", r && !e ? r.toLocaleString("ko-KR") : ""].filter(Boolean).join(" ").replace(/^$/, "0") + "원";
  }
  /* 나이별 보험료표 [[나이,남,여],…] 에서 읽는다. 표에 없는 나이는 앞뒤 값을 잇는다(est). 표 밖은 null */
  function premiumAt(rows, age, sex) {
    const c = sex === "f" ? 2 : 1;
    const hit = rows.find((r) => r[0] === age);
    if (hit) return { v: hit[c], est: false };
    for (let i = 1; i < rows.length; i++) {
      const a = rows[i - 1], b = rows[i];
      if (a[0] < age && age < b[0]) return { v: Math.round(a[c] * Math.pow(b[c] / a[c], (age - a[0]) / (b[0] - a[0]))), est: true };
    }
    return null;
  }
  const payYears = (basis, age) => {
    const m = /(\d{1,2})\s*년\s*(?:월\s*)?납/.exec(basis);
    if (m) return Number(m[1]);
    const t = /(\d{1,3})\s*(년|세)\s*만기.{0,8}전기납/.exec(basis);
    return !t ? null : t[2] === "년" ? Number(t[1]) : Number(t[1]) > age ? Number(t[1]) - age : null;
  };
  const baseAmount = (basis) => {
    const m = /가입금액\s*(?:각\s*)?([\d,]+\s*(?:억|만)\s*원)/.exec(basis) || /\)\s*([\d,]+\s*억)/.exec(basis);
    return m ? parseWon(m[1]) : 0;
  };
  /* 풍수해·지진재해보험(Ⅰ) 약관 지급식. house: d 단독 · a 공동주택 */
  function stormPay(o) {
    const small = o.area <= 50, d = o.house === "d";
    const house = small ? (d ? 5000 : 4500) * MAN : (d ? 100 : 90) * MAN * o.area;
    const goods = small ? (d ? 750 : 675) * MAN : (d ? 15 : 13.5) * MAN * o.area;
    if (o.damage === "flood") {
      const f = small ? 800 * MAN : 350 * MAN + 9 * MAN * o.area;
      return { house: f, more: o.ext ? f : 0, goods: o.goods ? (small ? 600 * MAN : 262.5 * MAN + 6.75 * MAN * o.area) : 0, limit: house };
    }
    const r = { full: 1, most: 0.7, half: 0.5, part: 0.25 }[o.damage];
    return { house: house * r, more: 0, goods: o.goods ? goods * r : 0, limit: house };
  }
  /* 주택화재. value 건물값(땅 제외) · insured 가입금액 · loss 손해액 · rule: "80" 비례보상, "real" 실손 */
  function firePay(o) {
    const cap = Math.min(o.insured, o.value), need = o.value * 0.8;
    if (o.rule === "80" && o.insured < need) return Math.min(o.loss * o.insured / need, cap);
    return Math.min(o.loss, cap);
  }
  /* 요약서 예시 보험료를 가입금액에 비례해 늘리거나 줄인 값. 다른 보장이 섞인 예시는 쓰지 않는다 */
  function firePremium(p, house, insured) {
    const x = (p.prices || []).find((e) => e.house.startsWith(house) && /^1년/.test(e.per) && parseWon(e.bld) && (!e.extra || e.extra === "화재만"));
    if (!x) return null;
    const sum = parseWon(x.bld) + parseWon(x.goods);
    return { v: Math.round(parseWon(x.v) * insured / sum / 100) * 100, from: x, sum };
  }
  const calc = { parseWon, wonText, premiumAt, payYears, baseAmount, stormPay, firePay, firePremium };

  /* ------------------------------------------------------------------ 화면 */
  const LI = root.LI, esc = LI && LI.esc;
  const won = (n) => `${Math.round(n).toLocaleString("ko-KR")}원`;
  const brand = (n) => LI.insBrand(n);
  const seg = (name, list, on, label) => `<div class="sim-f"><span>${label}</span><div class="seg" role="group" aria-label="${label}">${list.map(([v, t]) =>
    `<button type="button" data-sim="${name}" data-v="${esc(v)}" aria-pressed="${String(v) === String(on)}"${String(v) === String(on) ? ' class="is-on"' : ""}>${t}</button>`).join("")}</div></div>`;
  const slide = (name, label, v, min, max, step, text) => `<label class="sim-f"><span>${label} <b>${text}</b></span><input type="range" data-sim="${name}" min="${min}" max="${max}" step="${step}" value="${v}" aria-valuetext="${esc(text)}"></label>`;
  const check = (name, label, on) => `<label class="sim-c"><input type="checkbox" data-sim="${name}"${on ? " checked" : ""}> ${label}</label>`;
  const presets = (list) => `<div class="sim-p"><span>바로 넣기</span>${list.map((t, i) => `<button type="button" class="chip-v3" data-preset="${i}">${t}</button>`).join("")}</div>`;
  const bars = (rows, unit) => {
    const max = Math.max(...rows.map((r) => r.v || 0), 1);
    return `<ul class="sim-bars">${rows.map((r) => `<li${r.me ? ' class="is-me"' : ""}><div>${r.k ? `<a href="${root.INSU_ROOT || ""}product.html?k=${esc(r.k)}">${brand(r.in)}</a>` : brand(r.in)}<b${r.cls ? ` class="${r.cls}"` : ""}>${r.v == null ? r.none || "자료 없음" : (unit || won)(r.v)}</b></div>${r.v == null ? "" : `<i style="width:${Math.max(2, r.v / max * 100)}%"></i>`}<small>${r.note}</small></li>`).join("")}</ul>`;
  };

  function mount(el, title, sub, state, list, draw) {
    el.innerHTML = `<div class="pd-block sim"><div class="pd-block__head"><h2>${title}</h2><span>${sub}</span></div><div data-body></div></div>`;
    const body = el.querySelector("[data-body]");
    const paint = () => {
      const act = document.activeElement, key = act && body.contains(act) && act.dataset.sim ? [act.dataset.sim, act.dataset.v] : null;
      body.innerHTML = draw(state, presets(list.map((x) => x[0])));
      if (key) { const f = [...body.querySelectorAll(`[data-sim="${key[0]}"]`)].find((x) => x.dataset.v === key[1]); if (f) f.focus({ preventScroll: true }); }
    };
    body.addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.preset) Object.assign(state, list[b.dataset.preset][1]);
      else if (b.dataset.sim) state[b.dataset.sim] = b.dataset.v; else return;
      paint();
    });
    /* 끄는 동안에는 손잡이를 다시 그리지 않는다 — 결과 칸과 숫자만 바꾼다 */
    body.addEventListener("input", (e) => {
      const i = e.target; if (!i.dataset.sim) return;
      state[i.dataset.sim] = i.type === "checkbox" ? i.checked : Number(i.value);
      if (i.type === "checkbox") { paint(); return; }
      const t = document.createElement("div"); t.innerHTML = draw(state, "");
      body.querySelector(".sim-out").innerHTML = t.querySelector(".sim-out").innerHTML;
      body.querySelectorAll("input[type=range]").forEach((x) => {
        const n = t.querySelector(`input[data-sim="${x.dataset.sim}"]`);
        x.closest("label").querySelector("b").textContent = n.closest("label").querySelector("b").textContent;
        x.setAttribute("aria-valuetext", n.getAttribute("aria-valuetext"));
        if (x !== i) { x.min = n.min; x.max = n.max; x.value = n.value; }
      });
    });
    paint();
  }

  /* 1) 성별·나이 → 월 보험료 */
  function person(el, cmp) {
    const all = [cmp.self, ...(cmp.peers || [])].filter((p) => p.price && p.price.ages);
    if (!all.length) return false;
    const me = all[0], tables = me.price.ages, mine = me === cmp.self;
    const lo = Math.min(...all.flatMap((p) => p.price.ages.map((t) => t.rows[0][0]))), hi = Math.max(...all.flatMap((p) => p.price.ages.map((t) => t.rows[t.rows.length - 1][0])));
    const base = baseAmount(tables[0].basis);
    const PRE = [["30세 남성", { sex: "m", age: 30 }], ["40세 여성", { sex: "f", age: 40 }], ["50세 남성", { sex: "m", age: 50 }], ["60세 여성", { sex: "f", age: 60 }]].filter(([, s]) => s.age >= lo && s.age <= hi);
    mount(el, "내 나이로 보험료 보기", "요약서 보험료표 기준", { sex: "m", age: Math.min(Math.max(40, lo), hi), t: 0, x: 1 }, PRE, (s, pre) => {
      const t = tables[s.t] || tables[0], r = premiumAt(t.rows, Number(s.age), s.sex), k = Number(s.x);
      const yrs = r && payYears(t.basis, Number(s.age)), v = r && r.v * k;
      const rows = all.map((p) => {
        const q = p === me ? t : p.price.ages[0], a = premiumAt(q.rows, Number(s.age), s.sex);
        return { in: p.in, k: p === cmp.self ? "" : p.k, me: p === cmp.self, v: a && (p === me ? a.v * k : a.v), none: "이 나이는 표에 없음", note: `${esc(p.n)}<br>${esc(q.v ? q.v + ", " : "")}${esc(q.basis)}${a && a.est ? " · 추정" : ""}` };
      });
      return `${pre}<div class="sim-in">${seg("sex", [["m", "남성"], ["f", "여성"]], s.sex, "성별")}${tables.length > 1 ? seg("t", tables.map((x, i) => [i, esc(x.v || `유형 ${i + 1}`)]), s.t, "유형") : ""}
        ${slide("age", "나이", s.age, lo, hi, 1, `${s.age}세`)}${base ? seg("x", [[0.5, wonText(base / 2)], [1, wonText(base)], [2, wonText(base * 2)]], s.x, "가입금액") : ""}</div>
        <div class="sim-out" aria-live="polite"><p class="sim-big">${r ? `<small>${mine ? "" : `${brand(me.in)} `}월 보험료${r.est || k !== 1 ? " (추정)" : ""}</small><mark class="hl">${won(v)}</mark>${yrs ? `<span>${yrs}년 동안 모두 ${wonText(v * 12 * yrs)}</span>` : ""}` : `<small>${s.age}세 보험료는 표에 없습니다</small>`}</p>
        ${all.length > 1 ? `<h3 class="pd-why__h">같은 나이의 비슷한 상품</h3>${bars(rows)}<p class="pd-facts__note">회사마다 가입금액과 내는 기간이 다릅니다. 이름 아래 조건을 함께 보세요.</p>` : ""}
        <p class="pd-facts__note">기준: ${esc(t.basis)}. 요약서에 있는 나이는 ${t.rows.map((x) => x[0]).join(", ")}세이며, 그 사이 나이와 다른 가입금액은 비례해 계산한 추정값입니다. 실제 보험료는 건강 상태와 특약에 따라 다릅니다.</p></div>`;
    });
    return true;
  }

  /* 2) 풍수해·지진재해 → 받을 돈 */
  function storm(el, cmp) {
    if (!(cmp.hand_rows || []).some(([k]) => k === "storm_total")) return false;
    const DMG = [["full", "완전히 부서짐"], ["most", "절반 넘게"], ["half", "절반"], ["part", "기둥·보 수리"], ["flood", "물에 잠김"]];
    const PRE = [["빌라 60㎡ 침수", { house: "a", area: 60, damage: "flood" }], ["단독주택 100㎡ 침수", { house: "d", area: 100, damage: "flood" }], ["아파트 84㎡ 지진 반파", { house: "a", area: 84, damage: "half" }], ["단독주택 50㎡ 전파", { house: "d", area: 50, damage: "full" }]];
    mount(el, "우리 집이면 얼마 받나", "약관 지급 기준", { house: "a", area: 60, damage: "flood", ext: false, goods: false }, PRE, (s, pre) => {
      const p = stormPay({ ...s, area: Number(s.area) }), sum = p.house + p.more + p.goods;
      const parts = [["집", p.house], ["침수 확장 특약", p.more], ["가재도구 특약", p.goods]].filter((x) => x[1]);
      const ex = [cmp.self, ...(cmp.peers || [])].map((c) => [c, /^([\d,]+원) \((.*)\)$/.exec((c.hand || {}).year_prem || "")]).filter((x) => x[1]);
      return `${pre}<div class="sim-in">${seg("house", [["a", "아파트·빌라"], ["d", "단독주택"]], s.house, "집 종류")}${slide("area", "집 넓이", s.area, 20, 200, 1, `${s.area}㎡ (${Math.round(s.area / 3.3058)}평)`)}
        ${seg("damage", DMG, s.damage, "피해 정도")}<div class="sim-f"><span>특약</span>${check("goods", "가재도구 특약", s.goods)}${check("ext", "침수 확장 특약", s.ext)}</div></div>
        <div class="sim-out" aria-live="polite"><p class="sim-big"><small>받을 수 있는 보험금</small><mark class="hl">${wonText(sum)}</mark><span>${parts.length > 1 ? parts.map(([l, v]) => `${l} ${wonText(v)}`).join(" + ") : `집 가입금액 ${wonText(p.limit)}${s.damage === "flood" ? "" : ` 기준`}`}</span></p>
        <p class="pd-facts__note">가입비율 100%로 들었을 때입니다. 지급 기준은 ${esc([cmp.self, ...(cmp.peers || [])].filter((x) => (x.hand || {}).storm_total).map((x) => x.in).join(", "))} 약관이 같습니다. 침수 확장 특약은 물에 잠겼을 때만 더해집니다.</p>
        ${ex.length ? `<h3 class="pd-why__h">1년 보험료 예시(본인 부담)</h3><ul class="sim-ex">${ex.map(([c, m]) => `<li>${brand(c.in)}<b>${esc(m[1])}</b><small>${esc(m[2])}</small></li>`).join("")}</ul><p class="pd-facts__note">보험료는 지역과 지원 비율에 따라 달라 이 화면에서 계산하지 않습니다. 위 금액은 회사마다 지역과 집이 다른 예시입니다.</p>` : ""}</div>`;
    });
    return true;
  }

  /* 3) 주택화재 → 보험료와 받을 돈 */
  function fire(el, table, selfKey) {
    const ps = table.products.filter((p) => p.kind === "1년형" && p.cells.calc);
    if (!ps.length) return false;
    const PRE = [["8억대 아파트", { house: "아파트", price: 8, ratio: 40, cover: 100, loss: 30 }], ["3억대 빌라", { house: "연립주택", price: 3, ratio: 50, cover: 100, loss: 50 }], ["5억대 단독주택", { house: "단독주택", price: 5, ratio: 40, cover: 100, loss: 100 }], ["절반만 가입한 아파트", { house: "아파트", price: 8, ratio: 40, cover: 50, loss: 30 }]];
    mount(el, "우리 집이면 얼마 내고 얼마 받나", "요약서 예시와 약관 지급식", { ...PRE[0][1] }, PRE, (s, pre) => {
      const value = s.price * EOK * s.ratio / 100, insured = value * s.cover / 100, loss = value * s.loss / 100;
      const rows = ps.map((p) => {
        const rule = p.cells.calc[1].includes("80%") ? "80" : "real";
        return { p, rule, pay: firePay({ value, insured, loss, rule }), prem: firePremium(p, s.house, insured) };
      }).sort((a, b) => (b.p.k === selfKey) - (a.p.k === selfKey) || (a.prem ? a.prem.v : 1e12) - (b.prem ? b.prem.v : 1e12));
      const p80 = firePay({ value, insured, loss, rule: "80" }), real = firePay({ value, insured, loss, rule: "real" });
      const cut = p80 < real - 1;
      return `${pre}<div class="sim-in">${seg("house", [["아파트", "아파트"], ["연립주택", "빌라·연립"], ["단독주택", "단독주택"]], s.house, "집 종류")}${slide("price", "집값", s.price, 1, 20, 0.5, `${s.price}억원`)}
        ${slide("ratio", "집값 중 건물 몫", s.ratio, 20, 80, 5, `${s.ratio}% · ${wonText(value)}`)}${slide("cover", "가입금액", s.cover, 20, 100, 5, `${wonText(insured)} (건물값의 ${s.cover}%)`)}${slide("loss", "불로 생긴 피해", s.loss, 10, 100, 5, `${wonText(loss)}${s.loss === 100 ? " (다 탐)" : ""}`)}</div>
        <div class="sim-out" aria-live="polite"><p class="sim-big"><small>받을 수 있는 보험금</small><mark class="hl">${wonText(cut ? p80 : real)}</mark><span${cut ? ' class="is-bad"' : ""}>${cut ? `80% 기준에 못 미쳐 ${wonText(real - p80)} 덜 받습니다. 비례보상을 하지 않는 상품은 ${wonText(real)}` : `피해 ${wonText(loss)} 중에서`}</span></p>
        ${bars(rows.filter((r) => r.prem || r.p.k === selfKey).map((r) => ({ in: r.p.in, k: r.p.k === selfKey ? "" : r.p.k, me: r.p.k === selfKey, v: r.prem && r.prem.v, none: `${s.house === "연립주택" ? "빌라" : esc(s.house)} 예시 없음`,
          note: `${esc(r.p.n)}<br>보험금 <b${r.pay < real - 1 ? ' class="is-bad"' : ""}>${wonText(r.pay)}</b> · ${r.rule === "80" ? "80% 비례보상" : "손해 전액"}${r.prem ? `<br>요약서 예시 ${esc(r.prem.from.v)}(${esc(r.prem.from.house)}, ${wonText(r.prem.sum)})에서 계산한 추정` : ""}` })), (v) => `1년 약 ${won(v)}`)}
        ${rows.some((r) => !r.prem && r.p.k !== selfKey) ? `<p class="pd-facts__note">요약서에 ${s.house === "연립주택" ? "빌라·연립" : esc(s.house)} 예시가 없어 보험료를 계산하지 못한 회사: ${[...new Set(rows.filter((r) => !r.prem && r.p.k !== selfKey).map((r) => r.p.in))].map(brand).join(" ")}</p>` : ""}
        <p class="pd-facts__note">불에 타지 않는 땅값은 빼고 건물값만 보험에 듭니다. 건물 몫 ${s.ratio}%는 가정이니 집에 맞게 바꾸세요. 보험료는 요약서 예시를 가입금액에 비례해 계산한 <b>추정값</b>이며 건물 구조, 층, 특약에 따라 다릅니다.</p></div>`;
    });
    return true;
  }

  root.LISim = { calc, person, storm, fire };
  if (typeof module !== "undefined") module.exports = root.LISim;
})(typeof window !== "undefined" ? window : globalThis);
