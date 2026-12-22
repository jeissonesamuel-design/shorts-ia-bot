# Contact sheet of test frames:  python3 scripts/contact.py <dir> [cols=8] -> /tmp/contact.jpg   (then look at it)
import sys, os
from PIL import Image, ImageDraw
d = sys.argv[1]; cols = int(sys.argv[2]) if len(sys.argv) > 2 else 8
fs = sorted(f for f in os.listdir(d) if f.endswith(".jpg")); w, h = 135, 240; rows = (len(fs) + cols - 1) // cols
S = Image.new("RGB", (cols * w, rows * (h + 14)), "white"); dr = ImageDraw.Draw(S)
for i, f in enumerate(fs):
    x, y = (i % cols) * w, (i // cols) * (h + 14); S.paste(Image.open(os.path.join(d, f)).resize((w, h)), (x, y + 14)); dr.text((x + 3, y + 1), f, fill="black")
S.save("/tmp/contact.jpg", quality=85); print("/tmp/contact.jpg", len(fs), "frames")
