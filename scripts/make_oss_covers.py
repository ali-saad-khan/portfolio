"""Draws the case-study covers for versereel (real video frames) and oauth-token-doctor (an illustration of its checker output).
Run: python3 scripts/make_oss_covers.py   (needs Pillow and the Liberation fonts)"""
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
W, H, S = 1200, 675, 2
CREAM, INK, GREEN, RUST, DEEP, AMBER = (243, 239, 228), (17, 38, 29), (27, 138, 90), (179, 54, 26), (12, 84, 56), (184, 117, 0)
FONT = "/usr/share/fonts/truetype/liberation/Liberation%s-%s.ttf"


def font(size, bold=False, mono=False):
    return ImageFont.truetype(FONT % ("Mono" if mono else "Sans", "Bold" if bold else "Regular"), size * S)


def base():
    img = Image.new("RGB", (W * S, H * S), CREAM)
    d = ImageDraw.Draw(img)
    for y in range(0, H * S, 36 * S):
        d.line([(0, y), (W * S, y)], fill=(226, 222, 210), width=S)
    return img, d


def rr(d, box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle([v * S for v in box], r * S, fill=fill, outline=outline, width=width * S)


def versereel():
    img, d = base()
    for i, (name, x, y, rot) in enumerate((("frame-urdu.jpg", 300, 60, 0), ("frame-english.jpg", 640, 90, 0))):
        fw, fh = 260, 462
        rr(d, (x + 10, y + 10, x + fw + 10, y + fh + 10), 22, fill=INK)
        shot = Image.open(os.path.join(ROOT, "assets/images/versereel", name)).resize((fw * S, fh * S))
        mask = Image.new("L", shot.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, shot.size[0], shot.size[1]), 22 * S, fill=255)
        img.paste(shot, (x * S, y * S), mask)
        rr(d, (x, y, x + fw, y + fh), 22, outline=INK, width=4)
    d.text((300 * S, 560 * S), "versereel  ·  poems to calm Shorts, original music", font=font(26, True), fill=INK)
    d.text((300 * S, 598 * S), "pip install versereel", font=font(22, mono=True), fill=RUST)
    img.resize((W, H), Image.LANCZOS).save(os.path.join(ROOT, "assets/images/covers/versereel.jpg"), quality=88)


def oauth():
    img, d = base()
    x, y, w, h = 170, 90, 860, 440
    rr(d, (x + 12, y + 12, x + w + 12, y + h + 12), 18, fill=INK)
    rr(d, (x, y, x + w, y + h), 18, fill=(15, 31, 24), outline=INK, width=4)
    for i, c in enumerate((RUST, AMBER, GREEN)):
        d.ellipse([(x + 28 + i * 30) * S, (y + 24) * S, (x + 44 + i * 30) * S, (y + 40) * S], fill=c)
    lines = [("$ check_token.py token.json --refresh", (200, 210, 200)),
             ("[ ok ] refresh token present", (110, 220, 150)),
             ("[ ok ] scopes: youtube.upload, youtube.readonly", (110, 220, 150)),
             ("[warn] access token expired 55 min ago (normal)", (240, 190, 90)),
             ("[BAD ] Google rejected the refresh token:", (240, 110, 90)),
             ("       invalid_grant", (240, 110, 90)),
             ("       Fix: Audience > Publish app", (200, 210, 200))]
    for i, (t, c) in enumerate(lines):
        d.text(((x + 34) * S, (y + 80 + i * 44) * S), t, font=font(24, mono=True), fill=c)
    d.text((x * S, 560 * S), "oauth-token-doctor  ·  fix Google tokens that die after 7 days", font=font(26, True), fill=INK)
    img.resize((W, H), Image.LANCZOS).save(os.path.join(ROOT, "assets/images/covers/oauth-token-doctor.jpg"), quality=88)


