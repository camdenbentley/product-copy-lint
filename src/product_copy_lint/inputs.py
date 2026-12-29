"""Load product copy from CSV exports, text/HTML/Markdown files, or stdin."""
from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

from .lint import ProductCopy, html_to_text

csv.field_size_limit(min(sys.maxsize, 2**31 - 1))

# Column names (lower-cased) for the description, in priority order.
BODY_COLUMNS = [
    "body (html)", "body html", "body_html", "description", "body",
    "product description", "description html", "post_content",
]
ID_COLUMNS = ["handle", "sku", "variant sku", "id", "slug", "url handle"]
TITLE_COLUMNS = ["title", "name", "product title", "post_title"]

TEXT_SUFFIXES = {".txt", ".md", ".markdown", ".html", ".htm"}


class InputError(Exception):
    pass


def _find(header: list[str], candidates: list[str]) -> str | None:
    lower = {h.strip().lower(): h for h in header if h is not None}
    for c in candidates:
        if c in lower:
            return lower[c]
    return None


def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def load_csv(text: str, source: str = "<csv>", body_column: str | None = None) -> list[ProductCopy]:
    sample = text[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    header = reader.fieldnames or []
    if not header:
        raise InputError(f"{source}: CSV has no header row")
    if body_column:
        match = _find(header, [body_column.strip().lower()])
        if not match:
            raise InputError(f"{source}: column '{body_column}' not found. Columns: {', '.join(header)}")
        body_col = match
    else:
        body_col = _find(header, BODY_COLUMNS)
        if not body_col:
            raise InputError(
                f"{source}: could not find a description column "
                f"(looked for {', '.join(BODY_COLUMNS)}). Use --body-column NAME."
            )
    id_col = _find(header, ID_COLUMNS)
    title_col = _find(header, TITLE_COLUMNS)

    products: list[ProductCopy] = []
    seen: set[str] = set()
    last_id = ""
    for n, row in enumerate(reader, start=2):
        body = (row.get(body_col) or "").strip()
        rid = (row.get(id_col) or "").strip() if id_col else ""
        title = (row.get(title_col) or "").strip() if title_col else ""
        if rid:
            last_id = rid
        # Shopify exports put extra variant/image rows under the same handle with an empty body.
        if not body:
            continue
        key = rid or last_id or title or f"row {n}"
        if key in seen:
            continue
        seen.add(key)
        products.append(ProductCopy(id=key, title=title, text=html_to_text(body), line=n, raw=body))
    return products


def load_text_file(path: Path) -> ProductCopy:
    raw = _decode(path.read_bytes())
    text = html_to_text(raw) if path.suffix.lower() in (".html", ".htm") else raw
    return ProductCopy(id=path.name, title="", text=text, raw=raw)


def load_path(path_str: str, body_column: str | None = None) -> list[ProductCopy]:
    if path_str == "-":
        data = sys.stdin.buffer.read()
        text = _decode(data)
        if text.lstrip().lower().startswith(("handle,", "title,", "sku,")) or body_column:
            return load_csv(text, "<stdin>", body_column)
        return [ProductCopy(id="<stdin>", title="", text=html_to_text(text), raw=text)]
    path = Path(path_str)
    if not path.exists():
        raise InputError(f"{path_str}: no such file or directory")
    if path.is_dir():
        files = sorted(p for p in path.rglob("*") if p.suffix.lower() in TEXT_SUFFIXES | {".csv"})
        if not files:
            raise InputError(f"{path_str}: no .csv, .txt, .md or .html files found")
        out: list[ProductCopy] = []
        for f in files:
            for p in load_path(str(f), body_column):
                if f.suffix.lower() != ".csv":
                    p.id = str(f.relative_to(path))
                out.append(p)
        return out
    if path.suffix.lower() == ".csv":
        return load_csv(_decode(path.read_bytes()), str(path), body_column)
    return [load_text_file(path)]
