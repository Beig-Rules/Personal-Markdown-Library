"""Generate the original magical-library app icon (assets/icon.png/.ico).

Original artwork drawn programmatically: an open book with gold pages on a
dark night-hall shield, emerald/burgundy covers, a candle flame and stars.
Requires Pillow (build-time only). Run: python scripts/make_icon.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

S = 512
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

# Night-hall shield background
d.rounded_rectangle([16, 16, S - 16, S - 16], radius=96, fill=(24, 14, 7, 255))
d.rounded_rectangle([16, 16, S - 16, S - 16], radius=96, outline=(212, 175, 105, 255), width=10)
d.rounded_rectangle([44, 44, S - 44, S - 44], radius=72, outline=(168, 127, 61, 160), width=4)

# Stars / floating dust
for x, y, r in [(96, 110, 7), (420, 96, 6), (448, 190, 5), (70, 210, 5),
                (150, 70, 5), (370, 140, 4), (110, 400, 5), (430, 400, 6)]:
    d.ellipse([x - r, y - r, x + r, y + r], fill=(240, 212, 154, 230))

# Book covers (emerald left, burgundy right)
d.polygon([(256, 190), (110, 150), (110, 380), (256, 420)], fill=(46, 107, 87, 255))
d.polygon([(256, 190), (402, 150), (402, 380), (256, 420)], fill=(110, 36, 52, 255))
# Gold pages
d.polygon([(256, 205), (132, 170), (132, 362), (256, 398)], fill=(243, 231, 207, 255))
d.polygon([(256, 205), (380, 170), (380, 362), (256, 398)], fill=(240, 220, 182, 255))
# Page lines
for i in range(5):
    y = 225 + i * 32
    d.line([(156, y - 8), (236, y + 6)], fill=(168, 127, 61, 200), width=7)
    d.line([(356, y - 8), (276, y + 6)], fill=(168, 127, 61, 200), width=7)
# Spine
d.line([(256, 198), (256, 405)], fill=(122, 85, 20, 255), width=10)

# Candle flame above the book
d.ellipse([232, 62, 280, 140], fill=(255, 190, 90, 255))
d.ellipse([244, 84, 268, 132], fill=(255, 236, 180, 255))
d.rectangle([246, 140, 266, 168], fill=(240, 212, 154, 255))

out = Path(__file__).resolve().parent.parent / "assets"
out.mkdir(exist_ok=True)
img.save(out / "icon.png")
for size in (256, 128, 64, 48, 32, 16):
    img.resize((size, size), Image.LANCZOS).save(out / f"icon-{size}.png")
img.save(out / "icon.ico",
         sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
print(f"wrote {out}/icon.png and icon.ico")
