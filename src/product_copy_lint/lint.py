"""Core checks for product copy."""
from __future__ import annotations

import heapq
import html
import math
import re
from collections import Counter
from dataclasses import dataclass, field, asdict
from html.parser import HTMLParser
from typing import Iterable

from .phrases import (
    CHATBOT_RESIDUE,
    GENERIC_PHRASES,
    HYPE_WORDS,
    MATERIALS,
    RISKY_CLAIMS,
    SPEC_UNITS,
)

SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}
SEVERITY_WEIGHT = {"error": 25, "warning": 8, "info": 3}


@dataclass
class Finding:
    rule: str
    severity: str
    message: str
    excerpt: str = ""
    suggestion: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ProductCopy:
    """One piece of product copy to check."""
    id: str
    title: str
    text: str  # plain text
    line: int | None = None  # source line in a CSV, if any
    raw: str = ""  # original, possibly HTML


@dataclass
class Result:
    product: ProductCopy
    findings: list[Finding] = field(default_factory=list)
    score: int = 100
    words: int = 0

    def to_dict(self) -> dict:
        return {
            "id": self.product.id,
            "title": self.product.title,
            "line": self.product.line,
            "words": self.words,
            "score": self.score,
            "findings": [f.to_dict() for f in self.findings],
        }


class _TextExtractor(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "table", "section"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        if tag in self.BLOCK:
            self.parts.append("\n")
        if tag == "li":
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip:
            self.skip -= 1
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def html_to_text(value: str) -> str:
    """Strip HTML tags, keeping block boundaries as newlines."""
    if "<" not in value and "&" not in value:
        return value
    p = _TextExtractor()
    try:
        p.feed(value)
        p.close()
    except Exception:  # malformed markup: fall back to a regex strip
        return html.unescape(re.sub(r"<[^>]+>", " ", value))
    text = "".join(p.parts)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def _phrase_regex(phrase: str) -> re.Pattern:
    esc = re.escape(phrase)
    left = r"(?<!\w)" if phrase[0].isalnum() else ""
    right = r"(?!\w)" if phrase[-1].isalnum() else ""
    return re.compile(left + esc + right, re.IGNORECASE)


_GENERIC = [(p, s, _phrase_regex(p)) for p, s in GENERIC_PHRASES]
_RISKY = [(p, s, _phrase_regex(p)) for p, s in RISKY_CLAIMS]
_RESIDUE = [(p, _phrase_regex(p) if p[0].isalnum() else re.compile(re.escape(p), re.IGNORECASE)) for p in CHATBOT_RESIDUE]
_HYPE = re.compile(r"(?<!\w)(" + "|".join(re.escape(w) for w in HYPE_WORDS) + r")(?!\w)", re.IGNORECASE)
_MATERIAL = re.compile(r"(?<!\w)(" + "|".join(re.escape(m) for m in sorted(set(MATERIALS), key=len, reverse=True)) + r")(?!\w)", re.IGNORECASE)
_UNIT_ALT = "|".join(re.escape(u) for u in sorted(SPEC_UNITS, key=len, reverse=True))
_MEASURE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:" + _UNIT_ALT + r")(?!\w)", re.IGNORECASE)
_DIMENSION = re.compile(r"\d+(?:[.,]\d+)?\s*[x×]\s*\d+", re.IGNORECASE)
_NUMBER = re.compile(r"\d")
_WORD = re.compile(r"[\w'’-]+")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_EMOJI = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF]"
)


def words(text: str) -> list[str]:
    return _WORD.findall(text)


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_SPLIT.split(text) if s.strip()]


def _excerpt(text: str, start: int, end: int, width: int = 40) -> str:
    a = max(0, start - width)
    b = min(len(text), end + width)
    snippet = text[a:b].replace("\n", " ")
    return ("…" if a > 0 else "") + snippet.strip() + ("…" if b < len(text) else "")


@dataclass
class Options:
    min_words: int = 50
    max_words: int = 400
    max_sentence_words: int = 35
    hype_threshold: int = 3
    similarity_threshold: float = 0.6
    ignore: set[str] = field(default_factory=set)
    extra_generic: list[str] = field(default_factory=list)
    allow: list[str] = field(default_factory=list)


def _allowed(match_text: str, opts: Options) -> bool:
    mt = match_text.lower()
    return any(mt == a.lower() or a.lower() in mt for a in opts.allow)


