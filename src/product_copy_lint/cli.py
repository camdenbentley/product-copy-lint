"""Command-line interface for product-copy-lint."""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys

from . import __version__
from .html_report import render_html
from .inputs import InputError, load_path
from .lint import Options, Result, SEVERITY_ORDER, lint

RULES = [
    ("empty", "error", "description is empty"),
    ("chatbot-residue", "error", "leftover AI chat text or unfilled template placeholders"),
    ("generic-phrase", "warning", "stock ecommerce/AI phrases that fit any product"),
    ("risky-claim", "warning", "health, safety, environmental or superlative claims that may need proof"),
    ("hype-stack", "warning", "several hype adjectives piled together"),
    ("no-specifics", "warning", "no numbers, measurements or materials"),
    ("duplicate-copy", "warning", "description nearly identical to another product's"),
    ("title-only", "warning", "description is just the product title"),
    ("too-short", "warning/info", "fewer words than --min-words"),
    ("too-long", "info", "more words than --max-words"),
    ("long-sentence", "info", "a sentence longer than --max-sentence-words"),
    ("all-caps", "info", "several words in ALL CAPS"),
    ("exclamation", "info", "three or more exclamation marks"),
    ("emoji", "info", "four or more emoji"),
    ("repeated-sentence", "info", "the same sentence appears more than once"),
]


class _Style:
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def __call__(self, text: str, code: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else text


SEV_COLOR = {"error": "31;1", "warning": "33", "info": "36"}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="product-copy-lint",
        description="Check product descriptions for generic AI-sounding copy, leftover chatbot text, "
                    "vague claims, missing specifics and duplicated descriptions.",
        epilog="Exit codes: 0 = nothing at or above --fail-on, 1 = findings at or above --fail-on, 2 = usage/input error.",
    )
    p.add_argument("paths", nargs="*", help="CSV export, .txt/.md/.html file, directory, or - for stdin")
    p.add_argument("--body-column", help="CSV column holding the description (auto-detected by default)")
    p.add_argument("--format", choices=["text", "json", "csv", "html"], default="text", help="output format (default: text)")
    p.add_argument("-o", "--output", help="write the report to this file instead of stdout")
    p.add_argument("--min-words", type=int, default=50, help="flag descriptions shorter than this (default: 50)")
    p.add_argument("--max-words", type=int, default=400, help="flag descriptions longer than this (default: 400)")
    p.add_argument("--max-sentence-words", type=int, default=35, help="flag sentences longer than this (default: 35)")
    p.add_argument("--hype-threshold", type=int, default=3, help="hype adjectives needed to flag hype-stack (default: 3)")
    p.add_argument("--similarity", type=float, default=0.6, metavar="0-1",
                   help="similarity at which two descriptions count as duplicates (default: 0.6)")
    p.add_argument("--ignore", action="append", default=[], metavar="RULE",
                   help="disable a rule (repeatable or comma-separated)")
    p.add_argument("--extra-phrase", action="append", default=[], metavar="PHRASE",
                   help="add a brand-specific phrase to flag as generic (repeatable)")
    p.add_argument("--allow", action="append", default=[], metavar="PHRASE",
                   help="never flag this word or phrase (repeatable)")
    p.add_argument("--min-score", type=int, default=None, metavar="N",
                   help="also fail (exit 1) if any product scores below N")
    p.add_argument("--fail-on", choices=["error", "warning", "info", "never"], default="error",
                   help="lowest severity that makes the exit code 1 (default: error)")
    p.add_argument("--strict", action="store_true", help="same as --fail-on warning")
    p.add_argument("--sort", choices=["input", "score"], default="input", help="order products in the report")
    p.add_argument("--summary-only", action="store_true", help="print only the summary line")
    p.add_argument("--no-color", action="store_true", help="disable colored output")
    p.add_argument("--list-rules", action="store_true", help="list all rules and exit")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def _split(values: list[str]) -> list[str]:
    out: list[str] = []
    for v in values:
        out.extend(x.strip() for x in v.split(",") if x.strip())
    return out


