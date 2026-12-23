#!/usr/bin/env python3
"""렛츠인슈 상품 상세 — 상품별 정적 HTML 생성기.

왜 필요한가
    상품 상세는 data/site/product/<k>.json 을 JS로 그리는 한 장짜리 product.html 이었다.
    그래서 공유 카드(카카오·슬랙·X)와 검색 크롤러가 읽는 값이 언제나 사이트 기본값
    ("상품 상세 — 렛츠인슈", og:url=사이트 루트)이었다. 상품별 OG 메타는 정적 HTML 에만
    실을 수 있으므로 상품마다 product/<k>.html 을 만든다.

출력
    product/<k>.html    상품명·보험사·보종·상태·대표 요약이 든 title/description/OG 메타.
                        본문은 product.html 과 같은 셸이고 js/product.js 가 그린다.
    (원본 JSON 이 사라진 상품의 HTML 은 지운다)

사용
    python3 scripts/insu/build_product_pages.py [--check]
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "site"
PRODUCT = DATA / "product"
OUT = ROOT / "product"
SITE = "https://pyw31337.github.io/insu"
IMG = f"{SITE}/og-1200x630.png"

META_MAX = 200
LEAD_MAX = 110

PAGE = """<!DOCTYPE html>
<html lang="ko" data-lets-app="insu" data-product="__KEY__" data-lets-nobell>
<head>
<script>window.LETS_SEARCH={hide:'.header-tools [data-search-open]'};</script>
<script defer src="https://pyw31337.github.io/lets/sdk/lets-auth.js?v=20261220a"></script>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#ffffff">
<title>__TITLE__</title>
<meta name="description" content="__DESC__">
<link rel="canonical" href="__URL__">
<link rel="stylesheet" href="https://pyw31337.github.io/lets/sdk/lds-tokens.css?v=5.9.0">
<link rel="stylesheet" href="https://pyw31337.github.io/lets/sdk/lds-base.css?v=5.9.0">
<link rel="stylesheet" href="../__CSS_LDS__">
<link rel="stylesheet" href="../__CSS_INSU__">
<link rel="stylesheet" href="../css/mobile-breadcrumb.css?v=20261223b">
<link rel="stylesheet" href="https://pyw31337.github.io/lets/css/lds-motion.css?v=5.6.0">
<script defer src="https://pyw31337.github.io/lets/js/lds-states.js?v=5.6.0"></script>
<link rel="icon" href="../favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="../favicon-32.png">
<link rel="icon" type="image/svg+xml" href="../favicon.svg">
<link rel="apple-touch-icon" sizes="180x180" href="../apple-touch-icon-180.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="렛츠인슈">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="__TITLE__">
<meta property="og:description" content="__DESC__">
<meta property="og:url" content="__URL__">
<meta property="og:image" content="__IMG__">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:type" content="image/png">
<meta property="og:image:alt" content="__ALT__">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="__TITLE__">
<meta name="twitter:description" content="__DESC__">
<meta name="twitter:image" content="__IMG__">
<link rel="manifest" href="../manifest.webmanifest">
</head>
<body data-page="products">
<div id="site-header"></div>
<main id="app">
  <div class="container">
    <div class="lds-skeleton-group" aria-busy="true" aria-label="불러오는 중">
      <span class="lds-skeleton lds-skeleton--title" aria-hidden="true"></span>
      <span class="lds-skeleton lds-skeleton--text" aria-hidden="true"></span>
      <span class="lds-skeleton lds-skeleton--text" aria-hidden="true"></span>
      <span class="lds-skeleton lds-skeleton--text" aria-hidden="true"></span>
      <span class="lds-skeleton lds-skeleton--text" aria-hidden="true"></span>
    </div>
    <noscript>
      <div class="container" style="padding-block:var(--lds-sp-8, 32px)">
        <h1 style="font-size:var(--lds-fs-h2, 24px);line-height:1.3;margin:0 0 var(--lds-sp-3, 12px)">__H1__</h1>
        <p style="margin:0 0 var(--lds-sp-2, 8px);color:var(--ink-2)">__SUBLINE__</p>
        <p style="margin:0 0 var(--lds-sp-5, 20px)"><a class="link-quiet" href="../products.html">상품 탐색으로 이동</a></p>
      </div>
    </noscript>
  </div>
