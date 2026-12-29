#!/usr/bin/env node
/* 렛츠 서비스 배포 전 핵심 동작 스모크 — Playwright.
 *
 * 정적 페이지 로드만 보는 검사로는 놓치는 것을 잡는다.
 *   ① 지도 화면이 빈 화면(카카오 SDK async → LatLng is not a constructor)
 *   ② ?q= 검색어가 목록에 적용되지 않음
 *   ③ 헤더에 같은 기능이 두 번(검색 2개·계정 2개)
 *   ④ 상세 공유 메타(og:title)가 상품 값이 아님
 *   ⑤ 라이트 강제가 깨져 다크로 넘어가거나 구분선 토큰이 어긋남
 *   ⑥ 첫 카드/목록이 그려지지 않음
 *
 * 사용
 *   node tools/lds-smoke.mjs                                  # 전체
 *   node tools/lds-smoke.mjs --only cctv,law,cart             # 일부만
 *   node tools/lds-smoke.mjs --base https://pyw31337.github.io
 *   node tools/lds-smoke.mjs --cart-hub https://letscart.pages.dev --cart-month-sum 330040 --cart-month-count 9
 *
 * 환경
 *   PLAYWRIGHT      playwright 모듈 경로(없으면 require('playwright'))
 *   CHROME_PATH     크로미움 실행 파일(없으면 playwright 기본)
 *   LDS_SMOKE_OUT   결과 폴더(기본 reports/)
 *
 * 종료 코드 0 = 모두 통과, 1 = 실패 있음.
 */
import fs from 'node:fs';
import path from 'node:path';

function arg(name, def = '') {
  const i = process.argv.indexOf(`--${name}`);
  return i > -1 && process.argv[i + 1] && !process.argv[i + 1].startsWith('--') ? process.argv[i + 1] : def;
}
const BASE = arg('base', 'https://pyw31337.github.io').replace(/\/$/, '');
const ONLY = arg('only', '').split(',').map((s) => s.trim()).filter(Boolean);
const OUT_DIR = arg('out', process.env.LDS_SMOKE_OUT || 'reports');
const CART_HUB = arg('cart-hub', 'https://letscart.pages.dev');
const CART_SUM = arg('cart-month-sum', '');
const CART_COUNT = arg('cart-month-count', '');
const HEADFUL = process.argv.includes('--headed');
/* Cloudflare Access 뒤의 개인 허브는 세션 쿠키가 있어야 열린다. CI 에서는 시크릿의 쿠키를 넘긴다.
   쿠키가 없고 Access 로그인 화면이 오면 '실패'가 아니라 '건너뜀'으로 남긴다. */
const CART_COOKIE = arg('cart-cookie', process.env.CART_ACCESS_COOKIE || '');

let chromium;
try {
  ({ chromium } = await import(process.env.PLAYWRIGHT || 'playwright'));
} catch (e) {
  console.error('playwright 를 불러오지 못했습니다. PLAYWRIGHT 환경변수로 모듈 경로를 지정하세요.');
  console.error(String(e && e.message));
  process.exit(2);
}

const today = new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10);
const shotDir = path.join(OUT_DIR, `lds-smoke-${today}`);
const jsonPath = path.join(OUT_DIR, `lds-smoke-${today}.json`);

/* ── 검사 정의. 각 검사는 { ok, detail } 를 돌려준다. */
/* 렛츠카트 헤더 읽기 — page.evaluate 로 넘기므로 바깥 변수를 참조하지 않는다. */
function cartRead() {
  const vis = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const heads = [...document.querySelectorAll('header')];
  const head = heads.filter(vis)[0] || document.body;
  const items = [...head.querySelectorAll('button, a, [role="button"]')].filter(vis).map((el) => ({
    name: (el.getAttribute('aria-label') || el.innerText || el.title || '').replace(/\s+/g, ' ').trim(),
  }));
  // 로그인 전에는 계정 진입 버튼이 없고 본문에 통합 로그인 안내가 뜬다(2026-12-13 개편).
  const loginCta = [...document.querySelectorAll('main button, main a, #main button, #main a')].filter(vis)
    .filter((el) => /^(통합 로그인|로그인)$/.test((el.getAttribute('aria-label') || el.innerText || '').replace(/\s+/g, ' ').trim())).length;
  return {
    headerCount: heads.length,
    search: items.filter((x) => /검색/.test(x.name)),
    account: items.filter((x) => /^(나|로그인|마이페이지|계정)/.test(x.name) || /계정/.test(x.name)),
    month: (document.querySelector('#monthBox')?.innerText || '').replace(/\s+/g, ' ').trim(),
    loginCta,
    loginWall: /cloudflare|access|로그인 필요|Sign in/i.test(document.title + ' ' + document.body.innerText.slice(0, 200)),
  };
}

