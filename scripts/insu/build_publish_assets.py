"""배포 직전에 만드는 파생 파일 — 저장소에 커밋하지 않고 pages.yml 이 매 배포마다 새로 만든다.

1) data/site/docs_light.json : 문서 색인(14MB)에서 화면이 쓰는 값만 추린 목록
2) sitemap.xml · robots.txt  : 검색엔진용 주소 목록(공개 페이지 + 상품 상세)

실행: python3 scripts/insu/build_publish_assets.py
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
SITE = "https://pyw31337.github.io/insu"
SNIPPET = 90


def light_docs(index: dict) -> dict:
    """열 이름을 한 번만 적는 행 배열. claim.html 의 unpackDocs 와 열 순서가 같다."""
    ins: list[str] = []
    kinds: list[str] = []

    def ref(pool: list[str], v: str) -> int:
        if v not in pool:
            pool.append(v)
        return pool.index(v)

    rows = []
    for d in index.get("documents") or []:
        rows.append([
            ref(ins, d.get("insurer") or ""), d.get("title") or "",
            [ref(kinds, k) for k in d.get("document_kinds") or []],
            d.get("text_chars") or 0, 1 if d.get("low_value") else 0,
            (d.get("indexed_at") or "")[:19], ((d.get("date_candidates") or [""]) or [""])[0],
            re.sub(r"\s+", " ", d.get("snippet") or "")[:SNIPPET],
            d.get("source_url") or d.get("text_url") or "",
        ])
    return {"schema": "letsinsu.docs_light.v1", "updated_at": index.get("updated_at"),
            "insurers": ins, "kinds": kinds, "rows": rows}


def lastmod(d: dict) -> str:
    """상품의 가장 최근 판매개시일(미래 날짜는 쓰지 않는다)"""
    today = date.today().isoformat()
    ds = [v.get("s") or v.get("sale_start") or "" for v in d.get("versions") or []]
    ds = [x[:10] for x in ds if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x[:10]) and x[:10] <= today]
    return max(ds, default="")


def sitemap(root: Path) -> tuple[str, int]:
    urls: list[tuple[str, str]] = []
    for p in sorted(root.glob("*.html")):
        head = p.read_text(encoding="utf-8")[:6000]
        if "noindex" in head or p.name == "product.html":   # product.html 은 상품 주소의 틀이다
            continue
        urls.append((f"{SITE}/" if p.name == "index.html" else f"{SITE}/{p.name}", ""))
    for p in sorted((root / "product").glob("*.html")):
        j = root / "data" / "site" / "product" / f"{p.stem}.json"
        if j.exists():
            urls.append((f"{SITE}/product/{p.name}", lastmod(json.loads(j.read_text(encoding="utf-8")))))
    if len(urls) > 50000:
        raise SystemExit("사이트맵 한 파일의 한도(5만 개)를 넘었습니다 — 나눠야 합니다.")
    body = "".join(f"<url><loc>{escape(u)}</loc>{f'<lastmod>{m}</lastmod>' if m else ''}</url>\n" for u, m in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + "</urlset>\n"), len(urls)


def main() -> int:
    index = json.loads((ROOT / "data" / "insu_document_index.json").read_text(encoding="utf-8"))
    out = ROOT / "data" / "site" / "docs_light.json"
    light = light_docs(index)
    out.write_text(json.dumps(light, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    xml, n = sitemap(ROOT)
    (ROOT / "sitemap.xml").write_text(xml, encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    print(f"문서 {len(light['rows']):,}건 {out.stat().st_size / 1e6:.1f}MB · 사이트맵 {n:,}개")
    return 0


if __name__ == "__main__":
    sys.exit(main())
