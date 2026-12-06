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

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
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


def harvest_dbins(s: requests.Session) -> dict:
    """DB손해보험: 상품군→상품명→판매기간(SQNO)→기초서류 3종.

    단계별 결과를 캐시에 남겨 중단되어도 이어서 진행한다(멱등).
    """
    base = "https://www.idbins.com"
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


# ---------------------------------------------------------------- 병합/저장
INSURERS = {}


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
    ap.add_argument("--only", default="", help="쉼표 구분: samsungfire,dbins,klia_pub,klia_standards,html")
    ap.add_argument("--reuse-cache", action="store_true", help="원천 캐시가 있으면 재수집 생략")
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
        data = fn()
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return data

    if not wanted or "samsungfire" in wanted:
        results["samsungfire"] = cached("samsungfire", lambda: harvest_samsungfire(s))
    if not wanted or "dbins" in wanted:
        results["dbins"] = cached("dbins", lambda: harvest_dbins(s))
    if not wanted or "klia_pub" in wanted:
        results["klia_pub"] = cached("klia_pub", lambda: harvest_klia_pub(s))
    if not wanted or "klia_standards" in wanted:
        results["klia_standards"] = cached("klia_standards", lambda: harvest_klia_standards(s))
    if not wanted or "html" in wanted:
        results["html"] = cached("html_links", lambda: harvest_html_links(s))

    catalog = load_catalog()
    by_insurer: dict[str, dict] = {}

    def bucket(iid: str, insurer: str) -> dict:
        b = by_insurer.setdefault(iid, {"insurer_id": iid, "insurer": insurer, "products": [], "sources": set()})
        return b

    # 삼성화재
    if "samsungfire" in results:
        d = results["samsungfire"]
        b = bucket(d["insurer_id"], d["insurer"])
        b["sources"].add(d["source"])
        for p in d["products"]:
            b["products"].append({**p, "source": d["source"]})

    # DB손보
    if "dbins" in results:
        d = results["dbins"]
        b = bucket(d["insurer_id"], d["insurer"])
        b["sources"].add(d["source"])
        for p in d["products"]:
            b["products"].append({**p, "source": d["source"]})

    # 생보협회: 보험사별 분배
    if "klia_pub" in results:
        d = results["klia_pub"]
        # 보험사 라벨이 비어 있는 행은 상품코드 접두(회원코드 3자리)로 복원한다
        cd_map = {}
        for p in d["products"]:
            if p.get("member") and p.get("member_cd"):
                cd_map.setdefault(p["member_cd"], p["member"])
        for p in d["products"]:
            if not p.get("member"):
                p["member"] = cd_map.get((p.get("code") or "")[:3], "")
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
    index = {
        "schema": "letsinsu.products_index.v1",
        "updated_at": KST_now(),
        "counts": {"insurers": len(index_rows), "products": total_products,
                   "versions": total_versions, "documents": total_docs},
        "insurers": index_rows,
        "sources": [
            {"name": "삼성화재 상품공시실", "url": "https://www.samsungfire.com/vh/page/VH.REIF0011.do", "kind": "상품공시 API"},
            {"name": "DB손해보험 상품목록 및 기초서류", "url": "https://www.idbins.com/FWMAIV1534.do", "kind": "3단계 상품검색 API"},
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
