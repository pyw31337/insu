#!/usr/bin/env python3
"""렛츠인슈 상품·약관 원본 카탈로그 수집기 (2026-12).

공식 공개 원천만 사용한다. 로그인·캡차·유료 결제·지역 우회는 하지 않는다.

수집 원천 (각 어댑터가 실제 응답을 근거로만 레코드를 만든다)
1. 삼성화재 상품공시실 — /vh/data/VH.HDIF0103.do (판매중+판매중지 전 상품, 판매기간별
   보험약관·사업방법서·상품요약서 PDF 경로를 그대로 제공)
2. DB손해보험 상품목록 및 기초서류 — /insuPcPbanFindProductStep2~4_AX.do
   (상품군 → 상품명 → 판매기간 → 기초서류 3종)
3. 생명보험협회 공시실 상품비교공시 — pub.insure.or.kr (생보 18개사 전 상품,
   판매일자별 상품요약서 FileDown 링크)
4. 생명보험협회 소비자포털 표준약관 — consumer.insure.or.kr (개정일별 표준약관 PDF)
5. 보험사 공시 페이지의 HTML 링크 수집(서버 렌더링되는 곳: 롯데손해보험·라이나생명 등)

산출물
- data/insu/source_cache/<source>.json  : 원천별 원본 수집 결과(재현용)
- data/insu_products_index.json         : 보험사별 상품 수 요약(경량, 즉시 로드)
- data/insu_products/<insurer_id>.json  : 보험사별 상품·판매기간·문서 링크(지연 로드)

사용
    python3 scripts/insu/harvest.py                 # 전체 원천
    python3 scripts/insu/harvest.py --only samsungfire,dbins
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
CACHE = DATA / "insu" / "source_cache"
OUT_INDEX = DATA / "insu_products_index.json"
OUT_DIR = DATA / "insu_products"

from robots_block import UA, is_blocked  # noqa: E402 — 수집기임을 숨기지 않는다
HEADERS = {"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"}

DOC_KINDS = {
    "policy_terms": "보험약관",
    "business_method": "사업방법서",
    "product_summary": "상품요약서",
    "product_description": "상품설명서",
}


def log(msg: str) -> None:
    print(msg, flush=True)


def session() -> requests.Session:
    s = requests.Session()
    s.headers.update(HEADERS)
    return s


def KST_now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def ymd(v: str | None) -> str | None:
    """20220101 / 2022.01.01 / 2022-01-01 → 2022-01-01"""
    if not v:
        return None
    d = re.sub(r"[^0-9]", "", str(v))
    if len(d) >= 8:
        return f"{d[:4]}-{d[4:6]}-{d[6:8]}"
    if len(d) == 6:
        return f"{d[:4]}-{d[4:6]}-01"
    return None


def is_open(end: str | None) -> bool:
    return end is None or end >= "9999-01-01" or end.startswith("9999")


# ---------------------------------------------------------------- 삼성화재
def harvest_samsungfire(s: requests.Session) -> dict:
    url = "https://www.samsungfire.com/vh/data/VH.HDIF0103.do"
    r = s.post(url, json={}, headers={"Content-Type": "application/json;charset=UTF-8",
                                      "tranId": "VH.HDIF0103"}, timeout=120)
    r.raise_for_status()
    body = r.json()["responseMessage"]["body"]
    rows = body["data"]["list"]
    log(f"[삼성화재] 상품공시 API 응답 {len(rows)}행")

    file_kinds = {1: "policy_terms", 2: "business_method", 3: "product_summary", 4: "product_description"}
    products: dict[str, dict] = {}
    for row in rows:
        code = (row.get("prdCode") or "").strip()
        if not code:
            continue
        name = (row.get("prdName") or "").strip()
        start, end = ymd(row.get("saleStDt")), ymd(row.get("saleEnDt"))
        p = products.get(code)
        if p is None:
            p = products[code] = {
                "code": code,
                "name": name,
                "group": (row.get("prdGun") or "").strip(),
                "kind": (row.get("prdGb") or "").strip(),
                "channel": (row.get("saleChannel") or "").strip(),
                "versions": [],
            }
        # 상품명이 여러 버전에서 미세하게 달라지므로 가장 최근 것을 대표명으로 둔다
        if start and (not p["versions"] or start >= max(v["sale_start"] or "" for v in p["versions"])):
            p["name"] = name
        docs = []
        for i, kind in file_kinds.items():
            path = (row.get(f"prdfilename{i}") or "").strip()
            if not path:
                continue
            docs.append({"kind": kind, "url": urljoin("https://www.samsungfire.com", path)})
        p["versions"].append({
            "sale_start": start,
            "sale_end": end,
            "status": "판매중" if is_open(end) else "판매중지",
            "channel": (row.get("saleChannel") or "").strip(),
            "docs": docs,
        })
    for p in products.values():
        p["versions"].sort(key=lambda v: v["sale_start"] or "")
    log(f"[삼성화재] 상품 {len(products)}개 / 판매기간 {sum(len(p['versions']) for p in products.values())}건")
    return {
        "source": "삼성화재 상품공시실",
        "source_url": "https://www.samsungfire.com/vh/page/VH.REIF0011.do",
        "insurer_id": "insurer-001",
        "insurer": "삼성화재",
        "products": list(products.values()),
    }


# ---------------------------------------------------------------- DB손해보험
DB_GROUPS = [
    ("자동차보험", "99", x) for x in ("개인용", "업무용", "영업용", "기타")
] + [
    ("장기보험", ch, k)
    for ch, kinds in [
        ("Off-Line", ("간병", "건강", "상해", "연금", "운전자", "재물", "저축", "질병")),
        ("TM/CM", ("간병", "건강", "상해", "연금", "운전자", "재물", "저축", "질병")),
        ("방카슈랑스", ("간병", "건강", "상해", "연금", "운전자", "재물", "저축", "질병", "기타")),
    ]
    for k in kinds
] + [
    ("장기보험", "99", x) for x in ("통합보험", "제도성특약")
] + [
    ("일반", "99", x) for x in ("상해", "종합", "화재", "기타")
] + [
    ("퇴직보험", "99", "전체"), ("퇴직연금", "99", "전체"),
]

DB_DOC = {"BIZ_MDDC_FINM": "business_method", "CNSL_SMAR_FINM": "product_summary", "INPL_FINM": "policy_terms"}


DB_BASE = "https://www.idbins.com"


def harvest_dbins(s: requests.Session) -> dict:
    """DB손해보험: 상품군→상품명→판매기간(SQNO)→기초서류 3종.

    단계별 결과를 캐시에 남겨 중단되어도 이어서 진행한다(멱등).
    """
    base = DB_BASE
    hdr = {"Referer": f"{base}/FWMAIV1534.do", "Content-Type": "application/json;charset=UTF-8"}
    stage23_path = CACHE / "dbins_stage23.json"
    stage4_path = CACHE / "dbins_stage4.json"
    stage23 = json.loads(stage23_path.read_text(encoding="utf-8")) if stage23_path.exists() else None
    stage4: dict = json.loads(stage4_path.read_text(encoding="utf-8")) if stage4_path.exists() else {}

    if stage23 is None:
        s.get(f"{base}/FWMAIV1534.do", timeout=30)
        products: dict[str, dict] = {}
        for group, channel, kind in DB_GROUPS:
            try:
                r = s.post(f"{base}/insuPcPbanFindProductStep2_AX.do", json={
                    "arc_knd_lgcg_nm": group, "sl_chn_nm": channel,
                    "arc_knd_mdcg_nm": kind, "arc_pdc_sl_yn": "1"}, headers=hdr, timeout=30)
                names = [x.get("PDC_NM") for x in (r.json().get("result") or []) if x.get("PDC_NM")]
            except Exception as e:  # noqa: BLE001
                log(f"[DB손보] 상품군 {group}/{channel}/{kind} 실패: {e}")
                continue
            for name in names:
                key = f"{group}|{channel}|{kind}|{name}"
                p = products.setdefault(key, {
                    "name": name, "group": group,
                    "kind": f"{kind}·{channel}" if channel != "99" else kind,
                    "channel": channel, "versions": [],
                })
                try:
                    r3 = s.post(f"{base}/insuPcPbanFindProductStep3_AX.do",
                                json={"pdc_nm": name, "arc_pdc_sl_yn": "1"}, headers=hdr, timeout=30)
                    versions = r3.json().get("result") or []
                except Exception as e:  # noqa: BLE001
                    log(f"[DB손보] 판매기간 {name} 실패: {e}")
                    continue
                known = {v.get("sale_start") for v in p["versions"]}
                for v in versions:
                    start, end = ymd(v.get("SL_STR_DT")), ymd(v.get("SL_FIN_DT"))
                    if start in known or not v.get("SQNO"):
                        continue
                    p["versions"].append({"sale_start": start, "sale_end": end,
                                          "status": "판매중" if is_open(end) else "판매중지",
                                          "sqno": v.get("SQNO")})
                    known.add(start)
        stage23 = list(products.values())
        stage23_path.write_text(json.dumps(stage23, ensure_ascii=False), encoding="utf-8")
        log(f"[DB손보] 상품 {len(stage23)}개 / 판매기간 {sum(len(p['versions']) for p in stage23)}건")

    # 3단계: SQNO → 기초서류 (캐시에 없는 것만)
    from concurrent.futures import ThreadPoolExecutor
    todo = [v for p in stage23 for v in p["versions"] if str(v["sqno"]) not in stage4]
    log(f"[DB손보] 기초서류 조회 대상 {len(todo)}건 (캐시 {len(stage4)}건)")

    def step4(v):
        loc = requests.Session()
        loc.headers.update(HEADERS)
        try:
            r4 = loc.post(f"{base}/insuPcPbanFindProductStep4_AX.do",
                          json={"sqno": v["sqno"], "arc_pdc_sl_yn": "1"}, headers=hdr, timeout=25)
            rows = r4.json().get("result") or []
        except Exception:  # noqa: BLE001
            return None
        row = rows[0] if rows else {}
        return {"row": row, "sqno": str(v["sqno"])}

    done = 0
    with ThreadPoolExecutor(max_workers=6) as pool:
        for res in pool.map(step4, todo):
            done += 1
            if res:
                stage4[res["sqno"]] = res["row"]
            if done % 2048 == 0 or done == len(todo):
                stage4_path.write_text(json.dumps(stage4, ensure_ascii=False), encoding="utf-8")
                log(f"  {done}/{len(todo)} · 캐시 {len(stage4)}건")
            if done % 200 == 0:
                stage4_path.write_text(json.dumps(stage4, ensure_ascii=False), encoding="utf-8")

    products_out = []
    for p in stage23:
        versions = []
        for v in p["versions"]:
            row = stage4.get(str(v["sqno"])) or {}
            docs = []
            for field, dkind in DB_DOC.items():
                fn = (row.get(field) or "").strip()
                if fn:
                    docs.append({"kind": dkind,
                                 "url": f"{base}/cYakgwanDown.do?FilePath=InsProduct/{requests.utils.quote(fn)}"})
            if not docs:
                continue
            versions.append({**{k: v[k] for k in ("sale_start", "sale_end", "status")}, "docs": docs})
        if not versions:
            continue
        versions.sort(key=lambda v: v["sale_start"] or "")
        products_out.append({"code": f"dbins:{len(products_out)+1:05d}", "name": p["name"],
                             "group": p["group"], "kind": p["kind"], "channel": p["channel"],
                             "versions": versions})
    log(f"[DB손보] 상품 {len(products_out)}개 / 판매기간 {sum(len(p['versions']) for p in products_out)}건")
    return {
        "source": "DB손해보험 상품목록 및 기초서류(보험약관)",
        "source_url": "https://www.idbins.com/FWMAIV1534.do",
        "insurer_id": "insurer-003",
        "insurer": "DB손해보험",
        "products": products_out,
    }


# ---------------------------------------------------------------- 생명보험협회 상품비교공시
KLIA_HOST = "https://pub.insure.or.kr"
KLIA_LISTS = [
    ("/compareDis/prodCompare/assurance/listNew.do", "보장성"),
    ("/compareDis/prodCompare/saving/list.do", "저축성"),
]
KLIA_PRODUCT_RE = re.compile(
    r'l_prodNm_([A-Za-z0-9]+)"[^>]*>([^<]*)<.*?l_memberNm_\1"[^>]*>([^<]*)<', re.S)


def _klia_page(s: requests.Session, path: str, group: str, page: int) -> str:
    r = s.post(KLIA_HOST + path, data={
        "pageIndex": str(page), "search_columnArea": "simple", "search_prodGroup": group},
        timeout=90)
    r.raise_for_status()
    return r.text


_KLIA_TOKEN = re.compile(
    r'id="l_prodNm_([A-Za-z0-9]+)"[^>]*>\s*([^<]*)<'
    r'|id="l_memberNm_[A-Za-z0-9]+"[^>]*>\s*([^<]*)<'
    r'|id="l_memberCd_[A-Za-z0-9]+"[^>]*>\s*([^<]*)<'
    r'|<!-- 판매일자 -->\s*([0-9]{4}-[0-9]{2}-[0-9]{2})'
    r"|fn_fileDown\('(\d+)',\s*'(\d+)'\)"
)


def _parse_klia_page(html: str) -> list[dict]:
    """상품 라벨이 나오면 새 상품, 판매일자·FileDown 이 나오면 그 상품의 버전으로 붙인다."""
    body = html.split("<tbody>", 1)[-1].split("</tbody>", 1)[0]
    out: list[dict] = []
    cur: dict | None = None
    pending_date: str | None = None
    for m in _KLIA_TOKEN.finditer(body):
        code, pname, member, mcd, date, fno, seq = m.groups()
        if code:
            cur = {"code": code, "name": (pname or "").strip(), "member": "", "member_cd": "", "versions": []}
            out.append(cur)
            pending_date = None
        elif member is not None:
            if cur:
                cur["member"] = member.strip()
        elif mcd is not None:
            if cur:
                cur["member_cd"] = mcd.strip()
        elif date:
            pending_date = date
        elif fno and cur:
            cur["versions"].append({
                "sale_start": pending_date,
                "sale_end": None,
                "status": "판매중",
                "docs": [{"kind": "product_summary",
                          "url": f"{KLIA_HOST}/FileDown.do?fileNo={fno}&seq={seq}"}],
            })
    # 보험사명이 비어 있으면 상품명 접두어에서 보완
    for r in out:
        if not r["member"]:
            for cand in ("한화생명", "ABL생명", "삼성생명", "흥국생명", "교보생명", "iM라이프",
                         "미래에셋생명", "KDB생명", "DB생명", "동양생명", "메트라이프생명", "KB라이프생명",
                         "신한라이프생명", "처브라이프생명", "하나생명", "BNP파리바카디프생명",
                         "푸본현대생명", "농협생명", "라이나생명"):
                if r["name"].startswith(cand):
                    r["member"] = cand
                    break
    return out


def harvest_klia_pub(s: requests.Session) -> dict:
    """생명보험협회 공시실 상품비교공시 — 생보 18개사 전 상품, 판매일자별 상품요약서.

    카테고리 단위로 부분 결과를 캐시에 저장해 중단 후 이어서 수집한다.
    """
    part_path = CACHE / "klia_pub_partial.json"
    state = json.loads(part_path.read_text(encoding="utf-8")) if part_path.exists() else {"done": [], "products": {}}
    products: dict[str, dict] = state["products"]
    s.get(KLIA_HOST + "/", timeout=30)
    first = _klia_page(s, KLIA_LISTS[0][0], "", 1)
    all_groups = []
    for path, label in KLIA_LISTS:
        html = first if path == KLIA_LISTS[0][0] else _klia_page(s, path, "", 1)
        groups = re.findall(r'name="search_prodGroup"[^>]*value="(\d+)"[^>]*>\s*<span>([^<]+)</span>', html)
        all_groups += [(path, label, g, n) for g, n in groups]
    log(f"[생보협회] 카테고리 {len(all_groups)}개 (완료 {len(state['done'])}개)")

    for path, label, gcode, gname in all_groups:
        key = f"{label}|{gname}"
        if key in state["done"]:
            continue
        page, seen_last = 1, None
        added = 0
        while page <= 30:
            try:
                h = _klia_page(s, path, gcode, page)
            except Exception as e:  # noqa: BLE001
                log(f"[생보협회] {gname} p{page} 실패: {e}")
                break
            rows = _parse_klia_page(h)
            if not rows:
                break
            sig = tuple(r["code"] for r in rows)
            if sig == seen_last:
                break
            seen_last = sig
            for r in rows:
                p = products.setdefault(r["code"], {
                    "code": r["code"], "name": r["name"], "member": r["member"],
                    "member_cd": r["member_cd"], "group": f"{label}·{gname}",
                    "kind": gname, "channel": "", "versions": [],
                })
                known = {v.get("sale_start") for v in p["versions"]}
                for v in r["versions"]:
                    if v.get("sale_start") in known:
                        continue
                    p["versions"].append(v)
                    known.add(v.get("sale_start"))
                    added += 1
            page += 1
            time.sleep(0.1)
        state["done"].append(key)
        part_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        log(f"[생보협회] {label}·{gname}: {page-1}페이지 · +{added} 버전 (누적 상품 {len(products)})")

    by_member: dict[str, list] = {}
    for p in products.values():
        by_member.setdefault(p["member"], []).append(p)
    log(f"[생보협회] 상품 {len(products)}개 / 보험사 {len(by_member)}곳")
    return {
        "source": "생명보험협회 공시실 상품비교공시",
        "source_url": KLIA_HOST + "/compareDis/prodCompare/assurance/listNew.do",
        "by_member": by_member,
        "products": list(products.values()),
    }


# ---------------------------------------------------------------- 생보협회 표준약관
def harvest_klia_standards(s: requests.Session) -> dict:
    base = "https://consumer.insure.or.kr"
    rows = []
    for page in range(1, 8):
        try:
            r = s.get(f"{base}/info/standardTerms/list.do", params={"pageIndex": page}, timeout=60)
            r.raise_for_status()
        except Exception as e:  # noqa: BLE001
            log(f"[표준약관] p{page} 실패: {e}")
            break
        found = re.findall(
            r"([0-9]{4}-[0-9]{2}-[0-9]{2})</td>\s*<td[^>]*>\s*([^<]*표준약관[^<]*)\s*</td>.*?gfn_fileDown\('(\d+)',\s*'(\d+)'\)",
            r.text, re.S)
        if not found:
            break
        for date, title, fno, seq in found:
            rows.append({
                "date": date, "title": title.strip(),
                "url": f"{base}/fileDown.do?fileNo={fno}&seq={seq}",
                "raw": (fno, seq),
            })
        time.sleep(0.2)
    # 링크 형식이 다를 수 있어 gfn_fileDown 함수 정의로 실제 경로를 확인한다
    if rows:
        m = re.search(r"function gfn_fileDown\([^)]*\)\s*\{(.{0,400}?)\}", s.get(
            f"{base}/info/standardTerms/list.do", timeout=60).text, re.S)
        if m and "location" in m.group(1):
            path = re.search(r"['\"]([^'\"]*fileDown[^'\"]*)['\"]", m.group(1), re.I)
            if path:
                for r in rows:
                    fno, seq = r.pop("raw")
                    r["url"] = urljoin(base, path.group(1).replace("'+", "").replace("+'", "")) if False else r["url"]
    log(f"[표준약관] {len(rows)}건")
    return {"source": "생명보험협회 소비자포털 표준약관",
            "source_url": base + "/info/standardTerms/list.do",
            "insurer": "생명보험협회(표준약관)", "items": rows}


# ---------------------------------------------------------------- HTML 링크 수집(서버 렌더링 사이트)
HTML_TARGETS = [
    {
        "insurer_id": "insurer-007", "insurer": "롯데손해보험",
        "url": "https://www.lotteins.co.kr/web/C/D/H/cdh190.jsp",
        "doc_kind": None,  # 링크 문구로 판별
    },
    {
        "insurer_id": "insurer-023", "insurer": "라이나생명",
        "url": "https://www.lina.co.kr/disclosure/product-public-announcement/product-on-sales?key=0",
        "doc_kind": None,
    },
    {
        "insurer_id": "insurer-032", "insurer": "카디프생명",
        "url": "https://www.cardif.co.kr/disclosure/papag101.do",
        "doc_kind": None,
    },
]

KIND_WORDS = [
    ("policy_terms", ("약관",)),
    ("product_summary", ("상품요약서", "요약서")),
    ("business_method", ("사업방법서",)),
    ("product_description", ("상품설명서", "설명서")),
]


def _kind_of(text: str) -> str | None:
    for kind, words in KIND_WORDS:
        if any(w in text for w in words):
            return kind
    return None


def harvest_html_links(s: requests.Session) -> dict:
    out = []
    for t in HTML_TARGETS:
        try:
            r = s.get(t["url"], timeout=60)
            r.raise_for_status()
        except Exception as e:  # noqa: BLE001
            log(f"[HTML] {t['insurer']} 실패: {e}")
            continue
        html = r.text
        docs = []
        for href, label in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html, re.S | re.I):
            text = re.sub(r"<[^>]+>", " ", label)
            text = re.sub(r"\s+", " ", text).strip()
            url = urljoin(t["url"], href)
            low = url.lower()
            kind = _kind_of(text) or _kind_of(url)
            if not kind:
                continue
            if not (".pdf" in low or "down" in low or "file" in low):
                continue
            docs.append({"kind": kind, "url": url, "label": text[:120]})
        uniq = {d["url"]: d for d in docs}
        log(f"[HTML] {t['insurer']}: 문서 링크 {len(uniq)}건")
        out.append({**{k: v for k, v in t.items() if k != "doc_kind"},
                    "documents": list(uniq.values())})
    return {"source": "보험사 공시 페이지 HTML 링크", "targets": out}


# ---------------------------------------------------------------- KB손해보험
KB_BASE = "https://www.kbinsure.co.kr"
KB_LIST_FIELDS = ("devonTargetRow", "devonOrderBy", "gubun", "goodsNm", "onsaleYn", "bojongNo",
                  "bojongSeq", "search_onsale_yn", "search_bojong_no", "search_gubun", "search_goods_nm")
KB_KIND_BY_ALT = (("보험약관", "policy_terms"), ("약관", "policy_terms"),
                  ("사업방법서", "business_method"), ("상품요약서", "product_summary"),
                  ("상품설명서", "product_description"), ("설명서", "product_description"))


def _kb_form(**kw) -> dict:
    d = {k: "" for k in KB_LIST_FIELDS}
    d["devonTargetRow"] = "1"
    d.update(kw)
    return d


def harvest_kbins(s: requests.Session) -> dict:
    """KB손해보험 상품목록(약관) — 10건 단위 목록 POST + 상품별 판매기간·약관/사업방법서/상품요약서 PDF."""
    # 해외 IP 는 연결 자체가 막힌다(타임아웃). 두 번만 시도하고, 그래도 안 되면 원천을 건너뛴다.
    last: Exception | None = None
    for attempt in range(2):
        try:
            s.get(f"{KB_BASE}/CG802030001.ec", timeout=(8, 40))
            last = None
            break
        except Exception as e:  # noqa: BLE001
            last = e
            log(f"[KB손보] 목록 페이지 접속 실패 {attempt + 1}/2: {type(e).__name__}: {str(e)[:120]}")
            time.sleep(2)
    if last is not None:
        raise last
    list_path = CACHE / "kbins_products.json"
    detail_path = CACHE / "kbins_detail.json"
    if list_path.exists():
        rows = json.loads(list_path.read_text(encoding="utf-8"))
    else:
        rows, seen, page = [], set(), 1
        while page <= 200:
            r = s.post(f"{KB_BASE}/CG802030001.ec",
                       data=_kb_form(devonTargetRow=str(1 + (page - 1) * 10)), timeout=45)
            r.encoding = "euc-kr"
            found = re.findall(r"detail\('(\d+)','(\d+)','(\d+)'\)[^>]*>([^<]*)<", r.text)
            new = [f for f in found if f[0] not in seen]
            if not new:
                break
            for code, gubun, seq, name in new:
                seen.add(code)
                rows.append({"code": code, "gubun": gubun, "seq": seq,
                             "name": re.sub(r"\s+", " ", name).strip()})
            page += 1
            time.sleep(0.05)
        list_path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    log(f"[KB손보] 상품 {len(rows)}개")

    detail: dict = json.loads(detail_path.read_text(encoding="utf-8")) if detail_path.exists() else {}
    for i, row in enumerate(rows, 1):
        if row["code"] in detail:
            continue
        try:
            r = s.post(f"{KB_BASE}/CG802030002.ec",
                       data=_kb_form(gubun=row["gubun"], bojongNo=row["code"], bojongSeq=row["seq"]),
                       timeout=45)
            r.encoding = "euc-kr"
            detail[row["code"]] = r.text
        except Exception as e:  # noqa: BLE001
            log(f"[KB손보] {row['name']} 상세 실패: {e}")
            continue
        if i % 20 == 0 or i == len(rows):
            detail_path.write_text(json.dumps(detail, ensure_ascii=False), encoding="utf-8")
            log(f"  {i}/{len(rows)} 상세 수집")
            time.sleep(0.05)

    products = []
    for row in rows:
        h = detail.get(row["code"]) or ""
        if not h:
            continue
        title = re.search(r'<td class="tit">(.*?)</td>', h, re.S)
        name = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", title.group(1))).strip() if title else row["name"]
        group = ""
        m = re.match(r"\[(.*?)\]\s*(.*)", name)
        if m:
            group, name = m.group(1), m.group(2)
        versions = []
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
            dates = re.findall(r'<td class="vfont_s02">(\d{8})</td>', tr)
            if not dates:
                continue
            docs = []
            for m2 in re.finditer(r'fileNm=([^"]+\.pdf)"[\s\S]{0,300}?alt="([^"]*)"', tr):
                fn, alt = m2.group(1), m2.group(2)
                kind = next((k for word, k in KB_KIND_BY_ALT if word in alt), None)
                if not kind:
                    continue
                docs.append({"kind": kind, "url": f"{KB_BASE}/CG802030003.ec?fileNm={fn}"})
            if not docs:
                continue
            start, end = ymd(dates[0]), (ymd(dates[1]) if len(dates) > 1 else None)
            if end and end >= "9999-01-01":
                end = None
            versions.append({"sale_start": start, "sale_end": end,
                             "status": "판매중" if end is None else "판매중지", "docs": docs})
        if not versions:
            continue
        uniq = {}
        for v in versions:
            key = (v["sale_start"], tuple(sorted(d["url"] for d in v["docs"])))
            uniq[key] = v
        versions = sorted(uniq.values(), key=lambda v: v["sale_start"] or "")
        products.append({"code": f"kbins:{row['code']}", "name": name or row["name"],
                         "group": group, "kind": group, "channel": "", "versions": versions})
    log(f"[KB손보] 문서 있는 상품 {len(products)}개 / 판매기간 {sum(len(p['versions']) for p in products)}건")
    return {
        "source": "KB손해보험 상품목록(약관)",
        "source_url": f"{KB_BASE}/CG802030001.ec",
        "insurer_id": "insurer-004",
        "insurer": "KB손해보험",
        "products": products,
    }


# ---------------------------------------------------------------- 롯데손해보험
LOTTE_BASE = "https://www.lotteins.co.kr"
LOTTE_DOC_KIND = (("SB", "business_method"), ("YOYAK", "product_summary"), ("YAK", "policy_terms"))


def _lotte_post(s: requests.Session, **kw) -> str:
    data = {"ops_tc": "dfi.c.d.g.cmd.Cdg079Cmd", "task": "", "rtnUri": "/web/C/D/H/cdh190_result.jsp",
            "lcode": "", "mcode": "", "scode": "", "startdate": "", "issale": "Y", "srcPrdNm": ""}
    data.update(kw)
    r = s.post(f"{LOTTE_BASE}/CChannelSvl", data=data, timeout=45)
    r.encoding = "euc-kr"
    return r.text


def harvest_lotte(s: requests.Session) -> dict:
    """롯데손해보험 상품목록 — 상품군(step2) → 상품(step3) → 판매기간(step4) 4단계 POST."""
    page = s.get(f"{LOTTE_BASE}/web/C/D/H/cdh190.jsp", timeout=45)
    page.encoding = "euc-kr"
    cats = []
    for lcode, mcode, _i, _g, label in re.findall(
            r"step2\('(\d+)','(\d+)',\s*(\d+),\s*(\d+)\);?\"?>\s*([^<]+)</a>", page.text):
        cats.append((lcode, mcode, label.strip()))
    cats = list(dict.fromkeys(cats))
    log(f"[롯데손보] 상품군 {len(cats)}개")
    state_path = CACHE / "lotte_products.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"cats": [], "products": {}}
    # 이전 실행에서 step4 문서 파싱이 실패한 빈 버전은 버리고 다시 받는다
    for p in state["products"].values():
        p["versions"] = [v for v in p.get("versions") or [] if v.get("docs")]
    done_labels = set(state["cats"])
    done = {f"{l}:{m}" for l, m, label in cats if label in done_labels}

    for lcode, mcode, label in cats:
        cat_key = f"{lcode}:{mcode}"
        has_rows = any(p["lcode"] == lcode and p["mcode"] == mcode for p in state["products"].values())
        if cat_key in done and has_rows:
            continue
        for issale, task2 in (("Y", "gostep2issale"), ("N", "gostep2isnotsale")):
            h = _lotte_post(s, task=task2, lcode=lcode, mcode=mcode, issale=issale)
            found = re.findall(
                    r"step3\('(\d+)','(\d+)','(\d+)'\);?[^>]*>\s*<span>([^<]+)</span>", h)
            # 판매중지 상품은 한 상품군에 1,000건을 넘어 최신 40건까지만 본다(일일 실행 시간 상한)
            cap = None if issale == "Y" else 40
            for _l, _m, scode, pname in (found[:cap] if cap else found):
                key = f"{issale}|{lcode}|{mcode}|{scode}"
                p = state["products"].setdefault(key, {
                    "lcode": lcode, "mcode": mcode, "scode": scode, "issale": issale,
                    "name": re.sub(r"\s+", " ", pname).strip(), "group": label, "versions": []})
                if p["versions"]:
                    continue
                try:
                    h3 = _lotte_post(s, task="gostep3issale" if issale == "Y" else "gostep3isnotsale",
                                     lcode=lcode, mcode=mcode, scode=scode, issale=issale)
                except Exception as e:  # noqa: BLE001
                    log(f"[롯데손보] {p['name']} 판매기간 실패: {e}")
                    continue
                periods = re.findall(r"step4\('\d+','\d+','\d+','(\d{8})'\)", h3)
                for start in sorted(set(periods), reverse=True)[:6]:
                    try:
                        h4 = _lotte_post(s, task="gostep4issale" if issale == "Y" else "gostep4isnotsale",
                                         lcode=lcode, mcode=mcode, scode=scode, startdate=start, issale=issale)
                    except Exception as e:  # noqa: BLE001
                        log(f"[롯데손보] {p['name']} {start} 문서 실패: {e}")
                        continue
                    docs = []
                    for href, title in re.findall(
                            r"href=(/upload/[^\s'\"<>]+\.pdf)[^>]*title='([^']*)'", h4):
                        kind = next((k for word, k in (("사업방법서", "business_method"),
                                                       ("상품요약서", "product_summary"),
                                                       ("약관", "policy_terms"),
                                                       ("설명서", "product_description")) if word in title), None)
                        if not kind:
                            base = href.rsplit("/", 1)[-1].upper()
                            kind = next((k for word, k in LOTTE_DOC_KIND if word in base), None)
                        if not kind:
                            continue
                        docs.append({"kind": kind, "url": urljoin(LOTTE_BASE, href)})
                    if not docs:
                        continue
                    p["versions"].append({
                        "sale_start": ymd(start), "sale_end": None,
                        "status": "판매중" if issale == "Y" and start == max(periods) else "판매중지",
                        "docs": docs})
                    time.sleep(0.05)
        got = sum(1 for p in state["products"].values()
                  if p["lcode"] == lcode and p["mcode"] == mcode and p["versions"])
        if got:
            done.add(cat_key)
        state["cats"] = sorted(done_labels | {label for l, m, label in cats if f"{l}:{m}" in done})
        state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        log(f"[롯데손보] {label} · 문서 확보 상품 {got}개")

    products = []
    for key, p in state["products"].items():
        if not p["versions"]:
            continue
        products.append({"code": f"lotte:{p['scode']}", "name": p["name"], "group": p["group"],
                         "kind": p["group"], "channel": "",
                         "versions": sorted(p["versions"], key=lambda v: v["sale_start"] or "")})
    log(f"[롯데손보] 문서 있는 상품 {len(products)}개 / 판매기간 {sum(len(p['versions']) for p in products)}건")
    return {
        "source": "롯데손해보험 상품목록",
        "source_url": f"{LOTTE_BASE}/web/C/D/H/cdh190.jsp",
        "insurer_id": "insurer-007",
        "insurer": "롯데손해보험",
        "products": products,
    }


# ---------------------------------------------------------------- AIG손해보험
AIG_BASE = "https://www.aig.co.kr"
AIG_KIND_FIELDS = (("clauFileId", "clauFileSeqn", "policy_terms"),
                   ("bzMthdFileId", "bzMthdFileSeqn", "business_method"),
                   ("prodSmryFileId", "prodSmryFileSeqn", "product_summary"),
                   ("prodMadcFileNm", "prodMadcFileSeqn", "product_description"))


def _curl_json(url: str, payload: dict) -> dict | None:
    """AIG는 파이썬 TLS 핸드셰이크를 끊어(SSLZeroReturnError) curl로 호출한다."""
    import subprocess
    try:
        p = subprocess.run(["curl", "-s", "--max-time", "60", "-A", UA, "-H",
                            "Content-Type: application/json;charset=UTF-8",
                            "-H", f"Referer: {AIG_BASE}/wo/dpwot001.html?menuId=MS702",
                            "-X", "POST", "--data-binary", json.dumps(payload), url],
                           capture_output=True, text=True, timeout=90)
        return json.loads(p.stdout)
    except Exception as e:  # noqa: BLE001
        log(f"[AIG] 호출 실패: {e}")
        return None


def harvest_aig(s: requests.Session) -> dict:  # noqa: ARG001
    rows: list[dict] = []
    for use_yn in ("Y", "N"):
        d = _curl_json(f"{AIG_BASE}/bomservice.do", {
            "header": {"txCode": "DPWOS002"},
            "payload": {"useYn": use_yn, "pancLrgCfcd": "01", "pancMdimCfcd": "", "prodCd": "", "pdnm": ""}})
        got = ((d or {}).get("payload") or {}).get("prodDisclosureList") or []
        log(f"[AIG] useYn={use_yn} 공시 행 {len(got)}건")
        rows += got
    products: dict[str, dict] = {}
    for row in rows:
        code = (row.get("prodCd") or "").strip()
        name = (row.get("pdnm") or "").strip()
        if not code or not name:
            continue
        p = products.setdefault(code, {"code": f"aig:{code}", "name": name,
                                       "group": (row.get("mclfNm") or "").strip(),
                                       "kind": (row.get("pancMdimCfcd") or "").strip(),
                                       "channel": "", "versions": []})
        docs = []
        for idf, seqf, kind in AIG_KIND_FIELDS:
            fid, seq = row.get(idf), row.get(seqf)
            if not fid or str(fid) in ("0", "None"):
                continue
            docs.append({"kind": kind,
                         "url": f"{AIG_BASE}/downLoadFiles.do?fileId={fid}&fileSeq={seq or 1}&fileType=&fileGb=&viewType="})
        if not docs:
            continue
        start = ymd((row.get("stDt") or "")[:10])
        end = ymd((row.get("endt") or "")[:10])
        p["versions"].append({"sale_start": start, "sale_end": end,
                              "status": "판매중" if (row.get("useYn") == "Y" and not end) else "판매중지",
                              "docs": docs})
    for p in products.values():
        uniq = {}
        for v in p["versions"]:
            uniq[(v["sale_start"], tuple(sorted(d["url"] for d in v["docs"])))] = v
        p["versions"] = sorted(uniq.values(), key=lambda v: v["sale_start"] or "")
    out = [p for p in products.values() if p["versions"]]
    log(f"[AIG] 상품 {len(out)}개 / 판매기간 {sum(len(p['versions']) for p in out)}건")
    return {
        "source": "AIG손해보험 상품공시 API",
        "source_url": f"{AIG_BASE}/wo/dpwot001.html?menuId=MS702",
        "insurer_id": "insurer-011",
        "insurer": "AIG손해보험",
        "products": out,
    }


# ---------------------------------------------------------------- 병합/저장
INSURERS = {}


KR_SOURCE_PREFIX = "KR-local"

# 해외 IP 에서 접속이 막혀 한국 IP(집 맥)에서만 수집되는 원천.
# 2026-12-16 실측(해외 러너): www.kbinsure.co.kr 연결 타임아웃, www.lotteins.co.kr 빈 응답.
# 우회(VPN·프록시)하지 않는다 — 맥의 collect_kr_local.py / `harvest.py --only <name> --kr-local` 담당.
KOREAN_IP_ONLY = {
    "kbins": "www.kbinsure.co.kr",
    "lotte": "www.lotteins.co.kr",
}


def merge_kr_local_extras(iid: str, products: list[dict], new_docs: list[dict]) -> tuple[list[dict], list[dict]]:
    """기존 보험사 파일의 KR-local(맥 수집) 산출물을 새 수집 결과에 병합한다.

    클라우드 파이프라인은 자기 원천만으로 파일을 새로 쓰기 때문에, 맥이 추가한 상품·문서가
    사라질 수 있다. KR-local 로 표시된 항목만 이어붙이고, 같은 상품코드·같은 문서 URL 은 중복하지 않는다.
    """
    path = OUT_DIR / f"{iid}.json"
    if not path.exists():
        return products, new_docs
    try:
        old = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return products, new_docs
    keys = {(p.get("code"), p.get("name")) for p in products}
    for p in old.get("products") or []:
        if not str(p.get("source") or "").startswith(KR_SOURCE_PREFIX):
            continue
        if (p.get("code"), p.get("name")) in keys:
            continue
        if not p.get("versions"):
            continue
        products.append(p)
        keys.add((p.get("code"), p.get("name")))
    have = {d.get("url") for d in new_docs}
    for d in old.get("documents") or []:
        if str(d.get("source") or "").startswith(KR_SOURCE_PREFIX) and d.get("url") not in have:
            new_docs.append(d)
            have.add(d.get("url"))
    return products, new_docs


def load_catalog() -> dict:
    p = DATA / "provider_catalog.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"providers": []}


def insurer_id_for(name: str, catalog: dict) -> tuple[str | None, str | None]:
    """상품명/보험사명 표기 차이를 흡수해 카탈로그 id를 찾는다."""
    if not (name or "").strip():
        return None, ""
    alias = {
        "신한라이프생명": "신한라이프", "BNP파리바카디프생명": "카디프생명",
        "NH농협생명": "농협생명", "농협생명": "농협생명",
        "iM라이프": "iM라이프생명", "메트라이프생명": "메트라이프생명",
        "푸본현대생명": "푸본현대생명", "AIA생명": "", "교보라이프플래닛생명": "",
    }
    target = alias.get(name, name)
    if not target:
        return None, name
    for p in catalog.get("providers", []):
        if p["insurer"] == target:
            return p["id"], p["insurer"]
    # 부분 일치 (예: '교보생명' vs '교보생명보험')
    for p in catalog.get("providers", []):
        if target.startswith(p["insurer"]) or p["insurer"].startswith(target):
            return p["id"], p["insurer"]
    return None, target


def strip_member_prefix(product_name: str, member: str) -> str:
    for m in {member, member.replace("생명", ""), member.replace("손해보험", ""), member.replace("화재", "")}:
        if m and product_name.startswith(m):
            return product_name[len(m):].strip()
    return product_name


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="쉼표 구분: samsungfire,dbins,klia_pub,klia_standards,html,kbins,lotte,aig")
    ap.add_argument("--reuse-cache", action="store_true", help="원천 캐시가 있으면 재수집 생략")
    ap.add_argument("--kr-local", action="store_true",
                    help="한국 IP(집 맥)에서 수집한 결과로 표시 — source 에 KR-local 접두어를 붙여 "
                         "클라우드 재수집이 지우지 않게 한다(merge_kr_local_extras)")
    args = ap.parse_args()
    wanted = {x.strip() for x in args.only.split(",") if x.strip()}
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    s = session()
    results: dict[str, dict] = {}

    def cached(name: str, fn) -> dict:
        path = CACHE / f"{name}.json"
        if args.reuse_cache and path.exists():
            log(f"[cache] {name} 재사용")
            return json.loads(path.read_text(encoding="utf-8"))
        # 한 원천이 막혀도 나머지 원천·색인·배포를 막지 않는다(2026-12-16 kbins 타임아웃으로
        # 수집 전체가 멈춰 문서 색인이 8,770건에 머문 사고). 실패는 그 원천만 건너뛰고 남긴다.
        try:
            data = fn()
        except Exception as e:  # noqa: BLE001
            log(f"[{name}] 수집 실패 — 이 원천만 건너뛴다: {type(e).__name__}: {str(e)[:160]}")
            if name in KOREAN_IP_ONLY:
                log(f"[{name}] {KOREAN_IP_ONLY[name]} 은 해외 IP 접속이 막히는 원천이다 — "
                    f"한국 IP 맥에서 `python3 scripts/insu/harvest.py --only {name} --kr-local` 로 수집한다.")
            return None
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return data

    def add(name: str, fn) -> None:
        d = cached(name, fn)
        if d:
            results[name] = d

    if not wanted or "samsungfire" in wanted:
        add("samsungfire", lambda: harvest_samsungfire(s))
    # DB손해보험은 robots.txt 가 공시실 경로를 금지한다(2026-12-22 확인). 직전 카탈로그만 유지한다.
    if (not wanted or "dbins" in wanted) and not is_blocked(DB_BASE):
        add("dbins", lambda: harvest_dbins(s))
    # 생명보험협회 공시실·소비자포털은 robots.txt 가 일반 크롤러를 전면 금지한다(docs/terms-collection.md).
    # 이미 수집한 데이터는 그대로 두고, 새 요청만 보내지 않는다 — scripts/insu/robots_block.py
    if not wanted or "html" in wanted:
        add("html", lambda: harvest_html_links(s))
    if not wanted or "kbins" in wanted:
        add("kbins", lambda: harvest_kbins(s))
    if not wanted or "lotte" in wanted:
        add("lotte", lambda: harvest_lotte(s))
    if not wanted or "aig" in wanted:
        add("aig", lambda: harvest_aig(s))

    catalog = load_catalog()
    by_insurer: dict[str, dict] = {}

    def bucket(iid: str, insurer: str) -> dict:
        b = by_insurer.setdefault(iid, {"insurer_id": iid, "insurer": insurer, "products": [], "sources": set()})
        return b

    def src(d: dict) -> str:
        """원천 이름. --kr-local 로 돌린 결과는 KR-local 로 표시해 클라우드 재수집에서 살아남게 한다."""
        s = d["source"]
        return f"{KR_SOURCE_PREFIX}: {s}" if args.kr_local and not s.startswith(KR_SOURCE_PREFIX) else s

    # 삼성화재
    if "samsungfire" in results:
        d = results["samsungfire"]
        b = bucket(d["insurer_id"], d["insurer"])
        b["sources"].add(src(d))
        for p in d["products"]:
            b["products"].append({**p, "source": src(d)})

    # DB손보
    if "dbins" in results:
        d = results["dbins"]
        b = bucket(d["insurer_id"], d["insurer"])
        b["sources"].add(src(d))
        for p in d["products"]:
            b["products"].append({**p, "source": src(d)})

    # KB손보·롯데손보·AIG손해보험 (2026-12-07 추가 수집 경로)
    for key in ("kbins", "lotte", "aig"):
        if key not in results:
            continue
        d = results[key]
        b = bucket(d["insurer_id"], d["insurer"])
        b["sources"].add(src(d))
        for p in d["products"]:
            b["products"].append({**p, "source": src(d)})

    # 생보협회: 보험사별 분배
    if "klia_pub" in results:
        d = results["klia_pub"]
        # 판매사 귀속은 상품코드 앞 3자리(회원코드 L01~L78)가 정본이다.
        # 목록 HTML 의 보험사 칸은 rowspan 으로 묶여 있어 행이 한 칸씩 밀리면 다른 회사 이름이 붙는다.
        # 회원코드와 회원명이 일치하는 행만 모아 코드→보험사 표를 만들고(3건 이상 · 다수결),
        # 표에 있는 코드는 회원명 칸보다 코드를 신뢰한다.
        cd_votes: dict[str, dict[str, int]] = {}
        for p in d["products"]:
            code = (p.get("code") or "")[:3]
            if code and (p.get("member_cd") or "") == code and p.get("member"):
                bucket = cd_votes.setdefault(code, {})
                bucket[p["member"]] = bucket.get(p["member"], 0) + 1
        cd_map = {k: max(v.items(), key=lambda kv: kv[1])[0]
                  for k, v in cd_votes.items() if max(v.values()) >= 3}
        overridden = 0
        for p in d["products"]:
            by_code = cd_map.get((p.get("code") or "")[:3])
            if by_code and p.get("member") != by_code:
                overridden += 1
            if by_code:
                p["member"] = by_code
            elif not p.get("member"):
                p["member"] = ""
        log(f"[생보협회] 회원코드 기준 귀속 확정 {len(cd_map)}개 · 회원명 칸과 달라 코드로 바로잡은 행 {overridden}개")
        by_member: dict[str, list] = {}
        for p in d["products"]:
            if p.get("member"):
                by_member.setdefault(p["member"], []).append(p)
        d["by_member"] = by_member
        unmapped = sorted({p.get("member") for p in d["products"] if p.get("member")} -
                          {p["insurer"] for p in catalog.get("providers", [])})
        log(f"[생보협회] 카탈로그 밖 보험사(건너뜀): {', '.join(unmapped) or '없음'}")
        for member, prods in d["by_member"].items():
            iid, name = insurer_id_for(member, catalog)
            if not iid:
                continue
            b = bucket(iid, name)
            b["sources"].add(d["source"])
            for p in prods:
                b["products"].append({
                    "code": f"klia:{p['code']}",
                    "name": strip_member_prefix(p["name"], member),
                    "display_name": p["name"],
                    "group": p["group"], "kind": p["kind"], "channel": p["channel"],
                    "versions": p["versions"], "source": d["source"],
                })

    # HTML 링크 원천: 문서만 있는 보험사는 '문서함'으로 보관
    if "html" in results:
        for t in results["html"]["targets"]:
            if not t.get("documents"):
                continue
            b = bucket(t["insurer_id"], t["insurer"])
            b["sources"].add(results["html"]["source"])
            b.setdefault("documents", []).extend(
                {**d, "source": results["html"]["source"]} for d in t["documents"])

    total_products = total_versions = total_docs = 0
    index_rows = []
    for iid, b in by_insurer.items():
        products = b["products"]
        for p in products:
            p.setdefault("kind", "")
            p["versions"] = [v for v in p.get("versions", []) if v.get("docs")]
        products = [p for p in products if p["versions"]]
        # 맥(한국 IP)에서 수집한 KR-local 산출물을 클라우드 재수집이 덮어써 지우지 않도록 병합한다(2026-12-07).
        products, extra_docs = merge_kr_local_extras(iid, products, b.get("documents") or [])
        b["documents"] = extra_docs
        docs = sum(len(v["docs"]) for p in products for v in p["versions"]) + len(b.get("documents") or [])
        meta = {
            "schema": "letsinsu.products.v1",
            "updated_at": KST_now(),
            "insurer_id": iid,
            "insurer": b["insurer"],
            "sources": sorted(b["sources"]),
            "counts": {"products": len(products),
                       "versions": sum(len(p["versions"]) for p in products),
                       "documents": docs},
            "products": products,
        }
        if b.get("documents"):
            meta["documents"] = b["documents"]
        (OUT_DIR / f"{iid}.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        total_products += len(products)
        total_versions += meta["counts"]["versions"]
        total_docs += docs
        index_rows.append({"id": iid, "insurer": b["insurer"],
                           "products": len(products),
                           "versions": meta["counts"]["versions"],
                           "documents": docs,
                           "sale_status": {st: sum(1 for p in products for v in p["versions"] if v["status"] == st)
                                           for st in ("판매중", "판매중지")},
                           "sources": sorted(b["sources"])})

    index_rows.sort(key=lambda r: r["id"])
    # 이번 실행이 새로 수집한 보험사만 색인 행을 새로 쓰고, 수집하지 않은 보험사는 기존 행을 유지한다.
    # (원천 하나가 막혔거나 robots.txt 로 수집을 멈춘 원천만 있던 보험사가 목록에서 사라지지 않게 —
    #  2026-12-16 생명보험협회 공시실 수집 중단, 같은 날 kbins 타임아웃, 맥의 `--only kbins --kr-local`)
    try:
        old = json.loads(OUT_INDEX.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        old = {}
    done = {r["id"] for r in index_rows}
    kept = [{**r, "carried_over": True} for r in (old.get("insurers") or []) if r.get("id") not in done]
    if kept:
        index_rows = sorted(index_rows + kept, key=lambda r: r["id"])
        total_products = sum(r["products"] for r in index_rows)
        total_versions = sum(r["versions"] for r in index_rows)
        total_docs = sum(r["documents"] for r in index_rows)
        log(f"[carry-over] 이번에 수집하지 않은 보험사 {len(kept)}곳은 기존 색인 행 유지: "
            + ", ".join(r["insurer"] for r in kept[:6]) + ("…" if len(kept) > 6 else ""))
    index = {
        "schema": "letsinsu.products_index.v1",
        "updated_at": KST_now(),
        "counts": {"insurers": len(index_rows), "products": total_products,
                   "versions": total_versions, "documents": total_docs},
        "insurers": index_rows,
        "sources": [
            {"name": "삼성화재 상품공시실", "url": "https://www.samsungfire.com/vh/page/VH.REIF0011.do", "kind": "상품공시 API"},
            {"name": "DB손해보험 상품목록 및 기초서류", "url": "https://www.idbins.com/FWMAIV1534.do", "kind": "수집 중단(robots.txt 금지) — 직전 카탈로그 유지"},
            {"name": "KB손해보험 상품목록(약관)", "url": "https://www.kbinsure.co.kr/CG802030001.ec", "kind": "상품목록·기초서류 POST"},
            {"name": "롯데손해보험 상품목록", "url": "https://www.lotteins.co.kr/web/C/D/H/cdh190.jsp", "kind": "4단계 상품검색 POST"},
            {"name": "AIG손해보험 상품공시 API", "url": "https://www.aig.co.kr/wo/dpwot001.html?menuId=MS702", "kind": "bomservice JSON API"},
            {"name": "생명보험협회 공시실 상품비교공시", "url": KLIA_HOST + "/compareDis/prodCompare/assurance/listNew.do", "kind": "상품비교 목록"},
            {"name": "생명보험협회 소비자포털 표준약관", "url": "https://consumer.insure.or.kr/info/standardTerms/list.do", "kind": "표준약관 아카이브"},
        ],
    }
    OUT_INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    log(json.dumps(index["counts"], ensure_ascii=False))
    for r in index_rows:
        log(f"  {r['id']} {r['insurer']}: 상품 {r['products']} / 판매기간 {r['versions']} / 문서 {r['documents']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
