"""직접 옮긴 값의 근거 문구가 원문에 그대로 있는지 확인한다.

문구가 '약관:'으로 시작하면 terms 로 지정한 약관에서, 아니면 상품요약서에서 찾는다.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

TEXT = Path(__file__).resolve().parents[2] / "data" / "insu" / "document_text"


def squeeze(s: str) -> str:
    return re.sub(r"[\s\x00-\x1f\x7f]+", "", s)


@lru_cache(maxsize=None)
def terms_text(sha: str) -> str:
    f = next(iter(TEXT.glob(f"{sha}*.txt")), None) if sha else None
    return squeeze(f.read_text(encoding="utf-8", errors="ignore")) if f else ""


def quoted(q: str, summary_squeezed: str, terms: str = "") -> bool:
    if q.startswith("약관:"):
        q, summary_squeezed = q[3:], terms_text(terms)
    return bool(q) and squeeze(q) in summary_squeezed
