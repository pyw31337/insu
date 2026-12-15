"""robots.txt 가 일반 크롤러를 전면 금지(Disallow: /)해 수집하지 않는 호스트 목록.

확인일 2026-12-15:
- pub.insure.or.kr      (생명보험협회 공시실)  User-agent:* Disallow:/  (Yeti·daumoa 만 허용)
- consumer.insure.or.kr (생명보험협회 소비자포털) 동일
수집기는 요청 전에 `is_blocked(url)` 를 확인하고, 금지 호스트는 건너뛰고 공식 링크로만 안내한다.
"""
from __future__ import annotations

from urllib.parse import urlparse

BLOCKED_HOSTS = {
    "pub.insure.or.kr": "생명보험협회 공시실 — robots.txt 가 일반 크롤러 전면 금지",
    "consumer.insure.or.kr": "생명보험협회 소비자포털 — robots.txt 가 일반 크롤러 전면 금지",
}


def is_blocked(url: str) -> bool:
    return (urlparse(url).hostname or "").lower() in BLOCKED_HOSTS
