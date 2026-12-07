#!/usr/bin/env python3
"""생명보험협회(KLIA) 통계연보에서 '판매실적' 지표를 수집한다.

원천: https://www.klia.or.kr/consumer/stats/statHomSta/financeStats.do (통계연보, rptdocGrpCd=01)
  - Ⅲ-1 보험종류별 수입보험료 (011)
  - Ⅳ-2 보험종류별 신계약   (015)
  - Ⅳ-1 계약성적표          (014)
표는 서버가 <td data-r data-c data-value> 격자로 내려주므로 좌표를 그대로 복원한다.
값은 원천 숫자만 옮기고 추정·보간하지 않는다(RULE #75).

출력: data/vendor/klia_sales_stats.json
사용: python3 scripts/insu/collect_sales_stats.py [--year 2026] [--month 09]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "vendor" / "klia_sales_stats.json"
KST = timezone(timedelta(hours=9))
BASE = "https://www.klia.or.kr"
LIST_URL = BASE + "/consumer/stats/statHomSta/selectFinanceStats.do"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
TABLES = {"011": "Ⅲ-1 보험종류별 수입보험료", "015": "Ⅳ-2 보험종류별 신계약",
          "014": "Ⅳ-1 계약성적표"}


def log(msg: str) -> None:
    print(msg, flush=True)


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


def fetch_group(s: requests.Session, year: str, month: str, grp: str) -> list[dict]:
    r = s.post(LIST_URL, data={"stdYYYY": year, "stdMM": month, "rptdocCd": "", "rptdocGrpCd": grp},
               timeout=90, headers={"X-Requested-With": "XMLHttpRequest",
                                    "Referer": BASE + "/consumer/stats/statHomSta/financeStats.do"})
    r.raise_for_status()
    return (r.json() or {}).get("listData") or []


def pick_period(s: requests.Session, year: str | None, month: str | None) -> tuple[str, str]:
    if year and month:
        return year, month
    y = year or str(datetime.now(KST).year)
    for m in (f"{i:02d}" for i in range(12, 0, -1)):
        try:
            rows = fetch_group(s, y, m, "01")
        except Exception as e:  # noqa: BLE001
            log(f"  {y}-{m} 조회 실패: {type(e).__name__}")
            continue
        if any(x.get("rptdocCd") in TABLES and (x.get("staVal") or "").count("<td") > 0 for x in rows):
            return y, m
    raise SystemExit(f"{y}년 판매실적 표를 찾지 못했습니다.")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", default="")
    ap.add_argument("--month", default="")
    args = ap.parse_args()

    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    s.get(BASE + "/consumer/stats/statHomSta/financeStats.do", timeout=40)

    year, month = pick_period(s, args.year or None, args.month or None)
    log(f"[KLIA] 기준년월 {year}-{month} 통계연보 조회")
    rows = fetch_group(s, year, month, "01")
    tables, missing = {}, []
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
        log(f"  {cd} {x.get('rptdocNm')}: 회사 {len(parsed['rows'])}행 · 열 {len(parsed['columns'])}개 · 단위 {parsed['unit']}")

    data = {
        "schema": "letsinsu.klia_sales_stats.v1",
        "collected_at": datetime.now(KST).isoformat(timespec="seconds"),
        "period": {"year": year, "month": month,
                   "label": f"{year}년 {int(month)}월 누적(1.1~{int(month)}월 말일)"},
        "source": {
            "name": "생명보험협회 통계연보(금융통계월보 생명보험편)",
            "url": BASE + "/consumer/stats/statHomSta/financeStats.do",
            "agency": "생명보험협회",
            "note": "국내 생명보험회사 업무보고서 기반. 통계청 국가승인통계.",
        },
        "tables": tables,
        "missing": missing,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    log(f"[KLIA] 저장: {OUT.relative_to(ROOT)} ({OUT.stat().st_size:,} bytes)")
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main())
