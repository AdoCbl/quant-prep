# Scripts for the PDF extraction page

Examples for [pdf-extraction.md](../../pdf-extraction.md). Run them from this folder:

```bash
uv run --with pymupdf --with reportlab python make_sample.py          # builds sample.pdf
uv run --with pypdf python text_layer_pypdf.py
uv run --with pdfplumber python layout_pdfplumber.py
uv run --with pymupdf python blocks_pymupdf.py
pdftotext -layout -f 1 -l 1 sample.pdf -                               # needs Poppler
uv run --with anthropic --with pydantic python check_vision_request.py # no real API call
```

`vision_extract.py` calls the real API (and is billed) if run directly with credentials.
`check_vision_request.py` sends the same request to a fake transport instead.
