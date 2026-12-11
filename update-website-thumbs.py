#!/usr/bin/env python3
"""Capture and update website preview thumbnails from a JSON list of sites.

Uses headless Chrome to screenshot the public sites, then crops and resizes the
captures to portrait WebP files. The list is a JSON array of objects with `id`,
`url`, and optional `capture` options (`{"reduce_motion": true}` freezes CSS
and SMIL animations so the preview shows a still frame).

Usage:
  python3 _shared/update-website-thumbs.py                 # all sites
  python3 _shared/update-website-thumbs.py [name ...]      # only these
  python3 _shared/update-website-thumbs.py --sites content/web.json \
      --out static/images/websites --size 480x720

Set CHROME=/path/to/chrome to override the browser location.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "google-chrome",
    "chromium",
    "chromium-browser",
]


def parse_size(value: str) -> tuple[int, int]:
    match = value.lower().replace(" ", "").split("x")
    if len(match) != 2 or not all(part.isdigit() and int(part) > 0 for part in match):
        raise argparse.ArgumentTypeError("expected WIDTHxHEIGHT, e.g. 480x720")
    return int(match[0]), int(match[1])


def find_chrome() -> str:
    override = os.environ.get("CHROME")
    if override:
        return override

    for candidate in CHROME_CANDIDATES:
        found = shutil.which(candidate)
        if found:
            return found
        if Path(candidate).exists():
            return candidate

    raise SystemExit("Chrome not found. Set CHROME=/path/to/chrome")


def load_sites(path: Path) -> list[tuple[str, str, dict]]:
    if not path.is_file():
        raise SystemExit(f"missing site list: {path}")
    try:
        sites = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise SystemExit(f"invalid JSON in {path}: {error}") from error
    if not isinstance(sites, list):
        raise SystemExit(f"{path} must contain an array of site objects")

    entries = []
    for site in sites:
        if not isinstance(site, dict) or "id" not in site or "url" not in site:
            raise SystemExit(f"{path}: every entry needs an id and a url")
        entries.append((site["id"], site["url"], site.get("capture", {})))
    return entries


def capture(chrome, url, name, tmp_dir, out_dir, size, options=None):
    options = options or {}
    screenshot = tmp_dir / f"{name}.png"
    command = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--no-first-run",
        "--no-default-browser-check",
        f"--user-data-dir={tmp_dir / ('profile-' + name)}",
        "--window-size=600,900",
        "--virtual-time-budget=15000",
    ]
    if options.get("reduce_motion"):
        # Freezes CSS and SMIL animations, so the preview shows the site's
        # still frame instead of whatever moment the screenshot lands on.
        command.append("--force-prefers-reduced-motion")
    command += [f"--screenshot={screenshot}", url]
    subprocess.run(
        command,
        check=True,
        timeout=60,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    image = Image.open(screenshot).convert("RGB")
    image = ImageOps.fit(
        image,
        size,
        method=Image.LANCZOS,
        centering=(0.5, 0.0),
    )

    destination = out_dir / f"{name}.webp"
    image.save(destination, "WEBP", quality=80, method=6)
    print(f"  ✓ {destination}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Capture website preview thumbnails with headless Chrome."
    )
    parser.add_argument(
        "--sites",
        type=Path,
        default=Path("content/web.json"),
        metavar="FILE",
        help="JSON list of sites (default: content/web.json)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("static/images/websites"),
        metavar="DIR",
        help="output directory (default: static/images/websites)",
    )
    parser.add_argument(
        "--size",
        type=parse_size,
        default=(480, 720),
        metavar="WIDTHxHEIGHT",
        help="thumbnail size (default: 480x720)",
    )
    parser.add_argument("names", nargs="*", help="only these site ids")
    args = parser.parse_args()

    sites = load_sites(args.sites)
    args.out.mkdir(parents=True, exist_ok=True)
    chrome = find_chrome()
    requested = set(args.names)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)

        for name, url, options in sites:
            if requested and name not in requested:
                continue
            capture(chrome, url, name, tmp_dir, args.out, args.size, options)

    print("Website thumbnails updated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
