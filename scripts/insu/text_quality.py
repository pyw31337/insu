"""추출 텍스트 품질 판정 — 수집기·색인·재추출이 같은 기준을 쓴다.

2026-12-22 전수 대조(8,952건)에서 드러난 문제를 색인이 스스로 드러내게 한다.
- 15만 자에서 잘린 약관이 truncated=False 로 기록됨
- 글꼴 매핑이 깨진 PDF 텍스트가 정상 문서로 기록됨
"""
from __future__ import annotations

import re

# 안전 상한. 실제 약관은 수십만~수백만 자다. 여기에 닿으면 truncated 로 표시한다.
MAX_TEXT = 5_000_000
# 2026-12-22 이전 수집기의 상한. 글자 수가 정확히 이 값이면 잘린 문서다.
LEGACY_MAX_TEXT = 150_000

_SPACE = re.compile(r"\s+")
_HANGUL = re.compile(r"[가-힣]")
# 정상 문서에 나오는 글자: 한글·자모·ASCII·일반 문장부호·한자·원문자·전각
_NORMAL = re.compile(r"[가-힣ㄱ-ㆎ\u1100-\u11ff!-~\u00a0-\u00ff\u2000-\u27bf\u3000-\u303f\u3200-\u33ff\u4e00-\u9fff\uff00-\uffef]")


def text_problem(text: str) -> str | None:
    """'empty'(거의 빈 텍스트) · 'garbled'(글자 깨짐) · None(정상)."""
    body = _SPACE.sub("", text or "")
    if len(body) < 10:
        return "empty"
    if len(body) < 100:
        return None
    if len(_HANGUL.findall(body)) / len(body) >= 0.2:
        return None
    if len(_NORMAL.findall(body)) / len(body) < 0.8:
        return "garbled"
    return None


def is_truncated(chars: int | None) -> bool:
    return (chars or 0) == LEGACY_MAX_TEXT or (chars or 0) >= MAX_TEXT
