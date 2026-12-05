"""Bilingual (EN + SV) wall labels in the First Light print design, one label per A5 landscape page,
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
from reportlab.lib.pagesizes import A5, landscape
from reportlab.lib.utils import ImageReader, simpleSplit

BASE = "https://kanaan-dvlps.github.io/art-exhibition/"
html = open("index.html", encoding="utf-8").read()
data = html[html.index("// ===== EDIT HERE"):html.index("// ===== END EDIT")]
d = json.loads(subprocess.check_output(["node", "-e", data + "\nconsole.log(JSON.stringify({EXHIBITION, WORKS}));"]))
EX, WORKS = d["EXHIBITION"], d["WORKS"]

# Fonts and colours from the original First Light print design
for name, f in [("Serif", "CormorantGaramond-SemiBold"), ("Serif-B", "CormorantGaramond-Bold"),
                ("Serif-I", "CormorantGaramond-MediumItalic"),
                ("Sans-M", "Montserrat-Regular"), ("Sans-SB", "Montserrat-SemiBold")]:
    pdfmetrics.registerFont(TTFont(name, f"tools/fonts/{f}.ttf"))

# The card is drawn in A6-landscape units (the original design's 148 x 105 mm) and scaled up to
# A5 landscape (210 x 148 mm), so one card fills one sheet. Below, 1 unit = 1.414 pt on paper.
PAGE = landscape(A5)
SCALE = PAGE[0] / 420.945
W, H = PAGE[0] / SCALE, PAGE[1] / SCALE
F = 16                                   # outer frame inset: 8 mm on paper, clear of any printer's margin
from reportlab.lib.colors import HexColor
GOLD  = HexColor("#8A6A2F")   # frame and gold lines, kicker
INK   = HexColor("#2B2A28")   # main text
MUTED = HexColor("#6B5A3A")   # field labels and lighter text
RULE  = HexColor("#7A5C22")   # rule under the title
SV_INK, SV_GOLD = MUTED, HexColor("#A08E6A")   # Swedish lines: one shade lighter than their English line
L = F + 20                               # text edge
QS = 104                                 # QR size (~52 mm printed)
QX, QTOP = W - L - QS, 104               # QR box, top-left origin
TEXT_W = QX - L - 18

def sv(w, k): return (w.get("sv") or {}).get(k) or w[k]
def y(top): return H - top              # layout is written top-down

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

def price(w): return f'{w["price"]:,}'.replace(",", " ") + " SEK" + (" per panel" if w.get("perPanel") else "")   # same words in Swedish

def paragraph(c, text, top, font, size, lead, color):
    c.setFillColor(color); c.setFont(font, size)
    for line in simpleSplit(text, font, size, TEXT_W):
        c.drawString(L, y(top), line); top += lead
    return top

STORY_FS = {}
def story_fit(c, w, top0):
    fs = 11.5
    while fs > 8.5:
        h = len(simpleSplit(w["story"], "Serif-I", fs, TEXT_W)) + len(simpleSplit(sv(w, "story"), "Serif-I", fs, TEXT_W))
        if top0 - 1 + h * fs * 1.22 + 7 <= H - F - 43: break
        fs -= 0.25
    return fs
_c = canvas.Canvas(io.BytesIO())
_sizes = [story_fit(_c, w, 118 + 12 + 19 + 22) for w in WORKS if not w.get("sample") and not w.get("removed")]
STORY_FS = {w["no"]: min(_sizes) for w in WORKS if not w.get("sample")}   # same story size on every sale card

c = canvas.Canvas("qr/wall-labels-First-Light.pdf", pagesize=PAGE)
c.setTitle("First Light · Wall labels"); c.setAuthor(EX["artist"])
for i, w in enumerate(WORKS):          # i stays the work's slot, so its QR (#art-NN) never changes
    if w.get("removed"): continue
    c.scale(SCALE, SCALE)
    # frame: double gold rule
    c.setStrokeColor(GOLD); c.setLineWidth(0.9); c.rect(F, F, W - 2 * F, H - 2 * F)
    c.setLineWidth(0.6); c.rect(F + 3.4, F + 3.4, W - 2 * F - 6.8, H - 2 * F - 6.8)

    spaced(c, L, 40, f'{EX["name"].upper()} · {EX["artist"].upper()}', "Sans-SB", 6.3, 2.1, GOLD)
    c.setFillColor(INK); c.setFont("Serif-B", fit(c, w["title"], "Serif-B", 27, TEXT_W)); c.drawString(L, y(77), w["title"])
    st = sv(w, "title")
    if st != w["title"]:
        c.setFillColor(SV_INK); c.setFont("Serif-I", fit(c, st, "Serif-I", 14.5, TEXT_W)); c.drawString(L, y(93), st)
    c.setStrokeColor(RULE); c.setLineWidth(1.6); c.line(L, y(102), L + 39, y(102))

    # facts as separate groups with air between them; each Swedish line under its English line
    def pair(top, en, sv_, size=12.5):
        c.setFillColor(INK); c.setFont("Serif", fit(c, en, "Serif", size, TEXT_W)); c.drawString(L, y(top), en)
        if sv_ != en:
            top += 12; c.setFillColor(SV_INK); c.setFont("Serif", fit(c, sv_, "Serif", size - 1, TEXT_W)); c.drawString(L, y(top), sv_)
        return top
    t = pair(118, w["medium"], sv(w, "medium"))
    yr = "" if w.get("sample") else f' · {EX["year"]}'
    t = pair(t + 19, w["size"] + yr, sv(w, "size") + yr)

    # stories: English, then Swedish; shrink together until both fit above the price row
    top0, fs = t + 22, STORY_FS.get(w["no"], 11.5)
    while True:
        lead = fs * 1.22
        h = len(simpleSplit(w["story"], "Serif-I", fs, TEXT_W)) + len(simpleSplit(sv(w, "story"), "Serif-I", fs, TEXT_W))
        if top0 - 1 + h * lead + 7 <= H - F - 43 or fs <= 7.5: break
        fs -= 0.25
    top = paragraph(c, w["story"], top0, "Serif-I", fs, lead, INK)
    paragraph(c, sv(w, "story"), top + 7, "Serif-I", fs, lead, SV_INK)

    # artwork number above the QR; nothing written under it
    if w.get("sample"):   # not-for-sale note above the number, in the QR column
        spaced(c, QX + QS / 2, QTOP - 30, "NOT FOR SALE", "Sans-SB", 6.3, 1.8, GOLD, True)
        spaced(c, QX + QS / 2, QTOP - 21, "EJ TILL SALU", "Sans-SB", 6.3, 1.8, SV_GOLD, True)
    q = qrcode.QRCode(error_correction=ERROR_CORRECT_Q, box_size=20, border=2)
    q.add_data(f"{BASE}#art-{i+1:02d}"); q.make(fit=True)
    png = io.BytesIO(); q.make_image().convert("1").save(png, "PNG"); png.seek(0)
    # artwork number spans exactly the QR's visible width (the QR image has a 2-module white border)
    mods = q.modules_count; qv = QS * mods / (mods + 4); qx0 = QX + QS * 2 / (mods + 4)
    nf = 8.0; glyphs = sum(c.stringWidth(ch, "Sans-M", nf) for ch in w["no"])
    spaced(c, qx0, QTOP - 2, w["no"], "Sans-M", nf, (qv - glyphs) / (len(w["no"]) - 1), MUTED)
    c.drawImage(ImageReader(png), QX, y(QTOP + QS), QS, QS)

    # price: the figure after the label with generous air; Swedish under English
    pt = H - F - 22
    lw = spaced(c, L, pt - 4, "PRICE", "Sans-SB", 6.3, 2.1, MUTED)
    spaced(c, L, pt + 5, "PRIS", "Sans-SB", 6.3, 2.1, SV_GOLD)
    px = L + lw + 34
    if w.get("price") is None:
        c.setFillColor(INK); c.setFont("Serif", 17); c.drawString(px, y(pt - 3), "On request")
        c.setFillColor(SV_INK); c.setFont("Serif", 12.5); c.drawString(px, y(pt + 10), "Enligt överenskommelse")
    elif w.get("price") is not False:   # false = price not set yet: leave the space blank
        c.setFillColor(INK); c.setFont("Serif", 17); c.drawString(px, y(pt + 2), price(w))
    c.showPage()
c.save()
print(f"{sum(not w.get('removed') for w in WORKS)} labels (A5 landscape) -> qr/wall-labels-First-Light.pdf")
