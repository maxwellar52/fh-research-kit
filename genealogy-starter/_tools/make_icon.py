#!/usr/bin/env python3
"""make_icon.py — draw the FH Research Builder app icon: a pedigree chart (you, parents,
grandparents) on a green rounded square. The green is #85B940, the green of the FamilySearch
logo on familysearch.org; "you" is orange, as in the user guides.

    python3 make_icon.py

Writes _tools/icons/fh_app.png (1024 px), fh_app_48.png (the window heading),
fh_app.ico (Windows) and, on a Mac, fh_app.icns.
Needs Pillow (python3 -m pip install pillow) only to remake the icon; build_app.py uses the
finished files, so users who just build the app don't need it.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent / "icons"
S = 4                      # draw 4x larger, then shrink, for smooth edges
N = 1024 * S
GREEN = (0x85, 0xB9, 0x40)   # #85B940, the FamilySearch logo green
ORANGE, WHITE, PALE = (230, 126, 52), (255, 255, 255), (255, 255, 255)


def px(v):
    return int(v * S)


def draw():
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    # a solid green tile, on the standard Mac icon grid (824 px of 1024)
    shade = Image.new("RGBA", (N, N), GREEN + (255,))
    mask = Image.new("L", (N, N), 0)
    ImageDraw.Draw(mask).rounded_rectangle([px(100), px(100), px(924), px(924)], radius=px(185), fill=255)
    img.paste(shade, (0, 0), mask)

    d = ImageDraw.Draw(img)
    me, parents = (512, 735), [(318, 515), (706, 515)]
    grands = [(222, 300), (414, 300), (610, 300), (802, 300)]
    w = px(20)

    def elbow(child, a, b, y_mid):   # child up to a bar, bar across to both parents, up to each
        cx, cy = child
        d.line([(px(cx), px(cy)), (px(cx), px(y_mid))], fill=PALE, width=w)
        d.line([(px(a[0]), px(y_mid)), (px(b[0]), px(y_mid))], fill=PALE, width=w)
        for p in (a, b):
            d.line([(px(p[0]), px(y_mid)), (px(p[0]), px(p[1]))], fill=PALE, width=w)
        for x in (a[0], b[0]):       # round the bar's corners
            d.ellipse([px(x) - w // 2, px(y_mid) - w // 2, px(x) + w // 2, px(y_mid) + w // 2], fill=PALE)

    elbow(me, *parents, 625)
    elbow(parents[0], grands[0], grands[1], 405)
    elbow(parents[1], grands[2], grands[3], 405)

    def node(c, r, fill, ring=None):
        x, y = px(c[0]), px(c[1])
        if ring:
            d.ellipse([x - px(r + 14), y - px(r + 14), x + px(r + 14), y + px(r + 14)], fill=ring)
        d.ellipse([x - px(r), y - px(r), x + px(r), y + px(r)], fill=fill)

    for g in grands:
        node(g, 46, WHITE)
    for p in parents:
        node(p, 56, WHITE)
    node(me, 70, ORANGE, ring=WHITE)
    return img.resize((1024, 1024), Image.LANCZOS)


def main():
    OUT.mkdir(exist_ok=True)
    icon = draw()
    icon.save(OUT / "fh_app.png")
    icon.resize((48, 48), Image.LANCZOS).save(OUT / "fh_app_48.png")   # for the heading inside the app window
    icon.save(OUT / "fh_app.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("saved", OUT / "fh_app.png", "and fh_app.ico")
    if sys.platform == "darwin" and shutil.which("iconutil"):
        with tempfile.TemporaryDirectory() as td:
            iconset = Path(td) / "fh_app.iconset"
            iconset.mkdir()
            for size in (16, 32, 128, 256, 512):
                icon.resize((size, size), Image.LANCZOS).save(iconset / f"icon_{size}x{size}.png")
                icon.resize((size * 2, size * 2), Image.LANCZOS).save(iconset / f"icon_{size}x{size}@2x.png")
            subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(OUT / "fh_app.icns")], check=True)
        print("saved", OUT / "fh_app.icns")


if __name__ == "__main__":
    main()
