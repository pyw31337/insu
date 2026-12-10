#!/usr/bin/env python3
"""보장내용 추출기 — 상품요약서 PDF의 '담보명/급부명 · 지급사유 · 지급금액' 표를 읽어
`data/insu/document_coverages.json` 에 남긴다.

왜 필요한가
- 2026-12-08 사용자 지적: 비교표가 가입연령·납입기간 같은 공급자 중심 항목만 비교했다.
  소비자가 궁금한 것은 "같은 보종의 다른 상품보다 이 담보가 얼마를 더 주는가"다.
- 상품요약서는 보험사마다 양식이 달라도 '급부명|지급사유|지급금액' 또는
  '담보명|보험금 지급사유|보험가입금액', '급여명칭|지급사유|지급금액' 표를 공통으로 갖는다.
  이 표를 PDF 선/좌표로 읽어(pymupdf find_tables → 실패 시 단어 열 좌표 → 실패 시 텍스트) 남긴다.

원칙
- 원문에서 읽은 값만 남긴다. 금액이 '보험가입금액'처럼 변수면 숫자를 만들지 않고 표기만 남긴다.
- 표를 못 찾으면 그 문서는 항목을 비우고 method 를 비워 둔다(억지 채움 금지).

출력 (data/insu/document_coverages.json)
{
  schema, updated_at,
  documents: {
    <sha256>: {
      doc_kind, insurer_id, product_name, sale_start, source_url, pages,
      method: "table" | "words" | "text" | "",
      items: [ {n: 담보명, r: 지급사유, a: 지급금액 표기, k: 기간·조건 열, p: 페이지} ... ]
    }
  }
}

사용
    python3 scripts/insu/extract_coverages.py                 # 색인 전체 요약서(이미 된 문서는 건너뜀)
    python3 scripts/insu/extract_coverages.py --limit 50 --refresh
    python3 scripts/insu/extract_coverages.py --kpi
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
INDEX = DATA / "insu_document_index.json"
RAW_DIR = DATA / "insu" / "raw_documents"
TEXT_DIR = DATA / "insu" / "document_text"
OUT = DATA / "insu" / "document_coverages.json"

NAME_HEADS = ("담보명", "급부명", "급부명칭", "급여명칭", "급여명", "보장명", "보장항목", "특약명", "지급항목", "세부보장명", "담보항목",
              "담보", "구분", "보장내용")
REASON_HEADS = ("지급사유", "보험금지급사유", "지급조건", "지급사유및지급제한사항", "보험금지급사유및지급제한사항")
AMOUNT_HEADS = ("지급금액", "보험가입금액", "보장금액", "가입금액", "보험금액", "지급액", "보장한도", "보험금")

# 페이지 선별: 표 머리글이 있는 페이지만 find_tables 로 스캔한다(이어지는 페이지는 따로 따라간다)
HEAD_HINT = re.compile(r"담보명|급부명|급여명칭|보장명|보장항목|특약명|세부보장명|지급금액|보험가입금액")

MONEY = re.compile(r"(\d[\d,\.\s]*(?:억|만|천)?\s*원|\d[\d,\.]*\s*%)")
VAR_AMOUNT = re.compile(r"보험가입금액|가입금액의|보장금액")
# 금액 칸 후보 — '특약가입금액 (최초1회한)' 처럼 변수 금액도 금액 칸으로 본다
AMOUNT_CELL = re.compile(r"(?:특약|보험)?\s*가입\s*금액|보장\s*금액|지급\s*금액")

BAD_NAME = {"계약승낙여부", "보험료예시", "기준", "구분", "보험료", "합계", "소계", "비고", "구분별", "보험종류",
            "선택담보", "선택계약", "주계약", "보험료납입면제", "보험료납입면제사유", "지급사유", "담보명", "급부명"}
BAD_AMOUNT = re.compile(r"승낙|거절|청약|보험료를 납입|예상보험료|적용기초율")


def load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def squeeze(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def _neg_date(d: str | None) -> str:
    """최근 판매분이 먼저 오도록 날짜 문자열을 뒤집는다."""
    d = (d or "0000-00-00").replace("-", "")
    return "".join(chr(9 - int(c)) if c.isdigit() else c for c in d)


def clean_cell(s) -> str:
    if s is None:
        return ""
    s = str(s).replace("\x00", " ")
    s = s.replace("\n", " ")
    s = re.sub(r"[ \t\u00a0]+", " ", s).strip(" ,;·ㆍ")
    return s


# 담보명 자리에 지급사유가 섮여 들어온 행(열 밀림)을 걷어낸다
REASON_LEAK = re.compile(r"피보험자|보험기간|경우|지급사유|확정되었을|때\b|받았을|진단이|다만")


def clean_name_ok(name: str) -> bool:
    n = clean_cell(name)
    if not n or len(n) > 46:
        return False
    if REASON_LEAK.search(n):
        return False
    return True


def money_won(text: str) -> int | None:
    """'1 000만원'·'5,000만원'·'30,000,000원'·'1억원' → 원 단위 정수. 없으면 None."""
    if not text:
        return None
    t = text.replace("\u00a0", " ")
    t = re.sub(r"(\d)\s+(\d{3})(?=[\d,\.]*\s*(?:억|만|천)?\s*원)", r"\1\2", t)
    best = None
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*(억|만|천)?\s*원", t):
        num = m.group(1).replace(",", "")
        try:
            v = float(num)
        except ValueError:
            continue
        mult = {"억": 100_000_000, "만": 10_000, "천": 1_000, None: 1}[m.group(2)]
        won = int(v * mult)
        if won <= 0:
            continue
        best = won if best is None else max(best, won)
    return best


def head_kind(cell: str) -> str | None:
    """머리글 셀 하나를 열 종류로 판별한다(띄어쓰기로 흩어진 글자도 합쳐서 본다)."""
    c = squeeze(cell)
    if not c:
        return None
    if any(c.startswith(h) for h in ("담보명", "급부명", "급여명", "보장명", "특약명", "보장항목", "지급항목", "세부보장명", "담보항목")):
        return "name"
    # '보장(보상)내용' 한 칸에 지급사유와 지급금액이 같이 적힌 표(DB·신한라이프 일부)
    if any(h in c for h in ("보장(보상)내용", "보장내용", "보상내용")):
        return "combined"
    if "지급사유" in c or "지급조건" in c:
        return "reason"
    if any(h in c for h in ("지급금액", "보험가입금액", "보장금액", "가입금액", "보험금액", "지급액", "보장한도")):
        return "amount"
    return None


# 담보명 열 판별용 — 이름처럼 끝나는 접미사
NAME_SUFFIX = re.compile(r"보험금|급여금|진단비|진단자금|수술비|치료비|입원일당|통원비|일당|지원비|보장금|자금|입원비|배상책임|후유장해|장해급여|사망보험|진단|수술|치료|보장")
# '구분' 열에 들어오는 구획 이름 — 담보명이 아니다
DIVIDER_WORDS = ("질병관련", "상해관련", "질병", "상해", "재해", "기본계약", "보통약관", "특별약관", "주계약", "특약", "선택특약", "기본형", "선택형", "갱신형", "세만기", "연만기")

_TAXO = None


def _taxo():
    """담보명 판정에 쓰는 표준 담보 사전(없으면 None)."""
    global _TAXO
    if _TAXO is None:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from coverage_normalize import Taxonomy  # noqa: PLC0415
            _TAXO = Taxonomy()
        except Exception:  # noqa: BLE001
            _TAXO = False
    return _TAXO or None


def name_score(cell: str) -> int:
    """셀 하나가 담보명처럼 보이는 정도. 표준 사전에 걸리면 3, 이름꼴이면 1, 구획어면 -2."""
    n = clean_cell(cell)
    if not n or len(n) > 46:
        return 0
    sq = squeeze(n)
    if any(sq == w or (len(sq) <= 8 and sq.startswith(w)) for w in DIVIDER_WORDS):
        return -2
    taxo = _taxo()
    if taxo is not None and taxo.canonical(n):
        return 3
    if NAME_SUFFIX.search(n):
        return 1
    return 0


def best_name_col(rows: list, start: int, cols: list[int]) -> tuple[int, int]:
    """후보 열들 중 담보명 열을 고른다 → (열 번호, 점수)."""
    best_i, best_s = cols[0], -10 ** 6
    for ci in cols:
        s = 0
        for row in rows[start: start + 25]:
            cells = [clean_cell(c) for c in row]
            if ci < len(cells):
                s += name_score(cells[ci])
        if s > best_s:
            best_i, best_s = ci, s
    return best_i, best_s


# ------------------------------------------------------------------ 표 → 항목
def header_map(rows: list) -> dict | None:
    """머리글 행에서 이름·사유 열을 찾는다. 지급금액 열은 행마다 값으로 판별한다.

    2026-12-10 — 표 머리글이 `구분 | 지급사유 | 지급금액`(담보명 열 없이 '구분'이 담보명 자리)이거나
    `구분 | 보장(보상)내용`(사유·금액 한 칸)인 요약서를 읽기 위해 '구분'을 이름 후보로 받는다.
    실제로 담보명이 들어 있는지는 items_from_table 이 셀 값으로 확인한다(오탐 방지).
    """
    for i, row in enumerate(rows[:3]):
        cells = [clean_cell(c) for c in row]
        if not any(squeeze(c) for c in cells):
            continue
        kinds = [head_kind(c) for c in cells]
        name_i = kinds.index("name") if "name" in kinds else None
        reason_i = kinds.index("reason") if "reason" in kinds else None
        combined_i = kinds.index("combined") if "combined" in kinds else None
        has_amount = "amount" in kinds
        divider_i = next((j for j, c in enumerate(cells) if squeeze(c) == "구분"), None)
        if name_i is not None and (reason_i is not None or has_amount or combined_i is not None):
            return {"name": name_i, "reason": reason_i, "combined": combined_i, "head": i, "cols": len(cells)}
        if name_i is None and divider_i is not None and (reason_i is not None or has_amount or combined_i is not None):
            return {"name": divider_i, "reason": reason_i, "combined": combined_i, "head": i,
                    "cols": len(cells), "name_from_divider": True}
    return None


def guess_map(rows: list) -> dict | None:
    """머리글 줄이 아예 없는 표(예: AIG 2열 `담보명 | 지급사유·지급금액`)용 추정.

    이름 열은 표준 담보 사전에 걸리는 셀이 있는 열만 인정하고(오탐 방지),
    마지막 열에 금액 문구가 있어야 한다.
    """
    if len(rows) < 3:
        return None
    cols = max(len(r) for r in rows)
    if cols < 2:
        return None
    body = rows[:24]
    for ci in range(cols - 1):
        score = sum(name_score(clean_cell(r[ci]) if ci < len(r) else "") for r in body)
        strong = sum(1 for r in body if ci < len(r) and name_score(clean_cell(r[ci])) >= 3)
        if score < 3 or strong < 2:
            continue
        last = cols - 1
        if last == ci:
            continue
        amt = sum(1 for r in body if last < len(r) and (MONEY.search(clean_cell(r[last])) or AMOUNT_CELL.search(clean_cell(r[last]))))
        if amt < 2:
            continue
        return {"name": ci, "reason": None, "combined": last, "head": -1, "cols": cols}
    return None


def split_combined(cell: str) -> tuple[str, str]:
    """`보장(보상)내용` 한 칸 → (지급사유, 지급금액 표기).

    '▶ 피보험자가 … 진단이 확정된 경우 ● 해당 보험가입금액 지급(1회한) 단, …' 처럼
    사유와 금액이 한 칸에 이어 적힌 표에서 금액 문구만 떼어 낸다.
    첫 금액 문구를 쓰고 나머지는 꼬리(감액 조건)로 넘긴다 — 숫자를 지어내지 않는다.
    """
    s = clean_cell(cell)
    if not s:
        return "", ""
    pats = [
        r"(?:해당\s*|각각\s*)?(?:특약|보험)?\s*가입\s*금액(?:의\s*\d{1,3}\s*%|(?:을|를|이|가)?[^%]{0,24}?지급)",
        r"\d[\d,\s]*(?:\.\d+)?\s*(?:억|만|천)?\s*원",
        r"(?:보험)?가입\s*금액(?:의\s*\d{1,3}\s*%)",
    ]
    for p in pats:
        m = re.search(p, s)
        if m and m.start() >= 4:
            return s[: m.start()].strip(" ·,;-"), s[m.start():][:120].strip()
    return s, ""


def items_from_table(table, prev_map=None) -> tuple[list[dict], dict | None]:
    try:
        rows = table.extract()
    except Exception:  # noqa: BLE001
        return [], None
    if not rows:
        return [], None
    hmap = header_map(rows)
    if hmap is None:
        if prev_map and rows and len(rows[0]) == prev_map["cols"]:
            hmap = dict(prev_map, head=-1)
        else:
            hmap = guess_map(rows)
        if hmap is None:
            return [], None
    name_i, reason_i, cols = hmap["name"], hmap["reason"], hmap["cols"]
    combined_i = hmap.get("combined")
    head_row = rows[hmap["head"]] if hmap["head"] >= 0 else []
    head_cells = [clean_cell(c) for c in head_row] + [""] * max(0, cols - len(head_row))
    # 이름 열 후보: 머리글이 고른 열 + 머리글이 비어 있는 열(현대해상처럼 '구분' 옆에 담보명이 있는 표)
    amount_cols = {j for j, c in enumerate(head_cells) if head_kind(c) == "amount"}
    cand = [name_i] + [j for j in range(cols) if j not in (name_i, reason_i, combined_i) and j not in amount_cols
                       and not squeeze(head_cells[j])]
    cand = list(dict.fromkeys(cand))
    picked, score = best_name_col(rows, hmap["head"] + 1, cand)
    if picked != name_i:
        # 머리글이 '담보명'인 열보다 다른 열이 담보명답다면 그 열을 쓴다(현대해상 합본 열)
        if score >= 3:
            name_i = picked
    elif hmap.get("name_from_divider") and score < 1:
        # '구분' 열이 실제로는 구획 이름만 담고 있으면 이 표는 담보표가 아니다
        return [], hmap
    items: list[dict] = []
    cur_name = ""
    for row in rows[hmap["head"] + 1:]:
        cells = [clean_cell(c) for c in row] + [""] * max(0, cols - len(row))
        name = cells[name_i] if name_i < len(cells) else ""
        reason = cells[reason_i] if reason_i is not None and reason_i < len(cells) else ""
        if combined_i is not None and combined_i < len(cells):
            reason, extra_amount = split_combined(cells[combined_i])
        else:
            extra_amount = ""
        vals = [cells[j] for j in range(cols) if j not in (name_i, reason_i, combined_i)]
        money_vals, other_vals = [], []
        for v in vals:
            if not squeeze(v):
                continue
            if MONEY.search(v) or VAR_AMOUNT.search(v) or AMOUNT_CELL.search(v):
                money_vals.append(v)
            else:
                other_vals.append(v)
        amount = " ".join(money_vals) or extra_amount
        cond = " ".join(other_vals)
        if not squeeze(name) and not squeeze(reason) and not amount:
            continue
        if squeeze(name) in NAME_HEADS or squeeze(reason) == "지급사유":
            continue
        if name:
            cur_name = name
        elif cur_name:
            name = cur_name
        if squeeze(name) in BAD_NAME:
            continue
        if not amount and not (reason and "지급" in reason):
            continue
        if not amount and not squeeze(name):
            continue
        items.append({"n": name, "r": reason, "a": amount, "k": cond})
    return items, hmap


def rows_of_page(page, bucket: float = 4.0):
    words = [w for w in page.get_text("words") if w[4].strip()]
    rows: dict[int, list] = {}
    for w in words:
        rows.setdefault(round(w[1] / bucket), []).append(w)
    return [sorted(v, key=lambda w: w[0]) for k, v in sorted(rows.items())]


def items_from_words(page) -> list[dict]:
    """표 선이 없는 PDF 폴백 — 머리글 행을 x 간격으로 묶어 열 구간을 만든다.

    '급 여 명 칭    지 급 사 유    지 급 금 액' 처럼 글자가 한 자씩 떨어져 있어도
    같은 머리글 안의 단어는 x 간격이 좁다는 점을 이용한다.
    """
    lines = rows_of_page(page)
    head = None
    for line in lines:
        if not line:
            continue
        txt = squeeze("".join(w[4] for w in line))
        if ("지급사유" in txt or "급부명" in txt or "담보명" in txt or "급여명칭" in txt) and "지급금액" in txt:
            head = line
            break
    if not head:
        return []
    # 머리글 단어를 x 간격으로 묶는다
    clusters: list[list] = []
    for w in head:
        if clusters and w[0] - clusters[-1][-1][2] <= 6:
            clusters[-1].append(w)
        else:
            clusters.append([w])
    bounds: list[tuple[float, float, str]] = []
    for cl in clusters:
        kind = head_kind("".join(x[4] for x in cl))
        if kind:
            bounds.append((cl[0][0], cl[-1][2], kind))
    if not any(b[2] == "name" for b in bounds):
        return []
    hy = max(w[3] for w in head)

    def col_of(cx: float) -> str:
        for lo, hi, kind in bounds:
            if lo - 4 <= cx <= hi + 4:
                return kind
        # 경계 밖은 가장 가까운 열로
        best = min(bounds, key=lambda b: min(abs(cx - b[0]), abs(cx - b[1])))
        return best[2]

    rows: dict[int, dict] = {}
    for w in page.get_text("words"):
        if not w[4].strip() or w[1] < hy - 1:
            continue
        y = round(w[1] / 4)
        r = rows.setdefault(y, {"name": [], "reason": [], "amount": [], "cond": []})
        r[col_of((w[0] + w[2]) / 2)].append(w)
    items = []
    cur = ""
    for y in sorted(rows):
        r = rows[y]
        name = " ".join(x[4] for x in r["name"])
        reason = " ".join(x[4] for x in r["reason"])
        amount = " ".join(x[4] for x in r["amount"])
        cond = " ".join(x[4] for x in r["cond"])
        if name:
            cur = name
        elif cur and (reason or amount):
            name = cur
        n, a, rsn = clean_cell(name), clean_cell(amount), clean_cell(reason)
        if squeeze(n) in NAME_HEADS or squeeze(n) in BAD_NAME:
            continue
        if not MONEY.search(a):
            continue
        if len(n) > 40 or "|" in n or "상기" in n or "※" in n:
            continue
        items.append({"n": n, "r": rsn, "a": a, "k": clean_cell(cond)})
    return items


TEXT_HEAD_SPACED = re.compile(r"^(?:담보명|급부명|급부명칭|급여명칭|급여명|보장명|특약명)")


def items_from_text(text: str) -> list[dict]:
    """PDF가 없거나 표를 못 찾은 문서용 — 머리글과 금액 줄로 블록을 나눠 읽는다."""
    lines = [re.sub(r"[ \t]+", " ", x).strip() for x in text.splitlines()]
    items: list[dict] = []
    blocks: list[list[str]] = []
    cur: list[str] | None = None
    for line in lines:
        sq = squeeze(line)
        if (TEXT_HEAD_SPACED.match(sq) or TEXT_HEAD_SPACED.match(line)) and len(line) < 60 and ("지급" in sq or len(sq) <= 6):
            cur = []
            blocks.append(cur)
            continue
        if cur is None:
            continue
        if line.startswith(("※", "◯", "①", "②", "③", "④", "⑤", "⑥", "⑦", "⑧", "⑨", "⑩", "[", "주)", "◈", "▶", "◆")):
            if line.startswith(("※", "◯", "①", "②", "③", "④", "⑤", "⑥", "⑦", "⑧", "⑨", "⑩", "[", "◈", "▶", "◆")):
                cur = None
            continue
        if line:
            cur.append(line)
    for block in blocks:
        if not block:
            continue
        name_parts: list[str] = []
        reason: list[str] = []
        amounts: list[str] = []
        for line in block[:24]:
            if not amounts and len(line) <= 24 and not MONEY.search(line) and not VAR_AMOUNT.search(line):
                if line.endswith(("다.", "때", "경우", "습니다.", "…")) or len(name_parts) >= 3:
                    reason.append(line)
                else:
                    name_parts.append(line)
                continue
            if MONEY.search(line) or VAR_AMOUNT.search(line):
                amounts.append(line)
            elif name_parts:
                reason.append(line)
        name = " ".join(name_parts)
        if not name or not amounts:
            continue
        items.append({"n": clean_cell(name), "r": clean_cell(" ".join(reason))[:180],
                      "a": clean_cell(" ".join(amounts))[:120], "k": ""})
        if len(items) >= 300:
            break
    return items


def clean_text(t: str) -> str:
    """PDF 텍스트에 섞인 NUL·제어문자를 걷어낸다."""
    t = (t or "").replace("\x00", " ").replace("\ufeff", " ").replace("\u0001", " ")
    t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", t)
    return t


# '담보명 + 금액'이 한 줄에 끝나는 보수적 패턴 — 표를 못 읽은 문서의 마지막 수단.
# 이름이 담보 접미사로 끝나고 줄 끝에 금액이 있어야만 받는다(조건 문장·예시 금액 오탐 방지).
PAIR_SUFFIX = re.compile(r"(보험금|급여금|진단비|진단자금|수술비|치료비|입원일당|통원비|일당|지원비|보장금|보장금액|자금|입원비|수술급여금|진단급여금|치료급여금)$")
PAIR_BAD = re.compile(r"경우|사망시|지급시|최고|최대|회당|연간|매월|합계|소계|보험료|가입금액|지급률|한도|이상|미만|초과|예시|기준")
PAIR_LINE = re.compile(r"^(?P<label>[가-힣A-Za-z][가-힣A-Za-z0-9()·\sⅢⅡⅣⅤ]{1,30}?)\s{1,}(?P<num>\d[\d,]{0,12})\s*(?P<unit>만|억)?\s*원\s*$")


def items_from_pairs(text: str) -> list[dict]:
    """'허혈심장질환진단비 500만원' 처럼 한 줄에 담보명과 금액이 끝나는 줄만 읽는다."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from coverage_normalize import Taxonomy  # noqa: PLC0415
        taxo = Taxonomy()
    except Exception:  # noqa: BLE001
        return []
    out: list[dict] = []
    seen = set()
    for raw in (text or "").splitlines():
        ln = re.sub(r"[ \t\u00a0]+", " ", raw).strip()
        if not ln or len(ln) > 70:
            continue
        m = PAIR_LINE.match(ln)
        if not m:
            continue
        label = m.group("label").strip(" -·:[]")
        core = re.sub(r"\([^)]*\)\s*$", "", label).strip()
        if not PAIR_SUFFIX.search(core) or PAIR_BAD.search(label):
            continue
        if not taxo.canonical(label):
            continue
        amt = f"{m.group('num')}{m.group('unit') or ''}원"
        sig = (squeeze(label), squeeze(amt))
        if sig in seen:
            continue
        seen.add(sig)
        out.append({"n": label, "r": "", "a": amt, "k": "", "p": 0})
        if len(out) >= 40:
            break
    return out


