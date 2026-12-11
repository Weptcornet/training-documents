"""Inplant Training Certificate Generator (A4 landscape PDF).

    pip install reportlab
    python certificate_generator.py
    python certificate_generator.py --students students.txt --logo logo.png -o batch.pdf

students.txt: one student per line -> Name, Reg. No., Department, College
Fonts are downloaded into ./fonts on first run (Windows fonts are used if that fails).
"""
import argparse
from datetime import date
from pathlib import Path
from urllib.request import urlopen
from xml.sax.saxutils import escape

from reportlab.lib.colors import Color, HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

# ---------------- edit these details ----------------
CONFIG = dict(
    org="ABC Technologies Pvt. Ltd.",
    addr="No. 12, Anna Salai, Chennai - 600002 | www.abctech.com | hr@abctech.com",
    domain="Artificial Intelligence and Robotics",
    project="Smart Parking System using Python",
    start=date(2026, 12, 1),
    end=date(2026, 12, 5),
    remark="Excellent",          # Excellent / Very good / Good / Satisfactory
    sname="Mr. R. Kumar",
    stitle="Training Manager",
    place="Chennai",
    idate=date(2026, 12, 9),
    lbl_reg="Reg. No.",
    lbl_date="Date:",
    lbl_place="Place:",
    certno="",      # blank = automatic
    days="",        # blank = calculated from the dates
)
STUDENTS = [
    "Arun Kumar, 123456789, Electronics and Communication Engineering, XYZ College of Engineering",
]
# ----------------------------------------------------

W, H = 1122, 794                 # design grid, same as the HTML version
INK, SOFT = HexColor("#14284b"), HexColor("#3b4a66")
GOLD, PAPER = HexColor("#b08a3c"), HexColor("#fcfbf7")

CG = "https://raw.githubusercontent.com/CatharsisFonts/Cormorant/master/fonts/ttf/CormorantGaramond-"
FONTS = {  # key: (url, fallback)
    "med": (CG + "Medium.ttf", "Times-Roman"),
    "semi": (CG + "SemiBold.ttf", "Times-Bold"),
    "bold": (CG + "Bold.ttf", "Times-Bold"),
    "ital": (CG + "MediumItalic.ttf", "Times-Italic"),
    "script": ("https://raw.githubusercontent.com/google/fonts/main/ofl/pinyonscript/PinyonScript-Regular.ttf",
               "Times-Italic"),
}
F = {}


# Fonts that ship with Windows, used when the download is not possible
LOCAL = {"med": "pala.ttf", "semi": "palab.ttf", "bold": "palab.ttf",
         "ital": "palai.ttf", "script": "segoesc.ttf"}


def load_fonts():
    folder = Path(__file__).resolve().parent / "fonts"
    online = True
    for key, (url, fallback) in FONTS.items():
        path = folder / url.rsplit("/", 1)[1]
        if online and not path.exists():
            try:
                print(f"Downloading {path.name} ...")
                with urlopen(url, timeout=5) as r:
                    data = r.read()
                folder.mkdir(exist_ok=True)
                path.write_bytes(data)
            except OSError:
                print("Cannot download fonts; using fonts on this computer.")
                online = False          # don't wait again for the other fonts
        F[key] = fallback
        for candidate in (path, Path("C:/Windows/Fonts") / LOCAL[key]):
            if candidate.exists():
                pdfmetrics.registerFont(TTFont(key, str(candidate)))
                F[key] = key
                break
    pdfmetrics.registerFontFamily(F["med"], normal=F["med"], bold=F["bold"])


def Y(top):
    """HTML-style y (from the top) -> PDF y (from the bottom)."""
    return H - top


def text(c, x, top, s, font, size, color=INK, align="c", spacing=0):
    width = pdfmetrics.stringWidth(s, font, size) + spacing * max(len(s) - 1, 0)
    x -= {"l": 0, "c": width / 2, "r": width}[align]
    c.saveState()
    c.setFillColor(color)
    c.setFont(font, size)
    c.drawString(x, Y(top), s, charSpace=spacing)
    c.restoreState()


def fit(s, font, size, max_width, spacing=0):
    """Shrink the font size until the string fits."""
    while size > 8 and pdfmetrics.stringWidth(s, font, size) + spacing * len(s) > max_width:
        size -= 0.5
    return size


def fade_line(c, x1, x2, top, mode="both"):
    """Gold line that fades out at one or both ends."""
    steps = 60
    step = (x2 - x1) / steps
    for i in range(steps):
        t = (i + 0.5) / steps
        a = {"both": 1 - abs(2 * t - 1), "in": t, "out": 1 - t}[mode]
        c.setFillColor(Color(GOLD.red, GOLD.green, GOLD.blue, alpha=a))
        c.rect(x1 + i * step, Y(top) - 0.75, step, 1.5, stroke=0, fill=1)


def polyline(c, pts, close=False, fill=0, stroke=1):
    p = c.beginPath()
    p.moveTo(*pts[0])
    for pt in pts[1:]:
        p.lineTo(*pt)
    if close:
        p.close()
    c.drawPath(p, stroke=stroke, fill=fill)


