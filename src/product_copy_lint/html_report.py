"""Self-contained, interactive HTML report."""
from __future__ import annotations

import base64
import hashlib
from collections import Counter
from html import escape

from .lint import Result, SEVERITY_ORDER

_CSS = """
:root{color-scheme:light dark;--bg:#f6f7f9;--card:#fff;--fg:#1c2330;--muted:#586273;--line:#dce0e7;--accent:#2457c5}
@media(prefers-color-scheme:dark){:root{--bg:#14171d;--card:#1e232c;--fg:#e8ebf0;--muted:#aab3c1;--line:#39414f;--accent:#8fb3ff}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:1050px;margin:auto;padding:28px 18px 60px}
h1{margin:0 0 16px;font-size:1.8rem}h2{font-size:1.1rem;margin:12px 0}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin-bottom:20px}
.stat,.rules,.product,.filters{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 16px}
.stat b{display:block;font-size:1.6rem}.stat span,.meta{color:var(--muted)}
.rules{margin-bottom:16px}.rules ul{display:flex;flex-wrap:wrap;gap:6px 20px;padding-left:20px;margin:0}
.filters{display:flex;flex-wrap:wrap;gap:10px;align-items:end;margin-bottom:16px}
.filters[hidden],[hidden]{display:none!important}
label{display:flex;flex-direction:column;font-size:.88rem;gap:3px}
label.search{flex:1;min-width:180px}
input,select{font:inherit;padding:7px;border:1px solid var(--line);border-radius:5px;background:var(--bg);color:var(--fg)}
.product{margin-bottom:10px;padding:0}summary{cursor:pointer;padding:12px 16px}
.score{float:right;font-weight:600;margin-left:10px}
.body{padding:0 16px 16px;border-top:1px solid var(--line)}
.finding{margin:12px 0;padding-bottom:12px;border-bottom:1px solid var(--line)}
.finding:last-child{border-bottom:0;margin-bottom:0;padding-bottom:0}
.tag{display:inline-block;font-size:.78rem;font-weight:700;text-transform:uppercase;margin-right:6px}
.error{color:#c62828}.warning{color:#9a5b00}.info{color:#2457c5}
@media(prefers-color-scheme:dark){.error{color:#ff8a80}.warning{color:#ffcc70}.info{color:#8fb3ff}}
blockquote{margin:5px 0;padding:5px 10px;border-left:3px solid var(--line);color:var(--muted)}
.description{white-space:pre-wrap}.description summary{padding:4px 0}
code{font-size:.9em}
.body,.product summary{overflow-wrap:anywhere}
@media print{.filters{display:none}.product{break-inside:avoid}}
"""

_JS = """
(function(){
const q=document.getElementById('q'),sev=document.getElementById('severity'),rule=document.getElementById('rule');
const products=Array.from(document.querySelectorAll('.product')),shown=document.getElementById('shown');
const texts=products.map(p=>p.textContent.toLowerCase());
function apply(){
 const term=q.value.trim().toLowerCase();let n=0;
 products.forEach((p,i)=>{
  const s=p.dataset.severities.split(' '),r=p.dataset.rules.split(' ');
  let ok=!term||texts[i].includes(term);
  if(ok&&sev.value==='clean')ok=!p.dataset.severities;
  else if(ok&&sev.value)ok=p.querySelectorAll('.finding').length>0&&Array.from(p.querySelectorAll('.finding')).some(f=>f.dataset.severity===sev.value&&(!rule.value||f.dataset.rule===rule.value));
  else if(ok&&rule.value)ok=r.includes(rule.value);
  p.hidden=!ok;if(ok)n++;
 });
 shown.textContent='Showing '+n+' of '+products.length+' product(s)';
}
q.addEventListener('input',apply);sev.addEventListener('change',apply);rule.addEventListener('change',apply);
document.getElementById('filters').hidden=false;apply();
})();
"""


def _hash(value: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(value.encode("utf-8")).digest()).decode("ascii") + "'"


