import random
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import product_copy_lint.lint as lintmod
from product_copy_lint.lint import Finding, Options, ProductCopy, Result, find_duplicates, jaccard, _shingles


def make(texts):
    return [Result(ProductCopy(id=f"p{i}", title="", text=t),
                   [Finding("empty", "error", "e"), Finding("emoji", "info", "i")])
            for i, t in enumerate(texts)]


def state(results):
    return [r.to_dict() for r in results]


class DuplicateIndexTests(unittest.TestCase):
    def test_matches_exhaustive_comparison(self):
        rng = random.Random(7)
        vocab = [f"w{i}" for i in range(6)]
        texts = []
        for i in range(60):
            if texts and i % 5 == 0:
                texts.append(rng.choice(texts))
            elif texts and i % 3 == 0:
                w = rng.choice(texts).split()
                w[rng.randrange(len(w))] = rng.choice(vocab)
                texts.append(" ".join(w))
            else:
                texts.append(" ".join(rng.choice(vocab + [f"x{i}"]) for _ in range(rng.choice([5, 15, 20, 30]))))
        for threshold in (0.0, 0.05, 0.2, 0.5, 0.6, 0.8, 0.99, 1.0):
            with self.subTest(threshold=threshold):
                expected = make(texts)
                expected[1].product.id = expected[0].product.id
                actual = make(texts)
                actual[1].product.id = actual[0].product.id
                opts = Options(similarity_threshold=threshold)
                sets = [_shingles(x.product.text) if len(x.product.text.split()) >= 15 else set() for x in expected]
                for i in range(len(expected)):
                    for j in range(i + 1, len(expected)):
                        if expected[i].product.id == expected[j].product.id:
                            continue
                        sim = jaccard(sets[i], sets[j])
                        if sets[i] and sets[j] and sim >= threshold:
                            for a, b in ((i, j), (j, i)):
                                expected[a].findings.append(Finding(
                                    "duplicate-copy", "warning",
                                    f"Description is {round(sim * 100)}% similar to '{expected[b].product.id}'.",
                                    "",
                                    "write copy that describes what is different about this product"))
                                expected[a].findings.sort(key=lambda f: lintmod.SEVERITY_ORDER[f.severity])
                                expected[a].score = max(0, expected[a].score - 8)
                find_duplicates(actual, opts)
                self.assertEqual(state(actual), state(expected))

    def test_skips_unrelated_pairs(self):
        texts = [" ".join(f"p{i}w{j}" for j in range(30)) for i in range(100)]
        texts.append(texts[3])
        results = make(texts)
        with mock.patch.object(lintmod, "jaccard", wraps=jaccard) as spy:
            find_duplicates(results)
        self.assertLess(spy.call_count, 100)
        self.assertIn("duplicate-copy", [f.rule for f in results[3].findings])
        self.assertEqual(results[3].score, 92)

    def test_ignored_duplicate_rule(self):
        results = make([" ".join(f"word{i}" for i in range(20))] * 2)
        find_duplicates(results, Options(ignore={"duplicate-copy"}))
        self.assertEqual([r.score for r in results], [100, 100])


if __name__ == "__main__":
    unittest.main()
