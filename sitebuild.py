"""Small build helpers shared by the site build scripts.

Sites keep their own `scripts/build.py` for page structure, feeds, sitemaps and
data-driven sections; this module holds the steps that every builder otherwise
copies:

    sync_static          recreate dist/ as a clean copy of static/
    generator_comment    the "generated, edit the sources" banner
    rewrite_site_url     point absolute URLs at the address a build is served from

Import it the same way as `content`:

    sys.path.insert(0, str(ROOT / "_shared"))
    import sitebuild
"""

from __future__ import annotations

import shutil
from pathlib import Path


def sync_static(
    static: Path, out: Path, ignore: tuple[str, ...] = (".DS_Store",)
) -> int:
    """Recreate out/ as a clean copy of static/ and return the file count.

    Rebuilding from scratch means files deleted in static/ also disappear from
    out/ — and therefore from the server, since the mirror uses --delete.
    """
    if not static.is_dir():
        raise SystemExit(f"Missing asset directory: {static}")
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(static, out, ignore=shutil.ignore_patterns(*ignore))
    return sum(1 for path in out.rglob("*") if path.is_file())


def generator_comment(sources: str, builder: str = "scripts/build.py") -> str:
    """The first two lines of a generated page: doctype plus a note.

    `sources` names the files the page was built from, for example
    "template.html and content.md".
    """
    return (
        "<!doctype html>\n"
        f"<!-- Generated from {sources} by {builder}"
        " — edit those files, not this one. -->"
    )


def rewrite_site_url(path: Path, site_url: str, default_url: str) -> None:
    """Point the page's absolute URLs at where it is actually served.

    The sources keep the site's permanent address, so the default build is the
    published one; pass another `site_url` to build for a preview host.
    """
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace(default_url, site_url), encoding="utf-8")
