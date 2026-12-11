#!/usr/bin/env python3
"""Composite app screenshots into a phone border and export WebP files.

Keep raw captures in a source folder such as `source/app-screenshots/<app>/`
and write the composited files into the published images folder, for example
`static/images/apps/<app>/` or `images/apps/<app>/`:

    appshots.py --out static/images/apps/my-app \
        source/app-screenshots/my-app/*.png

By default it uses the latest frame, `iphone-18-pro-black-landscape.png` in
`borders/`. `--border` picks another frame by name (for example
`--border iphone-16`) or by path. The screen window is detected from the
frame's transparent cutout; `--window x1,y1,x2,y2` overrides it. Run
`--list-borders` to see the frames and their windows.

`--expect-size WIDTHxHEIGHT` fails the run when a capture does not have that
exact size, which catches a screenshot harness that changed resolution.

Files are named after the input stems, so keep the input names meaningful
(`insects.png`, `bones.png`, `menu.png`).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# The latest device frame is the default; the generic phone-border.png is
# available as `--border phone-border`.
BORDERS_DIR = Path(__file__).resolve().parent / "borders"
DEFAULT_BORDER = BORDERS_DIR / "iphone-18-pro-black-landscape.png"

try:
    from PIL import Image, ImageChops, ImageDraw, ImageOps
except ImportError:
    print(
        "Pillow is required: python3 -m pip install -r requirements.txt",
        file=sys.stderr,
    )
    raise SystemExit(1)


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def resolve_border(value: str) -> Path:
    """Resolve a border path or a name from the borders/ folder."""
    path = Path(value)
    if path.is_file():
        return path

    # A bare filename that lives in the borders/ folder.
    in_borders = BORDERS_DIR / path.name
    if in_borders.is_file():
        return in_borders

    slug = slugify(value)
    if slug == "default":
        return DEFAULT_BORDER

    available = sorted(BORDERS_DIR.glob("*.png"))
    exact = BORDERS_DIR / f"{slug}.png"
    if slug and exact.is_file():
        return exact
    matches = [p for p in available if slug and slug in slugify(p.stem)]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        names = ", ".join(p.stem for p in matches)
        raise SystemExit(f"--border {value!r} is ambiguous: {names}")

    names = ", ".join(p.stem for p in available) or "none"
    raise SystemExit(f"--border {value!r} not found. Available borders: {names}")


def analyze_border(
    border: Image.Image,
) -> tuple[tuple[int, int, int, int], Image.Image]:
    """Find the screen cutout and the device silhouette.

    Returns the screen window (x1,y1,x2,y2) and a full-size mask that is 0 in
    the transparent surround outside the device and 255 elsewhere. Clipping a
    rectangular capture to that mask keeps its square corners from poking out
    past the rounded frame.
    """
    transparent = border.getchannel("A").point(lambda v: 255 if v == 0 else 0)
    interior = transparent.copy()
    w, h = interior.size
    seeds = [
        (0, 0),
        (w - 1, 0),
        (0, h - 1),
        (w - 1, h - 1),
        (w // 2, 0),
        (w // 2, h - 1),
        (0, h // 2),
        (w - 1, h // 2),
    ]
    for seed in seeds:
        if interior.getpixel(seed) == 255:
            ImageDraw.floodfill(interior, seed, 0)
    window = interior.getbbox()
    if window is None:
        raise SystemExit("could not find a transparent screen window in the border")
    exterior = ImageChops.subtract(transparent, interior)
    silhouette = ImageChops.invert(exterior)
    return window, silhouette


def detect_window(border: Image.Image) -> tuple[int, int, int, int]:
    return analyze_border(border)[0]


def parse_window(value: str) -> tuple[int, int, int, int]:
    parts = value.split(",")
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("expected x1,y1,x2,y2")
    try:
        x1, y1, x2, y2 = (int(part) for part in parts)
    except ValueError:
        raise argparse.ArgumentTypeError("window values must be integers")
    if x1 < 0 or y1 < 0 or x1 >= x2 or y1 >= y2:
        raise argparse.ArgumentTypeError("expected x1 < x2 and y1 < y2")
    return x1, y1, x2, y2


def parse_size(value: str) -> tuple[int, int]:
    match = re.fullmatch(r"(\d+)\s*[x×]\s*(\d+)", value.strip())
    if not match:
        raise argparse.ArgumentTypeError("expected WIDTHxHEIGHT, e.g. 2622x1206")
    width, height = (int(part) for part in match.groups())
    if width <= 0 or height <= 0:
        raise argparse.ArgumentTypeError("sizes must be positive")
    return width, height


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Composite screenshots into a phone border and export WebP."
    )
    parser.add_argument(
        "--border",
        help="phone border name from borders/ or a PNG path "
        "(default: iphone-18-pro-black-landscape)",
    )
    parser.add_argument(
        "--window",
        type=parse_window,
        help="screen rectangle inside the border: x1,y1,x2,y2 "
        "(default: detected from the frame)",
    )
    parser.add_argument(
        "--list-borders",
        action="store_true",
        help="list the borders in borders/ with their screen windows and exit",
    )
    parser.add_argument(
        "--expect-size",
        type=parse_size,
        metavar="WIDTHxHEIGHT",
        help="fail unless every capture has exactly this size",
    )
    parser.add_argument("--out", help="output directory")
    parser.add_argument(
        "--width", type=int, default=1200, help="output width (default: 1200)"
    )
    parser.add_argument(
        "--quality", type=int, default=86, help="WebP quality (default: 86)"
    )
    parser.add_argument(
        "--fit",
        choices=("cover", "contain"),
        default="cover",
        help="how to fit a screenshot into the window (default: cover)",
    )
    parser.add_argument("--prefix", default="", help="prefix for output filenames")
    parser.add_argument("shots", nargs="*", help="raw screenshot files")
    args = parser.parse_args()

    if args.list_borders:
        for path in sorted(BORDERS_DIR.glob("*.png")):
            with Image.open(path) as opened:
                frame = opened.convert("RGBA")
                window = detect_window(frame)
                width, height = frame.size
            print(
                f"{path.stem:34} {width}×{height}  window={','.join(map(str, window))}"
            )
        return 0

    if not args.shots:
        parser.error("provide at least one screenshot, or use --list-borders")

    if not args.out:
        parser.error("--out is required")

    border_path = resolve_border(args.border) if args.border else DEFAULT_BORDER
    border = Image.open(border_path).convert("RGBA")
    detected_window, shot_mask = analyze_border(border)
    window = args.window if args.window is not None else detected_window
    x1, y1, x2, y2 = window
    shot_mask = shot_mask.crop(window)
    print(
        f"Border: {border_path.name} ({border.width}×{border.height}), "
        f"screen {x1},{y1},{x2},{y2}"
    )
    if x2 > border.width or y2 > border.height:
        parser.error(
            f"window {x1},{y1},{x2},{y2} is outside the "
            f"{border.width}x{border.height} border"
        )

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    win_w, win_h = x2 - x1, y2 - y1
    for shot_path in args.shots:
        shot = Image.open(shot_path)
        if args.expect_size is not None and shot.size != args.expect_size:
            expected = "x".join(map(str, args.expect_size))
            actual = "x".join(map(str, shot.size))
            raise SystemExit(f"{shot_path} is {actual}, expected {expected}")
        shot = shot.convert("RGBA")

        if args.fit == "contain":
            fitted = ImageOps.contain(shot, (win_w, win_h), Image.Resampling.LANCZOS)
            layer = Image.new("RGBA", (win_w, win_h), (0, 0, 0, 255))
            layer.alpha_composite(
                fitted, ((win_w - fitted.width) // 2, (win_h - fitted.height) // 2)
            )
        else:
            layer = ImageOps.fit(shot, (win_w, win_h), Image.Resampling.LANCZOS)

        # Clear the capture's square corners where they fall outside the
        # device silhouette, then draw the frame over it so its rounded cutout
        # masks the rest.
        layer.putalpha(ImageChops.multiply(layer.getchannel("A"), shot_mask))

        # Place the capture first and the frame over it, so the frame's bezel
        # masks the screenshot's square corners at the rounded screen cutout.
        composed = Image.new("RGBA", border.size, (0, 0, 0, 0))
        composed.alpha_composite(layer, (x1, y1))
        composed.alpha_composite(border)

        if args.width > 0 and composed.width != args.width:
            height = round(composed.height * args.width / composed.width)
            composed = composed.resize((args.width, height), Image.Resampling.LANCZOS)

        out_path = out_dir / f"{args.prefix}{Path(shot_path).stem}.webp"
        composed.save(out_path, "WEBP", quality=args.quality, method=6)
        print(
            f"✓ {out_path} "
            f"({composed.width}×{composed.height}, {out_path.stat().st_size // 1024} KB)"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
