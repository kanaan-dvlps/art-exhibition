"""Bilingual (EN + SV) wall labels in the First Light print design, one label per page,
with each work's QR code. Data comes from index.html, so the site and the labels never disagree.
Run from the repo root:  python3 tools/make_wall_labels.py   -> qr/wall-labels-First-Light.pdf
Needs: node, pip install "qrcode[pil]" reportlab. Fonts (OFL) are in tools/fonts/.
"""
import io, json, subprocess
import qrcode
from qrcode.constants import ERROR_CORRECT_Q
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader, simpleSplit

BASE = "https://kanaan-dvlps.github.io/art-exhibition/"
html = open("index.html", encoding="utf-8").read()
data = html[html.index("// ===== EDIT HERE"):html.index("// ===== END EDIT")]
d = json.loads(subprocess.check_output(["node", "-e", data + "\nconsole.log(JSON.stringify({EXHIBITION, WORKS}));"]))
EX, WORKS = d["EXHIBITION"], d["WORKS"]

for name, f in [("Serif", "Cardo-Regular"), ("Serif-B", "Cardo-Bold"), ("Serif-I", "Cardo-Italic"),
                ("Sans-M", "Montserrat-Medium"), ("Sans-SB", "Montserrat-SemiBold")]:
    pdfmetrics.registerFont(TTFont(name, f"tools/fonts/{f}.ttf"))

W, H = 420, 298.08                      # page size of the original design (148 x 105 mm)
SV_GOLD = (0.69, 0.57, 0.31)            # Swedish lines: one shade lighter than English
GOLD, INK, MUTED, SV_INK = (0.541, 0.416, 0.122), (0.149, 0.133, 0.114), (0.357, 0.329, 0.286), (0.43, 0.40, 0.36)
L = 30                                   # left text edge
QX, QTOP, QS = 278.4, 78.7, 112.3        # QR box (top-left origin), same place as the design
TEXT_W = QX - L - 16

def sv(w, k): return (w.get("sv") or {}).get(k) or w[k]
def y(top): return H - top              # design coordinates are top-down

def spaced(c, x, top, text, font, size, track, color, center=False):
    """Letter-spaced caps, like the design's kickers."""
    c.setFillColor(color); c.setFont(font, size)
    width = sum(c.stringWidth(ch, font, size) + track for ch in text) - track
    cx = x - width / 2 if center else x
    for ch in text:
        c.drawString(cx, y(top), ch); cx += c.stringWidth(ch, font, size) + track
    return width

def fit(c, text, font, size, maxw):
    while c.stringWidth(text, font, size) > maxw and size > 6: size -= 0.25
    return size

def price(w):
    return f'{w["price"]:,}'.replace(",", " ") + " SEK"

def paragraph(c, text, top, font, size, lead, color):
    c.setFillColor(color); c.setFont(font, size)
    for line in simpleSplit(text, font, size, TEXT_W):
        c.drawString(L, y(top), line); top += lead
    return top

c = canvas.Canvas("qr/wall-labels-First-Light.pdf", pagesize=(W, H))
c.setTitle("First Light · Wall labels"); c.setAuthor(EX["artist"])
for i, w in enumerate(WORKS):
    # frame: double gold rule
    c.setStrokeColor(GOLD); c.setLineWidth(0.9); c.rect(8.2, 8.2, W - 16.4, H - 16.4)
    c.setLineWidth(0.6); c.rect(11.6, 11.6, W - 23.2, H - 23.2)

    spaced(c, L, 32, f'{EX["name"].upper()} · {EX["artist"].upper()}', "Sans-SB", 6.3, 2.1, GOLD)
    s = fit(c, w["title"], "Serif-B", 24, TEXT_W); c.setFillColor(INK); c.setFont("Serif-B", s); c.drawString(L, y(58), w["title"])
    st = sv(w, "title")
    if st != w["title"]:
        c.setFillColor(SV_INK); c.setFont("Serif-I", fit(c, st, "Serif-I", 13, TEXT_W)); c.drawString(L, y(74), st)
    c.setStrokeColor(GOLD); c.setLineWidth(1.6); c.line(L, y(82), L + 39, y(82))

    # every Swedish line sits under its English line, one shade lighter
    def pair(top, en, sv_, size=11):
        c.setFillColor(INK); c.setFont("Serif", fit(c, en, "Serif", size, TEXT_W)); c.drawString(L, y(top), en)
        if sv_ != en:
            top += 12; c.setFillColor(SV_INK); c.setFont("Serif", fit(c, sv_, "Serif", size - 1, TEXT_W)); c.drawString(L, y(top), sv_)
        return top + 13
    t = pair(97, w["medium"], sv(w, "medium"))
    t = pair(t, w["size"] if w.get("sample") else f'{w["size"]} · {EX["year"]}',
             sv(w, "size") if w.get("sample") else f'{w["size"]} · {EX["year"]}')
    t -= 1
    nw = spaced(c, L, t, w["no"], "Sans-M", 6.3, 1.4, MUTED)
    if w.get("sample"):   # not-for-sale note after the number, Swedish under it
        x0 = L + nw + 10
        spaced(c, x0, t, "NOT FOR SALE", "Sans-SB", 6.3, 1.4, GOLD)
        t += 9; spaced(c, x0, t, "EJ TILL SALU", "Sans-SB", 6.3, 1.4, SV_GOLD)

    # stories: English, then Swedish; shrink together until both fit above the price row
    top0, fs = t + 15, 10.0
    while True:
        lead = fs * 1.22
        h = len(simpleSplit(w["story"], "Serif-I", fs, TEXT_W)) + len(simpleSplit(sv(w, "story"), "Serif-I", fs, TEXT_W))
        if top0 - 1 + h * lead + 6 <= 254 or fs <= 7.5: break
        fs -= 0.25
    top = paragraph(c, w["story"], top0, "Serif-I", fs, lead, INK)
    paragraph(c, sv(w, "story"), top + 6, "Serif-I", fs, lead, SV_INK)

    # QR
    q = qrcode.QRCode(error_correction=ERROR_CORRECT_Q, box_size=20, border=2)
    q.add_data(f"{BASE}#art-{i+1:02d}"); q.make(fit=True)
    png = io.BytesIO(); q.make_image().convert("1").save(png, "PNG"); png.seek(0)
    c.drawImage(ImageReader(png), QX, y(QTOP + QS), QS, QS)
    # no call-to-action text under the QR: it only leads to the work's page

    # price: no dotted line, just the figure after the label with generous air; Swedish under English
    lw = spaced(c, L, 266, "PRICE", "Sans-SB", 6.3, 2.1, GOLD)
    spaced(c, L, 275, "PRIS", "Sans-SB", 6.3, 2.1, SV_GOLD)
    px = L + lw + 34
    c.setFillColor(INK)
    if w.get("price") is None:
        c.setFont("Serif", 15); c.drawString(px, y(267), "On request")
        c.setFillColor(SV_INK); c.setFont("Serif", 11); c.drawString(px, y(280), "Enligt överenskommelse")
    else:
        c.setFont("Serif", 15); c.drawString(px, y(272), price(w))
    c.showPage()
c.save()
print(f"{len(WORKS)} labels -> qr/wall-labels-First-Light.pdf")
