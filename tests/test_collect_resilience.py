"""협회 콘텐츠·판매실적 수집기의 장애 대응 회귀 테스트 (2027-01-01).

- 생명보험협회(KLIA): 해외 IP에서 POST가 WAF 자바스크립트 챌린지(HTTP 400)로 막힐 때
  ① 공식 다운로드(xlsx)로 같은 격자를 복원하고 ② 둘 다 막히면 기존 파일을 보존하고 건너뛴다.
  연초처럼 올해 표가 없으면 직전 연도로 내려가 최신 게시월을 찾는다.
- 보험개발원(KIDI): 일시 연결 오류는 재시도하고, 그래도 실패하면 직전 정본 항목을 유지한다.
"""
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "insu"))

import collect_associations as assoc  # noqa: E402
import collect_sales_stats as klia  # noqa: E402

import requests  # noqa: E402


CHALLENGE_HTML = (
    "<html><script>if(!window.XdGn4){var XdGn4={\"J\":\"EbZi\",\"o\":\"/\"};}</script>"
    "<script src=\"/consumer/stats/statHomSta/selectFinanceStats.do?evfw=st6B07Zew1zMExZv\"></script>"
    "<script>alert('서비스 이용에 불편을 드려 죄송합니다. 정상적인 서비스 이용 중 해당 알림창이 표시되는 경우,"
    " 서비스 담당자에게 문의해 주시기 바랍니다.');window.location.reload(true);</script></html>"
)


def make_xlsx(rows: list[list], merges: list[str] | None = None) -> bytes:
    """최소 xlsx(zip)를 만든다. 문자열은 sharedStrings, 숫자는 숫자 셀."""
    strings: list[str] = []

    def col_letter(n: int) -> str:
        s = ""
        while n:
            n, r = divmod(n - 1, 26)
            s = chr(65 + r) + s
        return s

    row_xml = []
    for ri, row in enumerate(rows, 1):
        cells = []
        for ci, val in enumerate(row, 1):
            if val is None:
                continue
            ref = f"{col_letter(ci)}{ri}"
            if isinstance(val, (int, float)):
                cells.append(f'<c r="{ref}"><v>{val}</v></c>')
            else:
                strings.append(str(val))
                cells.append(f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>')
        row_xml.append(f'<row r="{ri}">{"".join(cells)}</row>')
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    shared = "".join(f"<si><t>{s}</t></si>" for s in strings)
    merge_xml = ""
    if merges:
        merge_xml = f'<mergeCells count="{len(merges)}">' + "".join(
            f'<mergeCell ref="{m}"/>' for m in merges) + "</mergeCells>"
    sheet = (f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="{ns}">'
             f'<sheetData>{"".join(row_xml)}</sheetData>{merge_xml}</worksheet>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/sharedStrings.xml",
                   f'<?xml version="1.0" encoding="UTF-8"?><sst xmlns="{ns}">{shared}</sst>')
        z.writestr("xl/worksheets/sheet1.xml", sheet)
    return buf.getvalue()


def sample_xlsx() -> bytes:
    """014·015 형식(건수·금액 혼합) 격자. 헤더 3단, 빈 라벨 행·각주 행 포함."""
    rows = [
        ["Ⅲ-1. 보험종류별 수입보험료"],
        ["(단위 : 건, 백만원)"],
        ["구분", "개인보험", None, "단체보험"],
        [None, "보장성보험", "저축성보험", "합계"],
        [None, "건수", "금액", "건수"],
        ["가나생명", 7, 100.5, 3],
        ["\u3000", None, None, None],
        ["전사합계", 70, 1005, 30],
        ["1) 각주 행은 표가 아니다"],
    ]
    merges = ["B3:C3", "D3:D4", "B4:B4", "B4:B5", "C4:C5", "D5:D5", "A3:A5"]
    return make_xlsx(rows, merges)


class FakeResponse:
    def __init__(self, status=200, text="", content=None, content_type="text/html; charset=utf-8"):
        self.status_code = status
        self.text = text
        self.content = content if content is not None else text.encode("utf-8")
        self.headers = {"content-type": content_type}

    def json(self):
        return json.loads(self.text)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} Client Error")


