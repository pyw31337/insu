import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "insu"))
from doc_row_check import row_problem


class DocRowCheckTest(unittest.TestCase):
    def test_normal_row_ok(self):
        self.assertIsNone(row_problem({"sha256": "a" * 64, "text_chars": 120, "extractor": "pdf"}))

    def test_binary_only_allows_zero_chars(self):
        self.assertIsNone(row_problem({"sha256": "a" * 64, "text_chars": 0, "extractor": "binary_metadata_only"}))

    def test_missing_text_chars_is_error(self):
        self.assertIn("text_chars", row_problem({"sha256": "a" * 64, "text_chars": 0, "extractor": "pdf"}))
        self.assertIn("text_chars", row_problem({"sha256": "a" * 64}))

    def test_missing_hash_is_error_even_for_binary(self):
        self.assertIn("sha256", row_problem({"text_chars": 0, "extractor": "binary_metadata_only"}))
        self.assertIn("sha256", row_problem({"sha256": "", "text_chars": 10}))


if __name__ == "__main__":
    unittest.main()