def render_html(results: list[Result]) -> str:
    """Render every product, including clean ones, without external assets."""
    counts: Counter = Counter(f.severity for r in results for f in r.findings)
    rules: Counter = Counter(f.rule for r in results for f in r.findings)
    avg = round(sum(r.score for r in results) / len(results)) if results else 0
    stats = [
        ("Products", len(results)),
        ("With findings", sum(1 for r in results if r.findings)),
        ("Errors", counts["error"]),
        ("Warnings", counts["warning"]),
        ("Info", counts["info"]),
        ("Average score", f"{avg}/100"),
    ]
    csp = (f"default-src 'none'; script-src {_hash(_JS)}; style-src {_hash(_CSS)}; "
           "base-uri 'none'; form-action 'none'")
    out = [
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n',
        f'<meta http-equiv="Content-Security-Policy" content="{escape(csp, quote=True)}">\n',
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n',
        f"<title>Product copy report</title>\n<style>{_CSS}</style>\n</head>\n<body>\n<main>\n",
        "<h1>Product copy report</h1>\n<section class=\"stats\">",
    ]
    for label, value in stats:
        out.append(f'<div class="stat"><b>{value}</b><span>{label}</span></div>')
    out.append("</section>\n")
    ordered_rules = sorted(rules, key=lambda name: (-rules[name], name))
    if ordered_rules:
        out.append('<section class="rules"><h2>Findings by rule</h2><ul>')
        out.extend(f"<li><code>{escape(name)}</code> {rules[name]}</li>" for name in ordered_rules)
        out.append("</ul></section>\n")
    out.append(
        '<section id="filters" class="filters" hidden>'
        '<label class="search">Search<input id="q" type="search" placeholder="Product, description or finding"></label>'
        '<label>Severity<select id="severity"><option value="">All products</option>'
        '<option value="error">Errors</option><option value="warning">Warnings</option>'
        '<option value="info">Info</option><option value="clean">No findings</option></select></label>'
        '<label>Rule<select id="rule"><option value="">All rules</option>'
    )
    out.extend(f'<option value="{escape(name, quote=True)}">{escape(name)}</option>' for name in sorted(rules))
    out.append('</select></label><span id="shown" class="meta" aria-live="polite"></span></section>\n')
    if not results:
        out.append("<p>No products were found.</p>\n")
    for r in results:
        p = r.product
        title = escape(p.title or p.id)
        meta = [escape(p.id)]
        if p.line:
            meta.append(f"line {escape(str(p.line))}")
        meta.append(f"{r.words} words")
        severities = sorted({f.severity for f in r.findings}, key=lambda s: SEVERITY_ORDER[s])
        badges = " ".join(
            f'<span class="tag {escape(s, quote=True)}">{sum(1 for f in r.findings if f.severity == s)} {escape(s)}</span>'
            for s in severities
        ) or '<span class="meta">no findings</span>'
        product_rules = " ".join(sorted({f.rule for f in r.findings}))
        opened = " open" if "error" in severities else ""
        out.append(
            f'<details class="product" data-severities="{escape(" ".join(severities), quote=True)}"'
            f' data-rules="{escape(product_rules, quote=True)}"{opened}>'
            f'<summary><span class="score">{r.score}/100</span><strong>{title}</strong> {badges}'
            f'<br><span class="meta">{" · ".join(meta)}</span></summary><div class="body">'
        )
        if not r.findings:
            out.append("<p>No findings.</p>")
        for f in r.findings:
            out.append(
                f'<div class="finding" data-severity="{escape(f.severity, quote=True)}" '
                f'data-rule="{escape(f.rule, quote=True)}">'
                f'<span class="tag {escape(f.severity, quote=True)}">{escape(f.severity)}</span>'
                f'<code>{escape(f.rule)}</code> {escape(f.message)}'
            )
            if f.excerpt:
                out.append(f"<blockquote>{escape(f.excerpt)}</blockquote>")
            if f.suggestion:
                out.append(f"<div>Fix: {escape(f.suggestion)}</div>")
            out.append("</div>")
        if p.text:
            out.append(f'<details class="description"><summary>Full description</summary>{escape(p.text)}</details>')
        out.append("</div></details>\n")
    out.append(f"</main>\n<script>{_JS}</script>\n</body>\n</html>\n")
    return "".join(out)