# ------------------------------------------------------------------ 줄 단위 구조(구분|지급사유·지급금액 합본)
# 보험사에 따라 "구분 | 지급사유 및 지급금액" 처럼 담보명 열이 따로 없는 표가 있다.
# 그런 문서는 '암 수술 500만원 암(기타피부암 및 갑상선암 제외)' 처럼 한 줄에 담보명과 금액이 붙어 나온다.
# 표준 담보 사전에 걸리는 이름만 받아 오탐을 막는다.
LINE_ROW = re.compile(r"^(?P<label>[가-힣A-Za-z0-9()·∙\-\s]{2,30}?)\s*(?P<amt>\d[\d,\s]*(?:만|억)?\s*원)(?=$|\s)")


def items_from_lines(text: str) -> list[dict]:
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from coverage_normalize import Taxonomy  # noqa: PLC0415
        taxo = Taxonomy()
    except Exception:  # noqa: BLE001
        return []
    out: list[dict] = []
    seen = set()
    for line in (text or "").splitlines():
        line = line.strip()
        if len(line) > 120:
            continue
        m = LINE_ROW.match(line)
        if not m:
            continue
        label = clean_cell(m.group("label"))
        if not taxo.canonical(label):
            continue
        sig = (squeeze(label), squeeze(m.group("amt")))
        if sig in seen:
            continue
        seen.add(sig)
        out.append({"n": label, "r": "", "a": clean_cell(m.group("amt")), "k": "", "p": 0})
        if len(out) >= 60:
            break
    return out