class KliaChallengeTest(unittest.TestCase):
    def test_detects_waf_challenge(self):
        self.assertTrue(klia.is_waf_challenge(400, "text/html;charset=utf-8", CHALLENGE_HTML))
        self.assertFalse(klia.is_waf_challenge(200, "application/json; charset=utf-8", '[{"a":1}]'))
        self.assertFalse(klia.is_waf_challenge(200, "text/html", "<html><body>보통 페이지</body></html>"))

    def test_fetch_group_raises_challenge_on_400(self):
        class S:
            def post(self, *a, **k):
                return FakeResponse(400, CHALLENGE_HTML)
        with self.assertRaises(klia.WafChallenge):
            klia.fetch_group(S(), "2026", "10", "01")

    def test_candidate_years_falls_back_to_previous_year(self):
        page = ('<select id="stdYYYY" name="stdYYYY">'
                '<option value="2026">2026년</option><option value="2025">2025년</option></select>')
        years = klia.candidate_years(page, None, now_year=2027)
        self.assertIn("2026", years)
        self.assertLess(years.index("2026"), len(years))
        self.assertEqual(klia.candidate_years(page, "2024", now_year=2027), ["2024"])
        self.assertEqual(klia.candidate_years(None, None, now_year=2027)[:2], ["2027", "2026"])

    def test_pick_period_moves_to_previous_year_when_current_empty(self):
        page = ('<select id="stdYYYY" name="stdYYYY">'
                '<option value="2027">2027년</option><option value="2026">2026년</option></select>')
        calls = []

        class S:
            def post(self, url, data=None, **k):
                calls.append((data["stdYYYY"], data["stdMM"]))
                if data["stdYYYY"] == "2026" and data["stdMM"] == "10":
                    return FakeResponse(200, json.dumps({"listData": [
                        {"rptdocCd": "011", "staVal": '<td data-r="1" data-c="0" data-value="1">x</td>'}]}),
                        content_type="application/json; charset=utf-8")
                return FakeResponse(200, '{"listData": []}', content_type="application/json; charset=utf-8")

        with mock.patch.object(klia, "candidate_years", return_value=["2027", "2026"]):
            y, m, rows = klia.pick_period(S(), None, None, page)
        self.assertEqual((y, m), ("2026", "10"))
        self.assertEqual(len(rows), 1)
        # 2027년 12개월을 다 시도한 뒤 2026년 12→10월에서 멈춘다(11월은 빈 응답).
        self.assertEqual(calls[0], ("2027", "12"))
        self.assertEqual(calls[-1], ("2026", "10"))

    def test_pick_period_stops_at_first_challenge(self):
        calls = []

        class S:
            def post(self, url, data=None, **k):
                calls.append(data["stdMM"])
                return FakeResponse(400, CHALLENGE_HTML)

        with self.assertRaises(klia.WafChallenge):
            klia.pick_period(S(), None, None, "")
        self.assertEqual(len(calls), 1)