def shipcheck():
    img, d = base()
    x, y, w, h = 150, 80, 900, 450
    rr(d, (x + 12, y + 12, x + w + 12, y + h + 12), 18, fill=INK)
    rr(d, (x, y, x + w, y + h), 18, fill=(15, 31, 24), outline=INK, width=4)
    for i, c in enumerate((RUST, AMBER, GREEN)):
        d.ellipse([(x + 28 + i * 30) * S, (y + 24) * S, (x + 44 + i * 30) * S, (y + 40) * S], fill=c)
    lines = [("$ mcp-ship-check versereel --live", (200, 210, 200)),
             ("PASS  stdio initialize and tools/list succeed", (110, 220, 150)),
             ("PASS  all four annotation hints on every tool", (110, 220, 150)),
             ("WARN  every parameter is described", (240, 190, 90)),
             ("      17/17 parameters have no description", (150, 160, 150)),
             ("", (200, 210, 200)),
             ("score 95/100 (grade A)   fix, re-run:  98/100", (110, 220, 150))]
    for i, (t, c) in enumerate(lines):
        d.text(((x + 34) * S, (y + 80 + i * 46) * S), t, font=font(23, mono=True), fill=c)
    d.text((x * S, 560 * S), "mcp-ship-check  ·  is your MCP server ready to ship?", font=font(26, True), fill=INK)
    d.text((x * S, 598 * S), "pip install mcp-ship-check", font=font(22, mono=True), fill=RUST)
    img.resize((W, H), Image.LANCZOS).save(os.path.join(ROOT, "assets/images/covers/mcp-ship-check.jpg"), quality=88)


def quotevetter():
    img, d = base()
    x, y, w, h = 150, 80, 900, 450
    rr(d, (x + 12, y + 12, x + w + 12, y + h + 12), 18, fill=INK)
    rr(d, (x, y, x + w, y + h), 18, fill=(15, 31, 24), outline=INK, width=4)
    for i, c in enumerate((RUST, AMBER, GREEN)):
        d.ellipse([(x + 28 + i * 30) * S, (y + 24) * S, (x + 44 + i * 30) * S, (y + 40) * S], fill=c)
    lines = [("$ quote-vetter \"Be the change you wish...\"", (200, 210, 200)),
             ("AVOID   misattributed: credited to Gandhi", (240, 110, 90)),
             ("         no record he said it", (150, 160, 150)),
             ("", (200, 210, 200)),
             ("$ quote-vetter \"Hope is the thing...\"", (200, 210, 200)),
             ("SAFE    public domain, source checked", (110, 220, 150)),
             ("credit: Emily Dickinson (1830-1886)", (150, 160, 150))]
    for i, (t, c) in enumerate(lines):
        d.text(((x + 34) * S, (y + 70 + i * 46) * S), t, font=font(23, mono=True), fill=c)
    d.text((x * S, 560 * S), "quote-vetter  ·  is the quote real, and free to use?", font=font(26, True), fill=INK)
    d.text((x * S, 598 * S), "pip install quote-vetter", font=font(22, mono=True), fill=RUST)
    img.resize((W, H), Image.LANCZOS).save(os.path.join(ROOT, "assets/images/covers/quote-vetter.jpg"), quality=88)


def ytpreflight():
    img, d = base()
    x, y, w, h = 150, 80, 900, 450
    rr(d, (x + 12, y + 12, x + w + 12, y + h + 12), 18, fill=INK)
    rr(d, (x, y, x + w, y + h), 18, fill=(15, 31, 24), outline=INK, width=4)
    for i, c in enumerate((RUST, AMBER, GREEN)):
        d.ellipse([(x + 28 + i * 30) * S, (y + 24) * S, (x + 44 + i * 30) * S, (y + 40) * S], fill=c)
    lines = [("$ yt-preflight --queue queue.json", (200, 210, 200)),
             ("PASS  vertical 1080x1920, 53 s", (110, 220, 150)),
             ("PASS  title, tags, flags set", (110, 220, 150)),
             ("WARN  loudness: -14.4 LUFS, peak +0.1 dBTP", (240, 190, 90)),
             ("WARN  title 81 chars, search cuts at ~70", (240, 190, 90)),
             ("WARN  no tags set", (240, 190, 90)),
             ("FAIL  landscape clip, Shorts must be vertical", (240, 110, 90))]
    for i, (t, c) in enumerate(lines):
        d.text(((x + 34) * S, (y + 62 + i * 42) * S), t, font=font(22, mono=True), fill=c)
    d.text((x * S, 560 * S), "yt-preflight  ·  lint a YouTube upload before it goes out", font=font(26, True), fill=INK)
    d.text((x * S, 598 * S), "pip install yt-preflight", font=font(22, mono=True), fill=RUST)
    img.resize((W, H), Image.LANCZOS).save(os.path.join(ROOT, "assets/images/covers/yt-preflight.jpg"), quality=88)


versereel()
oauth()
shipcheck()
quotevetter()
ytpreflight()
print("covers written")
