#!/usr/bin/env python3
"""렛츠인슈 v2 정합성 검사(배포 전 게이트).

- 33개 보험사 카탈로그 / 로고 매니페스트 / 공시문서 색인 / 금감원·판례 연결의 **실측 건수** 확인
- 로고 파일이 실제 이미지인지(PIL 디코딩) 확인
- index.html 이 참조하는 자산·데이터 파일이 저장소에 있는지 확인
하나라도 어긋나면 종료코드 1.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
errors: list[str] = []
warn: list[str] = []


def load(name: str):
    p = DATA / name
    if not p.exists():
        errors.append(f"missing data file: {name}")
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        errors.append(f"invalid json {name}: {e}")
        return {}


catalog = load("provider_catalog.json")
providers = catalog.get("providers") or []
if len(providers) != 33:
    errors.append(f"provider_catalog: expected 33 providers, got {len(providers)}")
ids = {p["id"] for p in providers}

logos = load("insurer_logos.json")
lrows = logos.get("insurers") or []
if len(lrows) != len(providers):
    errors.append(f"insurer_logos: expected {len(providers)} rows, got {len(lrows)}")
collected = 0
for r in lrows:
    if r.get("file"):
        f = ROOT / r["file"]
        if not f.exists():
            errors.append(f"logo missing on disk: {r['file']}")
            continue
        try:
            with Image.open(f) as im:
                im.verify()
            collected += 1
        except Exception:  # noqa: BLE001
            if f.suffix == ".svg":
                txt = f.read_text(encoding="utf-8", errors="ignore")
                if "<svg" in txt.lower():
                    collected += 1
                else:
                    errors.append(f"invalid svg: {r['file']}")
            else:
                errors.append(f"invalid image: {r['file']}")
    else:
        if not r.get("fallback_reason"):
            warn.append(f"no logo & no reason: {r['id']} {r.get('insurer')}")
# 수집 파일 수는 실제 유효 파일 수로 갱신하는 것이 정본이다(수동 보완 로고 포함).
if logos.get("collected") != collected:
    warn.append(f"manifest collected={logos.get('collected')} but valid files={collected} (manifest 갱신 권장)")

docs = load("insu_document_index.json")
documents = docs.get("documents") or []
if len(documents) < 200:
    errors.append(f"document index too small: {len(documents)} (0건 회귀 의심)")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from doc_row_check import row_problem  # noqa: E402

for d in documents[:1000]:
    problem = row_problem(d)
    if problem:
        errors.append(problem)
        break

# 상품·판매기간 카탈로그 (data/insu_products_index.json + data/insu_products/*.json)
pindex = load("insu_products_index.json")
pcounts = pindex.get("counts") or {}
if not pindex:
    errors.append("missing product catalog: insu_products_index.json")
else:
    if pcounts.get("products", 0) < 1000:
        errors.append(f"product catalog too small: {pcounts.get('products')}")
    pdir = DATA / "insu_products"
    for row in pindex.get("insurers") or []:
        f = pdir / f"{row['id']}.json"
        if not f.exists():
            errors.append(f"product file missing: {row['id']}")
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            errors.append(f"bad product json {row['id']}: {e}")
            continue
        c = d.get("counts") or {}
        if c.get("products") != row.get("products") or c.get("versions") != row.get("versions"):
            errors.append(f"product count mismatch {row['id']}: index={row.get('products')}/{row.get('versions')} file={c.get('products')}/{c.get('versions')}")
        for p in (d.get("products") or [])[:50]:
            if not p.get("versions"):
                errors.append(f"product without versions: {row['id']} {p.get('name')}")
                break

intel = load("insu_live_intel.json")
counts = intel.get("counts") or {}
notices = intel.get("fss_notices") or []
if counts.get("fss_live_notices") and len(notices) != counts["fss_live_notices"]:
    errors.append(f"fss count mismatch: counts={counts.get('fss_live_notices')} list={len(notices)}")
law = intel.get("law_crosslinks") or {}
if not law.get("precedents"):
    errors.append("no law precedents linked")

matrix = load("claim_examination_matrix.json")
scen = matrix.get("claim_scenarios") or []
if len(scen) != 16:
    warn.append(f"claim scenarios: {len(scen)} (expected 16)")

html_raw = (ROOT / "index.html").read_text(encoding="utf-8")
# v3 홈은 카드의 href/src를 인라인 스크립트에서 조립한다 — <script> 안의 문자열은 건너뛰고
# 정적 마크업이 참조하는 자산만 검사한다.
html = re.sub(r"<script\b[^>]*>.*?</script>", "", html_raw, flags=re.S | re.I)
for ref in set(re.findall(r'(?:href|src)="(?!https?:|#|mailto:)([^"]+)"', html)):
    if ref.startswith("data:") or ref == "" or "${" in ref or "' +" in ref or '" +' in ref:
        continue
    path = ref.split("?", 1)[0].split("#", 1)[0]   # 캐시 버스팅 쿼리 제거
    if not (ROOT / path).exists():
        errors.append(f"index.html references missing file: {ref}")

# ---------- type_coverage vs 화면 상품 모집단 (홈 타일 cats.json·meta.json)
_cov = load("insu_type_coverage.json")
_cats = {c["id"]: c for c in load("site/cats.json")}
_meta_counts = (load("site/meta.json").get("counts") or {})
if (_cov.get("population") or {}).get("basis") != "screen_products":
    errors.append("type_coverage population.basis != screen_products")
for _label in ("products", "categorized", "versions", "insurers", "documents"):
    if (_cov.get("counts") or {}).get(_label) != _meta_counts.get(_label):
        errors.append(f"type_coverage counts.{_label} != site/meta.json")
for _row in _cov.get("categories") or []:
    _cat = _cats.get(_row.get("id"))
    if not _cat:
        errors.append(f"type_coverage unknown category: {_row.get("id")}")
        continue
    if (_row.get("products"), _row.get("versions"), _row.get("insurer_count"), _row.get("documents")) != (_cat.get("products"), _cat.get("versions"), _cat.get("insurer_count"), _cat.get("docs")):
        errors.append(f"type_coverage {_row.get("id")} != site/cats.json")

print(json.dumps({
    "providers": len(providers),
    "logos_collected": collected,
    "logos_fallback": len(lrows) - collected,
    "documents": len(documents),
    "products": pcounts.get("products", 0),
    "product_versions": pcounts.get("versions", 0),
    "product_doc_links": pcounts.get("documents", 0),
    "product_insurers": pcounts.get("insurers", 0),
    "fss_notices": len(notices),
    "precedents": len(law.get("precedents") or []),
    "bills": len(law.get("bills") or []),
    "claim_scenarios": len(scen),
    "errors": errors,
    "warnings": warn,
}, ensure_ascii=False, indent=1))
sys.exit(1 if errors else 0)
