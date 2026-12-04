"""Puts each work's QR (BASE#art-NN) into the QR box of the designed wall labels.
Input: a PDF with one label per page, in work order (MA-2026-001 = page 1).
Run:  python3 tools/make_wall_labels.py <designed-labels.pdf>   -> qr/wall-labels-First-Light.pdf
"""
import io, sys, re, subprocess
import qrcode
from qrcode.constants import ERROR_CORRECT_Q
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

BASE = "https://kanaan-dvlps.github.io/art-exhibition/"
# QR placeholder box in the design (points, origin top-left), same on every page
BOX_X, BOX_TOP, BOX = 278.4, 78.7, 112.3

src = PdfReader(sys.argv[1]); out = PdfWriter()
for i, page in enumerate(src.pages):
    text = page.extract_text() or ""
    m = re.search(r"MA-2026-(\d{3})", text)
    n = int(m.group(1)) if m else i + 1        # QR follows the artwork number printed on the label
    q = qrcode.QRCode(error_correction=ERROR_CORRECT_Q, box_size=20, border=2)
    q.add_data(f"{BASE}#art-{n:02d}"); q.make(fit=True)
    png = io.BytesIO(); q.make_image().convert("1").save(png, "PNG"); png.seek(0)
    W, H = float(page.mediabox.width), float(page.mediabox.height)
    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=(W, H))
    y = H - BOX_TOP - BOX
    c.setFillColorRGB(1, 1, 1); c.rect(BOX_X - 1.5, y - 1.5, BOX + 3, BOX + 3, stroke=0, fill=1)  # hide placeholder
    c.drawImage(ImageReader(png), BOX_X, y, BOX, BOX)
    c.save(); buf.seek(0)
    page.merge_page(PdfReader(buf).pages[0]); out.add_page(page)
    print(f"page {i+1}: MA-2026-{n:03d} -> #art-{n:02d}")
out.write("qr/wall-labels-First-Light.pdf")
