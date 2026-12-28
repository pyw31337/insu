#!/usr/bin/env python3
"""렛츠인슈 — 금감원 상품 비교공시 두 원천의 실제 비교 수치 수집기 (한국 IP 전용).

금감원 「상품 비교공시」(fss.or.kr is008)가 안내하는 곳은 두 원천이다.
  1) 보험다모아(e-insmarket.or.kr): 표준조건 기준 상품별 보험료 수준·보장내용
  2) 생·손보협회 공시실(pub.insure.or.kr · kpub.knia.or.kr):
     공시이율·최저보증이율·유지기간별 해지환급금(적립금)·사업비 수준

로그인·캡차·결제가 필요한 영역은 건드리지 않고, 누구나 여는 공개 비교 화면만 읽는다.

사용:
    python3 scripts/insu/collect_compare_public.py --out data/insu/compare_public
    python3 scripts/insu/collect_compare_public.py --parse-only data/insu/kr_raw/compare --out ...
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

KST = timezone(timedelta(hours=9))
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
IM = "https://www.e-insmarket.or.kr"
KLIA = "https://pub.insure.or.kr"
KPUB = "https://kpub.knia.or.kr"

# 표준 가입조건(개인 특성) — 화면이 요구하는 생년월일·성별. 보험다모아 목록 화면의
# 기본 표준조건(남자 40세)과 같은 값으로 맞춘다.
# 표준조건 생년월일은 공개 코드에 두지 않는다. 비공개 환경변수/시크릿으로 주입한다.
def _birth_from_env():
    v = os.environ.get("INSU_STANDARD_BIRTHDAY", "")
    if re.fullmatch(r"\d{8}", v or ""):
        return {"year": v[:4], "month": v[4:6], "day": v[6:8], "birthday": v, "age": "40"}
    return {"year": "", "month": "", "day": "", "birthday": "", "age": "40"}


BIRTH = _birth_from_env()

INSMARKET_CATEGORIES = [
    # key, path, label, group, note
    ("guarantee_C001", "/guaranteeIns/guaranteeInsList.knia?menuId=C001", "질병보험", "보장성", "장기(10년 이상)"),
    ("guarantee_C002", "/guaranteeIns/guaranteeInsList.knia?menuId=C002", "암보험", "보장성", "장기(10년 이상)"),
    ("guarantee_C003", "/guaranteeIns/guaranteeInsList.knia?menuId=C003", "상해보험", "보장성", "장기(10년 이상)"),
    ("guarantee_C004", "/guaranteeIns/guaranteeInsList.knia?menuId=C004", "운전자보험", "보장성", "장기(10년 이상)"),
    ("guarantee_C005", "/guaranteeIns/guaranteeInsList.knia?menuId=C005", "어린이보험", "보장성", "장기(10년 이상)"),
    ("guarantee_C007", "/guaranteeIns/guaranteeInsList.knia?menuId=C007", "정기보험", "보장성", "장기(10년 이상)"),
    ("guarantee_C012", "/guaranteeIns/guaranteeInsList.knia?menuId=C012", "간병·치매보험", "보장성", "장기(10년 이상)"),
    ("guarantee_C013", "/guaranteeIns/guaranteeInsList.knia?menuId=C013", "치아보험", "보장성", "장기(10년 이상)"),
    ("guarantee_C015", "/guaranteeIns/guaranteeInsList.knia?menuId=C015", "반려동물보험(강아지)", "보장성", "장기(10년 이상)"),
    ("guard_short", "/guaranteeIns/guaranteeInsList.knia?menuId=C001&longtermFlag=N", "보장성 단기(10년 미만)", "보장성", "단기(10년 미만)"),
    ("mins_G004", "/mins/minsInsList.knia?prdtSmlClsCd=G004", "단독실손의료보험(5세대)", "단독실손", "갱신형·1년만기"),
    ("mins_G002", "/mins/minsInsList.knia?prdtSmlClsCd=G002", "단독실손의료보험(유병력자)", "단독실손", "갱신형·1년만기"),
    ("pension_B001", "/pensionIns/pensionInsList.knia?prdtSmlClsCd=B001", "연금저축보험", "연금", "월 10만원·10년납"),
    ("pension_B002", "/pensionIns/pensionInsList.knia?prdtSmlClsCd=B002", "연금보험", "연금", "월 10만원·10년납"),
    ("save_E001", "/saveInsu/saveInsu.knia?prdtSmlClsCd=E001", "저축성보험(일시납)", "저축성", "일시납"),
    ("save_E002", "/saveInsu/saveInsu.knia?prdtSmlClsCd=E002", "저축성보험(적립형)", "저축성", "적립형"),
    ("save_E003", "/saveInsu/saveInsu.knia?prdtSmlClsCd=E003", "저축성보험(거치형)", "저축성", "거치형"),
    ("save_E004", "/saveInsu/saveInsu.knia?prdtSmlClsCd=E004", "저축성보험(기타)", "저축성", "기타"),
    ("trip_H001", "/tripIns/tripInsList.knia?prdtSmlClsCd=H001", "여행자보험(해외)", "여행자", "보험기간 7일·일시납"),
    ("trip_H002", "/tripIns/tripInsList.knia?prdtSmlClsCd=H002", "여행자보험(국내)", "여행자", "보험기간 7일·일시납"),
    ("cancer_list", "/cancerIns/cancerInsList.knia", "암보험(표준가입조건)", "보장성", "월납"),
    ("aimt", "/aimt/Ains.knia", "개인용 자동차보험", "자동차", "중형·38세 이상·전담보"),
]

# 자동차보험은 7단계 선택 폼이라 표준 조합을 직접 정한다(아래 조건을 화면에 함께 표기한다).
AIMT_STANDARD = {
    "carType": "C", "ageType": "I", "period": "B", "minAge": "3",
    "famType": "A", "sex": "A", "requital": "G",
}
# 서버가 조합을 거부하는 경우가 있어 결과가 나오는 첫 조합을 채택한다(순서대로 시도).
AIMT_COMBOS = [
    dict(AIMT_STANDARD),
    {"carType": "A", "ageType": "D", "period": "A", "minAge": "1", "famType": "B", "sex": "A", "requital": "G"},
    {"carType": "B", "ageType": "D", "period": "B", "minAge": "1", "famType": "A", "sex": "A", "requital": "F"},
    {"carType": "C", "ageType": "D", "period": "A", "minAge": "2", "famType": "B", "sex": "B", "requital": "G"},
]
AIMT_STANDARD_NOTE = "중형(2천만원)·만38세 이상·경력 3년·35세 특약·가족 한정·남·전담보"

# 이 상품군들은 화면 기본값 그대로가 서버가 기대하는 조합이다(값을 덮어쓰면 500).
VERBATIM = {"pension_B001", "pension_B002", "save_E001", "save_E002", "save_E003", "save_E004"}

# 실손의료보험(단독) — 화면이 요구하는 조건을 명시값으로 고정한다
MINS_PARAMS = {
    "prdtSmlClsCd": "G004",
    "insrCmpyCd": ["N01", "N02", "N03", "N05", "N08", "N09", "N10", "N11", "N66", "N71",
                   "L01", "L03", "L04", "L05", "L71", "L74"],
    "joinScrtDivCd": ["A", "B", "E", "F", "G", "H", "I", "J"],
    "sex": ["M", "L"], "sexDiv": "ML",
    "year": BIRTH["year"], "month": BIRTH["month"], "day": BIRTH["day"], "age": BIRTH["age"],
    "ordering": "ASC", "rgtMgntCd": "",
}

ASSOC_PAGES = [
    ("klia_saving_summary", KLIA + "/compareSummary/saving/list.do", "생명보험협회 저축성 요약공시"),
    ("klia_pension_rate", KLIA + "/compareDis/pensionInsrn/rate/list.do?search_type=1", "생명보험협회 연금저축 수익률·공시이율"),
    ("klia_prod_assurance", KLIA + "/compareDis/prodCompare/assurance/listNew.do", "생명보험협회 보장성 상품비교공시"),
    ("kpub_saving_summary", KPUB + "/savingDisc/savingDisc/savingDiscSummary.do", "손해보험협회 저축성 요약공시"),
]

from robots_block import is_blocked  # noqa: E402

ASSOC_PAGES = [p for p in ASSOC_PAGES if not is_blocked(p[1])]  # robots.txt 금지 호스트 제외


# ------------------------------------------------------------------ helpers
def log(msg: str) -> None:
    print(msg, flush=True)


def now_kst() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


def text_of(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def cells_of(row: str) -> list[str]:
    return [text_of(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]


def decode(resp: requests.Response) -> str:
    """공시 사이트는 EUC-KR/UTF-8 이 섞여 있다 — meta 선언을 우선한다."""
    head = resp.content[:4000].decode("latin-1", "ignore").lower()
    if 'charset="utf-8"' in head or "charset=utf-8" in head:
        resp.encoding = "utf-8"
    elif "euc-kr" in head or "ks_c_5601" in head:
        resp.encoding = "euc-kr"
    else:
        resp.encoding = resp.apparent_encoding or "utf-8"
    return resp.text


def session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": UA,
        "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    })
    return s


def get(s: requests.Session, url: str, referer: str | None = None) -> str:
    r = s.get(url, headers={"Referer": referer} if referer else {}, timeout=60)
    r.raise_for_status()
    return decode(r)


def post_form(s: requests.Session, url: str, single: dict, multi: dict,
              referer: str | None = None) -> str:
    data: list[tuple[str, str]] = [(k, v) for k, v in single.items()]
    for k, vals in multi.items():
        for v in vals:
            data.append((k, v))
    r = s.post(url, data=data, headers={"Referer": referer or url}, timeout=90)
    r.raise_for_status()
    return decode(r)


def parse_search_form(html: str, base: str) -> tuple[str, dict, dict, dict]:
    """화면의 searchForm 을 (action, single, multi, all_options) 로 뽑는다."""
    m = re.search(r"<form[^>]*id=\"searchForm\"[^>]*>", html, re.I)
    if not m:
        return base, {}, {}, {}
    end = html.find("</form>", m.start())
    form = html[m.start(): end if end > 0 else m.start() + 80000]
    act = re.search(r"action=\"([^\"]*)\"", form)
    url = urljoin(base, act.group(1)) if act and act.group(1) else base
    single: dict[str, str] = {}
    multi: dict[str, list[str]] = {}
    options: dict[str, list[str]] = {}
    for tag in re.findall(r"<input[^>]*>", form, re.I):
        nm = re.search(r"name=\"([^\"]+)\"", tag)
        if not nm:
            continue
        name = nm.group(1)
        typ = (re.search(r"type=\"([^\"]+)\"", tag) or [None, "text"])[1].lower()
        val = re.search(r"value=\"([^\"]*)\"", tag)
        val = val.group(1) if val else ""
        if typ in ("checkbox", "radio"):
            options.setdefault(name, []).append(val)
            if re.search(r"checked", tag, re.I) and val:
                multi.setdefault(name, []).append(val)
        else:
            single[name] = val
    for name, body in re.findall(r"<select[^>]*name=\"([^\"]+)\"[^>]*>(.*?)</select>", form, re.S | re.I):
        vals = re.findall(r"<option[^>]*value=\"([^\"]*)\"", body)
        options[name] = vals
        sel = (re.search(r"<option[^>]*value=\"([^\"]*)\"[^>]*selected", body, re.I)
               or re.search(r"<option[^>]*selected[^>]*value=\"([^\"]*)\"", body, re.I))
        single[name] = sel.group(1) if sel else (vals[0] if vals else "")
    return url, single, multi, options


def fill_standard(single: dict, multi: dict, options: dict, category: str) -> tuple[dict, dict]:
    """화면이 요구하는 개인 특성·체크박스를 표준조건으로 채운다."""
    single = dict(single)
    multi = {k: list(v) for k, v in multi.items()}
    for k in ("year", "month", "day", "birthday", "age", "insAge"):
        if k in single and not single[k]:
            single[k] = BIRTH.get(k, "")
    if category.startswith("trip") and "startDt" in single and not single["startDt"]:
        single["startDt"] = BIRTH["birthday"]
    # 성별 체크값이 있으면 sexDiv 는 그 값의 나열이다(화면 JS 와 같은 규칙).
    for k in ("sex", "sexType"):
        vals = [v for v in (multi.get(k) or []) if v]
        if vals and "sexDiv" in single:
            single["sexDiv"] = "".join(vals)
    if category == "aimt":
        for k, v in AIMT_STANDARD.items():
            single[k] = v
        return single, {}
    if category in VERBATIM:
        return single, multi
    # 체크박스 그룹은 '전체 선택'으로 채운다(회사·담보·성별 등).
    for name, val in list(single.items()):
        if name in ("sex", "sexDiv") or not single.get(name):
            continue
    for name, vals in options.items():
        if name in multi and any(v for v in multi[name]):
            continue
        picked = [v for v in vals if v and v not in ("", "on")]
        # '전체' 류의 더미 값(1) 은 제외하고 실제 코드만
        picked = [v for v in picked if re.match(r"^[A-Z]{0,2}\d{0,3}[A-Z]?$", v) or len(v) > 2]
        if picked:
            multi[name] = picked
    if "sex" not in multi and "sex" in options:
        multi["sex"] = [v for v in options["sex"] if v]
        single["sexDiv"] = "ML"
    return single, multi


# ------------------------------------------------------- 보험다모아 목록 파서
CELL_RE = re.compile(r"<td([^>]*)>(.*?)</td>", re.S)


def _t(html: str) -> str:
    return text_of(html).replace("&#39;", "'").replace("&amp;", "&")


def parse_im_rows(html: str, category: str) -> list[dict]:
    """보험다모아 결과 표를 상품 단위로 파싱한다.

    상품군마다 표 열이 다르다(보장성=담보·보장금액, 연금·저축성=공시이율·최저보증이율·
    해약환급금, 암=담보 줄이 여러 행). 열 이름을 읽어 세 갈래로 나누어 처리한다.
    """
    m = re.search(r'<table[^>]*summary="보험상품을 가격별로[^"]*"', html) or \
        re.search(r'<table[^>]*summary="[^"]*보험[^"]*"[^>]*class="table_type01"', html)
    seg = html[m.start():] if m else html
    end = seg.find("</table>")
    if end > 0:
        seg = seg[:end]
    if "data-prdt-cd" not in seg:
        seg = html  # 페이지 2 이후 응답이 표 조각만 오는 경우
    heads = [_t(h) for h in re.findall(r"<th[^>]*>(.*?)</th>", seg, re.S)]
    head_txt = " ".join(heads)
    mode = "coverage"
    if "공시이율" in head_txt and ("해약환급금" in head_txt or "환급률" in head_txt):
        mode = "rate"
    elif "보장명" not in head_txt:
        mode = "simple"

    out: dict[str, dict] = {}
    for code, body in re.findall(r'<tr[^>]*data-prdt-cd="([^"]+)"[^>]*>(.*?)</tr>', seg, re.S):
        cells = [(cls, _t(inner)) for cls, inner in CELL_RE.findall(body)]
        prod = next(((cls, inner) for cls, inner in CELL_RE.findall(body) if 'class="prod' in cls), None)
        if not prod:
            continue
        cls_prod, _ = prod
        img = re.search(r'<img[^>]*/img/company/[^"]*"[^>]*alt="([^"]*)"', body)
        tag = re.search(r'<span class="tag_bizdiv[^"]*">([^<]*)</span>', body)
        name_m = re.search(r'<p[^>]*>(.*?)</p>', prod[1], re.S)
        name = _t(name_m.group(1)) if name_m else _t(re.sub(r"<img[^>]*>", "", prod[1]))
        if not name:
            continue
        p = out.setdefault(code, {
            "code": code,
            "insurer": _t(img.group(1)) if img else (_t(tag.group(1)) if tag else ""),
            "name": name, "premium": None, "age_range": "", "price_index": None,
            "coverages": [], "channel": "", "condition_rates": {},
        })
        if not p["insurer"] and img:
            p["insurer"] = _t(img.group(1))

        # 공통: 보험료·가입연령·보험가격지수·가입형태
        for cls, txt in cells:
            if "total_cost" in cls and re.search(r"\d", txt):
                p["premium"] = int(re.sub(r"[^\d]", "", txt) or 0)
            if not p["age_range"] and re.fullmatch(r"\d{1,2}\s*~\s*\d{1,2}", txt or ""):
                p["age_range"] = txt
            if "가입" in txt and len(txt) < 40 and not p["channel"]:
                p["channel"] = txt
        idx = re.search(r'<span class="num">([\d.]+)</span>\s*<span class="per">%</span>', body)
        if idx:
            p["price_index"] = float(idx.group(1))

        if mode == "coverage":
            for li in re.findall(r'<li data-pay-rsn="([^"]*)"[^>]*>(.*?)</li>', body, re.S):
                reason, inner = li
                kind = re.search(r'<span class="kind">(.*?)</span>', inner, re.S)
                cost = re.search(r'<span class="cost">(.*?)</span>', inner, re.S)
                p["coverages"].append({"name": _t(kind.group(1)) if kind else "",
                                       "amount": _t(cost.group(1)) if cost else "",
                                       "reason": _t(reason)[:200]})
            # 암보험처럼 담보가 행으로 나뉜 표
            if not p["coverages"]:
                for cls, txt in cells:
                    if "gu-nm" in cls:
                        p.setdefault("coverage_groups", []).append(txt)
                    elif "item_bg enter" in cls or ("item_bg" in cls and "\u2060" in cls):
                        pass
                for cls, inner in CELL_RE.findall(body):
                    if "enter" in cls:
                        p["coverages"] = p.get("coverages") or []
                        for line in re.split(r"\s{2,}|\n", _t(inner)):
                            line = line.strip()
                            if len(line) > 3:
                                p["coverages"].append({"name": line, "amount": "", "reason": ""})
        elif mode == "rate":
            # 열 순서: 번호 | 회사·상품 | 공시이율 | 최저보증이율 | (납입기간) | 유지기간 | 납입보험료 | 해약환급금 | 환급률 ...
            texts = [txt for _, txt in cells]
            rate_txt = texts[2] if len(texts) > 2 and re.fullmatch(r"\d+(?:\.\d+)?", texts[2] or "") else ""
            p["condition_rates"]["공시이율"] = rate_txt
            if len(texts) > 3 and ("년" in (texts[3] or "") or "%" in (texts[3] or "")) :
                p["condition_rates"]["최저보증이율"] = texts[3]
            years = [txt for cls, txt in cells if "year" in cls and re.fullmatch(r"\d{1,2}", txt or "")]
            if years:
                p["condition_rates"]["유지기간(년)"] = years[-1]
            if len(years) > 1:
                p["condition_rates"]["납입기간(년)"] = years[0]
            trm = [txt for cls, txt in cells if "tr " in cls or cls.strip().endswith('tr')]
            money = [txt for txt in texts if re.search(r"[\d,]+\s*만원", txt or "")]
            if money:
                p["condition_rates"]["납입보험료"] = money[0]
            ref = re.search(r'<span class="re_cost">([^<]*)</span>', body)
            if ref:
                p["condition_rates"]["해약환급금"] = _t(ref.group(1))
            elif len(money) > 1:
                p["condition_rates"]["해약환급금"] = money[1]
            rt = re.search(r'<span class="re_rate">([\d.]+)</span>', body)
            if rt:
                p["condition_rates"]["환급률(%)"] = rt.group(1)
    return list(out.values())


def fetch_insmarket(s: requests.Session, raw: Path, pages_max: int = 6) -> dict:
    cats = []
    for key, path, label, group, note in INSMARKET_CATEGORIES:
        url = IM + path
        meta = {"key": key, "label": label, "group": group, "note": note, "url": url}
        try:
            html = get(s, url, referer=IM + "/")
            (raw / key).mkdir(parents=True, exist_ok=True)
            (raw / key / "list.html").write_text(html, encoding="utf-8")
            action, single, multi, options = parse_search_form(html, url)
            if key in VERBATIM:
                single.pop("pageSize", None)
            else:
                single, multi = fill_standard(single, multi, options, key)
            method = "post"
            if key.startswith("mins"):
                cls = key.split("_", 1)[1]
                single = {k: v for k, v in MINS_PARAMS.items() if not isinstance(v, list)}
                single["prdtSmlClsCd"] = cls
                multi = {k: v for k, v in MINS_PARAMS.items() if isinstance(v, list)}
                action = IM + "/mins/search.knia"
            elif key == "aimt":
                method = "get"
                single, multi = {}, {}
            cond = ""
            m = re.search(r"가입\s*기준(.{0,300}?)※", html, re.S)
            if m:
                cond = text_of(m.group(1))
            rows: list[dict] = []
            total = None
            page = 1
            combos = AIMT_COMBOS if key == "aimt" else [None]
            for ci, combo in enumerate(combos):
                if combo:
                    single.update(combo)
                trials = pages_max if (combo or key != "aimt") else 1
                page = 1
                while page <= trials:
                    if "page" in single:
                        single["page"] = str(page)
                    if method == "get":
                        resp = s.get(action or url, params={**single, **{k: v[0] for k, v in multi.items()}},
                                     headers={"Referer": url}, timeout=90)
                        body = decode(resp)
                    else:
                        body = post_form(s, action, single, multi, referer=url) if action else html
                    (raw / key / f"post_p{ci}_{page}.html").write_text(body, encoding="utf-8")
                    if total is None:
                        t = re.search(r"총\s*(?:<[^>]*>)*\s*([\d,]+)\s*(?:<[^>]*>)*\s*건", body)
                        total = int(t.group(1).replace(",", "")) if t else None
                    got = parse_im_rows(body, key)
                    new = [r for r in got if r["code"] not in {x["code"] for x in rows}]
                    rows.extend(new)
                    if not new or "page" not in single or (total is not None and len(rows) >= total):
                        break
                    page += 1
                    time.sleep(0.4)
                if rows:
                    if combo:
                        meta["condition"] = f"차량 {combo['carType']}·연령 {combo['ageType']}·경력 {combo['period']}·특약 {combo['minAge']}·운전자범위 {combo['famType']}·성별 {combo['sex']}·담보 {combo['requital']}"
                    break
                total = None
            meta.update({
                "total_reported": total, "count": len(rows),
                "condition": (AIMT_STANDARD_NOTE if key == "aimt" else cond) if not meta.get("condition") else meta["condition"],
                "products": rows,
            })
        except Exception as e:  # noqa: BLE001
            meta["error"] = f"{type(e).__name__}: {e}"
            meta["trace"] = traceback.format_exc()[-500:]
        log(f"[보험다모아] {key:16s} {meta.get('count', 0):4d}/{meta.get('total_reported')} {meta.get('error') or ''}")
        cats.append(meta)
        time.sleep(0.4)
    return {"source": "보험다모아(온라인보험슈퍼마켓)", "source_url": IM + "/",
            "standard": {"age_bracket": "40대", "age": int(BIRTH["age"]),
                         "note": "화면 기본 표준조건(남자 40세·상해1급·월납·최초계약) 외 개인특성은 연령대 40대로 통일"},
            "categories": cats}


# ------------------------------------------------------------ 협회 페이지 파서
def parse_klia_saving_summary(html: str) -> list[dict]:
    """생보협회 저축성 요약공시 — 유지기간별 적립률·공시이율·사업비·예상실수령금액."""
    rows = []
    cur = None
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        cells = cells_of(tr)
        if len(cells) < 10:
            continue
        # 회사명이 비어 있으면 앞 상품의 유지기간 행
        insurer = cells[0]
        product = cells[1] if len(cells) > 1 else ""
        years = cells[2] if len(cells) > 2 else ""
        if insurer and insurer not in ("회사명", "보험회사"):
            cur = {"insurer": insurer, "product": product}
        if not cur or not re.match(r"^\d+년?$", years or ""):
            continue
        rows.append({
            "insurer": cur["insurer"], "product": cur["product"], "keep": years,
            "deposit": cells[3], "accumulated_rate": cells[5],
            "disclosure_rate": cells[6], "return_rate": cells[7],
            "expense": cells[8], "risk_premium": cells[9],
            "expected_payout": cells[10] if len(cells) > 10 else "",
            "tax": cells[11] if len(cells) > 11 else "",
        })
    return rows


def parse_kpub_saving_summary(html: str) -> list[dict]:
    """손보협회 저축성 요약공시 — 13칸 고정."""
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        cells = cells_of(tr)
        if len(cells) < 11 or not cells[0] or cells[0] in ("회사명",):
            continue
        if not re.match(r"^\d+$", cells[2] or ""):
            continue
        rows.append({
            "insurer": cells[0], "product": cells[1], "keep": cells[2] + "년",
            "monthly_premium": cells[3], "deposit": cells[4],
            "accumulated_rate": cells[5], "disclosure_rate": cells[6],
            "return_rate": cells[7].rstrip("%"), "expense": cells[8],
            "risk_premium": cells[9], "expected_payout": cells[10],
            "tax": cells[11] if len(cells) > 11 else "",
        })
    return rows


def parse_klia_pension_rate(html: str) -> list[dict]:
    """생보협회 연금저축 수익률 — 최저보증이율·공시이율·평균공시이율(15·20·30년)."""
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        cells = cells_of(tr)
        if len(cells) < 20 or not cells[0]:
            continue
        if "보험사명" in cells[0] or cells[2] == "약관":
            continue
        rows.append({
            "insurer": cells[0], "product": cells[1],
            "sale_start": cells[3], "status": cells[4], "product_type": cells[5],
            "retention": cells[7],
            "min_guarantee": {y: cells[20 + i] for i, y in enumerate(("15년", "20년", "30년")) if len(cells) > 20 + i},
            "disclosure_rate": {y: cells[23 + i] for i, y in enumerate(("15년", "20년", "30년")) if len(cells) > 23 + i},
            "past_accumulation": dict(zip(("1년", "3년", "5년", "7년", "10년", "15년", "20년", "30년"), cells[12:20])),
        })
    return rows


def parse_klia_prod_assurance(html: str) -> list[dict]:
    """생보협회 보장성 상품비교공시 — 주계약 기준 보험료(남/여)·공시이율·보험가격지수."""
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        cells = cells_of(tr)
        if len(cells) < 28 or not cells[1]:
            continue
        if cells[1] in ("보험회사명", "보험회사"):
            continue
        if cells[3] != "주계약":
            continue
        rows.append({
            "insurer": cells[1], "product": cells[2], "benefit": cells[4],
            "coverage_amount": cells[5],
            "premium_male": cells[6], "premium_female": cells[7],
            "fixed_rate": cells[8], "min_guarantee_rate": cells[9], "disclosure_rate": cells[10],
            "price_index": cells[11], "extra_premium_index": cells[12],
            "contract_cost_index": cells[13],
            "refund_feature": cells[18] if len(cells) > 18 else "",
            "channel": cells[24] if len(cells) > 24 else "",
            "sale_start": cells[25] if len(cells) > 25 else "",
        })
    return rows


def parse_klia_prod_saving(html: str) -> list[dict]:
    """생보협회 저축성 상품비교공시 — 유지기간별 해약환급금·적립액·수익률·사업비율."""
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        cells = cells_of(tr)
        if len(cells) < 20 or not cells[2]:
            continue
        if not re.match(r"^\d+$", cells[3] or ""):
            continue
        rows.append({
            "product": cells[2], "keep": cells[3] + "년", "premium": cells[4],
            "refund": cells[5], "refund_rate": cells[6], "accumulated": cells[7],
            "accumulated_rate": cells[8], "total_return": cells[11],
            "return_rate": cells[12], "expense_rate": cells[15] if len(cells) > 15 else "",
            "risk_rate": cells[16] if len(cells) > 16 else "",
            "channel": cells[23] if len(cells) > 23 else "",
            "sale_start": cells[24] if len(cells) > 24 else "",
        })
    return rows


PARSERS = {
    "klia_saving_summary": parse_klia_saving_summary,
    "klia_assurance_summary": lambda h: [],
    "klia_pension_rate": parse_klia_pension_rate,
    "klia_prod_assurance": parse_klia_prod_assurance,
    "klia_prod_saving": parse_klia_prod_saving,
    "kpub_saving_summary": parse_kpub_saving_summary,
    "kpub_ltguarantee": lambda h: [],
    "kpub_ltsaving": lambda h: [],
}


GROUP_KEYS = {"klia_prod_assurance", "klia_prod_saving"}


def fetch_assoc(s: requests.Session, raw: Path) -> dict:
    out = {}
    for key, url, label in ASSOC_PAGES:
        meta = {"key": key, "label": label, "url": url}
        try:
            html = get(s, url, referer="/".join(url.split("/")[:3]) + "/")
            d = raw / key
            d.mkdir(parents=True, exist_ok=True)
            (d / "page.html").write_text(html, encoding="utf-8")
            action, single, multi, options = parse_search_form(html, url)
            rows = PARSERS[key](html)
            meta["count_get"] = len(rows)
            if action:
                if key in VERBATIM:
                    single.pop("pageSize", None)
                else:
                    single, multi = fill_standard(single, multi, options, key)
                for k in ("pageUnit", "pageSize"):
                    if k in single:
                        single[k] = "300"
                groups = list(options.get("search_prodGroup") or []) if key in GROUP_KEYS else []
                if groups:
                    all_rows: list[dict] = []
                    for gi, g in enumerate(groups):
                        body = post_form(s, action, {**single, "search_prodGroup": g}, multi, referer=url)
                        (d / f"group_{gi}.html").write_text(body, encoding="utf-8")
                        got = PARSERS[key](body)
                        if got:
                            for r in got:
                                r["group_code"] = g
                            all_rows += got
                        else:
                            meta.setdefault("empty_groups", []).append(g)
                        time.sleep(0.25)
                    meta["count_post"] = len(all_rows)
                    if len(all_rows) > len(rows):
                        rows = all_rows
                else:
                    pidx = "pageIndex" if "pageIndex" in single else ("page" if "page" in single else None)
                    pages = 5 if key == "klia_saving_summary" else 1
                    all_rows = list(rows)
                    for page in range(1, pages + 1):
                        data_single = dict(single)
                        if pidx:
                            data_single[pidx] = str(page)
                        try:
                            body = post_form(s, action, data_single, multi, referer=url)
                        except Exception as e:  # noqa: BLE001
                            meta["post_error"] = f"{type(e).__name__}: {e}"
                            break
                        (d / f"post_p{page}.html").write_text(body, encoding="utf-8")
                        got = PARSERS[key](body)
                        meta[f"count_post_p{page}"] = len(got)
                        fresh = [r for r in got if r not in all_rows]
                        all_rows += fresh
                        if not got or not fresh:
                            break
                        time.sleep(0.25)
                    if len(all_rows) > len(rows):
                        rows = all_rows
            meta["count"] = len(rows)
            meta["rows"] = rows
        except Exception as e:  # noqa: BLE001
            meta["error"] = f"{type(e).__name__}: {e}"
            meta["trace"] = traceback.format_exc()[-500:]
        log(f"[협회] {key:24s} {meta.get('count', 0):4d} {meta.get('error') or ''}")
        out[key] = meta
        time.sleep(0.4)
    return {"sources": out}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/insu/compare_public")
    ap.add_argument("--raw", default="data/insu/kr_raw/compare_public")
    ap.add_argument("--only", default="", help="insmarket,assoc")
    ap.add_argument("--parse-only", default="", help="이미 받아 둔 raw 디렉터리로 파서만 실행")
    ap.add_argument("--max-pages", type=int, default=6)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    only = {x.strip() for x in a.only.split(",") if x.strip()}
    result = {"collected_at": now_kst(), "crawler": "collect_compare_public.py"}

    if a.parse_only:
        raw = Path(a.parse_only)
        if not only or "insmarket" in only:
            cats = []
            for key, _path, label, group, note in INSMARKET_CATEGORIES:
                d = raw / key
                if not d.exists():
                    continue
                prods: list[dict] = []
                for f in sorted(d.glob("post_p*.html")) + sorted(d.glob("list.html")):
                    prods += [x for x in parse_im_rows(f.read_text(encoding="utf-8"), key)
                              if x["code"] not in {p["code"] for p in prods}]
                cats.append({"key": key, "label": label, "group": group, "note": note,
                             "count": len(prods), "products": prods,
                             "url": IM + dict((k, p) for k, p, *_ in INSMARKET_CATEGORIES)[key]})
            result["insmarket"] = {"source": "보험다모아", "categories": cats}
            for c in cats:
                c["total_reported"] = c.get("count")
        if not only or "assoc" in only:
            sources = {}
            for key, url, label in ASSOC_PAGES:
                d = raw / key
                if not d.exists():
                    continue
                html = ""
                for name in ("post_p1.html", "page.html"):
                    if (d / name).exists():
                        html = (d / name).read_text(encoding="utf-8")
                        break
                rows = PARSERS[key](html)
                sources[key] = {"key": key, "label": label, "url": url, "count": len(rows), "rows": rows}
            result["assoc"] = {"sources": sources}
    else:
        s = session()
        raw = Path(a.raw)
        raw.mkdir(parents=True, exist_ok=True)
        if not only or "insmarket" in only:
            result["insmarket"] = fetch_insmarket(s, raw, a.max_pages)
        if not only or "assoc" in only:
            result["assoc"] = fetch_assoc(s, raw)

    (out / "compare_public.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    summary = {
        "collected_at": result["collected_at"],
        "insmarket": {c["key"]: c.get("count", 0) for c in (result.get("insmarket") or {}).get("categories", [])},
        "assoc": {k: v.get("count", 0) for k, v in (result.get("assoc") or {}).get("sources", {}).items()},
    }
    log("SUMMARY " + json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