const CHECKS = {
  cctv: {
    label: '렛츠뷰 · 지도 CCTV (카카오 SDK async 회귀)',
    async run(page) {
      // 2026-12-18 렛츠뷰(cctv 1d5dbcd)가 카카오 SDK 를 비동기(autoload=false)로 붙인 뒤,
      // 지도 탭을 누르고 5초 고정 대기로 판정하면 GitHub 러너에서 SDK 가 아직 오기 전에 FAIL 이 났다.
      // ?mode=map 으로 바로 지도 화면을 열고, 지도 컨테이너와 LatLng 이 준비될 때까지 기다린다(최대 30초).
      const kakaoNet = [];
      const brief = (u) => String(u).replace(/appkey=[^&]+/, 'appkey=…').slice(0, 110);
      page.on('request', (req) => { if (/kakao|daum/i.test(req.url())) kakaoNet.push(`req ${brief(req.url())}`); });
      page.on('response', (res) => { if (/kakao|daum/i.test(res.url())) kakaoNet.push(`res ${res.status()} ${brief(res.url())}`); });
      page.on('requestfailed', (req) => { if (/kakao|daum/i.test(req.url())) kakaoNet.push(`fail ${brief(req.url())} ${req.failure()?.errorText || ''}`); });
      await page.goto(`${BASE}/cctv/?mode=map`, { waitUntil: 'domcontentloaded', timeout: 60000 });
      let ready = true;
      try {
        await page.waitForFunction(() => {
          const el = document.querySelector('#kakao-map');
          return !!el && el.children.length > 0
            && typeof window.kakao !== 'undefined' && !!window.kakao.maps
            && typeof window.kakao.maps.LatLng === 'function';
        }, null, { timeout: 30000, polling: 250 });
      } catch (e) {
        ready = false;
      }
      const r = await page.evaluate(() => {
        const el = document.querySelector('#kakao-map');
        return {
          kids: el ? el.children.length : -1,
          hasKakao: typeof window.kakao !== 'undefined' && !!window.kakao.maps,
          latlng: typeof window.kakao?.maps?.LatLng === 'function',
          scripts: [...document.querySelectorAll('script[src]')].filter((s) => /kakao|daum/i.test(s.src)).length,
          text: (document.body.innerText || '').replace(/\s+/g, ' ').slice(0, 120),
        };
      });
      let probe = '';
      if (!ready) {
        probe = await page.evaluate(async () => {
          const t0 = performance.now();
          const ctl = new AbortController();
          const timer = setTimeout(() => ctl.abort(), 8000);
          try {
            await fetch('https://dapi.kakao.com/favicon.ico', { mode: 'no-cors', cache: 'no-store', signal: ctl.signal });
            return `직접 fetch 성공 ${Math.round(performance.now() - t0)}ms`;
          } catch (e) {
            return `직접 fetch 실패 ${String(e && e.name).slice(0, 40)} ${Math.round(performance.now() - t0)}ms`;
          } finally { clearTimeout(timer); }
        }).catch((e) => `probe 오류 ${String(e && e.message).slice(0, 60)}`);
      }
      return {
        ok: r.kids > 0 && r.latlng,
        detail: `#kakao-map 자식 ${r.kids}개 · kakao.maps ${r.hasKakao ? '있음' : '없음'} · LatLng ${r.latlng ? 'function' : '없음/생성자 아님'}`
          + (ready ? '' : ` · 30초 기다려도 미준비 · 카카오 script ${r.scripts}개 · 요청 ${kakaoNet.length}건${kakaoNet.length ? `(${kakaoNet.slice(0, 3).join(' ; ')})` : ''} · ${probe}`),
        extra: { net: kakaoNet.slice(0, 10), scripts: r.scripts },
      };
    },
  },

  law: {
    label: '렛츠로 · cases.html?q= (검색어가 목록에 적용)',
    async run(page) {
      await page.goto(`${BASE}/law/cases.html?q=${encodeURIComponent('음주운전')}`, { waitUntil: 'domcontentloaded', timeout: 60000 });
      await page.waitForTimeout(4000);
      const r = await page.evaluate(() => {
        const t = (document.body.innerText || '').replace(/\s+/g, ' ');
        const m = t.match(/([\d,]+)\s*건\s*중\s*([\d,]+)\s*건/);
        return { total: m ? Number(m[1].replace(/,/g, '')) : null, shown: m ? Number(m[2].replace(/,/g, '')) : null, text: t.slice(0, 80) };
      });
      const all = 2454; // 전체 목록 기준
      return {
        ok: r.total !== null && r.total !== all && r.shown > 0,
        detail: r.total === null ? '목록 건수 문구를 찾지 못했습니다' : `검색 결과 ${r.total}건 중 ${r.shown}건 표시 (전체 ${all}건과 다름 ${r.total !== all ? 'O' : 'X'})`,
      };
    },
  },

  cart: {
    label: '렛츠카트 내 것 · 헤더 중복 0 · 이번 달 지출',
    async run(page) {
      // 2026-12-13 렛츠 시리즈 통합으로 개인 허브가 /hub/ → /me/ 로 옮겼다.
      // GitHub Pages 미러의 /cart/hub/ 는 이제 '내 것'으로 보내는 안내 껍데기라 검사할 헤더가 없다.
      await page.goto(CART_HUB, { waitUntil: 'domcontentloaded', timeout: 60000 });
      await page.waitForTimeout(4500);
      let h = await page.evaluate(cartRead);
      const problems = [];
      let note = '';
      if (h.loginWall && !CART_COOKIE) {
        // Access 로그인 화면을 만났으면 공개 미러(/cart/me/)에서 헤더(SDK 통합 바)만 검사한다
        await page.goto(`${BASE}/cart/me/`, { waitUntil: 'domcontentloaded', timeout: 60000 }).catch(() => {});
        await page.waitForTimeout(3500);
        h = await page.evaluate(cartRead);
        note = ' · 이번 달 금액은 Access 세션(--cart-cookie)이 있어야 확인합니다';
      }
      if (h.loginWall) problems.push('Cloudflare Access 로그인 화면(쿠키를 넘겼는데도 막힘)');
      if (h.headerCount !== 1) problems.push(`헤더 ${h.headerCount}개`);
      if (h.search.length !== 1) problems.push(`검색 버튼 ${h.search.length}개`);
      if (h.account.length > 1) problems.push(`계정 진입 ${h.account.length}개`);
      if (h.account.length === 0 && h.loginCta === 0) problems.push('계정 진입도 로그인 안내도 없음');
      if (h.account.length === 0 && h.loginCta > 0 && !note) note = ' · 로그인 전 공개 화면이라 계정 진입 대신 로그인 안내를 확인';
      if ((CART_SUM || CART_COUNT) && h.month) {
        const num = (s) => (s || '').replace(/[^\d]/g, '');
        if (CART_SUM && !h.month.includes(Number(CART_SUM).toLocaleString('ko-KR'))) problems.push(`이번 달 금액이 ${Number(CART_SUM).toLocaleString('ko-KR')}원과 다름`);
        if (CART_COUNT && !num(h.month).includes(String(CART_COUNT))) problems.push(`이번 달 주문 건이 ${CART_COUNT}건과 다름`);
      }
      return {
        ok: problems.length === 0,
        detail: (problems.length
          ? problems.join(' · ')
          : `헤더 1개 · 검색 1개 · 계정 ${h.account.length}개${h.loginCta ? ` · 로그인 안내 ${h.loginCta}` : ''} · 카드 "${(h.month || '—').slice(0, 60)}"`) + note,
        extra: { search: h.search.map((x) => x.name), account: h.account.map((x) => x.name), loginCta: h.loginCta },
      };
    },
  },

  insu: {
    label: '렛츠인슈 · 상품 상세 공유 메타(og:title)',
    async run(page) {
      const id = arg('insu-id', '0011627821dde7');
      await page.goto(`${BASE}/insu/product.html?id=${encodeURIComponent(id)}`, { waitUntil: 'domcontentloaded', timeout: 60000 });
      await page.waitForTimeout(3500);
      const r = await page.evaluate(() => ({
        url: location.pathname + location.search,
        og: (document.querySelector('meta[property="og:title"]') || {}).content || '',
        ogUrl: (document.querySelector('meta[property="og:url"]') || {}).content || '',
        title: document.title,
        h1: (document.querySelector('h1') || {}).textContent?.trim() || '',
      }));
      const ok = /메디플러스/.test(r.og) && /\/product\//.test(r.ogUrl) && !/^상품 상세/.test(r.og);
      return { ok, detail: `og:title "${r.og}" · og:url ${r.ogUrl} · h1 "${r.h1.slice(0, 30)}" · 최종 ${r.url}` };
    },
  },

  asset: {
    label: '렛츠에셋 · v3-C 100% 라이트 강제 · 구분선',
    async run(page) {
      // 2026-12-28 v3-C 리뉴얼(#130)으로 렛츠에셋은 '100% 라이트'가 확정됐다(사용자 선택 — 다크 테마는 없어졌다).
      // 홈 셸은 .v3c-page, 카드는 .icard·.gst·.dock·.mapcard, 구분선은 --line 토큰(tone-c #E7EBF1)이다.
      // OS 가 다크 선호여도 통합 로그인 SDK 가 라이트로 고정하므로, 다크 선호에서 흰 바탕·어두운 글자·라이트 구분선이 유지되는지 본다.
      await page.emulateMedia({ colorScheme: 'dark' });
      await page.goto(`${BASE}/asset/`, { waitUntil: 'domcontentloaded', timeout: 60000 });
      await page.waitForSelector('.v3c-page .dock, .v3c-page .icard, .v3c-page .gst', { timeout: 40000 }).catch(() => {});
      await page.waitForTimeout(800);
      const r = await page.evaluate(() => {
        const rgbOf = (c) => (String(c).match(/\d+/g) || []).slice(0, 3).map(Number);
        const root = document.documentElement;
        const body = document.body;
        const bs = getComputedStyle(body);
        // 구분선은 --line 을 쓰는 카드(.dock·.gst·.mapcard)에서 본다. .icard 첫 두 개는 border-top 2px var(--ink) 라 지표에서 뺀다.
        const cands = [
          ['.dock', document.querySelector('.v3c-page .dock')],
          ['.gst', document.querySelector('.v3c-page .gst')],
          ['.mapcard', document.querySelector('.v3c-page .mapcard')],
        ];
        const hit = cands.find(([, el]) => el && parseFloat(getComputedStyle(el).borderTopWidth) > 0);
        const sel = hit ? hit[0] : '없음';
        const el = hit ? hit[1] : null;
        const s = el ? getComputedStyle(el) : null;
        const tok = el ? getComputedStyle(el).getPropertyValue('--line').trim() : '';
        const hex = /^#([0-9a-f]{6})$/i.exec(tok);
        const tokRgb = hex ? [0, 2, 4].map((i) => parseInt(hex[1].slice(i, i + 2), 16)) : [];
        return {
          sel,
          theme: root.getAttribute('data-lets-theme') || '',
          rootScheme: getComputedStyle(root).colorScheme || '',
          bodyBg: bs.backgroundColor, bodyBgRgb: rgbOf(bs.backgroundColor),
          bodyInk: bs.color, bodyInkRgb: rgbOf(bs.color),
          borderTop: s ? `${s.borderTopWidth} ${s.borderTopColor}` : '',
          borderRgb: s ? rgbOf(s.borderTopColor) : [],
          tok, tokRgb,
          cardBg: s ? s.backgroundColor : '', cardBgRgb: s ? rgbOf(s.backgroundColor) : [],
          page: !!document.querySelector('.v3c-page'),
        };
      });
      const avg = (a) => (a.length === 3 ? (a[0] + a[1] + a[2]) / 3 : NaN);
      const bgLight = avg(r.bodyBgRgb) > 200;
      const inkDark = avg(r.bodyInkRgb) < 100;
      const cardLight = avg(r.cardBgRgb) > 200;
      const lineMatch = r.tokRgb.length === 3 && r.borderRgb.length === 3 && r.borderRgb.every((v, i) => v === r.tokRgb[i]);
      const borderOk = r.borderRgb.length === 3 && (lineMatch || (avg(r.borderRgb) > 150 && avg(r.borderRgb) < 250));
      const ok = r.page && r.sel !== '없음' && bgLight && inkDark && cardLight && borderOk;
      return {
        ok,
        detail: `body bg ${r.bodyBg} · 글자 ${r.bodyInk} · ${r.sel} border-top ${r.borderTop} (--line ${r.tok || '없음'}${lineMatch ? ' 토큰과 일치' : ''}) · 카드 bg ${r.cardBg}`
          + ` · data-lets-theme ${r.theme || '없음'} · color-scheme ${r.rootScheme}`
          + (bgLight ? '' : ' — 어두운 바탕(라이트 강제 깨짐)')
          + (inkDark ? '' : ' — 밝은 글자(가독성 위험)')
          + (cardLight ? '' : ' — 밝지 않은 카드')
          + (borderOk ? '' : ' — 구분선이 --line 토큰과 다르거나 없음'),
      };
    },
  },

  music: {
    label: '렛츠뮤직 · 첫 목록',
    async run(page) {
      // 2026-12-24 v6 홈 개편으로 목록이 <article> 카드에서 .tr6(곡 행)·.ab6(앨범 카드)로 바뀌었다.
      // 카탈로그를 불러와 그린 뒤에야 목록이 생기므로(로딩 중에는 .sk6 뼈대만) 목록이나 실패 안내가 뜰 때까지 기다린다.
      await page.goto(`${BASE}/music/`, { waitUntil: 'domcontentloaded', timeout: 60000 });
      let ready = true;
      try {
        await page.waitForSelector('#v6 .tr6, #v6 .row6:not(.sk6) .ab6, #v6 .em6', { timeout: 30000 });
      } catch (e) {
        ready = false;
      }
      const r = await page.evaluate(() => {
        const root = document.querySelector('#v6');
        const tr = root ? root.querySelectorAll('.tr6').length : 0;
        const ab = root ? [...root.querySelectorAll('.ab6')].filter((el) => !el.closest('.sk6')).length : 0;
        return {
          hasRoot: !!root,
          tr,
          ab,
          sk: root ? root.querySelectorAll('.sk6').length : 0,
          fail: (root && root.querySelector('.em6') ? root.querySelector('.em6').innerText : '').replace(/\s+/g, ' ').trim(),
          text: (document.body.innerText || '').replace(/\s+/g, ' ').slice(0, 100),
        };
      });
      const n = r.tr + r.ab;
      return {
        ok: r.hasRoot && n >= 3 && !r.fail,
        detail: `곡 행(.tr6) ${r.tr}개 · 앨범 카드(.ab6) ${r.ab}개 (최소 3)`
          + (r.fail ? ` · 안내 "${r.fail.slice(0, 80)}"` : '')
          + (!ready ? ` · 30초 기다려도 목록 없음 · 뼈대 ${r.sk}개 · 화면 "${r.text}"` : ''),
      };
    },
  },
  art: { label: '렛츠아트 · 첫 카드', sel: 'li, a[href*="artwork"], img', min: 3 },
  people: { label: '렛츠피플 · 첫 목록', sel: '[class*="item"], article, li', min: 5 },
  news: { label: '렛츠뉴스 · 첫 기사', sel: 'article, li, a[href*="story"], a[href*="news"]', min: 3 },
};
for (const [k, v] of Object.entries(CHECKS)) {
  if (v.sel && !v.run) {
    CHECKS[k] = {
      label: v.label,
      async run(page) {
        await page.goto(`${BASE}/${k}/`, { waitUntil: 'domcontentloaded', timeout: 60000 });
        await page.waitForTimeout(4000);
        const n = await page.evaluate((sel) => document.querySelectorAll(sel).length, v.sel);
        return { ok: n >= v.min, detail: `"${v.sel}" ${n}개 (최소 ${v.min})` };
      },
    };
  }
}

