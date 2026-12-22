"""보험사 공시실 어댑터: 각 사 '상품공시(판매·판매중지)' 목록을 상품×판매기간 버전 행으로 바꾼다.

행 형식(모든 어댑터 공통)
    {
      "insurer_id", "product_code", "product_name", "line", "category",
      "sale_start", "sale_end",            # 'YYYY-MM-DD' 또는 None(판매중)
      "on_sale": bool,
      "docs": {"terms": {...}, "method": {...}, "summary": {...}}   # 문서별 다운로드 방법
    }
docs 의 각 항목은 {"url": ...} (GET) 또는 {"url": ..., "form": {...}} (POST form) 이다.
새 보험사를 붙일 때는 아래 형식의 함수를 만들고 ADAPTERS 에 등록한다.
"""
from __future__ import annotations

import urllib.error
import urllib.parse
from datetime import datetime

import html
import json
import re

from common import WORK_DIR, PoliteClient, Throttled, now_iso, ymd


# 어댑터가 남기는 실행 메모(예: 요청 제한으로 일부만 수집) — collect_catalog 가 카탈로그에 기록
RUN_NOTES: dict[str, dict] = {}


# --------------------------------------------------------------------------- 삼성화재
def samsungfire(client: PoliteClient, log) -> list[dict]:
    base = "https://www.samsungfire.com"
    data = client.post_json(
        base + "/vh/data/VH.HDIF0103.do", {},
        headers={"Referer": base + "/vh/page/VH.HPIF0103.do"}, timeout=120,
    )
    rows = []
    for x in data["responseMessage"]["body"]["data"]["list"]:
        # 공시 화면 스크립트 기준: file1=보험약관, file2=사업방법서, file3=상품요약서
        docs = {}
        for key, kind in (("prdfilename1", "terms"), ("prdfilename2", "method"), ("prdfilename3", "summary")):
            if x.get(key):
                docs[kind] = {"url": base + x[key]}
        end = ymd(x.get("saleEnDt"))
        rows.append({
            "insurer_id": "insurer-001",
            "product_code": x.get("prdCode"),
            "product_name": (x.get("prdName") or "").strip(),
            "line": x.get("prdGun"),
            "category": x.get("prdGb"),
            "variant": x.get("jongGb") if x.get("jongGb") not in (None, "", "0") else None,   # 1종·2종 등
            "sale_start": ymd(x.get("saleStDt")),
            "sale_end": end,
            "on_sale": end is None,
            "docs": docs,
        })
    log(f"삼성화재: 목록 1회 요청 → {len(rows)}개 버전")
    return rows


# --------------------------------------------------------------------------- 메리츠화재
MERITZ = "https://www.meritzfire.com"


def _meritz_call(client: PoliteClient, srv: str, body: dict, screen: str) -> dict:
    now = datetime.now().strftime("%Y%m%d%H%M%S%f")[:17]
    header = {
        "encryDivCd": "0", "globId": "", "rcvmsgSrvId": srv, "resultRcvmsgSrvId": "", "esbIntfId": "",
        "exsIntfId": "", "ipv6Addr1": "", "ipv6Addr2": "", "teleMsgMacAdr": "", "envirInfoDivCd": "",
        "firstTranssLcatgBizafairCd": "", "transsLcatgBizafairCd": "", "reqRespnsDivCd": "Q", "syncDivCd": "S",
        "teleMsgReqDttm": now, "prcesResultDivCd": "", "teleMsgRespnsDttm": "", "clienTrespnsDttm": "",
        "handcapLcatgBizafairCd": "", "teleMsgVerDivCd": "", "langDivCd": "KR", "belongGrpCd": "", "empNo": "",
        "empId": "", "dptCd": "", "hgrkDptCd": "", "nxupDptCd": "", "transGrpCd": "F",
        "screenId": "/disclosure/product-announcement/product-list.do", "lowrnkScreenId": screen, "resveLet": "",
    }
    res = client.post_json(MERITZ + "/json.smart", {"header": header, "body": body},
                           headers={"Referer": MERITZ + "/disclosure/product-announcement/product-list.do"})
    return res.get("body") or {}


def meritzfire(client: PoliteClient, log) -> list[dict]:
    """상품마다 판매기간 목록을 따로 조회해야 해서 요청이 많다(약 1,300회).
    상품별 결과를 체크포인트에 쌓고, 사이트가 요청을 제한하면 멈췄다가 다음 실행에서 이어간다."""
    ck_path = WORK_DIR / "meritz_checkpoint.json"
    ck = json.loads(ck_path.read_text(encoding="utf-8")) if ck_path.exists() else {"products": {}}
    done = ck["products"]
    throttled = False

    def save():
        ck_path.parent.mkdir(parents=True, exist_ok=True)
        ck["updated_at"] = now_iso()
        ck_path.write_text(json.dumps(ck, ensure_ascii=False), encoding="utf-8")

    try:
        for notf, screen in (("Y", "/"), ("N", "/02")):           # Y=판매상품, N=판매중지상품
            for srt in range(1, 30):
                body = _meritz_call(client, "f.cg.he.cu.ua.o.bc.PbanBc.retrievePdList",
                                    {"notfYn": notf, "srtSq": str(srt)}, screen)
                cats = {str(c.get("srtSq")): c.get("cdNm") for c in body.get("pdList") or []}
                if str(srt) not in cats:
                    break
                products = body.get("pdDtlList") or []
                todo = [p for p in products if f"{notf}:{p.get('nwPdCd')}" not in done]
                log(f"메리츠화재 {'판매' if notf == 'Y' else '판매중지'} · {cats[str(srt)]}: 상품 {len(products)}개(남은 {len(todo)})")
                for p in todo:
                    lst = _meritz_call(client, "f.cg.he.cu.ua.o.bc.PbanBc.retrieveSalPdListForCdNm",
                                       {"notfYn": notf, "nwPdCd": p.get("nwPdCd")}, screen).get("salPdList") or []
                    done[f"{notf}:{p.get('nwPdCd')}"] = {"line": cats[str(srt)], "category": p.get("cdNm"),
                                                         "name": p.get("ttlNm"), "notf": notf, "list": lst}
                    if len(done) % 25 == 0:
                        save()
    except Throttled as e:
        throttled = True
        log(f"메리츠화재: 요청 제한 감지 — 여기서 멈추고 다음 실행에서 이어감 ({e})")
    save()

    rows, seen = [], set()
    for key, item in done.items():
        notf = item["notf"]
        for v in item["list"]:
            k = (v.get("ntbdDtlSeq"), v.get("ttlNm"))
            if k in seen:
                continue
            seen.add(k)
            docs = {}
            for f, kind, label in (("file1", "terms", "약관"), ("file2", "method", "사업방법서"),
                                   ("file3", "summary", "요약서")):
                token = v.get(f + "#[E]")          # 서버가 내려준 다운로드 토큰(화면과 같은 값)
                if token:
                    docs[kind] = {"url": MERITZ + "/hp/fileDownload.do",
                                  "form": {"path": token, "id": token,
                                           "orgFileName": f"{v.get('ttlNm', '')}{label}.pdf"}}
            end = ymd(v.get("putupEdDdTm"))       # '-' 이면 현재 판매 중인 버전
            rows.append({
                "insurer_id": "insurer-005",
                "product_code": key.split(":", 1)[1],
                "product_name": (v.get("ttlNm") or item.get("name") or "").strip(),
                "line": item["line"],
                "category": item.get("category") or item["line"],
                "sale_start": ymd(v.get("bgnDt")) or ymd(v.get("putupStDdTm")),
                "sale_end": end,
                "on_sale": notf == "Y" and end is None,
                "docs": docs,
            })
    RUN_NOTES["insurer-005"] = {"partial": throttled, "products_done": len(done)}
    log(f"메리츠화재: {len(rows)}개 버전{' (부분 — 제한으로 중단)' if throttled else ''}")
    return rows


# --------------------------------------------------------------------------- 흥국화재
HKFIRE = "https://www.heungkukfire.co.kr"
_HK_DOC = re.compile(r"fn_filedownX\('([^']*)','([^']*)',\s*'([^']*)'[^)]*\)[^>]*>\s*([^<]+)<")


