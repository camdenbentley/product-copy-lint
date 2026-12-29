import csv
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from product_copy_lint.cli import main  # noqa: E402
from product_copy_lint.inputs import InputError, load_csv, load_path  # noqa: E402
from product_copy_lint.lint import Options, ProductCopy, check_copy, html_to_text, lint  # noqa: E402

EXAMPLES = ROOT / "examples"

GOOD = (
    "Ribbed beanie knitted from 100% merino wool. Measures 22 cm tall with a 7 cm folded brim and "
    "stretches to fit heads 54-60 cm. Hand wash cold and dry flat. One size. The ribbing holds its "
    "shape after repeated wear, and the folded brim can be worn up or down to cover the ears. Merino "
    "stays warm when damp and does not itch like coarser wool, which makes it a good pick for winter "
    "commutes and ski trips."
)


def rules(result):
    return [f.rule for f in result.findings]


def check(text, title="", opts=None):
    return check_copy(ProductCopy(id="p", title=title, text=text), opts)


class HtmlTests(unittest.TestCase):
    def test_strips_tags_and_keeps_blocks(self):
        text = html_to_text("<p>Hello <b>world</b></p><ul><li>One</li><li>Two &amp; three</li></ul>")
        self.assertIn("Hello world", text)
        self.assertIn("Two & three", text)
        self.assertNotIn("<", text)
        self.assertEqual(len([l for l in text.splitlines() if l.strip()]), 3)

    def test_plain_text_unchanged(self):
        self.assertEqual(html_to_text("Just text, 5 < 6 maybe"), "Just text, 5 < 6 maybe")

    def test_script_removed(self):
        self.assertNotIn("alert", html_to_text("<p>Hi</p><script>alert(1)</script>"))


class RuleTests(unittest.TestCase):
    def test_good_copy_is_clean(self):
        r = check(GOOD, "Wool Beanie")
        self.assertEqual(r.findings, [], rules(r))
        self.assertEqual(r.score, 100)

    def test_generic_phrases(self):
        r = check("Elevate your day with this must-have item made of cotton, 20 cm wide, for daily use.")
        msgs = [f.message for f in r.findings if f.rule == "generic-phrase"]
        self.assertTrue(any("Elevate your" in m for m in msgs))
        self.assertTrue(any("must-have" in m for m in msgs))

    def test_overlapping_phrases_reported_once(self):
        r = check("It is the perfect blend of comfort and linen, 30 cm.")
        generic = [f for f in r.findings if f.rule == "generic-phrase"]
        self.assertEqual(len(generic), 1)

    def test_word_boundaries(self):
        # "cure" must not match inside "secure" or "manicure".
        r = check(GOOD + " The strap keeps it secure, and it works after a manicure.")
        self.assertNotIn("risky-claim", rules(r))

    def test_chatbot_residue_is_error(self):
        r = check("Sure! Here's a product description for a cotton shirt, size M.")
        errs = [f for f in r.findings if f.severity == "error"]
        self.assertTrue(errs)
        self.assertTrue(all(f.rule == "chatbot-residue" for f in errs))

    def test_placeholder(self):
        r = check("Made from [insert material] and weighs 200 g, sized for adults who travel often.")
        self.assertIn("chatbot-residue", rules(r))

    def test_risky_claim(self):
        r = check(GOOD + " Clinically proven to cure headaches.")
        self.assertIn("risky-claim", rules(r))

    def test_hype_stack(self):
        r = check("An amazing, incredible and stunning cotton shirt. It is 70 cm long and weighs 180 g.")
        self.assertIn("hype-stack", rules(r))
        r2 = check(GOOD + " It looks stunning.")
        self.assertNotIn("hype-stack", rules(r2))

    def test_no_specifics(self):
        r = check("This bottle keeps your drinks at the right temperature and looks great on any desk at work or home.")
        self.assertIn("no-specifics", rules(r))
        self.assertNotIn("no-specifics", rules(check(GOOD)))

    def test_empty(self):
        r = check("   ")
        self.assertEqual(rules(r), ["empty"])
        self.assertEqual(r.findings[0].severity, "error")

    def test_title_only(self):
        r = check("Straw Tote", "Straw Tote")
        self.assertIn("title-only", rules(r))

    def test_too_short_severity(self):
        short = check("Cotton socks, 3 pack.")
        self.assertTrue(any(f.rule == "too-short" and f.severity == "warning" for f in short.findings))
        mid = check(" ".join(["cotton"] * 30))
        self.assertTrue(any(f.rule == "too-short" and f.severity == "info" for f in mid.findings))

    def test_style_infos(self):
        r = check(GOOD + " BUY NOW TODAY!!! HURRY SALE!!!" + "😀" * 5)
        rs = rules(r)
        self.assertIn("all-caps", rs)
        self.assertIn("exclamation", rs)
        self.assertIn("emoji", rs)

    def test_repeated_sentence(self):
        r = check(GOOD + " Ships from our warehouse in two days. Ships from our warehouse in two days.")
        self.assertIn("repeated-sentence", rules(r))

    def test_long_sentence(self):
        r = check("This " + "very " * 40 + "long sentence about cotton ends here.")
        self.assertIn("long-sentence", rules(r))

    def test_ignore_rule(self):
        r = check("Elevate your day with cotton, 20 cm.", opts=Options(ignore={"generic-phrase"}))
        self.assertNotIn("generic-phrase", rules(r))

    def test_allow_phrase(self):
        r = check("Elevate your day with cotton, 20 cm.", opts=Options(allow=["elevate your"]))
        self.assertNotIn("generic-phrase", rules(r))

    def test_extra_phrase(self):
        r = check(GOOD + " Coastal vibes included.", opts=Options(extra_generic=["coastal vibes"]))
        self.assertIn("generic-phrase", rules(r))

    def test_score_never_negative(self):
        bad = "Sure! Here's a product description. " + "Elevate your amazing incredible stunning gorgeous premium perfect seamless effortless cure miracle " * 5
        r = check(bad)
        self.assertGreaterEqual(r.score, 0)
        self.assertLess(r.score, 50)


