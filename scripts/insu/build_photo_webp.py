#!/usr/bin/env python3
"""렛츠인슈 홈 사진 표시용 WebP 파생본 생성 (원본 JPG 보존).

assets/photos/*.jpg 원본(최대 1200px 폭, 70~260KB)은 그대로 두고, 홈 화면이 실제로 쓰는
사진(index.html·shared.js)의 폭별 WebP 파생본만 옆에 만든다.

  <stem>-400.webp   폭 400px  — 모바일 2열 타일·히어로 썸네일 (390px 폭 2x)
  <stem>-800.webp   폭 800px  — 모바일 히어로(390px 2x)·태블릿 카드
  <stem>-1200.webp  폭 1200px — 데스크톱 히어로·배너 (원본 폭이 1200px 이상인 사진만)

``shared.js`` 의 ``LI.photoImg()`` 가 <picture><source type="image/webp" srcset=… sizes=…>
<img src="…jpg" loading="lazy" decoding="async"> 를 만들고, WebP 를 못 쓰는 브라우저는
<source> 를 무시해 원본 JPG 로 폴백한다. 원본 JPG 는 삭제·수정하지 않는다.

사용
    python3 scripts/insu/build_photo_webp.py            # 없는·오래된 파생본만 생성
    python3 scripts/insu/build_photo_webp.py --force    # 전부 다시 생성
    python3 scripts/insu/build_photo_webp.py --check    # 누락·오래된 파생본 확인 (종료코드 1)
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[2]
PHOTOS = ROOT / "assets" / "photos"

# 홈 화면(index.html·shared.js)이 그리는 사진 — hero 슬라이드 5 · 상황 타일 12 ·
# 3대 진단비 하위 3 · 보종 카드 8 · 판례 카드 4 · 하단 배너 1 의 중복 없는 합집합.
HOME_PHOTOS = [
    "child-doctor", "crash-car", "dental", "dental-implant", "eye-exam",
    "eye-machine", "family-park", "fire-smoke", "hero-contract", "hero-court",
    "hero-crash", "hero-hospital", "hero-rainroad", "hero-surgery", "hospital-ward",
    "leak-pipe", "mri", "pet-dog", "pet-vet", "physio", "travel-plane",
]

# 폭 px → WebP 품질 — 1200 은 원본 폭이 1200 미만이면 만들지 않는다.
VARIANTS = {400: 80, 800: 80, 1200: 80}


def output_path(src: Path, width: int) -> Path:
    return src.with_name(f"{src.stem}-{width}.webp")


def widths_for(src_width: int) -> list[int]:
    """원본 폭에서 만들 파생본 폭 목록 — 원본보다 넓게 늘리지 않고, 800 초과 원본만 1200 을 더한다."""
    return [w for w in VARIANTS if w <= src_width]


def is_fresh(src: Path, out: Path) -> bool:
    return out.exists() and out.stat().st_mtime >= src.stat().st_mtime


def main() -> int:
    force = "--force" in sys.argv
    check = "--check" in sys.argv
    made = skipped = 0
    stale: list[str] = []
    missing_src: list[str] = []
    for stem in HOME_PHOTOS:
        src = PHOTOS / f"{stem}.jpg"
        if not src.exists():
            missing_src.append(src.name)
            continue
        with Image.open(src) as im:
            rgb = ImageOps.exif_transpose(im).convert("RGB")
            for width in widths_for(rgb.width):
                out = output_path(src, width)
                if not force and is_fresh(src, out):
                    skipped += 1
                    continue
                stale.append(out.name)
                if check:
                    continue
                height = max(1, round(rgb.height * width / rgb.width))
                resized = rgb if width == rgb.width else rgb.resize((width, height), Image.LANCZOS)
                resized.save(out, "WEBP", quality=VARIANTS[width], method=6)
                made += 1
    verb = "확인" if check else "생성"
    print(f"홈 사진 WebP 파생본 {verb}: 원본 {len(HOME_PHOTOS) - len(missing_src)}장 · "
          f"새로 {len(stale) if check else made} · 유지 {skipped}")
    if missing_src:
        print("원본 없음: " + ", ".join(missing_src))
    if check:
        return 1 if (stale or missing_src) else 0
    return 1 if missing_src else 0


if __name__ == "__main__":
    raise SystemExit(main())
