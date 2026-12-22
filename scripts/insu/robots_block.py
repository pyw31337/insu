"""robots.txt 준수 — 수집하지 않는 호스트 목록과 요청 직전 확인.

두 단계로 막는다.
1. `is_blocked(url)`  확인된 금지 호스트(아래 표). 네트워크 없이 바로 판정한다.
2. `RobotsGate.allowed(url)`  표에 없는 호스트도 받기 직전에 robots.txt 를 읽어 확인한다.
   판정 규칙은 약관 카탈로그 수집기(terms/common.py)와 같다(RFC 9309: 4xx=규칙 없음, 5xx·무응답=전체 금지).

확인일
- 2026-12-15 pub.insure.or.kr / consumer.insure.or.kr  User-agent:* Disallow:/ (Yeti·daumoa 만 허용)
- 2026-12-22 www.idbins.com  User-agent:* Disallow:/ + 일부 경로만 Allow. 공시실(FWMAIV*)·기초서류 PDF 는 허용 목록에 없음
- 2026-12-20 file.hanwhalife.com  원문 PDF 서버 전체 금지
금지 호스트는 건너뛰고 공식 링크로만 안내한다. 이미 받은 자료는 이 모듈이 지우지 않는다.
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path
from urllib.parse import urlparse

# 수집기임을 숨기지 않는다(브라우저 위장 금지). 약관 카탈로그 수집기와 같은 이름을 쓴다.
UA = "LetsInsu-PublicDisclosureArchiver/1.0 (+https://pyw31337.github.io/insu/)"

BLOCKED_HOSTS = {
    "pub.insure.or.kr": "생명보험협회 공시실 — robots.txt 가 일반 크롤러 전면 금지",
    "consumer.insure.or.kr": "생명보험협회 소비자포털 — robots.txt 가 일반 크롤러 전면 금지",
    "www.idbins.com": "DB손해보험 — robots.txt 가 공시실 경로 수집을 금지",
    "idbins.com": "DB손해보험 — robots.txt 가 공시실 경로 수집을 금지",
    "file.hanwhalife.com": "한화생명 원문 서버 — robots.txt 가 전체 수집을 금지",
}


def is_blocked(url: str) -> bool:
    return (urlparse(url or "").hostname or "").lower() in BLOCKED_HOSTS


class RobotsGate:
    """URL 별 수집 허용 여부(호스트별 robots.txt 는 한 번만 읽는다)."""

    def __init__(self) -> None:
        sys.path.insert(0, str(Path(__file__).resolve().parent / "terms"))
        from common import PoliteClient  # noqa: PLC0415
        self._client = PoliteClient()
        self._lock = threading.Lock()

    def allowed(self, url: str) -> bool:
        if is_blocked(url):
            return False
        with self._lock:
            return self._client._robots_ok(url)
