#!/usr/bin/env python3
"""
scripts/collect_korean_insu_live.py
렛츠인슈(Let's Insu) 실데이터 수집 및 법령·공시 교차검증 엔진
1. 금융감독원(fss.or.kr) 보험/분쟁조정 보도자료·소비자안내 실시간 수집
2. 32개 생·손보사 공식 공시실 카탈로그 & 260건 약관/사업방법서 문서 인덱스 동기화 (단일 진실 소스)
3. 렛츠로(pyw31337/law)의 보험 관련 실제 판례·국회 의안 교차 연결
4. 외부 실수집 vs 큐레이션 시드 원장 분리 기록
"""
from __future__ import annotations

import json
import re
import sqlite3
import ssl
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

KST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DEV_DIR = ROOT.parent


def ssl_ctx():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def fetch_text(url: str, timeout: int = 15) -> str:
    req = Request(url, headers={"User-Agent": "Mozilla/5.0 (LetsInsu/3.5)"})
    with urlopen(req, timeout=timeout, context=ssl_ctx()) as r:
        return r.read().decode("utf-8", errors="ignore")


def collect_fss_notices() -> list[dict]:
    """금융감독원 공식 보도자료·분쟁조정(보험 관련) 실시간 수집."""
    results: dict[str, dict] = {}
    queries = ["보험", "실손", "분쟁조정"]
    for kw in queries:
        try:
          for page_no in range(1, 13):  # 키워드당 최대 12쪽 — 새 글이 없으면 멈춘다(예전엔 1쪽만 읽어 28건)
            qs = urlencode({"menuNo": "200218", "searchCnd": "1", "searchWrd": kw, "pageIndex": page_no})
            url = f"https://www.fss.or.kr/fss/bbs/B0000188/list.do?{qs}"
            page = fetch_text(url, timeout=12)
            links = re.findall(r'<a[^>]+href="(/fss/bbs/B0000188/view\.do[^"]+)"[^>]*>(.*?)</a>', page, re.S)
            before = len(results)
            for href, raw_title in links:
                title = re.sub(r"<[^>]+>", " ", raw_title)
                title = re.sub(r"\s+", " ", title).strip()
                m = re.search(r"nttId=(\d+)", href)
                ntt_id = m.group(1) if m else href
                if not title or len(title) < 4:
                    continue
                results[ntt_id] = {
                    "id": f"fss:{ntt_id}",
                    "source": "fss.or.kr/B0000188",
                    "source_id": ntt_id,
                    "title": title,
                    "keyword": kw,
                    "url": "https://www.fss.or.kr" + href.replace("&amp;", "&"),
                    "provenance": "external_live_fss",
                }
            if len(results) == before:
                break
        except Exception as e:
            print(f"[warn] FSS fetch ({kw}) failed: {e}")
    return list(results.values())


NEWS_INSU_RAW = "https://raw.githubusercontent.com/pyw31337/insu/insu-archive/insu"  # 렛츠인슈 자체 아카이브의 작은 JSON(색인·체크포인트). 원문 텍스트는 2026-12-18 R2(letsinsu-text)로 이전


def _news_insu_json(name: str):
    """뉴스보드 data 브랜치의 보험 원장(공개 raw). 받지 못하면 None — 기존 파일을 그대로 둔다."""
    try:
        return json.loads(fetch_text(f"{NEWS_INSU_RAW}/{name}", timeout=30))
    except Exception as e:
        print(f"[warn] news:data insu/{name} 못 받음: {str(e)[:80]}")
        return None


def keep_local_providers(remote: dict, local: dict) -> dict:
    """원격 회사 목록에 없는, 이 저장소에서 직접 등록한 보험사(교보라이프플래닛 등)를 지우지 않는다."""
    rows = remote.setdefault("providers", [])
    have = {p.get("id") for p in rows}
    rows += [p for p in local.get("providers") or [] if p.get("id") not in have]
    remote["count"] = len(rows)
    return remote


