"""Build sample.pdf: page 1 born-digital (two columns + ruled table), page 2 an image-only 'scan'."""
import pymupdf
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    FrameBreak,
    PageTemplate,
    Paragraph,
    Table,
    TableStyle,
)

W, H = A4
styles = getSampleStyleSheet()
left = ("Liquidity remained strong during the year. The group refinanced its revolving "
        "credit facility and extended the average debt maturity to 5.2 years. " * 2)
right = ("Net leverage fell to 2.1x from 2.6x, helped by higher operating cash flow "
         "and lower capital expenditure in the second half. " * 2)

def footer(canvas, doc):
    canvas.setFont("Helvetica", 8)
    canvas.drawString(40, 25, f"Example Corp annual report 2025 - page {doc.page}")

frames = [Frame(40, H - 120, W - 80, 60, id="title"),
          Frame(40, 430, (W - 100) / 2, H - 560, id="col1"),
          Frame(60 + (W - 100) / 2, 430, (W - 100) / 2, H - 560, id="col2"),
          Frame(40, 60, W - 80, 360, id="table")]
doc = BaseDocTemplate("digital.pdf", pagesize=A4, pageTemplates=[PageTemplate(frames=frames, onPage=footer)])
table = Table([["Segment", "Revenue", "EBITDA"], ["Rates", "1,200", "300"],
               ["Credit", "800", "150"], ["Total", "2,000", "450"]])
table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black)]))
doc.build([Paragraph("Financial review", styles["Title"]), FrameBreak(),
           Paragraph(left, styles["BodyText"]), FrameBreak(),
           Paragraph(right, styles["BodyText"]), FrameBreak(), table])

# Page 2: render page 1 to a picture and insert it as an image-only page, like a scan.
src = pymupdf.open("digital.pdf")
out = pymupdf.open()
out.insert_pdf(src)
pix = src[0].get_pixmap(dpi=150)
page = out.new_page(width=src[0].rect.width, height=src[0].rect.height)
page.insert_image(page.rect, pixmap=pix)
out.save("sample.pdf")
print("pages:", out.page_count)