def _strip(x: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>|\s+", " ", x)).strip()


def heungkukfire(client: PoliteClient, log) -> list[dict]:
    """서버가 표(10행/쪽)를 그려 주는 공시실. mode=go(판매)/stop(판매중지) × type 1장기·2일반·3자동차."""
    rows = []
    for mode in ("go", "stop"):
        for typ, line in (("1", "장기"), ("2", "일반"), ("3", "자동차")):
            page, last = 1, 1
            while page <= last:
                form = f"mode={mode}&type={typ}&page={page}".encode()
                _, _, body = client.request(HKFIRE + "/FRW/announce/insGoodsGongsiSale.do", data=form,
                                            headers={"Content-Type": "application/x-www-form-urlencoded"})
                h = body.decode("utf-8", "ignore")
                pages = [int(n) for n in re.findall(r"goPage\((\d+)\)", h)]
                last = max(pages + [page])
                for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
                    if "fn_filedownX" not in tr:
                        continue
                    tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
                    if len(tds) < 5:
                        continue
                    cat, _year, name, period = (_strip(t) for t in tds[:4])
                    start, _, end = period.partition("~")
                    docs = {}
                    for path, real, save, label in _HK_DOC.findall(tds[4]):
                        kind = "terms" if "약관" in label else "method" if "사업방법" in label else \
                            "summary" if "요약" in label else None
                        if kind and kind not in docs:
                            docs[kind] = {"url": HKFIRE + "/common/download.do",
                                          "form": {"filePath": path, "fileRealName": html.unescape(real),
                                                   "fileSaveName": save, "mode": "View"}}
                    end_d = ymd(end.strip())
                    rows.append({
                        "insurer_id": "insurer-008",
                        "product_code": None,
                        "product_name": name,
                        "line": line,
                        "category": cat,
                        "sale_start": ymd(start.strip()),
                        "sale_end": end_d,
                        "on_sale": mode == "go" and end_d is None,
                        "docs": docs,
                    })
                if page == 1 or page % 25 == 0 or page == last:
                    log(f"흥국화재 {'판매' if mode == 'go' else '판매중지'} · {line}: {page}/{last}쪽")
                page += 1
    log(f"흥국화재: {len(rows)}개 버전")
    return rows


# --------------------------------------------------------------------------- 공통: 체크포인트
STOP_ERRORS = (Throttled, urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ConnectionError)


class Checkpoint:
    """요청이 많은 공시실용: 항목별 결과를 쌓고, 제한·장애가 오면 멈췄다가 다음 실행에서 이어간다."""

    def __init__(self, name: str):
        self.path = WORK_DIR / f"{name}_checkpoint.json"
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        self.items: dict = self.data.setdefault("items", {})
        self._n = 0

    def put(self, key: str, value) -> None:
        self.items[key] = value
        self._n += 1
        if self._n % 25 == 0:
            self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data["updated_at"] = now_iso()
        self.path.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")


def _form(d: dict, encoding: str = "utf-8") -> bytes:
    return urllib.parse.urlencode(d, encoding=encoding).encode("ascii")


FORM_HDR = {"Content-Type": "application/x-www-form-urlencoded"}


# --------------------------------------------------------------------------- 현대해상
HI = "https://www.hi.co.kr"
_HI_LINE = {"01": "일반", "02": "자동차", "03": "장기", "04": "퇴직보험", "05": "퇴직연금"}


def _hi_call(client: PoliteClient, tran_id: str, req: dict, timeout: int = 60) -> dict:
    """화면의 doRequest 와 같은 평문 JSON 전문(암호화 없음, isSecure=false)."""
    body = {"header": {"gId": "", "tranId": tran_id, "channelId": "HI-HOME", "clientIp": "127.0.0.1",
                       "menuId": "100932", "loginId": None}, "request": req}
    res = client.post_json(HI + "/ajax.xhi", body, timeout=timeout,
                           headers={"Referer": HI + "/serviceAction.do?menuId=100932"})
    if (res.get("responseStatus") or {}).get("exceptionOccurred"):
        raise RuntimeError(f"{tran_id} 오류: {res.get('messages')}")
    d = res.get("data") or {}
    return d[0] if isinstance(d, list) else d


def hicoins(client: PoliteClient, log) -> list[dict]:
    """화면 첫 조회(HHCA0310M38S, 빈 조건)가 판매·판매중지 전체 버전을 한 번에 내준다."""
    data = _hi_call(client, "HHCA0310M38S", {}, timeout=180)
    rows = []
    for key, on in (("slYProdList", True), ("slNProdList", False)):
        lst = data.get(key) or []
        lst = json.loads(lst) if isinstance(lst, str) else lst
        for x in lst:
            docs = {}
            for f, kind in (("clauApnflId", "terms"), ("userMthdApnflId", "method"), ("prodSmryApnflId", "summary")):
                if x.get(f):
                    docs[kind] = {"hi_apnfl": x[f]}       # 받을 때 HHCA0310M26S 로 실제 경로를 묻는다
            end = ymd(x.get("slEdDt"))
            cat = (x.get("prodCatCd") or "")[:2]
            rows.append({
                "insurer_id": "insurer-002",
                "product_code": None,                     # repInsCd 는 연관상품 묶음 대표코드라 상품 식별에 못 쓴다
                "product_name": (x.get("prodNm") or "").strip(),
                "line": _HI_LINE.get(cat, "기타"),
                "category": _HI_LINE.get(cat, "기타"),
                "variant": x.get("prodTy") or None,       # 자동차보험은 같은 이름에 유형(prodTy)이 여럿
                "sale_start": ymd(x.get("slStDt")),
                "sale_end": end,
                "on_sale": on and end is None,
                "docs": docs,
            })
    # 같은 상품명·시작일에 약관이 다른 행이 드물게 있다(개정 당일 교체 등) → 종료일로 구분해 둘 다 남긴다
    seen: dict[tuple, int] = {}
    for r in rows:
        k = (r["product_name"], r["variant"], r["sale_start"])
        seen[k] = seen.get(k, 0) + 1
    for r in rows:
        if seen[(r["product_name"], r["variant"], r["sale_start"])] > 1:
            r["variant"] = f"{r['variant'] or ''}~{r['sale_end'] or '현재'}"
    log(f"현대해상: 목록 1회 요청 → {len(rows)}개 버전")
    return rows


def _hi_resolve(client: PoliteClient, apnfl: str) -> dict:
    d = _hi_call(client, "HHCA0310M26S", {"apnflId": apnfl})
    if not d.get("savFileNm"):
        raise FileNotFoundError(f"첨부 경로 없음: {apnfl}")
    name = urllib.parse.quote(f"{d['savFileNm']}.{d.get('flExts') or 'pdf'}", safe="")
    return {"url": f"{HI}/FileActionServlet/download/0{d['savPath']}/{name}"}


# --------------------------------------------------------------------------- KB손해보험
KB = "https://www.kbinsure.co.kr"
_KB_ROW = re.compile(r"<tr>\s*<td>\s*(판매중지|판매중)\s*</td>\s*<td>([^<]*)</td>\s*<td>([^<]*)</td>\s*"
                     r"<td[^>]*><a href=\"javascript:detail\('([^']*)','([^']*)','([^']*)'\);\">([^<]*)</a>", re.S)
_KB_VER = re.compile(r"<tr>\s*<td[^>]*>(\d{8})</td>\s*<td[^>]*>(\d{8})?\s*</td>(.*?)</tr>", re.S)


def kbinsure(client: PoliteClient, log) -> list[dict]:
    """목록 1회(devonRowSize 로 전체) + 상품별 판매기간 화면(약 4,100회). 체크포인트로 이어 받는다."""
    _, _, body = client.request(KB + "/CG802030001.ec", timeout=120, headers=FORM_HDR, data=_form(
        {"devonTargetRow": 1, "devonRowSize": 9999, "devonOrderBy": "", "gubun": "", "goodsNm": "",
         "onsaleYn": "", "bojongNo": "", "bojongSeq": ""}))
    products = _KB_ROW.findall(body.decode("cp949", "ignore"))
    log(f"KB손해보험: 상품 {len(products)}개")
    ck = Checkpoint("kbinsure")
    throttled = False
    try:
        for sale, line, code, no, gubun, seq, name in products:
            key = f"{no}:{gubun}:{seq}"
            if key in ck.items:
                continue
            _, _, b = client.request(KB + "/CG802030002.ec", headers={**FORM_HDR, "Referer": KB + "/CG802030001.ec"},
                                     data=_form({"devonTargetRow": 1, "devonOrderBy": "", "gubun": gubun, "goodsNm": "",
                                                 "onsaleYn": "", "bojongNo": no, "bojongSeq": seq}))
            h = b.decode("cp949", "ignore")
            if "판매시작일" not in h:
                raise Throttled(f"판매기간 표 없음: {key}")
            vers = []
            for st, en, cells in _KB_VER.findall(h):
                files = re.findall(r'href="/CG802030003\.ec\?fileNm=([^"]+)"[^>]*>\s*<img[^>]*alt="([^"]*)"', cells)
                vers.append([st, en or "", files])
            ck.put(key, {"sale": sale, "line": line.strip(), "code": code.strip(), "name": html.unescape(name).strip(),
                         "versions": vers})
            if len(ck.items) % 250 == 0:
                log(f"KB손해보험: {len(ck.items)}/{len(products)}개 상품")
    except STOP_ERRORS as e:
        throttled = True
        log(f"KB손해보험: 요청 제한/장애 감지 — 여기서 멈추고 다음 실행에서 이어감 ({e})")
    ck.save()

    rows = []
    for key, it in ck.items.items():
        no, _, seq = key.split(":")
        code = it["code"] or no.strip()
        pcode = (code if seq == "1" else f"{code}-{seq}") if code else key     # 같은 코드의 1종·2종은 seq 로 구분
        vers = [v for i, v in enumerate(it["versions"]) if v not in it["versions"][:i]]   # 완전히 같은 행 제거
        starts = [v[0] for v in vers]
        for st, en, files in vers:
            docs = {}
            for fname, alt in files:
                kind = "terms" if "약관" in alt else "method" if "사업방법" in alt else "summary" if "요약" in alt else None
                if kind and kind not in docs:
                    fname = html.unescape(fname)
                    docs[kind] = {"url": f"{KB}/CG802030003.ec?fileNm=" + urllib.parse.quote(fname, encoding="cp949")}
            # 판매기간 화면이 같은 날짜에 종(種)별 행을 함께 내주는 경우가 있다(약 900건) → 약관 파일명으로 구분해 모두 남긴다
            term = next((html.unescape(f) for f, a in files if "약관" in a), None) or (files[0][0] if files else "")
            end = ymd(en)
            rows.append({
                "insurer_id": "insurer-004", "product_code": pcode,
                "product_name": it["name"] or f"{it['line']} (상품코드 {code}, 공시실에 상품명 없음)",
                "line": it["line"], "category": it["line"],
                "variant": term.rsplit(".", 1)[0] if starts.count(st) > 1 else None,
                "sale_start": ymd(st), "sale_end": end,
                "on_sale": it["sale"] == "판매중" and end is None, "docs": docs,
            })
    want = {f"{no}:{gubun}:{seq}" for _, _, _, no, gubun, seq, _ in products}
    partial = throttled or not want <= set(ck.items)
    RUN_NOTES["insurer-004"] = {"partial": partial, "products_done": len(ck.items),
                                **({"note": f"상품 {len(ck.items)}/{len(want)}개 수집, 체크포인트로 이어 받는 중"} if partial else {})}
    log(f"KB손해보험: {len(rows)}개 버전{' (부분)' if partial else ''}")
    return rows


# --------------------------------------------------------------------------- 롯데손해보험
LOTTE = "https://www.lotteins.co.kr"
_LT_ROW = re.compile(r"<tr><td class='alignC'>([^<]*)</td><td class='alignC'>([^<]*)</td>"
                     r"<td class='alignC'>([^<]*?)~\s*(?:<br>)?([^<]*)</td>(.*?)</tr>", re.S)
_LT_DOC = re.compile(r"href=(/upload/\S+?)\s+title='새창열림_([^ ']+)")


def _lotte_post(client: PoliteClient, fields: dict) -> str:
    base = {"ops_tc": "dfi.c.d.g.cmd.Cdg079Cmd", "rtnUri": "/web/C/D/H/cdh190_result.jsp",
            "lcode": "", "mcode": "", "scode": "", "startdate": ""}
    _, _, b = client.request(LOTTE + "/CChannelSvl", data=_form({**base, **fields}, "cp949"), timeout=120,
                             headers={**FORM_HDR, "Referer": LOTTE + "/web/C/D/H/cdh190.jsp"})
    return b.decode("cp949", "ignore")


def _lotte_search(client: PoliteClient, word: str) -> list[tuple]:
    """상품명 검색 결과는 판매·판매중지 버전을 문서 링크와 함께 한 번에 그린다."""
    h = _lotte_post(client, {"task": "searchKey", "issale": "Y", "srcPrdNm": word})
    a = h.find('getElementById("searchviewissale").innerHTML = "')
    b = h.find('getElementById("searchviewisnotsale").innerHTML = "')
    if a < 0 or b < 0:
        raise Throttled(f"검색 결과 영역 없음: {word}")
    out = []
    for seg, on in ((h[a:b], True), (h[b:], False)):
        out += [(on,) + r for r in _LT_ROW.findall(seg)]
    return out


def lotteins(client: PoliteClient, log) -> list[dict]:
    """'보험' 검색 1회로 대부분을 받고, 분류별 상품명 목록(38회)과 맞춰 빠진 상품만 이름으로 다시 검색한다."""
    found = _lotte_search(client, "보험")
    names = {}
    for issale in ("Y", "N"):
        for lc, mc in [("01", f"{i:02d}") for i in range(1, 12)] + [("02", "01")] + \
                      [("03", f"{i:02d}") for i in range(1, 7)] + [("04", "01")]:
            h = _lotte_post(client, {"task": f"gostep2{'issale' if issale == 'Y' else 'isnotsale'}",
                                     "lcode": lc, "mcode": mc, "issale": issale})
            for n in re.findall(r"step3\('[^']*','[^']*','[^']*'\);[^>]*>\s*<span>([^<]*)</span>", h):
                names[html.unescape(n).strip()] = issale
    have = {html.unescape(r[2]).strip() for r in found}
    missing = [n for n in names if n not in have]
    log(f"롯데손해보험: 검색 {len(found)}개 버전 · 분류 목록 상품 {len(names)}개 중 누락 {len(missing)}개 재검색")
    for n in missing:
        found += [r for r in _lotte_search(client, n) if html.unescape(r[2]).strip() == n]
    rows = []
    for on, line, name, st, en, cells in found:
        docs = {}
        for href, label in _LT_DOC.findall(cells):
            kind = "terms" if label.startswith("약관") else "method" if "사업방법" in label else \
                "summary" if "요약" in label else None
            if kind and kind not in docs:
                docs[kind] = {"url": LOTTE + href}
        end = ymd(en.strip())
        rows.append({
            "insurer_id": "insurer-007", "product_code": None, "product_name": html.unescape(name).strip(),
            "line": line.strip(), "category": line.strip(),
            "sale_start": ymd(st.strip()), "sale_end": end, "on_sale": on and end is None, "docs": docs,
        })
    log(f"롯데손해보험: {len(rows)}개 버전")
    return rows


# --------------------------------------------------------------------------- 한화생명
HWLIFE = "https://www.hanwhalife.com"
_HWL = HWLIFE + "/main/disclosure/goods/goodslist/"


def hanwhalife(client: PoliteClient, log) -> list[dict]:
    """판매/판매중지 × 상품구분(약 18개) → 상품 목록 → 상품별 판매기간(getList3). 체크포인트로 이어 받는다.
    원문 PDF 서버(file.hanwhalife.com)는 robots.txt 가 전체를 금지하므로 문서 링크는 저장하지 않는다."""
    ck = Checkpoint("hanwhalife")
    throttled = False

    def call(path: str, flag: str, **kw) -> dict:
        f = {"PType": "1", "sellFlag": flag, "goodsType": "", "sellType": "", "goodsIndex": "", "schText": "",
             "__MENU_ID": "DF_GDGL000_P10000" if flag == "Y" else "DF_GDGL000_P20000", **kw}
        _, _, b = client.request(_HWL + path, data=_form(f), headers={**FORM_HDR, "X-Requested-With": "XMLHttpRequest",
                                                                       "Referer": _HWL + "DF_GDGL000_P10000.do"})
        if not b.strip():
            raise Throttled(f"빈 응답: {path}")
        d = json.loads(b.decode("utf-8"))
        if (d.get("status") or {}).get("code") not in (None, "0000"):
            raise Throttled(f"{path}: {d.get('status')}")
        return d

    total = 0
    try:
        for flag in ("Y", "N"):
            cats = ck.data.setdefault("cats", {}).get(flag) or call("getList.do", flag).get("list1") or []
            ck.data["cats"][flag] = cats
            for c in cats:
                ckey = f"{flag}:{c['SELL_TYPE']}:{c['GOODS_TYPE']}"
                prods = ck.data.setdefault("prods", {}).get(ckey)
                if prods is None:
                    prods = call("getList2.do", flag, sellType=c["SELL_TYPE"], goodsType=c["GOODS_TYPE"]).get("list2") or []
                    ck.data["prods"][ckey] = prods
                total += len(prods)
                for p in prods:
                    key = f"{flag}:{p['IDX']}"
                    if key in ck.items:
                        continue
                    lst = call("getList3.do", flag, sellType=c["SELL_TYPE"], goodsType=c["GOODS_TYPE"],
                               goodsIndex=str(p["IDX"])).get("list3") or []
                    ck.put(key, {"line": f"{c['SELL_TYPE_NM']} {c['GOODS_TYPE_NM']}", "name": p["GOODS_NAME"],
                                 "list": [[v.get("SELL_START_DT"), v.get("SELL_END_DT")] for v in lst]})
                    if len(ck.items) % 200 == 0:
                        log(f"한화생명: {len(ck.items)}개 상품")
    except STOP_ERRORS as e:
        throttled = True
        log(f"한화생명: 요청 제한/장애 감지 — 여기서 멈추고 다음 실행에서 이어감 ({e})")
    ck.save()
    rows = []
    for key, it in ck.items.items():
        for st, en in it["list"]:
            end = ymd(en)
            rows.append({
                "insurer_id": "insurer-014", "product_code": key.split(":", 1)[1], "product_name": it["name"].strip(),
                "line": it["line"], "category": it["line"], "sale_start": ymd(st), "sale_end": end,
                "on_sale": key.startswith("Y:") and end is None, "docs": {},
            })
    partial = throttled or len(ck.items) < total
    RUN_NOTES["insurer-014"] = {"partial": partial, "products_done": len(ck.items),
                                **({"note": f"상품 {len(ck.items)}/{total}개 수집, 체크포인트로 이어 받는 중"} if partial else {})}
    log(f"한화생명: {len(rows)}개 버전{' (부분)' if partial else ''}")
    return rows


# --------------------------------------------------------------------------- 교보생명
KYOBO = "https://www.kyobo.com"
_KYOBO_LINE = {"PAMS01": "교육보험", "PAMS02": "연금보험", "PAMS03": "저축보험", "PAMS04": "보장성보험",
               "PAMS05": "기업보험", "PAMS06": "통신판매전용", "PAMS07": "방카슈랑스전용", "PAMS08": "퇴직연금",
               "PAMS09": "퇴직보험", "PAMS10": "온라인보험"}
_KYOBO_SUB = {"PAMS02": {"01": "적격", "02": "비적격", "03": "계약인수", "04": "기타"},
              "PAMS04": {"01": "재해상해", "02": "암/건강", "03": "종신/정기", "04": "중도부가특약/기타"},
              "PAMS05": {"01": "보장", "02": "저축", "03": "연금"}}


def _kyobo_call(client: PoliteClient, path: str, payload: dict) -> dict:
    res = client.post_json(KYOBO + path, payload, timeout=120,
                           headers={"Referer": KYOBO + "/dgt/web/product-official/all-product/search"})
    if (res.get("header") or {}).get("code") != "SUCCESS":
        raise Throttled(f"{path}: {res.get('header')}")
    return res.get("body") or {}


def kyobo(client: PoliteClient, log) -> list[dict]:
    """전체 상품 목록 1회(판매·판매중지) + 상품별 판매기간·문서(약 1,100회). 체크포인트로 이어 받는다."""
    body = _kyobo_call(client, "/dtc/product-official/find-allProductSearch", {
        "dgtPdtAtrDvCd": "M", "dgtPdtAtrLclCd": "", "dgtPdtAtrMclCd": "99", "dgtPdtAtrSmclCd": "99", "saleYn": "",
        "dgtMseAddiPsYn": "", "searchTxt": "", "currentPage": 1, "pagePerSize": 9999, "pageNumber": 10,
        "deviceDv": "pc"})
    products = body.get("list") or []
    if body.get("listCnt") and len(products) < body["listCnt"]:
        log(f"교보생명: 목록 {len(products)}/{body['listCnt']}개만 받음")
    ck = Checkpoint("kyobo")
    throttled = False
    try:
        for p in products:
            key = str(p["dgtPdtAtrSeqtId"])
            if key in ck.items:
                continue
            d = _kyobo_call(client, "/dtc/product-official/find-allProductSearchDetail", {"dgtPdtPdSeqtId": p["dgtPdtAtrSeqtId"]})
            files = d.get("list2") or []
            vers = []
            for i, v in enumerate(d.get("list") or []):
                f = files[i] if i < len(files) else {}
                vers.append([v.get("saleStDt"), v.get("saleEdDt"), f.get("temp01"), f.get("temp02"), f.get("temp03")])
            ck.put(key, vers)
            if len(ck.items) % 200 == 0:
                log(f"교보생명: {len(ck.items)}/{len(products)}개 상품")
    except STOP_ERRORS as e:
        throttled = True
        log(f"교보생명: 요청 제한/장애 감지 — 여기서 멈추고 다음 실행에서 이어감 ({e})")
    ck.save()

    def link(name):
        # 한글 파일명을 그대로 둔다(카탈로그 27% 절약). 받을 때 download_spec 이, 화면에서는 브라우저가 UTF-8로 인코딩
        return {"url": KYOBO + "/file/ajax/download?fName=/dtc/pdf/mm/" + name}

    rows = []
    for p in products:
        vers = ck.items.get(str(p["dgtPdtAtrSeqtId"]))
        if vers is None:
            continue
        mcl = p.get("dgtPdtAtrMclCd") or ""
        sub = _KYOBO_SUB.get(mcl, {}).get(p.get("dgtPdtAtrSmclCd") or "")
        for st, en, t1, t2, t3 in vers:
            docs = {}
            if t2:
                docs["terms"] = link(t2)
            if t3:
                docs["method"] = link(t3)
            if t1 and mcl not in ("PAMS08", "PAMS09"):     # 퇴직연금·퇴직보험의 첫 칸은 요약서가 아니라 계약서
                docs["summary"] = link(t1)
            end = ymd(en)
            rows.append({
                "insurer_id": "insurer-015", "product_code": str(p["dgtPdtAtrSeqtId"]),   # dgtPdtCd 는 서로 다른 상품이 함께 쓰는 경우가 많다
                "product_name": (p.get("dgtPdtAtrNm") or "").strip(),
                "line": _KYOBO_LINE.get(mcl, "기타"), "category": f"{_KYOBO_LINE.get(mcl, '기타')}{f'({sub})' if sub else ''}",
                "sale_start": ymd(st), "sale_end": end, "on_sale": p.get("saleYn") == "Y" and end is None, "docs": docs,
            })
    partial = throttled or len(ck.items) < len(products)
    RUN_NOTES["insurer-015"] = {"partial": partial, "products_done": len(ck.items),
                                **({"note": f"상품 {len(ck.items)}/{len(products)}개 수집, 체크포인트로 이어 받는 중"} if partial else {})}
    log(f"교보생명: {len(rows)}개 버전{' (부분)' if partial else ''}")
    return rows


# --------------------------------------------------------------------------- 라이나생명
LINA_API = "https://api.lina.co.kr/public/contents/v1/disclosure"
LINA = "https://www.lina.co.kr"
LINA_DOCS = LINA + "/cms/upload/upload/docs/disclosure/"
_LINA_HDR = {"Referer": LINA + "/"}
_LINA_Q = "KliaProdClcd=&KcisInsKcd=02&searchKey=&inscd=&prodPbanGrpCd=&tabTitle="


def _lina_list(client: PoliteClient, ep: str, mtrt: str) -> list[dict]:
    res = client.get_json(f"{LINA_API}/{ep}?mtrtDcd={mtrt}&{_LINA_Q}", headers=_LINA_HDR)
    return res.get("listDisclosure") or []          # resultCode -1 = 해당 구분 없음


def lina(client: PoliteClient, log) -> list[dict]:
    """공시실이 쓰는 공개 JSON(판매 목록 1회 + 판매중지 특약 1회 + 상품군별 판매기간 조회)로 수집한다.
    상품군(insureCd, prodPbanGrpCd)마다 1회 조회하며 체크포인트로 이어 받는다."""
    groups: dict[tuple, dict] = {}
    for ep, mtrt, ended in (("product-list", "", False), ("end-product", "R", True)):
        for it in _lina_list(client, ep, mtrt):
            key = (it["insureCd"], it.get("prodPbanGrpCd") or "", ended)
            groups.setdefault(key, {**it, "_ended": ended})
    ck = Checkpoint("lina")
    throttled = False
    todo = [(k, g) for k, g in groups.items() if "|".join(map(str, k)) not in ck.items]
    try:
        for k, g in todo:
            ep = "end-product-detail" if g["_ended"] else "product-list-detail"
            q = f"insureCd={k[0]}&prodPbanGrpCd={k[1]}" + (f"&insRenwPrcsPsbYn={g.get('insRenwPrcsPsbYn') or 'N'}" if g["_ended"] else "")
            res = client.get_json(f"{LINA_API}/{ep}?{q}", headers=_LINA_HDR, timeout=90)
            ck.put("|".join(map(str, k)), res.get("listDisclosure") or [])
            if len(ck.items) % 200 == 0:
                log(f"라이나생명: {len(ck.items)}/{len(groups)}개 상품군")
    except STOP_ERRORS as e:
        throttled = True
        log(f"라이나생명: 요청 제한/장애 감지 — 여기서 멈추고 다음 실행에서 이어감 ({e})")
    ck.save()
    rows = []
    for k, g in groups.items():
        for d in ck.items.get("|".join(map(str, k))) or []:
            docs = {}
            for kind, f in (("terms", d.get("productProvision")), ("method", d.get("productMethod")), ("summary", d.get("productSumary"))):
                if f and f != "-":
                    docs[kind] = {"url": LINA_DOCS + f}
            end = ymd(d.get("sellEndDt"))
            sect = d.get("itemSection") or ""
            rows.append({
                "insurer_id": "insurer-023", "product_code": k[0] + (f"~{k[1]}" if k[1] else ""),
                "variant": sect if sect and sect != "최초계약" else None,
                "product_name": (d.get("insNm") or g.get("insNm") or "").strip(),
                "line": "특약" if g["_ended"] or "특약" in (d.get("insNm") or "") else "보험", "category": "",
                "sale_start": ymd(d.get("sellOpnDt")), "sale_end": end, "on_sale": end is None and not g["_ended"], "docs": docs,
            })
    partial = throttled or len(ck.items) < len(groups)
    RUN_NOTES["insurer-023"] = {"partial": partial, "products_done": len(ck.items),
                                **({"note": f"상품군 {len(ck.items)}/{len(groups)}개 수집, 체크포인트로 이어 받는 중"} if partial else {})}
    log(f"라이나생명: {len(rows)}개 버전{' (부분)' if partial else ''}")
    return rows

# --------------------------------------------------------------------------- AIG손해보험
AIG = "https://www.aig.co.kr"
_AIG_DOCS = (("clauFileId", "clauFileSeqn", "terms"), ("bzMthdFileId", "bzMthdFileSeqn", "method"),
             ("prodSmryFileId", "prodSmryFileSeqn", "summary"))


def aig(client: PoliteClient, log) -> list[dict]:
    """공시 JSON(bomservice DPWOS002): 판매(Y)·판매중지(N) × 대분류 01~04 8회(03 은 지금 비어 있지만 생길 수 있어 함께 조회)."""
    rows = []
    for use in ("Y", "N"):
        for lrg in ("01", "02", "03", "04"):
            d = client.post_json(AIG + "/bomservice.do", {
                "header": {"txCode": "DPWOS002"},
                "payload": {"useYn": use, "pancLrgCfcd": lrg, "pancMdimCfcd": "", "prodCd": "", "pdnm": ""}},
                headers={"Referer": AIG + "/wo/dpwot001.html?menuId=MS702"}, timeout=120)
            got = (d.get("payload") or {}).get("prodDisclosureList") or []
            log(f"AIG손해보험 useYn={use} 대분류 {lrg}: {len(got)}행")
            for x in got:
                docs = {}
                for idf, seqf, kind in _AIG_DOCS:
                    fid = x.get(idf)
                    if fid and str(fid) not in ("0", "None"):
                        docs[kind] = {"url": f"{AIG}/downLoadFiles.do?fileId={fid}&fileSeq={x.get(seqf) or 1}"
                                             "&fileType=&fileGb=&viewType="}
                end = ymd((x.get("endt") or "")[:10])
                rows.append({
                    "insurer_id": "insurer-011", "product_code": (x.get("prodCd") or "").strip() or None,
                    "product_name": (x.get("pdnm") or "").strip(),
                    "line": x.get("mclfNm") or ("장기" if lrg == "01" else "일반"),
                    "category": x.get("mclfNm"),
                    "variant": f"공시{x.get('pancId')}" if not x.get("stDt") else None,
                    "sale_start": ymd((x.get("stDt") or "")[:10]), "sale_end": end,
                    "on_sale": use == "Y" and end is None, "docs": docs,
                })
    log(f"AIG손해보험: {len(rows)}개 버전")
    return rows


# --------------------------------------------------------------------------- 농협생명
NHLIFE = "https://www.nhlife.co.kr"
_NHL_ROW = re.compile(r'<th scope="row">(.*?)</th>\s*<td class="tLeft" title="([^"]*)"\s*>.*?</td>\s*<td>(.*?)</td>', re.S)
_NHL_VER = re.compile(r"<tr>\s*<td>\s*([0-9-]{10})\s*~\s*([0-9-]{10}|현재)\s*</td>(.*?)</tr>", re.S)
_NHL_DOC = re.compile(r"popupPdfViewer\('([^']+)',\s*'(\d)'\)")
_NHL_KIND = {"0": "summary", "1": "method", "2": "terms"}     # 공시 팝업 열 순서: 요약서·사업방법서·약관


def nhlife(client: PoliteClient, log) -> list[dict]:
    """전체상품공시(서버 렌더링 목록 10개/쪽) + 상품별 '기간별 다운로드' 팝업(약 930회, 체크포인트)."""
    hdr = {**FORM_HDR, "Referer": NHLIFE + "/ho/on/HOON0004M00.nhl"}
    products, page, last = [], 1, 1
    while page <= last:
        _, _, b = client.request(NHLIFE + "/ho/on/HOON0004M00.nhl", headers=hdr,
                                 data=_form({"prsPagcn": page, "selProdNm": "", "useyn": "", "prodDcd": ""}))
        h = b.decode("utf-8", "ignore")
        last = max([int(n) for n in re.findall(r"linkPage\((\d+)\)", h)] + [page])
        got = [(_strip(c), html.unescape(n).strip(), _strip(st)) for c, n, st in _NHL_ROW.findall(h)]
        if not got:
            raise Throttled(f"농협생명 목록 {page}쪽 비어 있음")
        products += got
        page += 1
    log(f"농협생명: 상품 {len(products)}개({last}쪽)")
    ck = Checkpoint("nhlife")
    throttled = False
    try:
        for cat, name, st in products:
            if name in ck.items:
                continue
            vers, pg, pages = [], 1, 1
            while pg <= pages:
                _, _, b = client.request(NHLIFE + "/ho/on/HOON0004P10.nhl", headers=hdr,
                                         data=_form({"prsPagcn": pg, "selProdNm": name, "useyn": "", "prodDcd": ""}))
                h = b.decode("utf-8", "ignore")
                if "기간별 다운로드" not in h:
                    raise Throttled(f"팝업 응답 이상: {name}")
                pages = max([int(n) for n in re.findall(r"popLinkPage\((\d+)\)", h)] + [pg])
                for a, z, cells in _NHL_VER.findall(h):
                    vers.append([a, "" if z == "현재" else z, _NHL_DOC.findall(cells)])
                pg += 1
            ck.put(name, {"cat": cat, "sale": st, "versions": vers})
            if len(ck.items) % 100 == 0:
                log(f"농협생명: {len(ck.items)}/{len(products)}개 상품")
    except STOP_ERRORS as e:
        throttled = True
        log(f"농협생명: 요청 제한/장애 감지 — 다음 실행에서 이어감 ({e})")
    ck.save()
    rows = []
    for name, it in ck.items.items():
        for a, z, files in it["versions"]:
            docs = {}
            for fid, seq in files:
                if _NHL_KIND.get(seq) and _NHL_KIND[seq] not in docs:
                    docs[_NHL_KIND[seq]] = {"url": f"{NHLIFE}/pdfViewer.nhl?apdFlid={fid}&fileSeqn={seq}"}
            end = ymd(z)
            rows.append({"insurer_id": "insurer-016", "product_code": None, "product_name": name,
                         "line": it["cat"], "category": it["cat"], "sale_start": ymd(a), "sale_end": end,
                         "on_sale": it["sale"] == "판매중" and end is None, "docs": docs})
    partial = throttled or len(ck.items) < len({n for _, n, _ in products})
    RUN_NOTES["insurer-016"] = {"partial": partial, "products_done": len(ck.items),
                                **({"note": f"상품 {len(ck.items)}/{len(products)}개 수집, 체크포인트로 이어 받는 중"} if partial else {})}
    log(f"농협생명: {len(rows)}개 버전{' (부분)' if partial else ''}")
    return rows


# --------------------------------------------------------------------------- 미래에셋생명
MIRAE = "https://life.miraeasset.com"


def _mirae_kind(fname: str) -> str | None:
    return "terms" if "_약관" in fname else "method" if "사업방법서" in fname else "summary" if "요약서" in fname else None


def miraeasset(client: PoliteClient, log) -> list[dict]:
    """상품목록 JSON(selectWorkDvsnDataPaging, 100행/쪽): 판매중·판매중지 행이 곧 판매기간 버전이다(약 60회).
    판매중 행은 cell4~6 이 문서·cell7 이 경로, 판매중지 행은 cell4 최종판매일·cell5~7 문서·cell8 경로."""
    hdr = {"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", "Accept": "application/json",
           "Referer": MIRAE + "/micro/disclosure/product/PC-HO-080301-000000.do"}
    rows = []
    for text1 in ("판매중인상품", "판매중지상품"):
        page, total = 0, 1
        while page < total:
            _, _, b = client.request(MIRAE + "/micro/disclosure/selectWorkDvsnDataPaging.do", headers=hdr,
                                     data=_form({"workDvsn": "D", "text1": text1, "text2": "", "text3": "", "pageNum": page}))
            try:
                d = json.loads(b.decode("utf-8"))
            except ValueError as e:
                raise Throttled(f"미래에셋생명 JSON 아님({text1} {page}쪽)") from e
            total = int(d.get("totalPage") or 0)
            for it in d.get("list") or []:
                c = json.loads(it.get("jsonData") or "{}")
                on = text1 == "판매중인상품"
                path = c.get("cell7" if on else "cell8") or ""
                files = [f.strip() for k in (("cell4", "cell5", "cell6") if on else ("cell5", "cell6", "cell7"))
                         for f in (c.get(k) or "").split("\n") if f.strip().lower().endswith(".pdf")]
                docs, terms = {}, [f for f in files if _mirae_kind(f) == "terms"]
                for f in files:
                    k = _mirae_kind(f)
                    if k and k != "terms" and k not in docs:
                        docs[k] = {"url": MIRAE + "/micro/cmmnFileDown.do",
                                   "form": {"pathType": "gongci_u1", "fileName": f, "orgFileName": f,
                                            "filePath": "/uploadwas/life/" + path}}
                end = ymd(c.get("cell3"))
                for t in terms or [None]:       # 한 판매기간에 약관이 여러 종(예: '미래를 부탁해/응원해')이면 종별로 남긴다
                    dd = dict(docs)
                    if t:
                        dd["terms"] = {"url": MIRAE + "/micro/cmmnFileDown.do",
                                       "form": {"pathType": "gongci_u1", "fileName": t, "orgFileName": t,
                                                "filePath": "/uploadwas/life/" + path}}
                    rows.append({
                        "insurer_id": "insurer-022", "product_code": None,
                        "product_name": (c.get("cell1") or "").strip(),
                        "line": (c.get("cell0") or "").split("▷")[0] or None, "category": c.get("cell0"),
                        "variant": t.split("_약관")[0] if t and len(terms) > 1 else None,
                        "sale_start": ymd(c.get("cell2")), "sale_end": end,
                        "on_sale": on and end is None, "docs": dd,
                    })
            log(f"미래에셋생명 {text1}: {page + 1}/{total}쪽")
            page += 1
    log(f"미래에셋생명: {len(rows)}개 버전")
    return rows


# --------------------------------------------------------------------------- 동양생명
MYANGEL = "https://pbano.myangel.co.kr"
_DY_DOC = re.compile(r"MasFiledownload\('_N',\s*'([^']+)'\)[^>]*>\s*<img[^>]*alt=\"([^\"]+)\"")
_DY_DET = re.compile(r"selectDetailGoods\(this,\s*'([^']*)',\s*'[^']*',\s*'([^']*)'(?:,\s*'([^']*)')?")
_DY_PAGING = {"_biz_op_code": "_Q", "_biz_dw_00": "", "seq_id": "", "pagenum": "1", "totalrc": "null",
              "sale_kind": "ALL", "goods_kind": "ALL", "nameStr": "", "_paging_action": "PP", "_paging_dw_name": "dw_99",
              "_paging_row_idx": "0", "_paging_dw_99_row_idx": "-1", "_paging_dw_99_page_idx": "-1",
              "_paging_dw_99_total_row_count": "-1", "_paging_dw_list": "dw_99", "saleCode": "ALL", "goodsCode": "ALL",
              "searchWord": "", "_paging_dw_99_ds_fetch_count": "10"}


def _dy_kind(label: str) -> str | None:
    return "terms" if "약관" in label else "method" if "방법서" in label else "summary" if "요약서" in label else None


def _dy_doc(token: str) -> dict:
    return {"url": MYANGEL + "/process/CO_ComDownload", "form": {"_biz_op_code": "FDL", "FILE_GRP_ID": token}}


def myangel(client: PoliteClient, log) -> list[dict]:
    """서버 렌더링 목록(10행/쪽): 판매상품 + 판매중지(동양·태평양 탭). 행마다 판매기간 1개이고,
    상품명 링크가 있는 행은 상세 JSON(판매기간별 이력)을 더 받는다(체크포인트)."""
    lists = [("판매", "/paging/WE_AC_WEPAAP020100L", {}, "/process/WE_AC_WEPAAP020100D"),
             ("판매중지·동양", "/paging/WE_AC_WEPAAP020201L", {"tableKind": "1"}, "/process/WE_AC_WEPAAP020201D"),
             ("판매중지·태평양", "/paging/WE_AC_WEPAAP020201L", {"tableKind": "2"}, "/process/WE_AC_WEPAAP020201D")]
    found: dict[tuple, dict] = {}
    details: dict[str, tuple] = {}
    for label, path, extra, det in lists:
        page, last = 1, 1
        while page <= last:
            _, _, b = client.request(MYANGEL + path, headers={**FORM_HDR, "Referer": MYANGEL + path},
                                     data=_form({**_DY_PAGING, **extra, "_paging_page_idx": page}))
            h = b.decode("utf-8", "ignore")
            if "error_type" in h:
                raise Throttled(f"동양생명 {label} {page}쪽: 오류 화면")
            last = max([int(n) for n in re.findall(r"PP_Query\('[^']+', 'dw_99', '(\d+)'\)", h)] + [page])
            if last == page and "tleft" not in h:
                raise Throttled(f"동양생명 {label} {page}쪽: 목록 없음")
            for tr in re.findall(r"<tr>(.*?)</tr>", h, re.S):
                cells = re.findall(r"<td([^>]*)>(.*?)</td>", re.sub(r"<!--.*?-->", "", tr, flags=re.S), re.S)
                ni = next((i for i, (a, _) in enumerate(cells) if "tleft" in a), None)
                if ni is None or ni < 2 or len(cells) < ni + 3:
                    continue
                # 판매·동양 탭: 번호·채널·구분·상품명·시작·종료 / 태평양 탭: 번호·구분·상품명·시작·종료
                tds = [c for _, c in cells]
                tds = tds[ni - 3:] if ni >= 3 else [tds[0], ""] + tds[1:]
                name = _strip(tds[3])
                docs = {}
                for tok, alt in _DY_DOC.findall(tr):
                    k = _dy_kind(alt)
                    if k and k not in docs:
                        docs[k] = _dy_doc(tok)
                st, en = _strip(tds[4]), _strip(tds[5])
                found[(name, st, en)] = {"line": _strip(tds[1]), "category": _strip(tds[2]), "docs": docs,
                                         "on_sale": label == "판매", "group": label}
                m = _DY_DET.search(tr)
                if m:
                    details[f"{det}|{m.group(1)}|{m.group(2)}|{m.group(3) or ''}"] = (label, _strip(tds[1]), _strip(tds[2]))
            page += 1
        log(f"동양생명 {label}: {last}쪽")
    log(f"동양생명: 목록 행 {len(found)}개, 상세 이력 대상 {len(details)}개")
    ck = Checkpoint("myangel")
    throttled = False
    try:
        for key in details:
            if key in ck.items:
                continue
            det, rest = key.split("|", 1)
            name, sk, gk = rest.rsplit("|", 2)        # 상품명에 '|' 가 들어 있는 경우가 있다
            form = {"_biz_op_code": "IQY_D", "GOODS_NM": name, "SALE_KIND": sk}
            if det.endswith("201D"):
                form["GOODS_KIND"] = gk
            _, _, b = client.request(MYANGEL + det, headers=FORM_HDR, data=_form(form))
            try:
                ck.put(key, (json.loads(b.decode("utf-8")).get("dw") or {}).get("dw_00") or [])
            except ValueError as e:
                raise Throttled(f"동양생명 상세 JSON 아님: {name}") from e
    except STOP_ERRORS as e:
        throttled = True
        log(f"동양생명: 요청 제한/장애 감지 — 다음 실행에서 이어감 ({e})")
    ck.save()
    for key, lst in ck.items.items():
        label, line, cat = details.get(key, ("판매중지", None, None))
        for v in lst:
            st = ymd(v.get("SALE_START_DT"))
            en = ymd(v.get("SALE_FINISH_DT"))
            fmt = lambda x: x.replace("-", ".") if x else ""     # noqa: E731 — 목록 행과 같은 키
            k = ((v.get("GOODS_NM") or "").strip(), fmt(st), fmt(en))
            if k in found:
                continue
            docs = {}
            for i, kind in (("1", "summary"), ("2", "method"), ("3", "terms")):
                if v.get("FILE_GRP_ID" + i):
                    docs[kind] = _dy_doc(v["FILE_GRP_ID" + i])
            found[k] = {"line": v.get("SALE_KIND_NM") or line, "category": v.get("GOODS_KIND_NM") or cat,
                        "docs": docs, "on_sale": False, "group": label}
    rows = []
    for (name, st, en), it in found.items():
        end = ymd(en)
        rows.append({"insurer_id": "insurer-021", "product_code": None, "product_name": name,
                     "line": it["line"], "category": it["category"],
                     "variant": "태평양생명" if it["group"].endswith("태평양") else None,
                     "sale_start": ymd(st), "sale_end": end, "on_sale": it["on_sale"] and end is None,
                     "docs": it["docs"]})
    partial = throttled or not set(details) <= set(ck.items)
    RUN_NOTES["insurer-021"] = {"partial": partial, **({"note": "상세 이력 일부만 수집, 체크포인트로 이어 받는 중"} if partial else {})}
    log(f"동양생명: {len(rows)}개 버전{' (부분)' if partial else ''}")
    return rows


# --------------------------------------------------------------------------- 하나손해보험
HANA = "https://www.hanainsure.co.kr"
_HANA_API = HANA + "/w/disclosure/product/"


def hanainsure(client: PoliteClient, log) -> list[dict]:
    """공시 JSON: 상품명 검색(searchProduct, 999행/쪽)이 판매기간 행과 문서 id 를 함께 준다.
    검색어 '보험'으로 받고, 분류 화면(getSaleStepOne·Two)의 상품명 중 빠진 것은 이름으로 다시 검색한다."""
    hdr = {"Referer": _HANA_API + "saleProduct"}

    def search(word: str, sale: str) -> list[dict]:
        out, page = [], 1
        while True:
            d = client.post_json(_HANA_API + "searchProduct.json", {"sKeyword": word, "sSaleYn": sale, "sInsType": "",
                                                                    "page": page, "pageSize": 999}, headers=hdr)
            if not (d.get("header") or {}).get("success"):
                raise Throttled(f"하나손보 검색 실패: {word}")
            out += d.get("body") or []
            if page * 999 >= int((d.get("page") or {}).get("totalRows") or 0):
                return out
            page += 1

    found: dict[tuple, dict] = {}

    def add(items: list[dict]) -> None:
        for x in items:
            found[(x.get("sSaleYn"), x.get("sPrdNm"), x.get("sSaleStrDt"), x.get("sPolicyFileID"))] = x

    names: set[tuple] = set()
    for sale in ("Y", "N"):
        add(search("보험", sale))
        cats = client.post_json(_HANA_API + "getSaleStepOne.json", {"sSaleYn": sale}, headers=hdr).get("body") or []
        for c in cats:
            for p in client.post_json(_HANA_API + "getSaleStepTwo.json",
                                      {"sSaleYn": sale, "sInsType": c["sInsType"], "sInsDtlType": c["sInsDtlType"]},
                                      headers=hdr).get("body") or []:
                names.add((sale, (p.get("sPrdNm") or "").strip()))
    have = {(k[0], (k[1] or "").strip()) for k in found}
    missing = sorted(n for n in names - have if n[1])
    log(f"하나손보: 검색 {len(found)}행, 분류 화면 상품 {len(names)}개 중 검색에 없던 {len(missing)}개 재검색")
    for sale, name in missing:
        add([x for x in search(name, sale) if (x.get("sPrdNm") or "").strip() == name])
    rows = []
    for x in found.values():
        end = None if (x.get("sSaleEndDt") or "").startswith("9999") else ymd(x.get("sSaleEndDt"))   # '99999999' = 판매중
        docs = {}
        for f, kind in (("sPolicyFileID", "terms"), ("sBizFileID", "method"), ("sSummaryFileID", "summary")):
            if (x.get(f) or "").strip():
                docs[kind] = {"url": f"{HANA}/download/{x[f].strip()}"}
        rows.append({"insurer_id": "insurer-012", "product_code": None, "product_name": (x.get("sPrdNm") or "").strip(),
                     "line": x.get("sInsTypeName"), "category": x.get("sInsDtlTypeName"),
                     "variant": None, "sale_start": ymd(x.get("sSaleStrDt")), "sale_end": end,
                     "on_sale": x.get("sSaleYn") == "Y" and end is None, "docs": docs})
    log(f"하나손보: {len(rows)}개 버전")
    return rows


# --------------------------------------------------------------------------- DB생명
IDBLIFE = "https://www.idblife.com"
_IDB_P = IDBLIFE + "/notice/product/"
_IDB_GUBN = {"1": "개인", "2": "단체", "4": "방카", "5": "제도성특약"}
_IDB_SALE = re.compile(r'<tr>\s*<th scope="row">([^<]*)</th>\s*<th scope="row">([^<]*)</th>\s*'
                       r'<th scope="row"[^>]*>\s*([^<]*?)\s*</th>\s*<td>([^<]*)</td>(.*?)</tr>', re.S)


def _idb_period(p: str) -> tuple[str | None, str | None]:
    a, _, z = p.partition("~")
    return ymd(a.strip()), ymd(z.strip())


def _idb_docs(no: str, sold: bool, has_method: bool = True, has_terms: bool = True) -> dict:
    docs = {}
    if has_method:
        docs["method"] = {"url": f"{_IDB_P}file/{no}/1"}
    if has_terms:      # 약관은 주계약·특약 파일 목록 화면 → 받을 때 주계약 약관(fileGb=3)을 고른다
        docs["terms"] = {"url": f"{_IDB_P}prov/{'soldOut' if sold else 'sale'}/{no}", "idb_prov": no}
    return docs


def idblife(client: PoliteClient, log) -> list[dict]:
    """판매상품: 서버 렌더링 목록(행=판매기간 버전). 판매중지: 상위그룹 목록(약 63쪽) → 그룹별 이력 XML(약 630회,
    세션 쿠키+CSRF 토큰, 체크포인트). 약관은 파일 목록 화면이라 받을 때 주계약 약관을 고른다(resolve_doc)."""
    rows = []
    for g, gname in _IDB_GUBN.items():
        page, last = 1, 1
        while page <= last:
            _, _, b = client.request(f"{_IDB_P}sale?gubn1={g}&page={page}")
            h = b.decode("utf-8", "ignore")
            last = int((re.search(r'data-total-page="(\d+)"', h) or [0, page])[1])
            for typ, sub, name, period, cells in _IDB_SALE.findall(h):
                no = re.search(r'href="(?:file|prov/sale)/(\d+)', cells)
                if not no:
                    continue
                st, _ = _idb_period(period)
                d = _idb_docs(no.group(1), False, "file/" + no.group(1) + "/1" in cells, "prov/sale/" in cells)
                if f"file/{no.group(1)}/2" in cells:
                    d["summary"] = {"url": f"{_IDB_P}file/{no.group(1)}/2"}
                rows.append({"insurer_id": "insurer-019", "product_code": None, "product_name": html.unescape(name),
                             "line": f"{gname}·{typ.strip()}", "category": sub.strip() or typ.strip(),
                             "variant": gname if g != "1" else None,     # 같은 상품이 개인·방카 채널에 따로 공시된다
                             # 판매상품 화면의 종료일은 현재 공시 주기(월말)라 쓰지 않고 판매 중으로 둔다
                             "sale_start": st, "sale_end": None, "on_sale": True, "docs": d})
            page += 1
    log(f"DB생명 판매상품: {len(rows)}행")

    groups: dict[str, tuple] = {}
    token = ""
    for g in _IDB_GUBN:
        page, last = 1, 1
        while page <= last:
            _, _, b = client.request(f"{_IDB_P}sold_out?gubn1={g}&mpage={page}")
            h = b.decode("utf-8", "ignore")
            token = (re.search(r'name="_csrf" content="([^"]+)"', h) or [None, token])[1]
            last = int((re.search(r'data-total-page="(\d+)"', h) or [0, page])[1])
            for typ, sub, mcode in re.findall(r'<th scope="row">([^<]*)</th>\s*<th scope="row">([^<]*)</th>\s*'
                                              r'<th scope="row"[^>]*>\s*<a [^>]*data-value="([^"]+)"', h):
                groups[f"{g}:{mcode}"] = (typ.strip(), sub.strip())
            page += 1
    log(f"DB생명 판매중지: 상위그룹 {len(groups)}개")
    ck = Checkpoint("idblife")
    throttled = False
    try:
        for key in groups:
            if key in ck.items:
                continue
            g, mcode = key.split(":", 1)
            _, _, b = client.request(_IDB_P + "sold_out/ajaxRequest", data=_form({"mcode": mcode, "gubn1": g}),
                                     headers={**FORM_HDR, "X-CSRF-TOKEN": token, "Referer": f"{_IDB_P}sold_out?gubn1={g}"})
            x = b.decode("utf-8", "ignore")
            if "<HashMap" not in x:
                raise Throttled(f"DB생명 이력 응답 이상: {mcode}")
            items = []
            for pl in re.findall(r"<poplist>(.*?)</poplist>", x, re.S):
                f = {k: html.unescape(v) for k, v in re.findall(r"<([A-Z0-9_]+)>([^<]*)</\1>", pl)}
                items.append({k: f.get(k, "") for k in ("PRODUCT_NAME", "SALE_START_DATE", "SALE_END_DATE",
                                                       "PUBLISH_NO", "FILE1_NAME", "FILE3_NAME", "PRODUCT_CODE")})
            ck.put(key, items)
    except STOP_ERRORS as e:
        throttled = True
        log(f"DB생명: 요청 제한/장애 감지 — 다음 실행에서 이어감 ({e})")
    ck.save()
    for key, items in ck.items.items():
        g = key.split(":", 1)[0]
        typ, sub = groups.get(key, ("", ""))
        for it in items:
            no = it["PUBLISH_NO"]
            rows.append({"insurer_id": "insurer-019", "product_code": None, "product_name": it["PRODUCT_NAME"].strip(),
                         "line": f"{_IDB_GUBN.get(g, g)}·{typ}", "category": sub or typ,
                         "variant": _IDB_GUBN.get(g, g) if g != "1" else None,
                         "sale_start": ymd(it["SALE_START_DATE"]), "sale_end": ymd(it["SALE_END_DATE"]), "on_sale": False,
                         "docs": _idb_docs(no, True, bool(it["FILE1_NAME"]), bool(it["FILE3_NAME"]))})
    partial = throttled or not set(groups) <= set(ck.items)
    RUN_NOTES["insurer-019"] = {"partial": partial, **({"note": "판매중지 이력 일부만 수집, 체크포인트로 이어 받는 중"} if partial else {})}
    log(f"DB생명: {len(rows)}개 버전{' (부분)' if partial else ''}")
    return rows


def _idb_resolve(client: PoliteClient, doc: dict) -> dict:
    _, _, b = client.request(doc["url"])
    h = b.decode("utf-8", "ignore")
    links = re.findall(r'href="(/notice/product/prov/file\?publishNo=\d+&(?:amp;)?fileGb=([0-9 ]+)&(?:amp;)?fileSeq=\d+)"', h)
    main = [u for u, gb in links if gb.strip() == "3"] or [u for u, gb in links if gb.strip() != "19"]
    if not main:
        raise FileNotFoundError(f"약관 파일 없음: {doc['url']}")
    return {"url": IDBLIFE + html.unescape(main[0]).replace(" ", "")}


# --------------------------------------------------------------------------- 처브라이프
CHUBB = "https://www.chubblife.co.kr"
_CHUBB_CATE = {"S1": "보장성보험", "S2": "저축성보험", "S3": "다이렉트보험", "S4": "방카슈랑스", "S5": "특약상품"}
_CHUBB_ROW = re.compile(r'<p class="ellipsis">([^<]*)</p>.*?goPopup\(\'(\d+)\',\s*\'([A-Z])\'\)', re.S)


def chubblife(client: PoliteClient, log) -> list[dict]:
    """상품 목록(판매 S1~S5·판매중지, 10행/쪽) + 상품별 판매기간 JSON(viewSaleAjax, 약 160회)."""
    products: dict[tuple, dict] = {}
    for tab, cates in (("", list(_CHUBB_CATE)), ("E", [""])):
        for cate in cates:
            page = 1
            while True:
                _, _, b = client.request(CHUBB + "/front/official/sale/listSale.do", headers=FORM_HDR,
                                         data=_form({"pageNo": page, "tabGubun": tab, "searchCateCd": cate}))
                got = _CHUBB_ROW.findall(b.decode("utf-8", "ignore"))
                if not got:
                    break
                for name, seq, typ in got:
                    # 판매·판매중지 목록에 모두 있으면 판매 목록(먼저 읽음)의 분류·판매 상태를 유지한다
                    products.setdefault((seq, typ), {"name": html.unescape(name).strip(),
                                                     "line": _CHUBB_CATE.get(cate, "판매중지"), "sale": tab != "E"})
                page += 1
    log(f"처브라이프: 상품 {len(products)}개")
    rows = []
    for (seq, typ), p in products.items():
        _, _, b = client.request(CHUBB + "/front/official/sale/viewSaleAjax.do", headers=FORM_HDR,
                                 data=_form({"disSeqNum": seq, "disTypeCd": typ}))
        try:
            lst = json.loads(b.decode("utf-8")).get("salePopList") or []
        except ValueError as e:
            raise Throttled(f"처브라이프 판매기간 JSON 아님: {seq}") from e
        for v in lst:
            docs = {}
            for f, kind in (("pdtClaufileSeqNum", "terms"), ("buisMensfileSeqNum", "method"), ("pdtAtrtfileSeqNum", "summary")):
                if v.get(f):
                    docs[kind] = {"url": CHUBB + "/downloadFile.do", "form": {"fileSeqNum": v[f]}}
            end = ymd(v.get("salesEndDt"))
            rows.append({"insurer_id": "insurer-030", "product_code": f"{typ}{seq}",
                         "product_name": (v.get("pdtName") or p["name"]).strip(), "line": p["line"], "category": p["line"],
                         "sale_start": ymd(v.get("salesStartDt")), "sale_end": end,
                         "on_sale": p["sale"] and end is None, "docs": docs})
    log(f"처브라이프: {len(rows)}개 버전")
    return rows


# --------------------------------------------------------------------------- 카디프생명
CARDIF = "https://www.cardif.co.kr"
_CARDIF_TYPE = {"1": "저축성", "2": "보장성"}


def cardif(client: PoliteClient, log) -> list[dict]:
    """공시 JSON: 판매(101)·판매중지(201) × 저축성·보장성 상품 목록 4회 + 상품별 판매기간·문서 목록(약 120회).
    특약 전용 목록(103·203)은 주계약 약관에 포함돼 받지 않는다."""
    hdr = {"Referer": CARDIF + "/disclosure/papag101.do"}
    rows = []
    for page, sell in (("101", "1"), ("201", "0")):
        for ty, tname in _CARDIF_TYPE.items():
            d = client.post_json(f"{CARDIF}/pa/pag/rest/selectProductList{page}.do",
                                 {"saleYn": sell, "productTypeId": ty}, headers=hdr)
            plist = ((d.get("data") or {}).get("result") or {}).get("productList") or []
            log(f"카디프생명 {'판매' if sell == '1' else '판매중지'}·{tname}: 상품 {len(plist)}개")
            for p in plist:
                f = client.post_json(f"{CARDIF}/pa/pag/rest/selectProductFileList{page}.do",
                                     {"productTypeId": ty, "productCode": p["productcode"], "sellable": sell}, headers=hdr)
                if f.get("resultCode") != 1:     # 상품별 파일 목록 응답을 검사한다(목록 응답 d 가 아니라)
                    raise Throttled(f"카디프생명 응답 이상: {p['productcode']}")
                for v in (f.get("data") or {}).get("productFileList") or []:
                    docs = {}
                    for k, kind in (("file_term_id", "terms"), ("file_biz_id", "method"), ("file_summary_id", "summary")):
                        if v.get(k):
                            docs[kind] = {"url": f"{CARDIF}/common/rest/fileDownloadFront.do?fileId={v[k]}&atchFileDiv=DIS"}
                    end = ymd(v.get("enddate")) if not (v.get("enddate") or "").startswith("2099") else None
                    rows.append({"insurer_id": "insurer-032", "product_code": p["productcode"],
                                 "product_name": (v.get("productname") or p.get("productname") or "").strip(),
                                 "line": tname, "category": tname, "sale_start": ymd(v.get("begindate")),
                                 "sale_end": end, "on_sale": sell == "1" and end is None, "docs": docs})
    log(f"카디프생명: {len(rows)}개 버전")
    return rows


# --------------------------------------------------------------------------- 교보라이프플래닛생명
LIFEPLANET = "https://www.lifeplanet.co.kr"
_LP_TYPE = {"11": "정기보험", "12": "종신보험", "21": "연금보험", "31": "연금저축", "32": "어린이저축", "33": "저축보험",
            "42": "어린이보장", "43": "암보험", "44": "성인병보장", "45": "질병보험", "61": "상해보험", "71": "입원보험",
            "81": "수술보험"}


def lifeplanet_rows(html: str) -> list[dict]:
    """상품공시 화면에 들어 있는 목록(var result = {...})을 판매기간 행으로 바꾼다."""
    m = re.search(r"var\s+result\s*=\s*", html)
    if not m:
        raise Throttled("교보라이프플래닛 목록 데이터 없음")
    data = json.JSONDecoder().raw_decode(html, m.end())[0]
    rows, seen = [], set()
    for p in (data.get("outData") or {}).get("prdList") or []:
        docs = {}
        for key, kind, path in (("insTxtPat", "terms", "0"), ("prdSryPat", "summary", "1"), ("prdMdPat", "method", "2")):
            if p.get(key):
                docs[kind] = {"url": f"{LIFEPLANET}/common/file/FileDownload.dev",
                              "form": {"fileName": p[key], "downloadPathType": path}}
        line = _LP_TYPE.get(p.get("prdScCd") or "", "기타")
        r = {"insurer_id": "insurer-033", "product_code": p["prdCd"], "product_name": (p.get("prdNm") or "").strip(),
             "line": line, "category": line, "sale_start": ymd(p.get("saleStYmd")), "sale_end": ymd(p.get("saleEdYmd")),
             "on_sale": p.get("saleYn") == "Y", "docs": docs}
        key = (r["product_code"], r["sale_start"], p.get("insTxtPat"))
        if key not in seen:
            seen.add(key)
            rows.append(r)
    return rows


def lifeplanet(client: PoliteClient, log) -> list[dict]:
    """판매 중(HPDA11S0)·판매중지(HPDA21S0) 화면 각 1회. robots.txt 는 로그인·마이페이지·일부 상품 화면만 금지."""
    rows = []
    for page, name in (("HPDA11S0", "판매 중"), ("HPDA21S0", "판매중지")):
        _, _, body = client.request(f"{LIFEPLANET}/disclosure/good/{page}.dev")
        got = lifeplanet_rows(body.decode("utf-8", "ignore"))
        log(f"교보라이프플래닛 {name}: {len(got)}개 버전")
        rows += got
    return rows


# --------------------------------------------------------------------------- iM라이프생명
IMLIFE = "https://www.imlifeins.co.kr"


def imlife(client: PoliteClient, log) -> list[dict]:
    """전체상품공시(/BA/BA_A020.do, robots.txt 가 /BA/ 를 허용): 판매중(sellType=1)·판매중지(0) 각 1회에
    상품명(rowspan)·판매기간 행이 모두 있다. 원문 다운로드 경로(/www/downloadChk.do)는 robots.txt 금지 → 카탈로그만."""
    rows = []
    for sell in ("1", "0"):
        _, _, b = client.request(IMLIFE + "/BA/BA_A020.do", headers={**FORM_HDR, "Referer": IMLIFE + "/BA/BA_A020.do"},
                                 data=_form({"sellType": sell, "ddlSearch": "0", "txtName": ""}))
        h = b.decode("utf-8", "ignore")
        body = h[h.find("<tbody>"):]
        group = name = None
        n = 0
        for tr in re.findall(r"<tr>(.*?)</tr>", body, re.S):
            g = re.search(r'scope="rowgroup"[^>]*>([^<]*)<', tr)
            if g:
                group = g.group(1).strip()
            nm = re.search(r'<td class="al"[^>]*>(.*?)</td>', tr, re.S)
            if nm:
                name = _strip(nm.group(1))
            dates = re.findall(r"<td>\s*(\d{4}-\d{2}-\d{2})?\s*</td>\s*<td>\s*(\d{4}-\d{2}-\d{2})?\s*</td>", tr)
            if not name or not dates or not dates[0][0]:
                continue
            st, en = dates[0]
            end = ymd(en)
            rows.append({"insurer_id": "insurer-027", "product_code": None, "product_name": name,
                         "line": group, "category": group, "sale_start": ymd(st), "sale_end": end,
                         "on_sale": sell == "1" and end is None, "docs": {}})
            n += 1
        log(f"iM라이프 {'판매중' if sell == '1' else '판매중지'}: {n}행")
    return rows


# --------------------------------------------------------------------------- 메트라이프생명
METLIFE = "https://brand.metlife.co.kr"
_MET_KIND = {"01": "method", "02": "summary", "03": "terms"}
_MET_PERIOD = re.compile(r"(\d{4}\.\d{2}\.\d{2})\s*~\s*(\d{4}\.\d{2}\.\d{2})?")


def metlife(client: PoliteClient, log) -> list[dict]:
    """판매상품목록·판매중지(주보험) 화면 각 1회: 상품마다 '이전 판매기간' 행이 숨김 행으로 모두 들어 있다.
    문서는 mcvrgProdDownloadFile.do?insProdSeq&seq&fnum (01 사업방법서·02 상품요약서·03 약관). 특약 탭은 받지 않는다."""
    rows = []
    for path, on in (("/pn/mcvrgProd/retrieveMcvrgProdMain.do", True), ("/pn/saleStop/retrieveSaleStopProdMain.do", False)):
        _, _, b = client.request(METLIFE + path, timeout=120)
        h = b.decode("utf-8", "ignore")
        if "mcvrgProdDownloadFile" not in h:
            raise Throttled(f"메트라이프 목록 없음: {path}")
        gubun = name = None
        n = 0
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
            th = re.search(r"<th[^>]*>(.*?)</th>", tr, re.S)
            if th and _strip(th.group(1)):
                gubun = _strip(th.group(1))
            per = _MET_PERIOD.search(tr)
            for cell in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S):
                t = _strip(cell)
                if t and t != "-" and "<a" not in cell and "<button" not in cell and not _MET_PERIOD.search(t):
                    name = t
                    break
            if not per or not name:
                continue
            docs = {}
            for q, fnum in re.findall(r'href="(/pn/mcvrgProd/mcvrgProdDownloadFile\.do\?[^"]*?fnum=(\d+))"', tr):
                k = _MET_KIND.get(fnum)
                if k and k not in docs:
                    docs[k] = {"url": METLIFE + html.unescape(q)}
            end = ymd(per.group(2))
            seq = re.search(r"insProdSeq=(\d+)", tr)
            rows.append({"insurer_id": "insurer-017", "product_code": seq.group(1) if seq else None, "product_name": name,
                         "line": gubun, "category": gubun, "sale_start": ymd(per.group(1)), "sale_end": end,
                         "on_sale": on and end is None, "docs": docs})
            n += 1
        log(f"메트라이프 {'판매' if on else '판매중지'}: {n}행")
    return rows


