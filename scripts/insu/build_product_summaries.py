#!/usr/bin/env python3
"""상품 요약본 생성기 — 전 상품의 요약서를 구조화해 `data/site/summary/<k>.json` 을 만든다.

2026-12-18 신설. 배경: '상품 요약'이 pdftotext 텍스트 620자 발췌라 표가 뭉개지고 문장이
중간에서 끊겼다(사용자 지적). 여기서는 `product_summary.py` 의 조판 인식 파서로 요약서를
① 가입대상 ② 핵심 보장 ③ 자기부담금·지급한도 ④ 주요 면책 ⑤ 감액 ⑥ 유의사항 ⑦ 특이사항
으로 나눠 저장하고, '전문 보기'에는 요약서 구획 전체(문단·표)를 담는다.

구조
    문서 단위 캐시   data/insu/document_summaries.json   (sha256 → 구조화 결과)
    상품 단위 결과   data/site/summary/<k>.json          (화면이 읽는 요약본)

원칙
- 원문(요약서 PDF 조판)에서 읽은 것만 쓴다. 새 문장을 만들지 않는다.
- 문서는 상품 이름·판매기간·문서종류로 골라, 남의 상품 요약서를 붙이지 않는다.
- 문서 캐시는 증분이다(--once: 새 문서만). 매일 파이프라인이 호출해도 비용이 늘지 않는다.

사용
    python3 scripts/insu/build_product_summaries.py --once --limit 300 --workers 6
    python3 scripts/insu/build_product_summaries.py --refresh --workers 6
    python3 scripts/insu/build_product_summaries.py --products-only     # 캐시만으로 상품 요약 재구성
    python3 scripts/insu/build_product_summaries.py --kpi
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
INDEX = DATA / "insu_document_index.json"
TEXT_DIR = DATA / "insu" / "document_text"
MANUAL_TEXT_DIR = DATA / "insu" / "manual_text"
RAW_DIR = DATA / "insu" / "raw_documents"
DOC_CACHE = DATA / "insu" / "document_summaries.json"
SITE_PRODUCT = DATA / "site" / "product"
SITE_SUMMARY = DATA / "site" / "summary"
ARCHIVE_BRANCH = "origin/insu-archive"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import product_summary as ps  # noqa: E402
from build_site_v3 import same_product_name  # noqa: E402

DOC_LABEL = {"product_summary": "상품요약서", "business_method": "사업방법서", "policy_terms": "약관"}


def load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def load_doc_cache() -> dict:
    """문서 캐시 — 예전 형식(schema 키가 섞인 파일)도 읽어 낸다."""
    data = load(DOC_CACHE, {})
    docs = data.get("documents") if isinstance(data, dict) else {}
    return {k: v for k, v in (docs or {}).items() if isinstance(v, dict)}


def norm_name(s: str) -> str:
    return re.sub(r"[^0-9a-z가-힣]", "", (s or "").lower())


# ---------------------------------------------------------------- 원문 텍스트 확보
def ensure_text(shas: list[str]) -> dict:
    """로컬에 없는 색인 텍스트를 insu-archive 브랜치에서 꺼내 캐시한다.

    렛츠인슈 원문 텍스트는 저장소 용량 때문에 main 이 아니라 `insu-archive` 브랜치에 있다.
    로컬 워커(맥)에는 대부분 내려와 있지만, 다른 기기에서 돌릴 때는 여기서 채운다.
    """
    got = {"local": 0, "archive": 0, "missing": 0}
    need = [s for s in shas if not (TEXT_DIR / f"{s}.txt").exists() and not (MANUAL_TEXT_DIR / f"{s}.txt").exists()]
    for s in shas:
        if (TEXT_DIR / f"{s}.txt").exists() or (MANUAL_TEXT_DIR / f"{s}.txt").exists():
            got["local"] += 1
    if not need:
        return got
    # 2026-12-18: 원문 텍스트 본 저장소가 Cloudflare R2 로 옮겨졌다(insu-archive 브랜치는 동결).
    # R2 공개 URL 을 먼저 읽고, 실패하면 레거시 브랜치에서 git show 로 꺼낸다.
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        import r2_archive  # noqa: PLC0415  (같은 디렉터리 스크립트)
    except Exception:  # noqa: BLE001
        r2_archive = None
    for sha in need:
        text = ""
        if r2_archive is not None:
            try:
                text = r2_archive.fetch_text(sha, timeout=30)
            except Exception:  # noqa: BLE001
                text = ""
        if text:
            (TEXT_DIR / f"{sha}.txt").write_text(text, encoding="utf-8")
            got["archive"] += 1
            continue
        try:
            p = subprocess.run(
                ["git", "show", f"{ARCHIVE_BRANCH}:insu/document_text/{sha}.txt"],
                cwd=ROOT, capture_output=True, timeout=30)
            if p.returncode == 0 and p.stdout:
                (TEXT_DIR / f"{sha}.txt").write_bytes(p.stdout)
                got["archive"] += 1
            else:
                got["missing"] += 1
        except Exception:  # noqa: BLE001
            got["missing"] += 1
    return got


def doc_source(doc: dict) -> tuple[str, str]:
    sha = doc.get("sha256") or ""
    raw = RAW_DIR / f"{sha}.bin"
    txt = TEXT_DIR / f"{sha}.txt"
    if not txt.exists() and (MANUAL_TEXT_DIR / f"{sha}.txt").exists():
        txt = MANUAL_TEXT_DIR / f"{sha}.txt"
    return (str(raw) if raw.exists() else ""), (str(txt) if txt.exists() else "")


# ---------------------------------------------------------------- 문서 단위 구조화
ALLOW_PDF = True


def summarize_doc(doc: dict) -> dict:
    raw, txt = doc_source(doc)
    meta = {"kind": DOC_LABEL.get(doc.get("doc_kind"), "문서"), "name": doc.get("product_name")}
    out = ps.extract_file(raw or None, txt or None, meta, allow_pdf=ALLOW_PDF)
    out["doc_kind"] = doc.get("doc_kind")
    out["product_name"] = doc.get("product_name")
    out["insurer_id"] = doc.get("insurer_id")
    out["sale_start"] = doc.get("sale_start")
    out["source_url"] = doc.get("source_url")
    out["text_url"] = doc.get("archive_raw_url") or doc.get("text_url")
    out["text_chars"] = doc.get("text_chars")
    out["score"] = ps.score(out)
    return out


def _init_worker(allow_pdf: bool):
    global ALLOW_PDF
    ALLOW_PDF = allow_pdf


def _worker(doc):
    return doc.get("sha256"), summarize_doc(doc)


def text_sig(sha: str) -> str:
    """같은 요약서가 여러 sha 로 중복 수집된 경우를 걸러내기 위한 텍스트 지문."""
    p = TEXT_DIR / f"{sha}.txt"
    if not p.exists() and (MANUAL_TEXT_DIR / f"{sha}.txt").exists():
        p = MANUAL_TEXT_DIR / f"{sha}.txt"
    try:
        raw = p.read_bytes()[:6000]
    except Exception:  # noqa: BLE001
        return ""
    return hashlib.md5(raw).hexdigest()


def build_doc_cache(docs: list[dict], workers: int, refresh: bool) -> dict:
    cache = load_doc_cache()
    docs_by_sha = {d["sha256"]: d for d in docs if d.get("sha256")}
    # 로컬에 없는 텍스트를 먼저 채운다
    stat = ensure_text(list(docs_by_sha))
    # 이미 계산한 문서와 본문이 같은 문서는 결과를 복사한다(같은 요약서의 중복 수집분)
    by_sig: dict[str, str] = {}
    for sha, res in cache.items():
        if (res or {}).get("stats", {}).get("blocks"):
            sig = text_sig(sha)
            if sig:
                by_sig.setdefault(sig, sha)
    reused = 0
    todo = []
    for sha, d in docs_by_sha.items():
        if not refresh and sha in cache and (cache[sha] or {}).get("stats", {}).get("blocks"):
            continue
        sig = text_sig(sha)
        if sig and sig in by_sig and not refresh:
            src = cache.get(by_sig[sig]) or {}
            if src:
                cache[sha] = {**src, "product_name": d.get("product_name"),
                              "insurer_id": d.get("insurer_id"), "sale_start": d.get("sale_start"),
                              "source_url": d.get("source_url"),
                              "text_url": d.get("archive_raw_url") or d.get("text_url"),
                              "text_chars": d.get("text_chars"), "duplicate_of": by_sig[sig]}
                reused += 1
                continue
        todo.append(d)
    if reused:
        print(f"같은 본문 문서 {reused:,}건은 결과 복사", flush=True)
    print(f"대상 문서 {len(docs_by_sha):,}건 · 캐시 {len(cache):,}건 · 계산 {len(todo):,}건 "
          f"(텍스트 로컬 {stat['local']:,} · 아카이브 {stat['archive']:,} · 없음 {stat['missing']:,})", flush=True)
    if not todo:
        return cache

    t0 = time.time()

    def save():
        payload = {
            "schema": "letsinsu.document_summaries.v1",
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "documents": cache,
        }
        DOC_CACHE.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    if workers <= 1:
        for n, d in enumerate(todo, 1):
            sha, res = _worker(d)
            cache[sha] = res
            if n % 50 == 0:
                save()
                print(f"  {n}/{len(todo)} … {time.time() - t0:.0f}s", flush=True)
    else:
        from multiprocessing import Pool  # noqa: PLC0415

        with Pool(processes=workers, initializer=_init_worker, initargs=(ALLOW_PDF,)) as pool:
            for n, (sha, res) in enumerate(pool.imap_unordered(_worker, todo, chunksize=4), 1):
                cache[sha] = res
                if n % 50 == 0:
                    save()   # 중간 저장 — 실행이 잘려도 계산분을 잃지 않는다
                    print(f"  {n}/{len(todo)} … {time.time() - t0:.0f}s", flush=True)
    save()
    return cache


# ---------------------------------------------------------------- 상품 단위 합성
def product_docs(detail: dict, index_docs: list[dict], by_code: dict, by_name: dict,
                 wanted_only: bool = False) -> list[dict]:
    """상품 하나에 붙일 수 있는 색인 문서 — 요약서 링크·코드·상품명으로 찾는다.

    build_site_v3 의 summary_docs 만 쓰면, 판매기간 문서 링크에 없는 요약서
    (예: KB개인용자동차보험)를 놓쳐 남의 상품(다이렉트) 요약서를 붙이게 된다.
    """
    names = [detail.get("n") or ""] + list(detail.get("variants") or [])
    out: list[dict] = []
    seen: set[str] = set()

    def add(d: dict):
        sha = d.get("sha256")
        if sha and sha not in seen:
            seen.add(sha)
            out.append(d)

    for sdoc in detail.get("summary_docs") or []:
        text = sdoc.get("text") or ""
        sha = text.rsplit("/", 1)[-1].replace(".txt", "")
        if sha:
            add({"sha256": sha})
    for code in detail.get("codes") or []:
        for d in by_code.get(f"{detail.get('i')}|{code}", []):
            add(d)
    for nm in names:
        for d in by_name.get((detail.get("i"), norm_name(nm)), []):
            # 직접 받은 문서는 이름이 똑같은 상품에만 붙인다(Ⅰ·Ⅱ, 심사형만 다른 상품과 섞이지 않게)
            if d.get("origin") != "manual" or d.get("product_name") == detail.get("n"):
                add(d)
    return out


def doc_priority(doc: dict, names: list[str]) -> tuple:
    """상품에 붙일 문서 순위 — 이름이 같은 요약서, 최근 판매분, 텍스트 많은 순."""
    nm = norm_name(doc.get("product_name") or "")
    same = 0
    for n in names:
        nn = norm_name(n)
        if nn and nm == nn:
            same = 0
            break
        if nn and nm and (nn in nm or nm in nn):
            same = min(same or 9, 1)
        else:
            same = 4
    kind = {"product_summary": 0, "business_method": 1, "policy_terms": 2}.get(doc.get("doc_kind"), 3)
    sale = int((doc.get("sale_start") or "0000-00-00").replace("-", "") or 0)
    return (same, kind, -sale, -(doc.get("text_chars") or 0))


FRAG = re.compile(r"^(?:하여|반면|또한|그러나|따라서|한편|다만|이 경우|위 경우|즉|및|그 밖|때문에|그래서|으로|에서|부터|까지|에는|에도|같은|해당)")


def _clean_lead(text: str, sections: list[dict]) -> str:
    """요약 첫 문장 — 조각('반면 …')으로 시작하면 다음 문장·구획 문단으로 넘어간다."""
    text = (text or "").strip()
    if re.match(r"^(?:Q\s*\d*\s*[.:：]|A\s*[).:：]|[▲△※])", text) or "상품요약서" in text[:40]:
        text = ""
    if text and not FRAG.match(text) and len(text) >= 15:
        return text
    boiler = re.compile(r"상품요약서는|참조하시길|참조하시기|예금자보호법|보호한도|상품의 주요 내용만을")
    for sec in sections or []:
        for p in sec.get("p") or []:
            p = p.strip()
            if not (25 <= len(p) <= 300):
                continue
            if FRAG.match(p) or boiler.search(p):
                continue
            if re.search(r"(개 인 용|구\s+분\s+가입|\d{4,}\s*,)", p):
                continue
            return p
    return ""


BOILER = re.compile(r"상품요약서는|참조하시길|참조하시기|예금자보호법|보호한도|상품의 주요 내용만을")


def _clean_items(items, min_len: int = 14) -> list[str]:
    """문장처럼 읽히는 항목만 남긴다 — 조각('반면 …', '하여 …')과 표 잔해를 버린다."""
    out: list[str] = []
    for x in items or []:
        x = (x or "").strip()
        if len(x) < min_len or len(x) > 400:
            continue
        if FRAG.match(x) or BOILER.search(x):
            continue
        if x.endswith((",", "·", "(", ":", "~")) or re.search(r"(개 인 용|구\s+분\s+가입)", x):
            continue
        if x not in out:
            out.append(x)
    return out


BEN_STOP = {"정의", "보상범위", "특징", "목적", "대상", "취지", "용어", "내용", "보장", "담보", "특약", "주계약"}
BEN_JUNK = re.compile(r"보험료|적용\s*이율|위험률|배당|해약\s*환급금|산출\s*기초|적용\s*위험|공시\s*이율|부리\s*이율|구성|예시|납입\s*방법")


def _clean_benefits(items) -> list[dict]:
    out: list[dict] = []
    for b in items or []:
        n = (b.get("n") or "").strip()
        if len(n) < 2 or len(n) > 32 or n.replace(" ", "") in BEN_STOP:
            continue
        if BEN_JUNK.search(n):
            continue
        if n not in [x["n"] for x in out]:
            out.append(b)
    return out


def _fmt_amount(v: dict) -> str:
    won = v.get("won")
    if won:
        if won >= 100_000_000:
            eok, rest = divmod(won, 100_000_000)
            man = rest // 10_000
            return f"{eok:,}억" + (f" {man:,}만원" if man else "원")
        if won >= 10_000:
            man, rest = divmod(won, 10_000)
            return f"{man:,}만" + (f" {rest:,}원" if rest else "원")
        return f"{won:,}원"
    if v.get("pct"):
        return f"가입금액의 {v['pct']}%"
    return ""


def _cov_benefits(detail: dict, limit: int = 8) -> list[dict]:
    """표준 담보 축 값(detail.cov)에서 핵심 보장을 채운다 — 요약서 표를 못 읽은 상품용."""
    out: list[dict] = []
    for key, v in (detail.get("cov") or {}).items():
        name = (v.get("name") or "").strip()
        if not name:
            continue
        item = {"n": name[:32]}
        amt = _fmt_amount(v)
        if amt:
            item["a"] = amt
        raw = (v.get("raw") or "").strip()
        if 20 <= len(raw) <= 200:
            item["d"] = raw
        if item["n"] not in [x["n"] for x in out]:
            out.append(item)
        if len(out) >= limit:
            break
    return out


def compose(detail: dict, docs: list[dict], cache: dict) -> dict | None:
    names = [detail.get("n") or ""] + list(detail.get("variants") or [])
    rows = []
    for d in docs:
        if not same_product_name(d.get("product_name"), names):
            continue
        sha = d.get("sha256") or ""
        s = cache.get(sha)
        if not s or s.get("score", 0) < 2:
            continue
        rows.append((doc_priority(d, names), d, s))
    if not rows:
        return None
    rows.sort(key=lambda x: x[0])
    # 남의 상품 요약서(이름 불일치)는 품질이 확실히 좋을 때만 쓴다
    best_pri, best_doc, best = rows[0]
    for pri, d, s in rows:
        if pri[0] >= 4 and best_pri[0] < 4:
            break
        if s.get("score", 0) > best.get("score", 0) + 6:
            best_pri, best_doc, best = pri, d, s
    out = {
        "k": detail.get("k"),
        "src": {
            "kind": DOC_LABEL.get(best_doc.get("doc_kind"), "문서"),
            "doc": best_doc.get("product_name") or "",
            "sale": best_doc.get("sale_start") or "",
            "sha": best_doc.get("sha256") or "",
            "url": best_doc.get("source_url") or "",
            "text": best_doc.get("archive_raw_url") or best_doc.get("text_url") or "",
            "match": "same" if best_pri[0] == 0 else ("near" if best_pri[0] == 1 else "other"),
            "method": best.get("src_method") or "",
        },
        "lead": _clean_lead(best.get("lead") or "", best.get("sections") or []),
        "elig": _clean_items(best.get("elig"), 12),
        "benefits": _clean_benefits(best.get("benefits")) or _cov_benefits(detail),
        "limits": _clean_items(best.get("limits"), 14),
        "excl": _clean_items(best.get("excl"), 18),
        "reduc": _clean_items(best.get("reduc"), 18),
        "caution": _clean_items(best.get("caution"), 14),
        "feat": _clean_items(best.get("feat"), 18),
        "sections": _cap_sections(best.get("sections") or []),
        "spec": best.get("spec") or {},
        "score": best.get("score", 0),
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    return out


def _cap_sections(sections: list[dict], limit: int = 3200) -> list[dict]:
    """전문 보기 본문 상한 — 상품 5천 개 × 긴 전문은 사이트 배포물을 너무 무겁게 한다."""
    out: list[dict] = []
    total = 0
    for s in sections:
        if total >= limit:
            break
        ps: list[str] = []
        for p in (s.get("p") or [])[:6]:
            if total + len(p) > limit:
                break
            ps.append(p)
            total += len(p)
        out.append({"h": s.get("h") or "", "p": ps, "t": (s.get("t") or [])[:2]})
    return out


def drop_wrong_summaries() -> int:
    """이름이 전혀 다른 상품의 문서로 만든 옛 요약을 지운다(롯데손보 줄 번호 코드로 잘못 이어진 것 등)."""
    n = 0
    for f in SITE_SUMMARY.glob("*.json"):
        detail = load(SITE_PRODUCT / f.name, {})
        src = (load(f, {}).get("src") or {}).get("doc")
        if detail.get("k") and not same_product_name(src, [detail.get("n") or "", *(detail.get("variants") or [])]):
            f.unlink()
            n += 1
    return n


def build_products(cache: dict, only: str = "", limit: int = 0) -> dict:
    SITE_SUMMARY.mkdir(parents=True, exist_ok=True)
    index = load(INDEX, {})
    docs = [d for d in (index.get("documents") or []) if d.get("sha256") and not d.get("low_value")]
    by_code: dict[str, list[dict]] = {}
    by_name: dict[tuple, list[dict]] = {}
    for d in docs:
        for code in d.get("codes") or []:
            by_code.setdefault(f"{d.get('insurer_id')}|{code}", []).append(d)
        by_name.setdefault((d.get("insurer_id"), norm_name(d.get("product_name") or "")), []).append(d)
    stat = Counter()
    files = sorted(SITE_PRODUCT.glob("*.json"))
    if only:
        files = [f for f in files if f.stem == only]
    if limit:
        files = files[:limit]
    written = 0
    for f in files:
        detail = load(f, {})
        if not detail.get("k"):
            continue
        cand: list[dict] = []
        for d in product_docs(detail, docs, by_code, by_name):
            sha = d.get("sha256")
            if sha in cache:
                cand.append({**cache[sha], "sha256": sha, **{k: d.get(k) for k in
                             ("doc_kind", "product_name", "sale_start", "source_url", "text_chars")
                             if d.get(k)}})
                if not cand[-1].get("archive_raw_url"):
                    cand[-1]["archive_raw_url"] = d.get("archive_raw_url") or d.get("text_url")
        summ = compose(detail, cand, cache)
        if not summ:
            stat["no_summary"] += 1
            continue
        out_path = SITE_SUMMARY / f"{detail['k']}.json"
        # LLM 승급분 보존 — 같은 문서로 만든 요약이라도 로컬 LLM 이 검증까지 통과해 올린 결과를
        # 매일의 규칙 재생성이 덮어쓰면 승급이 사라진다(2026-12-18 LLM 파이프라인 연결 시).
        # 되돌리려면 해당 요약에 "llm_keep": false 를 넣으면 다음 재생성에서 규칙 결과로 돌아간다.
        prev = load(out_path, {}) if out_path.exists() else {}
        prev_src = prev.get("src") or {}
        if (prev_src.get("method") == "llm" and prev_src.get("sha") == summ["src"].get("sha")
                and prev.get("llm_keep", True)):
            stat["kept_llm"] += 1
            written += 1
            continue
        out_path.write_text(json.dumps(summ, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        written += 1
        stat["written"] += 1
        stat[f"src_{summ['src']['match']}"] += 1
        stat[f"kind_{summ['src']['kind']}"] += 1
        if summ.get("elig"):
            stat["elig"] += 1
        if len(summ.get("benefits") or []) >= 3:
            stat["benefits3"] += 1
        if summ.get("excl"):
            stat["excl"] += 1
        if summ.get("reduc"):
            stat["reduc"] += 1
        if len(summ.get("sections") or []) >= 3:
            stat["sections3"] += 1
    return {"written": written, **stat}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="새 문서만 계산(일일 실행)")
    ap.add_argument("--refresh", action="store_true", help="이미 계산한 문서도 다시 계산")
    ap.add_argument("--limit", type=int, default=0, help="이번 실행에서 계산할 문서 수 상한")
    ap.add_argument("--workers", type=int, default=max(1, min(6, (os.cpu_count() or 2) - 1)))
    ap.add_argument("--products-only", action="store_true", help="문서 캐시만으로 상품 요약 재구성")
    ap.add_argument("--only", default="", help="상품 키 하나만")
    ap.add_argument("--product-limit", type=int, default=0)
    ap.add_argument("--kpi", action="store_true")
    ap.add_argument("--manual", action="store_true", help="직접 받은 문서(import_manual_docs.py)·대량 수집 묶음(import_bulk.py)이 붙은 상품만 다시 만든다")
    ap.add_argument("--no-pdf", action="store_true", help="PDF 조판 대신 색인 텍스트로만 구조화(빠른 전수 처리)")
    ap.add_argument("--pdf-only", action="store_true", help="PDF 조판이 있는 문서만 다시 계산(품질 승급)")
    ap.add_argument("--for-products", action="store_true",
                    help="상품 화면이 실제로 연결하는 요약서 문서만 계산(전체 색인 대신)")
    args = ap.parse_args()

    global ALLOW_PDF
    ALLOW_PDF = not args.no_pdf
    index = load(INDEX, {})
    docs = [d for d in (index.get("documents") or []) if d.get("sha256") and not d.get("low_value")
            and d.get("doc_kind") in ("product_summary", "business_method")]
    if args.manual:
        print(f"남의 문서로 만든 요약 삭제 {drop_wrong_summaries()}건")
        docs = [d for d in docs if d.get("origin") == "manual" or d.get("text_pack")]
        mine = {(d.get("insurer_id"), d.get("product_name")) for d in docs}
        keys = [p["k"] for p in (load(f, {}) for f in SITE_PRODUCT.glob("*.json")) if (p.get("i"), p.get("n")) in mine] if docs else []
        cache = build_doc_cache(docs, 1, False) if docs else {}
        done = sum(build_products(cache, only=k)["written"] for k in keys)
        print(json.dumps({"직접 받은 문서": len(docs), "상품": len(keys), "요약": done}, ensure_ascii=False))
        return 0
    if args.for_products:
        by_code_all: dict[str, list[dict]] = {}
        by_name_all: dict[tuple, list[dict]] = {}
        for d in docs:
            for code in d.get("codes") or []:
                by_code_all.setdefault(f"{d.get('insurer_id')}|{code}", []).append(d)
            by_name_all.setdefault((d.get("insurer_id"), norm_name(d.get("product_name") or "")), []).append(d)
        wanted: set[str] = set()
        for f in SITE_PRODUCT.glob("*.json"):
            try:
                detail = json.loads(f.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            for d in product_docs(detail, docs, by_code_all, by_name_all):
                if d.get("sha256"):
                    wanted.add(d["sha256"])
        docs = [d for d in docs if d.get("sha256") in wanted]
    if args.pdf_only:
        docs = [d for d in docs if (RAW_DIR / f"{d['sha256']}.bin").exists()]
        print(f"PDF가 있는 문서 {len(docs):,}건", flush=True)
        print(f"상품 화면이 참조하는 요약 문서 {len(docs):,}건", flush=True)
    cache = load_doc_cache()
    if not args.products_only:
        todo = [d for d in docs if args.refresh or args.pdf_only or d["sha256"] not in cache]
        if args.limit:
            todo = todo[: args.limit]
        if todo:
            cache = build_doc_cache(todo, args.workers, args.refresh or args.pdf_only)
        else:
            print(f"새로 계산할 문서 없음(캐시 {len(cache):,}건)", flush=True)
    result = build_products(cache, only=args.only, limit=args.product_limit)
    print(json.dumps({"ok": True, "documents": len(cache), **result}, ensure_ascii=False), flush=True)
    if args.kpi:
        scores = [v.get("score", 0) for v in cache.values()]
        print(f"문서 평균 품질점수 {sum(scores) / max(len(scores), 1):.1f}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