def check_copy(product: ProductCopy, opts: Options | None = None) -> Result:
    """Run all single-product checks."""
    opts = opts or Options()
    text = product.text
    findings: list[Finding] = []
    wc = len(words(text))

    if not text.strip():
        findings.append(Finding("empty", "error", "Description is empty."))
        return _finish(product, findings, wc, opts)

    # Leftover chatbot / template text. One finding per phrase; overlapping
    # matches from different phrases ("Sure! Here" / "Here's a product description")
    # are merged into one.
    residue: list[tuple[int, int, str]] = []
    for phrase, rx in _RESIDUE:
        m = rx.search(text)
        if m and not _allowed(m.group(0), opts):
            residue.append((m.start(), m.end(), m.group(0)))
    residue.sort(key=lambda s: (s[0], -(s[1] - s[0])))
    merged: list[list] = []
    for start, end, matched in residue:
        if merged and start < merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
            continue
        merged.append([start, end, matched])
    for start, end, matched in merged:
        findings.append(Finding(
            "chatbot-residue", "error",
            f"Leftover AI/template text: '{matched}'.",
            _excerpt(text, start, end),
            "remove it before publishing",
        ))

    # Generic stock phrases. Overlapping matches (e.g. "the perfect blend of" and
    # "perfect blend of", or "it's not just" and "not just a") are reported once.
    extra = [(p, "replace with a product-specific detail", _phrase_regex(p)) for p in opts.extra_generic]
    spans: list[tuple[int, int, str, str]] = []
    for phrase, suggestion, rx in _GENERIC + extra:
        for m in rx.finditer(text):
            if not _allowed(m.group(0), opts):
                spans.append((m.start(), m.end(), m.group(0), suggestion))
    spans.sort(key=lambda s: (s[0], -(s[1] - s[0])))
    kept: list[tuple[int, int, str, str]] = []
    for s in spans:
        if any(s[0] < k[1] and k[0] < s[1] for k in kept):
            continue
        kept.append(s)
    for start, end, matched, suggestion in kept:
        findings.append(Finding(
            "generic-phrase", "warning",
            f"Generic phrase: '{matched}'.",
            _excerpt(text, start, end),
            suggestion,
        ))

    # Risky claims.
    for phrase, suggestion, rx in _RISKY:
        m = rx.search(text)
        if m and not _allowed(m.group(0), opts):
            findings.append(Finding(
                "risky-claim", "warning",
                f"Claim that may need substantiation: '{m.group(0)}'.",
                _excerpt(text, m.start(), m.end()),
                suggestion,
            ))

    # Stacked hype adjectives.
    hype = [m for m in _HYPE.finditer(text) if not _allowed(m.group(0), opts)]
    if len(hype) >= opts.hype_threshold:
        uniq = sorted({m.group(0).lower() for m in hype})
        findings.append(Finding(
            "hype-stack", "warning",
            f"{len(hype)} hype adjectives ({', '.join(uniq)}).",
            _excerpt(text, hype[0].start(), hype[0].end()),
            "swap adjectives for facts: materials, sizes, what it does",
        ))

    # Specificity: does the copy contain anything checkable?
    has_measure = bool(_MEASURE.search(text) or _DIMENSION.search(text))
    has_material = bool(_MATERIAL.search(text))
    has_number = bool(_NUMBER.search(text))
    if wc >= 15 and not (has_measure or has_material or has_number):
        findings.append(Finding(
            "no-specifics", "warning",
            "No concrete details found (no numbers, measurements or materials).",
            "",
            "add specifics a shopper can check: size, weight, material, what's in the box",
        ))

    # Length.
    if wc < opts.min_words:
        findings.append(Finding(
            "too-short", "warning" if wc < opts.min_words / 2 else "info",
            f"Short description: {wc} words (minimum {opts.min_words}).",
            "",
            "cover what it is, who it is for, materials/specs, and how to use or care for it",
        ))
    elif wc > opts.max_words:
        findings.append(Finding(
            "too-long", "info",
            f"Long description: {wc} words (maximum {opts.max_words}).",
            "",
            "move specs into a list and cut repetition",
        ))

    # Long sentences.
    for s in sentences(text):
        n = len(words(s))
        if n > opts.max_sentence_words:
            findings.append(Finding(
                "long-sentence", "info",
                f"Sentence with {n} words.",
                s[:90] + ("…" if len(s) > 90 else ""),
                "split it into shorter sentences",
            ))

    # Shouting and punctuation.
    caps = [w for w in words(text) if len(w) >= 4 and w.isupper() and w.isalpha()]
    if len(caps) >= 3:
        findings.append(Finding(
            "all-caps", "info",
            f"{len(caps)} words in ALL CAPS ({', '.join(sorted(set(caps))[:5])}).",
            "",
            "use normal capitalization",
        ))
    bangs = text.count("!")
    if bangs >= 3:
        findings.append(Finding("exclamation", "info", f"{bangs} exclamation marks.", "", "keep at most one"))
    emojis = _EMOJI.findall(text)
    if len(emojis) >= 4:
        findings.append(Finding("emoji", "info", f"{len(emojis)} emoji.", "", "use emoji sparingly in product copy"))

    # Repeated sentences inside one description.
    seen: dict[str, int] = {}
    for s in sentences(text):
        key = re.sub(r"\W+", " ", s.lower()).strip()
        if len(key.split()) >= 4:
            seen[key] = seen.get(key, 0) + 1
    for key, n in seen.items():
        if n > 1:
            findings.append(Finding("repeated-sentence", "info", f"Sentence repeated {n} times.", key[:90], "remove the duplicate"))

    # Title repeated as the whole description.
    if product.title and text.strip().lower().rstrip(".") == product.title.strip().lower():
        findings.append(Finding("title-only", "warning", "Description is just the product title.", "", "write a real description"))

    return _finish(product, findings, wc, opts)


