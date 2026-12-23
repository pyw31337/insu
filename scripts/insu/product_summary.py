#!/usr/bin/env python3
"""상품요약서 구조화 — 원문 PDF 조판을 읽어 '요약본'을 만든다 (렛츠인슈, 2026-12-18).

왜 필요한가
- 기존 `상품 요약`은 `pdftotext` 텍스트를 620자에서 자른 발췌였다. 표 열이 한 줄로
  뭉개져("개 인 용 群 KB개인용 개인소유...") 긁어온 덤프처럼 보였고, '전문 보기'도
  이미 잘린 620자만 펼쳤다. 감액·면책 문구는 문장 중간에서 끊긴 조각이 나왔다.
- 여기서는 PDF 단어 좌표를 읽어 ① 표(table)는 셀 단위로 되살리고 ② 본문은 문단으로
  잇고 ③ 요약서의 장(章) 구조(가입자격·보장·면책·감액·유의)로 나눠 필드로 뽑는다.

원칙
- 원문에 있는 말만 옮긴다(요약·재작성 금지, RULE #75). 없는 값은 비운다.
- 문장은 완결된 것만 쓴다. 조각("아니한 경우에는 …")·표 잔해는 버린다.
- 문서 단위 결과는 sha256 으로 캐시한다 — 새 문서만 다시 계산한다.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from text_layout import normalize as _typo
except Exception:  # noqa: BLE001
    def _typo(t):
        return t

# ---------------------------------------------------------------- 기본 정리
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_SPACES = re.compile(r"[ \t\u00a0\u2002-\u200b]+")
_PUNCT_TIGHT = re.compile(r"\s+([,.)\]}·:;%])")
_PAREN_OPEN = re.compile(r"([(\[])\s+")
_MULTI_DOT = re.compile(r"\.{2,}")

ENGAGE = set("로 는 은 을 를 의 에 와 과 도 만 며 고 서 다 요 나 지 게 든".split())
ENGAGE2 = ("까지", "부터", "에서", "에게", "으로", "처럼", "보다", "마다", "조차",
           "밖에", "이나", "라도", "여야", "해야", "한다", "된다", "있다", "없다",
           "이며", "이고", "하며", "되고", "되어", "합니", "됩니", "입니", "습니")

BULLET_CHARS = "□■◆●○◎▶▷◈◇★☆※＊"
BULLET_RE = re.compile(
    rf"^\s*([{BULLET_CHARS}]|[ㅇ◦•·*]\s?|[-–—]\s|[①-⑳]|\d{{1,2}}[).]\s|Q\s?\d*\s?[.:：]|A\s?[.:：])\s*")


def clean(s: str) -> str:
    s = _CTRL.sub(" ", s or "")
    s = s.replace("\u00ad", "")
    s = _SPACES.sub(" ", s)
    s = _PUNCT_TIGHT.sub(r"\1", s)
    s = _PAREN_OPEN.sub(r"\1", s)
    s = _MULTI_DOT.sub("…", s)
    return s.strip()


_NUM_SPLIT = re.compile(r"(?<=\d)\s(?=\d{3}(?:[,\s]|$))")


def tidy(s: str) -> str:
    """PDF에서 끊긴 조판을 사이트 공통 규칙으로 되살린다(단어 중간 공백·자간 벌어진 숫자)."""
    s = _NUM_SPLIT.sub("", s or "")
    try:
        return _typo(s)
    except Exception:  # noqa: BLE001
        return s


def _needs_space(left: str, right: str) -> bool:
    """줄바꿈으로 끊긴 두 줄을 이을 때 공백을 넣을지 — 한국어 어미·조사로 판단."""
    left = left.rstrip()
    if not left or not right:
        return True
    if left[-1] in ".,?!:;)]}…":
        return True
    if left[-1].isdigit() or left[-1].isascii():
        return True
    if right[0].isascii() and not right[0].isdigit():
        return True
    tail2 = left[-2:]
    if tail2 in ENGAGE2:
        return True
    return left[-1] in ENGAGE


def join_lines(lines: list[str]) -> str:
    """블록 안에서 줄바꿈으로 끊긴 문장을 잇는다."""
    out = ""
    for ln in lines:
        ln = clean(ln)
        if not ln:
            continue
        if not out:
            out = ln
        elif out.endswith("-") and not out.endswith("--"):
            out = out[:-1] + ln
        else:
            out += (" " if _needs_space(out, ln) else "") + ln
    return out


def join_rows(rows: list[tuple[str, float, float]]) -> list[str]:
    """(텍스트, 줄 폭, 블록 폭) 목록을 문단으로 잇는다.

    · 다음 줄이 불릿 머리표(ㅇ·□·①…)로 시작하면 새 문단.
    · 앞 줄이 블록 폭의 80% 이상을 채웠으면 조판이 단어 중간에서 끊긴 것이므로
      (한국어 PDF는 음절 경계에서 줄을 바꾼다) 공백 없이 잇는다. 조사·어미로 끝나면 공백.
    · 짧은 줄(제목·항목 머리) 뒤에는 공백을 넣는다.
    """
    paras: list[str] = []
    buf = ""
    prev_w = 0.0
    for txt, w, bw in rows:
        tnorm = clean(txt)
        if not tnorm:
            continue
        if BULLET_RE.match(tnorm) and buf:
            paras.append(buf)
            buf = tnorm
            prev_w = w
            continue
        if not buf:
            buf = tnorm
        elif buf.endswith("-") and not buf.endswith("--"):
            buf = buf[:-1] + tnorm
        else:
            full = bw > 0 and prev_w >= bw * 0.8
            space = _needs_space(buf, tnorm) if full else True
            if not full and (buf[-1] in ".,?!:;)]}…" or ""):
                space = True
            buf += (" " if space else "") + tnorm
        prev_w = w
    if buf:
        paras.append(buf)
    return [tidy(p) for p in paras if p]


# ---------------------------------------------------------------- 문장
_SENT_END = re.compile(r"(?<=[다요음임함까죠네])\s*[.?!]\s|(?<=[.?!])\s+(?=[가-힣A-Za-z0-9])")
FRAGMENT_START_ANY = re.compile(
    r"^(?:하여|반면|또한|그러나|따라서|한편|다만|이 경우|위 경우|즉|및|그 밖|때문에|그래서|"
    r"으로|에서|부터|까지|에는|에도)")
_FRAGMENT_START = re.compile(
    r"^(?:경우에는|때에는|다만|또는|그러나|이 경우|위 경우|및|그 밖|이때|여기서|즉|단,|이러한|그러한|"
    r"따라서|한편|또한|하지만|그리고|또\s|이와\s|위와\s|같은|각\s|해당)")


def sentences(text: str) -> list[str]:
    """완결 문장만 돌려준다. 마침표 뒤 조각·목록 잔해는 버린다."""
    text = clean(text)
    if not text:
        return []
    parts = re.split(r"(?<=[.?!])\s+|\n+", text)
    out = []
    for p in parts:
        p = clean(p)
        p = clean(re.sub(rf"^[{BULLET_CHARS}ㅇ◦•·*]\s?|^[①-⑳]\s*|^-\s", "", p))
        if len(p) < 8:
            continue
        if not re.search(r"[가-힣]", p):
            continue
        if _FRAGMENT_START.match(p) and not p.endswith(("습니다.", "합니다.", "됩니다.", "입니다.", "니다.")):
            continue
        # 문장 종결 없이 끝나면 문장이 아니다(잘린 조각)
        if p[-1] not in ".?!)]}…" and not re.search(r"(습니다|합니다|됩니다|입니다|입니다|니다|이다|한다|된다|있다|없다|경우|때문)$", p):
            continue
        out.append(p)
    return out


def korean_ratio(s: str) -> float:
    letters = [c for c in s if not c.isspace()]
    if not letters:
        return 0.0
    han = sum(1 for c in letters if "가" <= c <= "힣")
    return han / len(letters)


def readable(p: str) -> bool:
    """표 잔해·세로쓰기·광고문구를 걸러낸다."""
    if len(p) < 8 or len(p) > 900:
        return False
    if korean_ratio(p) < 0.35:
        return False
    toks = p.split()
    if not toks:
        return False
    single = sum(1 for t in toks if len(t) == 1 and t not in "가나다라마바사아자차카타파하")
    if single / len(toks) > 0.34:
        return False
    if re.search(r"(.)\1{6,}", p):
        return False
    if p.count("|") > 1:
        return False
    return True


# ---------------------------------------------------------------- 머리글·구획
_H_PATTERNS = [
    re.compile(rf"^[{BULLET_CHARS}]\s*\S"),
    re.compile(r"^\[[^\]]{2,30}\]$"),
    re.compile(r"^[가-힣]\.\s*\S{2,}"),
    re.compile(r"^[①-⑳]\s*\S"),
    re.compile(r"^Q\s*\d*\s*[.)]\s*"),
    re.compile(r"^제\s*\d+\s*(?:장|절|조|관)"),
    re.compile(r"^\d{1,2}\.\s*\S{2,25}$"),
    re.compile(r"^(?:상품\s*)?(?:특성|특징|특이사항|주요\s*내용|가입\s*(?:대상|자격|연령)|"
               r"보장\s*(?:내용|사항)|지급\s*(?:사유|기준|한도)|보험금\s*지급|면책|감액|"
               r"유의\s*사항|주의\s*사항|알림|청약\s*철회|해지|보험료|갱신|기타)\s*$"),
]

SEC_KEYS = [
    ("elig", re.compile(r"가입\s*(?:대상|자격|연령|나이)|피보험자\s*(?:자격|범위)|가입자격")),
    ("benefit", re.compile(r"보장\s*(?:내용|사항|범위)|지급\s*(?:사유|기준|금액|한도)|보험금\s*지급|담보\s*내용|급부")),
    ("limit", re.compile(r"자기\s*부담금|지급\s*한도|보상\s*한도|한도")),
    ("excl", re.compile(r"면책|지급하지\s*않|보장하지\s*않|지급\s*제한")),
    ("reduc", re.compile(r"감액|감액\s*기간|대기\s*기간")),
    ("caution", re.compile(r"유의|주의|알릴\s*의무|청약\s*철회|해지|환급|불리")),
    ("feature", re.compile(r"특\s*성|특\s*징|특이\s*사항|주요\s*내용|상품\s*안내|상품의\s*특")),
]


def heading_key(h: str) -> str | None:
    for key, pat in SEC_KEYS:
        if pat.search(h):
            return key
    return None


def is_heading(line: str) -> bool:
    line = clean(line)
    if not line or len(line) > 70:
        return False
    if re.search(r"(습니다|합니다|됩니다|입니다|니다)[.。]?$", line):
        return False
    if line[0] in BULLET_CHARS and len(line) > 45:
        return False
    return any(p.search(line) for p in _H_PATTERNS)


# ---------------------------------------------------------------- PDF 블록
def _dedupe_rows(rows: list[tuple[str, float, float]]) -> list[tuple[str, float, float]]:
    seen = set()
    out = []
    for row in rows:
        k = re.sub(r"\s+", "", row[0])
        if len(k) > 10 and k in seen:
            continue
        seen.add(k)
        out.append(row)
    return out


def _blocks_from_pdf(path, max_pages: int = 6) -> list[dict]:
    import pymupdf  # noqa: PLC0415

    doc = pymupdf.open(str(path))
    blocks: list[dict] = []
    try:
        for pno in range(min(doc.page_count, max_pages)):
            page = doc[pno]
            pw, ph = page.rect.width, page.rect.height
            tables = []
            try:
                tabs = page.find_tables()
                tables = [t for t in tabs.tables if t.bbox[2] - t.bbox[0] > 60 and t.bbox[3] - t.bbox[1] > 14]
            except Exception:  # noqa: BLE001
                tables = []
            tboxes = [t.bbox for t in tables]

            def in_table(x0, y0, x1, y1):
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                for bx0, by0, bx1, by1 in tboxes:
                    if bx0 - 4 <= cx <= bx1 + 4 and by0 - 4 <= cy <= by1 + 4:
                        return True
                return False

            items = []
            for b in page.get_text("dict")["blocks"]:
                if b.get("type") != 0:
                    continue
                x0, y0, x1, y1 = b["bbox"]
                if in_table(x0, y0, x1, y1):
                    continue
                if y1 < 24 or y0 > ph - 20:      # 머리글·바닥글
                    continue
                rows = []
                for ln in b.get("lines") or []:
                    txt = "".join(s.get("text") or "" for s in (ln.get("spans") or []))
                    if not txt.strip():
                        continue
                    lw = ln["bbox"][2] - ln["bbox"][0]
                    rows.append((txt, lw, x1 - x0))
                if rows:
                    items.append((y0, x0, "p", rows))
            for t in tables:
                items.append((t.bbox[1], t.bbox[0], "tb", t))
            items.sort(key=lambda x: (round(x[0] / 6), x[1]))

            # 2단 조판이면 왼쪽 단을 먼저 읽는다(단 나눔 = 가운데 세로 여백)
            prose = [it for it in items if it[2] == "p"]
            two_col = False
            if len(prose) >= 6:
                mid = pw / 2
                left = [it for it in prose if it[1] < mid * 0.92 and it[1] + 200 < mid]
                right = [it for it in prose if it[1] > mid * 0.5]
                spanning = [it for it in prose if it[1] <= mid <= it[1] + 260]
                if len(left) >= 4 and len(right) >= 4 and not spanning:
                    two_col = True
            if two_col:
                items = [it for it in items if it[1] < pw / 2] + [it for it in items if it[1] >= pw / 2]

            for y, x, kind, payload in items:
                if kind == "tb":
                    rows = []
                    try:
                        for r in payload.extract():
                            row = [clean((c or "").replace("\n", " ")) for c in r]
                            if any(row):
                                rows.append(row)
                    except Exception:  # noqa: BLE001
                        rows = []
                    rows = [r for r in rows if sum(len(c) for c in r) >= 2]
                    if len(rows) >= 2:
                        blocks.append({"t": "tb", "rows": rows, "y": y, "page": pno})
                    continue
                rows = [(clean(t), w, bw) for t, w, bw in payload]
                rows = [(t, w, bw) for t, w, bw in rows
                        if t and not re.fullmatch(r"[-–\s]*\d{1,3}[-–\s]*", t)]
                rows = _dedupe_rows(rows)
                if not rows:
                    continue
                # 블록 첫 줄이 머리글이면 heading 블록으로, 나머지는 문단으로
                head = None
                if is_heading(rows[0][0]) and len(rows[0][0]) <= 70:
                    head = rows[0][0]
                    rows = rows[1:]
                if head:
                    blocks.append({"t": "h", "text": head, "y": y, "page": pno})
                for txt in join_rows(rows):
                    if readable(txt):
                        blocks.append({"t": "p", "text": txt, "y": y, "page": pno})
    finally:
        try:
            doc.close()
        except Exception:  # noqa: BLE001
            pass
    return _merge_paragraphs(blocks)


def _merge_paragraphs(blocks: list[dict]) -> list[dict]:
    """줄 하나가 블록 하나로 떨어지는 PDF(한글 워드프로세서 산출물)에서 문단을 잇는다."""
    out: list[dict] = []
    for b in blocks:
        if (b["t"] == "p" and out and out[-1]["t"] == "p"
                and not re.search(r"[.?!:;)\]}…]$", out[-1]["text"].rstrip())
                and not BULLET_RE.match(b["text"])
                and len(out[-1]["text"]) < 400):
            prev = out[-1]["text"].rstrip()
            out[-1]["text"] = prev + (" " if _needs_space(prev, b["text"]) else "") + b["text"]
            continue
        out.append(dict(b))
    return out


def _blocks_from_text(text: str) -> list[dict]:
    """PDF가 없을 때(색인 텍스트만 있을 때) — 조판 정보 없이 줄 단위로 읽는다."""
    lines = [clean(l) for l in (text or "").replace("\r", "\n").split("\n")]
    lines = [l for l in lines if l]
    blocks: list[dict] = []
    buf: list[str] = []
    for ln in lines:
        if is_heading(ln) and len(ln) <= 70:
            if buf:
                txt = join_lines(buf)
                if readable(txt):
                    blocks.append({"t": "p", "text": txt})
                buf = []
            blocks.append({"t": "h", "text": ln})
            continue
        if BULLET_RE.match(ln) and len(ln) < 200:
            if buf:
                txt = join_lines(buf)
                if readable(txt):
                    blocks.append({"t": "p", "text": txt})
                buf = []
            blocks.append({"t": "p", "text": clean(ln)})
            continue
        buf.append(ln)
        if re.search(r"[.?!]$", ln) and len(" ".join(buf)) > 40:
            txt = join_lines(buf)
            if readable(txt):
                blocks.append({"t": "p", "text": txt})
            buf = []
    if buf:
        txt = join_lines(buf)
        if readable(txt):
            blocks.append({"t": "p", "text": txt})
    return blocks


# ---------------------------------------------------------------- 표 정리
def _table_rows(rows: list[list[str]]) -> list[list[str]]:
    out = []
    for r in rows:
        cells = [clean(c) for c in r]
        while cells and not cells[-1]:
            cells.pop()
        if not cells:
            continue
        # 셀 안의 조각 합치기: 한 글자·구두점만 있는 셀은 앞 셀에 붙인다
        merged: list[str] = []
        for c in cells:
            if c and (len(c) <= 2 or c in ",.)("):
                if merged:
                    merged[-1] = clean(merged[-1] + (" " if c.isalpha() else "") + c)
                    continue
            merged.append(c)
        out.append(merged)
    return out


def _clean_benefit_name(name: str) -> bool:
    """담보 이름으로 볼 수 있는 짧은 말인지 — 표 머리글·문장 조각을 걸러낸다."""
    name = clean(name or "")
    if not (2 <= len(name) <= 32):
        return False
    if korean_ratio(name) < 0.5:
        return False
    if re.search(r"(습니다|합니다|됩니다|입니다|니다|경우|때문|대한|위한|따라|하며|하고|되는|있는)$", name):
        return False
    if re.search(r"지급\s*사유|보험금\s*지급|가입\s*금액|보험\s*기간|납입\s*기간|구\s*분|합\s*계", name):
        return False
    if name.replace(" ", "") in {"정의", "보상범위", "특징", "목적", "대상", "취지", "용어", "내용",
                                 "보장", "담보", "특약", "주계약", "보험의목적", "상품의특징"}:
        return False
    toks = name.split()
    if len(toks) >= 2 and any(len(t) == 1 for t in toks):
        return False
    if name.count(",") > 0:
        return False
    return True


BENEFIT_HEAD = re.compile(r"지급\s*사유|지급\s*금액|보장\s*내용|담보|급부|보험금")
AMOUNT_RE = re.compile(r"\d[\d,.\s]*\s*(?:원|만원|억원|만|억|%)")


def _benefit_rows(rows: list[list[str]]) -> list[dict]:
    rows = _table_rows(rows)
    if len(rows) < 2:
        return []
    head = rows[0]
    hjoin = " ".join(head)
    if not BENEFIT_HEAD.search(hjoin):
        return []
    # 열 역할 추정
    i_name = i_reason = i_amount = None
    for i, h in enumerate(head):
        if i_name is None and re.search(r"담보|급부|보장\s*종목|구분|명칭", h):
            i_name = i
        if i_reason is None and re.search(r"지급\s*사유|사유|내용", h):
            i_reason = i
        if i_amount is None and re.search(r"지급\s*금액|금액|한도|가입금액", h):
            i_amount = i
    out = []
    for r in rows[1:]:
        if len(r) < 2:
            continue
        name = r[i_name] if i_name is not None and i_name < len(r) else r[0]
        if not _clean_benefit_name(name):
            continue
        item = {"n": name}
        if i_reason is not None and i_reason < len(r) and r[i_reason] and r[i_reason] != name:
            item["d"] = r[i_reason]
        amt = None
        if i_amount is not None and i_amount < len(r):
            amt = r[i_amount]
        if not amt or len(amt) > 40 or not AMOUNT_RE.search(amt):
            cand = [c for c in r[1:] if c != name and 1 <= len(c) <= 40 and AMOUNT_RE.search(c)]
            amt = min(cand, key=len) if cand else None
        if amt:
            amt = clean(amt).strip(" ,.;")
        if amt:
            item["a"] = amt
        if item.get("d") or item.get("a"):
            out.append(item)
        if len(out) >= 12:
            break
    return out


# ---------------------------------------------------------------- 요약 필드
LIMIT_KW = re.compile(r"자기\s*부담금|지급\s*한도|보상\s*한도|가입\s*금액\s*한도|한도\s*내")
EXCL_KW = re.compile(r"면책|지급하지\s*않|보장하지\s*않|지급되지\s*않|보상하지\s*않")
REDUC_KW = re.compile(r"감액")
CAUTION_KW = re.compile(r"유의|주의|알릴\s*의무|청약\s*철회|해약\s*환급금|해지|계약\s*전|설명\s*의무")


def _pick(items, kws, limit, min_len=12, max_len=300):
    out = []
    for s in items:
        if len(out) >= limit:
            break
        s = clean(s)
        if not (min_len <= len(s) <= max_len):
            continue
        if kws and not kws.search(s):
            continue
        if s in out:
            continue
        out.append(s)
    return out


def summarize(doc: dict) -> dict:
    """블록 목록 하나를 상품 요약 필드로 바꾼다.

    doc: {"blocks": [...], "kind": "상품요약서"|"사업방법서"|"약관", "name":..., "insurer":...,
          "cov": {표준축: {...}}, "age": [lo,hi], "pay": [...], "term": [...], "renew": "..."}
    """
    blocks = doc.get("blocks") or []
    kind = doc.get("kind") or ""
    sections: list[dict] = []
    cur = {"h": "", "key": None, "p": [], "t": []}
    parent_key: str | None = None
    tables: list[list[list[str]]] = []

    def flush():
        nonlocal cur
        if cur["h"] or cur["p"] or cur["t"]:
            sections.append(cur)
        cur = {"h": "", "key": parent_key, "p": [], "t": []}

    for b in blocks:
        if b["t"] == "h":
            flush()
            cur["h"] = b["text"]
            k = heading_key(b["text"])
            if k:
                parent_key = k
            cur["key"] = k or parent_key
        elif b["t"] == "tb":
            rows = _table_rows(b["rows"])
            if rows:
                cur["t"].append(rows)
                tables.append(rows)
        else:
            cur["p"].append(b["text"])
    flush()

    def sec_sent(key: str) -> list[str]:
        out: list[str] = []
        for s in sections:
            if s["key"] == key:
                for p in s["p"]:
                    out.extend(sentences(p))
        return out

    all_sent: list[str] = []
    for s in sections:
        for p in s["p"]:
            all_sent.extend(sentences(p))

    # ---- 가입대상
    _ELIG_FOOTNOTE = re.compile(r"^(?:주\s*\d*\s*[).:]|※|참고\s*[:)])")
    elig: list[str] = []
    elig_notes: list[str] = []
    for s in sections:
        if s["key"] != "elig":
            continue
        for p in s["p"]:
            # '보다', '마다' 같은 단어 중간의 '다'나 '풍수해·지진'의 가운뎃점에서는 자르지 않는다
            for cand in re.split(r"(?<=[.?!])\s+|\n|\s+·\s+", p):
                cand = clean(BULLET_RE.sub("", cand))
                if not (10 <= len(cand) <= 260 and korean_ratio(cand) > 0.4 and not FRAGMENT_START_ANY.match(cand)):
                    continue
                if _ELIG_FOOTNOTE.match(cand):
                    elig_notes.append(cand)
                else:
                    elig.append(cand)
        for row in s["t"]:
            for r in row[1:]:
                cells = [clean(c) for c in r if clean(c)]
                if len(cells) < 2:
                    continue
                desc = max(cells, key=len)
                name = min(cells, key=len)
                if len(desc) < 10:
                    continue
                line = f"{name} — {desc}" if len(name) <= 30 and name != desc else desc
                if len(line) <= 240:
                    elig.append(line)
        if len(elig) >= 3:
            break
    elig = _dedupe_elig(elig if elig else elig_notes)[:5]

    # ---- 핵심 보장 ①: 요약서 보장표(지급사유·지급금액)
    benefits: list[dict] = []
    for rows in tables:
        for item in _benefit_rows(rows):
            if item["n"] not in [x["n"] for x in benefits]:
                benefits.append(item)
        if len(benefits) >= 10:
            break
    # ---- 핵심 보장 ②: 보장 구획의 소제목 + 설명 한 문장
    if len(benefits) < 3:
        top_level = re.compile(
            r"보험금\s*지급|지급\s*사유|담보\s*내용|보장\s*내용|의무보험|관련\s*사항|보장\s*사항|지급\s*제한"
            r"|^제\s*\d+\s*조|산정\s*방식|지급\s*한도|지급보험금의\s*계산|지급\s*기준"
        )
        for s in sections:
            if s["key"] != "benefit" or not s["h"]:
                continue
            name = clean(BULLET_RE.sub("", s["h"]))
            name = re.sub(r"^(?:[①-⑳]|\d{1,2}[).]|[가-힣]\.)\s*", "", name)
            if not _clean_benefit_name(name) or top_level.search(name):
                continue
            sent = next((x for x in sec_sent_ids(s) if 15 <= len(x) <= 220), "")
            if not sent:
                continue
            item = {"n": name, "d": sent}
            if name not in [x["n"] for x in benefits]:
                benefits.append(item)
            # 한 문단 안에 ①대인배상Ⅰ ②대인배상Ⅱ 처럼 이어 붙은 담보 구획도 담는다
            for p2 in s["p"]:
                for chunk in re.split(r"(?=[①-⑳])", p2):
                    chunk = clean(chunk)
                    m2 = re.match(r"([①-⑳])\s*([^\s]{2,24})\s*(.*)$", chunk)
                    if not m2:
                        continue
                    nm = clean(m2.group(2))
                    desc = clean(m2.group(3))
                    if not _clean_benefit_name(nm) or nm in [x["n"] for x in benefits]:
                        continue
                    it2 = {"n": nm}
                    if desc:
                        it2["d"] = desc[:220]
                    benefits.append(it2)
        # ③ 담보 정규화 값(요약서 표를 못 읽은 상품)
        if len(benefits) < 3:
            for k, v in (doc.get("cov") or {}).items():
                label = v.get("label") or k
                item = {"n": label}
                amount = v.get("text") or v.get("won_text") or ""
                if amount:
                    item["a"] = amount
                benefits.append(item)
    benefits = benefits[:10]

    limits = _pick(sec_sent("limit") + all_sent, LIMIT_KW, 4)
    excl = _pick([x for x in sec_sent("excl") if _full_sentence(x)] + [x for x in all_sent if EXCL_KW.search(x)],
                 EXCL_KW, 5, min_len=20, max_len=320)
    reduc = _pick(sec_sent("reduc") + all_sent, REDUC_KW, 4, min_len=20, max_len=320)
    caution = _pick(sec_sent("caution"), CAUTION_KW, 4, min_len=15, max_len=260)

    # ---- 특이사항 — 요약서가 스스로 말하는 상품 특징
    feat: list[str] = []
    for s in sections:
        if s["key"] == "feature":
            for p in s["p"]:
                feat.extend(sentences(p))
    feat = [x for x in feat if 20 <= len(x) <= 300 and not FRAGMENT_START_ANY.match(x)][:4]
    if not feat:
        feat = [x for x in all_sent if re.search(r"이 상품은|본 상품은|이 보험은", x)][:2]

    lead = feat[0] if feat else ""
    if not lead:
        for sec in sections:
            cand = next((x for x in sec["p"] if 25 <= len(x) <= 260 and readable(x)), "")
            if cand:
                lead = cand
                break

    # ---- 전문 보기용 구획 (원문 순서 유지, 완결 문단만)
    out_secs: list[dict] = []
    for s in sections:
        h = s["h"]
        ps = [p for p in s["p"] if 20 <= len(p) <= 1200 and readable(p)]
        tbs = [t for t in s["t"] if len(t) >= 2]
        if not h and not ps and not tbs:
            continue
        out_secs.append({"h": h, "p": ps[:12], "t": tbs[:3]})
    merged: list[dict] = []
    for s in out_secs:
        if merged and s["h"] and s["h"] == merged[-1]["h"]:
            merged[-1]["p"].extend(s["p"])
            merged[-1]["t"].extend(s["t"])
        else:
            merged.append(s)

    # ---- 스펙(가입연령·납입·보험기간·갱신) — 표 머리글 우선, 없으면 문장에서
    spec = spec_from(tables, all_sent)

    # 전문 보기 구획은 화면 부담을 고려해 6,000자까지
    total = 0
    capped: list[dict] = []
    for s2 in merged:
        if total >= 3200:
            break
        ps2 = []
        for p2 in s2["p"][:6]:
            if total + len(p2) > 3200:
                break
            ps2.append(p2)
            total += len(p2)
        capped.append({"h": s2["h"], "p": ps2, "t": s2["t"][:2]})
    merged = capped

    return {
        "kind": kind,
        "spec": spec,
        "lead": clean(lead)[:400],
        "elig": elig,
        "benefits": benefits,
        "limits": limits,
        "excl": excl,
        "reduc": reduc,
        "caution": caution,
        "feat": feat,
        "sections": merged[:40],
        "stats": {"blocks": len(blocks), "sections": len(sections), "tables": len(tables)},
    }


def sec_sent_ids(sec: dict) -> list[str]:
    out: list[str] = []
    for p in sec.get("p") or []:
        out.extend(sentences(p))
    return out


def _full_sentence(s: str) -> bool:
    return bool(re.search(r"(습니다|합니다|됩니다|입니다|니다|이다|한다|된다|있다|없다|음|함|임)[).]?$", s.strip()))


AGE_KW = re.compile(r"가입\s*(?:나이|연령|자격)")
AGE_PAIR = re.compile(r"(\d{1,3})\s*세?\s*[~～\-–—]\s*(?:만)?\s*(\d{1,3})\s*세")
AGE_OVER = re.compile(r"만\s*(\d{1,2})\s*세\s*이상")
PAY_RE = re.compile(r"(\d{1,2}\s*년\s*납|전기납|일시납|일시\s*납|\d{1,2}\s*회\s*납|분납)")
TERM_RE = re.compile(r"(종신|(\d{1,3})\s*세\s*만기|(\d{1,2})\s*년\s*만기|(\d{1,2})\s*년)\s*")
RENEW_RE = re.compile(r"(\d{1,2}\s*년\s*(?:마다|갱신|주기)|갱신형|비갱신|자동\s*갱신(?!\s*되지)|재가입)")


def spec_from(tables: list[list[list[str]]], all_sent: list[str]) -> dict:
    """가입연령·납입기간·보험기간·갱신주기를 원문 표/문장에서 읽는다.

    자동차보험처럼 '만18세 이상'·'1년 만기'·'일시납/분납' 표기를 쓰는 보종은
    'N세~M세' 한 가지 규칙으로는 잡히지 않아, 표 머리글과 문장을 함께 본다.
    """
    out: dict = {"age": None, "pay": [], "term": [], "renew": ""}

    def col_values(head: str, rows: list[list[str]]) -> list[str]:
        return [c for c in rows if c and len(c) <= 24]

    for rows in tables:
        if len(rows) < 2:
            continue
        head = [clean(c) for c in rows[0]]
        joined = " ".join(head)
        body = rows[1:]
        if not out["age"] and AGE_KW.search(joined):
            idx = next((i for i, h in enumerate(head) if AGE_KW.search(h)), 0)
            vals = col_values(head[idx], [r[idx] if idx < len(r) else "" for r in body])
            for v in vals:
                m = AGE_PAIR.search(v)
                if m:
                    lo, hi = int(m.group(1)), int(m.group(2))
                    if 0 < lo < hi <= 110:
                        out["age"] = [lo, hi]
                        break
        if not out["pay"] and re.search(r"납입\s*기간|납입\s*주기", joined):
            idx = next((i for i, h in enumerate(head) if re.search(r"납입", h)), 0)
            for v in col_values(head[idx], [r[idx] if idx < len(r) else "" for r in body]):
                for m in PAY_RE.finditer(v):
                    t = re.sub(r"\s+", "", m.group(1))
                    if t not in out["pay"]:
                        out["pay"].append(t)
        if not out["term"] and re.search(r"보험\s*기간|만기", joined):
            idx = next((i for i, h in enumerate(head) if re.search(r"보험\s*기간|만기", h)), 0)
            for v in col_values(head[idx], [r[idx] if idx < len(r) else "" for r in body]):
                for m in TERM_RE.finditer(v):
                    t = re.sub(r"\s+", " ", m.group(1)).strip()
                    if t and t not in out["term"] and 1 <= len(t) <= 12:
                        out["term"].append(t)
        if not out["renew"]:
            m = RENEW_RE.search(joined)
            if m:
                out["renew"] = re.sub(r"\s+", "", m.group(1))

    text = " ".join(all_sent)
    if not out["age"]:
        for m in AGE_PAIR.finditer(text):
            lo, hi = int(m.group(1)), int(m.group(2))
            if 0 < lo < hi <= 110:
                out["age"] = [lo, hi]
                break
    if not out["age"]:
        m = AGE_OVER.search(text)
        if m:
            out["age"] = [int(m.group(1)), 0]
    if not out["pay"]:
        for m in PAY_RE.finditer(text):
            t = re.sub(r"\s+", "", m.group(1))
            if t not in out["pay"]:
                out["pay"].append(t)
    if not out["term"]:
        for m in TERM_RE.finditer(text):
            t = re.sub(r"\s+", " ", m.group(1)).strip()
            if t and t not in out["term"] and 1 <= len(t) <= 12 and re.search(r"만기|종신", t):
                out["term"].append(t)
    if not out["renew"]:
        m = RENEW_RE.search(text)
        if m:
            out["renew"] = re.sub(r"\s+", "", m.group(1))
    out["pay"] = out["pay"][:4]
    out["term"] = out["term"][:4]
    return out


def _dedupe_elig(items: list[str]) -> list[str]:
    out = []
    for x in items:
        x = clean(x)
        if not x or len(x) < 8:
            continue
        if re.match(r"^(?:가입\s*(?:대상|자격)|대상)\s*[:：]?\s*$", x):
            continue
        if any(x in y for y in out):
            continue
        out = [y for y in out if y not in x]
        out.append(x)
    return out


def score(summary: dict) -> int:
    """요약 품질 점수 — 상품별로 어느 문서를 쓸지 고르는 기준."""
    s = 0
    if summary.get("lead"):
        s += 2
    s += min(len(summary.get("elig") or []), 3)
    s += min(len(summary.get("benefits") or []), 6)
    s += min(len(summary.get("limits") or []), 2) * 2
    s += min(len(summary.get("excl") or []), 3) * 2
    s += min(len(summary.get("reduc") or []), 2)
    s += min(len(summary.get("caution") or []), 2)
    s += min(len(summary.get("feat") or []), 2)
    if (summary.get("stats") or {}).get("tables"):
        s += 1
    return s


def extract_file(pdf_path, text_path, meta: dict | None = None, allow_pdf: bool = True) -> dict:
    """PDF(있으면) 또는 색인 텍스트 하나를 구조화한다."""
    import os  # noqa: PLC0415

    meta = dict(meta or {})
    blocks: list[dict] = []
    used = ""
    if allow_pdf and pdf_path and os.path.exists(str(pdf_path)):
        try:
            blocks = _blocks_from_pdf(pdf_path)
            used = "pdf"
        except Exception:  # noqa: BLE001
            blocks = []
    if len([b for b in blocks if b["t"] == "p"]) < 3 and text_path and os.path.exists(str(text_path)):
        try:
            with open(text_path, encoding="utf-8", errors="ignore") as fh:
                tb = _blocks_from_text(fh.read())
            if len([b for b in tb if b["t"] == "p"]) > len([b for b in blocks if b["t"] == "p"]):
                blocks = tb
                used = "text"
        except Exception:  # noqa: BLE001
            pass
    out = summarize({**meta, "blocks": blocks})
    out["src_method"] = used
    return out
