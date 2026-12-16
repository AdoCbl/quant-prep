# 4. A vision-language model: send the PDF and ask for validated JSON.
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