# --------------------------------------------------------------------------- 하나생명
HANALIFE = "https://www.hanalife.co.kr"
_HL_PERIOD = re.compile(r"(\d{4}\.\d{2}\.\d{2})\s*-\s*(\d{4}\.\d{2}\.\d{2})?")


def hanalife(client: PoliteClient, log) -> list[dict]:
    """전체상품 목록(/anm/product/allProduct.do) 판매(status=on)·판매중지(off) 각 1회: 페이지 나눔 없이
    상품명(rowspan)과 판매기간 행이 모두 들어 있다. 판매 탭만 '상품요약서' 열이 있어 열 이름으로 문서 종류를 정한다.
    robots.txt 는 없다(404, 2026-12-21 확인)."""
    kinds = {"상품요약서": "summary", "사업방법서": "method", "보험약관": "terms"}
    rows = []
    for status, on in (("on", True), ("off", False)):
        _, _, b = client.request(f"{HANALIFE}/anm/product/allProduct.do?status={status}", timeout=120)
        h = b.decode("utf-8", "ignore")
        if "시스템 점검" in h[:2000] or "<tbody>" not in h:
            raise Throttled(f"하나생명 목록 없음(점검 중일 수 있음): status={status}")
        head = h[h.find("<thead>"):h.find("</thead>")]
        doc_cols = [kinds.get(_strip(c)) for c in re.findall(r"<th[^>]*>(.*?)</th>", head, re.S)][4:]
        body = h[h.find("<tbody>"):h.find("</tbody>")]
        target = group = name = None
        n = 0
        for tr in re.findall(r"<tr>(.*?)</tr>", body, re.S):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            per = next((i for i, c in enumerate(cells) if _HL_PERIOD.search(_strip(c))), None)
            if per is None:
                continue
            if per == 3:                       # 상품 첫 행: 대상·분류·상품명이 함께 온다
                target, group, name = (_strip(c) for c in cells[:3])
            m = _HL_PERIOD.search(_strip(cells[per]))
            base, terms = {}, []
            for kind, cell in zip(doc_cols, cells[per + 1:]):
                links = [html.unescape(a) for a in re.findall(r'href="(/[^"]+)"', cell)]
                if kind == "terms":
                    terms = links          # 한 판매기간에 약관 파일이 둘 이상(seq=2…)이면 종별로 따로 남긴다
                elif kind and links:
                    base[kind] = {"url": HANALIFE + links[0]}
            end = ymd(m.group(2))
            for i, q in enumerate(terms or [None]):
                docs = dict(base) if i == 0 else {}
                if q:
                    docs["terms"] = {"url": HANALIFE + q}
                seq = re.search(r"seq=(\d+)", q or "")
                rows.append({"insurer_id": "insurer-031", "product_code": None, "product_name": name,
                             "line": target, "category": group,
                             "variant": f"약관{seq.group(1)}" if seq and seq.group(1) != "1" else None,
                             "sale_start": ymd(m.group(1)), "sale_end": end,
                             "on_sale": on and end is None, "docs": docs})
                n += 1
        log(f"하나생명 {'판매' if on else '판매중지'}: {n}행")
    return rows


