/* 렛츠인슈 v3 상품 상세 — product.html 과 정적 셸 product/<k>.html 이 함께 쓴다.
   상품 키는 정적 셸의 window.INSU_PRODUCT_KEY 또는 주소의 ?id= / ?k= 에서 읽는다.
   상대 경로(data.js·assets/*·data/site/*)는 정적 셸의 <base href="../"> 로 사이트 루트를 가리킨다. */
(function () {
"use strict";
document.addEventListener("DOMContentLoaded", function () {
  var V3 = INSU.v3, esc = LI.esc, fmt = LI.fmt, $ = LI.$, $$ = LI.$$;
  $("#ey1").innerHTML = LI.icon("shield", 16) + "핵심 요약 · 장단점";
  $("#ey2").innerHTML = LI.icon("doc", 16) + "보장 담보표";
  $("#ey3").innerHTML = LI.icon("clock", 16) + "약관 타임라인";
  $("#ey4").innerHTML = LI.icon("scale", 16) + "관련 판례·분쟁";
  $("#ey5").innerHTML = LI.icon("compass", 16) + "대안 상품";
  $$(".ic-arrow").forEach(function (e) { e.innerHTML = LI.icon("arrow", 15); });

  var DETAIL_KEYS = ["1013a312465bef", "391c67acc5a238", "a1c0673cc2a4f0", "b7795afeadd503", "20ed9e04b95783"];
  var catById = {}; V3.catCards.forEach(function (c) { catById[c.id] = c; });
  var CAT_KO = { cancer: "암", brain_heart: "뇌·심장", critical_illness: "단독" };
  var prodById = {}; V3.products.forEach(function (p) { prodById[p.k] = p; });

  var reqId = String(window.INSU_PRODUCT_KEY || LI.qs("id") || LI.qs("k") || "").trim();

  /* 공유 메타 갱신 — 상품별 정적 셸(product/<k>.html)과 같은 og:title·og:url 을 JS 로도 맞춘다 */
  function setMeta(k, name, lead) {
    var title = name + " — 렛츠인슈";
    var u = "https://pyw31337.github.io/insu/product/" + encodeURIComponent(k) + ".html";
    document.title = title;
    var al = document.querySelector('link[rel="canonical"]'); if (al) al.href = u;
    var om = document.querySelector('meta[property="og:url"]'); if (om) om.content = u;
    var ot = document.querySelector('meta[property="og:title"]'); if (ot) ot.content = title;
    var tt = document.querySelector('meta[name="twitter:title"]'); if (tt) tt.content = title;
    if (lead) {
      var op = document.querySelector('meta[property="og:description"]'); if (op) op.content = lead;
      var td = document.querySelector('meta[name="twitter:description"]'); if (td) td.content = lead;
    }
  }

  /* 번들(V3)에 없는 상품은 data/site 실측 JSON 에서 상세를 만든다(빌드 규칙과 동일). */
  function ageText(age) {
    if (Array.isArray(age) && age.length === 2) return age[0] + "~" + age[1] + "세";
    if (typeof age === "number" && age) return age + "세";
    return "";
  }
  function cleanS(v) { return String(v == null ? "" : v).replace(/\s+/g, " ").replace(/==/g, "").trim(); }
  function normGoodBad(arr) {
    var out = [];
    (arr || []).forEach(function (x) {
      var t, d;
      if (Array.isArray(x) && x.length >= 2) { t = cleanS(x[0]); d = cleanS(x[1]); }
      else if (x && typeof x === "object") { t = cleanS(x.t || x.title || ""); d = cleanS(x.d || x.desc || ""); }
      else { t = cleanS(x); d = ""; }
      if (t) out.push({ t: t.slice(0, 40), d: d.slice(0, 140) });
    });
    return out.slice(0, 2);
  }
  var GROUP_ORDER = ["cancer", "brain_heart", "surgery", "hospital", "dental", "disability_death", "living", "care", "indemnity", "etc"];
  var GROUP_KO = { cancer: "암", brain_heart: "뇌·심장", surgery: "수술", hospital: "입원·통원", dental: "치아", disability_death: "장해·사망", living: "생활·배상", care: "간병·치매", indemnity: "실손", etc: "기타" };
  function covGroupsFrom(raw) {
    if (!raw || !raw.g) return [];
    var gs = raw.g.filter(function (g) { return g.f !== "summary"; });
    if (!gs.length) gs = raw.g.slice();
    gs.sort(function (a, b) { var ia = GROUP_ORDER.indexOf(a.f), ib = GROUP_ORDER.indexOf(b.f); return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib); });
    var groups = [];
    gs.forEach(function (g) {
      var rows = [];
      (g.rows || []).forEach(function (r) {
        if (!Array.isArray(r) || r.length < 3) return;
        var nm = cleanS(r[0]), ds = cleanS(r[1]), val = cleanS(r[2]);
        if (!nm || nm.length < 2 || nm.length > 44) return;
        if (!val || val === "—") return;
        if (val.length > 60) val = val.slice(0, 58) + "…";
        rows.push({ n: nm, d: ds.slice(0, 110), v: val });
      });
      if (rows.length && groups.length < 5) groups.push({ h: GROUP_KO[g.f] || cleanS(g.h), f: g.f, rows: rows.slice(0, 8) });
    });
    return groups;
  }
  function docArr(a) { return Array.isArray(a) ? a.slice(0, 2) : []; }
  function versionsFrom(raw) {
    return ((raw && raw.versions) || []).slice(0, 8).map(function (v) {
      var ds = v.docs || {};
      return { s: v.s || "", e: v.e || "", st: v.st || "", docs: { t: docArr(ds.t), m: docArr(ds.m), s: docArr(ds.s) } };
    });
  }
  function lightFromGrid(p) {
    return { k: p.k, in: p.in, n: p.n, c: p.c, sec: p.sec, st: p.st, sym: p.sym, tags: p.tags || [], ageTxt: p.ageTxt,
      prem: p.prem, premBasis: p.premBasis, good: p.good, bad: p.bad, chips: p.chips, lead: p.lead,
      feat: [], excl: [], caution: [], reduc: [], coverage: [], versions: [], cases: [], term: [], pay: [], renew: "" };
  }
  function buildDynamic(k, prod, sm, cd, cp) {
    sm = sm || {}; cp = cp || {};
    var sel = cp.self || {};
    var good = normGoodBad(sel.good || cp.good), bad = normGoodBad(sel.bad || cp.bad);
    var g = cp.guide || {};
    if (!good.length && g.good) good = g.good.slice(0, 2).map(function (t) { return { t: String(t).slice(0, 40), d: "" }; });
    if (!bad.length && g.bad) bad = g.bad.slice(0, 2).map(function (t) { return { t: String(t).slice(0, 40), d: "" }; });
    var prem = null, basis = "";
    var pr = ((sel.price || {}).prem || {});
    if (typeof pr.m === "number" && pr.m > 0) { prem = Math.round(pr.m); basis = cleanS(pr.basis || ""); }
    var chips = [], cov = covGroupsFrom(cd);
    cov.forEach(function (gg) { gg.rows.forEach(function (r) { if (chips.length < 3) { var t = (r.n + " " + r.v).slice(0, 24); if (chips.indexOf(t) < 0) chips.push(t); } }); });
    if (chips.length < 3) { var q = cp.quotes || {}; Object.keys(q).forEach(function (ck) { var v = cleanS(q[ck]); if (v && v.length <= 26 && chips.length < 3 && chips.indexOf(v) < 0) chips.push(v); }); }
    if (chips.length < 3) { (cp.rows || []).forEach(function (r) { if (Array.isArray(r) && r.length >= 2 && chips.length < 3) { var l = cleanS(r[1]); if (l && l.length <= 18 && chips.indexOf(l) < 0) chips.push(l); } }); }
    var sym = prod.sym || ("assets/symbols/" + prod.i + ".png");
    return {
      k: k, in: prod.in || "", n: prod.n || "", c: prod.c || "", sec: prod.sec || "", st: prod.status || prod.st || "",
      sym: sym, tags: prod.tags || [], ageTxt: ageText(prod.age), prem: prem, premBasis: basis, good: good, bad: bad, chips: chips.slice(0, 3),
      lead: cleanS(sm.lead || prod.excerpt || "").slice(0, 220),
      feat: (sm.feat || []).map(cleanS).filter(Boolean).slice(0, 3),
      excl: (sm.excl || []).map(cleanS).filter(Boolean).slice(0, 3),
      caution: (sm.caution || []).map(cleanS).filter(Boolean).slice(0, 3),
      reduc: (sm.reduc || []).map(cleanS).filter(Boolean).slice(0, 2),
      coverage: cov, versions: versionsFrom(prod),
      cases: [], term: sel.term || prod.term || [], pay: sel.pay || prod.pay || [], renew: sel.renew || prod.renew || "",
      guide: g,       elig: (sm.elig || []).map(cleanS).filter(Boolean).slice(0, 4),       benefits: (sm.benefits || []).map(cleanS).filter(Boolean).slice(0, 4),       limits: (sm.limits || []).map(cleanS).filter(Boolean).slice(0, 4),       src: sm.src || null, spec: sm.spec || {}, sumUpdated: sm.updated_at || "",       pack: cleanS(((sel.price || {}).pack) || ""), priceIdx: ((sel.price || {}).idx) || null,       group: prod.group || "", kind: prod.kind || "", ageKind: prod.age_kind || "",       variants: (prod.variants || []).slice(0, 8), covRows: prod.cov_rows || null,       caveat: (prod.caveat_paras || []).map(cleanS).filter(Boolean).slice(0, 3)
    };
  }
  function fetchJ(u) { return fetch(u, { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }); }
  function showNotFound() {
    var h = $("#pdpHero");
    if (h) h.innerHTML = '<div class="empty" style="margin-top:28px"><b>상품을 찾을 수 없습니다</b>주소가 올바른지 확인하거나 <a href="products.html" style="color:var(--acc-d);font-weight:700">상품·비교</a>에서 다시 찾아 주세요.</div>';
    ["#summarySection", "#coverageSection", "#versionSection", "#casesSection", "#altSection"].forEach(function (s2) { var el = $(s2); if (el) el.style.display = "none"; });
    var sw = $("#pdpSwitch"); if (sw) sw.style.display = "none";
  }

  function boot(id, d, isFull) {
    var cat = catById[d.c] || { short: d.c, name: d.c };
    var secTxt = d.sec ? " › " + (CAT_KO[d.sec] || d.sec) : "";
    setMeta(id, d.n, d.lead);

  /* breadcrumb */
  $("#crumbs").innerHTML = '<a href="index.html">홈</a><span class="sep">›</span><a href="products.html">상품·비교</a><span class="sep">›</span>' +
    '<a href="products.html?cat=' + d.c + (d.sec ? "&sub=" + d.sec : "") + '">' + esc(cat.short) + secTxt + '</a><span class="sep">›</span><b>' + esc(d.n) + '</b>';

  /* switcher */
  $("#pdpSwitch").innerHTML = DETAIL_KEYS.map(function (k) {
    var x = V3.details[k]; if (!x) return "";
    return '<button type="button" role="tab" aria-current="' + (k === id ? "true" : "false") + '" data-id="' + k + '"><img src="' + esc(x.sym) + '" alt=""><span>' + esc(x.in) + ' · ' + esc(LI.shortName(x.n)) + '</span></button>';
  }).join("");
  $("#pdpSwitch").addEventListener("click", function (e) {
    var b = e.target.closest("button[data-id]"); if (!b) return;
    window.location.href = "product.html?id=" + b.dataset.id;
  });

  /* hero */
  function inMyPolicies() { return LI.getState().policies.some(function (x) { return x.k === d.k; }); }
  function renderHero() {
    var wished = LI.isWish(d.k), cmpOn = LI.isCompared(d.k), inPol = inMyPolicies();
    $("#pdpHero").innerHTML = '<div class="pdp-hero"><div>' +
      '<div class="top"><span class="sym"><img src="' + esc(d.sym) + '" alt="' + esc(d.in) + ' 심볼"></span>' +
      '<div class="who"><b>' + esc(d.in) + '</b><span>' + esc(cat.name) + secTxt + '</span></div>' +
      '<span class="tagpill ' + (d.st === "판매중" ? "green" : "grey") + '" style="margin-left:auto">' + esc(d.st || "") + '</span></div>' +
      '<h1>' + esc(d.n) + '</h1>' +
      '<div class="kchips">' + (d.chips || []).map(function (c) { return '<span class="tagpill grey">' + esc(c) + '</span>'; }).join("") +
      (d.tags || []).map(function (t) { return '<span class="tagpill line">' + esc(t) + '</span>'; }).join("") + '</div>' +
      '<div class="facts">' +
      '<div><small>월 보험료 (공시)</small><b>' + (d.prem != null ? fmt(d.prem) + '원' : "조건별 상이") + '</b></div>' +
      '<div><small>가입연령</small><b>' + esc(d.ageTxt || "약관 확인") + '</b></div>' +
      '<div><small>갱신 구조</small><b>' + esc(d.renew || ((d.versions || []).length ? "원문 확인" : "-")) + '</b></div>' +
      '<div><small>약관 버전</small><b>' + ((d.versions || []).length ? d.versions.length + "개" : "요약서 기준") + '</b></div>' +       ((d.term && d.term.length) ? '<div><small>보험기간</small><b>' + esc(d.term.join(" · ")) + '</b></div>' : "") +       ((d.pay && d.pay.length) ? '<div><small>납입기간</small><b>' + esc(d.pay.join(" · ")) + '</b></div>' : "") +       (d.premBasis ? '<div><small>보험료 기준</small><b>' + esc(d.premBasis) + '</b></div>' : "") +       (d.pack ? '<div><small>비교공시 보장 구성</small><b>' + esc(d.pack) + '</b></div>' : "") +       ((d.priceIdx && (d.priceIdx.m != null || d.priceIdx.f != null)) ? '<div><small>보험가격지수 (업계 평균 100)</small><b>' + esc([d.priceIdx.m != null ? "남 " + d.priceIdx.m : "", d.priceIdx.f != null ? "여 " + d.priceIdx.f : ""].filter(Boolean).join(" · ")) + '</b></div>' : "") +       ((d.group || d.kind) ? '<div><small>상품 분류</small><b>' + esc([d.group, d.kind].filter(Boolean).join(" · ")) + '</b></div>' : "") +
      '</div></div>' +
      '<div class="pdp-actions">' +
      '<button class="btn ' + (wished ? "on" : "soft") + '" type="button" id="btnWish">' + LI.icon("star", 16) + (wished ? " 관심 등록됨" : " 관심 등록") + '</button>' +
      '<button class="btn ' + (cmpOn ? "on" : "") + '" type="button" id="btnCmp">' + LI.icon("plus", 16) + (cmpOn ? " 비교 담김" : " 비교 담기") + '</button>' +
      '<button class="btn pri" type="button" id="btnPolicy">' + LI.icon("shield", 16) + (inPol ? " 내 증권에 있음" : " 내 증권 등록") + '</button>' +
      '</div></div>';
    if (window.InsuPeopleLink) {
      var who = $("#pdpHero .pdp-hero .who");
      if (who) InsuPeopleLink.render(who, d.i || null, d.in, { block: true });
    }
    $("#btnWish").addEventListener("click", function () { var on = LI.toggleWish(d.k); LI.toast(on ? "관심 상품에 등록했어요" : "관심 상품에서 뺐어요"); renderHero(); renderAlt(); });
    $("#btnCmp").addEventListener("click", function () { var on = LI.toggleCompare(d.k); if (on || !LI.isCompared(d.k)) LI.toast(on ? "비교함에 담았어요 (" + LI.getState().compare.length + "/4)" : "비교함에서 뺐어요"); renderHero(); renderAlt(); });
    $("#btnPolicy").addEventListener("click", function () {
      if (inMyPolicies()) { window.location.href = "me.html#policies"; return; }
      LI.addPolicy({ id: "u" + Date.now(), k: d.k, name: d.n, insurer: d.in, sym: d.sym, cat: cat.short, catId: d.c,
        premium: d.prem || 0, cycle: "월", start: LI.todayStr(), renew: "", cover: (d.chips || []).join(" · "), status: "활용", added: true });
      LI.toast("내 증권에 등록했어요 — 마이 보험에서 확인하세요");
      renderHero();
    });
  }

  /* summary + pros/cons */
  function renderSummary() {
    var good = (d.good || []), bad = (d.bad || []);
    var caution = (d.caution || []).concat(d.excl || []).slice(0, 2);
    function listPanel(title, arr) { arr = (arr || []).filter(Boolean); return arr.length ? '<div class="panel" style="margin-top:14px"><div class="panel-h"><div><h3>' + esc(title) + '</h3></div></div><ul style="display:flex;flex-direction:column;gap:5px">' + arr.map(function (x) { return '<li style="font-size:13px;color:var(--ink2);line-height:1.55">' + esc(cleanS(x)) + '</li>'; }).join("") + '</ul></div>' : ""; } var guide = d.guide || {}; var extra = listPanel("가입 자격", d.elig) + listPanel("주요 혜택", d.benefits) + listPanel("한도·제한", d.limits) + listPanel("감액 조건", d.reduc) + listPanel("면책·제외", d.excl) + listPanel("유의 문구", d.caveat) + listPanel("수집된 상품명 변형", d.variants) + (guide.what ? listPanel("이 보종이란", [guide.what]) : "") + (guide.check ? listPanel("가입 전 확인", [guide.check]) : "") + ((d.src && d.src.url) ? '<p style="font-size:12px;color:var(--ink3);margin-top:12px">요약 출처: <a href="' + esc(d.src.url) + '" target="_blank" rel="noopener" style="color:var(--acc-d);font-weight:700">' + esc(d.src.doc || d.src.kind || "상품요약서 원문") + '</a>' + (d.src.sale ? " · 판매기간 " + esc(d.src.sale) : "") + (d.sumUpdated ? " · 수집 갱신 " + esc(d.sumUpdated) : "") + '</p>' : ""); $("#summaryBox").innerHTML = '<div class="proscons" style="margin-bottom:14px">' +
      '<div class="pc-box good"><h3>' + LI.icon("check", 18) + '유리한 점</h3><ul>' +
      (good.length ? good.map(function (g) { return '<li>' + (g.d ? '<b>' + esc(g.t) + '</b>' + esc(g.d) : esc(g.t)) + '</li>'; }).join("") : '<li>같은 보종 상품요약서 비교에서 두드러진 우위 항목을 찾지 못했습니다. 약관 원문을 확인하세요.</li>') +
      '</ul></div>' +
      '<div class="pc-box bad"><h3>' + LI.icon("bell", 18) + '주의할 점</h3><ul>' +
      (bad.length ? bad.map(function (g) { return '<li>' + (g.d ? '<b>' + esc(g.t) + '</b>' + esc(g.d) : esc(g.t)) + '</li>'; }).join("") : '<li>두드러진 주의 항목은 확인되지 않았지만 면책·감액·갱신 조건은 약관 원문에서 확인하세요.</li>') +
      (caution.length ? caution.map(function (c) { return '<li>' + esc(c.slice(0, 120)) + '</li>'; }).join("") : "") +
      '</ul></div></div>' +
      '<div class="panel"><div class="panel-h"><div><h3>한 줄 요약</h3><p>상품요약서 원문에서 가져온 특징입니다</p></div></div>' +
      '<p class="lead" style="margin:0 0 8px;font-size:14px">' + esc(d.lead || "이 상품의 요약 문구가 수집 원문에 없어 약관과 상품요약서로 직접 확인해야 합니다.") + '</p>' +
      ((d.feat && d.feat.length) ? '<ul style="display:flex;flex-direction:column;gap:5px;margin-top:8px">' + d.feat.map(function (f) { return '<li style="font-size:13px;color:var(--ink2);line-height:1.55;padding-left:12px;position:relative"><span style="position:absolute;left:0;top:8px;width:5px;height:5px;border-radius:50%;background:var(--acc)"></span>' + esc(f) + '</li>'; }).join("") + '</ul>' : "") + '</div>' + extra + '<div hidden>' +
      '</div>';
  }

  /* coverage */
  var covGroups = d.coverage || [], covCur = "전체";
  function renderCovTabs() {
    if (!covGroups.length) { $("#covTabs").innerHTML = ""; return; }
    $("#covTabs").innerHTML = ["전체"].concat(covGroups.map(function (g) { return g.h; })).map(function (h) {
      return '<button class="tab" type="button" role="tab" data-h="' + esc(h) + '" aria-selected="' + (h === covCur) + '">' + esc(h) + '</button>';
    }).join("");
  }
  function renderCov() {
    var groups = covCur === "전체" ? covGroups : covGroups.filter(function (g) { return g.h === covCur; });
    var total = groups.reduce(function (a, g) { return a + g.rows.length; }, 0);
    $("#covCount").textContent = total + "개 담보";
    if (!groups.length) {
      $("#covBox").innerHTML = '<div class="empty"><b>보장 담보표가 준비되지 않은 상품이에요</b>아래 ‘판매기간별 약관 타임라인’의 상품요약서 원문에서 담보를 확인하거나, 상단에서 대표 상세 상품 5개로 전환해 담보표를 볼 수 있어요.</div>';
      return;
    }
    var html = "";
    groups.forEach(function (g) {
      if (covCur === "전체") html += '<h4 style="font-size:13.5px;font-weight:800;margin:14px 0 6px;letter-spacing:-0.02em">' + esc(g.h) + ' <span style="font-weight:600;color:var(--ink3);font-size:11.5px">' + g.rows.length + '개</span></h4>';
      html += '<div class="ctable-wrap" style="overflow:visible"><table class="covtable"><thead><tr><th>담보명</th><th>지급사유</th><th>지급금액</th></tr></thead><tbody>' +
        g.rows.map(function (r) { return '<tr><td class="n">' + esc(r.n) + '</td><td class="d">' + esc(r.d || "—") + '</td><td class="v">' + esc(r.v) + '</td></tr>'; }).join("") + '</tbody></table></div>' +
        '<div class="covcards">' + g.rows.map(function (r) { return '<div class="covcard"><b>' + esc(r.n) + '</b><span class="v">' + esc(r.v) + '</span>' + (r.d ? '<p>' + esc(r.d) + '</p>' : "") + '</div>'; }).join("") + '</div>';
    });
    $("#covBox").innerHTML = html;
  }
  $("#covTabs").addEventListener("click", function (e) {
    var b = e.target.closest("button[data-h]"); if (!b) return;
    covCur = b.dataset.h; renderCovTabs(); renderCov();
  });

  /* version timeline */
  var versions = d.versions || [], verCur = 0;
  function docLinks(v) {
    var out = "";
    var kinds = [["t", "약관 원문"], ["m", "사업방법서"], ["s", "상품요약서"]];
    kinds.forEach(function (kd) {
      var arr = (v.docs && v.docs[kd[0]]) || [];
      if (arr.length) out += '<a class="doclink" href="' + esc(arr[0]) + '" target="_blank" rel="noopener">' + LI.icon("doc", 14) + kd[1] + ' <span style="font-size:10.5px;font-weight:600;color:var(--ink3)">원문 PDF</span> ' + LI.icon("ext", 12) + '</a>';
      else out += '<span class="doclink off">' + kd[1] + ' 없음</span>';
    });
    return out;
  }
  function renderVersions() {
    if (!versions.length) {
      $("#vtl").innerHTML = '<div class="empty"><b>판매기간별 버전이 따로 수집되지 않았어요</b>약관 아카이브에서 같은 보험사·상품의 버전을 검색해 보세요.</div>';
      $("#vtlDetail").innerHTML = '<p style="font-size:13px;color:var(--ink3);line-height:1.6">이 상품은 대표 5개 상세 상품과 달리 버전 타임라인이 제공되지 않습니다. <a style="color:var(--acc-d);font-weight:700" href="terms.html?q=' + encodeURIComponent(d.n) + '">약관 아카이브에서 찾기 →</a></p>';
      return;
    }
    $("#vtl").innerHTML = versions.map(function (v, i) {
      return '<button class="vtl-btn" type="button" data-v="' + i + '" aria-pressed="' + (i === verCur) + '">' +
        '<div class="row"><b>' + esc(LI.fmtDate(v.s)) + ' ~ ' + (v.e && v.e !== "9999-12-31" ? esc(LI.fmtDate(v.e)) : "현재") + '</b>' +
        '<span class="tagpill ' + (v.st === "판매중" ? "green" : "grey") + '">' + esc(v.st || "") + '</span></div>' +
        '<div class="per">' + ((v.docs && v.docs.t && v.docs.t.length) ? "약관 원문" : "") + ((v.docs && v.docs.m && v.docs.m.length) ? " · 사업방법서" : "") + ((v.docs && v.docs.s && v.docs.s.length) ? " · 상품요약서" : "") + '</div></button>';
    }).join("");
    var v = versions[verCur];
    $("#vtlDetail").innerHTML = '<div class="panel-h"><div><h3>' + esc(LI.fmtDate(v.s)) + ' 버전 약관</h3><p>판매기간 ' + esc(v.s) + ' ~ ' + (v.e && v.e !== "9999-12-31" ? esc(v.e) : "현재") + '</p></div><span class="tagpill ' + (v.st === "판매중" ? "green" : "grey") + '">' + esc(v.st || "") + '</span></div>' +
      '<p style="font-size:13px;color:var(--ink2);line-height:1.62">이 판매기간에 가입했다면 이 버전의 약관이 적용됩니다. 아래 링크는 보험사 공시 원문(PDF)으로 바로 이동합니다.</p>' +
      '<div class="doclinks" style="margin-top:12px">' + docLinks(v) + '</div>' +
      '<div style="margin-top:14px"><button class="btn sm soft" type="button" id="verSave">' + LI.icon("bookmark", 15) + ' 이 버전 내 보험으로 저장</button></div>';
    var sv = $("#verSave"); if (sv) sv.addEventListener("click", function () {
      LI.saveTerm({ k: d.k, name: d.n, insurer: d.in, sym: d.sym, date: v.s, end: v.e || "", ver: v.s, at: LI.todayStr() });
      LI.toast("내 보험 > 약관 보관함에 저장했어요");
    });
  }
  $("#vtl").addEventListener("click", function (e) {
    var b = e.target.closest(".vtl-btn"); if (!b) return;
    verCur = +b.dataset.v; renderVersions();
  });

  /* related cases */
  function renderCases() {
    var cs = d.cases || [];
    if (!cs.length) { $("#caseGrid").innerHTML = '<div class="empty" style="grid-column:1/-1"><b>연결된 대표 사례가 아직 없어요</b><a href="situations.html#cases" style="color:var(--acc-d);font-weight:700">판례·분쟁 403건 탐색기 →</a></div>'; return; }
    $("#caseGrid").innerHTML = cs.map(function (c) {
      return '<article class="feedcard"><div class="fh"><span class="tagpill ' + (c.kind === "판례" ? "" : "amber") + '">' + esc(c.kind) + '</span><span>' + esc(c.src) + ' · ' + esc(c.date) + '</span></div>' +
        '<h3>' + esc(c.title) + '</h3><p style="display:block;-webkit-line-clamp:unset">' + esc(c.body) + '</p>' +
        '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:auto"><span style="font-size:11.5px;font-weight:600;color:var(--ink3)">' + esc(c.no) + '</span>' +
        '<span style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">' + (c.law_url ? '<a class="btn sm" href="' + esc(c.law_url) + '" target="_blank" rel="noopener">렛츠로 판례 ' + LI.icon("arrow", 13) + '</a>' : '') + (c.url ? '<a class="btn sm" href="' + esc(c.url) + '" target="_blank" rel="noopener">원문 ' + LI.icon("ext", 13) + '</a>' : '<a class="btn sm ghost" href="situations.html#cases">사례 탐색</a>') + '</span></div></article>';
    }).join("");
  }

  /* insurer performance: already collected in data.js (V3.rankings + INSU.klia), only this insurer's rows */ function renderInsurer() { var ALIAS = { "NH손해보험": "농협손해보험", "농협손보": "농협손해보험", "한화손보": "한화손해보험", "신한라이프생명": "신한라이프", "iM라이프생명": "iM라이프", "교보라이프플래닛생명": "교보라이프플래닛", "KB라이프": "KB라이프생명" }; function normIns(n) { n = String(n || "").replace(/\s+/g, ""); return ALIAS[n] || n; } var me = normIns(d.in), cards = [], notes = [], R = V3.rankings || {}; [["life", "contracts"], ["life", "premium"], ["life", "protection"], ["nonlife", "total"], ["nonlife", "general"], ["nonlife", "long_term"]].forEach(function (pair) { var sec = R[pair[0]] || {}, tbl = sec[pair[1]] || {}, row = (tbl.rows || []).filter(function (r) { return normIns(r.insurer) === me; })[0]; if (!row) return; cards.push({ label: tbl.label || pair[1], value: row.rank + "위 · " + fmt(Math.round(row.value * 10) / 10) + (tbl.unit || sec.unit || "") + (row.share != null ? " · 점유율 " + row.share + "%" : ""), sub: [sec.period && sec.period.label, tbl.definition].filter(Boolean).join(" · ") }); if (sec.source && sec.source.name) notes.push(sec.source); }); var K = (window.INSU && INSU.klia) || {}, krow = null; ["topNoPay", "topFast", "topCancel", "topExtra"].forEach(function (k) { (K[k] || []).forEach(function (r) { if (normIns(r.insurer) === me) krow = r; }); }); if (krow) { var avg = K.avg || {}; [["보험금 부지급률", "no_pay_rate", "%"], ["청구 후 해지비율", "cancel_after_claim", "%"], ["신속지급 비율", "fast_pay_ratio", "%"], ["신속지급 평균기간", "fast_pay_days", "일"], ["추가 지급 비율", "extra_pay_ratio", "%"], ["추가 지급 평균기간", "extra_pay_days", "일"]].forEach(function (m) { if (krow[m[1]] != null) cards.push({ label: m[0] + (K.as_of ? " (" + K.as_of + ")" : ""), value: krow[m[1]] + m[2], sub: avg[m[1]] != null ? "전체 합계 " + avg[m[1]] + m[2] : "" }); }); if (K.metric) notes.push({ name: K.metric }); if (K.caveat) notes.push({ name: K.caveat }); } if (!cards.length) return; var secEl = $("#insurerSection"); if (!secEl) { secEl = document.createElement("section"); secEl.className = "sec wrap"; secEl.id = "insurerSection"; secEl.style.paddingTop = "44px"; var cov = $("#coverageSection"); cov.parentNode.insertBefore(secEl, cov); } var seen = {}, srcHtml = notes.filter(function (s) { var key = s.name || s.url; if (!key || seen[key]) return false; seen[key] = 1; return true; }).map(function (s) { return s.url ? '<a href="' + esc(s.url) + '" target="_blank" rel="noopener" style="color:var(--acc-d);font-weight:700">' + esc(s.name) + '</a>' : esc(s.name); }).join(" · "); secEl.innerHTML = '<div class="sec-h"><div><div class="ey">' + LI.icon("scale", 16) + '보험사 성적</div><h2>' + esc(d.in) + '의 수집된 성적</h2><p>이미 수집된 협회 통계에서 이 보험사 행만 연결했습니다. 수집되지 않은 값은 표시하지 않습니다.</p></div></div><div class="panel"><div class="facts" style="grid-template-columns:repeat(auto-fit,minmax(190px,1fr))">' + cards.map(function (c) { return '<div><small>' + esc(c.label) + '</small><b>' + esc(c.value) + '</b>' + (c.sub ? '<span style="display:block;font-size:11.5px;color:var(--ink3);line-height:1.5;margin-top:3px">' + esc(c.sub) + '</span>' : "") + '</div>'; }).join("") + '</div>' + (srcHtml ? '<p style="font-size:12px;color:var(--ink3);line-height:1.6;margin-top:12px">출처·정의: ' + srcHtml + '</p>' : "") + '<p style="font-size:12px;margin-top:8px"><a href="rankings.html" style="color:var(--acc-d);font-weight:700">보험사 성적 전체 보기 →</a></p></div>'; if (window.InsuPeopleLink) { var peopleHost = secEl.querySelector(".sec-h > div"); if (peopleHost) InsuPeopleLink.render(peopleHost, d.i || null, d.in, { block: true }); } } /* alternatives */
  function renderAlt() {
    var alt = V3.products.filter(function (p) { return p.c === d.c && p.k !== d.k; }).slice(0, 3);
    if (alt.length < 3) {
      alt = alt.concat(V3.products.filter(function (p) { return p.c !== d.c && p.k !== d.k && !alt.some(function (a) { return a.k === p.k; }); }).slice(0, 3 - alt.length));
    }
    $("#altGrid").innerHTML = alt.map(function (p) {
      var cmpOn = LI.isCompared(p.k);
      return '<article class="pcard"><div class="ph"><span class="sym"><img src="' + esc(p.sym) + '" alt="" loading="lazy"></span>' +
        '<span class="meta"><span class="in">' + esc(p.in) + '</span><span class="cat">' + esc((catById[p.c] || {}).short || p.c) + '</span></span></div>' +
        '<a href="product.html?id=' + p.k + '"><h3>' + esc(p.n) + '</h3></a>' +
        (p.prem != null ? '<div class="price"><b>' + fmt(p.prem) + '원</b><span>월 · 협회 공시</span></div>' : '<div class="price none"><b>보험료는 가입 조건별로 달라집니다</b></div>') +
        '<ul class="pc-notes">' + (p.good[0] ? '<li class="g"><i>✓</i><span>' + esc(p.good[0].t) + '</span></li>' : "") + (p.bad[0] ? '<li class="b"><i>!</i><span>' + esc(p.bad[0].t) + '</span></li>' : "") + '</ul>' +
        '<div class="pc-foot"><a class="btn sm" href="product.html?id=' + p.k + '">상세 보기</a>' +
        '<button class="btn sm ' + (cmpOn ? "on" : "soft") + '" type="button" data-alt-cmp="' + p.k + '">' + (cmpOn ? LI.icon("check", 14) + " 비교 담김" : LI.icon("plus", 14) + " 비교 담기") + '</button></div></article>';
    }).join("");
  }
  $("#altGrid").addEventListener("click", function (e) {
    var b = e.target.closest("[data-alt-cmp]"); if (!b) return;
    var on = LI.toggleCompare(b.dataset.altCmp);
    if (on) LI.toast("비교함에 담았어요 (" + LI.getState().compare.length + "/4)");
    renderAlt(); renderHero();
  });

  $("#goTerms").addEventListener("click", function (e) {
    e.preventDefault();
    var ins = encodeURIComponent(d.in), k = (V3.termsArchive.products.some(function (x) { return x.k === d.k; })) ? d.k : "";
    window.location.href = "terms.html?insurer=" + ins + (k ? "&product=" + k : "&q=" + encodeURIComponent(d.n));
  });

    renderHero(); renderSummary(); renderInsurer(); renderCovTabs(); renderCov(); renderVersions(); renderCases(); renderAlt();
  }

  if (!reqId) { boot(DETAIL_KEYS[0], V3.details[DETAIL_KEYS[0]], true); return; }
  if (V3.details[reqId]) { boot(reqId, V3.details[reqId], true); return; }
  if (prodById[reqId]) { boot(reqId, lightFromGrid(prodById[reqId]), false); return; }
  /* 번들에 없는 상품 — 라이브 실측 JSON(data/site)을 직접 읽어 상세를 그린다 */
  $("#pdpHero").innerHTML = '<div class="empty" style="margin-top:28px"><b>상품 정보를 불러오는 중…</b></div>';
  var AI = V3.assetIndex || {};
  function hasAsset(kind, k) { return ("," + (AI[kind] || "") + ",").indexOf("," + k + ",") >= 0; }
  fetchJ("data/site/product/" + encodeURIComponent(reqId) + ".json").then(function (prod) {
    if (!prod) { showNotFound(); return null; }
    /* 있는 JSON 만 요청한다(없는 파일을 fetch 하면 브라우저 콘솔에 404 가 남는다) */
    var jobs = [
      hasAsset("summary", reqId) ? fetchJ("data/site/summary/" + encodeURIComponent(reqId) + ".json") : Promise.resolve(null),
      hasAsset("covdetail", reqId) ? fetchJ("data/site/covdetail/" + encodeURIComponent(reqId) + ".json") : Promise.resolve(null),
      hasAsset("compare", reqId) ? fetchJ("data/site/compare/" + encodeURIComponent(reqId) + ".json") : Promise.resolve(null)
    ];
    return Promise.all(jobs).then(function (res) { boot(reqId, buildDynamic(reqId, prod, res[0], res[1], res[2]), true); });
  });
});
})();
