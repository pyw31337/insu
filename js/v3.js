/* 렛츠인슈 v3 공통 스크립트 — 헤더·검색·데이터 캐시·포맷터 */
(function () {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

  const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ESC[c]);

  /* ---------------------------------------------------------------- LDS v5.9 §32 마이크로인터랙션
     애니메이션 CSS/JS 는 서비스에 복제하지 않고 공용 SDK(window.LDSMotion)만 부른다. */
  const motion = () => window.LDSMotion || window.LdsMotion || null;
  /* 공용 SDK(lds-motion.js)는 lets-auth.js 가 뒤늦게 싣는다. 그 전에 부른 요청은 SDK 가 오면 이어서 실행한다. */
  const motionWaiters = [];
  let motionTimer = 0;
  function whenMotion(fn) {
    const m = motion();
    if (m) { fn(m); return; }
    motionWaiters.push(fn);
    if (motionTimer) return;
    let tries = 0;
    motionTimer = setInterval(() => {
      const mm = motion();
      if (mm || ++tries > 100) {
        clearInterval(motionTimer); motionTimer = 0;
        if (!mm) return;
        motionWaiters.splice(0).forEach(f => { try { f(mm); } catch (e) { /* noop */ } });
      }
    }, 60);
  }
  /* 32-5 숫자 굴리기 — data-roll="1234" 자리의 숫자를 0 에서 목표값으로 굴린다. */
  function rollNumbers(root = document) {
    whenMotion((m) => {
      if (!m.rollNumber) return;
      root.querySelectorAll('[data-roll]').forEach((el) => {
        if (el.dataset.rolled) return;
        el.dataset.rolled = '1';
        const to = el.getAttribute('data-roll');
        if (to == null || to === '') return;
        const raw = String(to).replace(/,/g, '');
        const n = Number(raw);
        el.textContent = '0';
        if (raw !== '' && isFinite(n)) m.rollNumber(el, n, { group: true });
        else m.rollNumber(el, to);
      });
    });
  }
  /* 32-7 당기면 늘어나기 — 목록 컨테이너 전체를 내용으로 바인딩한다. */
  function bindPull(el) {
    if (!el) return;
    whenMotion((m) => {
      if (!m.bindPull || el.__ldsPullBound) return;
      el.classList.add('lds-pull__content');
      el.setAttribute('data-lds-pull', '64');
      m.bindPull(el, { threshold: 64, content: el });
    });
  }
  /* 32-6 뼈대 먼저 보이기 — 공용 .lds-skeleton 그룹 마크업 */
  const skel = (rows = 4) => `<div class="lds-skeleton-group" aria-busy="true" aria-label="불러오는 중">`
    + `<span class="lds-skeleton lds-skeleton--title" aria-hidden="true"></span>`
    + Array.from({ length: rows }, () => `<span class="lds-skeleton lds-skeleton--text" aria-hidden="true"></span>`).join('')
    + `</div>`;
  /* 32-1 하트 터뜨리기 — 통합 로그인 SDK 좋아요 버튼에 공용 하트 버스트 훅을 붙인다. */
  function likeBtn(key, opts = {}) {
    const A = window.LetsAuth;
    if (!A || typeof A.likeButton !== 'function' || !key) return '';
    return A.likeButton(key, opts).replace('<button ', '<button data-lds-heart="true" ');
  }
  /* 로그인 상태에서 좋아요를 새로 누를 때 공용 하트 버스트 (lets-auth 캡처 처리보다 먼저 돈다) */
  document.addEventListener('click', (e) => {
    const hb = e.target && e.target.closest ? e.target.closest('[data-lds-heart]') : null;
    if (!hb || hb.getAttribute('aria-pressed') === 'true') return;
    if (window.LetsAuth && !window.LetsAuth.token) return;
    const m = motion();
    if (m && m.heartBurst) m.heartBurst(hb, { size: 60 });
  }, true);

  const fmtDate = (v) => {
    if (!v || !/^\d{4}-\d{2}-\d{2}/.test(v)) return "";
    const [y, m, d] = v.slice(0, 10).split("-");
    return `${y}.${m}.${d} (${["일","월","화","수","목","금","토"][new Date(Date.UTC(+y, +m - 1, +d)).getUTCDay()]})`; /* LDS §27 */
  };
  const fmtNum = (n) => Number(n || 0).toLocaleString("ko-KR");
  const fmtSaleDate = (v) => {
    const d = fmtDate(v);
    if (!d) return "";
    return String(v).slice(0, 10) > todayISO ? `${d} 예정` : d;
  };
  const today = new Date();
  const todayISO = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;

  // product/<k>.html 처럼 한 단계 아래에서 열리는 페이지는 window.INSU_ROOT="../" 로 사이트 루트를 알려 준다
  const BASE = window.INSU_ROOT || "";

  /* ⓘ 툴팁 동작(js/lds-tip.js) — 헤더 기준일 (i) 등 모든 페이지에서 쓴다.
     product/<k>.html 셸 3천 개에 태그를 일일이 넣지 않도록 여기서 동적 로드한다. */
  (function loadLdsTip() {
    if (document.querySelector("script[data-lds-tip]")) return;
    const s = document.createElement("script");
    s.src = `${BASE}js/lds-tip.js?v=20261217a`;
    s.defer = true;
    s.setAttribute("data-lds-tip", "1");
    document.head.appendChild(s);
  })();

  /* ⓘ 마크: data-tip 속성의 문구를 롤오버·클릭·터치로 여는 말풍선으로 보여준다.
     말풍선 동작은 js/lds-tip.js(문서 단위 위임)가 맡는다. */
  function tip(text, label) {
    const t = String(text ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
    const a = String(label || "자료 출처·기준 안내").replace(/"/g, "&quot;");
    return `<button class="lds-i" type="button" aria-label="${a}" aria-expanded="false" data-tip="${t}">i</button>`;
  }
  const store = new Map();
  async function fetchJSON(url, retry = 1) {
    if (store.has(url)) return store.get(url);
    const p = (async () => {
      let lastError;
      for (let attempt = 0; attempt <= retry; attempt += 1) {
        try {
          // 한 번 시도에 7초 제한 — 재시도 포함 최대 약 14초 안에 성공 또는 오류 화면으로 끝난다.
          const ac = typeof AbortController === "function" ? new AbortController() : null;
          const timer = ac ? setTimeout(() => ac.abort(), 7000) : 0;
          try {
            const r = await fetch(url, { cache: "no-cache", signal: ac ? ac.signal : undefined });
            if (!r.ok) throw new Error(`${url} ${r.status}`);
            const j = await r.json();
            if (/data\/site\/meta\.json$/.test(url) && j && j.updated_at) { try { localStorage.setItem("insu.lastData", j.updated_at); } catch (e) { /* ignore */ } }
            return j;
          } finally { clearTimeout(timer); }
        } catch (e) {
          lastError = e;
          if (attempt < retry) await new Promise((res) => setTimeout(res, 180));
        }
      }
      throw lastError;
    })();
    store.set(url, p);
    try {
      return await p;
    } catch (e) {
      store.delete(url);
      throw e;
    }
  }

  /* 데이터 오류 화면(1단계 공통 패턴): 무엇이 안 됐는지 + 다시 시도 + 마지막으로 확인된 데이터 날짜 */
  function errorHTML(title, opts = {}) {
    let last = "";
    try { last = localStorage.getItem("insu.lastData") || ""; } catch (e) { /* ignore */ }
    const d = last ? new Date(last) : null;
    const lastTxt = d && !isNaN(d) ? ` 마지막으로 확인된 공시 데이터는 ${d.getFullYear()}.${String(d.getMonth() + 1).padStart(2, "0")}.${String(d.getDate()).padStart(2, "0")} 기준입니다.` : "";
    const offline = typeof navigator !== "undefined" && navigator.onLine === false;
    const why = offline ? "인터넷 연결이 끊겨 있습니다. 연결을 확인한 뒤 다시 시도해 주세요." : "일시적인 네트워크 문제일 수 있습니다. 잠시 후 다시 시도해 주세요.";
    return `<div class="empty-v3 empty-v3--error" role="alert"${opts.style ? ` style="${opts.style}"` : ""}><b>${title}</b><span>${why}${lastTxt}</span>${opts.extra || ""}<button type="button" class="btn-v3 btn-v3--sm empty-v3__retry" data-li-retry>다시 시도</button></div>`;
  }
  document.addEventListener("click", (e) => {
    const b = e.target.closest && e.target.closest("[data-li-retry]");
    if (b) { e.preventDefault(); location.reload(); }
  });

  const ICONS = {
    indemnity_health: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-7-4.2-7-10.2A4 4 0 0 1 12 7a4 4 0 0 1 7 3.8C19 16.8 12 21 12 21Z"/><path d="M8.5 13h2l1-2.2 1.6 3.6 1-1.4h1.9"/></svg>',
    critical_illness: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5 14.6 9l6 .9-4.3 4.2 1 6-5.3-2.8L6.7 20l1-6L3.4 9.9 9.4 9 12 3.5Z"/></svg>',
    civil_liability: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5 12 4l8 5.5V20H4V9.5Z"/><path d="M9.5 20v-5.5h5V20"/><path d="M7 12h1.5M15.5 12H17"/></svg>',
    auto_driver: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 16.5V12l2-5h10l2 5v4.5"/><path d="M4 16.5h16"/><circle cx="7.5" cy="17.5" r="1.6"/><circle cx="16.5" cy="17.5" r="1.6"/><path d="M7.5 7.5h9"/></svg>',
    cancer: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3.2"/><path d="M12 3v3.5M12 17.5V21M3 12h3.5M17.5 12H21M5.6 5.6l2.5 2.5M15.9 15.9l2.5 2.5M18.4 5.6l-2.5 2.5M8.1 15.9l-2.5 2.5"/></svg>',
    brain_heart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5.5a3 3 0 0 0-5.5 1.7A3 3 0 0 0 5 12.2a3 3 0 0 0 1.6 4.5A3 3 0 0 0 12 19V5.5Z"/><path d="M12 5.5a3 3 0 0 1 5.5 1.7 3 3 0 0 1 1.5 5 3 3 0 0 1-1.6 4.5A3 3 0 0 1 12 19"/><path d="M12 11.5h2.2L15 9.8l-1.4 3.4 1 1.3"/></svg>',
    comprehensive_health: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-7.5-4.4-7.5-10.6V6.2L12 3.5l7.5 2.7v4.2C19.5 16.6 12 21 12 21Z"/><path d="M12 8.5v6M9 11.5h6"/></svg>',
    life_term: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20.5c4.5-2.4 7-5.7 7-9.5V6.5L12 3.5 5 6.5v4.5c0 3.8 2.5 7.1 7 9.5Z"/><path d="M9.5 12h5M12 9.5v5"/></svg>',
    child_fetal: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8"/><path d="M9 11h.01M15 11h.01M9 15c1.6 1.4 4.4 1.4 6 0"/><path d="M12 4v2"/></svg>',
    auto: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m3 13 2-6h14l2 6v4H3v-4Z"/><path d="M3 13h18"/><circle cx="7" cy="17" r="1.4"/><circle cx="17" cy="17" r="1.4"/></svg>',
    dental: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M7 4.5c-2 0-3 1.5-3 4 0 4.6 1.6 9.5 4 9.5 1.3 0 1.5-2.2 2-4 .4-1.4 1-2 2-2s1.6.6 2 2c.5 1.8.7 4 2 4 2.4 0 4-4.9 4-9.5 0-2.5-1-4-3-4-1.6 0-2.8.8-5 .8s-3.4-.8-5-.8Z"/></svg>',
    dementia_care: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M9 20.5V18a3 3 0 0 1-2-2.8v-1.4A4 4 0 0 1 8.6 10 4 4 0 0 1 16 8.5a3.6 3.6 0 0 1 1.5 6.9V18a2.5 2.5 0 0 1-2.5 2.5H9Z"/><path d="M11 9.5v2.2M14 12.5h1.5"/></svg>',
    annuity_saving: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5h16"/><path d="M6 19.5V12M10 19.5V8M14 19.5v-5M18 19.5V5"/><path d="m5 8 5-4 4 3 5-3"/></svg>',
    travel_leisure: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m3 13 18-7-5 15-4-6-9-2Z"/><path d="m12 15 3-4"/></svg>',
    pet_insurance: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="7" cy="9" r="1.8"/><circle cx="12" cy="6.5" r="1.8"/><circle cx="17" cy="9" r="1.8"/><path d="M12 12c-2.6 0-4.5 2-4.5 4.2 0 1.6 1.2 2.6 2.7 2.6.9 0 1.3-.4 1.8-.4s.9.4 1.8.4c1.5 0 2.7-1 2.7-2.6C16.5 14 14.6 12 12 12Z"/></svg>',
    fire_property: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5c3 3.6 5.5 6.1 5.5 9.4A5.5 5.5 0 0 1 12 18.4a5.5 5.5 0 0 1-5.5-5.5c0-2 1.2-3.6 2.5-5.2.6 1.2 1.3 1.9 2 2.3.4-2.4.9-4.2 1-6.5Z"/></svg>',
    other: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M8.5 12h7M12 8.5v7"/></svg>',
  };
  const icon = (id) => ICONS[id] || ICONS.other;

  /* ---------------------------------------------------------------- 브랜드 해석
     LDS v5 §18 — 외부 서비스·브랜드(보험사·언론사·플랫폼·기관)의 이름은 항상
     [심볼 이미지] + [텍스트]로 쓴다. 화면이 보험사를 id가 아니라 **이름**으로 받는
     자리(비교공시·랭킹 등)가 있어, 이름→심볼 해석표를 한 번 받아 둔다. */
  const BRANDS = { list: [], byKey: new Map() };
  const brandKey = (s) => String(s ?? "").replace(/\s|\(주\)|㈜/g, "").toLowerCase();
  const brandsReady = (async () => {
    try {
      const d = await fetchJSON(`${BASE}data/site/insurer_brands.json`);
      (d.brands || []).forEach((b) => {
        BRANDS.list.push(b);
        [b.name, ...(b.aliases || [])].forEach((a) => { if (a) BRANDS.byKey.set(brandKey(a), b); });
      });
    } catch (e) { /* 해석표가 없으면 이름만 — 화면은 그대로 뜬다 */ }
  })();
  function brandFor(name) {
    const k = brandKey(name);
    if (!k) return null;
    const hit = BRANDS.byKey.get(k);
    if (hit) return hit;
    for (const b of BRANDS.list) {
      for (const a of [b.name, ...(b.aliases || [])]) {
        const nk = brandKey(a);
        if (!nk || Math.min(nk.length, k.length) < 3) continue;
        if (k === nk || k.startsWith(nk) || nk.startsWith(k)) return b;
      }
    }
    return null;
  }

  /* 브랜드 이름 한 덩어리 — 심볼(16px) + 텍스트. 심볼이 없으면 모노그램 타일(로고를 지어내지 않는다). */
  function insBrand(name, opts = {}) {
    const raw = String(name ?? "");
    const txt = esc(raw);
    const b = opts.brand || brandFor(raw);
    const rel = (u) => (u && !/^(https?:|data:|\/)/.test(u) ? BASE + u : u);
    const shape = opts.shape === "logo" ? "logo" : "symbol";
    const sym = b ? (shape === "logo" ? (b.logo || b.symbol) : (b.symbol || b.logo)) : "";
    const cls = `ins-brand${opts.cls ? " " + opts.cls : ""}`;
    if (sym) {
      return `<span class="${cls}"><img class="ins-brand__sym" src="${esc(rel(sym))}" alt="" loading="lazy" onerror="this.style.display='none';this.nextElementSibling&&(this.nextElementSibling.hidden=false)"><span class="ins-brand__name">${txt}</span></span>`;
    }
    return `<span class="${cls}"><span class="ins-brand__mono" aria-hidden="true">${esc(raw.slice(0, 2))}</span><span class="ins-brand__name">${txt}</span></span>`;
  }

  /* 심볼(정사각 마크)과 로고(가로형)를 구분한다(LDS v5 §9.1).
     작은 자리(칩·목록 뱃지·검색 결과)는 심볼, 넓은 자리(상세·비교 헤더)는 로고.
     한쪽이 없으면 있는 쪽으로, 둘 다 없으면 이니셜로 폴백한다. */
  function logoHTML(ins, cls = "", shape = "symbol") {
    const name = esc(ins?.name || ins?.in || "");
    /* 로고 경로는 사이트 루트 기준 상대경로다 — product/<k>.html(한 단계 아래)에서도 열리도록 BASE를 붙인다 */
    const rel = (u) => (u && !/^(https?:|data:|\/)/.test(u) ? BASE + u : u);
    let sym = ins?.symbol ? esc(rel(ins.symbol)) : "";
    let lg = ins?.logo ? esc(rel(ins.logo)) : "";
    /* id 없이 이름만 온 자리(비교공시·랭킹)는 해석표에서 심볼·로고를 찾는다(§18). */
    if (!sym && !lg) {
      const b = brandFor(ins?.name || ins?.in || "");
      if (b) { sym = b.symbol ? esc(rel(b.symbol)) : ""; lg = b.logo ? esc(rel(b.logo)) : ""; }
    }
    /* chip: 18~20px 자리. 글자와 섞인 록업(워드마크)은 뭉개져서 안 보이므로 이미지를 생략한다. */
    if (shape === "chip" && ins?.symbol_shape === "lockup") return "";
    const pick = shape === "logo" ? (lg || sym) : (sym || lg);
    const src = pick || "";
    if (src) {
      return `<span class="logo ${cls}" style="display:inline-block;position:relative"><img class="logo-img ${cls}" src="${src}" alt="${name}" loading="lazy" onerror="this.style.display='none';this.nextElementSibling.style.display='inline-grid'"><span class="logo-fallback ${cls}" style="display:none">${name.slice(0, 4)}</span></span>`;
    }
    return `<span class="logo-fallback ${cls}">${name.slice(0, 4)}</span>`;
  }

  /* 메뉴는 2자 명사 하나로. 홈은 상단 로고를 눌러 이동한다(LDS v4 머리말 규칙). */
  const NAV = [
    ["mypolicy", "mypolicy.html", "내 보험"],
    ["products", "products.html", "탐색"],
    ["compare", "compare.html", "비교"],
    ["cases", "cases.html", "사례"],
    ["rankings", "rankings.html", "랭킹"],
    ["news", "news.html", "소식"],
    ["terms", "terms.html", "약관"],
    ["claim", "claim.html", "판정"],
  ];

  function headerHTML(page) {
    const links = NAV.map(([key, href, label]) =>
      `<a href="${BASE}${href}"${key === page ? ' class="is-active" aria-current="page"' : ""}>${label}</a>`).join("");
    const mobile = NAV.map(([key, href, label]) =>
      `<a href="${BASE}${href}">${label}<span>${key === page ? "현재" : ""}</span></a>`).join("");
    return `
<header class="site-header">
  <div class="container site-header__in">
    <a class="brand" href="${BASE}index.html" aria-label="Let's Insu 홈">
      <img class="brand__sym" src="${BASE}favicon-64.png" alt="" width="22" height="22" decoding="async">
      <span class="brand__word">Let's Insu</span>
    </a>
    <nav class="site-nav" aria-label="주 메뉴">${links}</nav>
    <div class="header-tools">
      <button class="icon-btn" type="button" data-search-open aria-label="상품 검색 열기">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.6-3.6"/></svg>
      </button>
      <!-- LDS v5.3 §15 — 우측 순서: 검색 → (알림) → 마이페이지 → ☰(맨 끝) -->
      <div data-lets-account></div>
      <button class="icon-btn nav-toggle" type="button" aria-label="메뉴 열기" aria-expanded="false" data-nav-toggle>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>
      </button>
    </div>
  </div>
  <div class="mobile-menu" data-mobile-menu><div class="container">${mobile}</div></div>
</header>

<div class="search-overlay lds-bd" data-search-overlay aria-hidden="true">
  <div class="search-panel" role="dialog" aria-modal="true" aria-label="상품 검색">
    <div class="search-panel__bar">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.6-3.6"/></svg>
      <input type="search" placeholder="상품명 또는 보험사 — 실손, 암, 운전자, 치아" aria-label="상품 검색" data-search-input>
      <kbd>ESC</kbd>
    </div>
    <div class="search-results" data-search-results></div>
    <div class="search-foot"><span data-search-count></span></div>
  </div>
</div>`;
  }

  function footerHTML() {
    return `
<footer class="site-footer">
  <div class="container site-footer__in">
    <div>
      <div class="site-footer__brand">렛츠인슈 — 가입 전에, 공시 원문으로.</div>
      <details class="foot-fold">
        <summary>출처와 한계 보기</summary>
        <p>공시 수집 대상 <b data-li-providers>33</b>곳 공시실의 상품·판매기간·약관·상품요약서·사업방법서 원문을 연결합니다. 상품을 확보한 보험사는 <b data-li-insurers>—</b>곳입니다. 화면의 숫자는 수집·색인된 실측값이며, 보장 여부나 보험금 지급을 판정하지 않습니다. 보험금 지급은 보험사 심사와 약관에 따릅니다. <span data-li-basis></span></p>
      </details>
    </div>
    <div class="site-footer__links">
      <a href="${BASE}products.html">상품 탐색</a>
      <a href="${BASE}compare.html">스펙 비교</a>
      <a href="${BASE}fire.html">주택화재보험 비교표</a>
      <a href="${BASE}cases.html">지급분쟁 사례</a>
      <a href="${BASE}rankings.html">순위·통계</a>
      <a href="${BASE}terms.html">가입일별 약관</a>
      <a href="${BASE}coverage.html">수집 현황</a>
      <a href="${BASE}guide.html">청구 절차</a>
      <a href="${BASE}silson.html">실손 전환 비교</a>
      <a href="${BASE}news.html">협회·소식</a>
      <a href="${BASE}claim.html">청구 판정</a>
    </div>
  </div>
</footer>`;
  }

  let allIndex = null;
  async function ensureIndex() {
    if (allIndex) return allIndex;
    allIndex = await fetchJSON(`${BASE}data/site/list/all.json`);
    return allIndex;
  }

  /* 공시 기준일·보험사 수: 모든 공개 숫자의 단일 출처는 data/site/meta.json이다.
     푸터의 [data-li-basis]·[data-li-insurers]·[data-li-providers]를 채운다.
     "33곳"은 공시 수집 대상, "상품 확보 N곳"은 실제로 상품이 있는 보험사 수다. */
  async function fetchBasis() {
    try {
      const meta = await fetchJSON(`${BASE}data/site/meta.json`);
      const d = fmtDate(meta.updated_at);
      const basis = d ? `공시 기준일 ${d}` : "공시 기준일 미상";
      const def = meta.counts ? ` · 상품 확보 ${fmtNum(meta.counts.insurers)}곳 / 공시 수집 대상 ${fmtNum(meta.counts.providers)}곳` : "";
      $$("[data-li-basis]").forEach((el) => { el.innerHTML = tip(basis + def, "공시 기준일"); });
      $$("[data-li-insurers]").forEach((el) => { el.textContent = meta.counts ? fmtNum(meta.counts.insurers) : "—"; });
      $$("[data-li-providers]").forEach((el) => { el.textContent = meta.counts ? fmtNum(meta.counts.providers) : "—"; });
      /* LDS §24.2 갱신 지연: 일일 수집 주기(36h)의 1.5배를 넘기면 상단에 한 줄로 알린다. 허브 레이어가 없으면 건너뛴다. */
      const main = document.querySelector("main");
      if (main && window.LdsStates && meta.updated_at) window.LdsStates.stale(main, { updatedAt: meta.updated_at, cadenceHours: 36, label: "보험 공시" });
    } catch (e) {
      $$("[data-li-basis]").forEach((el) => { el.innerHTML = tip("공시 기준일을 불러오지 못했습니다", "공시 기준일"); });
    }
  }

  /* 검색어 동의어: "실비"처럼 흔한 별칭은 정식 보종 이름으로 바꿔 찾는다. */
  const Q_SYN = { "실비": "실손", "실소": "실손", "실손의료": "실손", "치과": "치아", "강아지": "펫", "반려동물": "펫", "고양이": "펫", "연금저축": "연금" };
  function normQuery(raw) {
    return String(raw || "").trim().toLowerCase().split(/\s+/).filter(Boolean).map((t) => {
      const x = t.replace(/(보험|보장보험)$/, "") || t;
      return Q_SYN[x] || x;
    });
  }
  function synonymHint(raw) {
    const pairs = String(raw || "").trim().toLowerCase().split(/\s+/).filter(Boolean)
      .map((t) => { const x = t.replace(/(보험|보장보험)$/, "") || t; return Q_SYN[x] ? [t, Q_SYN[x]] : null; })
      .filter(Boolean);
    return pairs.length ? `‘${esc(pairs[0][0])}’은(는) ‘${esc(pairs[0][1])}’으로 찾아보세요.<br>` : "";
  }

  function initSearch() {
    const overlay = $("[data-search-overlay]");
    if (!overlay) return;
    const input = $("[data-search-input]", overlay);
    const results = $("[data-search-results]", overlay);
    const count = $("[data-search-count]", overlay);
    let timer = 0;

    const close = () => {
      overlay.classList.remove("is-open");
      overlay.setAttribute("aria-hidden", "true");
      document.body.classList.remove("no-scroll");
      if (document.activeElement && overlay.contains(document.activeElement)) document.activeElement.blur();
    };
    const open = async () => {
      overlay.classList.add("is-open");
      overlay.setAttribute("aria-hidden", "false");
      document.body.classList.add("no-scroll");
      input.focus();
      input.select();
      if (!results.dataset.ready) {
        results.innerHTML = skel(4);
        try {
          await ensureIndex();
          results.dataset.ready = "1";
          count.textContent = `전체 ${fmtNum(allIndex.length)}개 상품`;
          render("");
        } catch (e) {
          results.innerHTML = '<div class="search-empty">검색 데이터를 불러오지 못했습니다. 연결을 확인한 뒤 다시 검색해 주세요. <button type="button" class="link-quiet" data-li-retry>새로고침</button></div>';
        }
      }
    };
    const render = (q) => {
      if (!allIndex) return;
      const toks = normQuery(q);
      let rows = allIndex;
      if (toks.length) {
        rows = allIndex.filter((p) => {
          const h = (p.n + " " + p.in).toLowerCase().replace(/\s+/g, "");
          return toks.every((t) => h.includes(t));
        });
        rows = rows.slice(0, 40);
      } else {
        rows = [...allIndex].filter((p) => p.st === "판매중").slice(0, 10);
      }
      if (!rows.length) {
        results.innerHTML = `<div class="search-empty">‘${esc(q)}’에 맞는 상품이 없습니다.<br>${synonymHint(q)}보험사 이름이나 보종 키워드로 다시 찾아보세요.<br><span>바로 찾기: <a class="link-quiet" href="products.html?c=indemnity_health">실손</a> · <a class="link-quiet" href="products.html?c=critical_illness&sec=cancer">암</a> · <a class="link-quiet" href="products.html?c=auto_driver">운전자</a> · <a class="link-quiet" href="products.html?c=dental">치아</a></span></div>`;
        return;
      }
      results.innerHTML = rows.map((p) => `
        <a class="search-hit" href="product.html?k=${esc(p.k)}">
          ${logoHTML(insLogos[p.i] || { name: p.in })}
          <span class="search-hit__body">
            <span class="search-hit__name">${esc(p.n)}</span>
            <span class="search-hit__meta">${esc(p.in)} · ${fmtSaleDate(p.d) || "판매일 미상"} · ${p.st || "상태 미상"}</span>
          </span>
          <span class="search-hit__cat">${esc(catLabel(p.c))}</span>
        </a>`).join("");
      count.textContent = toks.length ? `${fmtNum(rows.length)}개 결과` : `전체 ${fmtNum(allIndex.length)}개 상품`;
    };
    const catNames = {};
    const insLogos = {};
    const catMapReady = async () => {
      try {
        const [cats, meta] = await Promise.all([fetchJSON(`${BASE}data/site/cats.json`), fetchJSON(`${BASE}data/site/meta.json`)]);
        cats.forEach((c) => (catNames[c.id] = c.short || c.name));
        meta.insurers.forEach((x) => { if (x.logo || x.symbol) insLogos[x.id] = { name: x.name, logo: x.logo, symbol: x.symbol }; });
      } catch (e) { /* 라벨은 기본값 */ }
    };
    catLabel = (id) => catNames[id] || (id === "other" ? "기타" : id);

    $$("[data-search-open]").forEach((b) => b.addEventListener("click", open));
    overlay.addEventListener("click", (e) => { if (e.target === overlay) close(); });
    input.addEventListener("input", () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        if (!overlay.contains(document.activeElement)) return;
        render(input.value);
      }, 130);
    });
    overlay.addEventListener("keydown", (e) => {
      if (e.key === "Escape") close();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) {
        e.preventDefault();
        open();
      }
    });
    catMapReady();
  }

  let catLabel = (id) => id;

  function initHeader(page) {
    const mount = $("#site-header");
    if (mount) mount.innerHTML = headerHTML(page);
    const foot = $("#site-footer");
    if (foot) foot.innerHTML = footerHTML();
    const toggle = $("[data-nav-toggle]");
    const menu = $("[data-mobile-menu]");
    if (toggle && menu) {
      toggle.addEventListener("click", () => {
        const on = menu.classList.toggle("is-open");
        toggle.setAttribute("aria-expanded", String(on));
      });
    }
    initSearch();
    fetchBasis();
  }

  function lockPicker(root) {
    $$(".select-v3", root).forEach((el) => {
      const btn = $(".select-v3__btn", el);
      const menu = $(".select-v3__menu", el);
      if (!btn || !menu) return;
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const was = el.classList.contains("is-open");
        $$(".select-v3").forEach((x) => x.classList.remove("is-open"));
        if (!was) el.classList.add("is-open");
      });
      menu.addEventListener("click", (e) => e.stopPropagation());
    });
    document.addEventListener("click", () => $$(".select-v3").forEach((x) => x.classList.remove("is-open")));
  }

  function productHref(k) { return `product.html?k=${encodeURIComponent(k)}`; }

  /* 분석 정직 표기 가드 — 분모(n) 기준: n<10 값 미표시, 10~29 약화 표시·순위 제외, n>=30 정상. 분모 미공개면 약화 표시하고 순위에서 제외한다. */
  function sampleGuard(n) {
    const v = n == null || n === "" ? NaN : Number(n);
    if (!Number.isFinite(v)) return { level: "unknown", n: null, showValue: true, rankable: false, weak: true, label: "분모 미공개" };
    if (v < 10) return { level: "suppress", n: v, showValue: false, rankable: false, weak: true, label: "표본 부족 · n=" + fmtNum(v) };
    if (v < 30) return { level: "weak", n: v, showValue: true, rankable: false, weak: true, label: "소표본 · n=" + fmtNum(v) };
    return { level: "ok", n: v, showValue: true, rankable: true, weak: false, label: "n=" + fmtNum(v) };
  }
  function payoutDenominator(r) {
    if (!r) return null;
    const v = r.claim_count != null ? r.claim_count : r.claims != null ? r.claims : r.denominator != null ? r.denominator : r.n;
    return v == null ? null : Number(v);
  }
  /* 공시 원문 링크. 문자열은 주소, {u,f} 는 POST 로만 열리는 공시실(메리츠·동양·미래에셋·처브) 문서다. */
  function docUrl(doc) {
    const raw = typeof doc === "string" ? doc : (doc || {}).u;
    try { const x = new URL(raw, location.href); return /^https?:$/.test(x.protocol) ? x.href : ""; } catch (e) { return ""; }
  }
  /* 외부 사이트에서 보낸 다운로드 요청을 방화벽으로 막는 보험사(2026-12-22 한국 IP에서 확인).
     우회하지 않고 공시실의 상품명 검색 화면으로 보낸다. 누르면 상품명을 복사한다. */
  const SITE_ONLY = {
    "www.meritzfire.com": { name: "메리츠화재", url: "https://www.meritzfire.com/disclosure/product-announcement/product-list.do#!/01" }
  };
  function siteOnly(doc) {
    if (!doc || !doc.f) return null;
    const url = docUrl(doc);
    return (url && SITE_ONLY[new URL(url).hostname]) || null;
  }
  /* ==글== → 형광펜. 데이터(product_guides.json 등)에서 중요한 말에 표시해 둔다 */
  const hl = (s) => esc(s).replace(/==(.+?)==/g, '<mark class="hl">$1</mark>');

  /* 문서를 새 창 대신 이 사이트 안에서 연다(RULE #74-5).
     우리 저장소 파일·보관한 글자 원문과, 다른 사이트 안에서 열리도록 허용한 공시실(2026-12-22 응답 머리말 확인)만 해당한다.
     나머지는 상대 사이트가 막아 두어 새 창으로 연다. 휴대폰 브라우저는 틀 안에서 PDF를 못 넘겨 새 창이 낫다. */
  const EMBED_HOSTS = new Set(["www.lina.co.kr", "www.samsungfire.com", "www.idbins.com", "pub-20fe4e60828440bda576eb7483739b9a.r2.dev"]);
  function viewable(url) {
    const u = new URL(url, location.href);
    return u.origin === location.origin || (u.protocol === "https:" && EMBED_HOSTS.has(u.hostname));
  }
  function openDoc(url, title) {
    const back = document.activeElement;
    const el = document.createElement("div");
    el.className = "doc-view"; el.setAttribute("role", "dialog"); el.setAttribute("aria-modal", "true"); el.setAttribute("aria-label", title);
    el.innerHTML = `<div class="doc-view__box"><header><b>${esc(title)}</b><a class="btn-v3 btn-v3--ghost btn-v3--sm" href="${esc(url)}" target="_blank" rel="noopener">새 창 ↗</a><button class="btn-v3 btn-v3--sm" type="button">닫기</button></header><iframe src="${esc(url)}" title="${esc(title)}"></iframe></div>`;
    const close = () => { el.remove(); document.removeEventListener("keydown", key, true); document.documentElement.style.overflow = ""; if (back) back.focus(); };
    const key = (e) => {
      if (e.key === "Escape") { e.stopPropagation(); close(); return; }
      if (e.key !== "Tab") return;
      const f = [...el.querySelectorAll("a,button")], i = f.indexOf(document.activeElement);
      e.preventDefault(); f[(i + (e.shiftKey ? f.length - 1 : 1)) % f.length].focus();
    };
    el.addEventListener("click", (e) => { if (e.target === el || e.target.closest("button")) close(); });
    document.addEventListener("keydown", key, true);
    document.documentElement.style.overflow = "hidden";
    document.body.append(el);
    el.querySelector("button").focus();
  }
  document.addEventListener("click", (e) => {
    const a = e.target.closest && e.target.closest("a[data-view]");
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
    const text = /\.txt$/.test(new URL(a.href).pathname);
    if (!text && (navigator.pdfViewerEnabled === false || matchMedia("(pointer: coarse)").matches)) return;
    e.preventDefault();
    openDoc(a.href, a.dataset.view);
  });

  function docLink(doc, cls, inner, title) {
    const url = docUrl(doc);
    if (!url) return "";
    const site = siteOnly(doc);
    if (site) {
      const name = String(doc.f.orgFileName || "").replace(/(약관|사업방법서|요약서)\.pdf$/, "");
      return `<a class="${cls}" href="${esc(site.url)}" target="_blank" rel="noopener" data-copy-name="${esc(name)}" title="${esc(site.name)} 공시실에서 찾기 · 상품명 복사">${inner}</a>`;
    }
    const t = title ? ` title="${esc(title)}"` : "";
    if (doc && doc.f) return `<button type="button" class="${cls}" data-post-doc="${esc(JSON.stringify(doc))}"${t}>${inner}</button>`;
    const view = viewable(url) ? ` data-view="${esc(title || "공시 원문")}"` : "";
    return `<a class="${cls}" href="${esc(url)}" target="_blank" rel="noopener"${view}${t}>${inner}</a>`;
  }
  document.addEventListener("click", (e) => {
    const named = e.target.closest && e.target.closest("[data-copy-name]");
    if (named && navigator.clipboard) navigator.clipboard.writeText(named.dataset.copyName).catch(() => {});
    const btn = e.target.closest && e.target.closest("[data-post-doc]");
    if (!btn) return;
    const doc = JSON.parse(btn.dataset.postDoc), url = docUrl(doc);
    if (!url) return;
    const form = document.createElement("form");
    form.method = "POST"; form.action = url; form.target = "_blank"; form.rel = "noopener"; form.hidden = true;
    Object.entries(doc.f).forEach(([k, v]) => {
      const i = document.createElement("input");
      i.type = "hidden"; i.name = k; i.value = v; form.append(i);
    });
    document.body.append(form); form.submit(); form.remove();
  });

  
  const CHEV_SVG = '<svg class="m-filter-btn__chev" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>';

  /* 모바일(<=767px) 1줄 접힘 필터용 백드롭 바텀시트 선택기 */
  function openFilterSheet(cfg) {
    const { title = "필터 선택", options = [], selected = "", onSelect, trigger, searchable = false, layout = "list" } = cfg || {};
    const prevFocus = trigger || document.activeElement;
    document.querySelectorAll(".m-sheet-backdrop").forEach((el) => el.remove());

    const wrap = document.createElement("div");
    wrap.className = "m-sheet-backdrop";
    wrap.setAttribute("role", "dialog");
    wrap.setAttribute("aria-modal", "true");
    wrap.setAttribute("aria-label", title);

    const searchHtml = searchable
      ? '<div class="m-sheet__search"><input type="search" class="m-sheet__input" placeholder="검색..." aria-label="' + esc(title) + ' 검색" autocomplete="off"></div>'
      : "";

    wrap.innerHTML =
      '<div class="m-sheet">' +
        '<div class="m-sheet__handle" aria-hidden="true"></div>' +
        '<div class="m-sheet__head"><h3 class="m-sheet__title">' + esc(title) + '</h3><button type="button" class="m-sheet__close" aria-label="닫기">닫기</button></div>' +
        searchHtml +
        '<div class="m-sheet__body m-sheet__body--' + (layout === "grid" ? "grid" : "list") + '" role="listbox"></div>' +
      '</div>';

    const body = wrap.querySelector(".m-sheet__body");
    const renderOpts = (q) => {
      const needle = (q || "").trim().toLowerCase().replace(/\s+/g, "");
      const filtered = needle
        ? options.filter((o) => String(o.label || "").toLowerCase().replace(/\s+/g, "").includes(needle))
        : options;
      body.innerHTML = filtered.length
        ? filtered.map((o) => {
            const isOn = String(o.value) === String(selected);
            const inner = o.html != null ? o.html : '<span class="m-sheet__lbl">' + esc(o.label) + '</span>';
            const cnt = o.count != null && o.count !== "" ? '<span class="m-sheet__cnt">' + esc(String(o.count)) + '</span>' : "";
            return '<button type="button" class="m-sheet__opt' + (isOn ? " is-on" : "") + '" role="option" aria-selected="' + isOn + '" data-val="' + esc(String(o.value)) + '">' +
              '<span class="m-sheet__main">' + inner + '</span>' + cnt + '</button>';
          }).join("")
        : '<div class="m-sheet__empty">일치하는 항목이 없습니다</div>';
    };
    renderOpts("");

    const close = () => {
      wrap.remove();
      document.removeEventListener("keydown", onKey, true);
      document.documentElement.style.overflow = "";
      if (trigger) trigger.setAttribute("aria-expanded", "false");
      if (prevFocus && typeof prevFocus.focus === "function") prevFocus.focus();
    };
    const onKey = (e) => {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); }
    };

    wrap.addEventListener("click", (e) => {
      if (e.target === wrap || e.target.closest(".m-sheet__close")) { close(); return; }
      const opt = e.target.closest(".m-sheet__opt");
      if (opt) {
        const val = opt.dataset.val;
        close();
        if (typeof onSelect === "function") onSelect(val);
      }
    });
    const inp = wrap.querySelector(".m-sheet__input");
    if (inp) inp.addEventListener("input", () => renderOpts(inp.value));

    document.addEventListener("keydown", onKey, true);
    document.documentElement.style.overflow = "hidden";
    if (trigger) trigger.setAttribute("aria-expanded", "true");
    document.body.append(wrap);

    const active = body.querySelector(".m-sheet__opt.is-on");
    if (active) active.scrollIntoView({ block: "nearest" });
    (wrap.querySelector(".m-sheet__close") || wrap).focus();
  }

  function mFilterBtnHTML(id, label, active) {
    return '<button type="button" class="m-filter-btn' + (active ? " is-active" : "") + '" id="' + esc(id) + '" aria-haspopup="dialog" aria-expanded="false">' +
      '<span class="m-filter-btn__val">' + label + '</span>' + CHEV_SVG + '</button>';
  }

  window.LI = { hl, viewable, docLink, siteOnly, sampleGuard, payoutDenominator, errorHTML, $, $$, esc, fmtDate, fmtSaleDate, fmtNum, todayISO, fetchJSON, tip, icon, logoHTML, insBrand, brandFor, brandsReady, initHeader, lockPicker, productHref, ensureIndex, catLabel: (id) => catLabel(id), motion, rollNumbers, bindPull, skel, likeBtn, openFilterSheet, mFilterBtnHTML, CHEV_SVG };
})();

/* 서비스 워커 등록 — /insu/ 스코프. product/*.html 은 window.INSU_ROOT="../" 를 쓴다. */
(function () {
  if (!('serviceWorker' in navigator)) return;
  var base = window.INSU_ROOT || '';
  var go = function () { navigator.serviceWorker.register(base + 'sw.js').catch(function () {}); };
  if (document.readyState === 'complete') go(); else window.addEventListener('load', go);
})();