def doc_coverages(task: dict) -> tuple[str, dict]:
    sha = task["sha"]
    use_tables = not os.environ.get("INSU_NO_TABLES")
    out = {"doc_kind": task.get("doc_kind"), "insurer_id": task.get("insurer_id"),
           "product_name": task.get("product_name"), "sale_start": task.get("sale_start"),
           "source_url": task.get("source_url"), "pages": 0, "method": "", "items": []}
    raw = RAW_DIR / f"{sha}.bin"
    items: list[dict] = []
    method = ""
    text = ""
    try:
        text = clean_text((TEXT_DIR / f"{sha}.txt").read_text(encoding="utf-8", errors="ignore"))
    except Exception:  # noqa: BLE001
        text = ""
    # 색인 텍스트에 표 머리글조차 없으면 PDF를 열지 않는다(스캔 비용이 크다)
    maybe_table = bool(text) and bool(re.search(r"담보명|급부명|급여명칭|보장명|보장항목|특약명|세부보장명|지급금액|보험가입금액", text))
    if not text:
        maybe_table = True
    # 색인 텍스트에 표 머리글이 없어도 원문 PDF에 표가 있는 경우가 있다(예: 삼성화재
    # '● 보험금 지급사유, 지급금액' 형식). force_pdf 면 PDF를 직접 연다.
    if raw.exists() and (maybe_table or task.get("force_pdf")):
        try:
            data = raw.read_bytes()
            if data[:4] == b"%PDF":
                # PyMuPDF는 1.24부터 모듈 이름이 pymupdf, 그 전(그리고 일부 배포판)은 fitz다.
                # 회사 맥미니(2026-12-10)처럼 fitz만 있는 환경에서 1,199건이 'No module named\
                # pymupdf'로 실패한 뒤 둘 다 받아들이게 고쳤다.
                try:
                    import pymupdf  # noqa: PLC0415
                except Exception:  # noqa: BLE001
                    import fitz as pymupdf  # type: ignore # noqa: PLC0415
                doc = pymupdf.open("pdf", data)
                out["pages"] = len(doc)
                colmap = None
                empty_run = 0
                follow = 0  # 표가 나온 페이지 뒤로 이어지는 페이지도 확인한다
                table_scans = 0  # 한 문서에서 find_tables 를 부르는 페이지 상한(긴 요약서 비용 억제)
                # 2026-12-11: 긴 요약서에서 find_tables 가 문서당 시간을 지배한다. 상한을 환경변수로
                # 두어 느린 맥에서도 처리량을 낼 수 있게 한다(기본 20, 낮추면 뒤쪽 표를 놓칠 수 있다).
                max_table_scans = int(os.environ.get("INSU_TABLE_SCANS", "20") or 20)
                for pno in range(len(doc)):
                    try:
                        page = doc[pno]
                        txt = page.get_text("text")
                    except Exception:  # noqa: BLE001
                        continue
                    has_hint = bool(HEAD_HINT.search(txt))
                    if not has_hint and follow <= 0:
                        empty_run += 1
                        if items and empty_run >= 25:
                            break
                        continue
                    follow -= 1
                    page_items: list[dict] = []
                    try:
                        tabs = None
                        if use_tables and table_scans < max_table_scans:
                            table_scans += 1
                            tabs = page.find_tables()
                    except Exception:  # noqa: BLE001
                        tabs = None
                    if tabs is not None:
                        for t in tabs.tables:
                            got, m = items_from_table(t, colmap)
                            # 열 지도는 '실제로 행을 읽어낸 표'에서만 물려준다. 읽지 못한 표의
                            # 추정 지도(구분 열 등)를 물려주면 같은 열 수의 다음 표를 잘못 읽는다.
                            if m and got and not m.get("name_from_divider"):
                                colmap = m
                            page_items.extend(got)
                    if not page_items:
                        page_items = items_from_words(page)
                        if page_items:
                            method = method or "words"
                    if page_items:
                        method = method or "table"
                        for it in page_items:
                            it["p"] = pno + 1
                        items.extend(page_items)
                        empty_run = 0
                        follow = 3
                    else:
                        # 담보 표가 나올 만한 페이지(머리글 있음)는 '비었다'로 세지 않는다.
                        # 앞 부분의 작은 표를 먼저 읽었다고 뒤쪽 본표를 건너뛰면 않 된다.
                        empty_run = 0 if has_hint else empty_run + 1
                        if items and empty_run >= 25:
                            break
                doc.close()
        except Exception as exc:  # noqa: BLE001
            out["error"] = str(exc)[:160]
    if not items:
        if text:
            items = items_from_text(text)
            if items:
                method = "text"
    if not items and text:
        items = items_from_lines(text)
        if items:
            method = "lines"
    if not items and text:
        items = items_from_pairs(text)
        if items:
            method = "pairs"
    clean = []
    seen = set()
    for it in items:
        n = clean_cell(it.get("n") or "")
        r = clean_cell(it.get("r") or "")
        a = clean_cell(it.get("a") or "")
        k = clean_cell(it.get("k") or "")
        if not n or not clean_name_ok(n):
            continue
        if squeeze(n) in NAME_HEADS or squeeze(n) in BAD_NAME:
            continue
        if method == "text" and len(n) > 40:
            continue
        sig = (squeeze(n), squeeze(a)[:24], squeeze(k)[:12])
        if sig in seen:
            continue
        seen.add(sig)
        clean.append({"n": n, "r": r[:200], "a": a[:100], "k": k[:60], "p": it.get("p") or 0})
        if len(clean) >= 400:
            break
    out["items"] = clean
    out["method"] = method if clean else ""
    return sha, out


