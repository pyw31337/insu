#!/usr/bin/env python3
"""data/insu_document_index.json 재구축 (P0 — 2026-12 색인 0건 복구).

왜 필요한가
- `insu-archive` 브랜치에 `insu/document_text/*.txt` 273건이 있는데, `document_extract.py` 는
  커밋하지 않는 `raw_documents/*.bin` 을 훑어서 main 저장소에서는 index 가 0건이 되었고,
  `collect_korean_insu_live.py:sync_provider_docs()` 가 그 0건을 원장에 덮어써 색인이 사라졌다.
- 이 스크립트는 **남아 있는 텍스트 원본**에서 색인을 다시 만든다(텍스트가 곧 근거).
- main 저장소에 텍스트가 없으면 `insu-archive` 브랜치에서 받아온다(git 또는 GitHub API).

사용
    python3 scripts/insu/rebuild_document_index.py                 # 로컬 data/insu/document_text 사용
    python3 scripts/insu/rebuild_document_index.py --from-archive  # 없으면 insu-archive 브랜치에서 내려받기
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = DATA / "insu_document_index.json"
ARCHIVE_RAW = "https://pub-20fe4e60828440bda576eb7483739b9a.r2.dev/archive"  # R2 letsinsu-text (2026-12-18)
LEGACY_RAW = "https://raw.githubusercontent.com/pyw31337/insu/insu-archive/insu"


def load_providers() -> list[dict]:
    p = DATA / "provider_catalog.json"
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8")).get("providers") or []


def classify(text: str) -> tuple[list[str], list[str]]:
    kinds = []
    for label, terms in {
        "policy_terms": ["약관", "보통약관", "특별약관"],
        "product_summary": ["상품요약서", "상품설명서"],
        "business_method": ["사업방법서"],
        "sale_disclosure": ["판매기간", "판매중지", "상품공시"],
    }.items():
        if any(t in text for t in terms):
            kinds.append(label)
    dates = sorted(set(re.findall(r"(?:19|20)\d{2}[./-]\d{1,2}(?:[./-]\d{1,2})?", text)))
    return kinds or ["unclassified"], dates[:40]


def guess_title(text: str) -> str:
    head = text[:300]
    t = head.split("|", 1)[0] if "|" in head else (head.split("\n", 1)[0] if "\n" in head else head)
    t = re.sub(r"\s+", " ", t).strip(" -·:：>")
    if 2 <= len(t) <= 60:
        return t
    # 메뉴 텍스트가 섞인 경우: 제목처럼 보이는 문서명(약관·공시 등)을 찾는다
    m = re.search(r"([가-힣A-Za-z0-9()·\-\s]{3,40}?(?:약관|상품요약서|상품설명서|사업방법서|공시|상품목록|약관해설|보장내용))", head)
    if m:
        cand = m.group(1).strip(" -·>")
        if len(cand) >= 4:
            return cand[:60]
    return t[:60] + ("…" if len(t) > 60 else "")


def insurer_of(text: str, url: str | None, providers: list[dict]) -> dict | None:
    if url:
        host = url.split("/")[2] if "://" in url else ""
        for p in providers:
            if host and host in (p.get("official_url") or ""):
                return {"id": p["id"], "insurer": p["insurer"]}
    head = text[:4000]
    best = None
    for p in providers:
        name = p["insurer"]
        if name in head:
            # 긴 이름 우선(예: '농협손해보험' > '농협')
            if best is None or len(name) > len(best[1]["insurer"]):
                best = (name, {"id": p["id"], "insurer": name})
    return best[1] if best else None


def fetch_archive_texts(dest: Path) -> None:
    """insu-archive 브랜치의 document_text 와 checkpoint 를 받아온다(없을 때만)."""
    dest.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            ["git", "clone", "--depth", "1", "--branch", "insu-archive", "--filter=blob:none", "--sparse",
             "https://github.com/pyw31337/insu.git", str(dest / "_repo")],
            check=True, capture_output=True, timeout=180,
        )
        subprocess.run(["git", "sparse-checkout", "set", "insu/document_text", "insu/bootstrap_checkpoint.json"],
                       cwd=dest / "_repo", check=True, capture_output=True, timeout=180)
        (dest / "_repo" / "insu").rename(dest / "insu") if (dest / "insu").exists() is False else None
        return
    except Exception as e:  # noqa: BLE001
        print(f"[warn] git clone 실패({type(e).__name__}) — GitHub API 로 시도", file=sys.stderr)
    api = "https://api.github.com/repos/pyw31337/insu/contents/insu/document_text?ref=insu-archive"
    with urllib.request.urlopen(urllib.request.Request(api, headers={"User-Agent": "LetsInsu/3.0"}), timeout=60) as r:
        listing = json.loads(r.read().decode())
    for item in listing:
        if not item["name"].endswith(".txt"):
            continue
        with urllib.request.urlopen(item["download_url"], timeout=60) as r:
            (dest / item["name"]).write_bytes(r.read())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text-dir", default=str(DATA / "insu" / "document_text"))
    ap.add_argument("--checkpoint", default=str(DATA / "insu" / "bootstrap_checkpoint.json"))
    ap.add_argument("--from-archive", action="store_true", help="텍스트가 없으면 insu-archive 브랜치에서 받기")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    text_dir = Path(args.text_dir)
    ck_path = Path(args.checkpoint)
    if args.from_archive and not (ck_path.exists() and any(text_dir.glob("*.txt"))):
        tmp = Path(tempfile.mkdtemp(prefix="insu-archive-"))
        print(f"insu-archive 에서 내려받는 중 → {tmp}")
        fetch_archive_texts(tmp)
        cand = tmp / "insu"
        if (cand / "document_text").exists():
            text_dir, ck_path = cand / "document_text", cand / "bootstrap_checkpoint.json"
        else:
            text_dir, ck_path = tmp, tmp / "bootstrap_checkpoint.json"
    if not text_dir.exists():
        print(f"[error] 텍스트 폴더가 없습니다: {text_dir}", file=sys.stderr)
        return 2

    url_by_sha: dict[str, str] = {}
    if ck_path.exists():
        try:
            seen = json.loads(ck_path.read_text(encoding="utf-8")).get("seen") or {}
            for url, sha in seen.items():
                if isinstance(sha, str):
                    url_by_sha.setdefault(sha, url)
        except Exception:  # noqa: BLE001
            pass

    providers = load_providers()
    files = sorted(text_dir.glob("*.txt"))
    docs = []
    for f in files:
        sha = f.stem
        text = f.read_text(encoding="utf-8", errors="ignore")
        kinds, dates = classify(text)
        low = len(text) < 300 or bool(re.search(r"doesn't work properly|We're sorry|Access Denied|403 Forbidden|페이지를 찾을 수|서비스 접근 제한|서비스 이용 안내", text[:600], re.I))
        url = url_by_sha.get(sha)
        ins = insurer_of(text, url, providers)
        docs.append({
            "sha256": sha,
            "title": guess_title(text),
            "format": "html_text" if "<" not in text[:200] else "html_or_binary",
            "text_chars": len(text),
            "snippet": re.sub(r"\s+", " ", text)[:400],
            "low_value": low,
            "document_kinds": kinds,
            "date_candidates": dates,
            "insurer_id": (ins or {}).get("id"),
            "insurer": (ins or {}).get("insurer"),
            "source_url": url,
            "text_url": f"{ARCHIVE_RAW}/document_text/{sha}.txt",
            "indexed_at": datetime.now(timezone.utc).isoformat(),
        })

    kinds_count: dict[str, int] = {}
    for d in docs:
        for k in d["document_kinds"]:
            kinds_count[k] = kinds_count.get(k, 0) + 1
    with_insurer = sum(1 for d in docs if d["insurer"])
    payload = {
        "schema": "letsinsu.document_index.v2",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "source": "r2:letsinsu-text/archive/document_text",
        "count": len(docs),
        "counts": {
            "documents": len(docs),
            "with_insurer": with_insurer,
            "text_extracted": sum(1 for d in docs if d["text_chars"]),
            "low_value": sum(1 for d in docs if d["low_value"]),
            "kinds": kinds_count,
            "total_text_chars": sum(d["text_chars"] for d in docs),
        },
        "documents": docs,
    }
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in payload["counts"].items() if k != "kinds"}, ensure_ascii=False))
    print("kinds:", json.dumps(kinds_count, ensure_ascii=False))
    print(f"→ {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
