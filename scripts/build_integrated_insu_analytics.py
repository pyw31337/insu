#!/usr/bin/env python3
"""Integrate claims matrix, 32-insurer policy index, FSS advisories, and Let's Law
cross-links into risk & coverage readiness analytics for Let's Insu and Limery."""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

KST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

COVERAGE_THEMES: list[dict[str, Any]] = [
    {"id": "indemnity_medical", "label": "실손의료비(1~4세대)", "keywords": ["실손", "비급여", "도수치료", "백내장", "의료비", "통원", "입원"]},
    {"id": "major_disease", "label": "3대진단비(암·뇌·심장)", "keywords": ["암", "뇌졸중", "뇌혈관", "심근경색", "허혈성", "진단비", "면책기간", "감액"]},
    {"id": "daily_liability", "label": "일상생활배상책임", "keywords": ["일상생활배상", "배상책임", "누수", "일배책", "대물"]},
    {"id": "auto_driver", "label": "자동차·운전자", "keywords": ["자동차", "운전자", "교통사고", "대인", "자차", "음주"]},
    {"id": "care_dementia", "label": "치매·간병·고령", "keywords": ["치매", "간병", "장기간병", "요양", "고령", "연금"]},
    {"id": "life_disability", "label": "생명·재해·후유장해", "keywords": ["사망", "종신", "후유장해", "재해", "상해", "장해"]},
]


def _load(name: str, default: Any) -> Any:
    p = DATA / name
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def main() -> int:
    matrix = _load("claim_examination_matrix.json", {})
    providers = _load("provider_catalog.json", {})
    docs = _load("insu_document_index.json", {})
    live = _load("insu_live_intel.json", {})

    curated_terms = matrix.get("claim_scenarios") or matrix.get("matrix") or matrix.get("policies") or matrix.get("items") or []
    insurer_rows = providers.get("providers") or providers.get("insurers") or []
    doc_rows = docs.get("documents") or docs.get("items") or []
    fss_notices = live.get("fss_notices") or []
    law_cross = live.get("law_crosslinks") or {}
    linked_precs = law_cross.get("precedents") or []
    linked_bills = law_cross.get("bills") or []

    insurer_types = Counter(str(i.get("type") or i.get("sector") or "기타") for i in insurer_rows)
    doc_by_company = Counter(str(d.get("insurer") or d.get("company") or "기타") for d in doc_rows)

    theme_rows = []
    for theme in COVERAGE_THEMES:
        kws = theme["keywords"]
        m_docs = [d for d in doc_rows if any(k in json.dumps(d, ensure_ascii=False) for k in kws)]
        m_fss = [n for n in fss_notices if any(k in str(n.get("title") or "") for k in kws)]
        m_precs = [p for p in linked_precs if any(k in str(p.get("title") or "") for k in kws)]
        m_bills = [b for b in linked_bills if any(k in str(b.get("title") or "") for k in kws)]
        m_curated = [c for c in curated_terms if any(k in json.dumps(c, ensure_ascii=False) for k in kws)]

        risk_level = "높음(분쟁·주의빈발)" if (len(m_fss) + len(m_precs) >= 3) else "보통(상시점검)"
        theme_rows.append({
            "theme_id": theme["id"],
            "label": theme["label"],
            "risk_level": risk_level,
            "counts": {
                "official_policy_docs": len(m_docs),
                "fss_advisories": len(m_fss),
                "court_precedents": len(m_precs),
                "assembly_bills": len(m_bills),
                "curated_claim_guides": len(m_curated),
            },
            "sample_fss_alerts": [{"title": n.get("title"), "date": n.get("date"), "url": n.get("url")} for n in m_fss[:3]],
            "sample_precedents": [{"case_number": p.get("case_number"), "title": p.get("title"), "url": p.get("public_url")} for p in m_precs[:3]],
        })

    payload = {
        "schema": "letsinsu.integrated_analytics.v1",
        "generated_at": datetime.now(KST).isoformat(),
        "totals": {
            "insurers_catalog": len(insurer_rows),
            "official_policy_docs": len(doc_rows),
            "fss_advisories": len(fss_notices),
            "linked_precedents": len(linked_precs),
            "linked_bills": len(linked_bills),
            "curated_claim_terms": len(curated_terms),
        },
        "insurer_sectors": dict(insurer_types),
        "top_documented_insurers": dict(doc_by_company.most_common(10)),
        "coverage_analytics": theme_rows,
    }
    out = DATA / "integrated_insu_analytics.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] integrated_insu_analytics.json: themes={len(theme_rows)}, docs={len(doc_rows)}, fss={len(fss_notices)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
