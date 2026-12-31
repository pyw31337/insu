#!/usr/bin/env python3
"""보험 협회·감독당국 콘텐츠 수집기 (2026-12-07).

공개된 공식 게시판만 수집한다(로그인·캡차·우회 없음). 각 어댑터는 실제 HTTP 응답에서
파싱한 제목·게시일·원문 링크만 레코드로 만든다. 수집 실패·차단은 blocked 에 그대로 남긴다.

장애 대응 (2027-01-01)
- 보험개발원(kidi.or.kr)처럼 일시적인 연결 오류는 get_retry 로 3회까지 다시 시도한다.
- 그래도 실패한 게시판은 직전 정본(data/insu_associations.json)의 항목을 그대로 유지하고
  원천 상태를 status="stale"(stale_items=n)로 남긴다 — 원천이 하루 끊겼다고 원장 항목이
  사라지지 않게 한다(2027-01-01 340→320건 회귀).

수집 원천
- 금융감독원: 보도자료·소비자경보·소비자유의사항·분쟁조정결정례·분쟁조정사례·분쟁해결기준·
  보험사기 적발통계·금융분쟁통계·보험회사종합공시·보험상품자료
- 생명보험협회(klia.or.kr): 공지사항·보도자료·회원사소식·보험사기 자료·자료실
- 생명보험협회 소비자포털(consumer.insure.or.kr): 분쟁사례 및 판례
- 보험개발원(kidi.or.kr): 보도자료·공지사항·보험뉴스
- 보험연구원(kiri.or.kr): 이슈보고서·정책/경영보고서·조사보고서
- 손해보험협회(knia.or.kr): 이 환경에서 TCP 연결이 차단됨 → blocked 에 기록

산출물: data/insu_associations.json

사용
    python3 scripts/insu/collect_associations.py
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests

from robots_block import is_blocked

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = DATA / "insu_associations.json"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"}

FSS = "https://www.fss.or.kr"
KLIA = "https://www.klia.or.kr"
CONSUMER = "https://consumer.insure.or.kr"
KIDI = "https://www.kidi.or.kr"
KIRI = "https://www.kiri.or.kr"

FSS_BOARDS = [
    # (bbs id, menuNo, 게시판명, 분류, 최대 페이지)
    ("B0000188", "200218", "보도자료", "보도자료", 2),
    ("B0000175", "200204", "소비자경보", "소비자안내", 2),
    ("B0000174", "200671", "소비자유의사항", "소비자안내", 2),
    ("B0000390", "201193", "분쟁조정결정례", "분쟁·판례", 2),
    ("B0000186", "200200", "금융분쟁통계", "통계", 1),
    ("B0000115", "200143", "보험상품자료", "공시", 1),
]

FSS_JOBS = [
    ("/fss/job/fncCnflCase/list.do", "201195", "분쟁조정사례", "분쟁·판례", 2),
    ("/fss/job/fncCnflPrcdnt/list.do", "201194", "분쟁해결기준", "분쟁·판례", 1),
    ("/fss/job/fncCnflNewsData/list.do", "201197", "분쟁 보도자료", "분쟁·판례", 1),
]

KLIA_BOARDS = [
    ("1", "공지사항", "공지", 2),
    ("2", "보도자료", "보도자료", 2),
    ("3", "회원사소식", "업계동향", 1),
    ("4", "보험사기 관련 자료", "보험사기", 1),
    ("8", "자료실", "자료", 1),
]

# 소비자용 피드에 의미 없는 운영 공고는 뺀다
LOW_VALUE = ("입찰", "공고", "용역", "채용", "모집", "시험장", "IT인프라", "제안입찰",
             "업무협약", "MOU", "기부", "워크숍", "세미나")

KIDI_BOARDS = [
    ("/user/nd11592.do", "보도자료", "보도자료", 2),
    ("/user/nd29455.do", "공지사항", "공지", 1),
    ("/user/nd6941.do", "보험뉴스", "업계동향", 2),
]

KIRI_LISTS = [
    ("52", "이슈보고서"),
    ("5", "정책·경영보고서"),
    ("6", "조사보고서"),
    ("7", "CEO Report"),
]

INSURANCE_HINTS = ("보험", "실손", "보장", "보험금", "보험료", "보험사기", "분쟁", "암", "치매",
                   "간병", "자동차", "연금", "특약", "약관", "치아", "펫", "민원")


def log(msg: str) -> None:
    print(msg, flush=True)


def session() -> requests.Session:
    s = requests.Session()
    s.headers.update(HEADERS)
    return s


def get_retry(s: requests.Session, url: str, *, params: dict | None = None, timeout: int = 40,
              attempts: int = 3, backoff: tuple[float, ...] = (2.0, 5.0), what: str = "") -> requests.Response:
    """일시적인 연결 오류(리셋·타임아웃·SSL 끊김)는 짧게 쉬었다가 다시 시도한다.

    2026-12-29·2027-01-01 보험개발원(kidi.or.kr)이 `Max retries exceeded ... ConnectionError`로
    한 번 끊겼을 때 그 원천 20건이 통째로 빠졌다. 같은 요청을 그대로 3회까지 다시 보낸다.
    """
    last: Exception | None = None
    for i in range(max(1, attempts)):
        try:
            return s.get(url, params=params, timeout=timeout)
        except (requests.ConnectionError, requests.Timeout) as e:
            last = e
            if i + 1 < attempts:
                wait = backoff[min(i, len(backoff) - 1)]
                log(f"    ! {what or url} 연결 실패({type(e).__name__}) — {wait:.0f}s 후 재시도 {i + 1}/{attempts - 1}")
                time.sleep(wait)
    assert last is not None
    raise last


def date_of(s: str | None) -> str | None:
    if not s:
        return None
    m = re.search(r"(20\d\d)[.\-/](\d\d)[.\-/](\d\d)", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.search(r"(20\d\d)[.\-/](\d\d)", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-01"
    return None


def clean(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = s.replace("&lsquo;", "‘").replace("&rsquo;", "’").replace("&amp;", "&")
    s = s.replace("&quot;", '"').replace("&#39;", "'").replace("&middot;", "·")
    s = s.replace("&#40;", "(").replace("&#41;", ")").replace("&#37;", "%")
    s = re.sub(r"&[a-zA-Z]+;", " ", s)
    s = re.sub(r"\s+N\s*-->\s*$", "", s)
    s = re.sub(r"\s*-->\s*$", "", s)
    return re.sub(r"\s+", " ", s).strip()


def fss_rows(s: requests.Session, board: str, menu: str) -> list[dict]:
    out = []
    for page in range(1, 4):
        r = s.get(f"{FSS}/fss/bbs/{board}/list.do", params={"menuNo": menu, "pageIndex": page}, timeout=40)
        if r.status_code != 200:
            break
        r.encoding = "utf-8"
        rows = re.findall(r'<td class="title">\s*<a href="([^"]+)"[^>]*>(.*?)</a>\s*</td>(.*?)</tr>', r.text, re.S)
        if not rows:
            break
        before = len(out)
        for href, title, rest in rows:
            date = re.search(r"<td>\s*(20\d\d-\d\d-\d\d)\s*</td>", rest)
            dept = re.search(r"<td>\s*([^<]{2,40}?)\s*</td>", rest)
            out.append({"title": clean(title), "url": urljoin(FSS, href),
                        "published_at": date_of(date.group(1)) if date else None,
                        "department": clean(dept.group(1)) if dept else None})
        if len(out) == before:
            break
        time.sleep(0.2)
    return out


def fss_job_rows(s: requests.Session, path: str, menu: str) -> list[dict]:
    """분쟁 사례·기준 게시판 — <tr> 단위로 제목 링크와 등록일을 짝지어 읽는다."""
    out = []
    for page in range(1, 4):
        r = s.get(FSS + path, params={"menuNo": menu, "pageIndex": page}, timeout=40)
        if r.status_code != 200:
            break
        r.encoding = "utf-8"
        before = len(out)
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", r.text, re.S):
            m = re.search(r'<a href="([^"]*view\.do[^"]*)"[^>]*>(.*?)</a>', tr, re.S)
            if not m:
                continue
            title = clean(m.group(2))
            if len(title) < 6:
                continue
            date = re.search(r"<td[^>]*>\s*(20\d\d-\d\d-\d\d)\s*</td>", tr)
            out.append({"title": title, "url": urljoin(FSS + path, m.group(1)),
                        "published_at": date_of(date.group(1)) if date else None,
                        "department": None})
        if len(out) == before:
            break
        time.sleep(0.2)
    return out


def klia_rows(s: requests.Session, board: str) -> list[dict]:
    out = []
    for page in range(1, 4):
        r = s.get(f"{KLIA}/board/{board}/list.do", params={"pageIndex": page}, timeout=40)
        if r.status_code != 200:
            break
        r.encoding = "utf-8"
        rows = re.findall(
            r"<a href=\"javascript:void\(0\);[^\"]*\"[^>]*onclick=\"fn_goView\('(\d+)','(\d+)','(\d+)'[^\"]*\)\"[^>]*>\s*([^<]+)</a>",
            r.text)
        if not rows:
            break
        # 행별 게시일: 제목 a 태그 뒤 첫 yyyy-mm-dd
        blocks = re.split(r"<tr[^>]*>", r.text)
        for block in blocks:
            m = re.search(r"fn_goView\('(\d+)','(\d+)','(\d+)'", block)
            if not m:
                continue
            title = re.search(r"fn_goView\('" + m.group(1) + r"'[^>]*>\s*(.*?)</a>", block, re.S)
            date = re.search(r"<td>\s*(20\d\d-\d\d-\d\d)\s*</td>", block)
            if not title:
                continue
            out.append({
                "title": clean(title.group(1)),
                "url": f"{KLIA}/board/{m.group(2)}/view.do?boardNo={m.group(1)}&boardMngNo={m.group(2)}&seq={m.group(3)}",
                "published_at": date_of(date.group(1)) if date else None,
                "department": None,
            })
        time.sleep(0.2)
    return out


def consumer_dispute_rows(s: requests.Session) -> list[dict]:
    out = []
    for page in range(1, 4):
        r = s.get(f"{CONSUMER}/counselCase/dispute/list.do", params={"pageIndex": page}, timeout=40)
        if r.status_code != 200:
            break
        r.encoding = "utf-8"
        before = len(out)
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", r.text, re.S):
            m = re.search(r"fn_goView\('(\d+)'\)", tr)
            if not m:
                continue
            cells = [clean(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
            if len(cells) < 5:
                continue
            title = cells[4]
            out.append({
                "title": title,
                "url": f"{CONSUMER}/counselCase/dispute/view.do?no={m.group(1)}",
                "published_at": date_of(title),
                "department": f"{cells[1]} · {cells[2]} · {cells[3]}".strip(" ·"),
            })
        if len(out) == before:
            break
        time.sleep(0.2)
    return out


def kidi_rows(s: requests.Session, path: str) -> list[dict]:
    out = []
    base = urljoin(KIDI, path)
    for page in range(1, 3):
        r = get_retry(s, base, params={"pageIndex": page}, timeout=40,
                      what=f"보험개발원 {path} p{page}")
        if r.status_code != 200:
            break
        r.encoding = "utf-8"
        blocks = re.split(r"<tr[^>]*>", r.text)
        before = len(out)
        for block in blocks:
            m = re.search(r"goBoardView\('([^']+)','View','([^']+)'\)", block)
            if not m:
                continue
            title = re.search(r"goBoardView\('[^']+','View','" + m.group(2) + r"'\);?\">\s*(.*?)</a>", block, re.S)
            date = re.search(r"<td>\s*(20\d\d[.\-]\d\d[.\-]\d\d)\s*</td>", block)
            if not title:
                continue
            out.append({"title": clean(title.group(1)),
                        "url": f"{KIDI}{m.group(1)}?mode=View&boardNo={m.group(2)}",
                        "published_at": date_of(date.group(1)) if date else None,
                        "department": None})
        if len(out) == before:
            break
        time.sleep(0.2)
    return out


def kiri_rows(s: requests.Session, cat: str) -> list[dict]:
    r = s.get(f"{KIRI}/report/reportList.do", params={"catId": cat}, timeout=40)
    if r.status_code != 200:
        return []
    r.encoding = "utf-8"
    out = []
    for m in re.finditer(r'<a href="(reportList\.do\?docId=\d+[^"]*)" class="list_cont">(.*?)</a>', r.text, re.S):
        href, block = m.group(1), m.group(2)
        t = re.search(r"<h3[^>]*>(.*?)</h3>", block, re.S)
        d = re.search(r"<span>\s*(20\d\d[.\-]\d\d)\s*</span>", block)
        if not t:
            continue
        out.append({"title": clean(t.group(1)),
                    "url": urljoin(KIRI + "/report/", href),
                    "published_at": date_of(d.group(1)) if d else None,
                    "department": None})
    return out


def previous_items_by_board(path: Path) -> dict[tuple, list[dict]]:
    """직전 정본(data/insu_associations.json)의 항목을 (agency_key, board)로 묶는다.

    원천이 일시 오류로 실패한 날 그 게시판의 항목이 원장에서 사라지지 않게 하려고 쓴다
    (2027-01-01 보험개발원 연결 실패로 340→320건).
    """
    try:
        prev = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}
    out: dict[tuple, list[dict]] = {}
    for it in prev.get("items") or []:
        key = (it.get("agency_key"), it.get("board"))
        out.setdefault(key, []).append(it)
    return out


def carry_forward(prev_by_board: dict[tuple, list[dict]], agency_key: str, board: str,
                  items: list[dict]) -> int:
    """이번에 실패한 게시판의 직전 항목을 items 에 그대로 다시 넣고 몇 건인지 돌려준다."""
    carried = prev_by_board.get((agency_key, board)) or []
    items.extend(carried)
    return len(carried)


def main() -> int:
    s = session()
    items: list[dict] = []
    sources: list[dict] = []
    blocked: list[dict] = []
    prev_by_board = previous_items_by_board(OUT)

    def add(agency: str, agency_key: str, board: str, category: str, rows: list[dict],
            url: str, ok: bool = True, error: str | None = None) -> None:
        n = 0
        for row in rows:
            if not row.get("title") or len(row["title"]) < 4:
                continue
            if category in ("공지", "자료") and any(k in row["title"] for k in LOW_VALUE):
                continue
            items.append({
                "id": f"{agency_key}:{row.get('url', '')[-48:]}",
                "agency": agency, "agency_key": agency_key, "board": board, "category": category,
                "title": row["title"][:220], "published_at": row.get("published_at"),
                "url": row["url"], "department": row.get("department"),
            })
            n += 1
        status = "ok" if ok else "error"
        kept = 0
        if not ok:
            # 이번에 실패한 게시판은 직전 정본의 항목을 그대로 유지한다(원문 링크·게시일 변경 없음).
            kept = carry_forward(prev_by_board, agency_key, board, items)
            if kept:
                status = "stale"
        sources.append({"agency": agency, "agency_key": agency_key, "board": board,
                        "url": url, "items": n if ok else kept, "status": status,
                        "error": (error or "")[:240] or None,
                        **(({"stale_items": kept} if kept else {}))})
        if ok:
            log(f"  {agency} · {board}: {n}건")
        elif kept:
            log(f"  {agency} · {board}: 0건 ({error}) — 직전 수집 {kept}건 유지(stale)")
        else:
            log(f"  {agency} · {board}: 0건 ({error})")

    for board, menu, label, category, pages in FSS_BOARDS:
        try:
            rows = fss_rows(s, board, menu)
            if board in ("B0000188", "B0000390"):  # 보도자료·분쟁조정결정례는 보험 관련 제목만
                before = len(rows)
                rows = [r for r in rows if any(k in r["title"] for k in INSURANCE_HINTS)]
                log(f"  [필터] {label} {before}→{len(rows)}건 (보험 관련)")
            add("금융감독원", "fss", label, category, rows, f"{FSS}/fss/bbs/{board}/list.do?menuNo={menu}")
        except Exception as e:  # noqa: BLE001
            add("금융감독원", "fss", label, category, [], f"{FSS}/fss/bbs/{board}/list.do?menuNo={menu}", False, str(e)[:240])
    for path, menu, label, category, _pages in FSS_JOBS:
        try:
            rows = fss_job_rows(s, path, menu)
            add("금융감독원", "fss", label, category, rows, FSS + path)
        except Exception as e:  # noqa: BLE001
            add("금융감독원", "fss", label, category, [], FSS + path, False, str(e)[:240])

    # robots.txt 가 전면 금지한 협회 호스트는 요청하지 않는다(scripts/insu/robots_block.py)
    for board, label, category, _pages in ([] if is_blocked(KLIA) else KLIA_BOARDS):
        try:
            rows = klia_rows(s, board)
            add("생명보험협회", "klia", label, category, rows, f"{KLIA}/board/{board}/list.do")
        except Exception as e:  # noqa: BLE001
            add("생명보험협회", "klia", label, category, [], f"{KLIA}/board/{board}/list.do", False, str(e)[:240])

    try:
        if is_blocked(CONSUMER):
            raise RuntimeError("robots.txt 전면 금지 — 수집 안 함")
        rows = consumer_dispute_rows(s)
        add("생명보험협회 소비자포털", "consumer", "분쟁사례 및 판례", "분쟁·판례", rows,
            f"{CONSUMER}/counselCase/dispute/list.do")
    except Exception as e:  # noqa: BLE001
        add("생명보험협회 소비자포털", "consumer", "분쟁사례 및 판례", "분쟁·판례", [],
            f"{CONSUMER}/counselCase/dispute/list.do", False, str(e)[:240])

    for path, label, category, _pages in KIDI_BOARDS:
        try:
            rows = kidi_rows(s, path)
            add("보험개발원", "kidi", label, category, rows, urljoin(KIDI, path))
        except Exception as e:  # noqa: BLE001
            add("보험개발원", "kidi", label, category, [], urljoin(KIDI, path), False, str(e)[:240])

    for cat, label in KIRI_LISTS:
        try:
            rows = kiri_rows(s, cat)
            add("보험연구원", "kiri", label, "연구·통계", rows, f"{KIRI}/report/reportList.do?catId={cat}")
        except Exception as e:  # noqa: BLE001
            add("보험연구원", "kiri", label, "연구·통계", [], f"{KIRI}/report/reportList.do?catId={cat}", False, str(e)[:240])

    # 손해보험협회 — 이 환경에서 TCP 연결 자체가 막힌다(외국 IP 차단). 시도 결과를 남긴다.
    for host in ("https://www.knia.or.kr/", "https://kpub.knia.or.kr/"):
        try:
            r = s.get(host, timeout=12)
            blocked.append({"agency": "손해보험협회", "url": host, "status": f"http_{r.status_code}",
                            "note": "응답 수신"})
        except Exception as e:  # noqa: BLE001
            blocked.append({"agency": "손해보험협회", "url": host,
                            "status": type(e).__name__, "note": str(e)[:160]})
    log(f"[손해보험협회] {len(blocked)}개 호스트 접속 실패/차단 기록")

    # 중복 제거: 같은 기관·제목은 최신 1건
    uniq: dict[tuple, dict] = {}
    for it in items:
        key = (it["agency_key"], re.sub(r"\s+", "", it["title"]))
        cur = uniq.get(key)
        if cur is None or (it.get("published_at") or "") > (cur.get("published_at") or ""):
            uniq[key] = it
    rows = sorted(uniq.values(), key=lambda x: (x.get("published_at") or "0000-00-00"), reverse=True)

    by_agency: dict[str, int] = {}
    by_category: dict[str, int] = {}
    for it in rows:
        by_agency[it["agency"]] = by_agency.get(it["agency"], 0) + 1
        by_category[it["category"]] = by_category.get(it["category"], 0) + 1

    payload = {
        "schema": "letsinsu.associations.v1",
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "counts": {"items": len(rows), "by_agency": by_agency, "by_category": by_category,
                   "sources_ok": sum(1 for x in sources if x["status"] == "ok"),
                   "sources_error": sum(1 for x in sources if x["status"] != "ok"),
                   "sources_stale": sum(1 for x in sources if x["status"] == "stale")},
        "sources": sources,
        "blocked": blocked,
        "items": rows,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    log(json.dumps(payload["counts"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
