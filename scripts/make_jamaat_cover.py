"""Draws the case-study cover for the Jamaat Tracker mobile app (assets/images/covers/jamaat-tracker.jpg).
It is an illustration of the app's Today and Stats screens in the site's Ledger palette, not a screenshot.
Run: python3 scripts/make_jamaat_cover.py   (needs Pillow and the Liberation fonts)"""
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
W, H, S = 1200, 675, 2  # drawn at 2x, saved at 1x
CREAM, INK, GREEN, RUST = (243, 239, 228), (17, 38, 29), (27, 138, 90), (179, 54, 26)
DEEP, AMBER, GREY = (12, 84, 56), (184, 117, 0), (125, 133, 140)
FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf"


def font(size, bold=False):
    return ImageFont.truetype(FONT % ("Bold" if bold else "Regular"), size * S)


img = Image.new("RGB", (W * S, H * S), CREAM)
d = ImageDraw.Draw(img)
for y in range(0, H * S, 36 * S):  # ruled-paper lines
    d.line([(0, y), (W * S, y)], fill=(226, 222, 210), width=S)


def rr(box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle([v * S for v in box], r * S, fill=fill, outline=outline, width=width * S)


def text(xy, s, size, fill=INK, bold=False, anchor="la"):
    d.text((xy[0] * S, xy[1] * S), s, font=font(size, bold), fill=fill, anchor=anchor)


def phone(x, y, w, h, title):
    rr((x + 10, y + 10, x + w + 10, y + h + 10), 34, fill=INK)  # hard offset shadow, like the site's cards
    rr((x, y, x + w, y + h), 34, fill=(255, 255, 255), outline=INK, width=4)
    rr((x + w / 2 - 36, y + 12, x + w / 2 + 36, y + 24), 6, fill=INK)  # notch
    text((x + 24, y + 48), title, 24, bold=True)


# Left phone: Today
px, py, pw, ph = 250, 70, 330, 540
phone(px, py, pw, ph, "Today")
text((px + 24, py + 82), "3 of 5 marked · 2 in congregation", 13, fill=GREY)
rows = [("Fajr", "05:36", "Congregation", GREEN), ("Dhuhr", "12:19", "Congregation", GREEN),
        ("Asr", "16:06", "Alone", AMBER), ("Maghrib", "17:42", "Not marked", GREY), ("Isha", "19:02", "Not marked", GREY)]
for i, (name, t, status, col) in enumerate(rows):
    y = py + 112 + i * 76
    rr((px + 18, y, px + pw - 18, y + 66), 14, fill=(246, 247, 248), outline=(196, 199, 204), width=1)
    text((px + 34, y + 12), name, 20, bold=True)
    text((px + 34, y + 38), t, 14, fill=GREY)
    bw = 112
    rr((px + pw - 34 - bw, y + 18, px + pw - 34, y + 48), 15, fill=col)
    text((px + pw - 34 - bw / 2, y + 33), status, 12, fill=(255, 255, 255), bold=True, anchor="mm")

# Right phone: Stats
qx, qy, qw, qh = 700, 110, 300, 480
phone(qx, qy, qw, qh, "Stats")
for k, (label, val) in enumerate([("Current streak", "6 days"), ("Best streak", "14 days")]):
    x0 = qx + 18 + k * 134
    rr((x0, qy + 82, x0 + 128, qy + 164), 12, fill=(246, 247, 248), outline=(196, 199, 204), width=1)
    text((x0 + 12, qy + 94), label, 12, fill=GREY)
    text((x0 + 12, qy + 122), val, 22, bold=True)
text((qx + 24, qy + 186), "Last 7 days", 16, bold=True)
counts = [5, 4, 5, 3, 5, 5, 2]
for i, c in enumerate(counts):
    bx = qx + 30 + i * 36
    rr((bx, qy + 220, bx + 26, qy + 220 + 150), 8, fill=(231, 233, 236))
    bh = int(150 * c / 5)
    rr((bx, qy + 220 + 150 - bh, bx + 26, qy + 220 + 150), 8, fill=GREEN)
    text((bx + 13, qy + 384), "SMTWTFS"[i], 12, fill=GREY, anchor="mm")
text((qx + 24, qy + 416), "This week: 80% in congregation", 14, fill=INK, bold=True)

# Accent bar
d.rectangle([0, (H - 14) * S, W * S, H * S], fill=DEEP)
d.rectangle([int(W * 0.65) * S, (H - 14) * S, W * S, H * S], fill=RUST)

out = os.path.join(ROOT, "assets", "images", "covers", "jamaat-tracker.jpg")
img.resize((W, H), Image.LANCZOS).save(out, quality=88, optimize=True)
print("wrote", out)
