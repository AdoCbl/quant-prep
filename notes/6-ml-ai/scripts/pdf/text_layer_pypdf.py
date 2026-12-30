# 1. Plain text layer with pypdf, and a check for pages that have no text (scans).
from pypdf import PdfReader

reader = PdfReader("sample.pdf")
for i, page in enumerate(reader.pages, start=1):
    text = page.extract_text() or ""
    kind = "text layer" if len(text.strip()) > 50 else "no text: needs OCR"
    print(f"page {i}: {len(text):4d} chars, {kind}")
print(reader.pages[0].extract_text()[:160])
