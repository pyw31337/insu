#!/usr/bin/env python3
"""렛츠인슈 상품 상세 — 상품별 정적 HTML 셸 생성기.

왜 필요한가
    상품 상세는 data.js·js/product.js 가 그리는 한 장짜리 product.html 이다. 공유 카드(카카오·슬랙·X)와
    검색 크롤러가 읽는 title·description·OG 메타는 정적 HTML 에만 실을 수 있으므로 상품마다
    product/<k>.html 셸을 만든다.

    셸은 product.html 한 장을 원본으로 삼아 상품별 메타만 바꿔 만든다(디자인·스크립트 버전 단일 출처).
    - <base href="../"> 로 shared.css·data.js·shared.js·js/product.js?v=·assets/* 같은 상대 경로가
      사이트 루트(/insu/)를 가리키게 한다.
    - window.INSU_PRODUCT_KEY 로 상품 키를 넘긴다(product.html 은 주소의 ?id= · ?k=).
    - js/product.js?v= 버전은 product.html 의 <script src="js/product.js?v=..."> 태그를 그대로 따른다.
      「Regenerate product shells」 워크플로가 product.html 에서 뽑는 기대값과 같은 출처를 본다.

출력
    product/<k>.html    상품명·보험사·보종·상태·대표 요약이 든 title/description/OG 메타 + product.html 셸.
    (원본 JSON 이 사라진 상품의 HTML 은 지운다)

사용
    python3 scripts/insu/build_product_pages.py [--only k1,k2] [--check]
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
TEMPLATE = ROOT / "product.html"
SITE = "https://pyw31337.github.io/insu"
IMG = f"{SITE}/og-1200x630.png"

META_MAX = 200
LEAD_MAX = 110

# product.html 이 실제로 불러오는 상품 상세 스크립트 태그(버전 쿼리 포함)
PRODUCT_JS_RE = re.compile(r'<script src="(js/product\.js\?v=[^"]+)"></script>')

NOSCRIPT = """
<noscript>
  <div class="wrap" style="padding-block:24px">
    <h1 style="font-size:22px;line-height:1.35;margin:0 0 8px">{h1}</h1>
    <p style="margin:0 0 12px;color:var(--ink2)">{sub}</p>
    <p style="margin:0"><a href="products.html" style="font-weight:700">상품 탐색으로 이동</a></p>
  </div>