class KliaXlsxFallbackTest(unittest.TestCase):
    def test_parse_download_xlsx_rebuilds_grid(self):
        t = klia.parse_download_xlsx(sample_xlsx(), "015")
        self.assertEqual(t["unit"], "건, 백만원")
        self.assertEqual([c["name"] for c in t["columns"]],
                         ["개인보험 · 보장성보험 · 건수", "개인보험 · 저축성보험 · 금액", "단체보험 · 합계 · 건수"])
        self.assertEqual(t["headers"], ["구분", "구분", "구분"])
        self.assertEqual([r["label"] for r in t["rows"]], ["가나생명", "전사합계"])  # 빈 라벨·각주 행 제외
        row = t["rows"][0]["values"]
        self.assertEqual(row["1"], "7")            # 건수 그대로
        self.assertEqual(row["2"], "100500.0")     # 금액 ×1000 (백만원 → 천원)
        self.assertEqual(row["3"], "3")
        self.assertEqual(t["rows"][1]["values"]["2"], "1005000.0")

    def test_parse_download_xlsx_011_scales_all_columns(self):
        t = klia.parse_download_xlsx(sample_xlsx(), "011")
        row = t["rows"][0]["values"]
        self.assertEqual(row["1"], "7000.0")       # 011은 전 열이 금액
        self.assertEqual(row["2"], "100500.0")
        self.assertEqual(row["3"], "3000.0")

    def test_decode_download_accepts_base64_text(self):
        import base64
        raw = sample_xlsx()
        resp = FakeResponse(200, '"' + base64.b64encode(raw).decode() + '"',
                            content_type="appliacation/octet-stream;charset=UTF-8")
        self.assertEqual(klia._decode_download(resp)[:2], b"PK")
        resp2 = FakeResponse(200, "", content=raw, content_type="application/octet-stream")
        self.assertEqual(klia._decode_download(resp2)[:2], b"PK")


class FakeKliaSession:
    """GET 페이지 → POST 400 챌린지 → GET 공식 다운로드(게시월만 200 xlsx) 가짜 세션."""

    def __init__(self, download_blocked=False):
        self.headers = {}
        self.download_blocked = download_blocked
        self.download_calls = []

    def get(self, url, params=None, timeout=None):
        if url == klia.PAGE_URL:
            return FakeResponse(200, '<select id="stdYYYY"><option value="2027">2027년</option>'
                                     '<option value="2026">2026년</option></select>')
        if url == klia.DOWNLOAD_URL:
            self.download_calls.append((params["stdYYMM"], params["rptdocCd"]))
            if self.download_blocked:
                return FakeResponse(400, CHALLENGE_HTML)
            if params["stdYYMM"] == "202610":
                return FakeResponse(200, "", content=sample_xlsx(),
                                    content_type="appliacation/octet-stream;charset=UTF-8")
            return FakeResponse(404, "")
        raise AssertionError(url)

    def post(self, *a, **k):
        return FakeResponse(400, CHALLENGE_HTML)


class KliaMainFallbackTest(unittest.TestCase):
    def _run_main(self, fake_session, existing: dict | None) -> tuple[int, Path]:
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        out = Path(td.name) / "klia_sales_stats.json"
        if existing is not None:
            out.write_text(json.dumps(existing, ensure_ascii=False), encoding="utf-8")
        with mock.patch.object(klia, "OUT", out), \
                mock.patch.object(klia.requests, "Session", return_value=fake_session), \
                mock.patch.object(sys, "argv", ["collect_sales_stats.py"]):
            code = klia.main()
        return code, out

    def test_download_fallback_writes_latest_published_month(self):
        session = FakeKliaSession()
        code, out = self._run_main(session, None)
        self.assertEqual(code, 0)
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(data["fetch_method"], "download-xlsx")
        self.assertEqual(data["period"]["year"], "2026")
        self.assertEqual(data["period"]["month"], "10")
        self.assertEqual(data["missing"], [])
        self.assertEqual(set(data["tables"]), {"011", "015", "014"})
        # 2027년 12개월 + 2026년 12·11월은 게시 전(404)이라 011을 먼저 확인한다.
        self.assertIn(("202610", "011"), session.download_calls)
        self.assertIn(("202610", "014"), session.download_calls)

    def test_preserves_existing_file_when_both_routes_challenged(self):
        existing = {"schema": "letsinsu.klia_sales_stats.v1", "period": {"year": "2026", "month": "10"},
                    "tables": {"011": {"rows": [{"label": "가나생명", "values": {"1": "1"}}]}}}
        code, out = self._run_main(FakeKliaSession(download_blocked=True), existing)
        self.assertEqual(code, 0)  # graceful skip — 파이프라인 실패로 만들지 않는다
        self.assertEqual(json.loads(out.read_text(encoding="utf-8")), existing)

    def test_preserves_existing_file_when_no_table_published(self):
        class S(FakeKliaSession):
            def get(self, url, params=None, timeout=None):
                if url == klia.DOWNLOAD_URL:
                    return FakeResponse(404, "")
                return super().get(url, params=params, timeout=timeout)
        existing = {"period": {"year": "2026", "month": "10"}, "tables": {"011": {"rows": [{"label": "x"}]}}}
        code, out = self._run_main(S(download_blocked=True), existing)
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8")), existing)


