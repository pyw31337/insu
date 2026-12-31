#!/usr/bin/env python3
"""data/missing-queue.json 을 렛츠 원장 연결 계약(lets.missing_queue.v1)에 따라 검증한다."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
QUEUE = ROOT / "data" / "missing-queue.json"
SERVICE = "insu"

REQUIRED = {
    "id", "name", "entity_kind", "owner", "source_service", "context_url",
    "count", "status", "reason", "first_seen", "last_seen",
}
ALLOWED = REQUIRED | {"raw_id", "context_snippet", "candidates", "ext"}
STATUSES = {"open", "resolved", "ambiguous", "rejected"}
REASONS = {"not_found", "ambiguous", "stale", "invalid"}
WS = re.compile("[\t\n\u000b\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]+")


def normalize(value: str, kind: str) -> str:
    text = WS.sub(" ", unicodedata.normalize("NFKC", value).lower()).strip(" ")
    if kind == "metro_station" and len(text) > 1 and text.endswith("역"):
        text = text[:-1].strip(" ")
    return text


def item_id(service: str, kind: str, name: str) -> str:
    raw = f"{service}|{kind}|{normalize(name, kind)}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def validate(doc: object) -> list[str]:
    if not isinstance(doc, dict):
        return ["큐 최상위 값은 객체여야 합니다"]
    errors: list[str] = []
    if doc.get("schema") != "lets.missing_queue.v1":
        errors.append("schema가 lets.missing_queue.v1이 아닙니다")
    if doc.get("service") != SERVICE:
        errors.append(f"service가 {SERVICE}가 아닙니다")
    try:
        updated = datetime.fromisoformat(doc.get("updated_at", ""))
        if updated.tzinfo is None:
            errors.append("updated_at에 시간대가 없습니다")
    except (TypeError, ValueError):
        errors.append("updated_at이 올바른 시각이 아닙니다")
    items = doc.get("items")
    if not isinstance(items, list):
        return errors + ["items가 배열이 아닙니다"]

    seen: set[str] = set()
    dart_seen: dict[tuple[str, str], str] = {}
    for index, item in enumerate(items):
        label = f"items[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{label}: 객체가 아닙니다")
            continue
        missing = sorted(k for k in REQUIRED if k not in item or item[k] is None or item[k] == "")
        extra = sorted(set(item) - ALLOWED)
        if missing:
            errors.append(f"{label}: 필수 필드 누락 {missing}")
        if extra:
            errors.append(f"{label}: ext 밖에 정의되지 않은 필드 {extra}")
        if missing:
            continue
        for field in REQUIRED - {"count"}:
            if not isinstance(item[field], str) or not item[field].strip():
                errors.append(f"{label}: {field}는 비어 있지 않은 문자열이어야 합니다")
        if not all(isinstance(item[f], str) and item[f].strip() for f in REQUIRED - {"count"}):
            continue
        expected = item_id(SERVICE, item["entity_kind"], item["name"])
        if item["id"] != expected:
            errors.append(f"{label}: id {item['id']} != {expected}")
        if expected in seen:
            errors.append(f"{label}: 중복 항목 {item['name']}")
        seen.add(expected)
        if item["source_service"] != SERVICE:
            errors.append(f"{label}: source_service가 {SERVICE}가 아닙니다")
        if item["status"] not in STATUSES:
            errors.append(f"{label}: 허용되지 않은 status {item['status']}")
        if item["reason"] not in REASONS:
            errors.append(f"{label}: 허용되지 않은 reason {item['reason']}")
        if isinstance(item["count"], bool) or not isinstance(item["count"], int) or item["count"] < 1:
            errors.append(f"{label}: count는 1 이상의 정수여야 합니다")
        parsed = urlparse(item["context_url"])
        if parsed.scheme not in {"https", "http"} or not parsed.netloc:
            errors.append(f"{label}: context_url이 올바른 URL이 아닙니다")
        try:
            first = date.fromisoformat(item["first_seen"])
            last = date.fromisoformat(item["last_seen"])
            if first > last:
                errors.append(f"{label}: first_seen이 last_seen보다 늦습니다")
        except ValueError:
            errors.append(f"{label}: first_seen 또는 last_seen이 올바른 날짜가 아닙니다")
        candidates = item.get("candidates")
        if item["status"] == "ambiguous" or item["reason"] == "ambiguous" or "candidates" in item:
            if not isinstance(candidates, list) or any(
                not isinstance(c, dict) or not c.get("id") for c in candidates
            ):
                errors.append(f"{label}: candidates 형식이 올바르지 않습니다")
        if "context_snippet" in item and not isinstance(item["context_snippet"], str):
            errors.append(f"{label}: context_snippet은 문자열이어야 합니다")
        ext = item.get("ext", {})
        if not isinstance(ext, dict):
            errors.append(f"{label}: ext는 객체여야 합니다")
            continue
        if "aliases" in ext and (
            not isinstance(ext["aliases"], list)
            or any(not isinstance(a, str) or not a.strip() for a in ext["aliases"])
        ):
            errors.append(f"{label}: ext.aliases는 문자열 배열이어야 합니다")
        if "dart_corp_code" in ext:
            code = ext["dart_corp_code"]
            if not isinstance(code, str) or not re.fullmatch(r"\d{8}", code):
                errors.append(f"{label}: ext.dart_corp_code는 8자리 문자열이어야 합니다")
            else:
                key = (item["owner"], code)
                if key in dart_seen:
                    errors.append(f"{label}: 같은 DART 코드의 중복 항목 {dart_seen[key]}")
                dart_seen[key] = item["name"]
    return errors


def main() -> int:
    doc = json.loads(QUEUE.read_text(encoding="utf-8"))
    errors = validate(doc)
    for error in errors:
        print(error)
    if errors:
        return 1
    print(f"data/missing-queue.json 검증 통과: {len(doc['items'])}건")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