</main>
<div id="site-footer"></div>
<script>window.INSU_PRODUCT_KEY = "__KEY__"; window.INSU_ROOT = "../";</script>
<script src="../__JS_V3__"></script>
<script src="../__JS_PRODUCT__"></script>
</body>
</html>
"""


def load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def asset_versions() -> dict[str, str]:
    """product.html 이 쓰는 CSS·JS 버전 쿼리를 그대로 따라간다(따로 관리하지 않는다)."""
    try:
        src = (ROOT / "product.html").read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        src = ""

    def grab(path: str, fallback: str) -> str:
        m = re.search(r'''["'](?:\.\./)?(''' + re.escape(path) + r'''(?:\?v=[^"']+)?)["']''', src)
        return m.group(1) if m else fallback

    return {
        "CSS_LDS": grab("css/lds-v2.css", "css/lds-v2.css"),
        "CSS_INSU": grab("css/insu-v3.css", "css/insu-v3.css"),
        "JS_V3": grab("js/v3.js", "js/v3.js"),
        # product.html(L59)의 product.js 버전 쿼리를 그대로 따라간다.
        # 이전에는 "js/product.js?v=20261222g"로 하드코드돼 있어 product.html만
        # 올리면 정적 셸이 옛 버전을 계속 쓰는 탈동이 생겼다(PR #17 당시 수동 동반 수정 필요).
        "JS_PRODUCT": grab("js/product.js", "js/product.js?v=20261222g"),
    }


def one_line(text: str, limit: int) -> str:
    s = re.sub(r"[\x00-\x1f]+", " ", text or "")
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) <= limit:
        return s
    cut = s[:limit]
    # 문장·어절 경계에서 자른다
    for sep in ("다. ", ". ", " ", ""):
        idx = cut.rfind(sep)
        if sep and idx > limit * 0.6:
            return cut[:idx + len(sep)].rstrip() + "…"
    return cut.rstrip() + "…"


def meta_for(d: dict, cat_name: str) -> tuple[str, str]:
    """공유 카드 문구 — 상품명(title) + 보험사·보종·상태 + 상품 유형 태그 + 판매기간·문서·가입연령."""
    title = f"{d.get('n') or '상품'} — 렛츠인슈"
    head = " · ".join(x for x in [d.get("in") or "", cat_name or "", d.get("status") or ""] if x)
    tags = [t for t in (d.get("tags") or []) if t][:3]
    docs = sum(len(v) for x in (d.get("versions") or []) for v in (x.get("docs") or {}).values())
    facts = [f"판매기간 {len(d.get('versions') or [])}개"]
    if docs:
        facts.append(f"공시 문서 링크 {docs}건")
    age = d.get("age")
    if isinstance(age, list) and len(age) == 2:
        facts.append(f"가입연령 만 {age[0]}~{age[1]}세" if age[1] else f"가입연령 만 {age[0]}세 이상")
    lead = f"{' · '.join(tags)}. " if tags else ""
    desc = f"{head} — {lead}{' · '.join(facts)}. 가입시기별 약관·상품요약서 원문과 보장 스펙을 확인하세요."
    return title, desc[:META_MAX]


def subline(d: dict, cat_name: str) -> str:
    docs = sum(len(v) for x in (d.get("versions") or []) for v in (x.get("docs") or {}).values())
    bits = [d.get("in") or "", cat_name or "", d.get("status") or "", f"판매기간 {len(d.get('versions') or [])}개"]
    if docs:
        bits.append(f"공시 문서 링크 {docs}건")
    return " · ".join(x for x in bits if x)


def build_pages(only: set[str] | None = None) -> int:
    """상품 상세 정적 페이지 생성.

    only 가 주어지면 그 상품 키만 다시 쓰고(다른 페이지·정리는 건드리지 않는다),
    보종 이동처럼 일부 페이지의 메타만 바뀌었을 때 쓴다.
    """
    cats = {c["id"]: c.get("name") or "" for c in load(DATA / "cats.json", [])}
    ver = asset_versions()
    OUT.mkdir(parents=True, exist_ok=True)
    made = 0
    keep: set[str] = set()
    for path in sorted(PRODUCT.glob("*.json")):
        d = load(path, None)
        if not d or not d.get("k"):
            continue
        k = d["k"]
        keep.add(f"{k}.html")
        if only is not None and k not in only:
            continue
        title, desc = meta_for(d, cats.get(d.get("c"), ""))
        url = f"{SITE}/product/{k}.html"
        alt = f"{d.get('n') or '상품'} · {d.get('in') or ''}".strip(" ·")
        body = (PAGE
                .replace("__KEY__", html.escape(k, quote=True))
                .replace("__TITLE__", html.escape(title, quote=True))
                .replace("__DESC__", html.escape(desc, quote=True))
                .replace("__URL__", url)
                .replace("__IMG__", IMG)
                .replace("__ALT__", html.escape(alt, quote=True))
                .replace("__H1__", html.escape(d.get("n") or "상품", quote=False))
                .replace("__SUBLINE__", html.escape(subline(d, cats.get(d.get("c"), "")), quote=False))
                .replace("__CSS_LDS__", ver["CSS_LDS"])
                .replace("__CSS_INSU__", ver["CSS_INSU"])
                .replace("__JS_V3__", ver["JS_V3"])
                .replace("__JS_PRODUCT__", ver["JS_PRODUCT"]))
        target = OUT / f"{k}.html"
        if not target.exists() or target.read_text(encoding="utf-8") != body:
            target.write_text(body, encoding="utf-8")
        made += 1
    removed = 0
    if only is None:
        for old in OUT.glob("*.html"):
            if old.name not in keep:
                old.unlink()
                removed += 1
    print(f"상품 상세 정적 페이지 {made}개 · 정리 {removed}개 → {OUT}")
    return made


def main() -> int:
    only = None
    if "--only" in sys.argv:
        raw = sys.argv[sys.argv.index("--only") + 1] if len(sys.argv) > sys.argv.index("--only") + 1 else ""
        only = {x.strip() for x in raw.split(",") if x.strip()}
    build_pages(only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
