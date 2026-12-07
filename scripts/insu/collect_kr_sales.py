#!/usr/bin/env python3
"""손해보험협회 판매실적 통계 수집 (한국 IP에서만 실행).

www.knia.or.kr 은 해외 IP 연결이 끊기므로 맥(집 아이맥·회사 맥미니)에서 실행한다.
화면: /data/gistat/statistics-monthly01?rptdocGrpCd=01 (분기별 손해보험통계)
      /data/gistat/statistics-monthly02?rptdocGrpCd=02 (금융통계월보 손해보험편)
데이터: GET /data/gistat/download/table?stdYymm=YYYYMM&rptdocCd=SZxxx  (HTML 표)

수집 대상 보고서(원천 화면의 설명 기준)
  SZ001 주요지표 / SZ004 종목별 보험료 현황 / SZ005 종목별 원수보험료 현황 / SZ006 사업실적표
표 구조가 화면마다 달라, 원본 HTML도 함께 보관해 파서를 확정할 수 있게 한다.

출력: data/vendor/knia_sales_stats.json, data/insu/kr_raw/knia_<code>_<stdYymm>.html
사용: python3 scripts/insu/collect_kr_sales.py [--std-yymm 202609]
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
OUT = ROOT / "data" / "vendor" / "knia_sales_stats.json"
RAW = ROOT / "data" / "vendor" / "knia_raw"
BASE = "https://www.knia.or.kr"
KST = timezone(timedelta(hours=9))
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
# 보고서 코드는 해마다 바뀐다(2026년 현재 GT1xx). 화면이 주는 목록을 그대로 따라간다.
MAX_REPORTS = 24


def log(m: str) -> None:
    print(m, flush=True)


def strip_tags(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()


def parse_grid(html: str) -> dict | None:
    """data-r/data-c 좌표가 있는 표를 열 이름·행 값으로 복원한다(손보협회 통계 표 형식)."""
    cells = []
    for m in re.finditer(r"<(t[hd])\b([^>]*)>(.*?)</\1>", html, re.S):
        attrs, body = m.group(2), m.group(3)
        r = re.search(r'data-r="(\d+)"', attrs)
        c = re.search(r'data-c="(\d+)"', attrs)
        if not (r and c):
            continue
        rs = re.search(r'rowspan="(\d+)"', attrs)
        cs = re.search(r'colspan="(\d+)"', attrs)
        val = re.search(r'data-value="([^"]*)"', attrs)
        cells.append({"r": int(r.group(1)), "c": int(c.group(1)),
                      "rs": int(rs.group(1)) if rs else 1, "cs": int(cs.group(1)) if cs else 1,
                      "text": strip_tags(body)[:40], "value": val.group(1) if val else None})
    if not cells:
        return None
    grid: dict[tuple[int, int], str] = {}
    for x in cells:
        for dr in range(x["rs"]):
            for dc in range(x["cs"]):
                grid.setdefault((x["r"] + dr, x["c"] + dc), x["text"])
    body_rows = sorted({x["r"] for x in cells if x["value"] is not None})
    if not body_rows:
        return None
    first = min(body_rows)
    head_rows = sorted({x["r"] for x in cells if x["value"] is None and x["c"] > 0 and x["r"] < first})
    max_c = max(c for _, c in grid)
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
        for x in cells:
            if x["r"] == r and x["c"] > 0 and x["value"] is not None:
                vals[str(x["c"])] = x["value"]
        if label:
            rows.append({"label": label, "values": vals})
    return {"columns": columns, "rows": rows}


def parse_tables(html: str) -> list[dict]:
    """<table> 기반 표를 캡션·헤더·행으로 복원한다(TUI grid 는 row 텍스트로 대체)."""
    grid = parse_grid(html)
    out = []
    for tb in re.findall(r"<table\b.*?</table>", html, re.S | re.I):
        cap = re.search(r"<caption[^>]*>(.*?)</caption>", tb, re.S | re.I)
        head = [strip_tags(x)[:30] for x in re.findall(r"<th[^>]*>(.*?)</th>", tb, re.S | re.I)]
        rows = []
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S | re.I):
            cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S | re.I)
            if any(strip_tags(c) for c in cells):
                rows.append([strip_tags(c)[:40] for c in cells])
        out.append({"caption": strip_tags(cap.group(1))[:80] if cap else "",
                    "head": head, "rows": rows[:60], "row_count": len(rows)})
    if grid and out:
        out[0]["grid"] = grid
    if not out and grid:
        out.append({"caption": "(grid)", "head": [c["name"] for c in grid["columns"]],
                    "rows": [[r["label"]] + [r["values"].get(str(c["c"]), "") for c in grid["columns"]]
                             for r in grid["rows"]], "row_count": len(grid["rows"]), "grid": grid})
    if not out:
        # TUI grid / div 표: 셀 텍스트를 행 단위로 모은다
        cells = re.findall(r'<div[^>]*class="[^"]*tui-grid-cell-content[^"]*"[^>]*>(.*?)</div>', html, re.S)
        if cells:
            texts = [strip_tags(c)[:40] for c in cells]
            width = 12
            out.append({"caption": "(tui grid)", "head": [],
                        "rows": [texts[i:i + width] for i in range(0, min(len(texts), 240), width)],
                        "row_count": len(texts) // width})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--std-yymm", default="")
    ap.add_argument("--months", default="3", help="최신 후보 월을 몇 개까지 시도할지")
    ap.add_argument("--push", action="store_true",
                    help="수집 후 data/vendor 를 커밋·푸시해 사이트 데이터까지 갱신(기본은 로컬 저장만)")
    args = ap.parse_args()

    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    s.get(BASE + "/data/gistat/statistics-monthly02?rptdocGrpCd=02", timeout=40)

    now = datetime.now(KST)
    candidates = [args.std_yymm] if args.std_yymm else []
    if not candidates:
        y, m = now.year, now.month
        for _ in range(int(args.months) + 2):
            m -= 1
            if m == 0:
                y, m = y - 1, 12
            candidates.append(f"{y}{m:02d}")

    reports: dict[str, list] = {}
    used: dict[str, str] = {}
    for yymm in candidates:
        for grp in ("02", "01"):
            if grp in used:
                continue
            try:
                r = s.get(BASE + "/data/gistat/reportList",
                          params={"year": yymm[:4], "stdYymm": yymm, "rptdocGrpCd": grp}, timeout=40)
                data = r.json()
            except Exception as e:  # noqa: BLE001
                log(f"  reportList {yymm}/{grp} 실패: {type(e).__name__}")
                continue
            rows = (data or {}).get("result") or []
            if rows:
                reports[grp] = [{"cd": x.get("rptdocCd"), "nm": x.get("rptdocNm")} for x in rows]
                used[grp] = yymm
                log(f"  {yymm} grp{grp}: 보고서 {len(rows)}종")
        if len(used) == 2:
            break

    tables, missing = {}, []
    RAW.mkdir(parents=True, exist_ok=True)
    for grp, items in reports.items():
        yymm = used.get(grp)
        for item in items[:MAX_REPORTS]:
            code = item.get("cd")
            if not code:
                continue
            try:
                r = s.get(BASE + "/data/gistat/download/table",
                          params={"stdYymm": yymm, "rptdocCd": code}, timeout=90)
                r.raise_for_status()
            except Exception as e:  # noqa: BLE001
                missing.append({"code": code, "name": item.get("nm"),
                                "reason": f"{type(e).__name__}: {str(e)[:100]}"})
                continue
            (RAW / f"knia_{code}_{yymm}.html").write_text(r.text, encoding="utf-8")
            parsed = parse_tables(r.text)
            tables[code] = {"title": item.get("nm") or code, "group": grp, "std_yymm": yymm,
                            "url": r.url, "bytes": len(r.content), "tables": parsed}
            log(f"  [{grp}] {code} {item.get('nm','')}: 표 {len(parsed)}개 · {len(r.content):,}B")

    data = {
        "schema": "letsinsu.knia_sales_stats.v1",
        "collected_at": datetime.now(KST).isoformat(timespec="seconds"),
        "std_yymm": used.get("02") or used.get("01"),
        "periods": used,
        "source": {"name": "손해보험협회 손해보험통계(금융통계월보 손해보험편)",
                   "url": BASE + "/data/gistat/statistics-monthly02?rptdocGrpCd=02",
                   "agency": "손해보험협회"},
        "reports": reports,
        "tables": tables,
        "missing": missing,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    log(f"[KNIAS] 저장: {OUT.relative_to(ROOT)} · 기준 {used} · 표 {len(tables)}종")

    if args.push and tables:
        import subprocess
        cmds = [
            ["git", "-C", str(ROOT), "pull", "--rebase", "--autostash", "-q"],
            ["git", "-C", str(ROOT), "add", "data/vendor/knia_sales_stats.json", "data/vendor/knia_raw"],
            ["git", "-C", str(ROOT), "-c", "user.name=letsinsu-mac",
             "-c", "user.email=mac@pyw31337.local", "commit", "-q", "-m",
             f"data(insu): 손해보험협회 판매실적 갱신 {used}"],
            ["git", "-C", str(ROOT), "push", "-q", "origin", "HEAD:main"],
        ]
        for cmd in cmds:
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode != 0 and "nothing to commit" not in (r.stdout + r.stderr):
                log(f"! git 실패({cmd[3] if len(cmd) > 3 else cmd[-1]}): {(r.stderr or r.stdout)[:160]}")
                break
        else:
            log("[KNIAS] data/vendor 커밋·푸시 완료")
    return 0


if __name__ == "__main__":
    sys.exit(main())
