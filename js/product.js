(function () {
  const { $, $$, esc, fmtDate, fmtSaleDate, fmtNum, fetchJSON, tip, icon, logoHTML, insBrand, hl, initHeader } = window.LI;
  initHeader("products");
  const app = $("#app");
  // product/<k>.html(정적 페이지, 한 단계 아래)에서는 window.INSU_ROOT="../" 로 사이트 루트를 가리킨다
  const ROOT = window.INSU_ROOT || "";
  const params = new URLSearchParams(location.search);
  const key = window.INSU_PRODUCT_KEY || params.get("k") || params.get("id") || "";
  const DOC_LABEL = { t: "약관", m: "사업방법서", s: "상품요약서", p: "상품설명서" };
  const DOC_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M14 3H6v18h12V7l-4-4Z"/><path d="M14 3v4h4"/></svg>';
  const state = { detail: null, meta: null, cat: null, peers: [], showAllPeriods: false, picked: new Set(), caseCount: null, caseCat: "", cov: null, covUrl: "", covQuery: "", covOnly: false, sum: null, joinDate: "", joinMatch: null };
  const CASE_CAT = {
    indemnity_health: "실손", cancer: "암·진단비", critical_illness: "암·진단비", brain_heart: "암·진단비",
    dementia_care: "간병·치매", auto: "자동차", auto_driver: "자동차", fire_property: "화재·배상책임",
    civil_liability: "화재·배상책임", life_term: "종신·연금", annuity_saving: "종신·연금",
    comprehensive_health: "상해·질병", injury: "상해·질병", child_fetal: "상해·질병",
  };
  const todayISO = window.LI.todayISO;

  /* 보종 확인 다이얼로그 — 네이티브 window.confirm() 대체 (2026-12-11).
     products.html의 askClearBasket과 같은 동작: confirm()은 자동화·일부 인앱 브라우저에서
     자동 닫혀 "취소"로 처리돼, 다른 보종 상품 담기가 아무 피드백 없이 실패했다.
     이 파일만으로 동작해야 한다(정적 셸 3,004개는 이 JS를 ?v=로만 받으므로, 공용 CSS나
     셸 템플릿을 건드리지 않고 필요한 CSS를 스스로 주입한다). "비우고 담기"만 true를
     돌려주고, 취소·닫기(×)·바깥 클릭·Esc는 모두 false이다. 포커스는 안전한 기본값인 취소 버튼에 둔다. */
  const PICK_CONFIRM_CSS = ".pick-confirm{position:fixed;inset:0;z-index:200;display:none;background:var(--lds-scrim,rgba(17,24,39,.38));-webkit-backdrop-filter:blur(var(--lds-scrim-blur,2px));backdrop-filter:blur(var(--lds-scrim-blur,2px));padding:12vh 20px 20px}.pick-confirm.is-open{display:block}.pick-confirm__panel{width:min(420px,100%);margin:0 auto;background:var(--surface);border:1px solid var(--line);border-radius:16px;box-shadow:var(--shadow-3);padding:20px}.pick-confirm__head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}.pick-confirm__title{font-size:16px;font-weight:700;letter-spacing:-.01em}.pick-confirm__body{margin:10px 0 0;font-size:13.5px;line-height:1.6;color:var(--ink-2)}.pick-confirm__actions{display:flex;gap:8px;margin-top:18px}.pick-confirm__actions .btn-v3{flex:1 1 auto}.pick-confirm__x{flex:none;width:32px;height:32px;border:0;background:transparent;color:var(--ink-3);font-size:16px;line-height:1;cursor:pointer;border-radius:8px}.pick-confirm__x:hover{background:var(--muted);color:var(--ink)}.pick-confirm__x:focus-visible{outline:none;box-shadow:0 0 0 2px var(--surface),0 0 0 4px var(--accent)}";
  function askClearBasket(cur) {
    return new Promise((resolve) => {
      if (!document.getElementById("pickConfirmStyle")) {
        const st = document.createElement("style");
        st.id = "pickConfirmStyle";
        st.textContent = PICK_CONFIRM_CSS;
        document.head.appendChild(st);
      }
      let el = document.getElementById("pickConfirm");
      if (!el) {
        el = document.createElement("div");
        el.className = "pick-confirm lds-bd";
        el.id = "pickConfirm";
        el.innerHTML = `<div class="pick-confirm__panel" role="dialog" aria-modal="true" aria-labelledby="pickConfirmTitle">
          <div class="pick-confirm__head"><b class="pick-confirm__title" id="pickConfirmTitle">비교함을 비우고 담을까요?</b><button type="button" class="pick-confirm__x" data-pc="cancel" aria-label="닫기">✕</button></div>
          <p class="pick-confirm__body"></p>
          <div class="pick-confirm__actions"><button type="button" class="btn-v3" data-pc="yes">비우고 담기</button><button type="button" class="btn-v3 btn-v3--ghost" data-pc="cancel">취소</button></div>
        </div>`;
        document.body.appendChild(el);
      }
      el.querySelector(".pick-confirm__body").textContent = `비교함에는 ${cur} 상품이 담겨 있습니다. 다른 보종의 상품을 담으면 기존에 담은 상품이 비워집니다.`;
      let done = false;
      const close = (ok) => {
        if (done) return;
        done = true;
        el.classList.remove("is-open");
        document.removeEventListener("keydown", onKey, true);
        resolve(ok);
      };
      const onKey = (e) => {
        if (e.key === "Escape") { e.stopPropagation(); close(false); return; }
        if (e.key !== "Tab") return;
        const f = [...el.querySelectorAll("button")].filter((b) => !b.disabled);
        if (!f.length) return;
        const i = f.indexOf(document.activeElement);
        if (e.shiftKey && (i <= 0)) { e.preventDefault(); f[f.length - 1].focus(); }
        else if (!e.shiftKey && (i === f.length - 1 || i === -1)) { e.preventDefault(); f[0].focus(); }
      };
      el.onclick = (e) => { if (e.target === el) close(false); };
      el.querySelectorAll("[data-pc]").forEach((b) => { b.onclick = () => close(b.dataset.pc === "yes"); });
      document.addEventListener("keydown", onKey, true);
      el.classList.add("is-open");
      const cancelBtn = el.querySelector('[data-pc="cancel"].btn-v3');
      if (cancelBtn) cancelBtn.focus();
    });
  }

  function ageText(age, note) {
    if (!age || !age.length) return note || "미확보";
    if (!age[1]) return `만 ${age[0]}세 이상${note ? ` (${note})` : ""}`;
    return `만 ${age[0]}~${age[1]}세`;
  }
  function startText(v) {
    if (!v) return "";
    const d = String(v).slice(0, 10);
    return d > window.LI.todayISO ? `${fmtDate(d)} 판매 예정` : `${fmtDate(d)} 개시`;
  }
  function docCount(d) { return d.dc.t + d.dc.m + d.dc.s; }
  function latestDoc(d, kind) {
    for (const v of d.versions) {
      const arr = (v.docs || {})[kind];
      if (arr && arr.length) return { url: arr[0], period: v };
    }
    return null;
  }
  function periodLabel(v) {
    if (!v.s) return "판매기간 미상";
    if (!v.e || v.e.startsWith("9999")) return `${fmtSaleDate(v.s)} ~ 현재`;
    return `${fmtSaleDate(v.s)} ~ ${fmtSaleDate(v.e)}`;
  }
  function statusBadge(st) {
    return st === "판매중" ? '<span class="badge-v3 badge-v3--on"><span class="dot-live"></span>판매중</span>'
      : `<span class="badge-v3 badge-v3--off">${esc(st || "상태 미상")}</span>`;
  }
  function covTextHTML(s) {
    return esc(s || "").replace(/\s*※\s*/g, "<br>※ ").replace(/\s+(?=\d+종\s*:)/g, "<br>").replace(/\s+(?=\d+\.\s)/g, "<br>");
  }
  function parasHTML(paras, cls = "", id = "") {
    if (!paras || !paras.length) return "";
    return `<div class="pd-prose ${cls}"${id ? ` id="${id}"` : ""}>${paras.map((x) => `<p>${esc(x)}</p>`).join("")}</div>`;
  }
  function docDownloadBar(d, lT, lM, lS) {
    // 직접 받아 저장해 둔 PDF가 있으면 공시실로 보내지 않고 그것을 연다
    const own = (d.summary_docs || []).filter((x) => x.pdf);
    const saved = (label, v) => { const x = own.find((o) => o.kind === label); return x ? { pdf: x.pdf, date: x.date, title: x.title } : v; };
    lT = saved("약관", lT); lS = saved("상품요약서", lS);
    const items = [
      ["t", "약관", lT],
      ["m", "사업방법서", lM],
      ["s", "상품요약서", lS],
    ].filter(([, , v]) => v && (v.url || v.pdf));
    if (!items.length) return "";
    const site = items.map(([, , v]) => !v.pdf && window.LI.siteOnly(v.url)).find(Boolean);
    const lead = site ? `${site.name}는 파일을 바로 열 수 없어 공시실로 연결합니다. 누르면 상품명이 복사되니 검색창에 붙여 넣으세요.` : "가입일이 속한 판매기간 원문 PDF";
    return `<div class="pd-docs" id="docBar">
      <div class="pd-docs__lead"><b>약관·기초서류 받기</b><span>${lead}</span></div>
      <div class="pd-docs__list">
        ${items.map(([, label, v]) => v.pdf ? `<a class="doc-dl" href="${ROOT}${esc(v.pdf)}" target="_blank" data-view="${esc(v.title || label)}">${DOC_ICON}<span><b>${label}</b><small>${fmtDate(v.date)} 기준</small></span><em>바로 보기</em></a>` : window.LI.docLink(v.url, "doc-dl",
          `${DOC_ICON}<span><b>${label}</b><small>${periodLabel(v.period)}</small></span><em>${window.LI.siteOnly(v.url) ? "공시실 ↗" : "PDF 보기"}</em>`, `${d.n} ${label}`)).join("")}
        <a class="doc-dl doc-dl--all" href="#periods"><span><b>가입일별 전체 약관</b><small>판매기간 ${d.versions.length}개</small></span><em>→</em></a>
      </div>
    </div>`;
  }
  function localPdfFor(d, kindCode, saleStart) {
    const label = DOC_LABEL[kindCode] || kindCode;
    const list = (d.summary_docs || []).filter((x) => x.pdf && x.kind === label);
    if (!list.length) return null;
    if (!saleStart) return null;   // 날짜를 모르는 판매기간에 다른 기간의 PDF를 붙이지 않는다
    return list.find((x) => (x.date || "").slice(0, 10) === saleStart.slice(0, 10)) || null;
  }

  function docButton(url, label, more, localPdf) {
    if (localPdf) {
      return `<a class="doc-btn doc-btn--local${more ? " doc-btn--more" : ""}" href="${ROOT}${esc(localPdf.pdf)}" target="_blank" rel="noopener" data-view="${esc(localPdf.title || label)}" title="${esc(label)} 저장된 PDF 바로 열기">${DOC_ICON}${esc(label)} 바로 보기</a>`;
    }
    return window.LI.docLink(url, `doc-btn${more ? " doc-btn--more" : ""}`, `${DOC_ICON}${esc(label)} ↗`, `${label} PDF 열기 · 다운로드`);
  }

  function matchJoinDate(versions, isoDate) {
    if (!isoDate || !/^\d{4}-\d{2}-\d{2}$/.test(isoDate)) return null;
    const valid = (versions || [])
      .map((v, idx) => {
        const s = (v.s || "").slice(0, 10);
        if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) return null;
        const rawE = (v.e || "").slice(0, 10);
        const e = (/^\d{4}-\d{2}-\d{2}$/.test(rawE) && !rawE.startsWith("9999"))
          ? rawE
          : (v.st === "판매중" ? "9999-12-31" : s);
        return { v, idx, s, e };
      })
      .filter(Boolean);
    if (!valid.length) return null;
    const exact = valid.find((x) => x.s <= isoDate && isoDate <= x.e);
    if (exact) return { kind: "exact", version: exact.v, idx: exact.idx };
    const before = valid.filter((x) => x.s <= isoDate).sort((a, b) => b.s.localeCompare(a.s));
    const after = valid.filter((x) => x.s > isoDate).sort((a, b) => a.s.localeCompare(b.s));
    if (before.length && after.length) {
      return { kind: "gap", version: before[0].v, idx: before[0].idx, nextVersion: after[0].v };
    }
    if (before.length) return { kind: "after", version: before[0].v, idx: before[0].idx };
    return { kind: "before", version: after[0].v, idx: after[0].idx };
  }

  function joinLookupHTML(d) {
    const m = state.joinMatch;
    const targetV = (m && m.version) || (d.versions && d.versions[0]) || null;
    let msg = "";
    if (state.joinDate && m) {
      const pText = periodLabel(m.version);
      if (m.kind === "exact") {
        msg = `<div class="pd-join-msg pd-join-msg--exact"><b>${fmtDate(state.joinDate)} 가입 기준 적용 기간</b><span>${pText} (${esc(m.version.st || "—")}) — 아래 강조된 행의 약관을 확인하세요.</span></div>`;
      } else if (m.kind === "gap") {
        msg = `<div class="pd-join-msg pd-join-msg--gap"><b>판매기간 사이 공백 구간 안내</b><span>입력한 가입일(${fmtDate(state.joinDate)})은 공시된 판매기간 사이 공백입니다. 가장 가까운 직전 판매기간 <strong>${pText}</strong> 약관을 우선 참고하시고(다음 개정: ${fmtDate(m.nextVersion.s)}), 보험증권의 약관 버전으로 재확인하세요.</span></div>`;
      } else if (m.kind === "after") {
        msg = `<div class="pd-join-msg pd-join-msg--gap"><b>최신 판매기간 이후 날짜</b><span>입력한 가입일(${fmtDate(state.joinDate)})은 마지막 공시 판매기간(${pText}) 이후입니다. 가장 최근 판매기간 약관을 우선 참고하세요.</span></div>`;
      } else {
        msg = `<div class="pd-join-msg pd-join-msg--gap"><b>최초 공시 기간 이전 날짜</b><span>입력한 가입일(${fmtDate(state.joinDate)})보다 앞선 공시 기록이 없습니다. 확인되는 가장 이른 판매기간(${pText})을 표시합니다.</span></div>`;
      }
    }
    const targetLabel = targetV ? `${periodLabel(targetV)} 기준` : "상품 정보 기준";
    return `<div class="pd-join-lookup" id="joinLookup">
      <div class="pd-join-lookup__row">
        <label class="pd-join-lookup__field" for="joinDateInput">
          <span>가입일로 내 약관 찾기</span>
          <input type="date" id="joinDateInput" value="${esc(state.joinDate)}" max="${esc(typeof todayISO === "function" ? todayISO() : (todayISO || ""))}" aria-label="가입일 선택">
        </label>
        ${state.joinDate ? '<button class="btn-v3 btn-v3--ghost btn-v3--sm" type="button" id="joinDateClear">초기화</button>' : ""}
        <div class="pd-join-lookup__ai">
          <button class="btn-v3 btn-v3--sm" type="button" id="aiDownloadBtn" title="${esc(targetLabel)} AI 상담용 마크다운(.md) 내려받기">AI 상담용 약관 받기 (.md)</button>
          <button class="btn-v3 btn-v3--ghost btn-v3--sm" type="button" id="aiCopyBtn" title="${esc(targetLabel)} AI 상담 프롬프트와 약관 정보 복사">프롬프트 복사</button>
        </div>
      </div>
      ${msg}
      <p class="pd-join-lookup__note" id="aiPkgNote">${esc(targetLabel)} · 내려받은 파일을 ChatGPT·Claude·Grok 등 에이전트에 첨부해 보상 가능 여부를 바로 상담할 수 있습니다.</p>
    </div>`;
  }

  async function buildAiPackage(d) {
    const m = state.joinMatch;
    const v = (m && m.version) || (d.versions && d.versions[0]) || null;
    const periodStr = v ? `${v.s || "미상"} ~ ${v.e && !v.e.startsWith("9999") ? v.e : (v.st === "판매중" ? "현재(판매중)" : "미상")}` : "확인 불가";
    const matchDesc = !state.joinDate ? "가입일 미입력 (최신 판매기간 기준)"
      : m?.kind === "exact" ? `${state.joinDate} 가입 — 판매기간 정확 일치`
      : m?.kind === "gap" ? `${state.joinDate} 가입 — 공시 판매기간 공백 구간(직전 기간 참고)`
      : m?.kind === "after" ? `${state.joinDate} 가입 — 마지막 공시 기간 이후(최신 기간 참고)`
      : `${state.joinDate} 가입 — 최초 공시 기간 이전(가장 이른 기간 참고)`;

    const pageUrl = `${location.origin}${location.pathname.replace(/product\.html$/, `product/${d.k}.html`)}`;
    const docs = (v && v.docs) || {};
    const docLines = [];
    for (const k of ["t", "m", "s", "p"]) {
      const label = DOC_LABEL[k] || k;
      const own = localPdfFor(d, k, v && v.s);
      if (own) {
        const absPdf = new URL(`${ROOT}${own.pdf}`, location.href).href;
        docLines.push(`- **${label}** (렛츠인슈 보관 PDF): ${absPdf}`);
      } else if (docs[k] && docs[k].length) {
        const raw = docs[k][0];
        const u = typeof raw === "string" ? raw : (raw && raw.u) || "";
        const site = window.LI.siteOnly(raw);
        if (site) docLines.push(`- **${label}**: ${site.url} (${site.name} 공시실에서 상품명 "${d.n}" 검색 필요)`);
        else if (raw && raw.f) docLines.push(`- **${label}**: ${u} (보험사 공시실 POST 다운로드)`);
        else if (u) docLines.push(`- **${label}**: ${u}`);
      }
    }

    const sds = (d.summary_docs || []).filter((x) => x.text);
    const periodSds = v && v.s ? sds.filter((x) => (x.date || "").slice(0, 10) === v.s.slice(0, 10)) : [];
    const chosenSds = periodSds.length ? periodSds : (!state.joinDate && sds.length ? sds.slice(0, 2) : []);
    chosenSds.sort((a, b) => (a.kind === "약관" ? -1 : b.kind === "약관" ? 1 : 0));

    const fetchedTexts = [];
    for (const sd of chosenSds.slice(0, 2)) {
      try {
        const r = await fetch(sd.text);
        if (r.ok) {
          const body = (await r.text()).trim();
          if (body) fetchedTexts.push({ kind: sd.kind || "문서", date: sd.date || "", url: sd.text, body });
        }
      } catch (e) { /* ignore fetch fallback */ }
    }

    const lines = [
      `# ${d.in} ${d.n} — AI 보상 상담용 약관 패키지`,
      "",
      "## 1. AI 상담 프롬프트 (아래 내용을 채워 에이전트에 질문하세요)",
      "> 아래 약관·상품 정보를 근거로 내 보험금 청구 가능 여부를 검토해 주세요.",
      `> - **가입일**: ${state.joinDate || "(가입일을 입력하세요)"}`,
      `> - **보험사 / 상품명**: ${d.in} / ${d.n}`,
      "> - **사고·진단명·수술명**: (예: 질병코드/진단명, 수술명, 입원·통원 기간, 청구 예정 금액)",
      "> - **요청 사항**: 가입일, 상품명, 진단명/수술명 기준으로 ① 보장 해당 여부, ② 지급 조건 및 지급 금액 산정 기준, ③ 면책·감액·지급제한 사유, ④ 청구 시 준비 서류와 분쟁 가능성을 **약관 조항을 인용해** 판단해 주세요.",
      "",
      "## 2. 상품 및 적용 판매기간 정보",
      `- **보험사**: ${d.in}`,
      `- **상품명**: ${d.n}`,
      d.codes && d.codes.length ? `- **상품코드**: ${d.codes.join(", ")}` : null,
      `- **판매 상태**: ${d.status || "—"}`,
      `- **가입일 매칭**: ${matchDesc}`,
      `- **적용 판매기간**: ${periodStr}`,
      `- **출처**: ${pageUrl}`,
      "",
      "## 3. 해당 판매기간 공시 문서",
      ...(docLines.length ? docLines : ["- 공시 문서 링크가 아직 확보되지 않았습니다."]),
      "",
    ].filter((x) => x !== null);

    if (state.sum) {
      const s = state.sum;
      lines.push("## 4. 상품요약서 핵심 발췌");
      if (s.lead) lines.push(`- **요약**: ${s.lead}`);
      if (s.elig && s.elig.length) lines.push(`- **가입 대상**: ${s.elig.join(" / ")}`);
      if (s.excl && s.excl.length) lines.push(`- **면책·지급제한**: ${s.excl.join(" / ")}`);
      if (s.reduc && s.reduc.length) lines.push(`- **감액 조건**: ${s.reduc.join(" / ")}`);
      if (s.caution && s.caution.length) lines.push(`- **유의사항**: ${s.caution.join(" / ")}`);
      lines.push("");
    }

    lines.push("## 5. 확보된 약관·요약서 원문 텍스트");
    if (fetchedTexts.length) {
      for (const ft of fetchedTexts) {
        lines.push(`### ${ft.kind} (${ft.date || "기준일 미상"})`, `원문 텍스트 출처: ${ft.url}`, "", ft.body, "");
      }
    } else {
      lines.push(
        "> ※ 이 판매기간의 약관 전문 텍스트는 아직 색인되지 않았습니다.",
        "> 위 **3. 해당 판매기간 공시 문서** 링크에서 PDF를 내려받아 이 파일과 함께 에이전트에 첨부해 주세요.",
        ""
      );
    }

    const safe = (x) => String(x || "").replace(/[^\w가-힣-]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 40);
    const fname = `${safe(d.in)}_${safe(d.n)}_${(v && v.s) || "latest"}_AI상담용.md`;
    return { text: lines.join("\n"), filename: fname, hasText: fetchedTexts.length > 0, periodStr };
  }

  function renderVersions(d) {
    const versions = d.versions || [];
    const m = state.joinMatch;
    if (m && m.idx >= 12) state.showAllPeriods = true;
    const shown = state.showAllPeriods ? versions : versions.slice(0, 12);
    const groups = [];
    shown.forEach((v, idx) => {
      const y = (v.s || "").slice(0, 4) || "연도 미상";
      if (!groups.length || groups[groups.length - 1].year !== y) groups.push({ year: y, rows: [] });
      groups[groups.length - 1].rows.push({ v, idx });
    });
    const missingAll = versions.every((v) => !Object.keys(v.docs || {}).length);
    return `
      ${joinLookupHTML(d)}
      <div class="timeline">
        ${groups.map((g) => `<div class="tl-year">${esc(g.year)}</div>` + g.rows.map(({ v, idx }) => {
          const docs = v.docs || {};
          const order = ["t", "m", "s", "p"].filter((k) => docs[k]?.length);
          const first = order.slice(0, 3);
          const extra = order.reduce((n, k) => n + docs[k].length - 1, 0);
          const isMatched = m && m.idx === idx;
          const matchCls = isMatched ? (m.kind === "exact" ? " is-matched" : " is-fallback") : "";
          const matchTag = isMatched ? `<span class="badge-v3 badge-v3--match">${({ exact: "가입일 일치", before: "가장 이른 기간", after: "가장 최근 기간" })[m.kind] || "직전 기간 참고"}</span>` : "";
          return `<div class="tl-row${matchCls}" data-period-idx="${idx}">
            <div class="tl-row__period">${periodLabel(v)}${extra ? `<small>문서 ${extra + order.length}건</small>` : ""}</div>
            <div class="tl-row__status"><span class="badge-v3 ${v.st === "판매중" ? "badge-v3--on" : "badge-v3--off"}">${esc(v.st || "—")}</span>${matchTag}</div>
            <div class="tl-docs">
              ${first.map((k) => docButton(docs[k][0], DOC_LABEL[k] || k, false, localPdfFor(d, k, v.s))).join("")}
              ${extra ? `<button class="doc-btn doc-btn--more" type="button" data-more="${esc(v.s)}|${esc(v.e)}">문서 ${extra + order.length}건</button>` : ""}
            </div>
            ${extra ? `<div class="doc-more-list" hidden data-morelist="${esc(v.s)}|${esc(v.e)}">
              ${order.map((k) => docs[k].map((u, i) => i === 0 ? "" : docButton(u, `${DOC_LABEL[k] || k} ${i + 1}`)).join("")).join("")}
            </div>` : ""}
          </div>`;
        }).join("")).join("")}
        ${missingAll ? '<div style="padding:18px 0;font-size:12.5px;color:var(--ink-3)">이 상품은 공시 카탈로그에 약관 파일 링크가 없습니다. 아래 공시실 원문에서 확인하세요.</div>' : ""}
      </div>
      ${versions.length > shown.length ? `<div style="padding-top:16px"><button class="btn-v3 btn-v3--ghost btn-v3--sm" type="button" id="allPeriods">판매기간 ${fmtNum(versions.length)}개 모두 보기</button></div>` : ""}`;
  }

  function peerList(rows, self) {
    const selfTags = new Set(self.tags || []);
    return rows.filter((p) => p.k !== self.k && p.i !== self.i)
      .map((p) => ({ p, score: (p.st === "판매중" ? 3 : 0) + (p.tx ? 2 : 0) + (p.tags || []).filter((t) => selfTags.has(t)).length + (p.age ? 1 : 0) }))
      .sort((a, b) => b.score - a.score || (b.p.d || "").localeCompare(a.p.d || ""))
      .filter((x, _, arr) => arr.findIndex((y) => y.p.i === x.p.i) === arr.indexOf(x))
      .slice(0, 3).map((x) => x.p);
  }

  const IMG = `${location.origin}/insu/og-1200x630.png`;
  function setMeta(prop, value, attr) {
    const el = document.querySelector(`meta[${attr || "property"}="${prop}"]`);
    if (el) el.setAttribute("content", value);
  }
  function applyMeta(d, cat) {
    const title = `${d.n} — 렛츠인슈`;
    document.title = title;
    const lead = (d.excerpt || "").replace(/\s+/g, " ").trim();
    const head = [d.in, cat ? cat.name : "", d.status].filter(Boolean).join(" · ");
    const desc = (lead
      ? `${head} — ${lead.slice(0, 110)}${lead.length > 110 ? "…" : ""}`
      : `${head} — 판매기간별 약관·사업방법서·상품요약서 원문과 보장 스펙을 확인합니다.`).slice(0, 200);
    const url = /\/product\.html$/.test(location.pathname) ? new URL(`product/${encodeURIComponent(d.k)}.html`, location.href).href : `${location.origin}${location.pathname}`;
    const canon = document.querySelector('link[rel="canonical"]');
    if (canon) canon.setAttribute("href", url);
    setMeta("description", desc, "name");
    setMeta("og:title", title);
    setMeta("og:description", desc);
    setMeta("og:url", url);
    setMeta("og:image", IMG);
    setMeta("og:image:alt", `${d.n} · ${d.in}`);
    setMeta("twitter:title", title, "name");
    setMeta("twitter:description", desc, "name");
    setMeta("twitter:image", IMG, "name");
  }

  async function boot() {
    if (!key) { app.innerHTML = '<div class="container"><div class="empty-v3" style="margin-top:70px"><b>상품을 선택해 주세요</b><span><a class="link-quiet" href="' + ROOT + 'products.html">상품 탐색으로 이동</a></span></div></div>'; return; }
    // 1) 상품 상세 JSON 하나(수 KB)만 받아 바로 그린다. 공시 메타·보종 목록(각 150KB)을 기다리지 않는다 —
    //    느린 회선에서 큰 JSON 두 개가 7초 제한에 걸리면 화면 전체가 오류로 바뀌던 문제(2026-12-10).
    let detail;
    try {
      detail = await fetchJSON(`${ROOT}data/site/product/${encodeURIComponent(key)}.json`);
    } catch (e) {
      app.innerHTML = '<div class="container"><div class="empty-v3" style="margin-top:70px"><b>상품 정보를 불러오지 못했습니다</b><span>주소가 올바른지 확인하거나 <a class="link-quiet" href="' + ROOT + 'products.html">상품 탐색</a>에서 다시 찾아 주세요.</span></div></div>';
      return;
    }
    state.detail = detail;
    // 상품 요약(요약서 구조화)은 상세 JSON과 따로 받는다 — 도착하면 요약 블록만 다시 채운다.
    state.sum = null;
    fetchJSON(`${ROOT}data/site/summary/${encodeURIComponent(key)}.json`)
      .then((s) => { state.sum = (s && (s.lead || (s.sections || []).length || (s.benefits || []).length)) ? s : null; })
      .catch(() => { state.sum = null; })
      .then(() => fillSum());
    // 설명·특징·타사 비교(판매 중 상품만 있다)
    state.cmp = null;
    fetchJSON(`${ROOT}data/site/compare/${encodeURIComponent(key)}.json`)
      .then((c) => { state.cmp = c; fillCmp(); }).catch(() => {});
    state.meta = { insurers: [] };
    state.cat = null;
    state.peers = [];
    state.caseCat = CASE_CAT[detail.c] || "";
    // 담보 보장표(요약서 표)는 상세 JSON과 따로 받는다 — 수십~수백 행이라 무거워서, 첫 그림을
    // 붙잡지 않게 병렬로 출발시키고 도착하면 #covBlock 만 채운다.
    // 요약서 담보표가 없는 상품(`cov` 가 빈 상품 2,172개)은 요청 자체를 보내지 않는다.
    const hasCov = !!((detail.cov && Object.keys(detail.cov).length) || (detail.cov_docs || []).length);
    if (!hasCov) state.cov = false;
    state.covP = !hasCov ? Promise.resolve(false) : fetchJSON(`${ROOT}data/site/covdetail/${encodeURIComponent(key)}.json`)
      .then((c) => { state.cov = c && c.g && c.g.length ? c : false; state.covUrl = (c && c.u) || ""; return state.cov; })
      .catch(() => { state.cov = false; return false; });
    /* 비교 담기는 localStorage에 두고, 바구니의 보종(pickedCat)을 함께 저장한다.
       다른 보종 상품을 담으려 하면 pickBtn에서 비울지 먼저 묻는다(비교는 같은 보종끼리만 한다). */
    try { state.picked = new Set(JSON.parse(localStorage.getItem("insu.picked") || "[]").filter((k) => k !== key).slice(0, 3)); } catch (e) { state.picked = new Set(); }
    render();
    applyMeta(detail, null);
    // 담보 보장표가 도착하면 그 블록만 채운다(화면 전체를 다시 그리지 않는다)
    state.covP.then(() => fillCov());
    // 2) 보험사 로고·보종 이름은 뒤이어 받아 화면을 보강한다(없어도 상품 내용은 이미 떠 있다).
    Promise.all([
      fetchJSON(`${ROOT}data/site/meta.json`).catch(() => null),
      fetchJSON(`${ROOT}data/site/cats.json`).catch(() => null),
    ]).then(([meta, cats]) => {
      if (meta) state.meta = meta;
      const logoMap = Object.fromEntries((state.meta.insurers || []).map((x) => [x.id, x]));
      state.logo = (logoMap[detail.i] || {}).logo || "";
      state.symbol = (logoMap[detail.i] || {}).symbol;
      if (cats) state.cat = cats.find((c) => c.id === detail.c) || null;
      render();
      applyMeta(detail, state.cat);
      if (state.caseCat) loadCaseCount();
      // 3) 유사 상품 목록은 마지막에 — 목록 JSON이 큰 보종(기타 425KB 등)이 첫 화면을 붙잡지 않게.
      return fetchJSON(`${ROOT}data/site/list/${encodeURIComponent(detail.c)}.json`)
        .then((rows) => { if (!state.cmp || (state.cmp.peers || []).length < 2) { state.peers = peerList(rows, detail); updatePeers(); } })
        .catch(() => { /* 목록이 없어도 상세는 표시 */ });
    }).catch(() => { /* 보강 실패는 화면 유지 */ });
  }

  /* 실제 사례 — 이 보험과 말이 겹치는 분쟁·판결을 고른다. 후기 글은 남의 글이라 옮기지 않고 검색으로 연결한다 */
  const CASE_WORDS = [
    [/풍수해/, /풍수해|태풍|침수|홍수|지진/], [/도난/, /도난|절도/], [/화재|주택|아파트|재물/, /화재|누수|주택|아파트|일상생활|소훼/], [/배상/, /배상책임|일상생활|누수/],
    [/운전자/, /운전자|형사합의|벌금|변호사/], [/자동차|애니카/, /자동차|대물|대인|차량/], [/실손|의료비/, /실손|비급여|도수|입원/],
    [/간병|치매|요양/, /간병|치매|요양/], [/암(?!호)/, /암|종양/], [/뇌|심장|심근/, /뇌|심근|심장/], [/종신|정기|사망/, /사망|종신|자살/], [/연금|저축/, /연금|저축/],
    [/건강|질병|수술|입원/, /수술|입원|고지의무|진단/], [/상해|재해/, /상해|재해|후유장해/], [/어린이|자녀|태아/, /어린이|자녀|태아/],
  ];
  function caseText(x) {
    const s = (/민원내용\s*([\s\S]*?)(?:▣|$)/.exec(x.summary || "") || ["", x.issue || x.summary || ""])[1].replace(/\s+/g, " ").trim();
    return s.length > 170 ? `${s.slice(0, 170)}…` : s;
  }
  function fillCases() {
    const box = document.getElementById("caseBox"), d = state.detail;
    if (!box || !d) return;
    const words = (CASE_WORDS.find(([n]) => n.test(d.n)) || [])[1];
    const score = (x) => (words && words.test(x.title) ? 3 : 0) + (words && words.test(x.summary || "") ? 1 : 0) + (x.source === "court" ? 0 : 1);
    // 법원 판결은 사건명이 '구상금'처럼 짧아 본문 낱말만 겹치는 엉뚱한 사건이 섞인다 — 제목에 말이 있을 때만 쓴다
    const pool = (state.cases || []).filter((x) => x.category === state.caseCat && (x.source === "court" ? words && words.test(x.title) : !words || words.test(`${x.title} ${x.summary || ""}`)));
    const picks = pool.map((x) => [score(x), x]).sort((a, b) => b[0] - a[0] || String(b[1].date).localeCompare(String(a[1].date))).slice(0, 3).map((x) => x[1]);
    const own = (state.insCases || []).filter((x) => (x.insurer_ids || []).includes(d.i)).sort((a, b) => (b.category === state.caseCat) - (a.category === state.caseCat)).slice(0, 2);
    const tone = (o) => (/^지급|원고 승소/.test(o) ? "is-good" : /부지급|패소|각하|기각/.test(o) ? "is-bad" : "");
    const row = (x, name) => `<li><div class="pd-case__h">${x.outcome ? `<em class="${tone(x.outcome)}">${esc(x.outcome)}</em>` : ""}${name ? insBrand(name) : ""}<span>${esc(x.source === "court" || x.court ? x.court || "법원" : "금융감독원")} · ${esc(String(x.date || x.decided || "").slice(0, 7).replace("-", "."))}</span></div>
      <b>${esc(x.title)}</b><p>${esc(name ? x.summary : caseText(x))}</p>${/^https?:/.test(x.url || x.source_url || "") ? `<a href="${esc(x.url || x.source_url)}" target="_blank" rel="noopener">원문 ↗</a>` : ""}</li>`;
    const short = d.n.replace(/\([^)]*\)|\[[^\]]*\]|（[^）]*）|무배당/g, " ").replace(/\s+/g, " ").trim(), kind = ((state.cmp || {}).guide || {}).name || "";
    const naver = (q, t) => `<a class="doc-btn" href="https://search.naver.com/search.naver?ssc=tab.blog.all&query=${encodeURIComponent(q)}" target="_blank" rel="noopener">${t} ↗</a>`;
    box.innerHTML = `<div class="pd-block" id="caseBlock"><div class="pd-block__head"><h2>실제 사례와 후기</h2><span>금융감독원·법원 공개 자료</span></div>
      ${picks.length ? `<h3 class="pd-why__h">비슷한 보험에서 있었던 분쟁</h3><ul class="pd-case">${picks.map((x) => row(x)).join("")}</ul>` : `<p class="pd-facts__note">이 보험과 바로 관련된 공개 분쟁 사례를 아직 찾지 못했습니다.</p>`}
      ${own.length ? `<h3 class="pd-why__h">${insBrand(d.in)}에서 있었던 판결</h3><ul class="pd-case">${own.map((x) => row(x, d.in)).join("")}</ul><p class="pd-facts__note">회사 이름이 공개된 판결이며, 이 상품이 아닌 다른 상품의 사건일 수 있습니다.</p>` : ""}
      <h3 class="pd-why__h">가입자 후기 찾아보기</h3><div class="pd-case__go">${naver(`${d.in} ${short} 후기`, "네이버에서 이 상품 후기")}${kind ? naver(`${kind} 보험금 청구 후기`, `네이버에서 ${esc(kind)} 청구 후기`) : ""}${state.caseCat ? `<a class="doc-btn" href="${ROOT}cases.html?c=${encodeURIComponent(state.caseCat)}">${esc(state.caseCat)} 사례 더 보기</a>` : ""}</div>
      <p class="pd-facts__note">블로그 후기는 광고나 모집인 글이 섞여 있으니 여러 글을 견주어 보세요.</p></div>`;
  }

  async function loadCaseCount() {
    if (!state.caseCat) return;
    try {
      let data;
      try {
        data = await fetchJSON(`${ROOT}data/vendor/insurance_disputes_db.json?v=20261208`);
      } catch (e) {
        data = await fetchJSON("https://pyw31337.github.io/law/data/insurance_disputes_db.json");
      }
      state.cases = data.cases || []; fillCases();
      state.caseCount = (data.cases || []).filter((c) => c.category === state.caseCat).length;
      const el = $("#caseLink");
      if (el) {
        el.querySelector("b").textContent = `${state.caseCat} 사례 ${state.caseCount}건`;
        el.setAttribute("href", `${ROOT}cases.html?c=${encodeURIComponent(state.caseCat)}`);
        el.hidden = false;
      }
    } catch (e) { /* 사례 링크는 없어도 상세는 표시 */ }
    loadCourtOutcomeCases();
  }

  async function loadCourtOutcomeCases() {
    const d = state.detail;
    if (!d) return;
    try {
      const data = await fetchJSON(`${ROOT}data/vendor/insurer_cases.json?v=20261208`);
      state.insCases = data.cases || []; fillCases();
      const cases = data.cases || []; const outcomeOf = (x) => /원고 승소/.test(x.outcome || "") ? "원고 승소" : /(원고 패소|보험사 승소)/.test(x.outcome || "") ? "원고 패소" : "일부 파기"; const byOutcome = ["원고 승소", "원고 패소", "일부 파기"].map((k) => `${k} ${cases.filter((x) => outcomeOf(x) === k).length}건`).join(" · ");
      const el = $("#insCaseLink");
      if (el && cases.length) {
        $("#insCaseTitle").textContent = `법원 결과 분류 ${cases.length}건 — ${byOutcome}`;
        el.setAttribute("href", `${ROOT}cases.html#courtOutcomeSec`);
        el.hidden = false;
      }
    } catch (e) { /* 없으면 표시하지 않음 */ }
  }

  /* 비교공시(보험다모아) 표준조건 보험료 — 붙일 값이 있을 때만.
     2026-12-10: 첫 화면 렌더가 끝난 뒤에 따로 그린다. 이 블록이 페이지 렌더를 붙잡지 않게
     하려는 것(product.js 전체를 다시 훑는 비용·문자열 조립을 첫 페인트 뒤로 미룸). */
  function pubBlockHTML(p) {
    if (!p) return "";
    const facts = [];
    facts.push("<div><span>보험료(표준조건)</span><b>" + (p.p != null ? fmtNum(p.p) + "원" : "미확보") + "</b></div>");
    facts.push("<div><span>보험가격지수</span><b>" + (p.x != null ? p.x + " <small class=\"dim\">(100=업계평균)</small>" : "미확보") + "</b></div>");
    const cr = p.cr || {};
    if (cr["공시이율"]) facts.push("<div><span>공시이율</span><b>" + esc(cr["공시이율"]) + "%</b></div>");
    if (cr["최저보증이율"]) facts.push("<div><span>최저보증이율</span><b>" + esc(cr["최저보증이율"]) + "</b></div>");
    if (cr["해약환급금"]) {
      let extra = "";
      if (cr["환급률(%)"]) extra = " <small class=\"dim\">(" + esc(cr["환급률(%)"]) + "% · " + esc(cr["유지기간(년)"] || "") + "년 유지)</small>";
      facts.push("<div><span>해약환급금</span><b>" + esc(cr["해약환급금"]) + extra + "</b></div>");
    }
    // 담보 한 줄은 길이가 제각각이다 — 배지로 넣으면 390px에서 가로로 넘친다. 줄바꿈되는 줄로 적는다.
    const tags = (p.c || []).slice(0, 4).map(function (cv) {
      const full = String(cv[1] || "").replace(/\s+/g, " ");
      const short = full.slice(0, 70);
      return "<div style=\"font-size:12.5px;line-height:1.55;margin-top:6px;overflow-wrap:anywhere\"><b>" +
        esc(cv[0]) + "</b> <span class=\"dim\">" + esc(short) + (full.length > 70 ? "…" : "") + "</span></div>";
    }).join("");
    const sub = esc(p.t || "") + (p.a ? " · 가입연령 " + esc(p.a) + "세" : "") + " " + tip("출처: 보험다모아 표준조건 비교공시", "출처");
    return "<div class=\"pd-block\" id=\"pubInner\">" +
      "<div class=\"pd-block__head\"><h2>표준조건 보험료</h2><span>" + sub + "</span></div>" +
      "<div class=\"pd-facts\">" + facts.join("") + "</div>" +
      (tags ? "<div style=\"margin-top:10px\">" + tags + "</div>" : "") +
      "<p class=\"pd-facts__note\">표준조건 예시이므로 실제 가입조건에 따라 달라집니다. " + tip("출처: 보험다모아 표준조건 비교공시(e-insmarket.or.kr) — 금감원 「상품 비교공시」가 안내하는 곳입니다.", "출처") + "</p>" +
      "</div>";
  }

  function updatePeers() {
    const btn = $("#asideCompare");
    if (btn) btn.textContent = `유사 상품 ${state.peers.length}개와 비교`;
    const box = $("#peerListBox");
    if (!box || !state.meta) return;
    box.innerHTML = state.peers.length ? state.peers.map((p) => `
      <a class="pd-mini" href="${ROOT}product.html?k=${esc(p.k)}">
        ${logoHTML(state.meta.insurers.find((x) => x.id === p.i) || { name: p.in })}
        <span><span class="pd-mini__name">${esc(p.n)}</span><span class="pd-mini__meta">${esc(p.in)} · ${esc(p.st)}</span></span>
      </a>`).join("") : '<div style="font-size:12px;color:var(--ink-3)">비교할 다른 보험사 상품이 없습니다.</div>';
  }

  /* ---------------- 담보 보장표 --------------
     상품요약서의 담보 표(담보명·지급사유·지급금액)는 상품마다 수십~수백 행이라 상세 JSON(`cov`)에
     담을 수 없다. 상품별 한 장(`data/site/covdetail/<k>.json`)으로 따로 받아, 표준 담보 계열
     9개로 묶어 접고·검색해 읽는다. 첫 화면을 붙잡지 않게 다른 데이터와 함께 병렬로 받는다. */
  const COV_CLIP = 12;
  function covSectionHTML() {
    const c = state.cov;
    if (!c) {
      return `<div class="pd-block__head"><h2>담보 보장표</h2></div>
        <div class="cov-skel" aria-hidden="true"><i></i><i></i><i></i><i></i></div>`;
    }
    const meta = [`담보 ${fmtNum(c.n)}개`, c.a ? `금액 기재 ${fmtNum(c.a)}개` : "", c.s ? `${fmtDate(c.s)} 요약서` : ""]
      .filter(Boolean).join(" · ");
    return `<div class="pd-block__head">
        <h2>담보 보장표 ${tip("상품요약서의 담보 표를 그대로 옮겼습니다. 지급금액은 요약서 표기 그대로라, 가입금액은 설계(플랜)에 따라 달라집니다. 행 끝의 p.숫자를 누르면 그 담보가 적힌 요약서 페이지가 열립니다.", "담보 보장표 기준")}</h2>
        <span>${esc(meta)}</span>
      </div>
      <div class="cov-bar">
        <input class="cov-q" type="search" inputmode="search" autocomplete="off" aria-label="담보 검색"
          placeholder="담보·지급사유 검색 (암, 입원)" value="${esc(state.covQuery)}">
        ${c.a ? `<button class="cov-only" type="button" aria-pressed="${state.covOnly ? "true" : "false"}">금액 기재만</button>` : ""}
        <span class="cov-count" hidden></span>
      </div>
      <div class="cov-groups">${(c.g || []).map((g, i) => covGroupHTML(g, i)).join("")}</div>`;
  }

  function covGroupHTML(g, gi) {
    const rows = g.rows || [];
    const body = rows.map((r) => {
      const name = r[0] || "";
      const reason = r[1] || "";
      const amount = r[2] || "—";
      const page = r[3] || 0;
      const flag = r[4] ? 1 : 0;
      const src = page && state.covUrl
        ? `<a class="cov-p" href="${esc(state.covUrl)}#page=${page}" target="_blank" rel="noopener" title="요약서 p.${page} 열기">p.${page}</a>`
        : "";
      return `<tr data-i="${gi}" data-s="${esc(`${name} ${reason}`.toLowerCase())}" data-a="${flag}">
          <th scope="row">${esc(name)}</th>
          <td class="cov-r">${covTextHTML(reason)}</td>
          <td class="cov-a-cell"><span class="cov-a${flag ? "" : " is-dim"}">${covTextHTML(amount)}</span>${src}</td>
        </tr>`;
    }).join("");
    return `<details class="cov-g"${gi === 0 ? " open" : ""}>
        <summary><b>${esc(g.h || "기타")}</b><span>${fmtNum(rows.length)}개</span></summary>
        <table class="cov-t">
          <colgroup><col class="c-n"><col class="c-r"><col class="c-a"></colgroup>
          <thead><tr><th scope="col">담보</th><th scope="col">지급사유</th><th scope="col">지급금액</th></tr></thead>
          <tbody>${body}</tbody>
        </table>
        ${rows.length > COV_CLIP ? `<button class="cov-more" type="button">${fmtNum(rows.length)}개 모두 보기</button>` : ""}
      </details>`;
  }

  /* 검색·금액 필터 — DOM을 다시 그리지 않고 행을 숨긴다(수백 행 재조립은 느리고 스크롤이 튄다). */
  function applyCovFilter() {
    const box = $("#covBlock");
    if (!box) return;
    const q = (state.covQuery || "").trim().toLowerCase();
    const only = state.covOnly;
    const filtering = !!q || only;
    let shown = 0;
    $$(".cov-g", box).forEach((g) => {
      const more = g.querySelector(".cov-more");
      let n = 0;
      $$("tbody tr", g).forEach((tr, i) => {
        const hit = (!q || (tr.dataset.s || "").includes(q)) && (!only || tr.dataset.a === "1");
        tr.hidden = !hit;
        // 접힌 구획: 처음 COV_CLIP 행만 남긴다. 검색 중에는 맞는 행을 모두 보여 준다.
        tr.dataset.clip = hit && !filtering && i >= COV_CLIP ? "1" : "0";
        if (hit) n += 1;
      });
      g.hidden = n === 0;
      // 검색·필터 중에는 맞는 담보가 듭은 구획을 펼친다(접힌 상태로 두면 결과를 못 본다)
      if (filtering && n > 0) g.open = true;
      if (more) more.hidden = filtering || n <= COV_CLIP;
      const cnt = g.querySelector("summary span");
      if (cnt) cnt.textContent = `${fmtNum(n)}개`;
      shown += n;
    });
    const label = box.querySelector(".cov-count");
    if (label) {
      label.hidden = !filtering;
      if (filtering) label.textContent = `${fmtNum(shown)}개 담보`;
    }
  }

  function bindCov() {
    const box = $("#covBlock");
    if (!box) return;
    const q = box.querySelector(".cov-q");
    if (q) {
      q.addEventListener("input", () => { state.covQuery = q.value; applyCovFilter(); });
      q.addEventListener("search", () => { state.covQuery = q.value; applyCovFilter(); });
    }
    const only = box.querySelector(".cov-only");
    if (only) only.addEventListener("click", () => {
      state.covOnly = !state.covOnly;
      only.setAttribute("aria-pressed", state.covOnly ? "true" : "false");
      applyCovFilter();
    });
    $$(".cov-more", box).forEach((b) => b.addEventListener("click", () => {
      const g = b.closest(".cov-g");
      b.remove();
      if (g) $$("tbody tr", g).forEach((tr) => { tr.dataset.clip = "0"; });
    }));
    applyCovFilter();
  }

  function fillCov() {
    const box = $("#covBlock");
    if (!box) return;
    if (!state.cov) { box.remove(); return; }
    box.innerHTML = covSectionHTML();
    bindCov();
    document.documentElement.dataset.insuCov = Math.round(performance.now());
  }

  function fillPub() {
    const box = document.getElementById("pubBlock");
    const p = state.detail && state.detail.pub;
    if (!box || !p) return;
    try {
      box.innerHTML = pubBlockHTML(p);
      document.documentElement.dataset.insuPub = Math.round(performance.now());
    } catch (e) { /* 표시만 건너뛴다 */ }
  }

  /* ── 상품 요약 (2026-12-18) ────────────────────────────────────────────────
     예전: 요약서 텍스트를 620자에서 잘라 그대로 던졌다(표가 뭉개지고 문장이 끊김).
     지금: `data/site/summary/<k>.json`(요약서를 가입대상·핵심보장·한도·면책·감액·유의로
     구조화한 것)을 따로 받아 그린다. '전문 보기'는 잘린 발췌가 아니라 요약서 구획 전체다.
     CSS는 이 파일이 주입한다 — 공용 CSS 파일은 다른 작업이 만지고 있어 건드리지 않는다. */
  const SUM_CSS = ".pd-sum__skel{padding:18px 0;font-size:13px;color:var(--ink-3)}"
    + ".pd-sum__lead{margin:2px 0 18px;font-size:15px;line-height:1.8;color:var(--ink);font-weight:500;word-break:keep-all}"
    + ".pd-sum__facts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 24px;margin-bottom:6px}"
    + ".pd-sum__fact{display:flex;justify-content:space-between;gap:14px;padding:10px 0;border-bottom:1px solid var(--line-soft);font-size:12.5px;min-width:0}"
    + ".pd-sum__fact span{color:var(--ink-3);flex:none}.pd-sum__fact b{font-weight:600;text-align:right;word-break:keep-all;overflow-wrap:anywhere}"
    + ".pd-sum__fact--wide{grid-column:1/-1;flex-direction:column;align-items:flex-start;gap:4px}.pd-sum__fact--wide b{text-align:left;font-weight:500;line-height:1.7;font-size:13px;color:var(--ink-2)}"
    + "@media(max-width:640px){.pd-sum__facts{grid-template-columns:1fr}}"
    + ".pd-sum__sec{margin-top:22px}.pd-sum__sec>h3{display:flex;align-items:center;gap:8px;font-size:13px;font-weight:700;letter-spacing:-.01em;margin-bottom:10px}"
    + ".pd-sum__sec>h3 em{font-style:normal;font-weight:600;font-size:11.5px;color:var(--ink-3)}"
    + ".pd-sum__sec ul{margin:0;padding:0;list-style:none}"
    + ".pd-sum__sec li{position:relative;padding:0 0 0 12px;margin:8px 0;font-size:13.5px;line-height:1.75;color:var(--ink-2);word-break:keep-all;overflow-wrap:anywhere}"
    + ".pd-sum__sec li::before{content:'';position:absolute;left:0;top:9px;width:4px;height:4px;border-radius:50%;background:var(--ink-3)}"
    + ".pd-sum__ben{border-bottom:1px solid var(--line-soft);padding:11px 0}"
    + ".pd-sum__ben:last-child{border-bottom:0}.pd-sum__ben-h{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}"
    + ".pd-sum__ben-h b{font-size:13.5px;font-weight:650;letter-spacing:-.01em}.pd-sum__ben-h em{font-style:normal;font-size:12.5px;font-weight:700;color:var(--accent-ink,#0f766e);margin-left:auto;text-align:right}"
    + ".pd-sum__ben p{margin:4px 0 0;font-size:12.5px;line-height:1.7;color:var(--ink-3);word-break:keep-all;overflow-wrap:anywhere}"
    + ".pd-sum__tag{display:inline-flex;align-items:center;height:19px;padding:0 7px;border-radius:6px;font-size:10.5px;font-weight:700;letter-spacing:.02em;background:var(--caution-soft);color:#7a4a06}"
    + ".pd-sum__tag--excl{background:rgba(220,38,38,.08);color:#b42318}"
    + ".pd-sum__full{margin-top:24px;border-top:1px solid var(--line);padding-top:14px}"
    + ".pd-sum__full>summary{cursor:pointer;font-size:13px;font-weight:650;color:var(--ink);list-style:none;display:flex;align-items:center;gap:6px}"
    + ".pd-sum__full>summary::-webkit-details-marker{display:none}.pd-sum__full>summary::before{content:'＋';font-weight:600;color:var(--ink-3)}.pd-sum__full[open]>summary::before{content:'−'}"
    + ".pd-sum__doc{margin-top:14px;max-height:520px;overflow:auto;padding-right:6px}"
    + ".pd-sum__doc h4{margin:18px 0 6px;font-size:12.5px;font-weight:700;color:var(--ink)}.pd-sum__doc h4:first-child{margin-top:0}"
    + ".pd-sum__doc p{margin:0 0 8px;font-size:13px;line-height:1.78;color:var(--ink-2);word-break:keep-all;overflow-wrap:anywhere}"
    + ".pd-sum__doc td,.pd-sum__doc th{font-size:12px;padding:6px 8px;border-bottom:1px solid var(--line-soft);text-align:left;vertical-align:top;word-break:keep-all}"
    + ".pd-sum__doc td:first-child{white-space:normal;font-weight:600;min-width:88px}"
    + ".pd-sum__doc table{width:100%;border-collapse:collapse;margin:6px 0 14px;table-layout:fixed}"
    + ".pd-sum__doc td+td,.pd-sum__doc th+th{padding-left:10px}"
    + ".pd-sum__foot{margin-top:14px;font-size:11.5px;line-height:1.7;color:var(--ink-3)}"
    + ".pd-sum__foot a{color:inherit;text-decoration:underline;text-underline-offset:2px}";
  if (!document.getElementById("pdSumStyle")) {
    const st = document.createElement("style");
    st.id = "pdSumStyle";
    st.textContent = SUM_CSS;
    document.head.appendChild(st);
  }

  function sumFacts(s, d) {
    const rows = [];
    const elig = (s.elig || []).find((x) => x && x.length <= 130 && (x.match(/\s/g) || []).length / x.length > 0.06);
    if (elig) rows.push(["가입 대상", elig]);
    const sp = s.spec || {};
    if (sp.term && sp.term.length) rows.push(["보험기간", sp.term.join(" · ")]);
    if (sp.pay && sp.pay.length) rows.push(["납입기간", sp.pay.join(" · ")]);
    if (sp.renew) rows.push(["갱신", sp.renew]);
    if (!rows.length && d.age) rows.push(["가입연령", ageText(d.age)]);
    if (!rows.length) return "";
    return `<div class="pd-sum__facts">${rows.slice(0, 4).map(([k, v]) =>
      `<div class="pd-sum__fact${String(v).length > 55 ? " pd-sum__fact--wide" : ""}"><span>${esc(k)}</span><b>${esc(v)}</b></div>`).join("")}</div>`;
  }

  function sumSec(title, items, opt = {}) {
    if (!items || !items.length) return "";
    const max = opt.max || 4;
    const body = items.slice(0, max).map((x) => `<li>${esc(x)}</li>`).join("");
    const more = items.length > max ? `<p class="pd-sum__foot">외 ${items.length - max}건은 아래 전문 보기에 있습니다.</p>` : "";
    const tag = opt.tag ? `<em class="pd-sum__tag${opt.tagClass ? " " + opt.tagClass : ""}">${esc(opt.tag)}</em>` : "";
    return `<section class="pd-sum__sec"><h3>${esc(title)}${tag}${opt.count ? `<em>${items.length}건</em>` : ""}</h3><ul>${body}</ul>${more}</section>`;
  }

  /* 요약서에서 뽑은 첫 문장이 납입 안내·표 조각이면 상품 설명처럼 보이지 않게 뺀다 */
  function goodLead(t) {
    const s = String(t || "").trim();
    return s.length >= 15 && s.length <= 170 && /(보험|상품)입니다|보장(합니다|해|하는)|보상(합니다|하는)/.test(s)
      && !/^(단|다만|또한|서|을|를|재|험|로|가)[\s,]|납입주기|예금자|전달정보|상품요약서|거절|\?/.test(s);
  }

  /* ---------------- 어떤 보험인가 · 특징 · 다른 회사와 비교 -------------- */
  function cmpNames(c, ids) {
    const m = Object.fromEntries(c.rows || []);
    return (ids || []).map((k) => m[k]).filter(Boolean).map((x) => `<b>${esc(x)}</b>`).join(", ");
  }
  function cmpHTML(c) {
    const me = c.self, peers = c.peers || [], g = c.guide, out = [];
    const hasDoc = !!me.doc, q = c.quotes || {}, labels = Object.fromEntries(c.rows || []);
    if (g) {
      out.push(`<div class="pd-block"><div class="pd-block__head"><h2>어떤 보험인가요</h2><span>${esc(g.name)}</span></div>
        <p class="pd-why__lead">${hl(g.what)}</p>
        <h3 class="pd-why__h">고를 때 볼 점</h3><ul class="pd-why__list">${g.check.map((x) => `<li>${hl(x)}</li>`).join("")}</ul></div>`);
    }
    const who = c.same && c.same === peers.length ? `이름이 같은 다른 회사 상품 ${peers.length}개` : `비슷한 다른 회사 상품 ${peers.length}개`;
    const pts = [];
    if (!(hasDoc && Object.keys(q).length) && (c.common || []).length) {
      pts.push([`${who} 중 절반 이상에서 확인된 보장`, cmpNames(c, c.common)]);
    }
    priceNotes(c).forEach((x) => pts.push(x));
    const facts = Object.fromEntries(c.fact_rows || []);
    Object.keys(c.fact_quotes || {}).forEach((k) => { if (facts[k]) pts.push([facts[k], `<q>${esc(c.fact_quotes[k])}</q>`]); });
    out.push(prosHTML(c));
    const chips = Object.keys(q);
    if (pts.length || chips.length || !hasDoc) {
      const note = hasDoc ? "" : `<p class="pd-why__note">${insBrand(me.in)}의 이 상품은 요약서 글자를 아직 확보하지 못했습니다.${(c.common || []).length ? ` 아래는 ${esc(who)}의 요약서 내용이며, 이 상품의 조건은 다를 수 있습니다.` : " 자세한 보장은 보험사 공시실의 약관에서 확인하세요."}</p>`;
      out.push(`<div class="pd-block"><div class="pd-block__head"><h2>이 상품의 특징</h2><span>${hasDoc ? "상품요약서 기준" : "요약서 미확보"}</span></div>${note}
        ${pts.length ? `<dl class="pd-why__pts">${pts.map(([a, b]) => `<div><dt>${esc(a)}</dt><dd>${b}</dd></div>`).join("")}</dl>` : ""}
        ${chips.length ? `<details class="pd-why__cov"${chips.length <= 8 ? " open" : ""}><summary>요약서에 나온 보장 ${chips.length}개</summary><ul>${chips.map((k) => `<li><b>${esc(labels[k] || k)}</b><q>${esc(q[k])}</q></li>`).join("")}</ul></details>` : ""}</div>`);
    }
    if (peers.length) out.push(cmpTable(c, who));
    return out.join("");
  }
  /* 좋은 점 · 아쉬운 점 — 이 상품에서 확인된 것(pros_cons.py)과 이 종류 보험의 일반적인 것을 나눠 적는다 */
  function prosHTML(c) {
    const g = c.guide || {}, own = (c.good || []).length + (c.bad || []).length, type = (g.good || []).length + (g.bad || []).length;
    if (!own && !type) return "";
    const col = (cls, title, list, more) => `<div class="pd-pc__col ${cls}"><h3>${title}</h3>${(list || []).length ? `<ul>${list.map(([a, b]) => `<li><b>${esc(a)}</b><span>${hl(b)}</span></li>`).join("")}</ul>` : ""}
      ${(more || []).length ? `<h4>${esc(g.name)}은 보통</h4><ul>${more.map((x) => `<li><span>${hl(x)}</span></li>`).join("")}</ul>` : ""}</div>`;
    return `<div class="pd-block" id="prosBlock"><div class="pd-block__head"><h2>좋은 점과 아쉬운 점</h2><span>${own && (c.peers || []).length ? `비슷한 상품 ${c.peers.length + 1}개를 견줌` : "이 종류 보험 기준"}</span></div>
      <div class="pd-pc">${col("is-good", "좋은 점", c.good, g.good)}${col("is-bad", "아쉬운 점", c.bad, g.bad)}</div>
      ${own ? '<p class="pd-facts__note">요약서와 협회 비교공시에서 확인한 값만으로 정리했습니다. 확인하지 못한 장단점이 더 있을 수 있습니다.</p>' : '<p class="pd-facts__note">이 상품만의 장단점은 자료에서 확인하지 못해, 이 종류 보험의 일반적인 내용을 적었습니다.</p>'}</div>`;
  }
  /* 가격 자료 — 월 보험료 예시, 보험가격지수(업계 평균 100), 해지 환급률 */
  const won = (n) => `${Number(n).toLocaleString("ko-KR")}원`;
  const ab = (x) => (x.about ? "약 " : "");
  const span = (a) => (a[0] === a[1] ? `${a[0]}` : `${a[0]}~${a[1]}`);
  function premText(p) {
    const x = (p.price || {}).prem;
    if (!x) return "";
    const both = [x.m && `${x.f ? "남 " : /여자/.test(x.basis) ? "여 " : ""}${ab(x) + won(x.m)}`, x.f && `${x.m || !/여자/.test(x.basis) ? "여 " : ""}${ab(x) + won(x.f)}`].filter(Boolean).join("<br>");
    return `<b>${both}</b><small>${esc(x.basis)}${x.pack ? `<br>${esc(x.pack)}` : ""}</small>`;
  }
  function idxText(p) {
    const x = (p.price || {}).idx;
    return x ? `<b>${x.f ? "남 " : ""}${span(x.m)}${x.f ? `<br>여 ${span(x.f)}` : ""}</b>` : "";
  }
  function yearText(v) {
    const m = /^(\S+원) \((.*)\)$/.exec(v || "");
    return m ? `<b>${esc(m[1])}</b><small>${esc(m[2])}</small>` : esc(v || "");
  }
  function r10Text(p) {
    const x = p.price || {};
    return x.r10 === undefined ? "" : `<b>${x.r10}%</b>`;
  }
  function priceNotes(c) {
    const me = c.self.price || {};
    if (!me.idx || (c.good || []).concat(c.bad || []).some(([a]) => /보장에 비해/.test(a))) return [];
    return [["가격 수준(보험가격지수)", `남자 <b>${span(me.idx.m)}</b>${me.idx.f ? `, 여자 <b>${span(me.idx.f)}</b>` : ""}. 업계 평균이 100이며 낮을수록 보장에 비해 쌉니다.`]];
  }
  /* 표의 규칙: 다른 줄만 먼저 보여 주고, 모두 같은 값은 아래에 한 번만 적는다.
     유리한 칸은 형광펜, 불리하거나 못 찾은 칸은 빨간 글씨. 어느 쪽이 유리한지 분명한 줄(가격지수·나이 등)에만 칠한다. */
  function cmpTable(c, who) {
    // 이 상품의 문서가 없으면 빈 칸만 늘어놓게 되므로 비교 상품만 보여 준다
    const mine = !!c.self.doc || !!(c.self.cov || []).length || !!c.self.age;
    const cols = mine ? [c.self, ...(c.peers || [])] : (c.peers || []);
    const meAt = mine ? 0 : -1, price = (p) => p.price || {}, hand = (p, k) => (p.hand || {})[k] || "";
    const list = (v) => (v || []).map(esc).join(", ");
    const won1 = (v) => Number((/([\d,]+)원/.exec(v || "") || ["", ""])[1].replace(/,/g, "")) || null;
    const handRows = c.hand_rows || [];
    // [이름, 칸 내용, 견줄 값(선택), 낮을수록 유리(선택)]
    const rows = [
      ["월 보험료 예시", premText], ["보험가격지수 (평균 100)", idxText, (p) => price(p).idx && price(p).idx.m[0], true],
      ["10년 뒤 해지하면 돌려받는 비율", r10Text, (p) => price(p).r10, false],
      ...handRows.filter(([k]) => k === "year_prem").map(([k, l]) => [l, (p) => yearText(hand(p, k))]),
      ...handRows.filter(([k]) => k !== "year_prem").map(([k, l]) => [l, (p) => yearText(hand(p, k)) || ""]),
      ["가입연령", (p) => (p.age && p.age[1] ? `${p.age[0]}~${p.age[1]}세` : ""), (p) => p.age && p.age[1], false],
      ["보험기간", (p) => list(p.term)], ["내는 기간", (p) => list(p.pay)], ["갱신", (p) => esc(p.renew || "")],
    ].filter(([, f]) => cols.some((p) => f(p)));
    const none = '<span class="dim">문서 없음</span>';
    const cover = (k) => (p) => { const a = (p.amt || {})[k]; return a ? `<b>${esc(a[0])}</b><small>${esc(a[1])}</small>` : (p.cov || []).includes(k) ? "<b>보장</b><small>금액은 요약서에 없음</small>" : ""; };
    const covers = (c.rows || []).map(([k, l]) => [l, cover(k)]).concat((c.fact_rows || []).map(([k, l]) => [l, (p) => ((p.facts || []).includes(k) ? "<b>해당</b>" : "")]));
    const plain = (h) => h.replace(/<small>.*?<\/small>/g, "");
    const same = [], diff = [], diffCov = [];
    const split = (into) => (r) => {
      const v = cols.map((p) => r[1](p));
      (cols.length > 1 && v.every((x) => x && plain(x) === plain(v[0]) && (into !== diffCov || !/금액은 요약서에 없음/.test(x) || v.every((y) => /금액은 요약서에 없음/.test(y)))) ? same : into).push([r, v]);
    };
    rows.forEach(split(diff)); covers.forEach(split(diffCov));
    const mark = (r, v, i, isCov) => {
      const h = v[i];
      // 절반 넘는 상품에 있는데 여기만 못 찾은 칸을 빨갛게
      if (!h) return cols[i].doc || (cols[i].cov || []).length ? `<span class="${v.filter(Boolean).length * 2 > cols.length ? "pd-cmp__no" : "dim"}">확인 안 됨</span>` : none;
      if (isCov) return v.filter(Boolean).length === 1 && cols.length > 2 ? h.replace(/<b>(.*?)<\/b>/, '<mark class="hl"><b>$1</b></mark>') : h;
      if (!r[2]) return h;
      const n = cols.map(r[2]), ok = n.filter((x) => x != null);
      if (ok.length < 2 || n[i] == null || Math.min(...ok) === Math.max(...ok)) return h;
      const best = r[3] ? Math.min(...ok) : Math.max(...ok), worst = r[3] ? Math.max(...ok) : Math.min(...ok);
      return n[i] === best ? `<mark class="hl"><b>${h}</b></mark>` : n[i] === worst ? `<span class="pd-cmp__no">${h}</span>` : h;
    };
    const line = (isCov, LIMIT) => ([r, v], n) => `<tr${n >= LIMIT ? " data-more hidden" : ""}><th scope="row">${esc(r[0])}</th>${cols.map((p, i) => `<td${i === meAt ? ' class="is-me"' : ""}>${mark(r, v, i, isCov)}</td>`).join("")}</tr>`;
    const group = (t) => `<tr class="ft-group"><th scope="rowgroup">${t}</th><td colspan="${cols.length}"></td></tr>`;
    // 많은 회사에서 확인되지만 서로 다른 보장부터
    diffCov.sort((a, b) => b[1].filter((x) => /<b>(?!보장)/.test(x)).length - a[1].filter((x) => /<b>(?!보장)/.test(x)).length);
    const LIMIT = 10, sameText = (h) => h.replace(/<small>금액은 요약서에 없음<\/small>/, "").replace(/^<b>(보장|해당)<\/b>$/, "");
    return `<div class="pd-block" id="cmpTable"><div class="pd-block__head"><h2>${mine ? "다른 회사와 비교" : "비슷한 상품끼리 비교"}</h2><span>${esc(who)}</span></div>
      ${c.hand_note ? `<p class="pd-cmp__key">${hl(c.hand_note)}</p>` : ""}
      ${same.length ? `<div class="pd-cmp__same"><b>${cols.length}개 상품이 모두 같음</b><ul>${same.map(([r, v]) => { const t = sameText(v[0]); return `<li>${esc(r[0])}${t ? `<span>${t}</span>` : ""}</li>`; }).join("")}</ul></div>` : ""}
      ${diff.length + diffCov.length ? `<div class="pd-cmp" tabindex="0" role="region" aria-label="다른 회사 상품과 비교표"><table><thead><tr><th scope="col">다른 점</th>${cols.map((p, i) =>
        `<th scope="col"${i === meAt ? ' class="is-me"' : ""}>${i === meAt ? `<small>지금 보는 상품</small>${insBrand(p.in, { cls: "ins-brand--lg" })}` : `<a href="${ROOT}product.html?k=${esc(p.k)}">${insBrand(p.in, { cls: "ins-brand--lg" })}</a>`}<span>${esc(p.n)}</span></th>`).join("")}</tr></thead><tbody>
        ${diff.length ? group("보험료와 조건") + diff.map(line(false, 99)).join("") : ""}
        ${diffCov.length ? group("보장") + diffCov.map(line(true, LIMIT)).join("") : ""}
      </tbody></table></div>` : ""}
      ${c.table === "fire" ? `<a class="btn-v3 btn-v3--ghost btn-v3--sm" href="${ROOT}fire.html">주택화재보험 전체 비교표</a>` : ""}
      ${diffCov.length > LIMIT ? `<button class="btn-v3 btn-v3--ghost btn-v3--sm" type="button" id="cmpMore">다른 보장 ${diffCov.length - LIMIT}개 더 보기</button>` : ""}
      <p class="pd-facts__note"><mark class="hl">형광펜</mark>은 비교한 상품 중 가장 유리하거나 이 상품에만 있는 것, <span class="pd-cmp__no">빨간 글씨</span>는 가장 불리하거나 다른 상품에는 대부분 있는데 요약서에서 찾지 못한 것입니다. 찾지 못했다고 보장이 없다는 뜻은 아닙니다.</p>
      ${cols.some((p) => price(p).prem || hand(p, "year_prem")) ? '<p class="pd-facts__note">보험료는 각 회사 요약서나 협회 비교공시에 실린 예시이며 조건이 서로 다릅니다. 금액만 놓고 비교하지 말고 칸 아래 조건을 함께 보세요.</p>' : ""}
      ${cols.some((p) => p.amt) ? '<p class="pd-facts__note">보장금액은 요약서에 실린 예시 가입금액 기준입니다. 가입할 때 정하는 금액에 따라 달라지므로 금액이 크다고 더 좋은 상품은 아닙니다.</p>' : ""}
      <p class="pd-facts__note">자동으로 읽은 내용이라 틀릴 수 있으니 가입 전에 약관을 확인하세요.</p></div>`;
  }
  /* 내 조건으로 계산(js/sim.js) — 자료가 있는 상품에서만 받는다 */
  function fillSim() {
    const c = state.cmp, box = document.getElementById("simBox");
    if (!c || !box) return;
    const ages = [c.self, ...(c.peers || [])].some((p) => (p.price || {}).ages), storm = (c.hand_rows || []).some(([k]) => k === "storm_total");
    if (!ages && !storm && c.table !== "fire") return;
    const go = () => {
      if (storm) window.LISim.storm(box, c);
      else if (c.table === "fire") fetchJSON(`${ROOT}data/site/cmptable/home_fire.json`).then((t) => window.LISim.fire(box, t, c.k)).catch(() => {});
      else window.LISim.person(box, c);
    };
    if (window.LISim) { go(); return; }
    if (state.simLoading) return;
    state.simLoading = true;
    const s = document.createElement("script");
    s.src = `${ROOT}js/sim.js?v=20261224a`; s.onload = fillSim;
    document.body.append(s);
  }
  function fillCmp() {
    const box = document.getElementById("cmpBox");
    if (!box || !state.cmp) return;
    box.innerHTML = cmpHTML(state.cmp);
    fillSim(); fillCases();
    if (!state.sum) fillSum();
    if ((state.cmp.peers || []).length >= 2) {
      state.peers = state.cmp.peers.slice(0, 3).map((p) => ({ k: p.k, i: p.i, in: p.in, n: p.n, st: "판매중" }));
      updatePeers();
    }
    const more = document.getElementById("cmpMore");
    if (more) more.addEventListener("click", () => { box.querySelectorAll("[data-more]").forEach((r) => { r.hidden = false; }); more.remove(); });
  }

  function sumHTML(s, d) {
    const parts = [];
    parts.push(sumFacts(s, d));
    if (goodLead(s.lead)) parts.push(`<p class="pd-sum__lead">${esc(s.lead)}</p>`);
    const bens = (s.benefits || []).filter((b) => b && b.n);
    if (bens.length) {
      parts.push(`<section class="pd-sum__sec"><h3>핵심 보장<em>${bens.length}개</em></h3>${bens.slice(0, 7).map((b) =>
        `<div class="pd-sum__ben"><div class="pd-sum__ben-h"><b>${esc(b.n)}</b>${b.a ? `<em>${esc(b.a)}</em>` : ""}</div>${b.d ? `<p>${esc(b.d)}</p>` : ""}</div>`).join("")}</section>`);
    }
    parts.push(sumSec("지급 한도·자기부담금", s.limits, { max: 3 }));
    parts.push(sumSec("주요 면책", s.excl, { max: 3, tag: "보장하지 않음", tagClass: "pd-sum__tag--excl", count: true }));
    parts.push(sumSec("감액·대기기간", s.reduc, { max: 2, count: true }));
    parts.push(sumSec("가입 전 유의사항", s.caution, { max: 2 }));
    parts.push(sumSec("상품 특이사항", s.feat, { max: 2 }));
    if ((s.sections || []).length) {
      parts.push(`<details class="pd-sum__full" id="sumFull"><summary>전문 보기 — 상품요약서 전체 구조</summary><div class="pd-sum__doc" id="sumDoc">${window.LI && window.LI.skel ? window.LI.skel(3) : '<p class="pd-sum__skel">불러오는 중…</p>'}</div></details>`);
    }
    const src = s.src || {};
    parts.push(`<p class="pd-sum__foot">출처: ${esc(src.kind || "상품요약서")}${src.sale ? " · " + esc(src.sale) + " 기준" : ""}${src.url ? ` · <a href="${esc(src.url)}" target="_blank" rel="noopener">PDF 원문</a>` : ""}${src.text ? ` · <a href="${esc(src.text)}" target="_blank" rel="noopener"${/\.r2\.dev\//.test(src.text) ? ' data-view="상품요약서"' : ""}>추출 텍스트</a>` : ""}<br>요약은 원문 문장을 그대로 옮겨 구조만 잡았습니다. 가입 전 약관 원문을 확인하세요.</p>`);
    return parts.join("");
  }

  function sumDocHTML(s) {
    const blocks = (s.sections || []).map((sec) => {
      const head = sec.h ? `<h4>${esc(sec.h)}</h4>` : "";
      const paras = (sec.p || []).map((p) => `<p>${esc(p)}</p>`).join("");
      const tables = (sec.t || []).map((rows) => {
        const body = rows.slice(0, 14).map((r, i) => {
          const cells = r.filter((c) => c !== "").slice(0, 4);
          if (!cells.length) return "";
          return `<tr>${cells.map((c, j) => (i === 0 && j === 0 ? `<th>${esc(c)}</th>` : `<td>${esc(c)}</td>`)).join("")}</tr>`;
        }).join("");
        return `<table><tbody>${body}</tbody></table>`;
      }).join("");
      if (!head && !paras && !tables) return "";
      return `<section>${head}${paras}${tables}</section>`;
    }).join("");
    return blocks || `<p class="pd-sum__skel">요약서에서 구획을 찾지 못했습니다. 위 PDF 원문을 확인하세요.</p>`;
  }

  function fillSum() {
    const body = document.getElementById("sumBody");
    const srcEl = document.getElementById("sumSrc");
    if (!body || !state.detail) return;
    const s = state.sum;
    const block = document.getElementById("sumBlock");
    if (block) block.hidden = !s && !!state.cmp;      // 특징 블록이 같은 내용을 이미 말한다
    if (!s) {
      const d = state.detail;
      body.innerHTML = `<div class="pd-sum__facts">
          <div class="pd-sum__fact"><span>판매 상태</span><b>${esc(d.status || "—")}</b></div>
          <div class="pd-sum__fact"><span>공시 분류</span><b>${esc([d.group, d.kind].filter(Boolean).join(" · ") || "미확보")}</b></div>
          <div class="pd-sum__fact"><span>가입연령</span><b>${esc(ageText(d.age, d.age_note))}</b></div>
        </div>
        <p class="pd-sum__foot">이 상품의 요약서 텍스트를 아직 구조화하지 못했습니다. ${tip("상품요약서 PDF가 아직 색인되지 않았거나, PDF에 글자 정보가 없어(스캔본) 구조화하지 못한 경우입니다. 아래 가입시기별 약관에서 원문을 열 수 있습니다.", "요약이 없는 이유")} 원문은 아래 '가입시기별 약관'에서 찾을 수 있습니다.</p>`;
      if (srcEl) srcEl.textContent = "요약서 구조화 전";
      return;
    }
    body.innerHTML = sumHTML(s, state.detail);
    if (srcEl) srcEl.textContent = `${s.src.kind || "상품요약서"}${s.src.sale ? " " + s.src.sale : ""} · 구조화 요약`;
    const det = document.getElementById("sumFull");
    if (det) det.addEventListener("toggle", () => {
      const doc = document.getElementById("sumDoc");
      if (det.open && doc && doc.dataset.done !== "1") {
        doc.innerHTML = sumDocHTML(s);
        doc.dataset.done = "1";
      }
    });
  }

  function render() {
    const d = state.detail, cat = state.cat;
    const docs = { t: 0, m: 0, s: 0 };
    d.versions.forEach((v) => Object.entries(v.docs || {}).forEach(([k, arr]) => { if (k in docs) docs[k] += arr.length; }));
    const lT = latestDoc(d, "t"), lM = latestDoc(d, "m"), lS = latestDoc(d, "s");
    const tags = d.tags || [];

    app.innerHTML = `
      <section class="container pd-head">
        <div class="breadcrumb">
          <a href="${ROOT}index.html">홈</a><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="m9 6 6 6-6 6"/></svg>
          <a href="${ROOT}products.html">상품 탐색</a><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="m9 6 6 6-6 6"/></svg>
          ${cat ? `<a href="${ROOT}products.html?c=${esc(cat.id)}">${esc(cat.name)}</a><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="m9 6 6 6-6 6"/></svg>` : d.c === "other" ? `<a href="${ROOT}products.html?c=all">기타 상품</a><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="m9 6 6 6-6 6"/></svg>` : ""}
          <span>${insBrand(d.in)}</span>
        </div>
        <div class="pd-head__main">
          <span class="pd-head__logo">${logoHTML({ name: d.in, logo: state.logo, symbol: state.symbol }, "", "logo")}</span>
          <div style="min-width:0">
            <h1>${esc(d.n)}</h1>
            <div class="pd-head__sub">
              <b style="color:var(--ink)">${insBrand(d.in)}</b>
              ${d.group ? `<span>· ${esc(d.group)}</span>` : ""}
              ${d.kind ? `<span>· ${esc(d.kind)}</span>` : ""}
              ${(d.codes || []).length && (d.codes[0] || "").length < 26 ? `<span>· 코드 ${esc(d.codes.slice(0, 2).join(", "))}${d.codes.length > 2 ? ` 외 ${d.codes.length - 2}` : ""}</span>` : ""}
              ${statusBadge(d.status)}
            </div>
            ${(() => {
                const other = (state.meta.insurers || []).find((x) => x.id !== d.i && x.name.replace(/\s/g, "").length > 3 && d.n.replace(/\s/g, "").includes(x.name.replace(/\s/g, "")));
                return other ? `<div class="pd-attr-note">상품명에 표기된 보험사는 <b>${insBrand(other.name)}</b>인데, 공시 수집 귀속은 <b>${insBrand(d.in)}</b>입니다. 공시 원문에서 판매사를 확인하세요.</div>` : "";
              })()}
            ${(d.variants || []).length ? `<div class="pd-variants">같은 상품의 다른 유형 ${d.variants.length + 1}개 — ${esc(d.variants.slice(0, 2).join(" / "))}${d.variants.length > 2 ? " 외" : ""}</div>` : ""}
          </div>
          <div class="pd-head__actions">
            ${window.LI && window.LI.likeBtn ? window.LI.likeBtn('product:' + d.k, { title: d.n, subtitle: (d.in || '') + (d.status ? ' · ' + d.status : ''), url: location.origin + location.pathname }) : ''}
            <button class="btn-v3 btn-v3--ghost btn-v3--sm" type="button" id="pickBtn">비교 담기</button>
            <a class="btn-v3 btn-v3--sm" href="${ROOT}claim.html?product=${esc(d.k)}&category=${esc(d.c)}">이 상품으로 청구 판정</a>
            ${lT || lS ? window.LI.docLink((lT || lS).url, "btn-v3 btn-v3--sm", window.LI.siteOnly((lT || lS).url) ? "공시실에서 찾기" : "최신 원문 열기") : ""}
          </div>
        </div>
        ${docDownloadBar(d, lT, lM, lS)}
        <div class="pd-stats">
          <div class="pd-stat"><div class="pd-stat__k">최근 판매 개시</div><div class="pd-stat__v">${fmtSaleDate(d.versions[0]?.s) || "—"}</div></div>
          <div class="pd-stat"><div class="pd-stat__k">판매기간</div><div class="pd-stat__v"><span data-roll="${d.versions.length}">0</span><small>개</small></div></div>
          <div class="pd-stat"><div class="pd-stat__k">공시 문서</div><div class="pd-stat__v"><span data-roll="${docs.t + docs.m + docs.s}">0</span><small>건</small></div></div>
          <div class="pd-stat"><div class="pd-stat__k">가입연령</div><div class="pd-stat__v" style="font-size:${d.age ? "20px" : "15px"}">${esc(ageText(d.age, d.age_note))}</div></div>
        </div>
      </section>
      <section class="container"><div id="pubBlock"></div></section>

      <section class="container pd-layout">
        <div>
          <div id="cmpBox"></div>
          <div id="simBox"></div>
          <div class="pd-block" id="sumBlock">
            <div class="pd-block__head"><h2>상품 요약</h2><span id="sumSrc">상품요약서 구조화</span></div>
            <div id="sumBody"></div>
            <div class="pd-tags">${tags.map((t) => `<span class="badge-v3 badge-v3--line">${esc(t)}</span>`).join("")}</div>
          </div>

          ${state.cov === false ? "" : `<div class="pd-block" id="covBlock">${covSectionHTML()}</div>`}

          <div class="pd-block" id="periods">
            <div class="pd-block__head"><h2>가입시기별 약관 ${tip("같은 상품도 판매기간이 바뀌면 약관이 개정됩니다. 가입일을 입력하면 해당 판매기간을 바로 찾아 강조하고, AI 상담용 약관 패키지(.md)를 내려받을 수 있습니다.", "가입시기별 약관")}</h2><span>판매기간 ${fmtNum(d.versions.length)}개</span></div>
            <div id="periodsBody">${renderVersions(d)}</div>
          </div>

          <div class="pd-block">
            <div class="pd-block__head"><h2>보장·가입 스펙</h2><span>${tip("확보된 값만 표시합니다. 미확보인 항목은 그대로 둡니다.", "스펙 표시 범위")}</span></div>
            <table class="spec-table">
              <tbody>
                <tr><th>보험사</th><td>${insBrand(d.in)}</td></tr>
                <tr><th>공시 분류</th><td>${esc([d.group, d.kind].filter(Boolean).join(" · ") || "미확보")}</td></tr>
                ${tags.length ? `<tr><th>상품 유형</th><td>${tags.length ? tags.map((t) => `<span class="cmp-tag">${esc(t)}</span>`).join(" ") : '<span class="dim">상품명에서 확인된 유형 없음</span>'}</td></tr>` : ""}
                ${d.age || d.age_note ? `<tr><th>가입연령</th><td>${d.age ? `${esc(ageText(d.age, d.age_note))} <span class="dim">· ${esc(d.age_kind || "공시")} 기재 범위</span>` : `<span class="dim">${d.age_note ? esc(d.age_note) : "미확보 — 공시 원문에서 가입연령 표를 찾지 못했습니다"}</span>`}
                  ${d.age ? `<div class="spec-bar"><i style="left:${d.age[0]}%;width:${Math.max(2, (d.age[1] || 100) - d.age[0])}%"></i></div>` : ""}</td></tr>` : ""}
                ${(d.pay || []).length ? `<tr><th>납입기간</th><td>${(d.pay || []).length ? d.pay.map((t) => `<span class="cmp-tag">${esc(t)}</span>`).join(" ") : '<span class="dim">미확보 — 상품요약서 납입기간 표기를 찾지 못했습니다</span>'}</td></tr>` : ""}
                ${(d.term || []).length ? `<tr><th>보험기간·만기</th><td>${(d.term || []).length ? d.term.map((t) => `<span class="cmp-tag">${esc(t)}</span>`).join(" ") : '<span class="dim">미확보 — 상품요약서 보험기간 표기를 찾지 못했습니다</span>'}</td></tr>` : ""}
                ${d.renew ? `<tr><th>갱신주기</th><td>${d.renew ? `<span class="cmp-cell-strong">${esc(d.renew)}</span>` : '<span class="dim">미확보 — 상품요약서에 갱신 표기가 없습니다</span>'}</td></tr>` : ""}
                ${(() => {
                  const miss = [["가입연령", d.age || d.age_note], ["납입기간", (d.pay || []).length], ["보험기간", (d.term || []).length], ["갱신주기", d.renew]].filter((x) => !x[1]).map((x) => x[0]);
                  const why = (d.summary_docs || []).length ? "요약서에서 값을 찾지 못했습니다" : "이 상품의 요약서 글자를 아직 확보하지 못했습니다";
                  return miss.length ? `<tr><th>확인 못 한 항목</th><td><span class="dim">${miss.join(", ")} — ${why}</span></td></tr>` : "";
                })()}
                <tr><th>판매 상태</th><td>${statusBadge(d.status)}</td></tr>
                <tr><th>판매기간</th><td>${d.versions.length}개 · ${d.versions[0]?.s ? startText(d.versions[0].s) : "날짜 미상"}</td></tr>
                <tr><th>공시 문서</th><td>약관 ${docs.t} · 사업방법서 ${docs.m} · 상품요약서 ${docs.s}</td></tr>
                ${(d.variants || []).length ? `<tr><th>동일 상품 유형</th><td style="font-size:12px;font-weight:500">${esc(d.variants.slice(0, 3).join(" · "))}${d.variants.length > 3 ? ` 외 ${d.variants.length - 3}` : ""}</td></tr>` : ""}
                <tr><th>상품 코드</th><td class="mono" style="font-size:12px;word-break:break-all">${(() => {
                  const codes = d.codes || [];
                  if (!codes.length) return "미확보";
                  if (codes.every((c) => (c || "").length > 28)) return `생명보험협회 표준코드 ${codes.length}건`;
                  return esc(codes.filter((c) => (c || "").length <= 28).slice(0, 3).join(", ")) + (codes.length > 3 ? ` 외 ${codes.length - 3}` : "");
                })()}</td></tr>
              </tbody>
            </table>
          </div>

          <div class="pd-block">
            <div class="pd-block__head"><h2>공시 원문</h2><span>색인된 텍스트 ${fmtNum((d.summary_docs || []).length)}건</span></div>
            ${(d.summary_docs || []).length ? `<div>${d.summary_docs.map((s) => `
              <div class="orig-row">
                <div>
                  <b>${esc(s.title || "제목 미상")}</b>
                  <span>${esc(s.kind)}${s.date ? ` · ${fmtDate(s.date)}` : ""}</span>
                </div>
                <div class="orig-row__links">
                  ${s.pdf ? `<a class="doc-btn" href="${ROOT}${esc(s.pdf)}" data-view="${esc(s.title || "원문")}">PDF 보기</a>` : ""}
                  ${s.text && /\.r2\.dev\//.test(s.text) ? `<a class="doc-btn" href="${esc(s.text)}" target="_blank" rel="noopener" data-view="${esc(s.title || "원문")}">글자로 보기</a>` : ""}
                  ${s.url && !s.pdf ? window.LI.docLink(s.url, "doc-btn", "PDF ↗", s.title || "원문") : ""}
                </div>
              </div>`).join("")}</div>` : `<p style="font-size:12.5px;color:var(--ink-3)">색인 텍스트가 없는 이유 ${tip("이 상품에 연결된 색인 텍스트가 없습니다. 위 판매기간의 PDF나 보험사 공시실 링크에서 확인하세요.", "색인 텍스트가 없는 이유")}</p>`}
          </div>
          <div id="caseBox"></div>
        </div>

        <aside class="pd-aside">
          <div class="pd-aside__sticky">
            <div class="pd-card">
              <div class="pd-card__title">한눈에</div>
              <dl>
                <div><dt>보험사</dt><dd>${insBrand(d.in)}</dd></div>
                <div><dt>판매 상태</dt><dd>${esc(d.status || "—")}</dd></div>
                <div><dt>최근 개정</dt><dd>${fmtSaleDate(d.versions[0]?.s) || "—"}</dd></div>
                <div><dt>가입연령</dt><dd>${esc(ageText(d.age, d.age_note))}</dd></div>
                <div><dt>문서</dt><dd>${fmtNum(docs.t + docs.m + docs.s)}건</dd></div>
              </dl>
              <button class="btn-v3" type="button" id="asideCompare">유사 상품 ${state.peers.length}개와 비교</button>
              <div class="pd-card__note">비교 상품 선택 ${tip("같은 보종·다른 보험사 상품을 자동으로 골랐습니다. 비교 화면에서 바꿀 수 있습니다.", "비교 상품 선택")}</div>
            </div>
            <a class="pd-card pd-case-link" id="caseLink" href="${ROOT}cases.html" hidden>
              <div class="pd-card__title">지급분쟁 사례</div>
              <b>${esc(state.caseCat || "")} 사례 확인</b>
            </a>
            <a class="pd-card pd-case-link" id="insCaseLink" href="${ROOT}cases.html" hidden>
              <div class="pd-card__title">법원 결과 분류</div>
              <b id="insCaseTitle">법원 결과 분류 보기</b>
            </a>
            <a class="pd-card pd-case-link" href="${ROOT}claim.html?product=${esc(d.k)}&category=${esc(d.c)}">
              <div class="pd-card__title">내 사고에 해당하나?</div>
              <b>청구 판정에서 확인하기</b>
              <span>판정이 아니라 참고값입니다.</span>
            </a>
            <div class="pd-card">
              <div class="pd-card__title">공시 원문 바로가기</div>
              ${(() => { const own = localPdfFor(d, "t", lT && lT.period && lT.period.s); return own ? `<a class="side-doc" href="${ROOT}${esc(own.pdf)}" target="_blank" rel="noopener" data-view="${esc(own.title || "약관")}">약관 · ${fmtDate(own.date)} 기준 (바로 보기)</a>` : (lT ? window.LI.docLink(lT.url, "side-doc", `약관 · ${periodLabel(lT.period)} ↗`) : ""); })()}
              ${(() => { const own = localPdfFor(d, "m", lM && lM.period && lM.period.s); return own ? `<a class="side-doc" href="${ROOT}${esc(own.pdf)}" target="_blank" rel="noopener" data-view="${esc(own.title || "사업방법서")}">사업방법서 · ${fmtDate(own.date)} 기준 (바로 보기)</a>` : (lM ? window.LI.docLink(lM.url, "side-doc", `사업방법서 · ${periodLabel(lM.period)} ↗`) : ""); })()}
              ${(() => { const own = localPdfFor(d, "s", lS && lS.period && lS.period.s); return own ? `<a class="side-doc" href="${ROOT}${esc(own.pdf)}" target="_blank" rel="noopener" data-view="${esc(own.title || "상품요약서")}">상품요약서 · ${fmtDate(own.date)} 기준 (바로 보기)</a>` : (lS ? window.LI.docLink(lS.url, "side-doc", `상품요약서 · ${periodLabel(lS.period)} ↗`) : ""); })()}
              ${!lT && !lM && !lS ? '<div style="font-size:12px;color:var(--ink-3)">공시 파일 링크가 없습니다.</div>' : ""}
              <a class="side-doc" href="${esc((state.meta.insurers.find((x) => x.id === d.i) || {}).homepage || "#")}" target="_blank" rel="noopener">${insBrand(d.in)} 공시실 ↗</a>
            </div>
            <div class="pd-card">
              <div class="pd-card__title">같은 보종의 다른 상품</div>
              <div id="peerListBox">
              ${state.peers.length ? state.peers.map((p) => `
                <a class="pd-mini" href="${ROOT}product.html?k=${esc(p.k)}">
                  ${logoHTML(state.meta.insurers.find((x) => x.id === p.i) || { name: p.in })}
                  <span><span class="pd-mini__name">${esc(p.n)}</span><span class="pd-mini__meta">${esc(p.in)} · ${esc(p.st)}</span></span>
                </a>`).join("") : '<div style="font-size:12px;color:var(--ink-3)">비교할 다른 보험사 상품이 없습니다.</div>'}
              </div>
            </div>
          </div>
        </aside>
      </section>`;

    $("#moreExcerpt")?.addEventListener("click", () => {
      const el = $("#excerpt");
      el.classList.toggle("is-clamped");
      $("#moreExcerpt").childNodes[0].nodeValue = el.classList.contains("is-clamped") ? "전문 보기" : "접기";
    });
    function bindPeriods() {
      const box = $("#periodsBody");
      if (!box) return;
      box.querySelectorAll("[data-more]").forEach((b) => b.addEventListener("click", () => {
        const list = box.querySelector(`[data-morelist="${CSS.escape(b.dataset.more)}"]`);
        if (list) list.hidden = !list.hidden;
      }));
      box.querySelector("#allPeriods")?.addEventListener("click", () => {
        state.showAllPeriods = true;
        box.innerHTML = renderVersions(d);
        bindPeriods();
      });
      box.querySelector("#joinDateInput")?.addEventListener("change", (e) => {
        state.joinDate = e.target.value || "";
        state.joinMatch = state.joinDate ? matchJoinDate(d.versions, state.joinDate) : null;
        box.innerHTML = renderVersions(d);
        bindPeriods();
        const row = state.joinMatch ? box.querySelector(`[data-period-idx="${state.joinMatch.idx}"]`) : null;
        if (row) row.scrollIntoView({ behavior: "smooth", block: "nearest" });
      });
      box.querySelector("#joinDateClear")?.addEventListener("click", () => {
        state.joinDate = "";
        state.joinMatch = null;
        box.innerHTML = renderVersions(d);
        bindPeriods();
      });
      box.querySelector("#aiDownloadBtn")?.addEventListener("click", async (e) => {
        const btn = e.currentTarget, note = box.querySelector("#aiPkgNote");
        const prev = btn.textContent;
        btn.disabled = true; btn.textContent = "약관 정리 중…";
        try {
          const pkg = await buildAiPackage(d);
          const blob = new Blob([pkg.text], { type: "text/markdown;charset=utf-8" });
          const url = URL.createObjectURL(blob);
          const a = document.createElement("a");
          a.href = url; a.download = pkg.filename;
          document.body.appendChild(a); a.click(); a.remove();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
          if (note) note.textContent = pkg.hasText
            ? `${pkg.periodStr} 약관 원문과 AI 상담 프롬프트를 ${pkg.filename} 으로 내려받았습니다.`
            : `${pkg.periodStr} AI 상담 패키지(${pkg.filename})를 내려받았습니다. 원문 텍스트는 미확보라 문서 링크를 함께 담았습니다.`;
        } finally {
          btn.disabled = false; btn.textContent = prev;
        }
      });
      box.querySelector("#aiCopyBtn")?.addEventListener("click", async (e) => {
        const btn = e.currentTarget, note = box.querySelector("#aiPkgNote");
        const prev = btn.textContent;
        btn.disabled = true; btn.textContent = "복사 준비 중…";
        try {
          const pkg = await buildAiPackage(d);
          const okMsg = pkg.hasText
            ? "약관 원문과 AI 상담 프롬프트를 복사했습니다. 에이전트에 바로 붙여 넣으세요."
            : "AI 상담 프롬프트와 문서 링크를 복사했습니다(이 기간 원문 텍스트는 미확보).";
          if (navigator.clipboard && navigator.clipboard.writeText) {
            await navigator.clipboard.writeText(pkg.text);
          } else {
            const ta = document.createElement("textarea");
            ta.value = pkg.text; document.body.appendChild(ta); ta.select();
            document.execCommand("copy"); ta.remove();
          }
          if (note) note.textContent = okMsg;
        } catch (err) {
          if (note) note.textContent = "클립보드 복사에 실패했습니다. .md 내려받기를 이용해 주세요.";
        } finally {
          btn.disabled = false; btn.textContent = prev;
        }
      });
    }
    bindPeriods();
    $("#pickBtn").addEventListener("click", async () => {
      const pickBtn = $("#pickBtn"), M = window.LDSMotion || window.LdsMotion;
      try {
        const saved = JSON.parse(localStorage.getItem("insu.picked") || "[]");
        const savedCat = localStorage.getItem("insu.pickedCat") || "";
        // 암·뇌심장은 3대 진단비로 접힌다(products.html의 MERGED_INTO와 동일).
        const norm = (c) => ({ cancer: "critical_illness", brain_heart: "critical_illness" }[c] || c || "");
        // 비교는 같은 보종끼리만 한다. 다른 보종 상품이 담겨 있으면 비울지 먼저 묻는다.
        // 네이티브 confirm() 대신 페이지 안 다이얼로그를 쓴다: confirm()은 자동화·일부 인앱
        // 브라우저에서 자동 닫혀 "취소"로 처리돼 담기가 아무 피드백 없이 실패했다(2026-12-11).
        if (saved.length && savedCat && norm(savedCat) !== norm(d.c)) {
          const ok = await askClearBasket("다른 보종");
          if (!ok) return;
          localStorage.setItem("insu.picked", JSON.stringify([d.k]));
          localStorage.setItem("insu.pickedCat", d.c);
        } else {
          if (!saved.includes(d.k) && saved.length >= 4) { pickBtn.textContent = "비교는 최대 4개까지 담을 수 있습니다"; if (M && M.shake) M.shake(pickBtn); return; } const set = new Set(saved);
          set.add(d.k);
          localStorage.setItem("insu.picked", JSON.stringify([...set].slice(0, 4)));
          localStorage.setItem("insu.pickedCat", d.c);
        }
        pickBtn.textContent = "비교에 담았습니다";
        if (M && M.setButtonDone) M.setButtonDone(pickBtn, { resetAfter: 1600 });
      } catch (e) { /* ignore */ }
    });
    $("#asideCompare").addEventListener("click", () => {
      const ids = [d.k, ...state.peers.map((p) => p.k)].slice(0, 4);
      location.href = `${ROOT}compare.html?c=${encodeURIComponent(d.c)}&ids=${encodeURIComponent(ids.join(","))}`;
    });
    if (window.LI && window.LI.rollNumbers) window.LI.rollNumbers(app);   // §32-5 숫자 굴리기
    // 요약 블록은 렌더 뒤에 채운다(요약 JSON이 늦게 와도 화면은 이미 떠 있다)
    fillSum();
    fillCmp();
    fillCases();
    window.LI.brandsReady.then(() => { app.querySelectorAll(".pd-head .ins-brand,.pd-aside .ins-brand,.spec-table .ins-brand").forEach((e) => { const n = e.querySelector(".ins-brand__name"); if (n) e.outerHTML = insBrand(n.textContent); }); if (!state.brandDone) { state.brandDone = true; fillCmp(); } });
    // 렌더 경과를 페이지에 남긴다(운영 점검용 — 첫 화면이 언제 그려졌는지)
    document.documentElement.dataset.insuRendered = Math.round(performance.now());
    // 표준조건 보험료 블록은 첫 페인트 뒤에 — 이 페이지의 첫 렌더를 붙잡지 않게
    setTimeout(fillPub, 0);
    // 담보 보장표는 이미 받아 둔 경우에만 바로 연결한다(아직이면 covP 가 채운다)
    if (state.cov) bindCov();
  }

  boot();
  
})();
