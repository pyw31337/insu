#!/usr/bin/env python3
"""주계약 가입연령 읽기.

예전 방식은 '가입나이' 근처의 나이 범위를 모두 모았다. 그래서 연금개시나이(45~85세),
갱신계약 나이(71~90세), 특약 나이, 운전자연령 한정특약(만 21세 이상)이 가입연령으로 섞였다
(2026-12-22 정답 표본 120건 실측: 화면에 보인 값의 정확도 74.6%).

여기서는 요약서의 '가입나이' 항목에서 시작해 '가입한도·건강진단·특약' 앞까지만 읽고,
갱신계약 행과 연금개시나이는 버린다. 상품명이 심사유형(간편/일반)이나 종(1종·2종)을 밝히면
그 부분만 본다. 확실하지 않으면 값을 내지 않는다.
"""
from __future__ import annotations

import re

T = r"[~～∼\-–—­]"
HEAD = re.compile(r"(?:가\s?입\s?나\s?이|가입\s*연령)(?!\s*(?:에\s*따라|제한|는|가(?!\.)|의|별로|보험금|및\s*건강|제한 등|\)\s*및))")
STOP = re.compile(r"가입\s*한도|건강\s*진단|보험가입금액\s*한도|선택\s*특약|◆|적립형\s*계약|종신\s*전환|전환\s*시점|(?:종속|선택|의무부가)?\s*특약\s*(?:구분|구 분|보험기간)|[-•○]\s*\S{0,30}특약\S*\s*구\s*분|\d\)\s*(?:무배당)?\s*\S{0,20}\s*특약")
RANGE = re.compile(r"(?<![\d.])(\d{1,2})\s*세?\s*" + T + r"\s*(?:최고|최대|만)?\s*(?:만\s*)?(\d{2})(?![\d.,])(?!\s*(?:년|개월|일|만\s*원|억|회|%|형|,\d))(?!\s*세?\s*\d[\d.]*\s*%)")
MINMAX = re.compile(r"(?<![\d.])(\d{1,2})\s*세?\s*" + T + r"\s*(?:min|MIN|Min)\s*(?:\[([^\]]*)\]|\(((?:[^()]|\([^()]*\))*)\))")
FORMULA = re.compile(r"(?<![\d.])(\d{1,2})\s*세?\s*" + T + r"\s*만?\s*\(\s*(?:A|Y|X|연금|\d{2,3}\s*(?:세\s*)?[-–­]\s*보험)")
LOWHIGH = re.compile(r"(?:가입\s*최저\s*나이|최저\s*가입\s*나이)\s*[:：]?\s*만?\s*(\d{1,2})\s*세")
HIGHHEAD = re.compile(r"가입\s*최고\s*나이|최대\s*가입\s*나이|최고\s*가입\s*나이")
PENSION = re.compile(r"연금\s*(?:지급\s*)?개시\s*(?:가능\s*)?나이")
NOTE_PENSION = "상한은 연금개시나이에 따라 다름"
NOTE_TERM = "상한은 보험기간에 따라 다름"


def _clean(text: str) -> str:
    t = re.sub(r"[\x00-\x1f\u00a0]", " ", text or "")
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"비 갱 신 형", "비갱신형", t)
    t = re.sub(r"갱 신 형", "갱신형", t)
    t = re.sub(r"세(?:\s*세)+", "세", t)        # 겹쳐 찍힌 글자('세 세세')
    t = re.sub(r"년(?:\s*납?년)+", "년", t)
    # 태아 상품의 '17세 ~ 47세(다만, 여성에 한함)'은 어머니 나이다
    t = re.sub(r"\d{2}\s*세\s*" + T + r"\s*\d{2}\s*세\s*\(\s*다만,?\s*여성에\s*한함\s*\)", " ", t)
    # '0세(태아포함) ~ 15세' — 설명 괄호가 범위를 끊으면 하한 0세를 놓치고 다음 행의 1세를 쓰게 된다
    t = re.sub(r"(\d\s*세)\s*\(\s*태아[^()]{0,12}\)(?=\s*" + T + ")", r"\1", t)
    return t


