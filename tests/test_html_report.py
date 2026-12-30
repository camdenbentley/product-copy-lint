import base64
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from product_copy_lint.html_report import render_html  # noqa: E402
from product_copy_lint.lint import ProductCopy, lint  # noqa: E402


class Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


class HtmlReportTests(unittest.TestCase):
    def test_escapes_untrusted_product_content(self):
        attack = '<script>alert("x")</script>'
        products = [ProductCopy(id='"><img src=x onerror=alert(1)>', title=attack,
                                text=attack + " Sure! Here is a product description & more.", line=3)]
        page = render_html(lint(products))
        parser = Collector()
        parser.feed(page)
        self.assertEqual(sum(1 for t, _ in parser.tags if t == "script"), 1)
        self.assertFalse(any(t == "img" for t, _ in parser.tags))
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("&amp; more.", page)

    def test_includes_clean_and_flagged_products(self):
        good = ("Ribbed beanie knitted from 100% merino wool. Measures 22 cm tall with a 7 cm folded brim and "
                "stretches to fit heads 54-60 cm. Hand wash cold and dry flat. One size. The ribbing holds its "
                "shape after repeated wear, and the folded brim can be worn up or down to cover the ears.")
        page = render_html(lint([ProductCopy("good", "Good beanie", good), ProductCopy("bad", "", "")]))
        parser = Collector()
        parser.feed(page)
        cards = [a for t, a in parser.tags if t == "details" and a.get("class") == "product"]
        self.assertEqual(len(cards), 2)
        self.assertEqual(cards[0]["data-severities"], "")
        self.assertIn("open", cards[1])
        self.assertIn("No findings.", page)
        self.assertIn('<option value="empty">empty</option>', page)

    def test_content_security_policy_matches_inline_code(self):
        page = render_html(lint([ProductCopy("a", "A", "Elevate your day")]))
        for tag in ("script", "style"):
            content = re.search(f"<{tag}>(.*?)</{tag}>", page, re.S).group(1)
            digest = base64.b64encode(hashlib.sha256(content.encode()).digest()).decode()
            self.assertIn(f"sha256-{digest}", page)
        self.assertNotRegex(page, r'(?:src|href)="https?://')

    def test_empty_report(self):
        self.assertIn("No products were found.", render_html([]))

    def test_cli_writes_html_and_preserves_exit_code(self):
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, "report.html")
            p = subprocess.run([sys.executable, "-m", "product_copy_lint", str(ROOT / "examples" / "products.csv"),
                                "--format", "html", "--sort", "score", "-o", str(out)],
                               env=env, capture_output=True, text=True)
            self.assertEqual(p.returncode, 1, p.stderr)
            self.assertEqual(p.stdout, "")
            page = out.read_text(encoding="utf-8")
            self.assertTrue(page.startswith("<!DOCTYPE html>"))
            self.assertIn("silk-scarf", page)
            self.assertIn("duplicate-copy", page)
            p2 = subprocess.run([sys.executable, "-m", "product_copy_lint", str(ROOT / "examples" / "bottle.txt"),
                                 "--format", "html"], env=env, capture_output=True, text=True)
            self.assertEqual(p2.returncode, 0, p2.stderr)
            self.assertIn("<!DOCTYPE html>", p2.stdout)


if __name__ == "__main__":
    unittest.main()