# --------------------------------------------------------------------------- ABL생명
ABL = "https://www.abllife.co.kr"
_ABL_PERIOD = re.compile(r"(\d{4}\.\d{2}\.\d{2})\s*~\s*(\d{4}\.\d{2}\.\d{2}|현재)?")
_ABL_KIND = {"사업방법서": "method", "상품요약서": "summary", "약관": "terms"}


def abllife(client: PoliteClient, log) -> list[dict]:
    """전체상품 공시: 판매(whlPrdt1/1x)·판매중지(whlPrdt2/2x) 분류 화면에서 상품 목록을 읽고,
    상품 상세(whlPrdt?page=<id>)마다 판매기간 행과 사업방법서·상품요약서·약관 PDF 링크를 읽는다(상품 수만큼 요청).
    robots.txt 주소가 HTML 첫 화면을 돌려줘 규칙이 없다(2026-12-21 확인)."""
    rows = []
    seen: set[str] = set()
    for tab, on in (("1", True), ("2", False)):
        first = f"{ABL}/st/pban/prdtPban/whlPrdt/whlPrdt{tab}/whlPrdt{tab}1?page=index"
        _, _, b = client.request(first, timeout=120)
        h = b.decode("utf-8", "ignore")
        cats = dict.fromkeys(re.findall(rf'href="(/st/pban/prdtPban/whlPrdt/whlPrdt{tab}/whlPrdt{tab}\d\?page=index)"', h))
        if not cats:
            raise Throttled(f"ABL생명 분류 목록 없음: {first}")
        for path in cats:
            if path not in first:
                _, _, b = client.request(ABL + path, timeout=120)
                h = b.decode("utf-8", "ignore")
            t = re.search(r'<h2 class="title">(.*?)</h2>', h, re.S)
            cat = _strip(t.group(1)) if t else None
            prods = re.findall(r'href="/st/pban/prdtPban/whlPrdt\?page=([\w]+)">\s*<span class="subject">(.*?)</span>', h, re.S)
            n = 0
            for pid, pname in prods:
                if pid in seen:
                    continue
                seen.add(pid)
                _, _, d = client.request(f"{ABL}/st/pban/prdtPban/whlPrdt?page={pid}", timeout=120)
                dh = d.decode("utf-8", "ignore")
                tb = dh[dh.find("판매기간, 사업방법서"):]
                tb = tb[tb.find("<tbody>"):tb.find("</tbody>")]
                for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
                    per = _ABL_PERIOD.search(_strip(tr))
                    if not per:
                        continue
                    docs = {}
                    for href, label in re.findall(r'href="(/cms/[^"]+)"[^>]*>.*?<span>([^<]+)</span>', tr, re.S):
                        k = _ABL_KIND.get(label.strip())
                        if k and k not in docs:
                            docs[k] = {"url": ABL + html.unescape(href)}
                    end = ymd(per.group(2)) if per.group(2) and per.group(2) != "현재" else None
                    rows.append({"insurer_id": "insurer-026", "product_code": pid, "product_name": _strip(pname),
                                 "line": "판매" if on else "판매중지", "category": cat,
                                 "sale_start": ymd(per.group(1)), "sale_end": end,
                                 "on_sale": on and end is None, "docs": docs})
                    n += 1
            log(f"ABL생명 {'판매' if on else '판매중지'}·{cat}: 상품 {len(prods)}개, {n}행")
    return rows


