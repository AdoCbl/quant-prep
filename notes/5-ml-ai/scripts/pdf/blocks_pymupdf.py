# 3. PyMuPDF: fast, gives text blocks with bounding boxes in reading order, plus table finding.
import pymupdf

doc = pymupdf.open("sample.pdf")
page = doc[0]
for x0, y0, x1, y1, text, *_ in page.get_text("blocks", sort=True)[:4]:
    print(f"({x0:.0f},{y0:.0f}) {text.strip()[:50]!r}")
tables = page.find_tables()
print(tables[0].to_markdown())
print("page 2 images:", len(doc[1].get_images()), "text chars:", len(doc[1].get_text()))
