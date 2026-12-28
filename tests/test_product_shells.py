import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "insu"))

import build_product_pages as shells  # noqa: E402


class ProductShellsTest(unittest.TestCase):
    def setUp(self):
        self.tpl = (ROOT / "product.html").read_text(encoding="utf-8")
        self.tag = shells.product_js_tag(self.tpl)

    def test_product_page_loads_versioned_product_js(self):
        # 「Regenerate product shells」 워크플로가 product.html 에서 뽑는 값과 같은 출처여야 한다
        self.assertRegex(self.tag, r"^js/product\.js\?v=[^\"']+$")
        self.assertEqual(len(re.findall(r"js/product\.js\?v=", self.tpl)), 1)
        self.assertTrue((ROOT / self.tag.split("?")[0]).exists())
        # 버전 표기만 남긴 주석이 먼저 걸려 기대값과 실제 셸 버전이 어긋나지 않도록 주석 참조는 두지 않는다
        self.assertNotIn("product-shell 참조", self.tpl)

    def test_shell_follows_product_page_and_product_key(self):
        cats = {c["id"]: c.get("name") or "" for c in shells.load(shells.DATA / "cats.json", [])}
        sample = sorted(shells.PRODUCT.glob("*.json"))[:3]
        self.assertTrue(sample)
        for path in sample:
            d = shells.load(path, None)
            k = d["k"]
            title, desc = shells.meta_for(d, cats.get(d.get("c"), ""))
            body = shells.render_shell(self.tpl, self.tag, k, title, desc, d.get("n") or "상품",
                                       shells.subline(d, cats.get(d.get("c"), "")))
            self.assertIn(self.tag, body)
            self.assertIn('<base href="../">', body)
            self.assertIn(f"window.INSU_PRODUCT_KEY = \"{k}\"", body)
            self.assertIn(f'data-product="{k}"', body)
            self.assertIn(f'<link rel="canonical" href="https://pyw31337.github.io/insu/product/{k}.html">', body)
            self.assertIn(f'<meta property="og:url" content="https://pyw31337.github.io/insu/product/{k}.html">', body)
            self.assertIn("<noscript>", body)
            # 저장소에 있는 셸이 지금 product.html 과 같은 생성 결과여야 한다
            self.assertEqual((ROOT / "product" / f"{k}.html").read_text(encoding="utf-8"), body)

    def test_template_missing_script_tag_is_an_error(self):
        with self.assertRaises(SystemExit):
            shells.product_js_tag(self.tpl.replace(self.tag, "js/product.js"))


if __name__ == "__main__":
    unittest.main()