def _drop_renewal(seg: str) -> str:
    """'갱신계약' 행부터 다음 '최초계약'·종 구분 앞까지 버린다."""
    # 최초가입계약과 재가입계약이 한 표에 있으면(실손) 처음 나오는 '최초계약' 나이만 새로 가입하는 나이다
    if re.search(r"최초\s*가입\s*계약", seg) and re.search(r"재가입\s*계약", seg):
        first = re.search(r"최초\s*계약\s*[:：][^~～∼]{0,20}" + T + r"\s*(?:만\s*)?\d{2}\s*세", seg)
        if first:
            return first.group(0)
    seg = re.sub(r"\(\s*갱신\s*[:：][^)]*\)", " ", seg)
    return re.sub(r"(?<!최초계약 )갱신\s*(?:후\s*)?계약.*?(?=최초\s*계약(?!\s*시)|$)", " ", seg)


def _drop_pension(seg: str) -> str:
    """연금개시나이 값(45세~85세)은 가입나이가 아니다."""
    return re.sub(PENSION.pattern + r"[^\d]{0,25}\d{2}\s*세?\s*" + T + r"\s*(?:만\s*)?\d{2,3}\s*세?", " ", seg)


def _part(seg: str, name: str) -> str:
    """상품명이 '2종'처럼 종을 밝히고 항목도 종별로 나뉘어 있으면 그 종만."""
    m = re.search(r"(?<!\d)([1-9])종", name)
    if m:
        n = m.group(1)
        heads = [(x.start(), x.group(1)) for x in re.finditer(r"(?<![\d(·~])([1-9])종\s*[(:_]", seg)]
        rg = RANGE.search(seg) or LOWHIGH.search(seg)
        lh = LOWHIGH.search(seg)
        begin = min(x.start() for x in (rg, lh) if x) if rg else 0
        if len({h for _, h in heads}) > 1 and heads[0][0] < begin:
            for i, (pos, h) in enumerate(heads):
                if h == n:
                    end = next((p for p, k in heads[i + 1:] if k != n), len(seg))
                    if RANGE.search(seg[pos:end]) or LOWHIGH.search(seg[pos:end]):
                        return seg[pos:end]
    return seg


def _labelled(seg: str, label: str, other: str) -> str:
    """행 이름(간편심사형/일반심사형, 갱신형/비갱신형)별로 나이가 따로 적힌 표에서 한쪽 행만 모은다."""
    marks = [(m.start(), bool(re.fullmatch(label, m.group(0)))) for m in re.finditer(f"(?:{label})|(?:{other})", seg)]
    mine = theirs = ""
    for i, (pos, is_mine) in enumerate(marks):
        part = seg[pos: marks[i + 1][0] if i + 1 < len(marks) else len(seg)]
        if RANGE.search(part):
            if is_mine:
                mine += " " + part
            else:
                theirs += " " + part
    return mine if mine and theirs else seg


SIMPLE = r"간편\s*(?:심사|가입|고지)\s*형?|\d{3,4}\s*간편\S{0,6}"
GENERAL = r"일반\s*(?:심사|가입|고지)\s*형?"
RENEWAL = r"(?<!비)(?<!형, )갱신형(?!\))|\(갱신형\)"
NONRENEWAL = r"비갱신형"


def _rows(seg: str, name: str) -> str:
    general = re.search(GENERAL, name)
    if general:
        seg = _labelled(seg, GENERAL, SIMPLE)
    elif re.search(r"간편|유병", name):
        seg = _labelled(seg, SIMPLE, GENERAL)
    else:
        seg = _labelled(seg, GENERAL, SIMPLE)
    if "비갱신" in name and not re.search(r"(?<!비)갱신형", name):
        seg = _labelled(seg, NONRENEWAL, RENEWAL)
    elif "갱신형" in name and "비갱신" not in name:
        seg = _labelled(seg, RENEWAL, NONRENEWAL)
    return seg


def _unit_follows(seg: str, end: int) -> bool:
    return bool(re.match(r"\s*세", seg[end: end + 3]))


def _pairs(seg: str) -> list[tuple[int, int]]:
    out = []
    for m in RANGE.finditer(seg):
        lo, hi = int(m.group(1)), int(m.group(2))
        if lo < 15 and "세" not in m.group(0) and not _unit_follows(seg, m.end()):
            continue
        if lo < hi and hi - lo >= 5 and hi >= 15:
            out.append((lo, hi))
    for m in MINMAX.finditer(seg):
        ups = [int(x) for x in re.findall(r"(?<![\d.])(\d{2,3})(?=\s*(?:세|,|$))", m.group(2) or m.group(3) or "")]
        ups = [u for u in ups if int(m.group(1)) < u <= 99]
        if ups:
            out.append((int(m.group(1)), max(ups)))
    return out


