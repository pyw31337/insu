import re
import sys
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "insu"))

import build_photo_webp as photos  # noqa: E402


class HomePhotoWebpTest(unittest.TestCase):
    """홈 사진 WebP 파생본 — 원본 JPG 는 그대로 두고 화면 표시 계층만 파생본을 쓴다."""

    def test_home_derivatives_exist_and_are_smaller(self):
        for stem in photos.HOME_PHOTOS:
            src = photos.PHOTOS / f"{stem}.jpg"
            self.assertTrue(src.exists(), src.name)
            with Image.open(src) as im:
                src_width = im.width
                widths = photos.widths_for(src_width)
            self.assertEqual(widths[:2], [400, 800], stem)
            self.assertEqual(widths, [400, 800, 1200] if src_width >= 1200 else [400, 800], stem)
            for w in widths:
                out = photos.output_path(src, w)
                self.assertTrue(out.exists(), out.name)
                self.assertLess(out.stat().st_size, src.stat().st_size, out.name)
                with Image.open(out) as wi:
                    self.assertEqual(wi.format, "WEBP", out.name)
                    self.assertEqual(wi.width, w, out.name)

    def test_shared_manifest_matches_generated_derivatives(self):
        shared = (ROOT / "shared.js").read_text(encoding="utf-8")
        m = re.search(r"var PHOTO_W = \{(.*?)\};", shared, re.S)
        self.assertIsNotNone(m)
        manifest = {k: int(v) for k, v in re.findall(r'"([a-z0-9-]+)":\s*(\d+)', m.group(1))}
        self.assertEqual(sorted(manifest), sorted(photos.HOME_PHOTOS))
        for stem, max_w in manifest.items():
            with Image.open(photos.PHOTOS / f"{stem}.jpg") as im:
                widths = photos.widths_for(im.width)
            self.assertEqual(max_w, widths[-1], stem)
            for w in widths:
                self.assertTrue((photos.PHOTOS / f"{stem}-{w}.webp").exists(), f"{stem}-{w}.webp")

    def test_home_and_shared_js_render_srcset_with_lazy_async_fallback(self):
        shared = (ROOT / "shared.js").read_text(encoding="utf-8")
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        # shared.js photoImg: <img srcset sizes loading=lazy decoding=async data-fallback>
        for frag in ["-400.webp 400w", "-800.webp 800w", "-1200.webp 1200w", 'loading="lazy"',
                     'decoding="async"', 'data-fallback="', 'sizes="', "fetchpriority"]:
            self.assertIn(frag, shared, frag)
        # 홈 HTML 에 원본 JPG 를 직접 <img src> 로 내보내는 사진 태그가 남아 있지 않다
        direct = re.findall(r'<img[^>]+src="assets/photos/[^"]+\.jpg"[^>]*>', index)
        self.assertEqual(direct, [])
        self.assertIn("hero-contract-800.webp", index)
        self.assertIn('decoding="async"', index)
        # 홈 인라인 스크립트는 모두 LI.photoImg 로 사진을 그린다
        self.assertNotIn("assets/photos/' + ", index)
        self.assertEqual(index.count("LI.photoImg("), 6)

    def test_scene_and_guide_media_use_photoImg(self):
        shared = (ROOT / "shared.js").read_text(encoding="utf-8")
        self.assertEqual(shared.count("photoImg(meta.photo,"), 2)
        self.assertNotIn("assets/photos/' + esc(meta.photo) + '.jpg", shared)


if __name__ == "__main__":
    unittest.main()