def work(task):
    try:
        return doc_coverages(task)
    except Exception as exc:  # noqa: BLE001
        return task["sha"], {"doc_kind": task.get("doc_kind"), "insurer_id": task.get("insurer_id"),
                             "product_name": task.get("product_name"), "items": [], "method": "",
                             "error": str(exc)[:160]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--kinds", default="product_summary")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2)))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--kpi", action="store_true")
    ap.add_argument("--salvage", action="store_true",
                    help="항목이 없는 문서만 텍스트 줄 구조로 다시 훑는다(PDF 재스캔 없음)")
    args = ap.parse_args()

    out_path = Path(args.out)
    prev = load(out_path, {}).get("documents") or {}
    if args.kpi:
        rows = list(prev.values())
        by = Counter(r.get("method") or "none" for r in rows)
        with_items = sum(1 for r in rows if r.get("items"))
        print(f"문서 {len(rows)} · 항목 있음 {with_items} ({with_items / max(len(rows), 1) * 100:.1f}%) · {dict(by)}")
        return

    if args.salvage:
        filled = 0
        for sha, row in prev.items():
            if row.get("items"):
                continue
            try:
                text = (TEXT_DIR / f"{sha}.txt").read_text(encoding="utf-8", errors="ignore")
            except Exception:  # noqa: BLE001
                continue
            got = items_from_lines(text)
            if got:
                row["items"] = got
                row["method"] = "lines"
                filled += 1
        payload = {"schema": "letsinsu.document_coverages.v1",
                   "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   "documents": prev}
        out_path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"줄 구조로 채운 문서 {filled}건 · 전체 {len(prev)}건")
        return

    index = load(INDEX, {})
    kinds = {k.strip() for k in args.kinds.split(",") if k.strip()}
    docs = [d for d in index.get("documents") or [] if not d.get("low_value") and d.get("doc_kind") in kinds]
    specs = load(DATA / "insu" / "document_specs.json", {}).get("documents") or {}
    tasks = []
    for d in docs:
        sha = d.get("sha256")
        if not sha:
            continue
        sp = specs.get(sha) or {}
        tasks.append({"sha": sha, "doc_kind": sp.get("doc_kind") or d.get("doc_kind"),
                      "insurer_id": sp.get("insurer_id") or d.get("insurer_id"),
                      "product_name": sp.get("product_name") or d.get("product_name"),
                      "sale_start": sp.get("sale_start") or d.get("sale_start"),
                      "source_url": d.get("source_url")})
    if not args.refresh:
        tasks = [t for t in tasks if t["sha"] not in prev or not prev[t["sha"]].get("items")]
    # 비교 화면에 쓰이는 보종(암·건강·뇌심장·치아 등)의 상품 문서를 먼저 처리한다
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from build_site_v3 import classify  # noqa: PLC0415
    except Exception:  # noqa: BLE001
        classify = None  # type: ignore

    SKIP_CATS = {"indemnity_health", "auto", "annuity_saving", "travel_leisure", "pet_insurance"}

    def prio(t: dict) -> tuple:
        cat = classify(t.get("product_name") or "") if classify else None
        # 담보별 금액 표가 없는 보종(실손·자동차·연금·여행·펫)은 뒤로 미룬다
        return (2 if cat in SKIP_CATS else (0 if cat else 1), "" if t.get("sale_start") else "1",
                _neg_date(t.get("sale_start")))

    tasks.sort(key=prio)
    if args.limit:
        tasks = tasks[: args.limit]
    print(f"대상 {len(tasks):,}건 · 이미 {len(prev):,}건 · 워커 {args.workers}", flush=True)

    result = dict(prev)
    t0 = time.time()
    stat = Counter()

    def flush() -> None:
        payload = {"schema": "letsinsu.document_coverages.v1",
                   "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   "documents": result}
        out_path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    with Pool(args.workers) as pool:
        for n, (sha, row) in enumerate(pool.imap_unordered(work, tasks, chunksize=2), 1):
            result[sha] = row
            stat[row.get("method") or "none"] += 1
            if n % 25 == 0:
                el = time.time() - t0
                print(f"  {n}/{len(tasks)} · {el:.0f}s · 남은 {el / n * (len(tasks) - n):.0f}s · {dict(stat)}", flush=True)
                flush()
    flush()
    with_items = sum(1 for r in result.values() if r.get("items"))
    print(f"저장 {len(result)}건 · 항목 있음 {with_items} ({with_items / max(len(result), 1) * 100:.1f}%) · {dict(stat)}")


if __name__ == "__main__":
    sys.exit(main())
