"""Assemble the frames of ``readme_demo_frames.py`` into an animated GIF with a caption bar (Pillow only).

    python3 scripts/readme_demo_gif.py FRAMES_DIR OUTPUT.gif [width]

``FRAMES_DIR`` holds ``frames.json`` (a list of ``{"file", "caption", "seconds"}``) and the PNG files. The frames are scaled to ``width`` pixels
(1100 by default), a caption is written under each, and the colours are reduced to 256 per frame (a dark interface compresses well).
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

FONTS = ("/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/SFNS.ttf", "/Library/Fonts/Arial.ttf", "DejaVuSans.ttf")
BAR = (24, 26, 30)
INK = (235, 238, 242)


def font(size):
    for path in FONTS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main(directory, output, width=1100):
    frames = json.load(open(os.path.join(directory, "frames.json")))
    images, durations = [], []
    caption_font = None
    for entry in frames:
        image = Image.open(os.path.join(directory, entry["file"])).convert("RGB")
        height = round(image.height * width / image.width)
        image = image.resize((width, height), Image.LANCZOS)
        if caption_font is None:
            caption_font = font(max(14, width // 55))
        bar = round(caption_font.size * 2.4)
        canvas = Image.new("RGB", (width, height + bar), BAR)
        canvas.paste(image, (0, 0))
        draw = ImageDraw.Draw(canvas)
        draw.text((round(bar * 0.4), height + (bar - caption_font.size) // 2 - 2), entry["caption"], font=caption_font, fill=INK)
        images.append(canvas)
        durations.append(max(40, int(entry["seconds"] * 1000)))
    # a palette per frame, built for coverage: the handles are small saturated dots in a dark interface, median cut drops them
    quantized = [frame.quantize(colors=256, method=Image.MAXCOVERAGE, dither=Image.NONE) for frame in images]
    quantized[0].save(output, save_all=True, append_images=quantized[1:], duration=durations, loop=0, optimize=True, disposal=1)
    print("%s: %d frames, %.1f s, %.1f MB, %dx%d" % (output, len(quantized), sum(durations) / 1000.0, os.path.getsize(output) / 1e6, images[0].width, images[0].height))


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1100)
