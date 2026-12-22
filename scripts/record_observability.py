#!/usr/bin/env python3
"""Publish genuine observability metrics for Let's Insu, separating external live collection from persisted ledger snapshots."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
now = datetime.now(timezone.utc)

source_terms = DATA / "policy_terms_db.json"
intel_path = DATA / "insu_live_intel.json"
docs_path = DATA / "insu_document_index.json"

terms_payload = json.loads(source_terms.read_text(encoding="utf-8")) if source_terms.exists() else {}
policies = terms_payload.get("policies") or []
intel = json.loads(intel_path.read_text(encoding="utf-8")) if intel_path.exists() else {}
intel_counts = intel.get("counts") or {}

fss_count = int(intel_counts.get("fss_live_notices") or 0)
providers_count = int(intel_counts.get("insurers_catalog") or 0)
# 문서 수는 색인 파일 자체에서 센다(원장 단일 소스). intel counts 가 낡았을 수 있다.
docs_count = int(intel_counts.get("official_policy_docs") or 0)
if docs_path.exists():
    try:
        _idx = json.loads(docs_path.read_text(encoding="utf-8"))
        docs_count = len(_idx.get("documents") or []) or int(_idx.get("count") or 0)
    except (OSError, json.JSONDecodeError):
        pass
law_prec_count = int(intel_counts.get("law_crosslinked_precedents") or 0)
law_bills_count = int(intel_counts.get("law_crosslinked_bills") or 0)

external_fetched = fss_count + law_prec_count + law_bills_count
persisted_verified = len(policies) + docs_count + providers_count
published_total = external_fetched + persisted_verified

out = DATA / "observability" / "latest.json"
prev_ext = None
if out.exists():
    try:
        prev_counts = json.loads(out.read_text(encoding="utf-8")).get("counts") or {}
        prev_ext = prev_counts.get("external_fetched")
    except (OSError, json.JSONDecodeError):
        pass
increment = max(0, external_fetched - int(prev_ext)) if isinstance(prev_ext, (int, float)) else external_fetched

# 품질 이슈는 색인에 표시된 실제 건수다(index_repair.py 가 매일 다시 센다).
_docs = json.loads(docs_path.read_text(encoding="utf-8")).get("documents") or [] if docs_path.exists() else []
truncated_docs = sum(1 for d in _docs if d.get("truncated"))
unreadable_docs = sum(1 for d in _docs if d.get("text_quality"))
quality_issues = truncated_docs + unreadable_docs

result = {
    "schema": "lets_observability_v1",
    "run_id": f"insu-{now.strftime('%Y%m%dT%H%M%SZ')}",
    "observed_at": now.isoformat(),
    "service_id": "insu",
    "source": "fss.or.kr + 32_korean_insurers_catalog + law(crosslink)",
    "stages": {
        "collect": {
            "status": "success" if external_fetched > 0 else "partial",
            "ok": external_fetched,
            "external_fetched": external_fetched,
            "ledger_verified": persisted_verified,
            "artifact": True,
        },
        "analyze": {
            "status": "success" if (law_prec_count or docs_count) else "not_started",
            "ok": docs_count + law_prec_count + law_bills_count,
            "detail": "Official insurer document index & law precedent/bill cross-links",
        },
        "quality": {
            "status": "partial" if quality_issues else "success",
            "quality_issue_count": quality_issues,
            "truncated_docs": truncated_docs,
            "unreadable_docs": unreadable_docs,
            "detail": "Documents whose extracted text is cut off, garbled or empty",
        },
        "publish": {"status": "success", "artifact": True},
    },
    "counts": {
        "records": published_total,
        "external_fetched": external_fetched,
        "fss_live_notices": fss_count,
        "insurers_catalog": providers_count,
        "official_policy_docs": docs_count,
        "law_crosslinked_precedents": law_prec_count,
        "law_crosslinked_bills": law_bills_count,
        "curated_claim_terms": len(policies),
        "published_total": published_total,
        "increment": increment,
    },
    "artifacts": {
        "ledger": hashlib.sha256(source_terms.read_bytes()).hexdigest() if source_terms.exists() else "",
        "live_intel": hashlib.sha256(intel_path.read_bytes()).hexdigest() if intel_path.exists() else "",
        "docs_index": hashlib.sha256(docs_path.read_bytes()).hexdigest() if docs_path.exists() else "",
    },
    "note": "External FSS advisories, insurer disclosure documents, and Let's Law insurance cross-links separated from curated ledger.",
}
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Insu observability recorded: external_fetched={external_fetched}, persisted={persisted_verified}, published_total={published_total}")
