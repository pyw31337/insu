#!/usr/bin/env python3
"""보험사 공식 심볼·로고 수집기 (2026-12 렛츠인슈 v2).

원칙
- 로고는 각 보험사 **공식 홈페이지**가 직접 알려주는 자원(og:image, apple-touch-icon,
  rel=icon, /favicon.ico)에서만 받는다. 핫링크하지 않고 assets/logos/ 에 내려 저장한다.
- 공식 페이지에서 확보하지 못한 경우에만 위키미디어 커먼즈(공개 저장소)를 마지막 수단으로 쓴다.
- 저장 전 실제 이미지인지(PIL 디코딩·크기·종횡비) 검증하고, 실패하면 쓰지 않는다.
- 어떤 출처에서 무엇을 받았고 왜 못 받았는지 data/insurer_logos.json 에 남긴다(정직 표기).

사용
    python3 scripts/insu/collect_insurer_logos.py            # 전체 32개사
    python3 scripts/insu/collect_insurer_logos.py --only insurer-001 insurer-013
    python3 scripts/insu/collect_insurer_logos.py --force    # 이미 있어도 다시 받기
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
import urllib3
from PIL import Image

urllib3.disable_warnings()

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT_DIR = ROOT / "assets" / "logos"
MANIFEST = DATA / "insurer_logos.json"

UA = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
}
MAX_BYTES = 3_000_000

# 위키미디어 커먼즈 마지막 수단 검색용 영문명(공식 사이트에서 못 받았을 때만).
EN_ALIAS = {
    "insurer-001": "Samsung Fire & Marine Insurance", "insurer-002": "Hyundai Marine & Fire Insurance",
    "insurer-003": "DB Insurance", "insurer-004": "KB Insurance", "insurer-005": "Meritz Fire & Marine",
    "insurer-006": "Hanwha General Insurance", "insurer-007": "Lotte Insurance", "insurer-008": "Heungkuk Fire & Marine",
    "insurer-009": "MG Insurance", "insurer-010": "NH Fire Insurance", "insurer-011": "AIG",
    "insurer-012": "Hana Insurance", "insurer-013": "Samsung Life Insurance", "insurer-014": "Hanwha Life",
    "insurer-015": "Kyobo Life Insurance", "insurer-016": "NongHyup Life", "insurer-017": "MetLife",
    "insurer-018": "KDB Life", "insurer-019": "DB Life", "insurer-020": "Heungkuk Life",
    "insurer-021": "Tongyang Life", "insurer-022": "Mirae Asset Life", "insurer-023": "Lina Life",
    "insurer-024": "Fubon Hyundai Life", "insurer-025": "Shinhan Life", "insurer-026": "ABL Life",
    "insurer-027": "iM Life", "insurer-028": "KB Life", "insurer-029": "IBK", "insurer-030": "Chubb",
    "insurer-031": "Hana Life", "insurer-032": "Cardif",
}

# 공식 og:image 가 로고 + 슬로건 배너인 경우, 로고 영역만 잘라 쓰기 위한 수동 보정(좌,상,우,하 = 비율).
# 검수(contact sheet)에서 배너로 판정된 보험사만 넣는다.
# 공식 페이지가 해외 IP를 막거나 자원 경로를 숨긴 경우, 검증된 대체 출처(공식 배포 로고·위키백과 문서 이미지).
SOURCE_OVERRIDES: dict[str, str] = {
    # 예별손해보험(구 MG손해보험) 공식 배포 이미지 — 하단 브랜드 로고
    "insurer-009": "https://m.yebyeol.co.kr/webdocs/resources/images/common/sm/img_mg.png",
    # DB생명 — 공식 사이트 파비콘(구글 파비콘 프록시 256px)
    "insurer-019": "https://www.google.com/s2/favicons?domain=idblife.com&sz=256",
    # 미래에셋생명 공식 CI(위키백과 문서 이미지, 기본형 full color)
    "insurer-022": "https://upload.wikimedia.org/wikipedia/commons/d/d1/%EB%AF%B8%EB%9E%98%EC%97%90%EC%85%8B%EC%83%9D%EB%AA%85-%EA%B8%B0%EB%B3%B8%ED%98%95_full_color.jpg",
    # KB라이프 — 공식 사이트 파비콘(KB 심벌)
    "insurer-028": "https://www.google.com/s2/favicons?domain=kblife.co.kr&sz=128",
    # 처브라이프 — Chubb 그룹 로고(위키미디어 커먼즈)
    "insurer-030": "https://upload.wikimedia.org/wikipedia/commons/4/48/Chubb-Limited-logo.svg",
}

# 같은 브랜드 심벌을 쓰는 계열사(농협손보 ↔ 농협생명)는 파일을 복제해 쓴다.
SAME_SYMBOL_AS = {"insurer-010": "insurer-016"}

CROP_OVERRIDES: dict[str, tuple[float, float, float, float]] = {
    "insurer-001": (0.06, 0.30, 0.44, 0.68),  # 삼성화재: 워드마크 + 영문 슬로건 배너 → 워드마크만
    "insurer-009": (0.045, 0.86, 0.285, 0.995),  # 예별손해보험: OG 배너 하단 브랜드 로고만
    "insurer-018": (0.02, 0.05, 0.44, 0.95),  # KDB생명: KDB Bank 로고에서 심벌(스우시)만
}
MIN_PX = 32          # 표시 크기(24~32px)를 감안한 최소 원본 크기
MAX_PX = 1024
SQUARE_TOL = 2.2     # 가로/세로 비 허용치


def log(*a):
    print(*a, flush=True)


def fetch(url: str, timeout: int = 30) -> tuple[bytes | None, str | None]:
    try:
        r = requests.get(url, headers=UA, timeout=timeout, verify=False, stream=True)
        if r.status_code != 200:
            return None, f"HTTP {r.status_code}"
        ct = (r.headers.get("content-type") or "").split(";")[0].strip().lower()
        buf = b""
        for chunk in r.iter_content(65536):
            buf += chunk
            if len(buf) > MAX_BYTES:
                return None, "too_large"
        return buf, ct or None
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {str(e)[:60]}"


def sniff_svg(blob: bytes) -> bool:
    head = blob[:600].lower()
    return b"<svg" in head and b"</svg" in blob[-2000:].lower()


def inspect(blob: bytes) -> dict | None:
    """실제 이미지인지 검증하고 메타를 돌려준다. 실패하면 None."""
    if sniff_svg(blob):
        return {"format": "svg", "width": None, "height": None}
    try:
        im = Image.open(io.BytesIO(blob))
        im.load()
    except Exception:  # noqa: BLE001
        return None
    fmt = (im.format or "").lower()
    if fmt not in {"png", "jpeg", "webp", "gif", "bmp", "ico", "tiff"}:
        return None
    w, h = im.size
    return {"format": fmt, "width": w, "height": h}


def normalize(blob: bytes, meta: dict, crop: tuple[float, float, float, float] | None = None) -> tuple[bytes, str]:
    """표시용으로 정리: SVG는 그대로, 래스터는 (보정) 자르기 → 여백 제거 → PNG(긴 변 256px)."""
    if meta["format"] == "svg":
        return blob, "svg"
    im = Image.open(io.BytesIO(blob))
    im.load()
    if crop:
        w, h = im.size
        im = im.crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)))
    # ICO는 가장 큰 프레임 사용
    if getattr(im, "n_frames", 1) > 1:
        frames = []
        for i in range(im.n_frames):
            im.seek(i)
            frames.append((im.size[0] * im.size[1], im.copy()))
        im = max(frames, key=lambda t: t[0])[1]
    if im.mode in {"P", "LA"}:
        im = im.convert("RGBA")
    if im.mode not in {"RGBA", "RGB"}:
        im = im.convert("RGBA")
    im = trim(im)
    w, h = im.size
    scale = min(1.0, MAX_PX / max(w, h))
    if scale < 1.0:
        im = im.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, format="PNG", optimize=True)
    return out.getvalue(), "png"


def trim(im: Image.Image) -> Image.Image:
    """로고 주변의 단색 여백을 잘라낸다(투명·흰색 배경)."""
    try:
        rgba = im.convert("RGBA")
        w, h = rgba.size
        bg = rgba.getpixel((0, 0))
        # 배경과 다른 픽셀의 경계 상자
        diff = Image.new("L", (w, h), 0)
        px_src = rgba.load()
        px_dst = diff.load()
        for y in range(h):
            for x in range(w):
                r, g, b, a = px_src[x, y]
                if a < 12:
                    continue
                if abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) > 18:
                    px_dst[x, y] = 255
        box = diff.getbbox()
        if not box:
            return im
        x0, y0, x1, y1 = box
        pad = 2
        x0, y0 = max(0, x0 - pad), max(0, y0 - pad)
        x1, y1 = min(w, x1 + pad), min(h, y1 + pad)
        if (x1 - x0) * (y1 - y0) < 0.02 * w * h:
            return im
        return im.crop((x0, y0, x1, y1))
    except Exception:  # noqa: BLE001
        return im


ATTR = re.compile(r"([a-zA-Z_:.-]+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>\"']+))", re.S)


def attrs(tag: str) -> dict:
    out = {}
    for m in ATTR.finditer(tag):
        out[m.group(1).lower()] = m.group(2) if m.group(2) is not None else (m.group(3) if m.group(3) is not None else m.group(4))
    return out


def parse_candidates(base: str, html: str) -> list[dict]:
    out: list[dict] = []
    for tag in re.findall(r"<link\b[^>]*>", html, re.I):
        a = attrs(tag)
        rel = (a.get("rel") or "").lower()
        if "icon" not in rel or not a.get("href"):
            continue
        sizes = re.search(r"(\d+)x(\d+)", a.get("sizes") or "")
        px = int(sizes.group(1)) if sizes else 0
        kind = "apple-touch-icon" if "apple" in rel else "icon"
        out.append({"url": urljoin(base, a["href"]), "kind": kind, "declared_px": px})
    for m in re.findall(r"<meta\b[^>]*>", html, re.I):
        a = attrs(m)
        key = (a.get("property") or a.get("name") or "").lower()
        if key in {"og:image", "twitter:image", "msapplication-tileimage"} and a.get("content"):
            kind = "og:image" if key == "og:image" else "icon"
            out.append({"url": urljoin(base, a["content"]), "kind": kind, "declared_px": 0})
    # 페이지 안에 data URI 로 박혀 있는 로고(예: IBK연금보험)
    for m in re.finditer(r'data:image/(png|jpeg|jpg|webp);base64,([A-Za-z0-9+/=\s]{200,})', html, re.I):
        out.append({"url": f"inline:data-uri:{len(out)}", "kind": "img", "declared_px": 0, "data": m.group(0)})
    # 페이지 안의 로고/CI 이미지
    for tag in re.findall(r"<img\b[^>]*>", html, re.I):
        a = attrs(tag)
        src = a.get("src") or ""
        if re.search(r"logo|_ci|ci_|/ci/|bi_|brand|symbol|simg", src, re.I) and not re.search(
            r"banner|event|popup|main_visual", src, re.I
        ):
            out.append({"url": urljoin(base, src), "kind": "img", "declared_px": 0})
    out.append({"url": urljoin(base, "/favicon.ico"), "kind": "favicon.ico", "declared_px": 0})
    for p in ("/apple-touch-icon.png", "/images/favicon.png", "/img/favicon.ico", "/common/images/favicon.ico", "/resources/images/favicon.ico"):
        out.append({"url": urljoin(base, p), "kind": "probe", "declared_px": 0})
    # 중복 제거
    seen, uniq = set(), []
    for c in out:
        if c["url"] in seen:
            continue
        seen.add(c["url"])
        uniq.append(c)
    return uniq


def score(cand: dict, meta: dict, blob_len: int) -> float:
    kind_rank = {"og:image": 5, "apple-touch-icon": 4, "icon": 3, "img": 3, "favicon.ico": 1, "probe": 1}
    s = kind_rank.get(cand["kind"], 1) * 10
    if meta["format"] == "svg":
        s += 30  # 벡터는 항상 최선
    w, h = meta.get("width"), meta.get("height")
    if w and h:
        if max(w, h) < MIN_PX:
            s -= 200
        if not (1 / SQUARE_TOL <= w / h <= SQUARE_TOL):
            s -= 40  # 로고는 대개 정사각/가로형. 세로로 긴 배너는 감점
        s += min(20, max(w, h) / 25)
        if w == h:
            s += 6
    if cand["declared_px"] >= 96:
        s += 3
    if blob_len < 700:
        s -= 30  # 1x1 추적 픽셀 등
    return s


def try_wikimedia(name: str, alias: str | None = None) -> tuple[bytes | None, dict | None, str]:
    """공식 페이지에서 못 찾았을 때만: 위키미디어 커먼즈 파일 검색."""
    queries = [alias] if alias else []
    queries += [name.replace("손해보험", "").replace("생명", "").strip() or name, name]
    for q in queries:
        blob, meta, src = _wikimedia_search(q)
        if blob:
            return blob, meta, src
    return None, None, "wikimedia: no match"


def _wikimedia_search(q: str) -> tuple[bytes | None, dict | None, str]:
    try:
        api = "https://commons.wikimedia.org/w/api.php"
        r = requests.get(
            api,
            params={
                "action": "query", "format": "json", "generator": "search",
                "gsrsearch": f"{q} logo", "gsrnamespace": 6, "gsrlimit": 20,
                "prop": "imageinfo", "iiprop": "url|size|mime", "iiurlwidth": 512,
            },
            headers=UA, timeout=20, verify=False,
        )
        if not r.headers.get("content-type", "").startswith("application/json"):
            return None, None, "wikimedia: non-json response"
        pages = (r.json().get("query") or {}).get("pages") or {}
        best = None
        for p in pages.values():
            ii = (p.get("imageinfo") or [{}])[0]
            if not ii.get("url"):
                continue
            mime, title = ii.get("mime", ""), p.get("title", "")
            # 사진·영상·문서 제외, 파일명에 logo/로고/CI 가 있는 이미지만(사람 사진 오수집 방지)
            if not mime.startswith("image/") or mime not in {"image/png", "image/jpeg", "image/svg+xml", "image/webp"}:
                continue
            if not re.search(r"logo|로고|\bci\b|wordmark", title, re.I):
                continue
            w, h = ii.get("width") or 0, ii.get("height") or 0
            if w and h and (h > w * 1.4 or h > 160 and w and w / h < 1):
                continue
            bonus = 1000 if mime == "image/svg+xml" else 0
            key = bonus + (w or 0)
            if best is None or key > best[2]:
                best = (ii["url"], ii, key)
        if not best:
            return None, None, "wikimedia: no match"
        blob, err = fetch(best[0])
        if not blob:
            return None, None, f"wikimedia: {err}"
        meta = inspect(blob)
        if not meta:
            return None, None, "wikimedia: not an image"
        return blob, meta, best[0]
    except Exception as e:  # noqa: BLE001
        return None, None, f"wikimedia: {type(e).__name__}"


def page_candidates(db: tuple[bytes | None, str | None], html: str, base: str) -> list[dict]:
    if not html:
        return []
    return parse_candidates(base, html)


def collect(prov: dict, force: bool) -> dict:
    pid = prov["id"]
    name = prov["insurer"]
    home = prov["official_url"]
    rec = {
        "id": pid,
        "insurer": name,
        "homepage": home,
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "source": None,
        "source_kind": None,
        "file": None,
        "format": None,
        "width": None,
        "height": None,
        "bytes": None,
        "sha256": None,
        "candidates": [],
        "fallback_reason": None,
    }
    existing = None
    if MANIFEST.exists():
        try:
            existing = {r["id"]: r for r in json.loads(MANIFEST.read_text(encoding="utf-8")).get("insurers", [])}.get(pid)
        except Exception:  # noqa: BLE001
            existing = None
    if existing and existing.get("file") and (ROOT / existing["file"]).exists() and not force:
        log(f"= {pid} {name}: 이미 있음({existing['file']})")
        return existing

    body, ct = fetch(home)
    if body is None:
        rec["fallback_reason"] = f"homepage fetch failed: {ct}"
        html = ""
    else:
        html = body.decode("utf-8", "ignore") if "html" in (ct or "") or b"<html" in body[:2000].lower() else ""

    # meta refresh 로 넘어가는 홈페이지(예: 롯데손해보험)는 넘어간 페이지도 본다.
    mref = re.search(r'http-equiv=["\']?refresh["\']?[^>]*content=["\']?\d+;\s*url=([^"\'>]+)', html, re.I)
    if mref:
        target = urljoin(home, mref.group(1).strip())
        rbody2, rct2 = fetch(target)
        if rbody2:
            html2 = rbody2.decode("utf-8", "ignore")
            home = target
            html = html2
    cands = page_candidates((body, ct), html, home)
    parsed = urlparse(home)
    root = f"{parsed.scheme}://{parsed.netloc}/"
    if root.rstrip("/") != home.rstrip("/"):
        rbody, rct = fetch(root)
        if rbody:
            rhtml = rbody.decode("utf-8", "ignore") if "html" in (rct or "") or b"<html" in rbody[:2000].lower() else ""
            root_cands = page_candidates((rbody, rct), rhtml, root)
            cands = root_cands + cands
    seen, uniq = set(), []
    for c in cands:
        if c["url"] in seen:
            continue
        seen.add(c["url"])
        uniq.append(c)

    scored: list[tuple[float, dict, dict, bytes]] = []
    for cand in uniq[:16]:
        if cand.get("data"):
            import base64

            blob = base64.b64decode(cand["data"].split(",", 1)[1])
            err = None
        else:
            blob, err = fetch(cand["url"], timeout=15)
        if not blob:
            rec["candidates"].append({**cand, "error": err})
            continue
        meta = inspect(blob)
        if not meta:
            rec["candidates"].append({**cand, "error": "not_image", "bytes": len(blob)})
            continue
        sc = score(cand, meta, len(blob))
        rec["candidates"].append(
            {**cand, **{k: meta[k] for k in ("format", "width", "height")}, "bytes": len(blob), "score": round(sc, 1)}
        )
        if cand["kind"] == "favicon.ico" and meta["format"] != "ico":
            pass
        if max(meta.get("width") or 0, meta.get("height") or 0) >= MIN_PX or meta["format"] == "svg":
            scored.append((sc, cand, meta, blob))

    chosen = max(scored, key=lambda t: t[0]) if scored else None
    if not chosen and pid in SOURCE_OVERRIDES:
        url = SOURCE_OVERRIDES[pid]
        blob, err = fetch(url)
        meta = inspect(blob) if blob else None
        if blob and meta:
            chosen = (0, {"kind": "curated", "url": url}, meta, blob)
            rec["candidates"].append({"url": url, "kind": "curated", "format": meta["format"]})
        else:
            rec["candidates"].append({"url": url, "kind": "curated", "error": err or "not_image"})

    if not chosen and pid in SAME_SYMBOL_AS:
        src_id = SAME_SYMBOL_AS[pid]
        sib = (existing or {})
        try:
            all_rec = {r["id"]: r for r in json.loads(MANIFEST.read_text(encoding="utf-8"))["insurers"]}
        except Exception:  # noqa: BLE001
            all_rec = {}
        sib = all_rec.get(src_id) or sib
        if sib.get("file") and (ROOT / sib["file"]).exists():
            OUT_DIR.mkdir(parents=True, exist_ok=True)
            data = (ROOT / sib["file"]).read_bytes()
            ext = Path(sib["file"]).suffix.lstrip(".")
            dest = OUT_DIR / f"{pid}.{ext}"
            dest.write_bytes(data)
            check = inspect(data) or {}
            rec.update({
                "source": sib.get("source"),
                "source_kind": "same-brand-symbol",
                "file": str(dest.relative_to(ROOT)),
                "format": ext,
                "width": check.get("width"), "height": check.get("height"),
                "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                "fallback_reason": f"동일 NH 브랜드 심벌({src_id}) 사용 — 공식 사이트가 로고 자원을 제공하지 않음",
            })
            log(f"= {pid} {name}: 같은 브랜드 심벌 복제 ({src_id})")
            return rec

    if not chosen:
        blob, meta, src = try_wikimedia(name, EN_ALIAS.get(pid))
        if blob and meta:
            chosen = (0, {"kind": "wikimedia", "url": src}, meta, blob)
        else:
            rec["fallback_reason"] = src if blob is None else "no image candidate"

    if not chosen:
        # 마지막 수단 1: 웨이백 머신에 보관된 공식 홈페이지의 자원
        try:
            ah = requests.get(
                "https://archive.org/wayback/available",
                params={"url": urlparse(home).netloc},
                headers=UA, timeout=25, verify=False,
            ).json()
            snap = ((ah.get("archived_snapshots") or {}).get("closest") or {}).get("url")
        except Exception:  # noqa: BLE001
            snap = None
        if snap:
            wb, wct = fetch(snap, timeout=40)
            if wb:
                whtml = wb.decode("utf-8", "ignore")
                wscored = []
                for cand in parse_candidates(snap, whtml)[:12]:
                    if cand.get("data"):
                        continue
                    b2, e2 = fetch(cand["url"], timeout=25)
                    if not b2:
                        continue
                    m2 = inspect(b2)
                    if not m2:
                        continue
                    sc2 = score(cand, m2, len(b2))
                    rec["candidates"].append({**cand, "kind": "wayback:" + cand["kind"], "width": m2.get("width"), "height": m2.get("height"), "score": round(sc2, 1)})
                    if max(m2.get("width") or 0, m2.get("height") or 0) >= MIN_PX or m2["format"] == "svg":
                        wscored.append((sc2, {**cand, "kind": "wayback"}, m2, b2))
                if wscored:
                    chosen = max(wscored, key=lambda t: t[0])
                    rec["fallback_reason"] = None

    if not chosen:
        # 마지막 수단 2: 사이트 자체 파비콘의 공개 프록시(구글)
        host = urlparse(home).netloc
        gurl = f"https://www.google.com/s2/favicons?domain={host}&sz=128"
        gb, ge = fetch(gurl)
        gm = inspect(gb) if gb else None
        if gb and gm and (max(gm.get("width") or 0, gm.get("height") or 0) >= MIN_PX):
            chosen = (0, {"kind": "google-favicon", "url": gurl}, gm, gb)
            rec["candidates"].append({"url": gurl, "kind": "google-favicon", **{k: gm[k] for k in ('format', 'width', 'height')}})
        elif ge:
            rec["candidates"].append({"url": gurl, "kind": "google-favicon", "error": ge})

    if not chosen:
        log(f"x {pid} {name}: 로고 없음 ({rec['fallback_reason']})")
        return rec

    sc, cand, meta, blob = chosen
    crop = CROP_OVERRIDES.get(pid)
    png, ext = normalize(blob, meta, crop)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    dest = OUT_DIR / f"{pid}.{ext}"
    dest.write_bytes(png)
    # 저장 후 재검증
    check = inspect(png)
    if not check:
        dest.unlink(missing_ok=True)
        rec["fallback_reason"] = "normalized file failed validation"
        log(f"x {pid} {name}: 저장 파일 검증 실패")
        return rec
    rec.update(
        {
            "source": cand["url"],
            "source_kind": cand["kind"],
            "file": str(dest.relative_to(ROOT)),
            "format": ext,
            "width": check.get("width"),
            "height": check.get("height"),
            "bytes": len(png),
            "sha256": hashlib.sha256(png).hexdigest(),
        }
    )
    log(
        f"+ {pid} {name}: {ext} {rec['width']}x{rec['height']} "
        f"{len(png)//1024}KB ← {cand['kind']} score={sc:.1f}"
    )
    return rec


def contact_sheet(records: list[dict], out: Path, cols: int = 8, cell: int = 132):
    """수집 결과를 한 장으로 붙여 눈으로 검수할 수 있게 한다."""
    from PIL import ImageDraw, ImageFont

    font = None
    for fp in ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"):
        if Path(fp).exists():
            font = ImageFont.truetype(fp, 13)
            break
    rows = (len(records) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell, rows * cell), "white")
    d = ImageDraw.Draw(sheet)
    d.text((2, 2), "", fill="white", font=font)
    for i, r in enumerate(records):
        x, y = (i % cols) * cell, (i // cols) * cell
        d.rectangle([x, y, x + cell - 1, y + cell - 1], outline="#E5E7EB")
        d.text((x + 6, y + 4), r["id"].replace("insurer-", "#"), fill="#9CA3AF", font=font)
        d.text((x + 6, y + cell - 17), r["insurer"][:14], fill="#111827", font=font)
        if not r.get("file"):
            d.text((x + 6, y + cell // 2), "—", fill="#D1D5DB")
            continue
        path = ROOT / r["file"]
        try:
            if path.suffix == ".svg":
                d.text((x + 6, y + cell // 2), "SVG", fill="#4B5563")
                continue
            im = Image.open(path).convert("RGBA")
            im.thumbnail((cell - 24, cell - 34))
            bg = Image.new("RGBA", im.size, "white")
            bg.alpha_composite(im)
            sheet.paste(bg.convert("RGB"), (x + (cell - im.width) // 2, y + 22 + (cell - 34 - im.height) // 2))
        except Exception:  # noqa: BLE001
            d.text((x + 6, y + cell // 2), "ERR", fill="#B42318")
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    log(f"contact sheet → {out}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--sheet", default="work/logo-contact-sheet.png")
    args = ap.parse_args()

    provs = json.loads((DATA / "provider_catalog.json").read_text(encoding="utf-8"))["providers"]
    if args.only:
        provs = [p for p in provs if p["id"] in args.only]

    old = {}
    if MANIFEST.exists():
        try:
            old = {r["id"]: r for r in json.loads(MANIFEST.read_text(encoding="utf-8")).get("insurers", [])}
        except Exception:  # noqa: BLE001
            old = {}

    records = []
    for p in provs:
        records.append(collect(p, args.force))

    # 전체 목록 유지(부분 수집 시 기존 기록 보존)
    merged = dict(old)
    for r in records:
        merged[r["id"]] = r
    all_provs = json.loads((DATA / "provider_catalog.json").read_text(encoding="utf-8"))["providers"]
    ordered = [
        merged.get(p["id"], {"id": p["id"], "insurer": p["insurer"], "homepage": p["official_url"], "file": None})
        for p in all_provs
    ]
    ok = [r for r in ordered if r.get("file")]
    payload = {
        "schema": "letsinsu.insurer_logos.v1",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "total_insurers": len(ordered),
        "collected": len(ok),
        "missing": [r["id"] for r in ordered if not r.get("file")],
        "policy": "공식 홈페이지 og:image·apple-touch-icon·rel=icon·favicon.ico 우선, 미확보 시에만 위키미디어 커먼즈. 핫링크 없음(로컬 번들).",
        "insurers": ordered,
    }
    MANIFEST.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log(f"\n수집 완료: {len(ok)}/{len(ordered)}")
    if not args.only:
        contact_sheet(ordered, ROOT / args.sheet)


if __name__ == "__main__":
    sys.exit(main())