# 문서 GET 경로를 줄여 저장할 때 붙일 호스트(카탈로그의 "base")
BASES = {
    "insurer-001": "https://www.samsungfire.com",
    "insurer-002": HI,
    "insurer-004": KB,
    "insurer-005": "https://www.meritzfire.com",
    "insurer-007": LOTTE,
    "insurer-008": HKFIRE,
    "insurer-014": HWLIFE,
    "insurer-015": KYOBO,
    "insurer-023": LINA,
    "insurer-011": AIG,
    "insurer-016": NHLIFE,
    "insurer-022": MIRAE,
    "insurer-021": MYANGEL,
    "insurer-012": HANA,
    "insurer-019": IDBLIFE,
    "insurer-030": CHUBB,
    "insurer-032": CARDIF,
    "insurer-027": IMLIFE,
    "insurer-017": METLIFE,
    "insurer-031": HANALIFE,
    "insurer-026": ABL,
    "insurer-033": LIFEPLANET,
}

# 자동 요청을 보내지 않는 보험사. 같은 IP를 쓰는 사람의 접속까지 막힐 수 있어 다시 켜지 않는다
PAUSED = {"insurer-005": "자동 접속을 막는 회사(2026-12-22 사용자 IP 접속 차단) — 파일은 회사에 요청하거나 직접 받아 import_manual_docs.py 로 넣는다"}

