/* 검색·필터 툴바 아래에 '조건 요약 한 줄'을 붙인다.
   원칙: 화면에 붙는 요소는 1~2줄 안에서 끝나야 한다. 툴바(검색·상태·보험사 칩 수 줄)는 붙이지 않고,
   스크롤해서 툴바가 위로 지나가면 현재 조건과 결과 수만 44px 한 줄로 보여 준다. 누르면 툴바로 돌아간다.
   레이아웃 이동이 없도록 높이 0 의 sticky 래퍼 안에서 막대를 절대 위치로 띄운다. */
(function () {
  "use strict";
  function init() {
    var bar = document.querySelector(".toolbar");
    if (!bar || bar.dataset.miniReady) return;
    bar.dataset.miniReady = "1";

    var wrap = document.createElement("div");
    wrap.className = "toolbar-mini";
    wrap.setAttribute("aria-hidden", "true");
    wrap.innerHTML =
      '<div class="toolbar-mini__bar"><div class="container">' +
      '<button type="button" class="toolbar-mini__btn" tabindex="-1" aria-label="검색·필터로 돌아가기">' +
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.6-3.6"/></svg>' +
      '<span class="toolbar-mini__sum">전체</span><span class="toolbar-mini__n"></span>' +
      '<span class="toolbar-mini__go">필터 ↑</span></button></div></div>';
    bar.insertAdjacentElement("afterend", wrap);
    var sum = wrap.querySelector(".toolbar-mini__sum");
    var cnt = wrap.querySelector(".toolbar-mini__n");
    var btn = wrap.querySelector("button");

    function text(el) { return (el.textContent || "").replace(/\s+/g, " ").replace(/\d[\d,]*$/, "").trim(); }
    function summary() {
      var parts = [];
      var q = bar.querySelector("#q");
      if (q && q.value.trim()) parts.push("“" + q.value.trim() + "”");
      bar.querySelectorAll(".seg button.is-on, .case-cats .is-on, .case-cats [aria-pressed='true'], .ins-chip.is-on, .info-only.is-on").forEach(function (b) {
        var t = b.classList.contains("info-only") ? "정보 있는 상품만" : text(b);
        if (t && !/전체/.test(t) && parts.indexOf(t) < 0) parts.push(t);
      });
      return parts.length ? parts.join(" · ") : "전체";
    }
    function put(el, v) { if (el.textContent !== v) el.textContent = v; } // 같은 값이면 쓰지 않는다 — 불필요한 DOM 변경 방지
    function refresh() {
      put(sum, summary());
      var m = document.getElementById("resultMeta");
      put(cnt, m ? (m.textContent || "").replace(/\s+/g, " ").trim().split(" · ")[0] : "");
    }

    var on = false;
    function set(v) {
      if (v === on) return;
      on = v;
      wrap.classList.toggle("is-on", v);
      btn.tabIndex = v ? 0 : -1;
      wrap.setAttribute("aria-hidden", v ? "false" : "true");
      if (v) refresh();
    }
    var head = document.querySelector(".site-header");
    var hh = head ? head.getBoundingClientRect().height : 0;
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (es) {
        var e = es[es.length - 1];
        set(!e.isIntersecting && e.boundingClientRect.bottom < hh + 1);
      }, { rootMargin: "-" + Math.round(hh) + "px 0px 0px 0px", threshold: 0 }).observe(bar);
    }
    // 감시 대상은 조건이 바뀌는 곳(툴바)과 결과 수(#resultMeta)뿐이다.
    // 문서 전체를 감시하면 요약 바가 자기 텍스트를 바꿀 때마다 스스로 다시 깨어 초당 60회 갱신이 이어진다.
    var pend = false;
    var mo = new MutationObserver(function () {
      if (!on || pend) return; pend = true;
      requestAnimationFrame(function () { pend = false; refresh(); });
    });
    mo.observe(bar, { subtree: true, childList: true, attributes: true, attributeFilter: ["class", "aria-pressed"] });
    var meta = document.getElementById("resultMeta");
    if (meta) mo.observe(meta, { subtree: true, childList: true, characterData: true });
    bar.addEventListener("input", function () { if (on) refresh(); });
    btn.addEventListener("click", function () {
      var y = bar.getBoundingClientRect().top + window.scrollY - hh;
      window.scrollTo({ top: Math.max(0, y), behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
  // 툴바는 페이지 스크립트가 비동기로 그리는 경우가 있어 한 번 더 시도한다.
  window.addEventListener("load", function () { setTimeout(init, 300); });
})();
