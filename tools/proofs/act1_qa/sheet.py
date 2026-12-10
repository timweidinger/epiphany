"""Contact sheet: python3 tools/proofs/act1_qa/sheet.py out.png cols cellw img1 img2 ...  (labels each cell with its file stem)"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw
out, cols, cw = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
import os
crop = os.environ.get("CROP")
ims = [(Path(p).stem, Image.open(p).convert("RGB")) for p in sys.argv[4:]]
if crop:
    box = tuple(int(v) for v in crop.split(","))
    ims = [(n, im.crop(box)) for n, im in ims]
ch = max(int(im.height * cw / im.width) for _, im in ims)
rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGB", (cols * cw, rows * ch), (20, 20, 20))
d = ImageDraw.Draw(sheet)
for i, (name, im) in enumerate(ims):
    im = im.resize((cw, int(im.height * cw / im.width)), Image.LANCZOS)
    x, y = (i % cols) * cw, (i // cols) * ch
    sheet.paste(im, (x, y))
    d.rectangle([x, y + ch - 14, x + 7 * len(name) + 6, y + ch], fill=(0, 0, 0))
    d.text((x + 3, y + ch - 13), name, fill=(255, 255, 0))
sheet.save(out)
