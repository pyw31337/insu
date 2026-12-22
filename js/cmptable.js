/* 종류별 비교표(fire.html) — data/site/cmptable/<이름>.json 을 그린다. */
(function () {
  const { $, $$, esc, fetchJSON, initHeader, insBrand, brandsReady } = window.LI;
  initHeader("compare");
  const app = $("#app");
  const state = { house: "", kind: "1년형" };
  const NO = '<span class="pd-cmp__no">확인 안 됨</span>';
  let T;
  const link = (p) => `<a href="product/${esc(p.k)}.html">${esc(p.n)}</a>`;
  const seg = (name, list, on, label) => `<div class="seg" role="group" aria-label="${label}">${list.map(([v, t]) =>
    `<button type="button" data-${name}="${esc(v)}" aria-pressed="${v === on}"${v === on ? ' class="is-on"' : ""}>${esc(t)}</button>`).join("")}</div>`;

  function priceTable() {
    const rows = T.products.flatMap((p) => p.prices.map((x) => ({ p, x }))).filter((r) => !state.house || r.x.house.startsWith(state.house));
    return `<div class="pd-cmp ft-price" tabindex="0" role="region" aria-label="보험료 비교표"><table>
      <thead><tr><th scope="col">보험사·상품</th><th scope="col">보험료</th><th scope="col">집</th><th scope="col">건물</th><th scope="col">가재도구</th><th scope="col">함께 든 보장</th></tr></thead>
      <tbody>${rows.map(({ p, x }) => `<tr><th scope="row">${insBrand(p.in)}<small>${link(p)}</small></th>
        <td><b>${esc(x.v)}</b><small>${esc(x.per)}</small></td><td>${esc(x.house)}</td><td>${esc(x.bld)}</td>
        <td>${x.goods ? esc(x.goods) : "미포함"}</td><td>${x.extra ? esc(x.extra) : "—"}</td></tr>`).join("")}</tbody></table></div>`;
  }

  function coverTable() {
    const cols = T.products.filter((p) => !state.kind || p.kind === state.kind);
    const range = (r) => (r[0] === r[1] ? `${r[0]}` : `${r[0]}~${r[1]}`);
    const idx = (p) => (p.idx ? ["m", "f"].filter((s) => p.idx[s]).map((s) => `${s === "m" ? "남" : "여"} ${range(p.idx[s])}`).join("<br>") : NO);
    /* 모두 같은 줄은 표 위에 한 번만 적고, 표에는 다른 줄만 남긴다 */
    const same = [];
    const line = (label, f, good, bad) => {
      const v = cols.map(f);
      if (cols.length > 1 && v[0] !== NO && v.every((x) => x === v[0])) { same.push([label, v[0]]); return ""; }
      return `<tr><th scope="row">${esc(label)}</th>${cols.map((p, i) => `<td>${good && good(p) ? `<mark class="hl">${v[i]}</mark>` : bad && bad(p) ? `<span class="pd-cmp__no">${v[i]}</span>` : v[i]}</td>`).join("")}</tr>`;
    };
    const plain = (k) => (p) => (p[k] ? esc(p[k]) : NO);
    const cell = (id) => (p) => {
      const c = p.cells[id];
      if (!c) return NO;
      return id === "calc" ? esc(c[1]) : `<b>${esc(c[0])}</b><small>${c[1] ? esc(c[1]) : "금액은 가입할 때 정함"}</small>`;
    };
    const group = (t) => `<tr class="ft-group"><th scope="rowgroup">${esc(t)}</th><td colspan="${cols.length}"></td></tr>`;
    let html = group("가입 조건") + line("가입할 수 있는 집", plain("who")) + line("보험기간", plain("term"))
      + line("내는 방법", plain("pay")) + line("만기 때 돌려받는 돈", plain("refund"));
    const low = Math.min(...cols.filter((p) => p.idx && p.idx.m).map((p) => p.idx.m[0]));
    if (cols.some((p) => p.idx)) html += line("보험가격지수 (평균 100)", idx, (p) => p.idx && p.idx.m && p.idx.m[0] === low);
    const GROUP = { "보장": "우리 집 피해", "배상": "남에게 물어줄 돈", "비용": "그 밖의 비용" };
    let g = "";
    T.rows.forEach((r) => {
      if (!cols.some((p) => p.cells[r.id])) return;
      if (r.g !== g) { g = r.g; html += group(GROUP[g] || g); }
      const basic = cols.filter((p) => p.cells[r.id] && p.cells[r.id][0] === "기본").length;
      // 특약으로 파는 회사가 더 많은데 기본으로 넣어 준 칸이 유리한 칸이다
      html += r.id === "calc" ? line(r.label, cell(r.id), (p) => p.cells.calc && !/80%/.test(p.cells.calc[1]), (p) => p.cells.calc && /80%/.test(p.cells.calc[1]))
        : line(r.label, cell(r.id), (p) => p.cells[r.id] && p.cells[r.id][0] === "기본" && basic * 2 < cols.length);
    });
    html += line("근거", (p) => (p.pdf ? `<a href="${esc(p.pdf)}" target="_blank" data-view="${esc(p.in + " " + p.n)}">요약서 보기</a>` : p.url ? window.LI.docLink(p.url, "", "요약서 보기", `${p.in} ${p.n}`) : "상품요약서"));
    return `${same.length ? `<div class="pd-cmp__same"><b>${cols.length}개 상품이 모두 같음</b><ul>${same.map(([l, v]) => `<li>${esc(l)}<span>${v}</span></li>`).join("")}</ul></div>` : ""}<div class="pd-cmp ft-cover" tabindex="0" role="region" aria-label="보장 항목과 한도 비교표"><table>
      <thead><tr><th scope="col">항목</th>${cols.map((p) => `<th scope="col">${insBrand(p.in, { cls: "ins-brand--lg" })}<span>${link(p)}</span></th>`).join("")}</tr></thead><tbody>${html}</tbody></table></div>`;
  }

  function paint() {
    $("#ftPrice").innerHTML = seg("house", [["", "전체"], ["아파트", "아파트"], ["단독주택", "단독주택"]], state.house, "집 종류") + priceTable();
    $("#ftCover").innerHTML = seg("kind", [["1년형", "1년형"], ["종합형", "종합형"], ["", "전체"]], state.kind, "상품 종류") + coverTable();
    ["house", "kind"].forEach((name) => $$(`[data-${name}]`).forEach((b) => b.addEventListener("click", () => {
      state[name] = b.dataset[name];
      paint();
      const now = $$(`[data-${name}]`).find((x) => x.dataset[name] === state[name]);
      if (now) now.focus({ preventScroll: true });
    })));
  }

  Promise.all([fetchJSON("data/site/cmptable/home_fire.json"), brandsReady]).then(([d]) => {
    T = d;
    const n = new Set(T.products.map((p) => p.in)).size;
    app.innerHTML = `
      <section class="container page-head"><div class="page-head__top"><div>
        <div class="breadcrumb"><a href="index.html">홈</a> › <a href="compare.html">비교</a> › <span>주택화재보험</span></div>
        <h1>주택화재보험 비교표</h1>
        <p class="ft-lead">보험사 ${n}곳의 상품 ${T.products.length}개를 상품요약서 기준으로 정리했습니다.</p>
      </div></div></section>
      <section class="container ft-sec" id="ftSim"></section>
      <section class="container ft-sec"><h2>보험료 예시</h2>
        <p class="ft-note">각 회사가 요약서에 실은 예시입니다. 집 크기와 가입금액이 서로 달라 보험료만으로 싸고 비싼 상품을 가릴 수 없습니다.</p>
        <div id="ftPrice"></div></section>
      <section class="container ft-sec"><h2>보장 항목과 한도</h2>
        <p class="ft-note"><b>기본</b>은 가입하면 들어 있는 보장, <b>특약</b>은 골라서 더하는 보장입니다. <mark class="hl">형광펜</mark>은 다른 회사보다 유리한 칸입니다. <span class="pd-cmp__no">확인 안 됨</span>은 요약서에서 찾지 못했다는 뜻이며, 보장이 없다는 뜻은 아닙니다. 화면보다 넓은 표는 옆으로 밀어 보세요.</p>
        <div id="ftCover"></div></section>
      ${T.no_text.length ? `<section class="container ft-sec"><h2>아직 비교하지 못한 상품</h2>
        <p class="ft-note">상품요약서 글자를 확보하지 못해 표에 넣지 않았습니다.</p>
        <ul class="ft-rest">${T.no_text.map((p) => `<li>${insBrand(p.in)} ${link(p)}</li>`).join("")}</ul></section>` : ""}`;
    paint();
    if (window.LISim) window.LISim.fire($("#ftSim"), T, "");
  }).catch(() => {
    app.innerHTML = '<div class="container">' + window.LI.errorHTML("비교표를 불러오지 못했습니다", { style: "margin-top:70px" }) + "</div>";
  });
})();