def sync_provider_docs() -> tuple[list[dict], list[dict]]:
    """newsboard-local/news/data/insu 또는 기존 저장 데이터에서 32개 보험사 & 260건 약관 문서 인덱스 동기화."""
    nb_insu = DEV_DIR / "newsboard-local" / "news" / "data" / "insu"
    providers: list[dict] = []
    docs: list[dict] = []

    def _doc_count(payload) -> int:
        if not isinstance(payload, dict):
            return 0
        return len(payload.get("documents") or []) or int(payload.get("count") or 0)

    # 보험사 카탈로그는 원장 그대로 동기화
    _remote_catalog = _news_insu_json("provider_catalog.json")
    if _remote_catalog:
        _local_catalog = json.loads((DATA / "provider_catalog.json").read_text(encoding="utf-8")) \
            if (DATA / "provider_catalog.json").exists() else {}
        keep_local_providers(_remote_catalog, _local_catalog)
        (DATA / "provider_catalog.json").write_text(
            json.dumps(_remote_catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    # 문서 색인은 **0건으로 덮어쓰지 않는다**(2026-12 색인 소실 사고의 원인).
    # 로컬 색인이 있으면 그대로 유지하고, 비어 있을 때만 원격 색인을 받는다.
    _index_path = DATA / "insu_document_index.json"
    _local_index = None
    if _index_path.exists():
        try:
            _local_index = json.loads(_index_path.read_text(encoding="utf-8"))
        except Exception:
            _local_index = None
    _remote_index = _news_insu_json("document_index.json")
    if _doc_count(_local_index) > 0:
        print(f"[keep] 문서 색인 {_doc_count(_local_index)}건 유지 (원격 {_doc_count(_remote_index)}건)")
    elif _doc_count(_remote_index) > 0:
        _index_path.write_text(json.dumps(_remote_index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    else:
        print("[warn] 문서 색인이 비어 있고 원격에도 문서가 없습니다 — rebuild_document_index.py 로 복구하세요")
    prov_file = nb_insu / "provider_catalog.json"
    if not prov_file.exists():
        prov_file = DATA / "provider_catalog.json"
    if prov_file.exists():
        pdata = json.loads(prov_file.read_text(encoding="utf-8"))
        providers = pdata.get("providers") or []
        (DATA / "provider_catalog.json").write_text(
            json.dumps({"updated_at": datetime.now(KST).isoformat(), "count": len(providers), "providers": providers}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    doc_file = nb_insu / "document_index.json"
    from_nb = doc_file.exists() and _doc_count(json.loads(doc_file.read_text(encoding="utf-8"))) > 0
    if not from_nb:
        doc_file = DATA / "insu_document_index.json"
    if doc_file.exists():
        ddata = json.loads(doc_file.read_text(encoding="utf-8"))
        raw_docs = ddata.get("documents") or []
        docs = raw_docs  # 필드(제목·보험사·원문 URL)를 그대로 보존한다
        if from_nb and raw_docs:
            # 원격(아카이브) 색인만 이 서비스 색인으로 옮긴다. 로컬 색인은 덮어쓰지 않는다.
            (DATA / "insu_document_index.json").write_text(
                json.dumps(
                    {"updated_at": datetime.now(KST).isoformat(), "count": len(raw_docs), "documents": raw_docs},
                    ensure_ascii=False, indent=2,
                ) + "\n",
                encoding="utf-8",
            )
    return providers, docs


def crosslink_law_insurance() -> dict:
    """렛츠로(law) 원장에서 보험 관련 실제 판례·국회 의안 교차 연결."""
    linked_prec: list[dict] = []
    linked_bills: list[dict] = []

    # 1. local law repo or GitHub raw
    law_dir = DEV_DIR / "law" / "data"
    lawgo_data = None
    bills_data = None

    if (law_dir / "korean_lawgo_live.json").exists():
        lawgo_data = json.loads((law_dir / "korean_lawgo_live.json").read_text(encoding="utf-8"))
    else:
        try:
            lawgo_data = json.loads(fetch_text("https://raw.githubusercontent.com/pyw31337/law/main/data/korean_lawgo_live.json", timeout=15))
        except Exception:
            pass

    if (law_dir / "korean_bills_live.json").exists():
        bills_data = json.loads((law_dir / "korean_bills_live.json").read_text(encoding="utf-8"))
    else:
        try:
            bills_data = json.loads(fetch_text("https://raw.githubusercontent.com/pyw31337/law/main/data/korean_bills_live.json", timeout=15))
        except Exception:
            pass

    ins_re = re.compile(r"보험|실손|의료|건강보험|손해배상|면책|자동차")
    if lawgo_data:
        for p in lawgo_data.get("precedents_recent") or []:
            text = f"{p.get('case_name', '')} {p.get('holding', '')} {p.get('category', '')}"
            if ins_re.search(text):
                linked_prec.append({
                    "id": p.get("id"),
                    "source": p.get("source"),
                    "source_id": p.get("source_id"),
                    "case_name": p.get("case_name"),
                    "case_number": p.get("case_number"),
                    "judgment_date": p.get("judgment_date"),
                    "court": p.get("court"),
                    "official_url": p.get("official_url"),
                })

    if bills_data:
        for b in bills_data.get("bills") or []:
            if b.get("domain") == "보험·의료" or ins_re.search(b.get("bill_name", "")):
                linked_bills.append({
                    "id": b.get("id"),
                    "bill_no": b.get("bill_no"),
                    "bill_name": b.get("bill_name"),
                    "propose_dt": b.get("propose_dt"),
                    "proc_result": b.get("proc_result"),
                    "detail_link": b.get("detail_link"),
                })

    return {"precedents": linked_prec[:40], "bills": linked_bills[:40]}


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    now_kst = datetime.now(KST).isoformat()

    fss_notices = collect_fss_notices()
    providers, docs = sync_provider_docs()
    law_links = crosslink_law_insurance()

    # Load curated policy_terms_db.json
    pt_path = DATA / "policy_terms_db.json"
    curated_policies = []
    if pt_path.exists():
        curated_policies = json.loads(pt_path.read_text(encoding="utf-8")).get("policies") or []

    intel_payload = {
        "schema": "letsinsu.live_intel.v1",
        "updated_at": now_kst,
        "counts": {
            "fss_live_notices": len(fss_notices),
            "insurers_catalog": len(providers),
            "official_policy_docs": len(docs),
            "law_crosslinked_precedents": len(law_links["precedents"]),
            "law_crosslinked_bills": len(law_links["bills"]),
            "curated_claim_terms": len(curated_policies),
        },
        "fss_notices": fss_notices,
        "providers": providers,
        "law_crosslinks": law_links,
    }
    (DATA / "insu_live_intel.json").write_text(
        json.dumps(intel_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # Update SQLite DB cleanly
    db_path = DATA / "insurance_claim_engine.db"
    if db_path.exists():
        with sqlite3.connect(db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS fss_notices_live (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    keyword TEXT,
                    url TEXT
                )
            """)
            for n in fss_notices:
                conn.execute("INSERT OR REPLACE INTO fss_notices_live VALUES (?,?,?,?)",
                             (n["id"], n["title"], n["keyword"], n["url"]))
            conn.commit()

    print(
        f"[OK] FSS notices={len(fss_notices)}, providers={len(providers)}, docs={len(docs)}, "
        f"law_prec={len(law_links['precedents'])}, law_bills={len(law_links['bills'])}"
    )


if __name__ == "__main__":
    main()
