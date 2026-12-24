#!/usr/bin/env python3
"""렛츠인슈 v3 사이트 데이터 빌더.

공시 카탈로그(data/insu_products/*.json)와 공시문서 색인(data/insu_document_index.json)만
사용해 보종 → 상품 목록 → 상품 상세 → 비교 화면용 정적 JSON을 만든다.
모든 숫자·문구는 위 원천에서 센 값/발췌한 문장이며, 없는 값은 만들지 않는다(RULE #75).

출력
    data/site/meta.json                홈·공통 메타(보종 요약, 보험사, 수집 현황)
    data/site/cats.json                보종 카드(암·뇌심장은 3대 진단비로 접힘)
    data/site/list/<category>.json     보종별 상품 목록(필터·검색·비교 선택용)
    data/site/list/all.json            전체 상품 검색 인덱스
    data/site/product/<key>.json       상품 상세(판매기간별 약관 링크, 스펙 발췌)
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter, defaultdict

from datetime import date, datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from text_layout import normalize as _typo_norm, to_paragraphs as _typo_paras  # noqa: E402
from extract_specs import NOT_IN_DOC, excerpt_for as _excerpt_for, renew_from_name, spec_from_rows as _spec_from_rows  # noqa: E402
from age_rules import NOTE_PENSION, NOTE_TERM, main_age  # noqa: E402
from coverage_normalize import Taxonomy, collect as _collect_cov, collect_detail as _collect_detail  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = DATA / "site"

DOC_LABEL = {"policy_terms": "약관", "business_method": "사업방법서",
             "product_summary": "상품요약서", "product_description": "상품설명서"}
DOC_KEY = {"policy_terms": "t", "business_method": "m", "product_summary": "s",
           "product_description": "p"}


# 공시 카탈로그(협회 공시)에 없는 상품·판매기간을 보험사 공시실 직접 수집본(data/terms)으로 보강할 보험사.
# 2026-12-11 라이나생명: 협회 94종 → 공시실 3,127종(특약 포함). 새 보험사는 여기에 추가한다.
# 전체 보강(판매기간까지 합침).
SUPPLEMENT_FROM_TERMS = {"insurer-023"}
# 2026-12-22 약관 카탈로그를 상품 화면에 연결한다.
# - LINK: 협회 출처라 약관 링크가 없는 생보 상품에 같은 상품의 판매기간·문서를 붙인다.
# - 두 그룹 모두: 화면에 없는 '판매중' 주계약 상품을 추가한다(특약·제도성 약관과 판매중지는 terms.html 에서 찾는다).
LINK_FROM_TERMS = {f"insurer-{n:03d}" for n in range(13, 34)} - SUPPLEMENT_FROM_TERMS
ADD_FROM_TERMS = LINK_FROM_TERMS | {"insurer-004", "insurer-005", "insurer-011", "insurer-012"}
_TERMS_KIND = {"terms": "policy_terms", "method": "business_method", "summary": "product_summary"}


_ROMAN = str.maketrans({c: f"r{i}" for i, c in enumerate("ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ", 1)})


def edition(name: str) -> frozenset:
    """상품 세대 표시 — [2409]·(26.05)·_2404·[D] 처럼 이름이 같아도 약관이 다른 구분값."""
    n = re.sub(r"\s", "", name or "")
    codes = {c.replace(".", "") for c in re.findall(r"(?<!\d)(\d{2}\.?(?:0[1-9]|1[0-2]))(?!\d)", n)}
    return frozenset(codes | set(re.findall(r"[\[(]([A-Za-z])\d*[\])]", n)))


def full_key(name: str) -> str:
    """괄호·로마숫자까지 구분하는 이름 키."""
    return re.sub(r"[^0-9A-Za-z가-힣]", "", (name or "").translate(_ROMAN)).lower()


def link_key(name: str, insurer: str = "") -> str:
    """협회 표기와 공시실 표기를 잇는 느슨한 키 — 회사명·무배당·괄호·'N종' 꼬리를 뗀다."""
    s = re.sub(r"\[[^\]]*\]|\([^()]*(?:\([^()]*\))?[^()]*\)|【[^】]*】", " ", name or "")
    s = re.sub(r"[\s_]\d+종.*$", "", s).translate(_ROMAN)
    s = re.sub(r"무배당|유배당", "", s)
    short = re.sub(r"(생명|손해보험|화재)$", "", insurer)
    s = re.sub(rf"^\s*(?:{re.escape(insurer)}|{re.escape(short)}생명|생명(?=\s))", "", s) if insurer else s
    return re.sub(r"[^0-9A-Za-z가-힣]", "", s).lower()


def _traits(name: str) -> tuple:
    """괄호 안 유형 — 서로 다르면 약관이 다르다(갱신/비갱신, 간편/일반심사, 해약환급금, 전환용)."""
    n = re.sub(r"\s", "", name or "")
    renew = "비갱신" if "비갱신" in n else "갱신" if "갱신" in n else None
    screen = "간편" if re.search(r"간편|유병", n) else "일반" if re.search(r"일반(심사|가입|고지)|표준체", n) else None
    refund = "미지급" if re.search(r"미지급|무해약", n) else "일부" if "일부지급" in n else "표준" if "표준형" in n else None
    return renew, screen, refund, True if "전환용" in n else None


def compatible(a: str, b: str) -> bool:
    return edition(a) == edition(b) and all(
        x is None or y is None or x == y for x, y in zip(_traits(a), _traits(b)))


def is_rider(name: str) -> bool:
    return bool(re.search(r"특약|특별약관|제도|서비스", name or ""))


def supplement_products(ins_id: str, insurer: str, listed: list[dict]) -> list[dict]:
    """화면 상품 목록에 더할 행. 이미 있는 상품과 이어지면 그 이름으로 돌려줘 같은 그룹에 합쳐지게 한다."""
    if ins_id in SUPPLEMENT_FROM_TERMS:
        return terms_catalog_products(ins_id)
    if ins_id not in ADD_FROM_TERMS:
        return []
    names = sorted({p["name"] for p in listed if p.get("name")})
    # 화면은 괄호를 뗀 이름으로 상품을 묶는다. 한 묶음에 세대가 다른 상품이 섞여 있으면
    # 어느 쪽 약관인지 알 수 없으므로 붙이지 않는다.
    editions: dict[str, set] = defaultdict(set)
    for n in names:
        editions[norm_name(n)].add((link_key(n, insurer), edition(n)))
    names = [n for n in names if len(editions[norm_name(n)]) == 1]
    exact = {full_key(n): n for n in names}
    listed_keys = {full_key(p.get("name") or "") for p in listed}
    rows, rest = [], []
    for p in terms_catalog_products(ins_id):
        name = exact.get(full_key(p["name"]))
        if name and ins_id in LINK_FROM_TERMS:
            rows.append({**p, "name": name, "code": ""})
        elif full_key(p["name"]) not in listed_keys:
            rest.append(p)
    # 이름이 똑같지 않은 상품은 다른 상품의 약관이 붙지 않게 좁게 잇는다:
    # 공시실에서도 판매중이고, 세대·유형이 어긋나지 않으며, 후보가 하나뿐일 때만.
    rest = [p for p in rest if any(v["status"] == "판매중" for v in p["versions"]) and not is_rider(p["name"])
            and "판매중지" not in p["name"]]
    linked = set()
    if ins_id in LINK_FROM_TERMS:
        done = {r["name"] for r in rows}
        for n in sorted(set(names) - done):
            key = link_key(n, insurer)
            hits = [i for i, p in enumerate(rest)
                    if key and link_key(p["name"], insurer) == key and compatible(n, p["name"])]
            if len(hits) == 1:
                rows.append({**rest[hits[0]], "name": n, "code": ""})
                linked.add(hits[0])
    # 새 상품은 괄호 안 구분(강아지/고양이, 계약전환용, 26.09)까지 같은 이름만 한 상품으로 본다
    fresh = [{**p, "group_key": full_key(p["name"])} for i, p in enumerate(rest) if i not in linked]
    return rows + fresh


def terms_catalog_products(ins_id: str) -> list[dict]:
    cat = load(DATA / "terms" / f"{ins_id}.json", {})
    base = (cat.get("base") or "").rstrip("/")
    by_name: dict[str, dict] = {}
    for v in cat.get("versions") or []:
        name = re.sub(r"<[^>]+>", " ", v.get("product_name") or "").strip()
        if not name or not v.get("sale_start") or v["sale_start"].startswith("0000"):
            continue
        p = by_name.setdefault(name, {"code": v.get("product_code") or "", "name": name,
                                      "group": v.get("line") or "", "kind": "특약" if v.get("line") == "특약" else "",
                                      "versions": []})
        docs = []
        for k, d in (v.get("docs") or {}).items():
            url = d if isinstance(d, str) else (d or {}).get("url", "")
            form = None if isinstance(d, str) else (d or {}).get("form")
            if url.startswith("/"):
                url = base + url
            if url.startswith("http") and k in _TERMS_KIND:
                # POST 로만 열리는 공시실(메리츠·동양·미래에셋·처브)은 폼 값을 함께 넘긴다
                docs.append({"kind": _TERMS_KIND[k], "url": url, **({"form": form} if form else {})})
        p["versions"].append({"sale_start": v["sale_start"], "sale_end": v.get("sale_end"),
                              "status": "판매중" if v.get("on_sale") else "판매중지", "docs": docs})
    return list(by_name.values())


def load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def series_mark(name: str) -> tuple[str, ...]:
    """상품 차수(Ⅰ·Ⅱ·Ⅲ …). 이름 비교에서 지워지므로 따로 견준다 — Super 와 SuperⅢ 는 다른 상품이다.
    담보 표시처럼 특약 이름 안에 든 숫자도 같은 상품이면 같으므로 순서대로 모두 본다."""
    return tuple(re.findall(r"[Ⅰ-Ⅻ]", (name or "").upper()))


def same_product_name(doc_name: str | None, names) -> bool:
    """코드가 같아도 이름이 전혀 다르면 다른 상품이다. 롯데손보의 'lotte:0079' 는 목록 줄 번호라 날마다 바뀌고,
    삼성화재 '99999' 처럼 여러 특약이 같이 쓰는 코드도 있다. 문서에 이름이 없으면 코드를 믿는다."""
    doc = norm_name(doc_name or "").replace("무배당", "")
    if not doc:
        return True
    return any(SequenceMatcher(None, doc, norm_name(n).replace("무배당", "")).ratio() >= 0.45 for n in names if n)


def norm_name(value: str) -> str:
    """상품 그룹핑용 정규화 — 괄호·기호·공백 제거."""
    s = re.sub(r"\[[^\]]*\]|\([^)]*\)|【[^】]*】", "", value or "")
    s = re.sub(r"[^0-9A-Za-z가-힣]", "", s)
    return s.lower()


def doc_id(d: dict) -> str:
    """문서 구분값 — POST 문서는 주소가 모두 같아 폼 값까지 본다."""
    return d["u"] + (json.dumps(d["f"], sort_keys=True) if d.get("f") else "")


def norm_full(value: str) -> str:
    """문서 매칭용 정규화 — 괄호 안 유형(간편/일반심사 등)을 보존."""
    return re.sub(r"[^0-9A-Za-z가-힣]", "", value or "").lower()


# ------------------------------------------------------------------ 분류
# 암·뇌심장은 3대 진단비 안으로 접는다(2026-12-08 사용자 결정).
# 상품은 한 번만 세고, 세부 보종은 "구획(section)"으로 남겨 3대 진단비 안에서 골라 본다.
SECTION_MERGE = {"cancer": "critical_illness", "brain_heart": "critical_illness"}
SECTION_NAME = {"cancer": "암", "brain_heart": "뇌·심장", "critical_illness": "3대 진단"}
MERGED_SCOPE = {"critical_illness": "암·뇌심장 통합"}


def classify(name: str, group: str = "", kind: str = "", insurer: str = "") -> str | None:
    n = name or ""
    if insurer:
        n = n.replace(insurer, " ")
    if "특별약관" in n or n.rstrip().endswith("특약"):
        return None
    if any(k in n for k in ("여행", "레저", "해외", "골프", "등산", "숙박")):
        return "travel_leisure"
    if any(k in n for k in ("펫", "반려", "동물")) and "배상" not in n:
        return "pet_insurance"
    if "운전자" in n:
        return "auto_driver"
    if "자동차" in n or "이륜" in n or group == "자동차":
        return "auto"
    if any(k in n for k in ("치아", "치과")):
        return "dental"
    if any(k in n for k in ("치매", "간병", "요양")):
        return "dementia_care"
    if any(k in n for k in ("화재", "재물", "주택", "아파트", "가재도구", "도난", "풍수해", "홍수", "지진")):
        return "fire_property"
    if any(k in n for k in ("실손", "의료비")):
        return "indemnity_health"
    if any(k in n for k in ("종신", "정기보험", "사망보험")):
        return "life_term"
    if any(k in n for k in ("연금", "저축", "변액", "적립")) or "연금" in (group or ""):
        return "annuity_saving"
    if re.search(r"3대\s*(질병|진단)|삼대\s*(질병|진단)|3대보장", n):
        return "critical_illness"
    if "암" in n and any(k in n for k in ("뇌", "심장")):
        return "critical_illness"
    if "암" in n:
        return "cancer"
    if any(k in n for k in ("뇌", "심장", "뇌심")):
        return "brain_heart"
    if any(k in n for k in ("건강", "간편", "3N5", "유병", "실버")):
        return "comprehensive_health"
    if any(k in n for k in ("어린이", "자녀", "태아", "아동", "육아")):
        return "child_fetal"
    if any(k in n for k in ("누수", "일상생활", "일배책", "배상책임", "시설소유자", "가스사고")):
        return "civil_liability"
    return None

TAG_RULES = [
    ("무배당", r"무배당|\(무\)|（무）|【무】|\[무\]|_무|무\)"),
    ("갱신형", r"갱신형|자동\s*갱신(?!\s*되지)|갱신계약"),
    ("비갱신", r"비갱신"),
    ("간편심사", r"간편(?:심사|가입|건강|보험|고지)|간편\s*\(?\s*3\s*[.·]?\s*10"),
    ("3N5", r"3\s*N\s*5|3\s*[.·]\s*10\s*[.·]\s*5|3-10-5|3\.2\.5|3\.5\.5"),
    ("유병자", r"유병"),
    ("해약환급금 미지급", r"해약환급금\s*미지급|저해약환급금|해약환급금\s*없"),
    ("해약환급금 일부지급", r"해약환급금\s*일부지급|일부지급형"),
    ("순수보장", r"순수보장"),
    ("세만기", r"세만기|\d{2,3}\s*세\s*만기"),
    ("만기환급", r"만기환급|만기\s*환급"),
    ("종합형", r"종합(?:보험|형)"),
    ("통합형", r"통합"),
    ("5종수술", r"5종\s*수술|1-5종|1\s*~\s*5종"),
    ("태아", r"태아"),
    ("어린이·자녀", r"어린이|자녀|아동|우리아이|꿈나무"),
    ("여성", r"여성"),
    ("시니어", r"시니어|실버|장수|100세|백세"),
    ("계약전환", r"계약전환|전환용|재매입|전환특약"),
    ("재가입", r"재가입"),
    ("다이렉트", r"다이렉트|인터넷"),
    ("단체", r"단체"),
    ("착한실손", r"착한실손"),
    ("펫", r"펫|반려"),
    ("운전자", r"운전자"),
]        


def tags_for(name: str) -> list[str]:
    found = []
    for label, pattern in TAG_RULES:
        if re.search(pattern, name):
            found.append(label)
    return found


AGE_RE = re.compile(r"(?:만\s*)?(\d{1,2})\s*세(?!\s*만\s*기)\s*(?:~|～|-|∼|부터|이상)?\s*(?:만\s*)?(\d{2,3})\s*세(?!\s*만\s*기)")
# '20세 ~ 최대 85세'(흥국화재 유병자 등) — 가입나이 표의 상한을 '최대'로 쓴 형식
MAX_AGE_RE = re.compile(r"(\d{1,2})\s*세\s*[~∼～]\s*최대\s*(\d{2,3})\s*세")
# pdftotext -layout 은 표 칸이 섞여 '20세 ~' 와 '최대 85세' 사이에 다른 칸 글자가 끼기도 한다 — 물결표 뒤 80자 안에서 다시 물결표 없이 '최대 N세' 가 나올 때만 인정
MAX_AGE_SPLIT_RE = re.compile(r"(\d{1,2})\s*세\s*[~∼～]\s*(?!\d+\s*세)[^~]{1,80}?최대\s*(\d{2,3})\s*세")
TILDE_AGE_RE = re.compile(r"(?<![\d/])(\d{1,2})\s*[~∼～]\s*(\d{2,3})(?![\d년개월])")


# '가입연령 가입대상' 머리글의 표(흥국화재 장기 상품): 칸마다 '세 15~50' 또는 '15~45세' 로 쓴 범위가 여러 줄 이어진다
TABLE_HEAD_RE = re.compile(r"가입\s*연령\s*가입\s*대상")
TABLE_RANGE_RE = re.compile(r"(?<![\d~∼～/])(\d{1,2})\s*[~∼～]\s*(\d{2,3})\s*세?(?![\d년개월])")


def age_range(text: str):
    """상품요약서의 '가입나이·가입연령·가입자격' 문맥에서만 나이 범위를 읽는다.
    문서 어디에나 있는 보험료 예시 나이를 가입연령으로 오인하지 않기 위함."""
    if not text:
        return None
    pairs = []
    for m in re.finditer(r"가입\s*(?:나이|연령|자격)|피보험자\s*가입", text):
        segment = text[m.start(): m.start() + 650]
        cut = segment.find("◆", 20)
        if cut > 0:
            segment = segment[:cut]
        # '20세 ~ 최대 85세' 처럼 최대 나이를 명시한 표현이 있으면 그것만 쓴다('80세 90세' 같은 갱신종료나이 열 나열과 섞이지 않게)
        found = MAX_AGE_RE.findall(segment) or MAX_AGE_SPLIT_RE.findall(segment) or AGE_RE.findall(segment)
        for a, b in found:
            try:
                lo, hi = int(a), int(b)
            except ValueError:
                continue
            if 0 <= lo < hi <= 110:
                pairs.append((lo, hi))
    if not pairs:
        # 표 형식('가입나이(세)' 아래 '20~60' 처럼 '세' 없이 물결표로 쓴 범위) — 같은 문맥 안에서만 읽는다
        for m in re.finditer(r"가입\s*(?:나이|연령)\s*\(\s*세\s*\)", text):
            segment = text[m.end(): m.end() + 900]
            cut = segment.find("가입나이", 20)
            if cut > 0:
                segment = segment[:cut]
            for a, b in TILDE_AGE_RE.findall(segment):
                lo, hi = int(a), int(b)
                if 0 <= lo < hi <= 110:
                    pairs.append((lo, hi))
    if not pairs:
        # 머리글 뒤 900자 안에서 물결표 범위가 3개 이상 이어질 때만 표로 인정한다(문장 속 나이와 섞이지 않게)
        squeezed = re.sub(r"[ \t\u00a0]{2,}", " ", text)   # -layout 텍스트의 긴 칸 공백이 900자 창을 먹지 않게
        for m in TABLE_HEAD_RE.finditer(squeezed):
            seg = [(int(a), int(b)) for a, b in TABLE_RANGE_RE.findall(squeezed[m.end(): m.end() + 900])
                   if 0 <= int(a) < int(b) <= 110]
            if len(seg) >= 3:
                pairs.extend(seg)
                break
    if not pairs:
        return None
    return [min(p[0] for p in pairs), max(p[1] for p in pairs)]

def clean_text(text: str, limit: int) -> str:
    text = (text or "").replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s*\n\s*", " ", text)
    text = re.sub(r"\s{2,}", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for mark in (". ", "다. ", "? "):
        idx = cut.rfind(mark)
        if idx > limit * 0.55:
            return cut[: idx + len(mark)].strip()
    return cut.strip() + "…"


def caveat_for(text: str):
    if not text:
        return ""
    text = text.replace("\x00", " ")
    for sentence in re.split(r"(?<=[.다])\s+|\n+", text):
        sentence = re.sub(r"\s+", " ", sentence).strip()
        if ("면책" in sentence or "감액" in sentence) and 30 <= len(sentence) <= 320:
            if "다." in sentence or "지급" in sentence or "경우" in sentence:
                return clean_text(sentence, 170)
    return ""

def _num(value):
    """'2.1 %' · '1,150,000 원' 같은 표기에서 숫자만 남긴다(없으면 None)."""
    if value is None:
        return None
    s = str(value).replace(",", "").strip()
    m = re.match(r"^-?\d+(?:\.\d+)?", s)
    return float(m.group(0)) if m else None


def _acc(value):
    """적립률(%)만 인정한다 — '50,000,000 원' 같은 금액이 섞여 들어오면 버린다."""
    n = _num(value)
    if n is None or n <= 0 or n > 1000:
        return None
    return n


def build_compare_public() -> dict | None:
    """금감원 상품 비교공시 두 원천(보험다모아 · 생·손보협회)의 실제 수치를 화면용으로 압축.

    원본: data/insu/compare_public/compare_public.json (한국 IP 수집기 collect_compare_public.py)
    출력: data/site/compare-public.json
    값이 없는 항목은 만들지 않는다 — 화면은 '미확보'로 표기한다.
    """
    src = DATA / "insu" / "compare_public" / "compare_public.json"
    if not src.exists():
        return None
    raw = load(src, {})
    im = raw.get("insmarket") or {}
    cats = []
    for c in im.get("categories") or []:
        prods = []
        for p in c.get("products") or []:
            coverages = [[cv.get("name", ""), cv.get("amount", "")]
                         for cv in (p.get("coverages") or []) if cv.get("name")][:6]
            prods.append({"i": p.get("insurer") or "", "n": p.get("name") or "",
                          "p": p.get("premium"), "a": p.get("age_range") or "",
                          "x": p.get("price_index"), "c": coverages,
                          "ch": p.get("channel") or "", "cr": p.get("condition_rates") or {}})
        prods = [x for x in prods if x["n"]]
        prods.sort(key=lambda x: (x["p"] is None, x["p"] or 0))
        if not prods:
            continue
        cond = re.sub(r"<[^>]+>", " ", c.get("condition") or "")
        cond = re.sub(r"\s*[-=]{0,2}>\s*", " ", cond)
        cond = re.sub(r"\s+", " ", cond).strip(" /·-")
        cats.append({"k": c.get("key"), "n": c.get("label"), "g": c.get("group"),
                     "note": c.get("note") or "", "cond": cond,
                     "t": c.get("total_reported") or c.get("count") or len(prods),
                     "p": prods})
    assoc = ((raw.get("assoc") or {}).get("sources") or {})

    def assoc_rows(key: str) -> list[dict]:
        return (assoc.get(key) or {}).get("rows") or []

    saving = []
    for key, who in (("klia_saving_summary", "생명보험협회"), ("kpub_saving_summary", "손해보험협회")):
        for r in assoc_rows(key):
            saving.append({"i": r.get("insurer") or "", "n": r.get("product") or "",
                           "k": r.get("keep") or "",
                           "dr": _num(r.get("disclosure_rate")),
                           "acc": _acc(r.get("accumulated_rate")),
                           "rr": _num(r.get("return_rate")),
                           "exp": r.get("expense") or "",
                           "out": r.get("expected_payout") or "",
                           "src": who})
    saving = [x for x in saving if x["n"] and x["dr"] is not None]
    saving.sort(key=lambda x: (-(x["dr"] or 0), x["i"], x["n"], x["k"]))

    pension = []
    for c in cats:
        if not str(c["k"]).startswith("pension"):
            continue
        for p in c["p"]:
            cr = p.get("cr") or {}
            if not cr.get("공시이율"):
                continue
            _dr = _num(cr.get("공시이율"))
            if _dr is None or not (0.1 <= _dr <= 10):
                continue  # 공시이율 자리에 다른 숫자(환급률 등)가 들어온 행은 버린다
            pension.append({"i": p["i"], "n": p["n"], "k": c["n"],
                            "dr": _dr,
                            "mg": cr.get("최저보증이율") or "",
                            "keep": cr.get("유지기간(년)") or "",
                            "prem": cr.get("납입보험료") or "",
                            "refund": cr.get("해약환급금") or "",
                            "refund_rate": _num(cr.get("환급률(%)")),
                            "src": "보험다모아"})
    pension.sort(key=lambda x: (-(x["dr"] or 0), x["i"]))

    assurance = []
    for r in assoc_rows("klia_prod_assurance"):
        assurance.append({"i": r.get("insurer") or "", "n": r.get("product") or "",
                          "pm": _num(r.get("premium_male")), "pf": _num(r.get("premium_female")),
                          "dr": _num(r.get("disclosure_rate")), "mg": _num(r.get("min_guarantee_rate")),
                          "fr": _num(r.get("fixed_rate")), "pi": _num(r.get("price_index")),
                          "ep": _num(r.get("extra_premium_index")),
                          "benefit": r.get("benefit") or "", "amt": r.get("coverage_amount") or "",
                          "rf": r.get("refund_feature") or "", "src": "생명보험협회"})

    payload = {
        "generated": raw.get("collected_at") or "",
        "standard": (im.get("standard") or {}),
        "sources": {
            "insmarket": {"name": "보험다모아(온라인보험슈퍼마켓)", "url": im.get("source_url") or "https://www.e-insmarket.or.kr/"},
            "klia": {"name": "생명보험협회 공시실", "url": "https://pub.insure.or.kr/"},
            "kpub": {"name": "손해보험협회 공시실", "url": "https://kpub.knia.or.kr/"},
            "fss": {"name": "금융감독원 상품 비교공시",
                    "url": "https://www.fss.or.kr/main/prc/is/sub/is008.jsp?menuNo=900399"},
        },
        "categories": cats,
        "saving": saving,
        "pension": pension,
        "assurance": assurance,
    }
    return payload


def main() -> int:
    cats_raw = load(DATA / "all_insurance_categories_db.json", {}).get("categories") or []
    index = load(DATA / "insu_products_index.json", {})
    providers = {p["id"]: p for p in load(DATA / "provider_catalog.json", {}).get("providers", [])}
    logos = {x["id"]: x for x in load(DATA / "insurer_logos.json", {}).get("insurers", [])}
    docs = [d for d in load(DATA / "insu_document_index.json", {}).get("documents", [])
            if not d.get("low_value")]
    stats = load(DATA / "insu_collection_stats.json", {})
    assoc = load(DATA / "insu_associations.json", {})
    live = load(DATA / "insu_live_intel.json", {})

    # ---------------------------------------------------------- 문서 매칭
    # 이름만으로는 79%가 안 붙었다(2026-12-08). 공시 상품코드와 원문 URL까지 함께 본다.
    specs = load(DATA / "insu" / "document_specs.json", {}).get("documents") or {}
    covs = load(DATA / "insu" / "document_coverages.json", {}).get("documents") or {}
    taxo = Taxonomy()
    cov_stats: dict[str, dict[str, dict[str, list[int]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    docs_by_product: dict[tuple[str, str], list[dict]] = defaultdict(list)
    docs_by_loose: dict[tuple[str, str], list[dict]] = defaultdict(list)
    docs_by_code: dict[str, list[dict]] = defaultdict(list)
    docs_by_url: dict[str, list[dict]] = defaultdict(list)
    for d in docs:
        name = d.get("product_name") or d.get("title") or ""
        docs_by_product[(d.get("insurer_id"), norm_full(name))].append(d)
        docs_by_loose[(d.get("insurer_id"), norm_name(name))].append(d)
        if d.get("product_code"):
            docs_by_code[d["product_code"]].append(d)
        if d.get("source_url"):
            docs_by_url[d["source_url"]].append(d)
    text_cache: dict[str, str] = {}

    def match_docs(g: dict, gurls: set[str]) -> list[dict]:
        """상품 그룹 → 색인 문서. 코드 → 이름(정확/괄호무시) → 원문 URL 순으로 잇는다."""
        seen: dict[str, dict] = {}
        for code in g["codes"]:
            for d in docs_by_code.get(code, []):
                if d.get("insurer_id") == g["i"] and same_product_name(d.get("product_name"), g["names"]):
                    seen.setdefault(d["sha256"], d)
        name = g["n"]
        for key in ((g["i"], norm_full(name)),) if g.get("strict") else ((g["i"], norm_full(name)), (g["i"], norm_name(name))):
            for d in docs_by_product.get(key, []) if key[1] == norm_full(name) else docs_by_loose.get(key, []):
                if series_mark(d.get("product_name") or d.get("title") or "") == series_mark(name):
                    seen.setdefault(d["sha256"], d)
        for u in gurls:
            for d in docs_by_url.get(u, []):
                if d.get("insurer_id") == g["i"]:
                    seen.setdefault(d["sha256"], d)
        # 직접 받은 문서는 이름이 똑같은 상품에만 붙인다(Ⅰ·Ⅱ, 심사형만 다른 상품에 섞이지 않게)
        rows = [d for d in seen.values() if d.get("origin") != "manual" or d.get("product_name") == name]
        kind_rank = {"product_summary": 0, "business_method": 1, "policy_terms": 2}
        # 요약서 먼저, 그 안에서는 최근 판매분·텍스트 많은 순
        rows.sort(key=lambda d: (kind_rank.get(d.get("doc_kind"), 3),
                                 -int((d.get("sale_start") or "0000-00-00").replace("-", "") or 0),
                                 -(d.get("text_chars") or 0)))
        return rows

    def doc_text(doc: dict) -> str:
        path = DATA / "insu" / "document_text" / Path(doc.get("text_path") or "").name
        k = str(path)
        if k not in text_cache:
            try:
                # 가입연령·특이사항은 앞부분에 있다. 잘리지 않은 약관(수백만 자)이 메모리를 채우지 않게 앞만 읽는다.
                text_cache[k] = path.read_text(encoding="utf-8", errors="ignore")[:150_000]
            except Exception:  # noqa: BLE001
                text_cache[k] = ""
        return text_cache[k]

    # ---------------------------------------------------------- 상품 그룹
    groups: dict[tuple[str, str], dict] = {}
    site_insurers = [(r["id"], r["insurer"]) for r in index.get("insurers") or []]
    # 상품 카탈로그에는 없고 공시실 직접 수집본만 있는 보험사(메리츠화재·하나손보)
    site_insurers += [(i, providers[i]["insurer"]) for i in sorted(ADD_FROM_TERMS - {i for i, _ in site_insurers})
                      if i in providers and (DATA / "terms" / f"{i}.json").exists()]
    for ins_id, ins_name in site_insurers:
        payload = load(DATA / "insu_products" / f"{ins_id}.json", {})
        payload = {**payload, "products": list(payload.get("products") or []) 
                   + supplement_products(ins_id, ins_name, payload.get("products") or [])}
        for p in payload.get("products") or []:
            versions = p.get("versions") or []
            if not versions:
                continue
            key = (ins_id, p.get("group_key") or norm_name(p.get("name") or ""))
            g = groups.get(key)
            if not g:
                g = groups[key] = {
                    "i": ins_id, "in": ins_name, "n": p.get("name") or "",
                    "group": p.get("group") or "", "kind": p.get("kind") or "",
                    "codes": [], "versions": [], "names": set(),
                    "strict": bool(p.get("group_key")),   # 괄호를 뗀 이름으로는 원문을 붙이지 않는다
                }
            g["names"].add(p.get("name") or "")
            code = p.get("code")
            if code and code not in g["codes"]:
                g["codes"].append(code)
            for v in versions:
                docs_v = []
                for d in v.get("docs") or []:
                    url = d.get("url") or ""
                    if url.startswith("http"):
                        docs_v.append({"k": d.get("kind") or "doc", "u": url,
                                       **({"f": d["form"]} if d.get("form") else {})})
                same = next((x for x in g["versions"]
                             if x["s"] == (v.get("sale_start") or "") and x["e"] == (v.get("sale_end") or "")), None)
                if same and ins_id in SUPPLEMENT_FROM_TERMS | ADD_FROM_TERMS:   # 같은 판매기간은 한 버전으로 — 문서만 합친다
                    same["d"].extend(d for d in docs_v if doc_id(d) not in {doc_id(x) for x in same["d"]})
                    continue
                g["versions"].append({
                    "s": v.get("sale_start") or "", "e": v.get("sale_end") or "",
                    "st": v.get("status") or "", "d": docs_v,
                })

    # ---------------------------------------------------------- 보강/산출
    today = date.today().isoformat()
    list_out: dict[str, list] = defaultdict(list)
    cat_counts: dict[str, dict] = defaultdict(lambda: {"products": 0, "insurers": set(), "versions": 0, "docs": 0})
    cat_docs: dict[str, set] = defaultdict(set)
    sec_counts: dict[str, dict] = defaultdict(lambda: {"products": 0, "insurers": set(), "versions": 0})
    sec_docs: dict[str, set] = defaultdict(set)
    sec_cov_stats: dict[str, dict[str, dict[str, list[int]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    # 보종 카드에서 바로 내려갈 '최근 상품·최근 원문' — claim.html 보종 탐색이 쓴다(14보종 통일, 2026-12-09)
    cat_samples: dict[str, list] = defaultdict(list)
    sec_samples: dict[str, list] = defaultdict(list)
    cat_docsamples: dict[str, list] = defaultdict(list)
    sec_docsamples: dict[str, list] = defaultdict(list)

    def _doc_link(versions: list, matched: list) -> str:
        for v in versions[:1]:
            for x in v.get("d") or []:
                if (x.get("k") or "") == "product_summary" and x.get("u") and not x.get("f"):
                    return x["u"]
            for x in v.get("d") or []:
                if x.get("u") and not x.get("f"):
                    return x["u"]
        for d in matched:
            if d.get("source_url"):
                return d["source_url"]
        return ""

    def _top(rows: list, limit: int, key) -> list:
        seen = set()
        picked = []
        for _, item in sorted(rows, key=lambda x: x[0] or "", reverse=True):
            k = key(item)
            if k in seen:
                continue
            seen.add(k)
            picked.append(item)
            if len(picked) >= limit:
                break
        return picked
    products_out: list[dict] = []
    kept_age = 0  # 원문이 없어 직전 값을 유지한 가입연령 수
    detail_dir = OUT / "product"
    detail_dir.mkdir(parents=True, exist_ok=True)

    # 비교공시(보험다모아) 표준조건 보험료 — 상품 상세에서 같은 보험사·비슷한 이름이면 붙인다
    # 2026-12-10: 상품 3,981개 × 비교공시 209개를 매번 문자열 비교하던 것을 보험사별 색인으로 바꿨다
    # (정확 일치 O(1), 이름 접두 일치는 그 보험사 행 안에서만).
    pub_index: dict[tuple[str, str], dict] = {}
    pub_index_full: dict[tuple[str, str], dict] = {}
    pub_by_ins: dict[str, list[tuple[str, dict]]] = defaultdict(list)
    _cp_path = DATA / "insu" / "compare_public" / "compare_public.json"
    if _cp_path.exists():
        for _c in (load(_cp_path, {}).get("insmarket") or {}).get("categories") or []:
            for _p in _c.get("products") or []:
                if _p.get("name"):
                    _entry = (_c.get("label") or "", _p)
                    _ins = _p.get("insurer") or ""
                    pub_index.setdefault((_ins, norm_name(_p["name"])), _entry)
                    pub_index_full.setdefault((_ins, norm_full(_p["name"])), _entry)
                    pub_by_ins[_ins].append((norm_name(_p["name"]), _entry))

    def _pub_payload(label: str, p: dict):
        return {"t": label, "p": p.get("premium"), "x": p.get("price_index"),
                "a": p.get("age_range") or "",
                "c": [[cv.get("name", ""), cv.get("amount", "")]
                      for cv in (p.get("coverages") or []) if cv.get("name")][:4],
                "cr": p.get("condition_rates") or {}}

    def pub_for(ins_name: str, prod_name: str):
        n = norm_name(prod_name)
        if not n:
            return None
        hit = pub_index.get((ins_name, n)) or pub_index_full.get((ins_name, norm_full(prod_name)))
        if hit:
            return _pub_payload(*hit)
        for pn, entry in pub_by_ins.get(ins_name, []):
            if not pn:
                continue
            if pn[:14] == n[:14] or (len(pn) > 11 and pn[:12] in n) or (len(n) > 11 and n[:12] in pn):
                return _pub_payload(*entry)
        return None

    for (ins_id, _nk), g in groups.items():
        # 버전 정리(같은 판매기간은 문서 묶음으로 합침) · 최신순
        periods: dict[tuple, dict] = {}
        for v in g["versions"]:
            sig = (v["s"], v["e"], v["st"])
            row = periods.setdefault(sig, {"s": v["s"], "e": v["e"], "st": v["st"], "d": []})
            for d in v["d"]:
                if doc_id(d) not in [doc_id(x) for x in row["d"]]:
                    row["d"].append(d)
        versions = sorted(periods.values(), key=lambda v: (v["s"] or "", v["e"] or ""), reverse=True)
        g["versions"] = versions
        latest = versions[0] if versions else {}
        status = latest.get("st") or ("판매중" if latest.get("e") in ("", None) and latest.get("s") else "")
        if not status:
            status = "판매중" if (latest.get("e") or "") >= today and latest.get("s") else "판매중지"
        doc_count = Counter()
        gurls: set[str] = set()
        for v in versions:
            for d in v["d"]:
                doc_count[d["k"]] += 1
                gurls.add(d["u"])
        matched_docs = match_docs(g, gurls)
        summaries = [d for d in matched_docs if d.get("doc_kind") == "product_summary"]
        summaries.sort(key=lambda d: d.get("sale_start") or d.get("indexed_at") or "", reverse=True)
        age = None
        age_kind = ""
        excerpt, caveat = "", ""
        pay: list[str] = []
        term: list[str] = []
        renew = ""
        age_src = summaries[0] if summaries else (matched_docs[0] if matched_docs else None)
        # 가입연령은 주계약 '가입나이' 항목을 읽는 규칙(age_rules)이 우선이다. 원문이 있는데 그 규칙으로
        # 못 읽은 상품은 근처 나이를 모으는 예전 방식으로 채우지 않는다(정답 표본에서 틀림의 주원인).
        rule_note = ""
        age_docs = summaries[:3] + [d for d in matched_docs if d.get("doc_kind") == "business_method"][:3]
        texts_read = 0
        for s in age_docs:
            text = doc_text(s)
            if not text:
                continue
            texts_read += 1
            got, nt, _ev = main_age(text, g["n"])
            if got or nt:
                rule_note = nt
                age = got
                age_kind = DOC_LABEL.get(s.get("doc_kind"), "문서")
                age_src = s
                break
        ruled = bool(texts_read)
        for s in (summaries[:6] + [d for d in matched_docs if d not in summaries[:6]][:4]):
            sp = specs.get(s.get("sha256")) or {}
            if not age and not ruled and sp.get("age"):
                age = sp["age"]
                age_kind = DOC_LABEL.get(s.get("doc_kind"), "문서")
                age_src = s
            if not pay and sp.get("pay"):
                pay = sp["pay"]
            if not term and sp.get("term"):
                term = sp["term"]
            if not renew and sp.get("renew"):
                renew = sp["renew"]
            if not excerpt and sp.get("excerpt"):
                excerpt = sp["excerpt"]
            if not caveat and sp.get("caveat"):
                caveat = sp["caveat"]
        # 스펙 파일이 없는 문서(예전 색인)는 기존 방식으로 텍스트에서 직접 읽는다
        for s in summaries[:4]:
            if age and excerpt and caveat and pay and term and renew:
                break
            text = doc_text(s)
            if not text:
                continue
            if not age and not ruled:
                got = age_range(text)
                if got:
                    age = got
                    age_kind = "요약서"
                    age_src = s
            if not excerpt or not (pay and term and renew):
                body = text
                m = re.search(r"◆\s*상품(?:의)?\s*특이사항|◆\s*주요\s*내용|Q\.\s", body)
                if m and m.start() < 4000:
                    body = body[m.start():]
                excerpt = excerpt or _excerpt_for(text)
                _sp = _spec_from_rows(text.splitlines())
                pay = pay or _sp["pay"]
                term = term or _sp["term"]
                renew = renew or _sp["renew"]
            if not caveat:
                caveat = caveat_for(text)
        if not age and not ruled:   # 요약서에 없으면 사업방법서의 가입나이 표에서 읽는다(요약서가 공시되지 않는 특약 등)
            for s in [d for d in matched_docs if d.get("doc_kind") == "business_method"][:3]:
                got = age_range(doc_text(s))
                if got:
                    age, age_kind, age_src = got, "사업방법서", s
                    break
        if not caveat:
            for s in matched_docs[:3]:
                text = doc_text(s)
                caveat = caveat_for(text)
                if caveat:
                    break
        age_note = rule_note
        if not age and not rule_note:
            notes = [n for n in ((specs.get(d.get("sha256")) or {}).get("age_note") for d in summaries[:4]) if n]
            real = [n for n in notes if n != NOT_IN_DOC]
            # '기재 없음'은 읽은 요약서가 모두 그럴 때만 쓴다
            age_note = real[0] if real else (NOT_IN_DOC if notes and len(notes) == len(summaries[:4]) else "")
        if not age and not age_note and not ruled:
            # 원문 텍스트(insu-archive)가 없는 환경(일일 자동 빌드 등)에서는 가입연령이 비어 나온다.
            # 이미 확보해 둔 값을 '비우지' 않도록 직전 상품 JSON 의 값을 유지한다(새 값이 나오면 새 값이 우선).
            _pk = hashlib.md5(f"{ins_id}|{g['n']}".encode("utf-8")).hexdigest()[:14]
            _pf = detail_dir / f"{_pk}.json"
            if _pf.exists():
                try:
                    _prev = json.loads(_pf.read_text(encoding="utf-8"))
                except ValueError:
                    _prev = {}
                if _prev.get("age"):
                    age, age_kind = _prev["age"], _prev.get("age_kind") or age_kind
                    age_note = rule_note = _prev.get("age_note") or ""
                    kept_age += 1
        raw_cat = classify(g["n"], g["group"], g["kind"], g["in"])
        category = SECTION_MERGE.get(raw_cat, raw_cat)
        # 세부 구획: 3대 진단비로 접히는 암·뇌심장은 자기 이름을 유지한다.
        section = raw_cat if category == "critical_illness" else None
        tags = tags_for(g["n"])
        # ---- 보장(담보) 정규화: 요약서 표에서 읽은 담보를 표준 축으로 모은다
        cov: dict[str, dict] = {}
        cov_doc = ""
        cov_seen: list[str] = []
        cov_unmapped: list[str] = []
        cov_docs: list[str] = []
        cov_rows = 0
        for s in summaries[:6] + [d for d in matched_docs if d not in summaries[:6]][:4]:
            covdoc = covs.get(s.get("sha256")) or {}
            # 제도성·특별약관 문서는 상품 보장표가 아니다 — 상품 금액으로 쓰지 않는다
            if "특별약관" in (covdoc.get("product_name") or "") or "제도성" in (covdoc.get("product_name") or ""):
                continue
            strict = (covdoc.get("method") or "") in ("text", "words")
            det = _collect_detail(covdoc.get("items") or [], taxo, strict=strict)
            if not det["values"] and not det["seen"]:
                continue
            if not cov_doc:
                cov_doc = s.get("source_url") or ""
            if s.get("sha256"):
                cov_docs.append(s["sha256"])
            cov_rows += det["rows"]
            for k in det["seen"]:
                if k not in cov_seen:
                    cov_seen.append(k)
            for nm in det["unmapped"]:
                if nm not in cov_unmapped and len(cov_unmapped) < 16:
                    cov_unmapped.append(nm)
            for k, v in det["values"].items():
                cov.setdefault(k, v)
        for k, v in cov.items():
            if category and v.get("won"):
                cov_stats[category][k][v["unit"]].append(v["won"])
        # 상품 요약(요약서 구조화, 2026-12-18)이 있으면 그 값으로 발췌·스펙을 채운다.
        # 발췌는 620자 잘라붙이기 대신 구조화 요약의 첫 문장을 쓰고, 요약서 표에서 읽은
        # 가입연령·보험기간·납입기간·갱신주기도 여기서 보충한다(자동차보험처럼 'N세~M세'
        # 표기가 없는 보종이 '미확보'로 남던 문제).
        _sum_key = hashlib.md5(f"{ins_id}|{g['n']}".encode("utf-8")).hexdigest()[:14]
        summ = load(DATA / "site" / "summary" / f"{_sum_key}.json", {})
        if summ:
            # 발췌는 항상 구조화 요약의 첫 문장을 쓴다 — 예전 620자 잘라붙이기(표 뭉개짐)보다 낫다.
            if (summ.get("lead") or ""):
                excerpt = summ["lead"]
            sp = summ.get("spec") or {}
            if not age and not ruled and sp.get("age"):
                age, age_kind = sp["age"], "요약서(구조화)"
            if not pay and sp.get("pay"):
                pay = sp["pay"]
            if not term and sp.get("term"):
                term = sp["term"]
            if not renew and sp.get("renew"):
                renew = sp["renew"]
        named = renew_from_name(g["n"])
        if named == "비갱신형" or (named and (not renew or "비갱신" in renew)):
            renew = named
        elif not named and re.search(r"종신보험|연금|저축|정기보험", g["n"]):
            # 종신·연금·저축·정기보험 요약서의 '갱신형'은 대개 특약 설명이다. 이름이 밝히지 않으면 비워 둔다
            renew = "비갱신형" if "비갱신" in (renew or "") else ""
        if renew == "비갱신":
            renew = "비갱신형"
        # 상한이 하한보다 작은 값은 잘못 읽은 것이다(상한 0 은 '상한 없음')
        if not (isinstance(age, list) and len(age) == 2 and (age[1] == 0 or age[1] > age[0])):
            age = None
        if age:
            _n = rule_note or (specs.get((age_src or {}).get("sha256")) or {}).get("age_note", "")
            age_note = "" if age[1] or _n == NOT_IN_DOC else _n
        # 자동차보험은 1년 단위 계약(자동갱신)이 업계·법령 표준이라 요약서에 표가 없으면 1년으로 둔다.
        if not term and category in ("auto", "auto_driver"):
            term = ["1년"]
        spec_score = sum(bool(x) for x in (age, tags, caveat, pay, term, excerpt))
        entry = {
            "k": "", "i": ins_id, "in": g["in"], "n": g["n"], "c": category or "other",
            "sec": section or "",
            "st": status, "d": latest.get("s") or "", "v": len(versions),
            "vc": len(g["codes"]), "tags": tags[:8], "age": age or 0,
            "cc": len(cov),
            # 비교표에서 이 상품의 담보 축(값이 있는 축) — autoPick 이 '값 있는 상품'을 앞세우는 근거
            "ck": sorted(cov) if cov else [],
            # 가입금액 기준(pct)만 있는 축 수 — 값(원)과 구분해 화면이 신뢰 표시를 정한다
            "cp": sum(1 for v in cov.values() if v.get("won") is None),
            "dc": {"t": doc_count["policy_terms"], "m": doc_count["business_method"], "s": doc_count["product_summary"]},
            "tx": len(matched_docs), "sc": spec_score,
        }
        key_src = f"{ins_id}|{g['n']}"
        entry["k"] = hashlib.md5(key_src.encode("utf-8")).hexdigest()[:14]
        products_out.append(entry)
        list_out[category or "other"].append(entry)
        if category:
            cc = cat_counts[category]
            cc["products"] += 1
            cc["insurers"].add(ins_id)
            cc["versions"] += len(versions)
            cc["docs"] += sum(doc_count.values())
            # 카드의 '원문'은 판매기간·문서 링크 수가 아니라 고유 원문(sha) 수로 센다.
            cat_docs[category].update(d["sha256"] for d in matched_docs if d.get("sha256"))
        if section:
            sec_counts[section]["products"] += 1
            sec_counts[section]["insurers"].add(ins_id)
            sec_counts[section]["versions"] += len(versions)
            sec_docs[section].update(d["sha256"] for d in matched_docs if d.get("sha256"))
            for k, v in cov.items():
                if v.get("won"):
                    sec_cov_stats[section][k][v["unit"]].append(v["won"])
        if category:
            sample = {"insurer": g["in"], "insurer_id": ins_id, "name": g["n"],
                      "status": status, "latest_start": latest.get("s") or "",
                      "versions": len(versions), "doc": _doc_link(versions, matched_docs)}
            cat_samples[category].append((latest.get("s") or "", sample))
            if section:
                sec_samples[section].append((latest.get("s") or "", sample))
            for d in matched_docs[:4]:
                ds = {"insurer": d.get("insurer"), "title": d.get("title"),
                      "kind": d.get("doc_kind"), "kind_label": DOC_LABEL.get(d.get("doc_kind"), "문서"),
                      "text_url": d.get("archive_raw_url") or d.get("text_url"),
                      "source_url": d.get("source_url"), "text_chars": d.get("text_chars"),
                      "indexed_at": d.get("indexed_at")}
                cat_docsamples[category].append((d.get("indexed_at") or "", ds))
                if section:
                    sec_docsamples[section].append((d.get("indexed_at") or "", ds))
        # 상세 파일
        detail = {
            "k": entry["k"], "i": ins_id, "in": g["in"], "n": g["n"],
            "c": category or "other", "group": g["group"], "kind": g["kind"],
            "variants": sorted(n for n in g["names"] if n and n != g["n"])[:8],
            "codes": g["codes"], "status": status, "tags": tags,
            "age": age, "age_kind": age_kind, **({"age_note": age_note} if age_note else {}), "excerpt": excerpt, "caveat": caveat,
            "pub": pub_for(g["in"], g["n"]),
            "pay": pay, "term": term, "renew": renew,
            "excerpt_norm": _typo_norm(excerpt) if excerpt else "",
            "excerpt_paras": _typo_paras(excerpt) if excerpt else [],
            "caveat_paras": _typo_paras(caveat) if caveat else [],
            "versions": [
                {"s": v["s"], "e": v["e"], "st": v["st"],
                 "docs": {
                     k: [{"u": x["u"], "f": x["f"]} if x.get("f") else x["u"]
                         for x in v["d"] if DOC_KEY.get(x["k"]) == k]
                     for k in ("t", "m", "s", "p")
                     if any(DOC_KEY.get(x["k"]) == k for x in v["d"])
                 }}
                for v in versions
            ],
            "summary_docs": [
                {"title": d.get("title"), "kind": DOC_LABEL.get(d.get("doc_kind"), "문서"),
                 "date": d.get("sale_start") or "", "url": d.get("source_url"),
                 "text": d.get("archive_raw_url") or d.get("text_url"),
                 # 직접 받은 PDF는 사이트 안에 원본이 있다
                 **({"pdf": f"data/insu/manual_pdf/{d['sha256']}.pdf"}
                    if d.get("origin") == "manual" and (DATA / "insu" / "manual_pdf" / f"{d['sha256']}.pdf").exists() else {})}
                for d in matched_docs[:8]
            ],
            "cov": cov,
            "cov_doc": cov_doc,
            "cov_docs": cov_docs,
            "cov_seen": cov_seen,
            "cov_rows": cov_rows,
            "cov_unmapped": cov_unmapped,
            "cc": len(cov),
        }
        (detail_dir / f"{entry['k']}.json").write_text(
            json.dumps(detail, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # ---------------------------------------------------------- 목록 정렬
    status_rank = {"판매중": 0, "판매중지": 1, "": 2}

    def sort_key(p):
        return (status_rank.get(p["st"], 2), "" if p["d"] else "0000", p["n"])

    for cid, rows in list_out.items():
        rows.sort(key=lambda p: (status_rank.get(p["st"], 2), -(len(p["d"]) and int(p["d"].replace("-", "") or 0)), p["in"], p["n"]))

    # ---------------------------------------------------------- 카테고리 메타
    cats_meta = []
    for c in cats_raw:
        cid = c["id"]
        if cid in SECTION_MERGE:
            # 접힌 카드: 카드로는 그리지 않고, 3대 진단비 안의 구획 필터로만 쓴다.
            sc = sec_counts[cid]
            insurers = Counter(p["in"] for p in list_out.get(SECTION_MERGE[cid], []) if p.get("sec") == cid)
            cats_meta.append({
                "id": cid, "name": c["name"], "short": c.get("short") or c["name"],
                "description": c.get("description") or "",
                "products": sc["products"], "versions": sc["versions"],
                "docs": len(sec_docs[cid]), "doc_basis": "고유 원문 문서",
                "insurer_count": len(sc["insurers"]),
                "insurers": [{"name": k, "products": v} for k, v in insurers.most_common()],
                "subcategories": [
                    {"name": s.get("name"), "clause": s.get("key_clause") or "",
                     "topics": [d.get("topic") for d in (s.get("major_disputes") or [])[:2]]}
                    for s in (c.get("subcategories") or [])
                ],
                "hidden": True, "merged_into": SECTION_MERGE[cid],
                "scope": SECTION_NAME[cid],
                "samples": _top(sec_samples[cid], 8, lambda x: (x["insurer_id"], x["name"])),
                "doc_samples": _top(sec_docsamples[cid], 8, lambda x: (x["insurer"], x["title"])),
            })
            continue
        cc = cat_counts[cid]
        insurers = Counter(p["in"] for p in list_out.get(cid, []))
        card = {
            "id": cid, "name": c["name"], "short": c.get("short") or c["name"],
            "description": c.get("description") or "",
            "products": cc["products"], "versions": cc["versions"],
            "docs": len(cat_docs[cid]), "doc_basis": "고유 원문 문서",
            "insurer_count": len(cc["insurers"]),
            "insurers": [{"name": k, "products": v} for k, v in insurers.most_common()],
            "subcategories": [
                {"name": s.get("name"), "clause": s.get("key_clause") or "",
                 "topics": [d.get("topic") for d in (s.get("major_disputes") or [])[:2]]}
                for s in (c.get("subcategories") or [])
            ],
            "samples": _top(cat_samples[cid], 8, lambda x: (x["insurer_id"], x["name"])),
            "doc_samples": _top(cat_docsamples[cid], 8, lambda x: (x["insurer"], x["title"])),
        }
        if cid in MERGED_SCOPE:
            card["scope"] = MERGED_SCOPE[cid]
            card["sections"] = [
                {"id": sid, "name": SECTION_NAME[sid],
                 "products": sec_counts[sid]["products"], "docs": len(sec_docs[sid]),
                 "insurer_count": len(sec_counts[sid]["insurers"]),
                 "samples": _top(sec_samples[sid], 8, lambda x: (x["insurer_id"], x["name"])),
                 "doc_samples": _top(sec_docsamples[sid], 8, lambda x: (x["insurer"], x["title"]))}
                for sid in ("cancer", "brain_heart", "critical_illness")
                if sec_counts[sid]["products"]
            ]
        cats_meta.append(card)

    visible_cats = [c for c in cats_meta if not c.get("hidden")]
    other = list_out.get("other", [])
    meta = {
        "schema": "letsinsu.site.v3",
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "counts": {
            "categories": len(visible_cats),
            "categories_all": len(cats_meta),
            "categories_merged": sorted(c["id"] for c in cats_meta if c.get("hidden")),
            "products": len(products_out),
            "categorized": len(products_out) - len(other),
            "versions": sum(p["v"] for p in products_out),
            # 수집 통계(stats)는 문서 색인보다 늦게 갱신될 수 있어, 화면 숫자는 색인 원본 건수를 기준으로 한다.
            "documents": len(load(DATA / "insu_document_index.json", {}).get("documents", []))
                         or stats.get("documents", {}).get("documents", 0),
            "indexed_docs": len(docs),
            "insurers": len({p["i"] for p in products_out}),
            "providers": len(providers),
            "association_items": (assoc.get("counts") or {}).get("items", 0),
        },
        "categories": cats_meta,
        "other_count": len(other),
        "insurers": [],
        "latest_news": sorted(
            assoc.get("items") or [],
            key=lambda x: (x.get("published_at") or ""), reverse=True)[:12],
        "sources": index.get("sources") or [],
    }
    featured = []
    seen_ins = set()
    for p in sorted(products_out, key=lambda x: (x["st"] != "판매중", x["d"] or ""), reverse=False):
        pass
    for p in sorted([x for x in products_out if x["st"] == "판매중" and x["c"] != "other" and (x["d"] or "") <= date.today().isoformat()],
                    key=lambda x: (x["d"] or "", x["v"]), reverse=True):
        if p["i"] in seen_ins:
            continue
        seen_ins.add(p["i"])
        featured.append(p)
        if len(featured) >= 8:
            break
    meta["featured"] = featured

    ins_counter = Counter((p["i"], p["in"]) for p in products_out)
    # 시 심볼(정사각 마크)과 로고(가로형)를 함께 내보낸다 — 작은 자리(칩·목록·표)는 심볼,
    # 넓은 자리(상세·비교 헤더)는 로고를 쓴다(LDS v5 §9.1 · §18).
    brand_meta = {x["id"]: x for x in load(ROOT / "assets" / "logos" / "manifest.json", {}).get("logos", [])}
    meta["insurers"] = [
        {"id": i, "name": n, "products": c,
         "symbol": (brand_meta.get(i) or {}).get("symbol") or "",
         "symbol_shape": (brand_meta.get(i) or {}).get("symbol_shape") or "mark",
         "logo": (brand_meta.get(i) or {}).get("logo") or (logos.get(i) or {}).get("file") or "",
         "homepage": (providers.get(i) or {}).get("official_url") or ""}
        for (i, n), c in ins_counter.most_common()
    ]

    # 이름 → 브랜드 해석표. 공시 비교(보험다모아·협회)는 보험사를 **이름 문자열**로만 준다.
    # 32개 카탈로그 + 공시에만 나오는 브랜드(카카오페이손해보험 등)를 한 표에 모아, 화면이
    # 이름만으로도 [심볼 + 텍스트]를 그릴 수 있게 한다(§18).
    brands = []
    for bid, b in brand_meta.items():
        brands.append({"id": bid, "name": b.get("insurer") or "",
                       "aliases": [b.get("insurer") or ""],
                       "symbol": b.get("symbol") or "", "logo": b.get("logo") or "",
                       "symbol_shape": b.get("symbol_shape") or "mark"})
    for x in load(ROOT / "assets" / "brands" / "manifest.json", {}).get("brands", []):
        if x["id"] == "kyobo-lifeplanet":   # insurer-033 으로 등록됨(2026-12-24) — 같은 회사를 두 번 싣지 않는다
            continue
        brands.append({"id": x["id"], "name": x.get("name") or "",
                       "aliases": x.get("aliases") or [x.get("name") or ""],
                       "symbol": x.get("symbol") or "", "logo": x.get("logo") or "",
                       "symbol_shape": x.get("symbol_shape") or "mark"})
    # 표기 흔들림 — 공시 원문이 쓰는 줄임말·법인명을 같은 브랜드로 묶는다
    alias_groups = {
        "insurer-003": ["DB손보"], "insurer-004": ["KB손보"], "insurer-006": ["한화손보"],
        "insurer-007": ["롯데손보"], "insurer-010": ["농협손보", "농협손해보험"],
        "insurer-012": ["하나손보"], "insurer-016": ["NH농협생명"],
        "insurer-025": ["신한라이프생명"], "insurer-032": ["BNP파리바카디프생명"],
        "insurer-033": ["교보라이프플래닛", "라이프플래닛"],
        "insurer-030": ["라이나손해보험"],   # 라이나손해보험은 처브그룹 계열 — 같은 마크를 쓴다
    }
    for row in brands:
        row["aliases"] = sorted(set([row["name"]] + (row.get("aliases") or []) + alias_groups.get(row["id"], [])))
    (OUT / "insurer_brands.json").write_text(
        json.dumps({"schema": "letsinsu.insurer_brands.v1",
                    "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "brands": brands}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "list").mkdir(parents=True, exist_ok=True)
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (OUT / "cats.json").write_text(json.dumps(cats_meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for cid, rows in list_out.items():
        (OUT / "list" / f"{cid}.json").write_text(
            json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        for merged_id, target in SECTION_MERGE.items():
            if target != cid:
                continue
            # 접기 전 링크(products.html?c=cancer 등)가 깨지지 않도록 구획별 목록을 함께 둔다.
            (OUT / "list" / f"{merged_id}.json").write_text(
                json.dumps([p for p in rows if p.get("sec") == merged_id],
                           ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    all_rows = sorted(products_out, key=lambda p: (status_rank.get(p["st"], 2), p["in"], p["n"]))
    (OUT / "list" / "all.json").write_text(
        json.dumps(all_rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # ---------------------------------------------------------- 비교공시 실수치(보험다모아·협회)
    cmp_public = build_compare_public()
    if cmp_public:
        (OUT / "compare-public.json").write_text(
            json.dumps(cmp_public, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"비교공시: 보험다모아 {len(cmp_public['categories'])}개 상품군 · "
              f"저축성 {len(cmp_public['saving'])}행 · 연금 {len(cmp_public['pension'])}행 · "
              f"보장성 {len(cmp_public['assurance'])}행")

    # ---------------------------------------------------------- 보장 비교 통계
    # 같은 보종·같은 표준 담보·같은 단위(총액/일당/회당) 안에서 분포를 만들어 두면
    # 화면은 자기 값의 위치만 계산하면 된다(상위 몇 %, 동종 평균 대비 몇 %).
    cov_dir = OUT / "cov"
    cov_dir.mkdir(parents=True, exist_ok=True)
    cov_meta = {}

    def cov_payload(keys):
        payload = {}
        for key, units in keys.items():
            row = {}
            for unit, vals in units.items():
                vals = sorted(vals)
                if len(vals) < 3:
                    continue
                n = len(vals)
                row[unit] = {
                    "n": n,
                    "v": vals,
                    "mean": int(sum(vals) / n),
                    "med": vals[n // 2],
                    "max": vals[-1],
                }
            if row:
                payload[key] = row
        return payload

    for cid, keys in cov_stats.items():
        payload = cov_payload(keys)
        if payload:
            (cov_dir / f"{cid}.json").write_text(
                json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            cov_meta[cid] = {k: {u: v["n"] for u, v in uu.items()} for k, uu in payload.items()}
    # 접힌 구획(암·뇌심장)의 동종 분포도 따로 남긴다 — 접기 전 링크의 비교 화면이 그대로 WORK한다.
    for sid, keys in sec_cov_stats.items():
        payload = cov_payload(keys)
        if payload:
            (cov_dir / f"{sid}.json").write_text(
                json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            cov_meta.setdefault(sid, {k: {u: v["n"] for u, v in uu.items()} for k, uu in payload.items()})
    (cov_dir / "meta.json").write_text(
        json.dumps({"schema": "letsinsu.covstats.v1",
                    "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "families": taxo.families,
                    "items": [{"key": it["key"], "label": it["label"], "family": it["family"], "unit": it["unit"]}
                              for it in taxo.items],
                    "coverage": cov_meta},
                   ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # ---------------------------------------------------------- 가입일별 약관의 보종 표시
    # terms.html이 보험사 카탈로그(version)를 보종(14)으로 걸러 볼 수 있게
    # 상품명 → 보종 id 표를 보험사별 파일로 둔다. 원 카탈로그는 수집기가 다시 쓰므로 건드리지 않는다.
    terms_dir = DATA / "terms"
    tc_dir = OUT / "terms-cats"
    tc_dir.mkdir(parents=True, exist_ok=True)
    tc_updated = datetime.now(timezone.utc).isoformat(timespec="seconds")
    tc_total = 0
    for f in sorted(terms_dir.glob("insurer-*.json")):
        cat = load(f, {})
        iid = cat.get("insurer_id") or f.stem
        mapping = {}
        for v in cat.get("versions") or []:
            nm = v.get("product_name") or ""
            if not nm or nm in mapping:
                continue
            c = classify(nm, "", "", cat.get("insurer") or "")
            if c:
                mapping[nm] = c
        (tc_dir / f"{iid}.json").write_text(
            json.dumps({"insurer": cat.get("insurer") or "", "updated_at": tc_updated, "map": mapping},
                       ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tc_total += len(mapping)

    print(f"상품 {len(products_out)} · 분류 {len(products_out) - len(other)} · 기타 {len(other)}")
    print(f"약관 보종 표 {tc_total:,}개 상품명 (terms-cats/{len(list(tc_dir.glob('*.json')))}개 보험사)")
    for c in visible_cats:
        print(f"  {c['name']:<28} 상품 {c['products']:>5} · 보험사 {c['insurer_count']:>2} · 판매기간 {c['versions']:>6} · 원문 {c['docs']:>5}")
    print(f"가입연령 직전 값 유지: {kept_age:,}건")
    print("출력:", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
