#!/usr/bin/env python3
"""Build all favicon/logo assets for fengshuibalance.net from the master logo.

Source : <repo>/assets/brand/fengshui-balance-logo-2027.png  (2048x2048, transparent corners)
Outputs: assets/favicon.svg            - embedded 256px raster inside an <svg> wrapper (every existing
                                         <link rel="icon" href="assets/favicon.svg"> keeps working on all
                                         6,700+ pages without touching them)
         assets/favicon-32.png         - browser tab favicon (lossless)
         assets/favicon-192.png        - Android / PWA home-screen icon
         assets/apple-touch-icon.png   - iOS home screen (180px, opaque black - iOS ignores alpha)
         assets/logo-512.png           - schema.org Organization.logo (Google brand logo in search)
         assets/logo-2027.webp         - full-res header/OG logo for web use

Usage: python scripts/build-logo-assets.py
"""
import base64
import io
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets", "brand", "fengshui-balance-logo-2027.png")
OUT = os.path.join(ROOT, "assets")


def load():
    im = Image.open(SRC).convert("RGBA")
    # Trim transparent margins so the icon fills its box edge-to-edge
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    # Force square canvas (crop is already square for a round logo, but be safe)
    w, h = im.size
    s = max(w, h)
    canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    canvas.paste(im, ((s - w) // 2, (s - h) // 2), im)
    return canvas


def png_bytes(im, size):
    r = im.resize((size, size), Image.LANCZOS)
    buf = io.BytesIO()
    r.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def main():
    im = load()
    print("source ->", im.size)

    # --- SVG favicon with embedded raster (keeps the existing href valid everywhere)
    b64 = base64.b64encode(png_bytes(im, 256)).decode("ascii")
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" '
        'role="img" aria-label="Fengshui Balance 2027 logo">\n'
        f'  <image width="256" height="256" href="data:image/png;base64,{b64}"/>\n'
        "</svg>\n"
    )
    with open(os.path.join(OUT, "favicon.svg"), "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)

    # --- PNG favicons
    for size, name in ((32, "favicon-32.png"), (192, "favicon-192.png")):
        with open(os.path.join(OUT, name), "wb") as f:
            f.write(png_bytes(im, size))

    # --- Legacy /favicon.ico (browsers request it automatically; also used by older crawlers)
    im.save(os.path.join(OUT, "favicon.ico"), format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])

    # --- Apple touch icon: iOS composites transparent PNGs onto BLACK, so flatten onto
    #     a near-black square matching the logo's own background for a clean look.
    apple = im.resize((180, 180), Image.LANCZOS)
    bg = Image.new("RGBA", (180, 180), (8, 8, 8, 255))
    bg.paste(apple, (0, 0), apple)
    bg.convert("RGB").save(os.path.join(OUT, "apple-touch-icon.png"), "PNG", optimize=True)

    # --- Schema / knowledge-panel logo (Google wants >=112x112, square, white or light bg OK)
    logo = im.resize((512, 512), Image.LANCZOS)
    logo.save(os.path.join(OUT, "logo-512.png"), "PNG", optimize=True)

    # --- Full-res web logo (header / og:image / brand use)
    im.resize((1024, 1024), Image.LANCZOS).save(
        os.path.join(OUT, "logo-2027.webp"), "WEBP", quality=90, method=6
    )

    for name in ("favicon.svg", "favicon.ico", "favicon-32.png", "favicon-192.png",
                 "apple-touch-icon.png", "logo-512.png", "logo-2027.webp"):
        p = os.path.join(OUT, name)
        print(f"  {name:24s} {os.path.getsize(p):>8,d} bytes")


if __name__ == "__main__":
    main()