def background(c):
    c.saveState()
    c.radialGradient(W / 2, H / 2, 690, [HexColor("#ffffff"), PAPER, HexColor("#f5f1e4")],
                     [0, 0.62, 1])
    c.restoreState()


def watermark(c):
    c.saveState()
    c.translate(W / 2 - 260, Y(H * 0.52) + 260)
    c.scale(1.3, -1.3)           # 400x400 SVG coordinates
    faint = Color(INK.red, INK.green, INK.blue, alpha=0.055)
    c.setStrokeColor(faint)
    c.setFillColor(faint)
    c.setLineWidth(3)
    c.setLineCap(1)
    for r in (150, 110, 30):
        c.circle(200, 200, r)
    for x1, y1, x2, y2 in [(200, 50, 200, 170), (200, 230, 200, 350), (50, 200, 170, 200),
                           (230, 200, 350, 200), (94, 94, 178, 178), (222, 222, 306, 306),
                           (306, 94, 222, 178), (178, 222, 94, 306)]:
        c.line(x1, y1, x2, y2)
    for x, y in [(200, 50), (200, 350), (50, 200), (350, 200)]:
        c.circle(x, y, 9, fill=1)
    for x, y in [(94, 94), (306, 94), (94, 306), (306, 306)]:
        c.circle(x, y, 8, fill=1)
    c.restoreState()


def frames(c):
    for inset, width, color in [(16, 5, INK), (28, 1.5, GOLD), (36, 1, Color(0.08, 0.16, 0.29, 0.35))]:
        c.setStrokeColor(color)
        c.setLineWidth(width)
        d = inset + width / 2
        c.rect(d, d, W - 2 * d, H - 2 * d)


def corners(c):
    for x, top, sx, sy in [(36, 36, 1, 1), (W - 36, 36, -1, 1), (36, H - 36, 1, -1), (W - 36, H - 36, -1, -1)]:
        c.saveState()
        c.translate(x, Y(top))
        c.scale(sx, -sy)
        c.setLineCap(1)
        c.setLineJoin(1)
        c.setStrokeColor(INK)
        c.setLineWidth(2.2)
        polyline(c, [(96, 6), (6, 6), (6, 96)])
        c.setStrokeColor(GOLD)
        c.setLineWidth(1.6)
        polyline(c, [(20, 20), (74, 20), (88, 34), (122, 34)])
        polyline(c, [(20, 20), (20, 74), (34, 88), (34, 122)])
        polyline(c, [(38, 38), (60, 38), (60, 58)])
        polyline(c, [(38, 38), (38, 60), (58, 60)])
        c.setFillColor(PAPER)
        for cx, cy, r in [(122, 34, 4), (34, 122, 4), (60, 58, 3)]:
            c.circle(cx, cy, r, fill=1)
        c.setFillColor(GOLD)
        c.circle(20, 20, 5, fill=1)
        c.restoreState()


def seal(c):
    c.saveState()
    c.translate(W / 2 - 75, Y(H - 60))      # 150x170 SVG box
    c.translate(0, 170)
    c.scale(1, -1)
    for color, pts in [("#14284b", [(52, 100), (38, 164), (62, 152), (76, 168), (84, 108)]),
                       ("#1d3a6e", [(98, 100), (112, 164), (88, 152), (74, 168), (66, 108)])]:
        c.setFillColor(HexColor(color))
        polyline(c, pts, close=True, fill=1, stroke=0)
    c.saveState()
    clip = c.beginPath()
    clip.circle(75, 70, 62)
    c.clipPath(clip, stroke=0, fill=0)
    c.radialGradient(75, 55, 87, [HexColor("#ecd48e"), HexColor("#c09a46"), HexColor("#8e6c24")],
                     [0, 0.55, 1])
    c.restoreState()
    c.setStrokeColor(HexColor("#8e6c24"))
    c.setLineWidth(5)
    c.setDash(3.2, 3.2)
    c.circle(75, 70, 62)
    c.setDash()
    c.setStrokeColor(HexColor("#fdf3d0"))
    c.setLineWidth(1.6)
    c.circle(75, 70, 51)
    c.setFillColor(INK)
    c.setStrokeColor(HexColor("#ecd48e"))
    c.setLineWidth(1.2)
    c.circle(75, 70, 40, fill=1)
    c.setFillColor(HexColor("#ecd48e"))
    polyline(c, [(75, 46), (81.2, 62.6), (98.9, 63.4), (85, 74.4), (89.8, 91.4), (75, 81.6),
                 (60.2, 91.4), (65, 74.4), (51.1, 63.4), (68.8, 62.6)], close=True, fill=1, stroke=0)
    c.restoreState()


