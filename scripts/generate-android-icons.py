"""Rebuild Android launcher resources from the user's unchanged AppIco.png.

Run with Pillow installed. Optional --preview writes internal mask QA outside res.
No artwork generation, segmentation, rounding or branding is applied.
"""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "android/app/src/main/res"
DENSITIES = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}
BACKGROUND = "#FCEECE"


def generate(preview=None):
    source = Image.open(ROOT / "AppIco.png").convert("RGBA")
    if source.width != source.height:
        raise ValueError("Official artwork must be square")
    for density, scale in DENSITIES.items():
        directory = RES / f"mipmap-{density}"
        directory.mkdir(parents=True, exist_ok=True)
        source.resize((int(48 * scale),) * 2, Image.Resampling.LANCZOS).save(
            directory / "ic_launcher.png")
        canvas = Image.new("RGBA", (int(108 * scale),) * 2)
        artwork = source.resize((int(66 * scale),) * 2, Image.Resampling.LANCZOS)
        offset = (canvas.width - artwork.width) // 2
        canvas.alpha_composite(artwork, (offset, offset))
        canvas.save(directory / "ic_launcher_foreground.png")
    adaptive = RES / "mipmap-anydpi-v26"
    adaptive.mkdir(parents=True, exist_ok=True)
    (adaptive / "ic_launcher.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@color/ic_launcher_background" />\n'
        '    <foreground android:drawable="@mipmap/ic_launcher_foreground" />\n'
        '</adaptive-icon>\n', encoding="utf-8")
    (RES / "values/ic_launcher_colors.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n'
        f'    <color name="ic_launcher_background">{BACKGROUND}</color>\n'
        '</resources>\n', encoding="utf-8")
    if preview:
        sheet = Image.new("RGB", (720, 300), "white")
        draw = ImageDraw.Draw(sheet)
        for pos, shape in enumerate(["circle", "rounded square", "square"]):
            tile = Image.new("RGBA", (216, 216), BACKGROUND)
            art = source.resize((198, 198), Image.Resampling.LANCZOS)
            tile.alpha_composite(art, (9, 9))
            mask = Image.new("L", tile.size)
            painter = ImageDraw.Draw(mask)
            if shape == "circle":
                painter.ellipse((0, 0, 215, 215), fill=255)
            elif shape == "rounded square":
                painter.rounded_rectangle((0, 0, 215, 215), radius=45, fill=255)
            else:
                painter.rectangle((0, 0, 215, 215), fill=255)
            sheet.paste(tile, (pos * 240 + 12, 35), mask)
            draw.text((pos * 240 + 12, 12), shape, fill="black")
        sheet.save(preview)
    print("Generated five legacy densities and five 108dp adaptive foregrounds")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path)
    args = parser.parse_args()
    generate(args.preview)
