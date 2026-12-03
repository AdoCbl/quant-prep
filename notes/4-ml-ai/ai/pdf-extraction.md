# PDF Extraction

[Back to the AI pages](README.md) · [RAG](rag.md) · [ML and AI index](../README.md)

Getting clean text, tables and numbers out of PDFs is the unglamorous first step of almost every
document system: RAG, data pipelines that read reports, contract review, invoice processing. It's
also where most of the quality is won or lost. If the table comes out scrambled, no model
downstream can fix it.

This page explains why PDFs are hard, the main designs for extracting from them (from reading the
text layer to sending page images to a vision model), how to build a pipeline, how to check the
output, how to debug it, and the interview questions that come up. Abbreviations are spelled out
the first time they appear, and the [glossary](#10-glossary) lists them all.

**Contents**

1. [Why PDFs are hard](#1-why-pdfs-are-hard)
2. [The designs](#2-the-designs)
3. [Implementations, with real output](#3-implementations-with-real-output)
4. [Building a pipeline](#4-building-a-pipeline)
5. [Checking the output](#5-checking-the-output)
6. [Troubleshooting](#6-troubleshooting)
7. [Interview questions](#7-interview-questions)
8. [References](#8-references)
9. [How the examples were run](#9-how-the-examples-were-run)
10. [Glossary](#10-glossary)

---

## 1. Why PDFs are hard

A PDF isn't a document in the way a Word file or a web page is. It's a set of drawing instructions:
"put these glyphs at these coordinates, draw a line from here to there". There are no paragraphs,
no columns, no tables and often no reading order. Everything structural has to be reconstructed
from positions. In practice that means:

- **Reading order** isn't stored. Two columns, sidebars, footnotes and page headers can come out
  interleaved, or the footer can come out first.
- **Tables** are just text and lines placed near each other. Some have ruling lines, many don't,
  and cells can span rows or columns.
- **Scanned pages** have no text at all, only an image, so they need OCR (optical character
  recognition).
- **Text can be wrong even when it's there.** A font without a proper character map gives you
  gibberish or empty boxes. Ligatures ("ﬁ") and hyphenation split words. Some files have an
  invisible OCR text layer of poor quality sitting on top of the scan.
- **Everything else:** headers and footers on every page, rotated pages, multi-page tables,
  footnote markers glued to numbers ("2.1x³"), forms with fields, password protection, and the
  occasional malformed or deliberately malicious file.

So the first job is always to **classify** each page: born-digital with a good text layer, scanned,
or mixed. That decides which design to use.

---

## 2. The designs

| Design | How it works | Good at | Weak at | Cost |
|---|---|---|---|---|
| Text layer | Read the embedded text in content order | Fast, cheap, exact characters | Reading order, tables, scans | Lowest |
| Layout-aware | Use each character's or word's position to rebuild lines, columns and blocks | Columns, regions, positions for citations | Complex or borderless tables | Low |
| Rule-based tables | Find tables from ruling lines (lattice) or whitespace alignment (stream) | Clean, regular tables | Borderless, merged or multi-page tables | Low |
| OCR | Render the page to an image and recognise characters | Scans, image-only pages | Accuracy on poor scans; layout | Medium |
| Layout models (document AI) | A model detects regions (title, paragraph, table, figure), reading order and table structure, then runs text or OCR per region | Mixed documents at scale; good Markdown or JSON output | Setup and compute (GPU helps); unusual layouts | Medium |
| Vision-language model | Send the page image or PDF to a multimodal LLM and ask for Markdown or JSON | Messy layouts, charts, handwriting, extracting specific fields to a schema | Cost, speed, and the occasional invented or misread number | Highest |
| Templates and forms | Fixed regions or anchors for a known layout, or read form fields directly | The same form or statement, over and over | Breaks when the layout changes | Lowest, once built |
| Hybrid with routing | Classify each page and send it down the cheapest path that works, escalating when checks fail | Production systems with mixed inputs | More moving parts | Varies |

### Text layer

Read the text the PDF already contains. Libraries such as pypdf, pdfminer.six, PyMuPDF and the
command-line `pdftotext` do this. It's the right starting point for born-digital documents. It's
fast and the characters are exact (no recognition errors), but you get the order the file happens to
store things in, and tables come out as runs of text.

### Layout-aware extraction

Use positions. Every character has coordinates, so you can group characters into words, words into
lines and lines into blocks, detect columns by gaps, and read the left column before the right.
pdfplumber exposes this directly, and `pdftotext -layout` keeps the visual arrangement. You also get
bounding boxes, which you'll want later for citing the exact place an answer came from.

### Rule-based table extraction

Two classic approaches. **Lattice** finds the ruling lines and treats the cells between them as the
grid. It's reliable when the table has borders. **Stream** has no lines to use, so it infers columns
from how the words line up. Camelot, Tabula and pdfplumber's table finder all implement versions of
these. They do well on clean, regular tables and badly on merged cells, borderless layouts and tables
that run across pages.

### OCR

For pages with no usable text: render the page to an image (300 DPI, dots per inch, is a good
default), clean it up (straighten it, raise the contrast), and run OCR. Tesseract is the standard
open-source engine. OCRmyPDF wraps it to add an invisible text layer to the PDF, so the normal
text-layer tools then work. OCR gives you a confidence per word, which is worth keeping: low
confidence is the natural trigger for a human check.

### Layout models (document AI)

Models trained on millions of pages detect regions such as titles, paragraphs, tables, figures,
captions and page furniture. They work out the reading order and reconstruct table structure, then
read each region from the text layer or with OCR. Open-source pipelines like Docling, Marker,
Unstructured and MinerU package this up and output Markdown or JSON. LayoutLM-style models and the
Table Transformer (trained on PubTables-1M) are the research behind them, and Nougat targets
scientific papers with equations. Cloud services offer the same idea as an API, with extra features
for forms and invoices. This is the usual choice for a large, mixed collection.

### Vision-language models

Send the page, as an image or as the PDF itself, to a multimodal LLM and ask for what you want:
Markdown for the whole page, or specific fields as JSON matching a schema. They cope with messy
layouts, charts and handwriting better than anything else, and "give me these fields" saves you
writing parsers. The catch is cost and speed per page, and the fact that a model can occasionally
misread or invent a number while sounding perfectly sure. So check numbers against the text layer
or against totals. Models built just for this (for example olmOCR) cut the cost of converting whole
pages to text at scale.

### Templates and forms

If you process the same bank statement or broker confirmation thousands of times, a template is
hard to beat. Find an anchor such as "Settlement date", read the region next to it, and validate
the result. Interactive PDF forms (AcroForm) store their field values directly, so read those rather
than the drawn text. The weakness is obvious: the template breaks silently when the issuer changes
the layout, so monitor how often its validations fail.

### Hybrid with routing

What production systems actually do. Classify each page, try the cheap path first, check the result,
and escalate only when the checks fail:

```text
PDF ─► split pages ─► classify each page
                          │
        good text layer ──┼── scanned ──────────► OCR ─────────────┐
              │           │                                         │
              ▼           └── complex layout ───► layout model ─────┤
        text + layout                                               │
        + table finder                                              │
              │                                                     │
              └────────────► validate (totals, types, coverage) ◄───┘
                                   │ pass              │ fail
                                   ▼                   ▼
                          store with page + box    vision model, then
                                                   human review if still failing
```

---

## 3. Implementations, with real output

The examples run on a small test PDF. Page 1 is born-digital, with a centred title, two columns of
text, a ruled table and a footer. Page 2 is a picture of page 1, like a scan. The scripts are in
[scripts/pdf/](scripts/pdf/).

**Text layer and scan detection with pypdf.** Count the characters on each page to find pages that
need OCR:

```python
from pypdf import PdfReader

reader = PdfReader("sample.pdf")
for i, page in enumerate(reader.pages, start=1):
    text = page.extract_text() or ""
    kind = "text layer" if len(text.strip()) > 50 else "no text: needs OCR"
    print(f"page {i}: {len(text):4d} chars, {kind}")
print(reader.pages[0].extract_text()[:160])
```

```text
page 1:  669 chars, text layer
page 2:    0 chars, no text: needs OCR
Example Corp annual report 2025 - page 1
Financial review
Liquidity remained strong during the year. The group
refinanced its revolving credit facility and exte
```

Notice that the footer came out *first*. That's the stored order, not the reading order, and it's
exactly why plain text-layer extraction isn't enough on its own.

**Layout-aware extraction and tables with pdfplumber:**

```python
import pdfplumber

with pdfplumber.open("sample.pdf") as pdf:
    page = pdf.pages[0]
    w = page.extract_words()[0]
    print(w["text"], round(w["x0"]), round(w["top"]))   # word, x, y from the top
    for row in page.extract_tables()[0]:
        print(row)
    mid = page.width / 2
    naive = page.crop((mid, 0, page.width, page.height)).extract_text()
    print("naive right column:", naive.splitlines()[0][:40])
    body = (0, 120, page.width, 420)                    # below the title, above the table
    right = page.crop((mid, body[1], page.width, body[3])).extract_text()
    print("right column:", right.splitlines()[0][:40])
```

```text
Financial 228 70
['Segment', 'Revenue', 'EBITDA']
['Rates', '1,200', '300']
['Credit', '800', '150']
['Total', '2,000', '450']
naive right column: al review
right column: Net leverage fell to 2.1x from 2.6x, hel
```

The ruled table comes out perfectly, because it has lines (lattice). But splitting the page down the
middle sliced the centred title, so "Financial review" became "al review". Column detection has to
respect regions that span the whole width, which is what layout models do properly.

**Blocks, reading order and tables with PyMuPDF:**

```python
import pymupdf

doc = pymupdf.open("sample.pdf")
page = doc[0]
for x0, y0, x1, y1, text, *_ in page.get_text("blocks", sort=True)[:4]:
    print(f"({x0:.0f},{y0:.0f}) {text.strip()[:50]!r}")
tables = page.find_tables()
print(tables[0].to_markdown())
print("page 2 images:", len(doc[1].get_images()), "text chars:", len(doc[1].get_text()))
```

```text
(228,65) 'Financial review'
(314,135) 'Net leverage fell to 2.1x from 2.6x, helped by hig'
(46,135) 'Liquidity remained strong during the year. The gro'
(228,430) 'Segment\nRevenue\nEBITDA'
|Segment|Revenue|EBITDA|
|---|---|---|
|Rates|1,200|300|
|Credit|800|150|
|Total|2,000|450|

page 2 images: 1 text chars: 0
```

PyMuPDF is very fast and gives blocks with bounding boxes. But `sort=True` sorts by position, top
to bottom, and the right column's first line sits a fraction higher than the left's, so it came
*first*. Sorting by coordinates isn't the same as reading order. The table, though, came out as
clean Markdown, and page 2 shows up as one image and no text: a scan. Note that PyMuPDF is licensed
under the AGPL (GNU Affero General Public License), which matters if you ship it in a product. Check
licences before you choose.

**Keeping the layout with `pdftotext -layout`** (from Poppler):

```text
                                           Financial review

 Liquidity remained strong during the year. The group            Net leverage fell to 2.1x from 2.6x, helped by higher
 refinanced its revolving credit facility and extended           operating cash flow and lower capital expenditure in
```

It keeps the columns side by side, which is handy for humans and for regex-based templates, but each
line still mixes both columns.

**A vision-language model with a schema.** Send the PDF and get validated JSON back, then check the
numbers against the printed total. This uses Anthropic's Python SDK:

```python
import base64
from pathlib import Path

import anthropic
from pydantic import BaseModel


class SegmentRow(BaseModel):
    segment: str
    revenue: float
    ebitda: float


class SegmentTable(BaseModel):
    page: int
    rows: list[SegmentRow]


client = anthropic.Anthropic()
pdf_b64 = base64.standard_b64encode(Path("sample.pdf").read_bytes()).decode()
response = client.beta.messages.parse(
    model="claude-opus-5-5",
    max_tokens=16000,
    betas=["server-side-fallback-2026-07-01"],
    fallbacks="default",
    output_format=SegmentTable,
    messages=[{"role": "user", "content": [
        {"type": "document",
         "source": {"type": "base64", "media_type": "application/pdf", "data": pdf_b64}},
        {"type": "text", "text": "Extract the segment table on page 1. Numbers as plain numbers, "
                                 "no thousands separators. Do not include the Total row."},
    ]}],
)
if response.stop_reason == "refusal":
    raise RuntimeError("The model declined this request.")
table = response.parsed_output
assert abs(sum(r.revenue for r in table.rows) - 2000) < 1e-6, "rows don't add up to the printed total"
```

The schema guarantees the *shape* of the answer, not that the numbers are right. That's why the last
line checks them against the printed total. `fallbacks="default"` retries on another model if this
one declines. This snippet wasn't run against the real API; [section 9](#9-how-the-examples-were-run)
explains how it was checked.

**OCR** wasn't run here because Tesseract isn't installed on this machine. The usual route is
`ocrmypdf input.pdf output.pdf`, which adds a text layer to scanned pages, after which all the tools
above work on them.

---

## 4. Building a pipeline

**Store the source of everything.** Each piece of output should carry the document, page number,
bounding box, element type (title, paragraph, table, figure, header) and which extractor produced it,
with its version. That lets you cite answers precisely, re-run only what changed, and find the cause
when a number is wrong.

**Choose an output format that keeps structure.** Markdown with headings and tables is a good format
for RAG and LLMs. JSON with typed elements suits pipelines. Plain text throws away the structure you
worked hard to recover.

**Strip page furniture.** Text that repeats in the same position on most pages (headers, footers,
page numbers, confidentiality notices) should be detected and removed, or at least tagged. Otherwise
it pollutes every chunk.

**Handle tables that span pages.** Detect a table that continues onto the next page (same columns,
no new header, or a repeated header) and join the parts before you store them.

**Feed RAG well.** Chunk on the elements you found (sections, whole tables), never in the middle of a
table, and put the document title and section path at the top of each chunk. See
[chunking on the RAG page](rag.md#chunking).

**Operations.**
- Process pages in parallel, with a timeout per page.
- Run the parser in a sandbox with memory limits, because PDFs can be malformed or malicious.
- Cache results by the file's hash, so re-uploads cost nothing.
- Version the extractor, and re-run old documents when it improves.
- Track cost per page by route, since the vision path can cost many times more than the text path.

---

## 5. Checking the output

Extraction fails quietly, so build in checks that fail loudly:

- **Totals.** Rows should add up to the printed total, and subtotals to their total. This is the
  single most useful check for financial documents.
- **Types and ranges.** Dates parse, percentages fall between 0 and 100, amounts have the expected
  sign and scale (watch for "in thousands" in the table heading).
- **Coverage.** Compare the characters extracted with the characters on the page. A big gap means a
  region was missed.
- **Cross-checks.** Compare numbers from two routes, such as the text layer against the vision
  model, or the table against the same figure in the text. If they disagree, flag the page.
- **Confidence.** Low OCR confidence or failed checks send the page to a human review queue, and the
  corrections become test cases.
- **A test set.** A few dozen tricky real pages (scans, borderless tables, two columns, footnotes)
  with known correct output, run on every change of library, model or settings.

---

## 6. Troubleshooting

| Symptom | Likely cause | How to check | Fix |
|---|---|---|---|
| Empty text | Scanned or image-only page | Character count is zero; page has one big image | OCR, or OCRmyPDF to add a text layer |
| Gibberish or empty boxes | Font without a proper character map | Text looks like random symbols though the page looks fine | Treat the page as a scan: render and OCR, or use a vision model |
| Columns interleaved | Stored order or coordinate sort used as reading order | Read the output next to the page | Layout-aware extraction or a layout model; detect full-width regions first |
| Footer or header text inside paragraphs | Page furniture not removed | The same line appears on most pages | Detect repeated text by position and remove it |
| Table cells shifted or merged | Borderless table read with lattice, or merged cells | Compare row and column counts with the page | Stream mode, a layout or table model, or a vision model for that table |
| Table split across pages | Each page parsed alone | Next page starts with rows and no header | Join continuation tables by matching columns |
| Numbers wrong by 1,000 | Units in the heading ("in thousands") ignored | Check the table caption | Capture units with the table and apply them |
| Numbers with stray digits | Footnote markers glued to numbers | Superscripts next to values | Use font size or position to strip superscripts |
| Words broken or joined | Hyphenation at line ends, ligatures, missing spaces | Search for "ﬁ" or words ending in "-" | Normalise Unicode, re-join hyphenated words, tune the word-gap setting |
| Text present but OCR quality is poor | An old OCR layer baked into the PDF | Text exists but is full of errors | Ignore the existing layer and re-OCR |
| Vision model invents or misreads a number | Model error, often on dense tables | Totals check fails; disagrees with the text layer | Cross-check with the text layer, enforce totals, send failures to review |
| Pipeline hangs or runs out of memory | A malformed or huge PDF | One file takes far longer than the rest | Per-page timeouts, memory limits, a sandbox, skip and report |

---

## 7. Interview questions

1. **Why is extracting text from a PDF hard?**
    Because a PDF is a list of drawing instructions, not a structured document. It says "draw these
    characters at these coordinates" and that's it. There's no notion of a paragraph, a column or a
    table, and the order the text is stored in isn't necessarily the reading order. On top of that,
    scanned pages have no text at all, and some fonts map to the wrong characters. So you're always
    reconstructing structure from positions.

2. **How would you design a pipeline for a large mix of PDFs?**
    Split each file into pages and classify each page: good text layer, scanned, or complex layout.
    Send each page down the cheapest path that works: the text layer with a layout-aware pass and a
    table finder, OCR for scans, a layout model for complex pages. Then validate (totals, types,
    coverage) and escalate failures to a vision model and then to a person. Store every output with
    its page, bounding box and extractor version, and process pages in parallel inside a sandbox
    with timeouts.

3. **How do you tell if a page needs OCR?**
    Check whether it has a usable text layer. If extracting text gives almost nothing and the page is
    one big image, it's a scan. Also watch for pages that *do* have text but it's gibberish (a broken
    font map) or full of errors (an old OCR layer). Those need OCR too, even though a naive
    character-count check would pass them.

4. **How do you extract tables reliably?**
    There's no single method. For ruled tables, lattice detection from the lines works very well. For
    borderless tables, use stream detection from word alignment, or better, a table-structure model.
    For the hard ones, a vision model. Whatever the method, validate: row and column counts, types,
    and whether the rows add up to the printed total. Also handle units in the heading and tables that
    continue onto the next page.

5. **When would you use a vision-language model instead of a parser?**
    When the layout is messy, the content is in charts or handwriting, or I want specific fields out
    of many differently formatted documents without writing a parser for each. I'd avoid it as the
    default for large volumes because of cost and speed, and I'd never trust its numbers unchecked.
    Cross-check against the text layer or totals, because a model can misread a figure and sound
    completely confident.

6. **How do you get the reading order right with multiple columns?**
    Don't rely on the stored order or a simple top-to-bottom sort; both interleave columns. Find
    regions that span the full width first, like titles, tables and figures. Then detect columns
    within the remaining bands by the vertical gaps, and read each column top to bottom. Layout
    models do this for you, and it's one of the main reasons to use them on complex documents.

7. **How do you know the extraction is correct at scale?**
    Automatic checks on every document: totals, types and ranges, coverage of characters on the
    page, and agreement between two extraction routes for key numbers. Anything that fails goes to
    human review, and the corrections go into a test set of tricky pages that I run on every change.
    I'd also track failure rates per source and per extractor, because a jump usually means a
    layout changed.

8. **What changes when the extraction feeds RAG?**
    Structure becomes the priority. Output Markdown with headings and real tables, chunk along the
    elements you found and never through a table, strip headers and footers so they don't pollute
    every chunk, and keep page numbers and bounding boxes so answers can cite the exact place. Bad
    extraction is the most common hidden cause of bad RAG answers.

9. **What are the operational risks of processing untrusted PDFs?**
    PDFs can be malformed, enormous, or crafted to exploit parsers, and they can contain scripts and
    embedded files. Run parsing in a sandbox with memory and time limits, process per page so one bad
    page doesn't kill the file, never execute embedded content, and treat extracted text as data,
    because it can contain prompt injection aimed at any LLM downstream.

10. **Open-source library or a cloud document service?**
    Open source (pdfplumber, PyMuPDF, Docling and the like) gives you control, no per-page fees and
    no data leaving your network, which often settles it for confidential documents. Cloud services
    are quicker to start with and strong on forms and invoices, but cost per page and send your data
    out. Check licences too: PyMuPDF, for example, is AGPL. I'd benchmark both on a sample of real
    documents before deciding.

---

## 8. References

**Libraries and tools**
- [pypdf](https://pypdf.readthedocs.io/en/stable/), [pdfminer.six](https://pdfminersix.readthedocs.io/en/latest/), [pdfplumber](https://github.com/jsvine/pdfplumber), [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/), [Poppler (`pdftotext`)](https://poppler.freedesktop.org/)
- Tables: [Camelot](https://github.com/camelot-dev/camelot), [Tabula](https://github.com/tabulapdf/tabula-java)
- OCR: [Tesseract](https://github.com/tesseract-ocr/tesseract), [OCRmyPDF](https://ocrmypdf.readthedocs.io/en/latest/)
- Layout pipelines: [Docling](https://github.com/docling-project/docling), [Marker](https://github.com/datalab-to/marker), [Unstructured](https://docs.unstructured.io/welcome), [olmOCR](https://github.com/allenai/olmocr)
- Vision model input: [PDF support in the Claude API](https://platform.claude.com/docs/en/build-with-claude/pdf-support)

**Papers**
- [Docling Technical Report](https://arxiv.org/abs/2408.09869) (2024)
- [PubTables-1M: Towards comprehensive table extraction](https://arxiv.org/abs/2110.00061) (2021): the Table Transformer dataset.
- [LayoutLMv3](https://arxiv.org/abs/2204.08387) (2022): a document model combining text, layout and image.
- [Nougat](https://arxiv.org/abs/2308.13418) (2023): scientific PDFs, including equations, to Markdown.
- [olmOCR](https://arxiv.org/abs/2502.18443) (2025): vision-language models for converting PDFs at scale.

---

## 9. How the examples were run

The scripts are in [scripts/pdf/](scripts/pdf/). `make_sample.py` builds the test PDF with
reportlab and PyMuPDF. The pypdf (7.2), pdfplumber (0.11) and PyMuPDF (2.2) examples, and
`pdftotext -layout`, ran on it, and the outputs above are copied from those runs. The vision-model
request was not sent to the API: `check_vision_request.py` sends it to a fake transport to confirm the
SDK accepts it and builds the expected request (a PDF document block, a JSON schema and the fallback
setting). OCR was not run.

---

## 10. Glossary

| Term | Meaning |
|---|---|
| Born-digital PDF | A PDF created by software, with a real text layer |
| Scanned PDF | A PDF whose pages are images, with no text unless OCR has been run |
| Text layer | The text embedded in a PDF, with positions |
| OCR | Optical character recognition: turning images of text into text |
| DPI | Dots per inch: the resolution a page is rendered at |
| Reading order | The order a person would read the text in |
| Bounding box | The rectangle on the page that a piece of text or an element occupies |
| Lattice | Table detection from ruling lines |
| Stream | Table detection from how words line up, without lines |
| Layout model / document AI | A model that detects page regions, reading order and table structure |
| Vision-language model | A model that reads images (or PDFs) as well as text |
| LLM | Large language model |
| JSON | JavaScript Object Notation: a common text format for structured data |
| Schema | A description of the fields and types the output must have |
| Page furniture | Headers, footers, page numbers and similar text repeated on every page |
| AcroForm | The standard interactive form format inside PDFs |
| Ligature | Two letters drawn as one glyph, such as "ﬁ" |
| Character map | The table that maps a font's glyphs to real characters |
| AGPL | GNU Affero General Public License: a copyleft licence that also covers software offered over a network |
| RAG | Retrieval-augmented generation |
| Prompt injection | Instructions hidden in data the model reads, which it may wrongly obey |
| GPU | Graphics processing unit |
| EBITDA | Earnings before interest, taxes, depreciation and amortisation |