class DuplicateTests(unittest.TestCase):
    def test_duplicates_flagged_both_ways(self):
        a = ProductCopy("cap", "", "Elevate your summer style with this linen cap for the beach or brunch with friends and family on warm sunny days.")
        b = ProductCopy("bucket", "", "Elevate your summer style with this linen bucket hat for the beach or brunch with friends and family on warm sunny days.")
        c = ProductCopy("beanie", "", GOOD)
        res = {r.product.id: r for r in lint([a, b, c])}
        self.assertIn("duplicate-copy", rules(res["cap"]))
        self.assertIn("duplicate-copy", rules(res["bucket"]))
        self.assertNotIn("duplicate-copy", rules(res["beanie"]))

    def test_similarity_threshold(self):
        a = ProductCopy("cap", "", "Elevate your summer style with this linen cap for the beach or brunch with friends and family on warm sunny days.")
        b = ProductCopy("bucket", "", "Elevate your summer style with this linen bucket hat for the beach or brunch with friends and family on warm sunny days.")
        res = lint([a, b], Options(similarity_threshold=0.99))
        self.assertFalse(any("duplicate-copy" in rules(r) for r in res))


class InputTests(unittest.TestCase):
    def test_shopify_csv_groups_variants(self):
        products = load_path(str(EXAMPLES / "products.csv"))
        ids = [p.id for p in products]
        self.assertEqual(ids, ["linen-cap", "linen-bucket", "silk-scarf", "wool-beanie", "straw-tote"])
        self.assertEqual(products[0].line, 2)
        self.assertNotIn("<p>", products[0].text)

    def test_semicolon_csv_with_description_column(self):
        text = "SKU;Name;Description\nA1;Mug;Ceramic mug, 350 ml\nA2;Cup;Glass cup\n"
        products = load_csv(text)
        self.assertEqual([p.id for p in products], ["A1", "A2"])
        self.assertEqual(products[0].title, "Mug")

    def test_body_column_override(self):
        text = "Handle,Title,Copy\nx,Thing,Some copy\n"
        self.assertEqual(load_csv(text, body_column="Copy")[0].text, "Some copy")
        with self.assertRaises(InputError):
            load_csv(text, body_column="Nope")

    def test_missing_description_column(self):
        with self.assertRaises(InputError):
            load_csv("Handle,Title\nx,Thing\n")

    def test_missing_file(self):
        with self.assertRaises(InputError):
            load_path("/nonexistent/path/file.csv")

    def test_directory(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.txt").write_text("hello cotton", encoding="utf-8")
            Path(d, "b.md").write_text("world linen", encoding="utf-8")
            Path(d, "skip.png").write_bytes(b"\x89PNG")
            ids = sorted(p.id for p in load_path(d))
            self.assertEqual(ids, ["a.txt", "b.md"])

    def test_latin1_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "x.txt")
            p.write_bytes("Café mug, 300 ml".encode("cp1252"))
            self.assertIn("Café", load_path(str(p))[0].text)