# 사이트 회사 목록(provider_catalog, 32곳)에 아직 없는 보험사. 원문만 먼저 모은다
EXTRA_NAMES = {"insurer-033": "교보라이프플래닛생명"}

ADAPTERS = {
    "insurer-001": samsungfire,
    "insurer-002": hicoins,
    "insurer-004": kbinsure,
    "insurer-005": meritzfire,
    "insurer-007": lotteins,
    "insurer-008": heungkukfire,
    "insurer-014": hanwhalife,
    "insurer-015": kyobo,
    "insurer-023": lina,
    "insurer-011": aig,
    "insurer-016": nhlife,
    "insurer-022": miraeasset,
    "insurer-021": myangel,
    "insurer-012": hanainsure,
    "insurer-019": idblife,
    "insurer-030": chubblife,
    "insurer-032": cardif,
    "insurer-027": imlife,
    "insurer-017": metlife,
    "insurer-031": hanalife,
    "insurer-026": abllife,
    "insurer-033": lifeplanet,
}


def resolve_doc(client: PoliteClient, doc: dict) -> dict:
    """받기 직전에 실제 주소를 물어야 하는 문서(현대해상 첨부 id)를 GET/POST 형식으로 바꾼다."""
    if doc.get("hi_apnfl"):
        return _hi_resolve(client, doc["hi_apnfl"])
    if doc.get("idb_prov"):
        return _idb_resolve(client, doc)
    return doc


def download_spec(doc: dict) -> tuple[str, bytes | None, dict]:
    """docs 항목 → (url, POST body, headers)."""
    # 한글 등 비ASCII와, 파일 이름에 들어가는 대괄호·샵을 인코딩(교보생명 '…[D](무배당)…pdf' 가 400 이었다)
    url = urllib.parse.quote(doc["url"], safe=":/?&=%()~+,;@!$'*")
    if doc.get("form"):
        body = urllib.parse.urlencode(doc["form"]).encode("utf-8")
        return url, body, {"Content-Type": "application/x-www-form-urlencoded"}
    return url, None, {}
