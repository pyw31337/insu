#!/usr/bin/env python3
"""상품 비교 스펙 추출기 — 상품요약서·사업방법서 원문에서 가입연령·납입기간·보험기간·
갱신주기·감액/면책 문구를 뽑아 `data/insu/document_specs.json` 에 남긴다.

왜 필요한가
- 기존 `build_site_v3.py` 의 `age_range()` 는 문서 텍스트를 한 줄로 뭉갠 뒤 '가입나이' 뒤
  650자에서 `N세~M세` 를 찾았다. PDF 표는 열 순서대로 추출되어 `0 세 세 ~ (Y-10) 세 세` 처럼
  값과 단위가 흩어져서, 원문에 가입나이가 있어도 절반 이상을 놓쳤다(2026-12-08 실측: 요약서
  766건 중 가입나이 키워드 696건, 실제 추출 180개 상품).
- 여기서는 ① PDF 단어 좌표로 표의 '가입나이' 열만 골라 읽고(column-aware),
  ② 그것이 비면 문서 창(window) 방식으로, ③ 그것도 비면 기존 텍스트로 읽는다.
- 값은 전부 원문에서 읽은 것만 남기고, 못 읽으면 비운다(RULE #75). 각 값에는 근거 문구를 붙인다.

사용
    python3 scripts/insu/extract_specs.py                 # 색인 전체(요약서·사업방법서)
    python3 scripts/insu/extract_specs.py --kinds product_summary --limit 50
    python3 scripts/insu/extract_specs.py --product-kpi   # 추출률 요약만 출력
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
INDEX = DATA / "insu_document_index.json"
TEXT_DIR = DATA / "insu" / "document_text"
RAW_DIR = DATA / "insu" / "raw_documents"
OUT = DATA / "insu" / "document_specs.json"

AGE_KW = re.compile(r"가입\s*(?:나이|연령|자격)|피보험자\s*가입\s*나이")
AGE_HEADER = re.compile(r"가입\s*나이|가입\s*연령|피보험자\s*가입나이")
# N세 ~ M세 (물결·붙임표·'부터' 모두). '만'·'최저'·'최고' 수식 허용
PAIR = re.compile(r"(\d{1,3})\s*세\s*(?:이상|부터)?\s*[~～\-∼—–]\s*(?:최고|만)?\s*(\d{1,3})\s*세")
PAIR_PLAIN = re.compile(r"(\d{1,3})\s*[~～\-∼—–]\s*(\d{1,3})\s*세")
BAD_AGE = re.compile(r"연금\s*개시|개시\s*나이|연금개시나이|보증\s*개시|지급\s*개시|재가입|전환\s*시")

PAY_RE = re.compile(r"(전기납|일시납|일시\s*납|\d{1,2}\s*년\s*납|\d{1,2}\s*회\s*납|\d{1,2}\s*년납)")
TERM_RE = re.compile(r"(종신|(\d{1,2})\s*년\s*만기|(\d{1,2})\s*세\s*만기|(\d{1,2})\s*년|1\s*년)")
RENEW_RE = re.compile(r"(\d{1,2})\s*년\s*(?:마다|주기|단위)?\s*(?:갱신|재가입)|갱신형|비갱신")

CAVEAT_KEYS = ("감액", "면책", "지급하지 않", "지급하지않", "보장하지 않", "보장하지않",
               "대기기간", "면책기간", "감액기간")


def load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


# ---------------------------------------------------------------- PDF rows / columns
def page_words(page):
    try:
        return page.get_text("words")
    except Exception:  # noqa: BLE001
        return []


def page_rows(page, bucket: float = 3.5) -> list[str]:
    """단어 좌표를 y 로 묶어 읽기 순서(행)로 되돌린다."""
    rows: dict[int, list] = defaultdict(list)
    for w in page_words(page):
        if w[4].strip():
            rows[round(w[1] / bucket)].append(w)
    return [" ".join(x[4] for x in sorted(rows[k], key=lambda w: w[0])) for k in sorted(rows)]


def column_cells(page) -> list[str]:
    """'가입나이' 머리글 아래 같은 x 구간의 셀 값만 모아 돌려준다."""
    words = [w for w in page_words(page) if w[4].strip()]
    heads = [w for w in words if AGE_HEADER.search(w[4].replace(" ", ""))
             or AGE_HEADER.search(w[4])]
    cells: list[str] = []
    for h in heads:
        x0, x1, ytop = h[0], h[2], h[3]
        if x1 - x0 < 8:  # 한 글자짜리 조각은 열로 보기 어렵다
            continue
        got = []
        for w in words:
            if w[3] < ytop - 2:  # 머리글 위쪽(이전 표) 제외
                continue
            cx = (w[0] + w[2]) / 2
            if x0 - 28 <= cx <= x1 + 28:
                got.append((round(w[1]), round(w[0]), w[4]))
        got.sort()
        line = " ".join(t for _, _, t in got)
        if line:
            cells.append(line)
    return cells


def compact(s: str) -> str:
    s = (s or "").replace("\u00a0", " ")
    s = re.sub(r"\([^)]*\)", " ", s)      # (가입나이+20세) 같은 수식 제거
    s = re.sub(r"세(\s*세)+", "세", s)     # 이중 추출된 단위 정리
    s = re.sub(r"년(\s*년)+", "년", s)
    s = re.sub(r"\s+", " ", s)
    return s


def combine_pairs(pairs: list[tuple[int, int]]) -> list[int] | None:
    """여러 나이 범위를 상품의 '가입연령' 하나로 정리한다.

    표에는 최초계약·갱신계약(재가입) 나이가 함께 적히는 경우가 많다(예: 30~65, 재가입 91~99).
    가장 낮은 시작나이를 기준으로 ±15세 안에서 시작하는 행만 상한 후보로 본다.
    """
    if not pairs:
        return None
    lo = min(p[0] for p in pairs)
    his = [p[1] for p in pairs if p[0] <= lo + 5]
    if not his:
        return None
    hi = max(his)
    if hi <= lo:
        return None
    return [lo, hi]


def age_pairs(text: str) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for chunk in re.split(r"(?<=[.다])\s+|\n+", compact(text)):
        if BAD_AGE.search(chunk):
            chunk = BAD_AGE.split(chunk)[0]
        # '최초계약 30~65 / 갱신계약 40~90' 처럼 갱신 나이가 따로 적히면 최초계약 구간만 본다
        if "갱신계약" in chunk and "최초계약" in chunk:
            chunk = chunk.split("갱신계약")[0]
        for a, b in PAIR.findall(chunk):
            try:
                lo, hi = int(a), int(b)
            except ValueError:
                continue
            if 0 <= lo < hi <= 110 and hi - lo >= 2:
                out.append((lo, hi))
        if not out:
            for a, b in PAIR_PLAIN.findall(chunk):
                lo, hi = int(a), int(b)
                if 0 <= lo < hi <= 110 and hi - lo >= 2:
                    out.append((lo, hi))
    return out


def age_from_rows(rows: list[str]) -> tuple[list[int] | None, str]:
    pairs: list[tuple[int, int]] = []
    evid = ""
    for i, line in enumerate(rows):
        if not AGE_KW.search(line) and not re.search(r"가입\s*나이", line):
            continue
        for nxt in rows[i:i + 16]:
            got = age_pairs(nxt)
            if got:
                pairs.extend(got)
                evid = evid or nxt.strip()
    if not pairs:
        return None, ""
    return combine_pairs(pairs), evid


def age_from_text(text: str) -> tuple[list[int] | None, str]:
    pairs: list[tuple[int, int]] = []
    evid = ""
    for m in AGE_KW.finditer(text):
        seg = text[m.start(): m.start() + 600]
        got = age_pairs(seg)
        if got:
            pairs.extend(got)
            evid = evid or re.sub(r"\s+", " ", seg[:110]).strip()
    if not pairs:
        return None, ""
    return combine_pairs(pairs), evid


# 범위(N세~M세) 표기가 아닌 가입나이 문장
AGE_FREE = re.compile(r"가입\s*(?:나이|연령)\s*[:：]?\s*(?:에\s*)?제한\s*(?:은\s*)?없")
AGE_PET = re.compile(r"(?:반려견|반려묘|반려동물|가입동물)[^.]{0,30}?가입\s*(?:나이|연령)[^.]{0,20}?만\s*(\d{1,2})\s*세\s*까지")
AGE_FORMULA = re.compile(r"만?\s*(\d{1,2})\s*세\s*[~～\-∼]\s*min\s*\[[^\]]*?(\d{2,3})\s*\]\s*세")
AGE_MINMAX = re.compile(r"가입\s*최저\s*나이\s*[:：]?\s*만?\s*(\d{1,2})\s*세[\s\S]{0,40}?가입\s*최고\s*나이([\s\S]{0,420})")
AGE_OPEN = re.compile(r"만\s*(\d{1,2})\s*세\s*[~～∼][^세]{0,60}?\(\s*\d{2,3}\s*-\s*보험\s*기간\s*\)")
NOT_IN_DOC = "문서에 기재 없음"


def age_phrases(text: str) -> tuple[list[int] | None, str, str]:
    """(나이, 설명, 근거 문장). 상한이 없으면 [하한, 0] — 화면은 'N세 이상'으로 쓴다."""
    def ev(m) -> str:
        return re.sub(r"\s+", " ", text[max(0, m.start() - 20): m.end() + 10]).strip()[:110]
    m = AGE_FORMULA.search(text)
    if m and int(m.group(1)) < int(m.group(2)) <= 110:
        return [int(m.group(1)), int(m.group(2))], "", ev(m)
    m = AGE_MINMAX.search(text)
    if m:
        # '90세만기' 같은 보험기간 열은 나이가 아니다. 다음 항목(글머리)이 나오면 멈춘다
        body = re.split(r"\n\s*(?:[가-하]|\d{1,2})\s*[.)]", m.group(2))[0]
        ups = [int(x) for x in re.findall(r"(\d{2,3})\s*세(?!\s*만기)", body)]
        ups = [x for x in ups if int(m.group(1)) < x <= 100]
        if ups:
            return [int(m.group(1)), max(ups)], "", ev(m)
    m = AGE_PET.search(text)
    if m:
        return None, f"반려동물 만 {int(m.group(1))}세까지", ev(m)
    m = AGE_FREE.search(text)
    if m:
        return None, "제한 없음", ev(m)
    m = AGE_OPEN.search(text)
    if m:
        return [int(m.group(1)), 0], "상한은 보험기간에 따라 다름", ev(m)
    # 가입나이 항목 자체가 없는 문서(자동차·재물·단체 등)와 '있는데 못 읽은' 문서를 구분한다
    if len(text) > 800 and not re.search(r"(?:가\s*입\s*(?:나\s*이|연\s*령)|보\s*험\s*나\s*이)[\s\S]{0,160}?\d+\s*세|\d+\s*세[\s\S]{0,40}?가\s*입\s*(?:이\s*)?(?:가능|할\s*수)", text):
        return None, NOT_IN_DOC, ""
    return None, "", ""


def renew_from_name(name: str) -> str:
    """상품명이 스스로 밝힌 갱신 구분. 요약서 본문은 다른 종목 설명이 섞여 틀릴 수 있다."""
    has_non = "비갱신" in name
    has_yes = bool(re.search(r"(?<!비)갱신형", name))
    return "비갱신형" if has_non and not has_yes else "갱신형" if has_yes and not has_non else ""


def age_from_pdf(path: Path) -> tuple[list[int] | None, str, str]:
    try:
        import pymupdf  # noqa: PLC0415
    except Exception:  # noqa: BLE001
        try:
            import fitz as pymupdf  # type: ignore # noqa: PLC0415
        except Exception:  # noqa: BLE001
            return None, "", ""
    try:
        doc = pymupdf.open(str(path))
    except Exception:  # noqa: BLE001
        return None, "", ""
    try:
        # 1) 열 인식: '가입나이' 열만 읽는다
        for pno in range(min(len(doc), 14)):
            page = doc[pno]
            cells = column_cells(page)
            if not cells:
                continue
            pairs: list[tuple[int, int]] = []
            for cell in cells:
                pairs.extend(age_pairs(cell))
            if pairs:
                ev = cells[0][:110]
                return combine_pairs(pairs), ev, "column"
        # 2) 행 창: 키워드 뒤 16행
        for pno in range(min(len(doc), 14)):
            got = age_from_rows(page_rows(doc[pno]))
            if got[0]:
                return got[0], got[1][:110], "rows"
    finally:
        try:
            doc.close()
        except Exception:  # noqa: BLE001
            pass
    return None, "", ""


# ---------------------------------------------------------------- 기타 스펙
def spec_from_rows(rows: list[str]) -> dict:
    pay, term, renew = [], [], ""
    for i, line in enumerate(rows):
        # 납입기간: "10 년납", "전기납", "일시납" 처럼 표기 자체로 판별되는 토큰
        for m in re.finditer(r"(\d{1,2}\s*년\s*납|전기납|일시\s*납|\d{1,2}\s*회\s*납)", line):
            v = re.sub(r"\s+", "", m.group(1))
            if v and v not in pay and len(pay) < 6:
                pay.append(v)
        if "납입기간" in line.replace(" ", ""):
            for m in re.finditer(r"(\d{1,2})\s*년(?!\s*만기|\s*납)", line):
                v = f"{int(m.group(1))}년납"
                if 1 <= int(m.group(1)) <= 40 and v not in pay and len(pay) < 6:
                    pay.append(v)
        if "보험기간" in line or "만기" in line:
            if "종신" in line and "종신" not in term:
                term.append("종신")
            for m in re.finditer(r"(\d{2,3})\s*세\s*만기", line):
                v = f"{int(m.group(1))}세 만기"
                if 20 <= int(m.group(1)) <= 120 and v not in term:
                    term.append(v)
            for m in re.finditer(r"(\d{1,2})\s*년\s*(?:만기|짜리)", line):
                v = f"{int(m.group(1))}년 만기"
                if 1 <= int(m.group(1)) <= 50 and v not in term:
                    term.append(v)
        if "보험기간" in line.replace(" ", ""):
            for m in re.finditer(r"(\d{1,2})\s*년(?!\s*납)", line.split("납입")[0]):
                v = f"{int(m.group(1))}년"
                if 1 <= int(m.group(1)) <= 50 and v not in term and f"{int(m.group(1))}년 만기" not in term:
                    term.append(v)
        if not renew and RENEW_RE.search(line):
            m = RENEW_RE.search(line)
            renew = re.sub(r"\s+", "", m.group(0))
        if len(pay) >= 6 and len(term) >= 6 and renew:
            break
    return {"pay": pay[:6], "term": list(dict.fromkeys(term))[:6], "renew": renew}


def caveat_for(text: str) -> tuple[str, str]:
    """감액·면책·대기기간 문장 하나. (문장, 근거키워드)

    표 조각·각주처럼 문장이 아닌 토막("자)(10일면책)(연간1회한)")을 걸러내려면
    "지급"·비율·기간이 함께 있어야 문장으로 본다.
    """
    if not text:
        return "", ""
    text = text.replace("\x00", " ")
    best = ("", 0)
    for sentence in re.split(r"(?<=[.다])\s+|\n+", text):
        sentence = re.sub(r"\s+", " ", sentence).strip()
        if not (35 <= len(sentence) <= 300):
            continue
        if sentence.count("(") != sentence.count(")"):
            continue
        has_amount = bool(re.search(r"\d+\s*%|\d+\s*(?:일|개월|년)", sentence))
        has_effect = any(k in sentence for k in ("지급하지 않", "지급하지않", "보장하지 않", "감액", "면책", "대기기간", "감액기간"))
        if not (has_amount and has_effect):
            continue
        if not any(k in sentence for k in ("경우", "기간", "때", "지급")):
            continue
        if sentence.endswith((",", "(", "·", "ㆍ")) or sentence.startswith((")", ",")):
            continue
        if not re.search(r"(?:니다|습니다|다|요|음|함)[.。]?$", sentence) and "경우" not in sentence:
            continue
        score = 0
        if re.search(r"\d+\s*%", sentence):
            score += 3
        if re.search(r"\d+\s*(?:일|개월|년)", sentence):
            score += 2
        if "감액" in sentence:
            score += 2
        if "면책" in sentence:
            score += 1
        if 60 <= len(sentence) <= 180:
            score += 1
        if score > best[1]:
            best = (sentence, score)
    return (best[0], "scored") if best[0] else ("", "")


def excerpt_for(text: str, limit: int = 620) -> str:
    """상품 상세에 보일 요약 — 표지·안내문을 건너뛰고 '특징·Q&A'부터 읽는다."""
    if not text:
        return ""
    body = text
    marks = [
        r"◆\s*상품(?:의)?\s*특이사항", r"▶\s*상품(?:의)?\s*특이사항", r"◈\s*상품(?:의)?\s*특이사항",
        r"상품(?:의)?\s*특징(?:\s*및\s*주요\s*내용)?", r"Q\s*[).:：]\s*이\s*상품", r"Q\s*[).:：]", r"상품\s*개요", r"이\s*상품은",
        r"\[\s*상품의\s*주요\s*내용\s*\]", r"■\s*상품(?:의)?\s*특이사항",
    ]
    _q = re.search(r"어떤 상품입니까\?\s*", body[:6000])
    if _q:
        body = body[_q.end():]
    best = None
    for pat in marks:
        m = re.search(pat, body)
        if m and m.start() < 6000 and (best is None or m.start() < best):
            best = m.start()
    if best:
        body = body[best:]
    else:
        _m = re.search(r"(?:이 상품은|본 상품은|이 보험은|본 보험은)[\s\S]{20,}", body[:8000])
        if _m:
            body = body[_m.start():]
    body = re.sub(r"[ \t]+", " ", body)
    body = re.sub(r"\s*\n\s*", " ", body)
    body = re.sub(r"\s{2,}", " ", body).strip()
    body = re.sub(r"^(?:◆|▶|■|◈)?\s*상품(?:의)?\s*(?:특이사항|특징(?:\s*및\s*주요\s*내용)?|개요)\s*", "", body)
    body = re.sub(r"(되어|입고|받고|하고|되며|이며)그", r"\1 그", body)
    if len(body) <= limit:
        return body
    cut = body[:limit]
    for mark in (". ", "다. ", "? ", "요. "):
        idx = cut.rfind(mark)
        if idx > limit * 0.5:
            return cut[: idx + len(mark)].strip()
    for _mark in ("다. ", ". ", "요. ", ", ", " "):
        _idx = cut.rfind(_mark)
        if _idx > limit * 0.55:
            return cut[:_idx + len(_mark)].strip().rstrip(",") + "…"
    return cut.strip() + "…"


def read_doc(d: dict) -> dict | None:
    """문서 하나의 스펙을 읽는다(프로세스 풀에서 실행)."""
    sha = d.get("sha256")
    if not sha:
        return None
    row = {"doc_kind": d.get("doc_kind"), "insurer_id": d.get("insurer_id"),
           "product_name": d.get("product_name"), "sale_start": d.get("sale_start")}
    raw = RAW_DIR / f"{sha}.bin"
    age, ev, method = (None, "", "")
    if raw.exists():
        age, ev, method = age_from_pdf(raw)
    text = ""
    try:
        text = (TEXT_DIR / f"{sha}.txt").read_text(encoding="utf-8", errors="ignore")
    except Exception:  # noqa: BLE001
        text = ""
    if not age and text:
        age, ev = age_from_text(text)
        method = "text" if age else ""
    note = ""
    if not age and text:
        age, note, ev2 = age_phrases(text)
        if age or note:
            ev, method = ev2, "phrase"
    rows: list[str] = []
    if raw.exists():
        try:
            import pymupdf  # noqa: PLC0415
            try:
                doc = pymupdf.open(str(raw))
            except Exception:  # noqa: BLE001
                import fitz as pymupdf  # type: ignore # noqa: PLC0415
                doc = pymupdf.open(str(raw))
            for pno in range(min(len(doc), 6)):
                rows.extend(page_rows(doc[pno]))
            doc.close()
        except Exception:  # noqa: BLE001
            rows = []
    if not rows and text:
        rows = text.splitlines()
    extra = spec_from_rows(rows)
    caveat, _ = caveat_for(text)
    if not caveat and rows:
        caveat, _ = caveat_for("\n".join(rows))
    row.update({
        "age": age, "age_note": note, "age_ev": ev, "age_method": method,
        "pay": extra["pay"], "term": extra["term"], "renew": extra["renew"],
        "caveat": caveat, "excerpt": excerpt_for(text or "\n".join(rows)),
    })
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kinds", default="product_summary,business_method",
                    help="쉼표 구분 문서종류(기본: 요약서·사업방법서)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--product-kpi", action="store_true", help="추출률 요약만 출력하고 끝낸다")
    ap.add_argument("--refresh", action="store_true", help="이미 추출한 문서도 다시 계산한다")
    args = ap.parse_args()
    kinds = {k.strip() for k in args.kinds.split(",") if k.strip()}

    index = load(INDEX, {})
    docs = [d for d in index.get("documents") or [] if not d.get("low_value")]
    if kinds:
        docs = [d for d in docs if d.get("doc_kind") in kinds]
    if args.limit:
        docs = docs[: args.limit]
    prev = load(Path(args.out), {}).get("documents") or {}

    out: dict[str, dict] = dict(prev)
    stat = Counter()
    todo = [d for d in docs if args.refresh or (d.get("sha256") not in prev)]
    if args.limit:
        todo = todo[: args.limit]
    docs = todo
    print(f"대상 {len(docs):,}건 (이미 추출 {len(prev):,}건은 유지)", flush=True)
    with ProcessPoolExecutor() as ex:
        rows_out = list(ex.map(read_doc, docs, chunksize=32))
    for n, (d, row) in enumerate(zip(docs, rows_out), 1):
        if row is None:
            continue
        sha, age = d["sha256"], row["age"]
        old = prev.get(sha) or {}
        for _k in ("age", "pay", "term", "renew", "caveat", "excerpt"):
            if not row.get(_k) and old.get(_k):
                row[_k] = old[_k]
        if row.get("age") and row["age"][1]:
            row["age_note"] = ""
        if row.get("age") == old.get("age") and old.get("age_ev"):
            row["age_ev"], row["age_method"] = old.get("age_ev", ""), old.get("age_method", "")
        out[sha] = row
        if age:
            stat["age"] += 1
        for k in ("pay", "term", "caveat"):
            if row[k]:
                stat[k] += 1
        if n % 100 == 0:
            print(f"  {n}/{len(docs)} … 가입연령 {stat['age']}", flush=True)

    payload = {
        "schema": "letsinsu.document_specs.v1",
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "documents": out,
    }
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                             encoding="utf-8")
    total = len(out)
    print(f"스펙 추출 {total}건 · 가입연령 {stat['age']} ({stat['age'] / max(total, 1) * 100:.1f}%) · "
          f"납입 {stat['pay']} · 기간 {stat['term']} · 감액/면책 {stat['caveat']}")
    if args.product_kpi:
        # 상품 단위로도 세어 본다(그룹 대표 문서 기준은 build_site_v3 이 한다)
        by_prod = defaultdict(list)
        for sha, row in out.items():
            by_prod[(row.get("insurer_id"), (row.get("product_name") or "").strip())].append(row)
        age_ok = sum(1 for v in by_prod.values() if any(x.get("age") for x in v))
        print(f"상품(이름 기준) {len(by_prod)} · 가입연령 있는 상품 {age_ok} "
              f"({age_ok / max(len(by_prod), 1) * 100:.1f}%)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
