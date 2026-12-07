#!/usr/bin/env python3
"""상품요약서·약관 발췌 텍스트의 조판 규칙 (렛츠인슈 v3).

원문은 PDF에서 뽑은 텍스트라
  · 줄바꿈이 공백으로 뭉개져 단어 중간에 공백이 생기고("무엇인 가요")
  · 문단 구분이 사라져 한 덩어리로 이어진다.
이 모듈은 그 두 가지를 규칙적으로 되살린다.

규칙
1) 단어 중간 공백 복원: 앞 글자가 한글 음절이고 공백 뒤 토큰이 조사·어미(1~2음절)면 붙인다.
   공백 뒤 1음절은 독립 단어 화이트리스트(이·그·저·더·안·못·등 …)가 아닌 한 붙인다.
2) 문장 분리: 마침표·물음표·느낌표 뒤. 소수점·날짜·목록번호는 경계 아님.
3) 문단 묶기: 문장 1~2개, 190자 이내. ◆/※/①/1)/Q/A 머리표는 새 문단.
4) to_paragraphs() → 문단 문자열 리스트. 렌더러는 문단마다 <p>.
"""
from __future__ import annotations
import re

_ENDINGS = {
    "가", "는", "은", "을", "를", "의", "에", "와", "과", "도", "만", "로", "며", "고", "서",
    "이", "란", "인", "한", "할", "함", "된", "될", "임", "음", "슴", "죠", "요",
    "가요", "나요", "는지", "는데", "지만", "면서", "으로", "에서", "에게", "부터", "까지",
    "보다", "처럼", "대로", "마다", "조차", "밖에", "이나", "라도", "여야", "해야",
    "합니", "됩니", "입니", "습니", "한다", "된다", "있다", "없다", "않고", "않는",
    "하며", "되고", "되어", "드리", "경우", "때문", "위해", "통해", "대해",
    "니다", "니까", "었습", "았습", "겠습", "었다", "았다", "겠다", "이다", "이며", "이고",
    "에는", "에도", "으로", "로는", "만은", "어서", "아서", "지만", "는데", "면서", "라고",
}
_STANDALONE_1 = set("이 그 저 더 덜 안 못 왜 또 꼭 잘 좀 다 및 등 약 전 후 시 분 초 개 원 명 건 곳 때 중 내 외 상 하 말 일 월 년 주 차 회 분 기".split())
_NOT_BOUNDARY = re.compile(r"(?:\d+\.\d+)|(?:\d{4}\.\s?\d{1,2}\.\s?\d{1,2}\.?)|(?:[A-Z]{1,4}\d*\.)")
_BULLET = re.compile(r"^\s*(?:◆|■|●|○|◎|▶|▷|※|\*|·|•|[-–—]\s|[①-⑳]|\d{1,2}[).]\s|Q\s?\d*\s?[.:：]|A\s?[.:：]|\[[^\]]{1,20}\])")

def _join_broken_words(text: str) -> str:
    def repl(m):
        tok = m.group(1)
        if len(tok) <= 2 and tok in _ENDINGS:
            return tok
        if len(tok) == 3 and tok in ("니다.", "습니다", "합니다", "됩니다", "입니다"):
            return tok
        return " " + tok
    # 앞 글자를 소비하지 않는 lookbehind — 연속된 후보를 모두 검사한다.
    for _ in range(3):
        text = re.sub(r"(?<=[가-힣]) ([가-힣]{2,3})(?=[\s.,?!)%]|$)", repl, text)
    return text

def normalize(text: str) -> str:
    t = (text or "").replace("\x00", " ").replace("\r", "\n")
    t = re.sub(r"[ \t\u00a0]+", " ", t)
    t = re.sub(r"\s*\n\s*", " ", t)
    t = re.sub(r"\s{2,}", " ", t)
    t = _join_broken_words(t.strip())
    # PDF에서 자간이 벌어진 숫자("ALL 1 0 0") 복원
    t = re.sub(r"(?<![\d.])(\d(?: \d)+)(?![\d.])", lambda m: m.group(1).replace(" ", ""), t)
    return t

