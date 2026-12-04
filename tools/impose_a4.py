"""Puts the A5-landscape wall labels two per A4 portrait sheet (top and bottom), with a faint
cut line between them. Run after make_wall_labels.py:
  python3 tools/impose_a4.py   -> qr/wall-labels-First-Light-A4x2.pdf
"""
from pypdf import PdfReader, PdfWriter, Transformation, PageObject
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
import io

src = PdfReader("qr/wall-labels-First-Light.pdf")
W, H = A4
out = PdfWriter()
for k in range(0, len(src.pages), 2):
    sheet = PageObject.create_blank_page(width=W, height=H)
    for slot, i in enumerate(range(k, min(k + 2, len(src.pages)))):
        p = src.pages[i]
        pw, ph = float(p.mediabox.width), float(p.mediabox.height)
        x = (W - pw) / 2
        y = H / 2 if slot == 0 else H / 2 - ph
        sheet.merge_transformed_page(p, Transformation().translate(x, y))
    # cut guides: short ticks at the fold, outside the cards' frames
    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=A4)
    c.setStrokeColorRGB(0.75, 0.75, 0.75); c.setLineWidth(0.4)
    for x0, x1 in ((0, 14), (W - 14, W)): c.line(x0, H / 2, x1, H / 2)
    c.save(); buf.seek(0)
    sheet.merge_page(PdfReader(buf).pages[0])
    out.add_page(sheet)
out.write("qr/wall-labels-First-Light-A4x2.pdf")
print(f"{len(out.pages)} A4 sheets, 2 labels each -> qr/wall-labels-First-Light-A4x2.pdf")
