/* LDS 날짜 선택 — 네이티브 <input type="date"> 대신 버튼(.lds-date-btn) + 커스텀 시트 (LDS §30-7 · 2026-12-19)
   · 원본 값은 숨긴 input(type="hidden")에 YYYY-MM-DD 로 둔다 — 기존 코드의 .value / change 이벤트가 그대로 동작한다.
   · 사용: LdsDatePick.attach(버튼, 숨긴 input, { max: () => 'YYYY-MM-DD', placeholder: '날짜 선택', title: '가입일 선택' })
*/
(function () {
  'use strict';
  var WEEK = ['일', '월', '화', '수', '목', '금', '토'];
  function pad(n) { return n < 10 ? '0' + n : '' + n; }
  function toISO(d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function parseISO(s) { var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || ''); return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null; }
  /* LDS §27 — 선택한 날짜도 2026.12.30 (수) 로 보인다(요일은 실제 날짜에서 계산) */
  function fmt(s) { var d = parseISO(s); return d ? d.getFullYear() + '.' + pad(d.getMonth() + 1) + '.' + pad(d.getDate()) + ' (' + WEEK[d.getDay()] + ')' : ''; }

  function attach(btn, input, opts) {
    if (!btn || !input) return null;
    opts = opts || {};
    var label = btn.querySelector('.lds-date-btn__v') || btn;
    function sync() {
      var v = input.value || '';
      label.textContent = v ? fmt(v) : (opts.placeholder || '날짜 선택');
      btn.classList.toggle('is-empty', !v);
    }
    var sheet = null, viewY = 0, viewM = 0;
    function maxISO() {
      if (typeof opts.max === 'function') return opts.max() || '';
      return opts.max || input.getAttribute('data-max') || '';
    }
    function close() {
      if (!sheet) return;
      var s = sheet; sheet = null;
      s.classList.remove('on');
      document.documentElement.classList.remove('lds-date-lock');
      setTimeout(function () { if (s.parentNode) s.parentNode.removeChild(s); }, 200);
      btn.setAttribute('aria-expanded', 'false');
    }
    function pick(iso) {
      input.value = iso || '';
      sync();
      try { input.dispatchEvent(new Event('change', { bubbles: true })); } catch (e) { /* 구형 */ }
      close();
    }
    function render() {
      if (!sheet) return;
      var chosen = input.value || '';
      var max = maxISO();
      var todayISO = toISO(new Date());
      var first = new Date(viewY, viewM, 1);
      var startDow = first.getDay();
      var daysInMonth = new Date(viewY, viewM + 1, 0).getDate();
      var cells = '';
      for (var i = 0; i < startDow; i++) cells += '<span class="lds-date__cell is-blank" aria-hidden="true"></span>';
      for (var d = 1; d <= daysInMonth; d++) {
        var iso = viewY + '-' + pad(viewM + 1) + '-' + pad(d);
        var dis = max && iso > max;
        var isSel = iso === chosen;
        cells += '<button type="button" class="lds-date__cell' + (isSel ? ' is-sel' : '') + (iso === todayISO ? ' is-today' : '') + '" role="gridcell" data-iso="' + iso + '"' + (dis ? ' disabled' : '') + ' aria-selected="' + isSel + '"' + (isSel ? ' aria-current="date"' : '') + ' tabindex="' + (isSel || (!chosen && d === 1) ? '0' : '-1') + '">' + d + '</button>';
      }
      sheet.querySelector('.lds-date__body').innerHTML =
        '<div class="lds-date__head">' +
          '<button type="button" class="lds-date__nav" data-nav="-1" aria-label="이전 달">‹</button>' +
          '<b class="lds-date__title" aria-live="polite">' + viewY + '년 ' + (viewM + 1) + '월</b>' +
          '<button type="button" class="lds-date__nav" data-nav="1" aria-label="다음 달">›</button>' +
        '</div>' +
        '<div class="lds-date__grid lds-date__dow" aria-hidden="true">' + WEEK.map(function (w, i) {
          return '<span' + (i === 0 ? ' class="sun"' : i === 6 ? ' class="sat"' : '') + '>' + w + '</span>';
        }).join('') + '</div>' +
        '<div class="lds-date__grid lds-date__cells" role="grid" aria-label="' + viewY + '년 ' + (viewM + 1) + '월">' + cells + '</div>' +
        '<div class="lds-date__foot">' +
          '<button type="button" class="lds-date__quick" data-quick="today">오늘</button>' +
          '<button type="button" class="lds-date__quick" data-quick="monthend">이번 달 말일</button>' +
          '<button type="button" class="lds-date__quick" data-quick="clear">지우기</button>' +
        '</div>';
    }
    function open() {
      if (sheet) return;
      var base = parseISO(input.value) || new Date();
      viewY = base.getFullYear(); viewM = base.getMonth();
      sheet = document.createElement('div');
      sheet.className = 'lds-date-sheet';
      sheet.innerHTML = '<div class="lds-date__scrim" data-close></div>' +
        '<div class="lds-date__panel" role="dialog" aria-modal="true" aria-label="' + (opts.title || '날짜 선택') + '">' +
          '<div class="lds-date__grip" aria-hidden="true"></div>' +
          '<div class="lds-date__body"></div>' +
          '<button type="button" class="lds-date__close" data-close aria-label="닫기">×</button>' +
        '</div>';
      document.body.appendChild(sheet);
      document.documentElement.classList.add('lds-date-lock');
      btn.setAttribute('aria-expanded', 'true');
      requestAnimationFrame(function () { if (sheet) sheet.classList.add('on'); });
      render();
      sheet.addEventListener('click', function (e) {
        var t = e.target;
        if (t.closest('[data-close]')) { close(); return; }
        var nav = t.closest('[data-nav]');
        if (nav) {
          viewM += Number(nav.getAttribute('data-nav'));
          if (viewM < 0) { viewM = 11; viewY--; } else if (viewM > 11) { viewM = 0; viewY++; }
          render();
          return;
        }
        var cell = t.closest('[data-iso]');
        if (cell && !cell.disabled) { pick(cell.getAttribute('data-iso')); return; }
        var q = t.closest('[data-quick]');
        if (q) {
          var now = new Date();
          var kind = q.getAttribute('data-quick');
          if (kind === 'today') pick(toISO(now));
          else if (kind === 'monthend') {
            var iso = toISO(new Date(now.getFullYear(), now.getMonth() + 1, 0));
            var mx = maxISO();
            if (mx && iso > mx) iso = mx;
            pick(iso);
          } else pick('');
        }
      });
      setTimeout(function () {
        var f = sheet && sheet.querySelector('.lds-date__cell.is-sel:not([disabled]), .lds-date__cell[tabindex="0"]:not([disabled]), .lds-date__cell:not([disabled])');
        if (f) f.focus({ preventScroll: true });
      }, 80);
    }
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && sheet) close(); });
    btn.addEventListener('click', function (e) { e.preventDefault(); if (sheet) close(); else open(); });
    sync();
    return { sync: sync, open: open, close: close };
  }

  window.LdsDatePick = { attach: attach, format: fmt, toISO: toISO };
})();
