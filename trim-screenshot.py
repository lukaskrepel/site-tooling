#!/usr/bin/env python3
"""Crop the transparent drop shadow from macOS window screenshots.

A window capture includes a soft, low-alpha shadow around the window. This
trims to the opaque window bounds so the image sits flush in a card. Rounded
corners stay transparent and are clipped by the card's border radius.

Usage:
  python3 _shared/trim-screenshot.py INPUT [OUTPUT]
  python3 _shared/trim-screenshot.py https://example.com/shot.png out.png

INPUT may be a local path or an http(s) URL. If OUTPUT is omitted the trimmed
image replaces INPUT. The output is always a PNG with its alpha channel.
"""

from __future__ import annotations

import argparse
import sys
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen

from PIL import Image


def load_image(source: str) -> Image.Image:
    if source.startswith(("http://", "https://")):
        with urlopen(source, timeout=60) as response:
            image = Image.open(BytesIO(response.read()))
            image.load()
            return image
    return Image.open(source)


def trim_shadow(image: Image.Image) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Crop to the opaque window, leaving the soft shadow behind."""
    if image.mode not in ("RGBA", "LA"):
        if "A" in image.getbands() or "transparency" in image.info:
            image = image.convert("RGBA")
        else:
            raise SystemExit("input has no alpha channel; no window shadow to trim")

    alpha = image.getchannel("A")
    max_alpha = alpha.getextrema()[1]
    if not max_alpha:
        raise SystemExit("input is fully transparent")

    # The window is near-opaque; the shadow is a soft gradient well below it.
    threshold = max(1, int(max_alpha * 0.9))
    mask = alpha.point(lambda value: 255 if value >= threshold else 0)
    box = mask.getbbox()
    if box is None:
        raise SystemExit("could not find the opaque window")

    return image.crop(box), box


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Trim the transparent drop shadow from a window screenshot."
    )
    parser.add_argument("input", help="source image path or http(s) URL")
    parser.add_argument(
        "output",
        nargs="?",
        help="destination PNG path (default: replace the input file)",
    )
    args = parser.parse_args()

    if args.output is None and args.input.startswith(("http://", "https://")):
        print(
            "error: an output path is required when reading from a URL", file=sys.stderr
        )
        return 2

    image = load_image(args.input)
    original_size = image.size
    trimmed, box = trim_shadow(image)

    destination = Path(args.output) if args.output else Path(args.input)
    destination.parent.mkdir(parents=True, exist_ok=True)
    trimmed.save(destination, "PNG", optimize=True)

    print(f"{args.input} {original_size[0]}x{original_size[1]} -> {destination}")
    print(f"  crop {box} → {trimmed.size[0]}x{trimmed.size[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