def certificate(c, row, number, cfg, logo):
    name, reg, dept, college = ([s.strip() for s in row.split(",")] + [""] * 4)[:4]
    fmt = lambda d: d.strftime("%d/%m/%Y")
    days = (cfg["end"] - cfg["start"]).days + 1

    if cfg.get("days"):
        days = cfg["days"]
    prefix = "INT" if cfg.get("kind") == "Internship Training" else "ITC"
    certno = f"{prefix}/{cfg['idate'].year}/{number:03d}"
    custom = cfg.get("certno", "")
    if custom:                  # for batches, count up from the last digits
        head = custom.rstrip("0123456789")
        tail = custom[len(head):]
        certno = head + str(int(tail) + number - 1).zfill(len(tail)) if tail else custom
        if not tail and number > 1:
            certno = f"{custom}-{number}"

    background(c)
    watermark(c)
    frames(c)
    corners(c)
    if logo:
        c.drawImage(ImageReader(logo), 92, Y(152), 78, 78, preserveAspectRatio=True, mask="auto")
    text(c, W - 205, 124, f"No. {certno}", "Helvetica", 12.5, SOFT, "r", 0.6)

    org = cfg["org"].upper()
    text(c, W / 2, 84, org, F["bold"], fit(org, F["bold"], 25, 620, 5), spacing=5)
    text(c, W / 2, 106, cfg["addr"], "Helvetica", fit(cfg["addr"], "Helvetica", 11.5, 700), SOFT)
    text(c, W / 2, 198, "CERTIFICATE", F["semi"], 66, spacing=6)
    text(c, W / 2, 236, f"of {cfg.get('kind', 'Inplant Training')}", F["ital"], 27, GOLD, spacing=1)

    fade_line(c, W / 2 - 137, W / 2 - 17, 262, "in")
    fade_line(c, W / 2 + 17, W / 2 + 137, 262, "out")
    c.saveState()
    c.setFillColor(GOLD)
    c.translate(W / 2, Y(262))
    c.rotate(45)
    c.rect(-4.5, -4.5, 9, 9, stroke=0, fill=1)
    c.restoreState()

    text(c, W / 2, 302, "This certificate is proudly presented to", F["ital"], 19, SOFT)
    size = fit(name, F["script"], 62 if len(name) <= 24 else 48, 760)
    text(c, W / 2, 362, name, F["script"], size)
    fade_line(c, W / 2 - 260, W / 2 + 260, 388)

    b = lambda s: f"<b>{escape(s)}</b>"
    body = (
        (f"({escape(cfg['lbl_reg'])} {b(reg)}) " if reg else "")
        + f"of {b(dept)}, {b(college)}, for successfully completing {cfg.get('kind', 'Inplant Training')} in "
        + f"{b(cfg['domain'])} at {b(cfg['org'])} from {b(fmt(cfg['start']))} to {b(fmt(cfg['end']))}"
        + (f" ({escape(str(days))} days)" if str(days) not in ("", "0") else "")
        + f", working on the project {b('“' + cfg['project'] + '”')}. "
        + f"The student’s conduct and performance were {b(cfg['remark'])}."
    )
    size = 19.5
    while True:                  # shrink long text so it never hits the footer
        style = ParagraphStyle("body", fontName=F["med"], fontSize=size, leading=size * 1.62,
                               alignment=1, textColor=SOFT)
        para = Paragraph(body, style)
        _, height = para.wrap(800, 300)
        if height <= 170 or size <= 13:
            break
        size -= 0.5
    para.drawOn(c, (W - 800) / 2, Y(404 + height))

    seal(c)
    text(c, 190, H - 90, f"{cfg['lbl_date']} {fmt(cfg['idate'])}".strip(), "Helvetica", 13.5, SOFT, "l")
    text(c, 190, H - 68, f"{cfg['lbl_place']} {cfg['place']}".strip(), "Helvetica", 13.5, SOFT, "l")
    cx = W - 190 - 125
    c.setStrokeColor(SOFT)
    c.setLineWidth(1)
    c.line(cx - 125, Y(H - 116), cx + 125, Y(H - 116))
    text(c, cx, H - 94, cfg["sname"], F["bold"], 17, spacing=0.5)
    role = f"{cfg['stitle']}, {cfg['org']}"
    text(c, cx, H - 74, role, "Helvetica", fit(role, "Helvetica", 12.5, 250), SOFT)


def generate(students, output, logo=None, cfg=CONFIG):
    load_fonts()
    page = landscape(A4)
    c = canvas.Canvas(str(output), pagesize=page)
    c.setTitle("Inplant Training Certificate")
    for i, row in enumerate(students, 1):
        c.saveState()
        c.scale(page[0] / W, page[1] / H)
        certificate(c, row, i, cfg, logo)
        c.restoreState()
        c.showPage()
    c.save()
    print(f"Saved {len(students)} certificate(s) to {output}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Generate inplant training certificates")
    ap.add_argument("--students", help="text file, one student per line")
    ap.add_argument("--logo", help="logo image (optional)")
    ap.add_argument("-o", "--output", default="certificate.pdf")
    args = ap.parse_args()
    rows = Path(args.students).read_text(encoding="utf-8-sig").splitlines() if args.students else STUDENTS
    rows = [r for r in rows if r.strip()]
    if not rows:
        raise SystemExit("No students found.")
    generate(rows, args.output, args.logo)