class AssociationsResilienceTest(unittest.TestCase):
    def test_get_retry_retries_transient_connection_error(self):
        state = {"n": 0}

        class S:
            def get(self, url, params=None, timeout=None):
                state["n"] += 1
                if state["n"] < 3:
                    raise requests.ConnectionError("Max retries exceeded")
                return FakeResponse(200, "ok")

        with mock.patch.object(assoc.time, "sleep", lambda s: None):
            r = assoc.get_retry(S(), "https://www.kidi.or.kr/user/nd11592.do", attempts=3, what="kidi")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(state["n"], 3)

    def test_get_retry_raises_after_attempts(self):
        class S:
            def get(self, url, params=None, timeout=None):
                raise requests.Timeout("timed out")

        with mock.patch.object(assoc.time, "sleep", lambda s: None):
            with self.assertRaises(requests.Timeout):
                assoc.get_retry(S(), "https://www.kidi.or.kr/user/nd11592.do", attempts=2)

    def test_kidi_rows_retries_once_then_parses(self):
        html = ("<table><tr><td><a href=\"javascript:goBoardView('/user/nd11592.do','View','12345');\">"
                "보험개발원 보도자료 제목입니다</a></td><td>2026-12-30</td></tr></table>")
        state = {"n": 0}

        class S:
            def get(self, url, params=None, timeout=None):
                state["n"] += 1
                if state["n"] == 1:
                    raise requests.ConnectionError("Connection reset")
                if (params or {}).get("pageIndex", 1) > 1:
                    return FakeResponse(200, "<html><body>빈 페이지</body></html>")
                return FakeResponse(200, html)

        with mock.patch.object(assoc.time, "sleep", lambda s: None):
            rows = assoc.kidi_rows(S(), "/user/nd11592.do")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["published_at"], "2026-12-30")
        self.assertEqual(rows[0]["url"], "https://www.kidi.or.kr/user/nd11592.do?mode=View&boardNo=12345")

    def test_previous_items_and_carry_forward(self):
        old = {"items": [
            {"id": "kidi:a", "agency_key": "kidi", "board": "보도자료", "title": "옛 보도자료"},
            {"id": "kidi:b", "agency_key": "kidi", "board": "보도자료", "title": "옛 보도자료2"},
            {"id": "fss:c", "agency_key": "fss", "board": "보도자료", "title": "금감원"},
        ]}
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "insu_associations.json"
            p.write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
            prev = assoc.previous_items_by_board(p)
        items = []
        self.assertEqual(assoc.carry_forward(prev, "kidi", "보도자료", items), 2)
        self.assertEqual([i["id"] for i in items], ["kidi:a", "kidi:b"])
        # 직전 항목이 없는 게시판은 0건 유지
        self.assertEqual(assoc.carry_forward(prev, "kidi", "공지사항", items), 0)
        self.assertEqual(len(items), 2)
        # 파일이 없거나 깨져도 조용히 빈 매핑
        self.assertEqual(assoc.previous_items_by_board(Path(td) / "nope.json"), {})


if __name__ == "__main__":
    unittest.main()