def render_text(results: list[Result], style: _Style, summary_only: bool) -> str:
    lines: list[str] = []
    if not summary_only:
        for r in results:
            if not r.findings:
                continue
            loc = f" (line {r.product.line})" if r.product.line else ""
            title = f" — {r.product.title}" if r.product.title and r.product.title != r.product.id else ""
            lines.append(style(f"{r.product.id}", "1") + title + loc + f"  score {r.score}/100")
            for f in r.findings:
                tag = style(f"{f.severity:<7}", SEV_COLOR[f.severity])
                lines.append(f"  {tag} {f.rule:<17} {f.message}")
                if f.excerpt:
                    lines.append(f"          {style('> ' + f.excerpt, '2')}")
                if f.suggestion:
                    lines.append(f"          {style('fix: ' + f.suggestion, '2')}")
            lines.append("")
    lines.append(summary(results))
    return "\n".join(lines) + "\n"


def summary(results: list[Result]) -> str:
    counts = {"error": 0, "warning": 0, "info": 0}
    flagged = 0
    for r in results:
        if r.findings:
            flagged += 1
        for f in r.findings:
            counts[f.severity] += 1
    avg = round(sum(r.score for r in results) / len(results)) if results else 0
    return (f"{len(results)} product(s) checked, {flagged} with findings: "
            f"{counts['error']} error(s), {counts['warning']} warning(s), {counts['info']} info. "
            f"Average score {avg}/100.")


def render_json(results: list[Result]) -> str:
    counts = {"error": 0, "warning": 0, "info": 0}
    for r in results:
        for f in r.findings:
            counts[f.severity] += 1
    doc = {
        "summary": {
            "products": len(results),
            "with_findings": sum(1 for r in results if r.findings),
            **counts,
            "average_score": round(sum(r.score for r in results) / len(results)) if results else 0,
        },
        "products": [r.to_dict() for r in results],
    }
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def render_csv(results: list[Result]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["id", "title", "line", "score", "severity", "rule", "message", "excerpt", "suggestion"])
    for r in results:
        for f in r.findings:
            w.writerow([r.product.id, r.product.title, r.product.line or "", r.score,
                        f.severity, f.rule, f.message, f.excerpt, f.suggestion])
    return buf.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_rules:
        for name, sev, desc in RULES:
            print(f"{name:<17} {sev:<12} {desc}")
        return 0
    if not args.paths:
        parser.error("give at least one file, directory, or - for stdin")
    if not 0 <= args.similarity <= 1:
        parser.error("--similarity must be between 0 and 1")

    ignore = set(_split(args.ignore))
    known = {r[0] for r in RULES}
    unknown = sorted(ignore - known)
    if unknown:
        print(f"product-copy-lint: unknown rule(s) in --ignore: {', '.join(unknown)} (see --list-rules)", file=sys.stderr)
        return 2

    products = []
    try:
        for path in args.paths:
            products.extend(load_path(path, args.body_column))
    except InputError as e:
        print(f"product-copy-lint: {e}", file=sys.stderr)
        return 2
    except (OSError, UnicodeError) as e:
        print(f"product-copy-lint: could not read input: {e}", file=sys.stderr)
        return 2

    opts = Options(
        min_words=args.min_words,
        max_words=args.max_words,
        max_sentence_words=args.max_sentence_words,
        hype_threshold=args.hype_threshold,
        similarity_threshold=args.similarity,
        ignore=ignore,
        extra_generic=_split(args.extra_phrase),
        allow=_split(args.allow),
    )
    results = lint(products, opts)
    if args.sort == "score":
        results.sort(key=lambda r: (r.score, r.product.id))

    if args.format == "json":
        out = render_json(results)
    elif args.format == "csv":
        out = render_csv(results)
    elif args.format == "html":
        out = render_html(results)
    else:
        color = (not args.no_color and not args.output and sys.stdout.isatty()
                 and not os.environ.get("NO_COLOR"))
        out = render_text(results, _Style(color), args.summary_only)

    try:
        if args.output:
            with open(args.output, "w", encoding="utf-8", newline="") as fh:
                fh.write(out)
        else:
            sys.stdout.write(out)
    except OSError as e:
        print(f"product-copy-lint: could not write output: {e}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 0

    fail_on = "warning" if args.strict else args.fail_on
    if args.min_score is not None and any(r.score < args.min_score for r in results):
        return 1
    if fail_on != "never":
        limit = SEVERITY_ORDER[fail_on]
        if any(SEVERITY_ORDER[f.severity] <= limit for r in results for f in r.findings):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
