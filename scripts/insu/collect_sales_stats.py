#!/usr/bin/env python3
"""생명보험협회(KLIA) 통계연보에서 '판매실적' 지표를 수집한다.

원천: https://www.klia.or.kr/consumer/stats/statHomSta/financeStats.do (통계연보, rptdocGrpCd=01)
  - Ⅲ-1 보험종류별 수입보험료 (011)
  - Ⅳ-2 보험종류별 신계약   (015)
  - Ⅳ-1 계약성적표          (014)
표는 서버가 <td data-r data-c data-value> 격자로 내려주므로 좌표를 그대로 복원한다.
값은 원천 숫자만 옮기고 추정·보간하지 않는다(RULE #75).

수집 경로 (2027-01-01 보강)
  1) 정식 AJAX: POST selectFinanceStats.do → JSON listData. 한국 IP(집 아이맥)에서는 이 경로가 그대로 동작한다.
  2) 해외 IP(클라우드)에서는 2027-01-01부터 이 POST가 HTTP 400 + 자바스크립트 챌린지
     (`var XdGn4={...}`, `?evfw=`)로 막힌다. 이때는 **같은 페이지의 공식 '다운로드' 버튼이 쓰는**
     reportDownload.do(GET)가 내려주는 xlsx를 읽어 같은 격자 schema로 복원한다(로그인·캡차·우회 없음).
     xlsx 금액 칸은 표시단위(백만원) 정수로 반올림돼 있어, 기존 AJAX 표의 천원 단위 값과 같은
     스케일이 되도록 금액만 ×1000 한다(건수는 그대로). 011은 전 열이 금액, 014·015는 열 이름에
     '금액'이 있는 열만 금액이다.
  3) 두 경로가 모두 막히거나 표가 없으면 기존 data/vendor/klia_sales_stats.json을 건드리지 않는다.
     WAF 챌린지로 막힌 경우는 종료코드 0으로 건너뛰고(파이프라인 실패 아님) 사유를 로그에 남긴다.
  기준년월: 연초(1월)에는 올해 표가 아직 없으므로, 페이지가 제시하는 연도(없으면 올해·작년)를
  차례로 내려가며 가장 최근 게시월을 찾는다.

출력: data/vendor/klia_sales_stats.json
사용: python3 scripts/insu/collect_sales_stats.py [--year 2026] [--month 09]
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "vendor" / "klia_sales_stats.json"
KST = timezone(timedelta(hours=9))
BASE = "https://www.klia.or.kr"
PAGE_URL = BASE + "/consumer/stats/statHomSta/financeStats.do"
LIST_URL = BASE + "/consumer/stats/statHomSta/selectFinanceStats.do"
DOWNLOAD_URL = BASE + "/consumer/stats/statHomSta/reportDownload.do"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
TABLES = {"011": "Ⅲ-1 보험종류별 수입보험료", "015": "Ⅳ-2 보험종류별 신계약",
          "014": "Ⅳ-1 계약성적표"}

# 다운로드 xlsx → 기존 AJAX 표(data-value, 천원 단위)와 같은 스케일로 맞추는 배수.
# 011은 모든 값이 금액(백만원 표시)이라 전 열을 ×1000, 014·015는 열 이름에 '금액'이 있는 열만 ×1000.
ALL_AMOUNT_TABLES = {"011"}
AMOUNT_SCALE = 1000.0


class WafChallenge(RuntimeError):
    """KLIA WAF가 데이터 대신 자바스크립트 챌린지를 돌려줬다(해외 IP 등)."""


def log(msg: str) -> None:
    print(msg, flush=True)


def is_waf_challenge(status: int | None, content_type: str, body: str) -> bool:
    """본문이 데이터가 아니라 WAF의 자바스크립트 챌린지 페이지인지 판별한다."""
    if "json" in (content_type or "").lower():
        return False
    text = body or ""
    if "정상적인 서비스 이용 중 해당 알림창" in text or "?evfw=" in text:
        return True
    return bool(re.search(
        r"<script[^>]*>\s*if\s*\(\s*!window\.[A-Za-z0-9_]+\)\s*\{\s*var\s+[A-Za-z0-9_]+\s*=\s*\{",
        text))


def _cells(html: str) -> list[dict]:
    """staVal 안의 셀을 (r, c, rowspan, colspan, text, value) 로 뽑는다."""
    out = []
    for m in re.finditer(r"<(t[hd])\b([^>]*)>(.*?)</\1>", html, re.S):
        attrs, body = m.group(2), m.group(3)
        r = re.search(r'data-r="(\d+)"', attrs)
        c = re.search(r'data-c="(\d+)"', attrs)
        if not (r and c):
            continue
        rs = re.search(r'rowspan="(\d+)"', attrs)
        cs = re.search(r'colspan="(\d+)"', attrs)
        val = re.search(r'data-value="([^"]*)"', attrs)
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body)).strip()
        out.append({"r": int(r.group(1)), "c": int(c.group(1)),
                    "rs": int(rs.group(1)) if rs else 1,
                    "cs": int(cs.group(1)) if cs else 1,
                    "text": text, "value": val.group(1) if val else None})
    return out


def parse_table(html: str) -> dict:
    """좌표 격자를 헤더 밴드 + 데이터 행으로 복원한다."""
    cells = _cells(html)
    if not cells:
        return {"headers": [], "columns": [], "rows": [], "unit": ""}
    unit = re.search(r'data-rptdocunit="([^"]+)"', html)
    body_rows = sorted({c["r"] for c in cells if c["value"] is not None})
    if not body_rows:
        return {"headers": [], "columns": [], "rows": [], "unit": unit.group(1) if unit else ""}
    first_body = min(body_rows)
    # 헤더 밴드 = 본문 첫 행 위쪽의 칸들(열 제목 셀만; 행 라벨 열은 제외)
    head_rows = sorted({c["r"] for c in cells if c["value"] is None and c["c"] > 0
                        and c["r"] < first_body})
    grid: dict[tuple[int, int], str] = {}
    for c in cells:
        for dr in range(c["rs"]):
            for dc in range(c["cs"]):
                grid.setdefault((c["r"] + dr, c["c"] + dc), c["text"])
    max_c = max(c for _, c in grid)
    # 열 이름: 헤더 밴드에서 위에서 아래로 이어 붙인다(빈 칸은 위 값 유지)
    columns = []
    for c in range(1, max_c + 1):
        parts, last = [], ""
        for r in head_rows:
            t = grid.get((r, c), "")
            if t and t != last:
                parts.append(t)
                last = t
        columns.append({"c": c, "name": " · ".join(parts)})
    rows = []
    for r in body_rows:
        label = grid.get((r, 0), "")
        vals = {}
        for c in range(1, max_c + 1):
            v = None
            for cell in cells:
                if cell["r"] == r and cell["c"] == c and cell["value"] is not None:
                    v = cell["value"]
                    break
            if v is not None:
                vals[c] = v
        if label:
            rows.append({"label": label, "values": vals})
    return {"headers": [grid.get((r, c), "") for r in head_rows if r < first_body for c in range(0, 1)],
            "columns": columns, "rows": rows, "unit": unit.group(1) if unit else ""}


# --------------------------------------------------------------- 공식 다운로드 xlsx → 같은 격자
_XLSX_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _col_num(ref: str) -> int:
    letters = re.match(r"([A-Z]+)", ref).group(1)
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n


def _is_number(s: str) -> bool:
    try:
        float(s)
        return True
    except (TypeError, ValueError):
        return False


def parse_download_xlsx(data: bytes, cd: str) -> dict:
    """reportDownload.do가 내려준 xlsx(시트 1장)를 기존 staVal 격자와 같은 schema로 복원한다.

    - 헤더 밴드(첫 숫자 행 위)에서 열 이름을 위→아래로 이어 붙인다(AJAX 표와 같은 규칙).
    - 행 라벨은 A열. 라벨이 공백뿐인 행과 숫자 칸이 없는 각주 행은 뺀다.
    - 값: 금액 칸(011 전체, 014·015의 '금액' 열)은 ×1000(백만원 표시값 → 기존 천원 스케일),
      건수 칸은 정수 그대로. 반올림은 원천 xlsx의 표시 정밀도 그대로다.
    """
    z = zipfile.ZipFile(io.BytesIO(data))
    shared: list[str] = []
    if "xl/sharedStrings.xml" in z.namelist():
        root = ET.fromstring(z.read("xl/sharedStrings.xml"))
        for si in root.findall(_XLSX_NS + "si"):
            shared.append("".join(t.text or "" for t in si.iter(_XLSX_NS + "t")))
    sheet_name = next((n for n in z.namelist() if n.startswith("xl/worksheets/sheet")), None)
    if not sheet_name:
        raise ValueError("xlsx에 워크시트가 없습니다")
    sheet = ET.fromstring(z.read(sheet_name))
    grid: dict[tuple[int, int], str] = {}
    for row in sheet.iter(_XLSX_NS + "row"):
        rr = int(row.get("r"))
        for c in row.findall(_XLSX_NS + "c"):
            col = _col_num(c.get("r"))
            t = c.get("t")
            v = c.find(_XLSX_NS + "v")
            val = v.text if v is not None else None
            if t == "s" and val is not None:
                val = shared[int(val)]
            elif t == "inlineStr":
                node = c.find(_XLSX_NS + "is")
                val = "".join(x.text or "" for x in node.iter(_XLSX_NS + "t")) if node is not None else ""
            if val is not None:
                grid[(rr, col)] = val
    merges = []
    mc = sheet.find(_XLSX_NS + "mergeCells")
    if mc is not None:
        for m in mc.findall(_XLSX_NS + "mergeCell"):
            a, b = m.get("ref").split(":")
            ma, mb = re.match(r"([A-Z]+)(\d+)", a), re.match(r"([A-Z]+)(\d+)", b)
            merges.append((int(ma.group(2)), _col_num(ma.group(1)),
                           int(mb.group(2)), _col_num(mb.group(1))))
    # 병합 칸은 왼쪽 위 값으로 채운다(HTML rowspan/colspan 확장과 같음)
    for r1, c1, r2, c2 in merges:
        val = grid.get((r1, c1))
        if val is None:
            continue
        for r in range(r1, r2 + 1):
            for c in range(c1, c2 + 1):
                grid.setdefault((r, c), val)
    if not grid:
        return {"headers": [], "columns": [], "rows": [], "unit": "", "title": ""}
    max_r, max_c = max(r for r, _ in grid), max(c for _, c in grid)
    title = str(grid.get((1, 1)) or "").strip()
    unit = ""
    for c in range(1, max_c + 1):
        m = re.search(r"단위\s*:\s*([^)]+)\)", str(grid.get((2, c)) or ""))
        if m:
            unit = m.group(1).strip()
            break
    body_rows = [r for r in range(3, max_r + 1)
                 if any(_is_number(str(grid.get((r, c)) or "")) for c in range(2, max_c + 1))]
    if not body_rows:
        return {"headers": [], "columns": [], "rows": [], "unit": unit, "title": title}
    first_body = min(body_rows)
    head_rows = list(range(3, first_body))
    columns = []
    for c in range(2, max_c + 1):
        parts, last = [], ""
        for r in head_rows:
            t = re.sub(r"\s+", " ", str(grid.get((r, c)) or "")).strip()
            if t and t != last:
                parts.append(t)
                last = t
        columns.append({"c": c - 1, "name": " · ".join(parts)})
    name_by_c = {x["c"]: x["name"] for x in columns}
    rows = []
    for r in body_rows:
        label = re.sub(r"\s+", " ", str(grid.get((r, 1)) or "")).strip()
        if not label:
            continue
        vals = {}
        for c in range(2, max_c + 1):
            raw = str(grid.get((r, c)) or "").strip()
            if not _is_number(raw):
                continue
            num = float(raw)
            header = name_by_c.get(c - 1, "")
            if cd in ALL_AMOUNT_TABLES or "금액" in header:
                vals[str(c - 1)] = f"{num * AMOUNT_SCALE:.1f}"
            else:
                vals[str(c - 1)] = str(int(round(num)))
        if vals:
            rows.append({"label": label, "values": vals})
    headers = [re.sub(r"\s+", " ", str(grid.get((r, 1)) or "")).strip() for r in head_rows]
    return {"headers": headers, "columns": columns, "rows": rows, "unit": unit, "title": title}


def _decode_download(resp: requests.Response) -> bytes | None:
    """다운로드 응답(원시 zip 또는 따옴표로 감싼 base64 텍스트)에서 xlsx 바이트를 꺼낸다."""
    body = resp.content or b""
    if body[:2] == b"PK":
        return body
    txt = body.decode("utf-8", "ignore").strip().strip('"').strip()
    if not txt:
        return None
    try:
        raw = base64.b64decode(txt, validate=False)
    except Exception:  # noqa: BLE001
        return None
    return raw if raw[:2] == b"PK" else None


def fetch_download_table(s: requests.Session, year: str, month: str, cd: str) -> dict | None:
    """공식 다운로드 xlsx 한 표를 복원한다. 게시 전 월은 404 → None."""
    r = s.get(DOWNLOAD_URL, params={"stdYYMM": f"{year}{month}", "rptdocGrpCd": "01", "rptdocCd": cd},
              timeout=90)
    ct = (r.headers.get("content-type") or "").lower()
    if r.status_code == 404:
        return None
    if "zip" not in ct and "octet" not in ct and is_waf_challenge(r.status_code, ct, r.text):
        raise WafChallenge(f"GET reportDownload.do HTTP {r.status_code} — WAF 자바스크립트 챌린지")
    if r.status_code != 200:
        r.raise_for_status()
    raw = _decode_download(r)
    if raw is None:
        if is_waf_challenge(r.status_code, ct, r.text):
            raise WafChallenge(f"GET reportDownload.do HTTP {r.status_code} — WAF 자바스크립트 챌린지")
        raise ValueError(f"reportDownload.do {cd}: xlsx가 아닌 응답({ct})")
    parsed = parse_download_xlsx(raw, cd)
    parsed["rptdoc_cd"] = cd
    return parsed


def collect_via_download(s: requests.Session, year: str | None, month: str | None,
                         page_html: str = "") -> tuple[str | None, str | None, dict, list[str]]:
    """공식 xlsx 다운로드 경로로 기준년월과 표를 모은다. 게시된 표가 없으면 year=None."""
    if year and month:
        candidates = [(year, month)]
    else:
        candidates = [(y, m) for y in candidate_years(page_html, year)
                      for m in (f"{i:02d}" for i in range(12, 0, -1))]
    chosen, tables, first = None, {}, None
    for y, m in candidates:
        t = fetch_download_table(s, y, m, "011")
        if t is not None:
            chosen, first = (y, m), t
            break
    if not chosen:
        return None, None, {}, list(TABLES)
    year, month = chosen
    tables["011"] = first
    for cd in TABLES:
        if cd in tables:
            continue
        t = fetch_download_table(s, year, month, cd)
        if t is None:
            continue
        tables[cd] = t
    missing = [cd for cd in TABLES if cd not in tables or not (tables[cd].get("rows"))]
    return year, month, tables, missing


# --------------------------------------------------------------- 정식 AJAX 경로
def fetch_group(s: requests.Session, year: str, month: str, grp: str) -> list[dict]:
    r = s.post(LIST_URL, data={"stdYYYY": year, "stdMM": month, "rptdocCd": "", "rptdocGrpCd": grp},
               timeout=90, headers={"X-Requested-With": "XMLHttpRequest",
                                    "Referer": PAGE_URL})
    ct = (r.headers.get("content-type") or "").lower()
    if "json" not in ct and is_waf_challenge(r.status_code, ct, r.text):
        raise WafChallenge(f"POST selectFinanceStats.do HTTP {r.status_code} — WAF 자바스크립트 챌린지")
    r.raise_for_status()
    if "json" not in ct:
        raise ValueError(f"JSON이 아닌 응답({ct or 'content-type 없음'})")
    return (r.json() or {}).get("listData") or []


def _has_tables(rows: list[dict]) -> bool:
    return any(x.get("rptdocCd") in TABLES and (x.get("staVal") or "").count("<td") > 0 for x in rows)


def candidate_years(page_html: str | None = None, explicit: str | None = None,
                    now_year: int | None = None) -> list[str]:
    """조회할 연도 후보(내림차순). --year가 있으면 그 해만, 없으면 페이지의 기준년월 선택지에
    올해·작년을 보태서 내려간다(연초에는 올해 표가 아직 없으므로 작년으로 fallback)."""
    if explicit:
        return [str(explicit)]
    years: list[str] = []
    if page_html:
        m = re.search(r'id="stdYYYY".*?</select>', page_html, re.S)
        if m:
            years = re.findall(r'<option value="(20\d\d)"', m.group(0))
    now_year = now_year or datetime.now(KST).year
    for y in (str(now_year), str(now_year - 1)):
        if y not in years:
            years.append(y)
    return years


def pick_period(s: requests.Session, year: str | None, month: str | None,
                page_html: str | None = None) -> tuple[str, str, list[dict]]:
    if year and month:
        rows = fetch_group(s, year, month, "01")
        if not _has_tables(rows):
            raise SystemExit(f"{year}-{month} 판매실적 표가 없습니다.")
        return year, month, rows
    tried = []
    for y in candidate_years(page_html, year):
        tried.append(y)
        for m in (f"{i:02d}" for i in range(12, 0, -1)):
            try:
                rows = fetch_group(s, y, m, "01")
            except WafChallenge:
                raise
            except Exception as e:  # noqa: BLE001
                log(f"  {y}-{m} 조회 실패: {type(e).__name__}")
                continue
            if _has_tables(rows):
                return y, m, rows
    raise SystemExit(f"{'/'.join(tried)}년 판매실적 표를 찾지 못했습니다.")


def existing_period() -> str:
    try:
        d = json.loads(OUT.read_text(encoding="utf-8"))
        p = d.get("period") or {}
        return f"{p.get('year')}-{p.get('month')} ({OUT.stat().st_size:,} bytes)"
    except Exception:  # noqa: BLE001
        return "없음"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", default="")
    ap.add_argument("--month", default="")
    args = ap.parse_args()

    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    page_html = ""
    try:
        page_html = s.get(PAGE_URL, timeout=40).text
    except Exception as e:  # noqa: BLE001
        log(f"  통계연보 페이지 조회 실패: {type(e).__name__}")

    want_year = args.year or None
    want_month = args.month or None
    year = month = ""
    tables: dict[str, dict] = {}
    missing: list[str] = []
    method = "ajax"
    try:
        year, month, rows = pick_period(s, want_year, want_month, page_html)
        log(f"[KLIA] 기준년월 {year}-{month} 통계연보 조회")
        for x in rows:
            cd = x.get("rptdocCd")
            if cd not in TABLES:
                continue
            parsed = parse_table(x.get("staVal") or "")
            parsed["title"] = x.get("rptdocNm")
            parsed["rptdoc_cd"] = cd
            if not parsed["rows"]:
                missing.append(cd)
            tables[cd] = parsed
        missing = [cd for cd in TABLES if cd not in tables or not (tables[cd].get("rows"))]
    except WafChallenge as e:
        log(f"[KLIA] {e}")
        log("[KLIA] 이 IP에서는 정식 AJAX 조회가 WAF 챌린지로 막혀 공식 다운로드(xlsx)로 대체합니다.")
        method = "download-xlsx"
        try:
            year, month, tables, missing = collect_via_download(s, want_year, want_month, page_html)
        except WafChallenge as e2:
            log(f"[KLIA] 다운로드도 WAF 챌린지로 막힘: {e2}")
            log(f"[KLIA] 건너뜀 — 해외 IP 차단으로 보이며 기존 data/vendor/klia_sales_stats.json"
                f"({existing_period()}) 보존. 한국 IP 맥에서 `python3 scripts/insu/collect_sales_stats.py`로"
                f" 수집할 수 있습니다.")
            return 0
        if not year:
            log(f"[KLIA] 게시된 판매실적 표를 찾지 못해 기존 파일({existing_period()}) 보존.")
            return 1
        log(f"[KLIA] 기준년월 {year}-{month} 공식 다운로드(xlsx)로 조회")

    for cd in TABLES:
        t = tables.get(cd)
        if not t:
            log(f"  {cd} {TABLES[cd]}: 없음")
            continue
        if "title" not in t or not t.get("title"):
            t["title"] = TABLES[cd]
        log(f"  {cd} {t.get('title')}: 회사 {len(t['rows'])}행 · 열 {len(t['columns'])}개 · 단위 {t['unit']}")

    if not any((t or {}).get("rows") for t in tables.values()):
        log(f"[KLIA] 수집된 표가 없어 기존 파일({existing_period()}) 보존.")
        return 1

    data = {
        "schema": "letsinsu.klia_sales_stats.v1",
        "collected_at": datetime.now(KST).isoformat(timespec="seconds"),
        "fetch_method": method,
        "period": {"year": year, "month": month,
                   "label": f"{year}년 {int(month)}월 누적(1.1~{int(month)}월 말일)"},
        "source": {
            "name": "생명보험협회 통계연보(금융통계월보 생명보험편)",
            "url": PAGE_URL,
            "agency": "생명보험협회",
            "note": "국내 생명보험회사 업무보고서 기반. 통계청 국가승인통계.",
        },
        "tables": tables,
        "missing": missing,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    try:
        shown = OUT.relative_to(ROOT)
    except ValueError:
        shown = OUT
    log(f"[KLIA] 저장: {shown} ({OUT.stat().st_size:,} bytes)")
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main())
