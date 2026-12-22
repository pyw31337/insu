"""공시문서 색인 행 검증 (check_consistency 에서 사용).

텍스트를 뽑을 수 없는 바이너리(extractor == binary_metadata_only)는 글자 수가 0 인 것이 정상이다.
그 외 행은 sha256 과 text_chars 가 모두 있어야 한다. sha256 은 어떤 행이든 필수다.
"""
from __future__ import annotations

BINARY_ONLY = "binary_metadata_only"


def row_problem(row: dict) -> str | None:
    """문제가 있으면 사유 문자열, 없으면 None."""
    if not row.get("sha256"):
        return "document row missing sha256"
    if row.get("extractor") == BINARY_ONLY:
        return None
    if row.get("text_quality") == "empty":   # 빈 원문으로 이미 표시된 문서(재추출 대상)
        return None
    if not row.get("text_chars"):
        return "document row missing text_chars"
    return None
