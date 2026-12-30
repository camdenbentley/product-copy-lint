# product-copy-lint

A command-line linter for product descriptions. Point it at a Shopify (or WooCommerce) product CSV export, a folder of text/HTML files, or a single description, and it flags copy that reads like generic AI output before it reaches your storefront:

- **Stock phrases** that could describe almost any product ("elevate your", "must-have", "look no further", "the perfect blend of"…)
- **Leftover chatbot text and placeholders** ("Sure! Here's a product description…", `[insert material]`, `{{product}}`, lorem ipsum) — reported as errors
- **Stacked hype adjectives** ("amazing, incredible, stunning, premium")
- **Claims that may need proof** ("clinically proven", "cures", "FDA approved", "eco-friendly", "#1"…)
- **Missing specifics**: descriptions with no numbers, measurements or materials
- **Near-duplicate descriptions** shared across products in the same catalog
- Descriptions that are empty, just the product title, very short or very long, plus style nits (ALL CAPS, "!!!", emoji overload, repeated sentences, very long sentences)

Each product gets a score from 0 to 100 and a fix hint for every finding. Everything runs locally with the Python standard library: no API keys, no network, no model.

## Why this exists

Store owners keep saying AI-written product copy comes out sounding the same everywhere:

- On r/SideProject, a builder described the problem as ["so many stores just use raw ChatGPT output for their products. Everything starts to sound exactly the same (\"Elevate your style\"…)"](https://www.reddit.com/r/SideProject/comments/1se2f6o/got_tired_of_generic_shopify_ai_descriptions_so_i/).
- On r/ecommerce, people asked for [product description tools that don't reuse generic content](https://www.reddit.com/r/ecommerce/comments/1olqmvt/product_description_tools_that_dont_reuse_generic/), and replies noted that LLM output "will likely always sound generic" without specifics.
- On X, shoppers complain about [AI slop on product listings](https://x.com/Cantomancer/status/2131315991158067632) and [sloppy AI ad copy that undermines trust](https://x.com/mattg73/status/2127066145240805564).
- A [dropshipping audit of 18 stores](https://www.reddit.com/r/dropshipping/comments/1s3amea/we_audited_18_ecommerce_stores_last_week_62_of/) reported that 62% of product descriptions were shorter than a tweet.

General "AI slop" detectors exist, such as [sloptrim](https://github.com/seyedehsanhadi/sloptrim) and [FeedHive's ai-slop-detector](https://github.com/FeedHive/ai-slop-detector). They are built for prose and articles. `product-copy-lint` is written for catalogs instead: it reads product CSV exports directly, groups Shopify's extra variant rows under one product, compares descriptions across products to find copy-paste listings, checks for concrete product details, and flags claims that can cause trouble with ad platforms. It does not try to decide whether a human or an AI wrote the text. It points out the specific lines that make copy sound generic, so a person can fix them.

It pairs well with [shopify-csv-audit](https://github.com/camdenbentley/shopify-csv-audit), which checks the same exports for import problems such as bad prices, duplicate SKUs and broken image URLs.

## Installation

Requires Python 3.9 or newer.

```bash
git clone https://github.com/camdenbentley/product-copy-lint.git
cd product-copy-lint
pip install .
```

Or run it without installing:

```bash
PYTHONPATH=src python3 -m product_copy_lint examples/products.csv
```

## Usage

```bash
product-copy-lint products_export.csv        # Shopify / WooCommerce product export
product-copy-lint description.txt            # one description (.txt, .md, .html)
product-copy-lint copy/                      # every text/CSV file in a folder
pbpaste | product-copy-lint -                # stdin
```

### Example

`examples/products.csv` is a small Shopify export with five products. One has specific copy, and the others have typical problems:

```text
$ product-copy-lint examples/products.csv
linen-cap — Linen Cap (line 2)  score 49/100
  warning generic-phrase    Generic phrase: 'Elevate your'.
          > Elevate your summer style with this must-have linen…
          fix: say what actually improves for the buyer
  warning generic-phrase    Generic phrase: 'must-have'.
          > Elevate your summer style with this must-have linen cap! Whether you're headed to the…
          fix: say who needs it and why
  warning generic-phrase    Generic phrase: 'Whether you're'.
          > …er style with this must-have linen cap! Whether you're headed to the beach or brunch, this stu…
          fix: name the actual use case
  warning generic-phrase    Generic phrase: 'the perfect blend of'.
          > …tunning, gorgeous, premium accessory is the perfect blend of comfort and timeless elegance. Say good…
          fix: name the qualities and give evidence
  warning generic-phrase    Generic phrase: 'timeless elegance'.
          > …ory is the perfect blend of comfort and timeless elegance. Say goodbye to bad hair days and exper…
          fix: describe the style concretely
  warning generic-phrase    Generic phrase: 'Say goodbye to'.
          > …blend of comfort and timeless elegance. Say goodbye to bad hair days and experience the differ…
          fix: state the problem it solves concretely
  warning generic-phrase    Generic phrase: 'experience the difference'.
          > …gance. Say goodbye to bad hair days and experience the difference.
          fix: describe the difference
  warning hype-stack        4 hype adjectives (gorgeous, perfect, premium, stunning).
          > …'re headed to the beach or brunch, this stunning, gorgeous, premium accessory is the per…
          fix: swap adjectives for facts: materials, sizes, what it does
  warning duplicate-copy    Description is 79% similar to 'linen-bucket'.
          fix: write copy that describes what is different about this product
  info    too-short         Short description: 41 words (minimum 50).
          fix: cover what it is, who it is for, materials/specs, and how to use or care for it

linen-bucket — Linen Bucket Hat (line 4)  score 49/100
  warning generic-phrase    Generic phrase: 'Elevate your'.
          > Elevate your summer style with this must-have linen…
          fix: say what actually improves for the buyer
  warning generic-phrase    Generic phrase: 'must-have'.
          > Elevate your summer style with this must-have linen bucket hat! Whether you're headed…
          fix: say who needs it and why
  warning generic-phrase    Generic phrase: 'Whether you're'.
          > …e with this must-have linen bucket hat! Whether you're headed to the beach or brunch, this stu…
          fix: name the actual use case
  warning generic-phrase    Generic phrase: 'the perfect blend of'.
          > …tunning, gorgeous, premium accessory is the perfect blend of comfort and timeless elegance. Say good…
          fix: name the qualities and give evidence
  warning generic-phrase    Generic phrase: 'timeless elegance'.
          > …ory is the perfect blend of comfort and timeless elegance. Say goodbye to bad hair days and exper…
          fix: describe the style concretely
  warning generic-phrase    Generic phrase: 'Say goodbye to'.
          > …blend of comfort and timeless elegance. Say goodbye to bad hair days and experience the differ…
          fix: state the problem it solves concretely
  warning generic-phrase    Generic phrase: 'experience the difference'.
          > …gance. Say goodbye to bad hair days and experience the difference.
          fix: describe the difference
  warning hype-stack        4 hype adjectives (gorgeous, perfect, premium, stunning).
          > …'re headed to the beach or brunch, this stunning, gorgeous, premium accessory is the per…
          fix: swap adjectives for facts: materials, sizes, what it does
  warning duplicate-copy    Description is 79% similar to 'linen-cap'.
          fix: write copy that describes what is different about this product
  info    too-short         Short description: 42 words (minimum 50).
          fix: cover what it is, who it is for, materials/specs, and how to use or care for it

silk-scarf — Silk Scarf (line 5)  score 34/100
  error   chatbot-residue   Leftover AI/template text: 'Sure! Here'.
          > Sure! Here's a product description for your silk scarf: Crafted from [inse…
          fix: remove it before publishing
  error   chatbot-residue   Leftover AI/template text: '[insert'.
          > …ption for your silk scarf: Crafted from [insert material], this scarf is clinically pro…
          fix: remove it before publishing
  warning risky-claim       Claim that may need substantiation: 'clinically proven'.
          > …d from [insert material], this scarf is clinically proven to boost confidence.
          fix: only keep with a cited study
  warning too-short         Short description: 21 words (minimum 50).
          fix: cover what it is, who it is for, materials/specs, and how to use or care for it

straw-tote — Straw Tote (line 7)  score 84/100
  warning too-short         Short description: 2 words (minimum 50).
          fix: cover what it is, who it is for, materials/specs, and how to use or care for it
  warning title-only        Description is just the product title.
          fix: write a real description

5 product(s) checked, 4 with findings: 2 error(s), 22 warning(s), 2 info. Average score 63/100.
$ echo $?
1
```

The wool beanie, which names its material, measurements and care, passes with no findings, so it is not listed. The exit code is 1 because `silk-scarf` has errors.

A single plain-text description (`examples/bottle.txt`):

```text
$ product-copy-lint examples/bottle.txt
bottle.txt  score 49/100
  warning generic-phrase    Generic phrase: 'seamless'.
          > Introducing the ultimate seamless hydration companion. This amazing, incr…
          fix: describe what is easy about it
  warning generic-phrase    Generic phrase: 'boasts'.
          > …panion. This amazing, incredible bottle boasts a sleek design and effortlessly keeps y…
          fix: use 'has'
  warning generic-phrase    Generic phrase: 'effortlessly'.
          > …edible bottle boasts a sleek design and effortlessly keeps your drinks at the perfect temper…
          fix: describe what is easy about it
  warning generic-phrase    Generic phrase: 'It's not just'.
          > …your drinks at the perfect temperature. It's not just a bottle, it's a lifestyle. Look no fur…
          fix: state what it is
  warning generic-phrase    Generic phrase: 'Look no further'.
          > …'s not just a bottle, it's a lifestyle. Look no further!
          fix: delete; start with the product
  warning hype-stack        4 hype adjectives (amazing, incredible, perfect, ultimate).
          > Introducing the ultimate seamless hydration companion. This amaz…
          fix: swap adjectives for facts: materials, sizes, what it does
  warning no-specifics      No concrete details found (no numbers, measurements or materials).
          fix: add specifics a shopper can check: size, weight, material, what's in the box
  info    too-short         Short description: 34 words (minimum 50).
          fix: cover what it is, who it is for, materials/specs, and how to use or care for it

1 product(s) checked, 1 with findings: 0 error(s), 7 warning(s), 1 info. Average score 49/100.
```

### Machine-readable output

```bash
product-copy-lint products_export.csv --format json -o report.json
product-copy-lint products_export.csv --format csv  -o report.csv   # one row per finding, opens in a spreadsheet
product-copy-lint products_export.csv --format html --sort score -o report.html
```

The HTML report is a single offline file you can share with a copywriter. It includes every product and its full description, counts findings by rule, and lets readers search and filter by severity and rule. Product content is escaped, and the page loads no external resources. Like JSON and CSV, it includes all products even with `--summary-only`.

JSON output looks like this:

```json
{
  "summary": {"products": 5, "with_findings": 4, "error": 2, "warning": 22, "info": 2, "average_score": 63},
  "products": [
    {
      "id": "linen-cap",
      "title": "Linen Cap",
      "line": 2,
      "words": 41,
      "score": 49,
      "findings": [
        {
          "rule": "generic-phrase",
          "severity": "warning",
          "message": "Generic phrase: 'Elevate your'.",
          "excerpt": "Elevate your summer style with this must-have linen…",
          "suggestion": "say what actually improves for the buyer"
        }
      ]
    }
  ]
}
```

### Use in CI or a pre-publish check

By default the command exits 1 only when there are **errors** (empty descriptions or leftover chatbot/template text). Use `--strict` to also fail on warnings, or `--min-score` to fail when any product scores below a threshold:

```bash
product-copy-lint products_export.csv --strict --summary-only
product-copy-lint products_export.csv --min-score 70 --fail-on never
```

## Options

| Option | Description |
|---|---|
| `--body-column NAME` | CSV column that holds the description. By default it looks for `Body (HTML)`, `Description`, `Body`, `Product Description` and `post_content`. |
| `--format {text,json,csv,html}` | Output format (default `text`). |
| `-o, --output FILE` | Write the report to a file. |
| `--min-words N` | Flag descriptions shorter than N words (default 50). |
| `--max-words N` | Flag descriptions longer than N words (default 400). |
| `--max-sentence-words N` | Flag sentences longer than N words (default 35). |
| `--hype-threshold N` | Number of hype adjectives that triggers `hype-stack` (default 3). |
| `--similarity 0-1` | Similarity at which two descriptions count as duplicates (default 0.6). |
| `--ignore RULE` | Turn off a rule. Can be repeated or comma-separated. |
| `--extra-phrase PHRASE` | Add your own phrase to flag as generic, e.g. a competitor cliché. Repeatable. |
| `--allow PHRASE` | Never flag this word or phrase, e.g. `--allow premium` if it is part of a product line name. Repeatable. |
| `--min-score N` | Exit 1 if any product scores below N. |
| `--fail-on {error,warning,info,never}` | Lowest severity that causes exit code 1 (default `error`). |
| `--strict` | Same as `--fail-on warning`. |
| `--sort {input,score}` | Report order. `score` puts the worst products first. |
| `--summary-only` | Print only the summary line. |
| `--no-color` | Disable colored output (also respects `NO_COLOR`). |
| `--list-rules` | List all rules and exit. |
| `--version` | Print the version. |

### Rules

| Rule | Severity | What it catches |
|---|---|---|
| `empty` | error | Description is empty |
| `chatbot-residue` | error | Leftover AI chat text or unfilled template placeholders |
| `generic-phrase` | warning | Stock ecommerce/AI phrases that fit any product |
| `risky-claim` | warning | Health, safety, environmental or superlative claims that may need proof |
| `hype-stack` | warning | Several hype adjectives piled together |
| `no-specifics` | warning | No numbers, measurements or materials |
| `duplicate-copy` | warning | Description nearly identical to another product's |
| `title-only` | warning | Description is just the product title |
| `too-short` | warning/info | Fewer words than `--min-words` (warning if under half) |
| `too-long` | info | More words than `--max-words` |
| `long-sentence` | info | A sentence longer than `--max-sentence-words` |
| `all-caps` | info | Several words in ALL CAPS |
| `exclamation` | info | Three or more exclamation marks |
| `emoji` | info | Four or more emoji |
| `repeated-sentence` | info | The same sentence appears more than once |

### Exit codes

| Code | Meaning |
|---|---|
| 0 | Nothing at or above the `--fail-on` level |
| 1 | Findings at or above the `--fail-on` level, or a score below `--min-score` |
| 2 | Usage or input error (missing file, unknown rule, no description column) |

## How it works

- **Input.** CSV files are read with the header row. The tool finds the description, handle/SKU and title columns by name, and comma, semicolon and tab delimiters are detected automatically. HTML in the description is converted to text. In Shopify exports, the extra rows for more variants or images repeat the handle with an empty body, and those rows are skipped.
- **Phrase checks.** Phrases are matched case-insensitively on word boundaries, so "cure" does not match "secure". Overlapping matches are reported once.
- **Specifics.** A description counts as specific if it has a number, a measurement with a unit (cm, oz, ml, gsm, %, hours…), dimensions like `20 x 30`, or a common material (linen, merino, stainless steel…).
- **Duplicates.** Each description is turned into overlapping 4-word sequences, and pairs are compared with Jaccard similarity. Products at or above `--similarity` are flagged against each other. An inverted index of the rarest sequences skips pairs that cannot match, giving exactly the same results as comparing every pair.
- **Score.** Starts at 100. Each error costs 25, each warning 8 and each info 3. A single rule costs at most 4 hits per product.

## Limitations

- Phrase lists are English only.
- Heuristics can misfire. A brand that really is called "Premium" or copy that quotes a claim can be flagged. Use `--allow` or `--ignore` for those cases.
- The risky-claim rule is a reminder to check substantiation. It is not legal advice.
- Duplicate detection is slower when most descriptions are very similar or `--similarity` is close to 0. At `--similarity 0`, every pair of products is compared.

## Development

```bash
git clone https://github.com/camdenbentley/product-copy-lint.git
cd product-copy-lint
python3 -m unittest discover -s tests -v
```

## Contributing

Issues and pull requests are welcome. Useful contributions include more languages, phrase lists for specific niches, and support for other export formats. Please add or update tests for any rule change.

## License

[MIT](LICENSE) © 2026 Camden Bentley