/* ── 실행 */
const names = (ONLY.length ? ONLY : Object.keys(CHECKS)).filter((n) => CHECKS[n]);
const browser = await chromium.launch({
  headless: !HEADFUL,
  executablePath: process.env.CHROME_PATH || undefined,
  args: ['--no-sandbox'],
});
const results = [];
for (const name of names) {
  const def = CHECKS[name];
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: 'ko-KR', timezoneId: 'Asia/Seoul' });
  if (name === 'cart' && CART_COOKIE) {
    const cookieDomain = new URL(CART_HUB).hostname;
    const pairs = CART_COOKIE.split(';').map((c) => c.trim()).filter(Boolean).map((c) => {
      const i = c.indexOf('=');
      return { name: c.slice(0, i), value: c.slice(i + 1), domain: cookieDomain, path: '/' };
    });
    if (pairs.length) await ctx.addCookies(pairs);
  }
  let page = await ctx.newPage();
  const consoleErrors = [];
  page.on('pageerror', (e) => consoleErrors.push(String(e).slice(0, 200)));
  page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text().slice(0, 200)); });
  const started = Date.now();
  let out;
  const runOnce = async (pg) => {
    try {
      return await def.run(pg);
    } catch (e) {
      return { ok: false, detail: `예외: ${String(e && e.message).slice(0, 200)}` };
    }
  };
  out = await runOnce(page);
  if (!out.ok && !out.skipped) {
    // 외부 지도 SDK·원격 데이터가 CI 에서 가끔 늦는 일시 실패를 걸러낸다: 새 페이지에서 한 번만 다시 확인
    const first = out.detail;
    await page.close().catch(() => {});
    consoleErrors.length = 0;
    const page2 = await ctx.newPage();
    page2.on('pageerror', (e) => consoleErrors.push(String(e).slice(0, 200)));
    page2.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text().slice(0, 200)); });
    out = await runOnce(page2);
    if (!out.ok) out.detail = `${out.detail} (1차: ${String(first).slice(0, 120)})`;
    else out.detail = `${out.detail} (1차 실패 후 재확인 통과)`;
    page = page2;
  }
  const ms = Date.now() - started;
  let shot = '';
  if (!out.ok) {
    fs.mkdirSync(shotDir, { recursive: true });
    shot = path.join(shotDir, `${name}.png`);
    await page.screenshot({ path: shot, fullPage: false }).catch(() => {});
  }
  results.push({ name, label: def.label, ok: out.ok, skipped: !!out.skipped, detail: out.detail, extra: out.extra, consoleErrors: consoleErrors.slice(0, 5), screenshot: shot, ms });
  console.log(`${out.ok ? (out.skipped ? 'SKIP' : 'PASS') : 'FAIL'}  ${name.padEnd(7)} ${def.label}\n        ${out.detail}${consoleErrors.length ? `\n        콘솔 오류 ${consoleErrors.length}: ${consoleErrors[0]}` : ''}`);
  await ctx.close();
}
await browser.close();

const failed = results.filter((r) => !r.ok);
const skipped = results.filter((r) => r.skipped).length;
fs.mkdirSync(OUT_DIR, { recursive: true });
fs.writeFileSync(jsonPath, JSON.stringify({
  at: new Date().toISOString(),
  base: BASE,
  cartHub: CART_HUB,
  passed: results.length - failed.length - skipped,
  skipped,
  failed: failed.length,
  results,
}, null, 1) + '\n');
console.log(`\n${results.length - failed.length - skipped}/${results.length} 통과${skipped ? ` · 건너뜀 ${skipped}` : ''} · 결과 ${jsonPath}${failed.length ? ` · 스크린샷 ${shotDir}` : ''}`);
process.exit(failed.length ? 1 : 0);
