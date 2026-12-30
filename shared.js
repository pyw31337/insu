/* 렛츠인슈 v3 풀사이트 — 공용 크롬(헤더·드로어·바텀내비·검색·푸터) + localStorage 상태 + 헬퍼 */
(function () {
  "use strict";
  var D = window.INSU || {};
  var V3 = D.v3 || {};
  var LSKEY = "letsinsu_v3_state_v1";
  var MAX_CMP = 4;

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function fmt(n) {
    if (n == null || isNaN(n)) return "-";
    return Number(n).toLocaleString("ko-KR");
  }
  function won(n) { return fmt(n) + "원"; }
  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function qs(name) {
    var m = new RegExp("[?&]" + name + "=([^&#]*)").exec(window.location.search);
    return m ? decodeURIComponent(m[1].replace(/\+/g, " ")) : null;
  }
  function todayStr() {
    var d = new Date();
    return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  }
  function daysBetween(a, b) {
    var t1 = Date.parse(a + "T00:00:00"), t2 = Date.parse(b + "T00:00:00");
    return Math.round((t2 - t1) / 86400000);
  }
  function parseDate(s) {
    if (!s) return null;
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s);
    return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null;
  }
  /* 날짜 표기 — LDS §27 · docs/DATE_FORMAT.md
   *   2026-12-28 → 2026.12.28 (월)   (긴 날짜, 요일은 실제 날짜에서 계산)
   *   값은 데이터(YYYY-MM-DD) 그대로 두고 화면 문구만 이 함수로 만든다. */
  var DOW_KO = ["일", "월", "화", "수", "목", "금", "토"];
  function fmtDate(s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(s || ""));
    if (!m) return s || "";
    var dow = DOW_KO[new Date(Date.UTC(+m[1], +m[2] - 1, +m[3])).getUTCDay()];
    return m[1] + "." + m[2] + "." + m[3] + " (" + dow + ")";
  }
  /* 홈 히어로 「오늘의 보험 이슈」 날짜 — 같은 표준(요일 포함) */
  function dotDate(s) { return fmtDate(s); }

  /* ---------------- icons ---------------- */
  var IC = {
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
    close: '<path d="M6 6l12 12M18 6 6 18"/>',
    home: '<path d="M4 11 12 4l8 7v8a1 1 0 0 1-1 1h-4v-6h-6v6H5a1 1 0 0 1-1-1z"/>',
    compass: '<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>',
    shield: '<path d="M12 3 4.5 6v5.5c0 4.6 3.2 7.7 7.5 9.5 4.3-1.8 7.5-4.9 7.5-9.5V6z"/><path d="m8.8 12.2 2.2 2.2 4.2-4.4"/>',
    doc: '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h6"/>',
    chart: '<path d="M4 20h16M7 16v-5M12 16V7M17 16v-8"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4.5 20c1.2-3.6 4-5 7.5-5s6.3 1.4 7.5 5"/>',
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    chev: '<path d="m6 9 6 6 6-6"/>',
    check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    ext: '<path d="M14 4h6v6M20 4 10 14M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    pause: '<rect x="6" y="5" width="4" height="14" rx="1" fill="currentColor" stroke="none"/><rect x="14" y="5" width="4" height="14" rx="1" fill="currentColor" stroke="none"/>',
    play: '<path d="M7 5v14l12-7z" fill="currentColor" stroke="none"/>',
    scale: '<path d="M12 4v16M5 20h14M6 7h12M6 7l-3 6a3 3 0 0 0 6 0zM18 7l-3 6a3 3 0 0 0 6 0z"/>',
    bell: '<path d="M6 16V11a6 6 0 1 1 12 0v5l1.5 2h-15z"/><path d="M10 20a2 2 0 0 0 4 0"/>',
    bookmark: '<path d="M6 4h12v16l-6-4-6 4z"/>',
    star: '<path d="m12 4 2.4 4.9 5.4.8-3.9 3.8.9 5.4-4.8-2.5-4.8 2.5.9-5.4L4.2 9.7l5.4-.8z"/>',
    scaleplus: '<path d="M12 5v14M5 12h14"/>',
    trash: '<path d="M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13"/>',
    download: '<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>',
    reset: '<path d="M4 12a8 8 0 1 0 2.4-5.7M4 4v4h4"/>',
    building: '<path d="M4 20V6l8-3 8 3v14M9 20v-5h6v5M8 9h2M14 9h2M8 12h2M14 12h2"/>',
    wallet: '<path d="M4 7h14a2 2 0 0 1 2 2v9H4z"/><path d="M4 7V5h12v2M16 13h2"/>',
    clock: '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l3 2"/>',
    file: '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5"/>',
    lock: '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>'
  };
  function icon(name, size) {
    var sw = (name === "check" || name === "close" || name === "arrow" || name === "chev") ? 2.2 : 1.8;
    return '<svg width="' + (size || 20) + '" height="' + (size || 20) + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="' + sw + '" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (IC[name] || "") + "</svg>";
  }
  function sprite() {
    var html = '<svg width="0" height="0" style="position:absolute" aria-hidden="true">';
    Object.keys(IC).forEach(function (k) {
      html += '<symbol id="i-' + k + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' + IC[k] + "</symbol>";
    });
    return html + "</svg>";
  }

  /* ---------------- state ---------------- */
  /* 기본값은 비어 있다 — 예시(홍길동) 데이터는 사용자가 ‘예시 데이터 불러오기’를 눌렀을 때만 쓴다. */
  var DEMO_CLAIMS = [
    { rule: "liability_water_leak_preservation", status: 2 },
    { rule: "indemnity_chiro_10th_audit", status: 0 },
    { rule: "indemnity_cataract_multifocal", status: 3 }
  ];
  var DEFAULT_STATE = {
    v: 1,
    profile: { name: "", demo: false },
    demo: false,
    compare: [],
    wishlist: [],
    checklists: {},
    claims: [],
    policies: [],
    savedTerms: []
  };
  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  function loadState() {
    var st;
    try { st = JSON.parse(localStorage.getItem(LSKEY) || "null"); } catch (e) { st = null; }
    if (!st || st.v !== 1) st = clone(DEFAULT_STATE);
    // 이전 시안의 ‘홍길동’ 데모 기본값이 남아 있으면 비운다
    if (st.profile && (st.profile.demo === true || st.profile.name === "홍길동")) { st.profile = { name: "", demo: false }; st.demo = false; }
    // fill missing keys from defaults
    Object.keys(DEFAULT_STATE).forEach(function (k) { if (st[k] === undefined) st[k] = clone(DEFAULT_STATE[k]); });
    delete st.alerts; // 발송 경로 없는 옛 알림 토글 값 정리
    return st;
  }
  var state = loadState();
  var listeners = [];
  function saveState() {
    try { localStorage.setItem(LSKEY, JSON.stringify(state)); } catch (e) {}
    listeners.forEach(function (fn) { try { fn(state); } catch (e) {} });
  }
  function resetState() {
    var d = clone(DEFAULT_STATE);
    Object.keys(state).forEach(function (k) { delete state[k]; });
    Object.keys(d).forEach(function (k) { state[k] = d[k]; });
    saveState();
  }
  function onState(fn) { listeners.push(fn); }

  /* ---------------- 렛츠 통합 로그인(lets-account) ---------------- */
  function authUser() {
    var A = window.LetsAuth;
    return (A && A.token && A.user) ? A.user : null;
  }
  function displayName() {
    var u = authUser();
    return (u && (u.name || u.email)) || (state.profile && state.profile.name) || "";
  }
  function avatarChar() {
    var n = String(displayName() || "").trim();
    return n ? n.slice(0, 1).toUpperCase() : "";
  }
  function loadDemo() {
    state.demo = true;
    if (!state.claims || !state.claims.length) state.claims = clone(DEMO_CLAIMS);
    saveState();
  }

  var productsByK = {};
  (V3.products || []).forEach(function (p) { productsByK[p.k] = p; });
  function getProduct(k) { return productsByK[k] || (V3.details || {})[k] || null; }
  function shortName(n) { return n.length > 22 ? n.slice(0, 21) + "…" : n; }

  /* ---------------- 사진 <img> — 홈 사진 표시용 WebP 파생본 ----------------
   * scripts/insu/build_photo_webp.py 가 assets/photos/<stem>.jpg 원본은 그대로 두고
   * 폭별 WebP 파생본(<stem>-400/-800/-1200.webp)을 만든다. PHOTO_W[stem] = 가장 큰 파생본 폭
   * (원본 폭이 1200px 미만인 사진은 1200 파생본이 없어 800).
   * <img srcset="…webp 400w, …800w…" sizes> 로 화면 폭에 맞는 파생본을 고르고,
   * WebP 를 못 쓰는 브라우저·로드 실패 시에는 data-fallback 원본 JPG 로 되돌아간다. */
  var PHOTO_W = {
    "child-doctor": 1200, "crash-car": 800, "dental": 1200, "dental-implant": 1200, "eye-exam": 1200,
    "eye-machine": 1200, "family-park": 1200, "fire-smoke": 800, "hero-contract": 1200, "hero-court": 1200,
    "hero-crash": 800, "hero-hospital": 1200, "hero-rainroad": 1200, "hero-surgery": 800, "hospital-ward": 1200,
    "leak-pipe": 1200, "mri": 1200, "pet-dog": 800, "pet-vet": 1200, "physio": 1200, "travel-plane": 800
  };
  var EX_PHOTO_SIZES = "(max-width: 860px) 100vw, 300px";
  function photoImg(stem, alt, opts) {
    opts = opts || {};
    var dir = "assets/photos/", maxW = PHOTO_W[stem];
    var attrs = ' alt="' + esc(alt) + '"' + (opts.priority ? ' fetchpriority="high"' : ' loading="lazy"') + ' decoding="async"';
    if (!maxW) return '<img src="' + dir + esc(stem) + '.jpg"' + attrs + '>';
    var srcset = dir + esc(stem) + "-400.webp 400w, " + dir + esc(stem) + "-800.webp 800w" +
      (maxW >= 1200 ? ", " + dir + esc(stem) + "-1200.webp 1200w" : "");
    return '<img src="' + dir + esc(stem) + '-800.webp" srcset="' + srcset + '" sizes="' + esc(opts.sizes || "100vw") +
      '" data-fallback="' + dir + esc(stem) + '.jpg"' + attrs + '>';
  }
  /* WebP 파생본 로드 실패(미지원 브라우저 포함) → 원본 JPG 한 번만 폴백. error 는 버블하지 않아 캡처 단계로 듣는다. */
  document.addEventListener("error", function (e) {
    var img = e.target;
    if (!img || img.tagName !== "IMG" || !img.getAttribute("data-fallback") || img.getAttribute("data-fell-back")) return;
    img.setAttribute("data-fell-back", "1");
    img.removeAttribute("srcset");
    img.removeAttribute("sizes");
    img.src = img.getAttribute("data-fallback");
  }, true);

  var LI = {
    esc: esc, fmt: fmt, won: won, $: $, $$: $$, qs: qs, icon: icon, fmtDate: fmtDate, dotDate: dotDate, parseDate: parseDate, photoImg: photoImg,
    todayStr: todayStr, daysBetween: daysBetween, state: state, save: saveState, onState: onState, reset: resetState,
    getProduct: getProduct, shortName: shortName, MAX_CMP: MAX_CMP,
    getState: function () { return state; },
    user: authUser, displayName: displayName, avatarChar: avatarChar,
    isDemo: function () { return !!state.demo; }, loadDemo: loadDemo,
    isCompared: function (k) { return state.compare.indexOf(k) >= 0; },
    toggleCompare: function (k) {
      var i = state.compare.indexOf(k);
      if (i >= 0) { state.compare.splice(i, 1); saveState(); return false; }
      if (state.compare.length >= MAX_CMP) { toast("비교는 최대 " + MAX_CMP + "개까지 담을 수 있어요"); return false; }
      state.compare.push(k); saveState(); return true;
    },
    isWish: function (k) { return state.wishlist.indexOf(k) >= 0; },
    toggleWish: function (k) {
      var i = state.wishlist.indexOf(k);
      if (i >= 0) { state.wishlist.splice(i, 1); saveState(); return false; }
      state.wishlist.push(k); saveState(); return true;
    },
    checkKey: function (rule, idx) { return rule + "#" + idx; },
    isChecked: function (rule, idx) { var a = state.checklists[rule] || []; return a.indexOf(idx) >= 0; },
    setChecked: function (rule, idx, on) {
      var a = state.checklists[rule] || (state.checklists[rule] = []);
      var i = a.indexOf(idx);
      if (on && i < 0) a.push(idx);
      if (!on && i >= 0) a.splice(i, 1);
      saveState();
    },
    checkedCount: function (rule, total) { var a = state.checklists[rule] || []; return a.filter(function (i) { return i < total; }).length; },
    ensureClaim: function (rule) {
      var c = state.claims.filter(function (x) { return x.rule === rule; })[0];
      if (!c) { c = { rule: rule, status: 0 }; state.claims.unshift(c); saveState(); }
      return c;
    },
    setClaimStatus: function (rule, status) {
      var c = state.claims.filter(function (x) { return x.rule === rule; })[0];
      if (!c) { c = { rule: rule, status: 0 }; state.claims.unshift(c); }
      c.status = status; saveState();
    },
    addPolicy: function (p) {
      var st = state;
      st.policies = st.policies || [];
      st.policies.unshift(p);
      saveState();
    },
    removePolicy: function (id) {
      state.policies = (state.policies || []).filter(function (x) { return x.id !== id; });
      saveState();
    },
    saveTerm: function (t) {
      state.savedTerms = state.savedTerms || [];
      if (!state.savedTerms.some(function (x) { return x.k === t.k && x.date === t.date; })) state.savedTerms.unshift(t);
      saveState();
    }
  };
  window.LI = LI;

  /* ---------------- toast ---------------- */
  var toastEl;
  function toast(msg) {
    if (!toastEl) {
      toastEl = document.createElement("div");
      toastEl.className = "toast";
      toastEl.setAttribute("role", "status");
      document.body.appendChild(toastEl);
    }
    toastEl.textContent = msg;
    toastEl.classList.add("show");
    clearTimeout(toastEl._t);
    toastEl._t = setTimeout(function () { toastEl.classList.remove("show"); }, 2200);
  }
  LI.toast = toast;

  /* ---------------- chrome ---------------- */
  var NAV = [
    { id: "situations", label: "상황·청구", href: "situations.html", ic: "compass" },
    { id: "products", label: "상품·비교", href: "products.html", ic: "shield" },
    { id: "terms", label: "약관 아카이브", href: "terms.html", ic: "doc" },
    { id: "market", label: "시장·소식", href: "market.html", ic: "chart" }
  ];
  var BNAV = [
    { id: "index", label: "홈", href: "index.html", ic: "home" },
    { id: "situations", label: "상황·청구", href: "situations.html", ic: "compass" },
    { id: "products", label: "상품·비교", href: "products.html", ic: "shield" },
    { id: "terms", label: "약관", href: "terms.html", ic: "doc" },
    { id: "market", label: "시장·소식", href: "market.html", ic: "chart" },
    { id: "me", label: "마이 보험", href: "me.html", ic: "user" }
  ];
  var PAGE = (document.body && document.body.getAttribute("data-page")) || "index";
  var ACTIVE = PAGE === "product" ? "products" : PAGE;

  function refreshAuthChrome() {
    var av = document.querySelector(".my-pill .av");
    if (av) { var c = avatarChar(); av.innerHTML = c ? esc(c) : icon("user", 14); }
    try { document.dispatchEvent(new CustomEvent("insu:auth", { detail: authUser() })); } catch (e) {}
  }
  function bindAuthChrome() {
    var A = window.LetsAuth;
    if (!A) return false;
    if (!A.__insuBound) {
      A.__insuBound = true;
      if (A.on) { A.on("auth", refreshAuthChrome); A.on("ready", refreshAuthChrome); }
    }
    refreshAuthChrome();
    return true;
  }

  function headerHTML() {
    var nm = avatarChar();
    var nav = NAV.map(function (n) {
      return '<a href="' + n.href + '"' + (ACTIVE === n.id ? ' class="on" aria-current="page"' : "") + ">" + n.label + "</a>";
    }).join("");
    return '<header class="hd"><div class="wrap hd-in">' +
      '<a class="brand" href="index.html" aria-label="렛츠인슈 홈"><img src="assets/icon.svg" alt="렛츠인슈 아이콘"><b>렛츠인슈</b></a>' +
      '<nav class="nav" aria-label="주요 메뉴">' + nav + "</nav>" +
      '<div class="hd-tools">' +
      '<button class="icb" id="btnSearch" type="button" aria-label="검색" data-action="search">' + icon("search", 20) + "</button>" +
      '<a class="my-pill' + (ACTIVE === "me" ? " on" : "") + '" href="me.html"' + (ACTIVE === "me" ? ' aria-current="page"' : "") + '><span class="av">' + (nm ? esc(nm) : icon("user", 14)) + '</span><span class="lbl">마이 보험</span></a>' +
      '<button class="icb hb" id="btnDrawer" type="button" aria-label="메뉴 열기">' + icon("menu", 22) + "</button>" +
      "</div></div></header>";
  }
  function drawerHTML() {
    var links = '<a href="index.html"' + (ACTIVE === "index" ? ' class="on"' : "") + ">홈<small>오늘의 보험 이슈</small></a>" +
      NAV.map(function (n) { return '<a href="' + n.href + '"' + (ACTIVE === n.id ? ' class="on"' : "") + ">" + n.label + (n.id === "terms" ? '<small data-live="drawerVersions">' : "<small>") + (n.id === "situations" ? "약관·판례·서류" : n.id === "products" ? ((V3.products || []).length + "개 상품 비교") : n.id === "terms" ? (fmt((V3.kpis || {}).versions) + "개 버전") : "랭킹·브리핑") + "</small></a>"; }).join("") +
      '<a href="me.html"' + (ACTIVE === "me" ? ' class="on"' : "") + ">마이 보험<small>내 증권·청구</small></a>";
    return '<div class="drawer-ov" id="drawerOv"></div><aside class="drawer" id="drawer" aria-label="모바일 메뉴">' +
      '<div class="drawer-h"><a class="brand" href="index.html"><img src="assets/icon.svg" alt=""><b>렛츠인슈</b></a><button class="icb" id="btnDrawerClose" type="button" aria-label="메뉴 닫기">' + icon("close", 20) + "</button></div>" +
      "<nav>" + links + "</nav>" +
      '<div class="dr-cta"><b>약관 원문 <span data-live="documents">' + fmt((V3.kpis || {}).documents) + '건</span> · 보험사 <span data-live="insurers">' + ((V3.kpis || {}).providers || 33) + '곳</span></b>가입하던 그날의 약관을 날짜로 찾고, 내 상황의 판례·준비 서류를 확인하세요.</div></aside>';
  }
  function bnavHTML() {
    return '<nav class="bnav" aria-label="모바일 하단 메뉴"><div class="bnav-in">' +
      BNAV.map(function (n) { return '<a href="' + n.href + '"' + (ACTIVE === n.id ? ' class="on" aria-current="page"' : "") + ">" + icon(n.ic, 20) + "<span>" + n.label + "</span></a>"; }).join("") +
      "</div></nav>";
  }
  function transHTML() {
    var k = V3.kpis || {};
    var up = k.updatedAt || (window.INSU && window.INSU.generated_at) || "";
    return "약관 원문 <b data-live=\"documents\">" + fmt(k.documents) + "</b>건 · 텍스트 <b data-live=\"chars\">" + (k.totalChars ? (k.totalChars / 100000000).toFixed(1) + "억" : "-") + "</b> 자 · 보험사 <b>" + (k.providers || 33) + "</b>곳 · 약관 버전 <b data-live=\"versions\">" + fmt(k.versions) + "</b>개 · 판례·분쟁 <b>" + fmt(k.disputes) + "</b>건 · 갱신 <span data-live=\"updatedAt\">" + esc(up) + "</span>";
  }
  function footerHTML() {
    var k = V3.kpis || {};
    var trans = transHTML();
    var scenes = (V3.lifeScenes || []).slice(0, 6).map(function (s) { return '<li><a href="situations.html?scene=' + s.id + '">' + esc(s.name) + "</a></li>"; }).join("");
    var cats = (V3.catCards || []).slice(0, 7).map(function (c) { return '<li><a href="products.html?cat=' + c.id + '">' + esc(c.short) + "</a></li>"; }).join("");
    return '<footer class="ft"><div class="wrap">' +
      '<div class="ft-top"><a class="brand" href="index.html"><img src="assets/icon.svg" alt="" width="24" height="24"><b>렛츠인슈</b></a>' +
      '<div class="trans" id="ftTrans">' + trans + "</div></div>" +
      '<div class="cols">' +
      '<div><h4>서비스</h4><ul><li><a href="situations.html">상황·청구</a></li><li><a href="products.html">상품·비교</a></li><li><a href="terms.html">약관 아카이브</a></li><li><a href="market.html">시장·소식</a></li><li><a href="me.html">마이 보험</a></li></ul></div>' +
      '<div><h4>상황별 탐색</h4><ul>' + scenes + "</ul></div>" +
      '<div><h4>보종별 탐색</h4><ul>' + cats + "</ul></div>" +
      '<div><h4>데이터 출처</h4><p>약관 원문 ' + fmt(k.documents) + '건·문서 링크 ' + fmt(k.links) + '개(렛츠인슈 수집), 금융감독원 공지·의안·판례 연계(' + fmt(k.fss) + '건), 생명보험협회 보험금 지급 비교공시(2025년 하반기), 생명보험협회·손해보험협회 판매실적(2026년 9월), 보험다모아 협회 비교공시(2026-12-09 기준), 청구 판정 매트릭스 16개 시나리오.</p></div>' +
      "</div>" +
      '<div class="legal"><span>지급 여부를 단정하지 않습니다 · 확률·승소율 수치는 표시하지 않습니다</span><span>사진: Wikimedia Commons · Openverse(CC) — 라이선스는 photos-credits.json</span><span>렛츠인슈 · 약관 원문과 공시 자료로 만든 보험 탐색</span></div>' +
      "</div></footer>";
  }
  function searchModalHTML() {
    return '<div class="smodal-ov" id="smodalOv"><div class="smodal" role="dialog" aria-modal="true" aria-label="렛츠인슈 검색">' +
      '<div class="sf">' + icon("search", 20) + '<input id="sQ" type="search" autocomplete="off" placeholder="상황·상품·약관 원문 검색 — 백내장, 실손 5세대, 두배받는 암보험">' +
      '<button class="icb" id="sClose" type="button" aria-label="닫기">' + icon("close", 18) + "</button></div>" +
      '<div class="sres" id="sRes"></div></div></div>';
  }

  /* 실시간 데이터 신선도 — 저장소의 data/insu_collection_stats.json 과 data/site/meta.json(매일 갱신)을
     함께 읽어, 번들(data.js)을 다시 빌드하지 않아도 핵심 수치와 갱신일을 최신 실측치로 맞춘다.
     두 파일은 같은 날 함께 갱신되지만 시각이 다르면 더 최근에 갱신된 쪽의 값을 쓴다. */
  var LIVE_STATS_URLS = ["data/insu_collection_stats.json", "data/site/meta.json"];
  var LIVE_TEXT = {
    documents: function (k) { return fmt(k.documents); },
    versions: function (k) { return fmt(k.versions); },
    links: function (k) { return fmt(k.links); },
    products: function (k) { return fmt(k.products); },
    insurers: function (k) { return String(k.providers || ""); },
    chars: function (k) { return k.totalChars ? (k.totalChars / 100000000).toFixed(1) + "억" : "-"; },
    updatedAt: function (k) { return esc(k.updatedAt || ""); },
    dateDot: function (k) { return dotDate(k.updatedAt || ""); },
    drawerVersions: function (k) { return fmt(k.versions) + "개 버전"; }
  };
  function applyLiveStats(st, meta) {
    if (!st && !meta) return;
    var d = (st && st.documents) || {}, p = (st && st.products) || {};
    var mc = (meta && meta.counts) || {}, k = V3.kpis || (V3.kpis = {});
    var stUp = Date.parse((st && st.updated_at) || "") || 0;
    var metaUp = Date.parse((meta && meta.updated_at) || "") || 0;
    var newerMeta = metaUp > stUp;
    if (st) {
      if (d.documents != null) k.documents = d.documents;
      if (d.total_text_chars != null) k.totalChars = d.total_text_chars;
      if (p.products != null) k.products = p.products;
      if (p.versions != null) k.versions = p.versions;
      if (p.documents != null) k.links = p.documents;
      if (st.providers_total != null) k.providers = st.providers_total;
    }
    if (meta) {
      if (newerMeta && mc.documents != null) k.documents = mc.documents;
      if (newerMeta && mc.providers != null) k.providers = mc.providers;
      if (mc.insurers != null) k.insurers = mc.insurers;
    }
    var latest = newerMeta ? (meta && meta.updated_at) : ((st && st.updated_at) || (meta && meta.updated_at));
    if (latest) {
      var dt = new Date(latest);
      if (!isNaN(dt.getTime())) k.updatedAt = new Date(dt.getTime() + 9 * 3600000).toISOString().slice(0, 10);
    }
    if (window.INSU && window.INSU.stats) {
      window.INSU.stats.documents = k.documents; window.INSU.stats.totalChars = k.totalChars;
      window.INSU.stats.products = k.products; window.INSU.stats.versions = k.versions; window.INSU.stats.links = k.links;
      if (st && st.updated_at) window.INSU.stats.updated_at = st.updated_at;
    }
    $$("[data-live]").forEach(function (el) {
      var key = el.getAttribute("data-live");
      if (key === "footer") el.innerHTML = transHTML();
      else if (LIVE_TEXT[key]) el.textContent = LIVE_TEXT[key](k);
    });
    var ft = $("#ftTrans"); if (ft) ft.innerHTML = transHTML();
    try { document.dispatchEvent(new CustomEvent("insu:live", { detail: { stats: st, meta: meta, kpis: k } })); } catch (e) {}
  }
  function refreshLive() {
    if (window.location.protocol === "file:" || typeof fetch !== "function") return;
    var get = function (u) {
      return fetch(u, { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; });
    };
    Promise.all([get(LIVE_STATS_URLS[0]), get(LIVE_STATS_URLS[1])]).then(function (res) {
      if (res[0] || res[1]) applyLiveStats(res[0], res[1]);
    });
  }

  function mountChrome() {
    var sp = document.createElement("div");
    sp.innerHTML = sprite();
    document.body.insertBefore(sp.firstChild, document.body.firstChild);

    var h = $("#siteHeader");
    if (h) h.outerHTML = headerHTML();
    var f = $("#siteFooter");
    if (f) f.outerHTML = footerHTML();
    var extra = document.createElement("div");
    extra.id = "chromeExtra";
    extra.innerHTML = drawerHTML() + bnavHTML() + searchModalHTML();
    document.body.appendChild(extra);

    // drawer
    var openDrawer = function (on) { document.body.classList.toggle("drawer-open", on); };
    var bd = $("#btnDrawer"); if (bd) bd.addEventListener("click", function () { openDrawer(true); });
    var bdc = $("#btnDrawerClose"); if (bdc) bdc.addEventListener("click", function () { openDrawer(false); });
    var dov = $("#drawerOv"); if (dov) dov.addEventListener("click", function () { openDrawer(false); });

    // search
    var openSearch = function () {
      $("#smodalOv").classList.add("open");
      var inp = $("#sQ"); inp.value = ""; renderSearch(""); setTimeout(function () { inp.focus(); }, 30);
    };
    var closeSearch = function () { $("#smodalOv").classList.remove("open"); };
    document.addEventListener("click", function (e) {
      var t = e.target.closest && e.target.closest('[data-action="search"]');
      if (t) { e.preventDefault(); openSearch(); }
    });
    $("#sClose").addEventListener("click", closeSearch);
    $("#smodalOv").addEventListener("click", function (e) { if (e.target.id === "smodalOv") closeSearch(); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { closeSearch(); openDrawer(false); }
      if ((e.ctrlKey || e.metaKey) && e.key === "k") { e.preventDefault(); openSearch(); }
    });
    var sQ = $("#sQ");
    sQ.addEventListener("input", function () { renderSearch(sQ.value); });
    sQ.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { var first = $("#sRes a"); if (first) window.location.href = first.getAttribute("href"); }
    });

    // 통합 로그인 상태 반영(lets-auth.js 는 defer 로 늦게 온다)
    if (!bindAuthChrome()) {
      var tries = 0;
      var t = setInterval(function () { if (bindAuthChrome() || ++tries > 80) clearInterval(t); }, 100);
    }
    refreshLive();
  }

  function renderSearch(q) {
    var host = $("#sRes");
    var term = (q || "").trim().toLowerCase();
    var groups = [];
    if (!term) {
      var quick = (V3.lifeScenes || []).slice(0, 6).map(function (s) {
        return '<a href="situations.html?scene=' + s.id + '">' + icon("compass", 16) + "<span>" + esc(s.name) + " — " + esc(s.q) + "</span><small>상황</small></a>";
      }).join("");
      host.innerHTML = '<h4>많이 찾는 상황</h4>' + quick +
        '<div class="sg">증상·진단명·보험 이름·약관 조항을 검색해 보세요. 예) 백내장, 도수치료, 아파트 누수, 실손 5세대, 두배받는 암보험, 갑상선암</div>';
      return;
    }
    // scenes
    var scenes = (V3.lifeScenes || []).concat((D.scenarios || []).map(function (s) { return { id: s.rule_id, name: s.category, q: s.issue_name, kind: "scenario" }; }));
    var seen = {}; var sc = [];
    scenes.forEach(function (s) {
      if (seen[s.id]) return; seen[s.id] = 1;
      var hay = (s.name + " " + s.q + " " + (s.id || "")).toLowerCase();
      if (hay.indexOf(term) >= 0) sc.push(s);
    });
    if (sc.length) groups.push('<h4>상황·청구</h4>' + sc.slice(0, 5).map(function (s) {
      return '<a href="situations.html?scene=' + esc(s.id) + '">' + icon("compass", 16) + "<span>" + esc(s.name) + " — " + esc(s.q) + "</span><small>상황</small></a>";
    }).join(""));
    // categories
    var cc = (V3.catCards || []).filter(function (c) { return (c.name + " " + c.short + " " + c.desc).toLowerCase().indexOf(term) >= 0; });
    if (cc.length) groups.push('<h4>보종</h4>' + cc.slice(0, 4).map(function (c) {
      return '<a href="products.html?cat=' + c.id + '">' + icon("shield", 16) + "<span>" + esc(c.name) + "</span><small>" + fmt(c.products) + "개 상품</small></a>";
    }).join(""));
    // products
    var pp = (V3.products || []).filter(function (p) { return (p.n + " " + p.in).toLowerCase().indexOf(term) >= 0; });
    if (pp.length) groups.push('<h4>상품</h4>' + pp.slice(0, 5).map(function (p) {
      return '<a href="product.html?id=' + p.k + '"><img src="' + p.sym + '" alt=""><span>' + esc(p.in) + " · " + esc(p.n) + "</span><small>" + (p.prem ? fmt(p.prem) + "원" : "상세") + "</small></a>";
    }).join(""));
    // archive terms
    var aa = (V3.termsArchive && V3.termsArchive.products || []).filter(function (p) { return (p.n + " " + p.in).toLowerCase().indexOf(term) >= 0; });
    if (aa.length) groups.push('<h4>약관 아카이브</h4>' + aa.slice(0, 5).map(function (p) {
      return '<a href="terms.html?insurer=' + encodeURIComponent(p.in) + "&product=" + p.k + '">' + icon("doc", 16) + "<span>" + esc(p.in) + " · " + esc(p.n) + "</span><small>" + p.versions.length + "개 버전</small></a>";
    }).join(""));
    host.innerHTML = groups.length ? groups.join("") : '<div class="sg">‘' + esc(q) + "’에 맞는 결과가 없어요. 증상(백내장·도수치료)이나 보험 이름으로 다시 검색해 보세요.</div>";
  }

  /* ---------------- scene explorer (index + situations 공용) ---------------- */
  var SC = {};
  (D.scenarios || []).forEach(function (s) { SC[s.rule_id] = s; });
  var SCENE_BY_ID = {};
  (V3.lifeScenes || []).forEach(function (s) { SCENE_BY_ID[s.id] = s; });
  function sceneMeta(id) {
    if (SCENE_BY_ID[id]) return SCENE_BY_ID[id];
    var sc = SC[id];
    if (!sc) return null;
    return { id: id, kind: "scenario", cat: "병원·수술", photo: "hospital-ward", name: sc.category, q: sc.issue_name, badge: sc.status === "verified_precedent" ? "판례 확인" : "분쟁 주의" };
  }
  function sceneHTML(id, opts) {
    opts = opts || {};
    var meta = sceneMeta(id);
    if (!meta) return "";
    if (meta.kind === "guide") return guideHTML(id, opts);
    var sc = SC[id];
    var ver = sc.status === "verified_precedent";
    var precHtml = (sc.precedents || []).length ? sc.precedents.map(function (p) {
      return '<div class="case"><div class="no">' + esc(p.court) + " · " + esc(p.case_no) + " <span>" + esc(p.decided || "") + "</span></div><p>" + esc(p.holding) + "</p>" + (p.url ? '<a class="ext" style="display:inline-flex;gap:4px;align-items:center;font-size:11.5px;font-weight:700;color:var(--acc-d);margin-top:4px" href="' + esc(p.url) + '" target="_blank" rel="noopener">원문 보기 ' + icon("ext", 12) + "</a>" : "") + (p.law_url ? '<a class="ext" style="display:inline-flex;gap:4px;align-items:center;font-size:11.5px;font-weight:700;color:var(--acc-d);margin-top:4px;margin-left:10px" href="' + esc(p.law_url) + '" target="_blank" rel="noopener">렛츠로에서 보기 ' + icon("arrow", 12) + "</a>" : "") + "</div>";
    }).join("") : '<div class="nonecase">공개 판례가 아직 확인되지 않은 쟁점입니다. ' + esc(sc.outcome_note || "") + "</div>";
    var strat = String(sc.strategy || "").split(/\n+/).filter(Boolean).map(function (x) { return x.replace(/^(\d+)\.\s*/, "$1. "); }).join("\n");
    var docsHtml;
    if (opts.checklist) {
      var n = sc.docs.length, c = LI.checkedCount(id, n);
      docsHtml = '<div class="pbar" id="ckBar"><i style="width:' + (n ? Math.round(c / n * 100) : 0) + '%"></i></div>' +
        '<div class="pmeta"><span id="ckCount">' + c + " / " + n + ' 준비 완료</span><span>자동 저장됨</span></div>' +
        '<div class="ckl" id="ckList" data-rule="' + esc(id) + '" style="margin-top:8px">' +
        sc.docs.map(function (d, i) {
          return '<label class="ck"><input type="checkbox" data-idx="' + i + '"' + (LI.isChecked(id, i) ? " checked" : "") + '><span class="bx">' + icon("check", 12) + '</span><span>' + esc(d) + "</span></label>";
        }).join("") + "</div>";
    } else {
      docsHtml = '<ul class="docs">' + sc.docs.map(function (d, i) { return "<li><b>" + (i + 1) + "</b><span>" + esc(d) + "</span></li>"; }).join("") + "</ul>";
    }
    var actions = '<div class="ex-actions">' +
      (opts.checklist
        ? '<button class="btn pri sm" type="button" data-action="start-claim" data-rule="' + esc(id) + '">' + icon("plus", 15) + ' 내 청구로 진행</button><a class="btn sm" href="terms.html?q=' + encodeURIComponent(meta.name) + '">' + icon("doc", 15) + ' 가입일 약관 찾기</a>'
        : '<a class="btn pri sm" href="situations.html?scene=' + esc(id) + '">청구 판정 작업대에서 보기 ' + icon("arrow", 15) + '</a><a class="btn sm" href="terms.html?q=' + encodeURIComponent(meta.name) + '">' + icon("doc", 15) + ' 약관 원문 찾기</a>') +
      "</div>";
    return '<div class="ex-grid"><div class="ex-media">' + photoImg(meta.photo, meta.name + ' 상황 사진', { sizes: EX_PHOTO_SIZES }) + '<div class="ex-cap"><div class="t">상황 사진 · ' + esc(sc.category) + '</div><div class="n">' + esc(meta.name) + '</div></div></div>' +
      '<div class="ex-main"><div class="ex-top"><span class="tagpill">' + esc(sc.category) + '</span><span class="tagpill ' + (ver ? "green" : "amber") + '">' + (ver ? "판례 확인" : "판례 미확인 · 분쟁 주의") + '</span><span class="ex-years">' + esc(sc.target_years || "") + '</span></div>' +
      "<h3>" + esc(sc.issue_name) + "</h3>" +
      '<div class="ex-cols">' +
      '<div class="ex-col"><div class="k"><i></i>보험사가 거절하는 이유</div><p>' + esc(sc.deny) + '</p><div class="q-label">근거 약관 조항</div><div class="quote">' + esc(sc.clause) + "</div></div>" +
      '<div class="ex-col"><div class="k"><i></i>판례·조정에서 확인된 기준</div>' + precHtml + '<div class="q-label">대응 포인트</div><div class="strategy">' + esc(strat) + "</div></div>" +
      '<div class="ex-col"><div class="k"><i></i>준비 서류' + (opts.checklist ? " 체크리스트" : " 3종") + "</div>" + docsHtml + "</div>" +
      "</div>" + actions + "</div></div>";
  }
  function guideHTML(id, opts) {
    opts = opts || {};
    var g = (V3.guides || {})[id];
    var meta = SCENE_BY_ID[id];
    if (!g) return "";
    var cat = (V3.catCards || []).filter(function (c) { return c.id === g.catId; })[0];
    var tab = (V3.compareTabs || []).filter(function (t) { return t.id === g.compareTab; })[0];
    var cmp = "";
    if (tab) {
      var low = tab.items[0], high = tab.items[tab.items.length - 1];
      cmp = '<div class="case"><div class="no">공시 비교 · ' + esc(tab.title) + ' <span>' + esc(tab.cond || tab.note || "") + '</span></div><p>' + esc(low.i) + " " + fmt(low.p) + "원 ~ " + esc(high.i) + " " + fmt(high.p) + "원 (" + tab.total + "개 상품, 최고가가 최저가의 " + tab.ratio + '배)</p></div>';
    }
    var docsHtml;
    if (opts.checklist) {
      var n = g.docs.length, c = LI.checkedCount(id, n);
      docsHtml = '<div class="pbar" id="ckBar"><i style="width:' + (n ? Math.round(c / n * 100) : 0) + '%"></i></div>' +
        '<div class="pmeta"><span id="ckCount">' + c + " / " + n + ' 준비 완료</span><span>자동 저장됨</span></div>' +
        '<div class="ckl" id="ckList" data-rule="' + esc(id) + '" style="margin-top:8px">' +
        g.docs.map(function (d, i) { return '<label class="ck"><input type="checkbox" data-idx="' + i + '"' + (LI.isChecked(id, i) ? " checked" : "") + '><span class="bx">' + icon("check", 12) + '</span><span>' + esc(d) + "</span></label>"; }).join("") + "</div>";
    } else {
      docsHtml = '<ul class="docs">' + g.docs.map(function (d, i) { return "<li><b>" + (i + 1) + "</b><span>" + esc(d) + "</span></li>"; }).join("") + "</ul>";
    }
    var actions = '<div class="ex-actions">' +
      (opts.checklist
        ? '<button class="btn pri sm" type="button" data-action="start-claim" data-rule="' + esc(id) + '">' + icon("plus", 15) + ' 내 청구로 진행</button>'
        : "") +
      (cat ? '<a class="btn sm" href="products.html?cat=' + g.catId + '">' + esc(cat.short) + ' 상품 비교 ' + icon("arrow", 15) + "</a>" : "") +
      '<a class="btn sm" href="terms.html?q=' + encodeURIComponent(meta ? meta.name : g.title) + '">' + icon("doc", 15) + ' 약관 원문 찾기</a>' +
      "</div>";
    return '<div class="ex-grid"><div class="ex-media">' + photoImg(meta.photo, g.title + ' 사진', { sizes: EX_PHOTO_SIZES }) + '<div class="ex-cap"><div class="t">보종 가이드 · ' + esc(cat ? cat.name : "") + '</div><div class="n">' + esc(meta.name) + '</div></div></div>' +
      '<div class="ex-main"><div class="ex-top"><span class="tagpill">' + esc(cat ? cat.name : "") + '</span><span class="tagpill grey">보종 가이드</span><span class="ex-years">청구 판정 매트릭스 16개 시나리오에 미포함 · 보종 안내</span></div>' +
      "<h3>" + esc(g.title) + "</h3>" +
      '<div class="ex-cols">' +
      '<div class="ex-col"><div class="k"><i></i>보종 요약</div><p>' + esc(g.summary) + '</p><div class="q-label">가입 전 확인</div>' + (cat ? '<p>상품 ' + fmt(cat.products) + '개 · 약관 버전 ' + fmt(cat.versions) + '개 · 원문 ' + fmt(cat.docs) + '건 · ' + cat.insurers + '개 보험사</p>' : "") + "</div>" +
      '<div class="ex-col"><div class="k"><i></i>소비자 체크포인트</div>' + cmp + "<ul class='docs'>" + g.bullets.map(function (b, i) { return "<li><b>" + (i + 1) + "</b><span>" + esc(b) + "</span></li>"; }).join("") + "</ul></div>" +
      '<div class="ex-col"><div class="k"><i></i>준비 서류' + (opts.checklist ? " 체크리스트" : "") + "</div>" + docsHtml + "</div>" +
      "</div>" + actions + "</div></div>";
  }
  LI.SC = SC; LI.SCENE_BY_ID = SCENE_BY_ID; LI.sceneMeta = sceneMeta; LI.sceneHTML = sceneHTML; LI.guideHTML = guideHTML;

  /* horizontal bar chart SVG (부지급률 등) */
  LI.hbarChart = function (items, opts) {
    opts = opts || {};
    var max = opts.max || Math.max.apply(null, items.map(function (d) { return d.v; }));
    var W = 560, rowH = 26, top = 14, labelW = 98, valW = 62, chartW = W - labelW - valW - 8;
    var H = top + items.length * rowH + 16;
    var svg = '<svg class="hchart" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(opts.aria || "가로 막대 차트") + '">';
    items.forEach(function (d, i) {
      var y = top + i * rowH;
      var w = Math.max(2, chartW * d.v / max);
      svg += '<text class="lbl" x="' + (labelW - 6) + '" y="' + (y + 16) + '" text-anchor="end">' + esc(d.k) + "</text>";
      svg += '<rect x="' + labelW + '" y="' + (y + 5) + '" width="' + chartW + '" height="14" rx="4" fill="#eef2f7"/>';
      svg += '<rect x="' + labelW + '" y="' + (y + 5) + '" width="' + w.toFixed(1) + '" height="14" rx="4" fill="' + (d.hot ? "#d9646b" : "#7fa9ec") + '"/>';
      svg += '<text class="val" x="' + (W - 4) + '" y="' + (y + 16) + '" text-anchor="end">' + d.v.toFixed(2) + "%</text>";
    });
    if (opts.avg != null) {
      var ax = labelW + chartW * opts.avg / max;
      svg += '<line x1="' + ax.toFixed(1) + '" y1="' + (top - 4) + '" x2="' + ax.toFixed(1) + '" y2="' + (H - 10) + '" stroke="#9a5305" stroke-width="1.5" stroke-dasharray="4 3"/>';
      svg += '<text class="avg" x="' + (ax + 4).toFixed(1) + '" y="' + (top + 4) + '">평균 ' + opts.avg + "%</text>";
    }
    return svg + "</svg>";
  };

  document.addEventListener("DOMContentLoaded", mountChrome);
  window.INSU_SYMBOLS = { insuSymbolsReady: true };
})();