def _finish(product: ProductCopy, findings: list[Finding], wc: int, opts: Options) -> Result:
    findings = [f for f in findings if f.rule not in opts.ignore]
    findings.sort(key=lambda f: SEVERITY_ORDER[f.severity])
    score = 100
    per_rule: dict[str, int] = {}
    for f in findings:
        # Cap repeated hits of the same rule so one noisy rule can't zero the score alone.
        per_rule[f.rule] = per_rule.get(f.rule, 0) + 1
        if per_rule[f.rule] <= 4:
            score -= SEVERITY_WEIGHT[f.severity]
    return Result(product, findings, max(0, score), wc)


# ---------- cross-product checks ----------

def _shingles(text: str, k: int = 4) -> set[tuple[str, ...]]:
    toks = [w.lower() for w in words(text)]
    if len(toks) < k:
        return {tuple(toks)} if toks else set()
    return {tuple(toks[i:i + k]) for i in range(len(toks) - k + 1)}


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _candidate_pairs(items: list, threshold: float):
    """Yield every pair that can meet the similarity threshold, in (i, j) order.

    Exact prefix filtering: order shingles from rare to common. Two sets with
    Jaccard similarity t must share at least ceil(t * size) shingles of each set,
    so their prefixes of size - ceil(t * size) + 1 must overlap. Identical sets
    are grouped so their similarity is computed only once.
    """
    if not 0 < threshold <= 1:
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                yield i, j, None
        return

    groups: dict[frozenset, list[int]] = {}
    for i, (_, shingles) in enumerate(items):
        if shingles:
            groups.setdefault(frozenset(shingles), []).append(i)
    reps = list(groups.keys())
    freq: Counter = Counter()
    for g in reps:
        freq.update(g)
    ids = {sh: n for n, sh in enumerate(sorted(freq, key=lambda sh: (freq[sh], sh)))}

    index: dict[int, list[int]] = {}
    pairs: list[tuple[int, int, float]] = []
    for gk, g in enumerate(reps):
        members = groups[g]
        for x in range(len(members)):
            for y in range(x + 1, len(members)):
                pairs.append((members[x], members[y], 1.0))
        n = len(g)
        prefix_len = max(1, n - math.ceil(threshold * n - 1e-9) + 1)
        encoded = (ids[sh] for sh in g)
        if prefix_len * 3 < n:
            prefix = heapq.nsmallest(prefix_len, encoded)
        else:
            prefix = sorted(encoded)[:prefix_len]
        candidates: set[int] = set()
        for token in prefix:
            candidates.update(index.get(token, ()))
        for other in candidates:
            h = reps[other]
            lo, hi = sorted((n, len(h)))
            if lo / hi < threshold:
                continue
            sim = jaccard(g, h)
            if sim >= threshold:
                for x in members:
                    for y in groups[h]:
                        pairs.append((x, y, sim) if x < y else (y, x, sim))
        for token in prefix:
            index.setdefault(token, []).append(gk)
    pairs.sort()
    yield from pairs


def find_duplicates(results: list[Result], opts: Options | None = None) -> None:
    """Flag products whose descriptions are near-identical to another product's.

    Adds a 'duplicate-copy' finding in place. Uses word 4-shingle Jaccard similarity.
    """
    opts = opts or Options()
    if "duplicate-copy" in opts.ignore:
        return
    items = [(r, _shingles(r.product.text)) for r in results if len(words(r.product.text)) >= 15]
    threshold = opts.similarity_threshold
    changed: dict[int, Result] = {}
    for i, j, sim in _candidate_pairs(items, threshold):
        ri, si = items[i]
        rj, sj = items[j]
        if ri.product.id == rj.product.id:
            continue
        if sim is None:
            sim = jaccard(si, sj)
        if sim >= threshold:
            pct = round(sim * 100)
            for a, b, k in ((ri, rj, i), (rj, ri, j)):
                a.findings.append(Finding(
                    "duplicate-copy", "warning",
                    f"Description is {pct}% similar to '{b.product.id}'.",
                    "",
                    "write copy that describes what is different about this product",
                ))
                a.score = max(0, a.score - SEVERITY_WEIGHT["warning"])
                changed[k] = a
    # Appending keeps relative order; one stable sort gives the same result as
    # sorting after every match.
    for a in changed.values():
        a.findings.sort(key=lambda f: SEVERITY_ORDER[f.severity])


def lint(products: Iterable[ProductCopy], opts: Options | None = None) -> list[Result]:
    opts = opts or Options()
    results = [check_copy(p, opts) for p in products]
    find_duplicates(results, opts)
    return results