class CliTests(unittest.TestCase):
    def run_cli(self, *args, stdin=None):
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), NO_COLOR="1")
        return subprocess.run([sys.executable, "-m", "product_copy_lint", *args], input=stdin,
                              capture_output=True, text=True, env=env)

    def test_example_csv_fails_on_errors(self):
        p = self.run_cli(str(EXAMPLES / "products.csv"))
        self.assertEqual(p.returncode, 1)
        self.assertIn("silk-scarf", p.stdout)
        self.assertNotIn("wool-beanie —", p.stdout)
        self.assertIn("5 product(s) checked", p.stdout)

    def test_warnings_only_pass_by_default_fail_strict(self):
        self.assertEqual(self.run_cli(str(EXAMPLES / "bottle.txt")).returncode, 0)
        self.assertEqual(self.run_cli(str(EXAMPLES / "bottle.txt"), "--strict").returncode, 1)
        self.assertEqual(self.run_cli(str(EXAMPLES / "bottle.txt"), "--fail-on", "never").returncode, 0)

    def test_json_output(self):
        p = self.run_cli(str(EXAMPLES / "products.csv"), "--format", "json")
        doc = json.loads(p.stdout)
        self.assertEqual(doc["summary"]["products"], 5)
        self.assertEqual(doc["summary"]["error"], 2)
        ids = {x["id"]: x for x in doc["products"]}
        self.assertEqual(ids["wool-beanie"]["findings"], [])

    def test_csv_output(self):
        p = self.run_cli(str(EXAMPLES / "products.csv"), "--format", "csv")
        rows = list(csv.DictReader(io.StringIO(p.stdout)))
        self.assertTrue(rows)
        self.assertIn("rule", rows[0])
        self.assertTrue(any(r["id"] == "linen-cap" and r["rule"] == "duplicate-copy" for r in rows))

    def test_stdin(self):
        p = self.run_cli("-", "--format", "json", stdin="Elevate your look with this seamless amazing incredible premium thing.")
        self.assertEqual(json.loads(p.stdout)["summary"]["products"], 1)

    def test_min_score(self):
        self.assertEqual(self.run_cli(str(EXAMPLES / "bottle.txt"), "--min-score", "80").returncode, 1)

    def test_sort_by_score(self):
        p = self.run_cli(str(EXAMPLES / "products.csv"), "--format", "json", "--sort", "score")
        scores = [x["score"] for x in json.loads(p.stdout)["products"]]
        self.assertEqual(scores, sorted(scores))

    def test_output_file(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, "report.json")
            p = self.run_cli(str(EXAMPLES / "products.csv"), "--format", "json", "-o", str(out))
            self.assertEqual(p.stdout, "")
            self.assertEqual(json.loads(out.read_text())["summary"]["products"], 5)

    def test_errors(self):
        self.assertEqual(self.run_cli("/nope/missing.csv").returncode, 2)
        self.assertEqual(self.run_cli(str(EXAMPLES / "products.csv"), "--ignore", "bogus").returncode, 2)
        self.assertEqual(self.run_cli().returncode, 2)

    def test_list_rules_and_version(self):
        p = self.run_cli("--list-rules")
        self.assertEqual(p.returncode, 0)
        self.assertIn("duplicate-copy", p.stdout)
        self.assertEqual(self.run_cli("--version").returncode, 0)

    def test_summary_only(self):
        p = self.run_cli(str(EXAMPLES / "products.csv"), "--summary-only")
        self.assertEqual(len(p.stdout.strip().splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