def _sentences(text: str) -> list[str]:
    out, buf, i, n = [], "", 0, len(text)
    while i < n:
        ch = text[i]; buf += ch
        if ch in ".?!…":
            window = buf[-12:]
            if _NOT_BOUNDARY.search(window) and not window.rstrip().endswith("다."):
                i += 1; continue
            j = i + 1
            while j < n and text[j] == " ":
                j += 1
            if j < n and (text[j].isdigit() or text[j] in ")%·,]"):
                i += 1; continue
            out.append(buf.strip()); buf = ""; i = j; continue
        i += 1
    if buf.strip():
        out.append(buf.strip())
    return [s for s in out if s]

def _split_long(sentence: str, limit: int = 170) -> list[str]:
    if len(sentence) <= limit:
        return [sentence]
    parts, buf = [], ""
    for piece in re.split(r"(?<=[,\u00b7:;])\s+", sentence):
        if len(buf) + len(piece) + 1 > limit and buf:
            parts.append(buf.strip()); buf = piece
        else:
            buf = f"{buf} {piece}".strip()
    if buf:
        parts.append(buf.strip())
    return parts

def to_paragraphs(text: str, max_chars: int = 190, max_sentences: int = 2) -> list[str]:
    t = normalize(text)
    if not t:
        return []
    chunks = re.split(r"(?=\s*(?:◆|■|●|○|◎|▶|▷|※|[①-⑳]|\d{1,2}\)\s|Q\s?\d*\s?[.:：]|A\s?[.:：]))", t)
    paras = []
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        if _BULLET.match(chunk) and len(chunk) <= max_chars:
            paras.append(chunk); continue
        sent = _sentences(chunk)
        group, size = [], 0
        for s in sent:
            for piece in _split_long(s, max_chars):
                if group and (size + len(piece) > max_chars or len(group) >= max_sentences):
                    paras.append(" ".join(group)); group, size = [], 0
                group.append(piece); size += len(piece) + 1
        if group:
            paras.append(" ".join(group))
    # 기호·목록번호만 남은 쓰레기 문단 제거
    paras = [p for p in paras if re.sub(r"[\s\-–—·•QA0-9.()]+", "", p)]
    # 짧은 꼬리 문단은 앞 문단이 문장부호로 끝나지 않을 때만 붙인다(문장을 다시 합치지 않는다).
    merged = []
    for p in paras:
        if (
            merged
            and len(p) < 24
            and not _BULLET.match(p)
            and not re.search(r"[.?!…]$", merged[-1])
            and len(merged[-1]) + len(p) < max_chars + 40
        ):
            merged[-1] = f"{merged[-1]} {p}"
        else:
            merged.append(p)
    return merged

if __name__ == "__main__":
    import json, sys
    if len(sys.argv) > 1:
        d = json.load(open(sys.argv[1]))
        for p in to_paragraphs(d.get("excerpt", "")):
            print("[" + p + "]")
    else:
        sample = ("◆ 상품의 특이사항 및 보험가입 자격요건 ▶ 상품의 특이사항 Q1. 무배당 흥국생명 하이브리드온라인연금보험의 "
                  "특이사항은 무엇인 가요? 무배당 흥국생명 하이브리드온라인연금보험은 계약자별 맞춤형은퇴 설계로 연금수령기간과 "
                  "수준을 자유롭게 설계할 수 있는 연금상품 입니다. 무배당 흥국생명 하이브리드온라인연금보험은 가입 후 5년이내 "
                  "확정이율(연복리3.39%)이 적용되고, 가입 후 5년초과시 공시이율 (실세금리와 운용자산수익률에 연동)을적용하며, "
                  "금리하락시에도 최저보증이율(5년초과 10년이내 기간 동안은 연복리 1.0%, 10년을 초과하는 기간 동안은 연복리 "
                  "0.5%)을 보증하여 안정적인 연금수 령이 가능합니다. Q1. 계약자적립액이란 무엇인가요? 계약자적립액이란 이 계약의 "
                  "연금계약 순보험료(영업보험료에서 보장계약 순보험료, 계약체결비용 및 계약관리비용을 뺀 금액)를 납입일로부터 "
                  "일자계산에 의하여 공시이율로 적립한 금액을 말합니다. Q2. 계약자적립액이 변동하나요? 무배당 흥국생명 "
                  "하이브리드온라인연금보험은 금리연동형 상품으로 공시이율에 따라 계약자적립액을 적립하므로 공시이율 상승시에는 "
                  "계 약자적립액이 상승하고, 공시이율 하락시에는 계약자적립액도 하락합 니다.")
        for p in to_paragraphs(sample):
            print("[" + p + "]")
