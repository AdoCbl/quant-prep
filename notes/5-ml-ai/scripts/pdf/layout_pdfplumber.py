# 2. Layout-aware: pdfplumber gives every word with its position, and finds ruled tables.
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