</noscript>"""


def load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def product_js_tag(src: str) -> str:
    """product.html 의 상품 상세 스크립트 태그(js/product.js?v=...).

    없으면 셸 버전을 정할 수 없고 워크플로 버전 검증도 통과할 수 없으므로 중단한다.
    """
    m = PRODUCT_JS_RE.search(src)
    if not m:
        raise SystemExit('product.html 에서 <script src="js/product.js?v=..."></script> 를 찾지 못했습니다')
    return m.group(1)


def sub_once(text: str, pattern: str, repl: str, what: str) -> str:
    new, n = re.subn(pattern, lambda _m: repl, text, count=1, flags=re.S)
    if n != 1:
        raise SystemExit(f"product.html 템플릿에서 {what} 를 찾지 못했습니다")
    return new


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


def render_shell(tpl: str, tag: str, k: str, title: str, desc: str, name: str, sub: str) -> str:
    """product.html 원본에 상품별 메타·상품 키·base 만 얹어 셸 한 장을 만든다."""
    url = f"{SITE}/product/{k}.html"
    q = lambda s: html.escape(s, quote=True)  # 속성값
    h = tpl
    h = sub_once(h, r"<title>.*?</title>", f"<title>{html.escape(title, quote=False)}</title>", "<title>")
    h = sub_once(h, r'<meta name="description" content="[^"]*">',
                 f'<meta name="description" content="{q(desc)}">', "meta description")
    h = sub_once(h, r'<link rel="canonical" href="[^"]*">',
                 f'<link rel="canonical" href="{q(url)}">', "canonical")
    h = sub_once(h, r'<meta property="og:title" content="[^"]*">',
                 f'<meta property="og:title" content="{q(title)}">', "og:title")
    h = sub_once(h, r'<meta property="og:description" content="[^"]*">',
                 f'<meta property="og:description" content="{q(desc)}">', "og:description")
    h = sub_once(h, r'<meta property="og:url" content="[^"]*">',
                 f'<meta property="og:url" content="{q(url)}">', "og:url")
    h = sub_once(h, r'<meta name="twitter:title" content="[^"]*">',
                 f'<meta name="twitter:title" content="{q(title)}">', "twitter:title")
    h = sub_once(h, r'<meta name="twitter:description" content="[^"]*">',
                 f'<meta name="twitter:description" content="{q(desc)}">', "twitter:description")
    # 한 단계 아래(product/)에서도 product.html 과 같은 상대 경로를 쓰도록 기준 경로를 사이트 루트로 둔다
    h = sub_once(h, r'<meta charset="utf-8">', '<meta charset="utf-8">\n<base href="../">', '<meta charset="utf-8">')
    h = sub_once(h, r'<html lang="ko" data-lets-app="insu" data-lets-nobell>',
                 f'<html lang="ko" data-lets-app="insu" data-product="{q(k)}" data-lets-nobell>', "<html> 시작 태그")
    # 상품 키를 스크립트보다 먼저 넘긴다
    h = sub_once(h, re.escape(f'<script src="{tag}"></script>'),
                 f'<script>window.INSU_PRODUCT_KEY = {json.dumps(k)};</script>\n<script src="{tag}"></script>',
                 "js/product.js 태그")
    # 자바스크립트를 실행하지 않는 크롤러·미리보기용 본문
    h = sub_once(h, r'<div id="siteHeader"></div>',
                 '<div id="siteHeader"></div>' + NOSCRIPT.format(h1=html.escape(name), sub=html.escape(sub)),
                 "siteHeader")
    if tag not in h:
        raise SystemExit(f"{k}: 셸에 js/product.js 태그가 실리지 않았습니다")
    return h


def build_pages(only: set[str] | None = None, check: bool = False) -> int:
    """상품 상세 정적 셸 생성.

    only 가 주어지면 그 상품 키만 다시 쓰고(다른 페이지·정리는 건드리지 않는다),
    check 가 참이면 파일을 쓰지 않고 product.html 원본과 어긋난 셸 개수만 센다.
    """
    tpl = TEMPLATE.read_text(encoding="utf-8")
    tag = product_js_tag(tpl)
    cats = {c["id"]: c.get("name") or "" for c in load(DATA / "cats.json", [])}
    OUT.mkdir(parents=True, exist_ok=True)
    made = changed = same = 0
    keep: set[str] = set()
    for path in sorted(PRODUCT.glob("*.json")):
        d = load(path, None)
        if not d or not d.get("k"):
            continue
        k = d["k"]
        keep.add(f"{k}.html")
        if only is not None and k not in only:
            continue
        cat_name = cats.get(d.get("c"), "")
        title, desc = meta_for(d, cat_name)
        body = render_shell(tpl, tag, k, title, desc, d.get("n") or "상품", subline(d, cat_name))
        target = OUT / f"{k}.html"
        exists = target.exists()
        old = target.read_text(encoding="utf-8") if exists else None
        made += 1
        if old == body:
            same += 1
            continue
        changed += 1
        if not check:
            target.write_text(body, encoding="utf-8")
    removed = 0
    stale: list[str] = []
    if only is None:
        for old in sorted(OUT.glob("*.html")):
            if old.name not in keep:
                stale.append(old.name)
                if not check:
                    old.unlink()
                    removed += 1
    verb = "생성" if not check else "확인"
    print(f"상품 상세 정적 셸 {verb} {made}개 · 변경 {changed}개 · 그대로 {same}개 · 정리 {len(stale) if check else removed}개"
          f" · product.js {tag} → {OUT}")
    if check:
        return 1 if (changed or stale) else 0
    return 0


def main() -> int:
    only = None
    if "--only" in sys.argv:
        raw = sys.argv[sys.argv.index("--only") + 1] if len(sys.argv) > sys.argv.index("--only") + 1 else ""
        only = {x.strip() for x in raw.split(",") if x.strip()}
    return build_pages(only, check="--check" in sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
