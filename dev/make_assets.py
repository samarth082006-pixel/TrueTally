"""Regenerates app icons and the fictional sample receipts in frontend/public.
Run: backend/.venv/Scripts/python dev/make_assets.py"""
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

PUBLIC = Path(__file__).resolve().parents[1] / "frontend" / "public"
(PUBLIC / "icons").mkdir(parents=True, exist_ok=True)
(PUBLIC / "samples").mkdir(parents=True, exist_ok=True)


def icon(size: int, pad: float) -> Image.Image:
    s = size * 4
    img = Image.new("RGB", (s, s), "#101215")
    d = ImageDraw.Draw(img)
    u = s * (1 - 2 * pad) / 32
    p = lambda x, y: (s * pad + x * u, s * pad + y * u)  # noqa: E731
    d.rounded_rectangle([p(6, 2), p(26, 24)], radius=2.5 * u, fill="#69D7A4")
    d.polygon([p(6, 20), p(26, 20), p(26, 29), p(22.67, 26.5), p(19.33, 29), p(16, 26.5), p(12.67, 29), p(9.33, 26.5), p(6, 29)], fill="#69D7A4")
    pts = [p(11, 13.2), p(14.6, 16.8), p(21.2, 10)]
    w = 2.8 * u
    d.line(pts, fill="#101215", width=int(w), joint="curve")
    for x, y in (pts[0], pts[-1]):
        d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill="#101215")
    return img.resize((size, size), Image.LANCZOS)


icon(192, 0.12).save(PUBLIC / "icons/icon-192.png")
icon(512, 0.12).save(PUBLIC / "icons/icon-512.png")
icon(512, 0.22).save(PUBLIC / "icons/icon-maskable-512.png")
icon(180, 0.14).save(PUBLIC / "icons/apple-touch-icon.png")


def font(size: int, bold: bool = False):
    for name in (("arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def receipt(bought: date) -> Image.Image:
    img = Image.new("RGB", (900, 1250), "#d6d9d5")
    d = ImageDraw.Draw(img)
    d.rectangle([60, 40, 840, 1210], fill="#fbfbf8")
    y = 90

    def row(left, right=None, size=28, bold=False, center=False, gap=48):
        nonlocal y
        f = font(size, bold)
        if center:
            d.text((450, y), left, font=f, fill="#1b1b1b", anchor="ma")
        else:
            d.text((110, y), left, font=f, fill="#1b1b1b")
        if right:
            d.text((790, y), right, font=f, fill="#1b1b1b", anchor="ra")
        y += gap

    def rule():
        nonlocal y
        for x in range(110, 790, 18):
            d.line([(x, y), (x + 10, y)], fill="#777", width=2)
        y += 26

    row("Soundhaus Audio", size=44, bold=True, center=True, gap=62)
    row("12 Canal Street, Brightwater", center=True, gap=40)
    row("SAMPLE: fictional receipt", size=24, center=True, gap=70)
    row("Invoice No: SH-7731")
    row(f"Invoice Date: {bought:%d %b %Y}", gap=60)
    rule()
    row("Lumen Wireless Headphones", "2,117.80", gap=54)
    rule()
    row("Subtotal", "2,117.80")
    row("GST 18%", "381.20")
    row("Grand Total", "Rs. 2,499.00", size=34, bold=True, gap=70)
    rule()
    row("Return within 10 days of purchase", size=26, gap=38)
    row("in original packaging.", size=26, gap=56)
    row("12 months manufacturer warranty", size=26, gap=38)
    row("from date of purchase.", size=26, gap=70)
    row("Thank you for shopping", center=True)
    return img.rotate(0.7, expand=False, fillcolor="#d6d9d5", resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(0.5))


def invoice(path: Path, bought: date) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen.canvas import Canvas
    c = Canvas(str(path), pagesize=A4)
    w, y = A4[0], A4[1] - 70
    c.setFont("Helvetica-Bold", 20)
    c.drawString(50, y, "Northgate Electronics")
    c.setFont("Helvetica", 9)
    c.drawString(50, y - 16, "SAMPLE: fictional invoice")
    c.setFont("Helvetica", 11)
    y -= 60
    for t in ("Invoice No: NGE-20418", f"Invoice Date: {bought:%d %b %Y}", "Customer: Demo Customer"):
        c.drawString(50, y, t)
        y -= 18
    y -= 14
    c.line(50, y + 8, w - 50, y + 8)
    for a, b in (("Aster Book 14 Laptop", "55,084.75"), ("Subtotal", "55,084.75"), ("GST 18%", "9,915.25"), ("Grand Total", "Rs. 65,000.00")):
        y -= 16
        c.setFont("Helvetica-Bold" if a == "Grand Total" else "Helvetica", 11)
        c.drawString(50, y, a)
        c.drawRightString(w - 50, y, b)
        y -= 6
    c.setFont("Helvetica", 10)
    y -= 34
    for t in ("This product carries a 12 months manufacturer warranty from date of purchase.", "Warranty does not cover liquid damage.",
              "Replacement within 7 days of delivery for manufacturing defects.", "Extended warranty of 3 years available for Rs. 4,999."):
        c.drawString(50, y, t)
        y -= 16
    c.save()


today = date.today()
receipt(today - timedelta(days=7)).save(PUBLIC / "samples/lumen-headphones-receipt.png", optimize=True)
invoice(PUBLIC / "samples/aster-laptop-invoice.pdf", today - timedelta(days=2))
print("assets written to", PUBLIC)
