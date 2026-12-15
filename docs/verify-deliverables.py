"""Verify exactly four PDF pages, current source claims and private credentials."""

import json
from pathlib import Path
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
reader = PdfReader(ROOT / "docs/PROJECT_DOCUMENTATION.pdf")
assert len(reader.pages) == 4
pages = [page.extract_text() for page in reader.pages]
assert all(f"Page {i} of 4" in page for i, page in enumerate(pages, 1))
assert "1,287,536" in pages[0] and "30 columns" in pages[0]
assert "BM25" in pages[1] and "768" in pages[1]
assert "Held-out" in pages[2] and "450" in pages[2]
examples = json.loads((ROOT / "reports/query-verification.json").read_text())
expected = next(r["strict"] for r in examples if "Tom Holland" in r["prompt"])
assert str(expected) in pages[3] and "Tom Holland" in pages[3]
secrets = []
for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
    key, _, value = line.partition("=")
    if key.startswith("TMDB_") and value.strip():
        secrets.append(value.strip().strip("\"'"))
files = [
    p
    for directory in ["docs", "presentation"]
    for p in (ROOT / directory).glob("*")
    if p.is_file() and p.suffix in (".html", ".md", ".pdf")
]
for path in files:
    text = (
        "\n".join(pages) if path.suffix == ".pdf" else path.read_text(encoding="utf8")
    )
    assert not any(value in text for value in secrets), path.name
result = dict(
    pdf_pages=4,
    content_checks="passed",
    credential_scan="passed",
    files_scanned=[str(p.relative_to(ROOT)) for p in files],
)
(ROOT / "docs/verification.json").write_text(
    json.dumps(result, indent=2), encoding="utf8"
)
print(json.dumps(result, indent=2))