def _variant(pairs: list[tuple[int, int]], name: str, seg: str = "") -> list[tuple[int, int]]:
    """간편심사형 상품인데 일반심사형 나이(만15세~)와 함께 적힌 표면 간편심사형 쪽만."""
    lows = {p[0] for p in pairs}
    if re.search(r"간편\s*(?:심사|가입|고지)", name) and not re.search(GENERAL, name) and min(lows) < 20 and max(lows) >= 20:
        return [p for p in pairs if p[0] >= 20]
    if re.search(r"일반\s*(?:심사|가입|고지)", name) and min(lows) < 20 and max(lows) >= 20:
        return [p for p in pairs if p[0] < 20]
    if "간편" in seg and not re.search(r"간편|유병", name) and min(lows) < 20 and max(lows) >= 30:
        return [p for p in pairs if p[0] < 20]
    return pairs


def main_age(text: str, name: str = "") -> tuple[list[int] | None, str, str]:
    """(나이, 설명, 근거). 못 읽으면 (None, '', '')."""
    t = _clean(text)
    found = []
    for m in HEAD.finditer(t):
        if re.search(r"(?:특약|나이가|나이\(|최저|최대|최고)\s*$", t[max(0, m.start() - 8): m.start()]) and not LOWHIGH.match(t[max(0, m.start() - 3):]):
            continue
        win = t[m.start(): m.start() + 1800]
        win = _part(win, name)
        first = min([x.start() for x in (RANGE.search(win), MINMAX.search(win), FORMULA.search(win), LOWHIGH.search(win)) if x] or [-1])
        if not 0 <= first <= 420 or re.search(r"니다", win[:first]):
            continue
        # 산모 특약처럼 특약 이름만 늘어선 표의 나이는 주계약 나이가 아니다
        if "특약" not in name and re.match(r"(?:가입\s*나이|가입\s*연령)\s*(?:\S+특약Ⅱ?\s+){2,}", win):
            continue
        s = STOP.search(win, first)
        win = win[: s.start()] if s else win[:1200]
        body = _rows(_drop_renewal(_drop_pension(win)), name)
        ev = win[:110].strip()
        lh = LOWHIGH.search(body)
        rg = RANGE.search(body)
        if lh and HIGHHEAD.search(body) and (not rg or lh.start() < rg.start()):
            lo = int(lh.group(1))
            tail = body[HIGHHEAD.search(body).end():]
            ups = [int(x) for x in re.findall(r"(?<!\d)(\d{2})\s*세(?!\s*(?:만기|납))", tail)]
            ups = [u for u in ups if lo < u <= 99]
            if ups:
                pairs = [(lo, max(ups))]
            elif PENSION.search(tail):
                return [lo, 0], NOTE_PENSION, ev
            else:
                continue
        else:
            fm = FORMULA.search(body)
            pairs = _pairs(body)
            if fm and (not pairs or fm.start() < RANGE.search(body).start() if RANGE.search(body) else True):
                note = NOTE_TERM if "보험" in fm.group(0) else NOTE_PENSION
                if not pairs or PENSION.search(win):
                    cap = re.search(r"최대\s*(\d{2})\s*세\s*까지", body)
                    return [int(fm.group(1)), int(cap.group(1)) if cap else 0], "" if cap else note, ev
        if not pairs:
            continue
        found.append((pairs, ev, body))
        if len(found) >= 3:
            break
    if not found:
        m = re.search(r"가입\s*(?:나이|연령)\s*[:：]?\s*전\s*연령", t)
        return (None, "제한 없음", t[m.start(): m.start() + 80]) if m else (None, "", "")
    pairs, ev, seg = found[0]
    want_general = re.search(r"일반\s*(?:심사|가입|고지)", name)
    want_simple = not want_general and re.search(r"간편\s*(?:심사|가입|고지)", name)
    if want_general and min(p[0] for p in pairs) >= 20:
        pairs, ev = next(((p, e) for p, e, _ in found if min(x[0] for x in p) < 20), (pairs, ev))
    if want_simple and max(p[0] for p in pairs) < 20:
        pairs, ev = next(((p, e) for p, e, _ in found if 20 <= min(x[0] for x in p) <= 40), (pairs, ev))
    pairs = _variant(pairs, name, seg)
    lo = min(p[0] for p in pairs)
    # 시작 나이가 크게 다른 행은 갱신·재가입 나이다(예: 최초 20~75세, 갱신 30~90세)
    hi = max(p[1] for p in pairs if p[0] <= lo + 5)
    for p in sorted(pairs):
        if p[1] > hi and ("갱신" not in seg or p[0] > hi):
            hi = p[1]
    return [lo, hi], "", ev
