# site-tooling

Shared deployment tooling for static sites. It mirrors a build directory to an
FTP or SFTP host with `lftp`.

- `deploy.sh` — loads `.env`, validates credentials, normalises permissions and
  mirrors a build directory.
- `action.yml` — GitHub composite action that runs the same script in CI.
- `deploy-all.sh` — pulls every site checked out next to this repository and
  deploys the ones that changed.
- `runs.sh` — prints recent Actions runs for a configured set of repositories.
- `sync.sh` — refreshes the vendored `_shared/` copies in local checkouts.
- `update.sh` — builds a site and prints the preview command; each site keeps a
  one-line `update.sh` that executes it.
- `serve.sh` — serves a build directory for local preview.
- `cache-bust.py` — appends content hashes to local asset URLs in a build directory.
- `content.py` — the shared `[LABEL:]` content grammar and inline Markdown for
  the site build scripts.
- `mdpage.py` — renders Markdown files as one HTML page each.
- `pagebuild.py` — builds `dist/index.html` from `template.html`,
  `content/content.md` and `static/` for sites without extra build steps.
- `sitebuild.py` — the build steps every site script otherwise copies: sync
  `static/` to `dist/`, the generated-page comment, and URL rewriting.
- `build.sh` — the default build pipeline (`pagebuild.py` plus cache busting)
  for sites without extra steps; their `scripts/build.sh` executes it.
- `lazy-load.py` — adds `loading="lazy"` to images in built pages.
- `media.py` — converts media into published output from a `media.json` manifest.
- `appshots.py` — composites raw screenshots into a phone border (defaulting
  to the latest frame in `borders/`) and writes WebP files.
- `favicons.py` — generates a favicon and app-icon set from one source image.
- `ogimage.py` — generates a 1200×630 social share image from a logo or still.
- `trim-screenshot.py` — crops the drop shadow from a macOS window capture.
- `update-website-thumbs.py` — headless-Chrome website preview thumbnails from a
  JSON list of sites.

See [ASSETS.md](ASSETS.md) for the source files each site needs, with sizes
and formats.

## New site

A site is a build script, a `static/` tree, its content files, and — when it
publishes images — a `media.json`. The media policy is data; the engine is
shared.

1. Start from a site with the same deployment target and copy its
   `scripts/build.py`, `scripts/build.sh`, `update.sh`, and `deploy.sh`.
   A site whose build is only placeholders does not need `scripts/build.py`:
   call `_shared/pagebuild.py` from `scripts/build.sh` instead. Put the copy in
   `content/` and any page bundles in `content/pages/`.
2. Vendor the tooling:

   ```bash
   git subtree add --prefix _shared \
     https://github.com/lukaskrepel/site-tooling.git main --squash
   ```

   Add the checkout to `SITE_DIRS` in `site-tooling/.sync.env` so `sync.sh`
   can refresh it later.

3. Add a `.gitignore` covering `.env`, `dist/`, `.cache/`, `__pycache__/`,
   `.DS_Store`, and any source masters too large for git.
4. If the site converts media, install Pillow once
   (`python3 -m pip install -r _shared/requirements.txt`) and add
   `media.json` at the repository root. Copy the pattern below that matches
   where the published files live:
   - **A — `source/` → committed `static/`**: originals in `source/`, the
     converted PNG/JPG/WebP files committed in `static/`. Run
     `python3 _shared/media.py` yourself and commit the result; CI only builds
     the pages. (lukaskrepel.nl, jillestheintern.com)
   - **B — rasters → generated `dist/`**: sources stay in `static/` (or
     `source/`), and `media.py` writes derivatives into `dist/` during
     `scripts/build.sh`. `dist/` is never committed; CI installs Pillow and
     runs the same build script. (frameorder.nl)
5. Icons and sharing: add a `favicon` job and a `share` job to `media.json`.
   There is no per-site icons script; keep the artwork in `source/` (or in
   `static/images/` when it is a logo that is already published).
6. Build and preview with `./update.sh` and `_shared/serve.sh dist`; deploy
   with `./deploy.sh` or the CI action.
7. For pattern A, `python3 _shared/media.py --force` followed by `git status`
   must be clean. That is how you know the manifest reproduces what is
   published.

Sites do not add their own image or video converter. If a treatment is
missing, add a manifest key (or job type) to `_shared/media.py`, keep the
existing flags working, and document it here.

## Configuration

Credentials are read from the environment or from `.env` in the current working
directory.

FTP:

```dotenv
FTP_HOST=ftp.example.com
FTP_USER=deploy
FTP_PASS=secret
FTP_PATH=/public_html
```

SFTP (port defaults to 22):

```dotenv
SFTP_HOST=sftp.example.com
SFTP_USER=deploy
SFTP_PASS=secret
SFTP_PATH=/var/www/example
```

Protocol is inferred from which variables are set: `SFTP_HOST` selects SFTP and
`FTP_HOST` selects FTP. Set `DEPLOY_PROTOCOL` or pass `--protocol` to override.

## Local usage

```bash
_shared/deploy.sh dist
_shared/deploy.sh public --protocol ftp
_shared/deploy.sh dist --lftp-option 'set net:timeout 30'
_shared/deploy.sh dist --exclude 'share/'   # leave remote share/ alone
_shared/deploy.sh dist --dry-run
```

Start with `--dry-run` to print the resolved configuration and the `lftp`
commands without uploading anything.

The mirror compares file sizes because FTP timestamps are unreliable, then
re-uploads HTML, CSS, JS, and other small text assets on every deploy so an
edit that keeps the same byte length is not skipped. Media files are only
uploaded when their size changes.

## Preview

`serve.sh` serves a build directory on `http://localhost:8000`:

```bash
_shared/serve.sh dist
_shared/serve.sh dist 8080
PORT=8080 _shared/serve.sh dist
```

## Simple page builds

A site whose build is just placeholders plus content does not need a
`scripts/build.py`. `pagebuild.py` copies `static/` to `dist/` and fills the
`{{placeholders}}` in `template.html` from `content/content.md`:

```bash
python3 _shared/pagebuild.py
```

The defaults are `template.html`, `content/content.md`, `static/`, and `dist`;
every path can be overridden. A site can also run `_shared/build.sh`, which does
the same and then adds cache-busting hashes, so its `scripts/build.sh` is a
single exec. A site with more build steps (language variants, feeds, data-driven
sections) keeps its own `scripts/build.py` and imports `content.py` for the
`[LABEL:]` grammar, inline Markdown, and bilingual splitting instead of copying
that code, and `sitebuild.py` for `sync_static`, the generator comment, and
`rewrite_site_url`. cartoon-box.com and jillestheintern.com use `pagebuild.py`
directly; clubbaboo.com, frameorder.nl, lukaskrepel.nl, patrickschoenmaker.com,
pianoto.nl and scripple.nl import `content.py`.

## Where content lives

Every site keeps hand-edited material in one place, so a writer can change copy
without touching the build:

- `content/` — the page copy (`content.md`, and `features.md`, `faq.md`,
  `learn.md` where a site has them) plus hand-edited data such as `videos.json`,
  `selection.txt`, `portfolio.json` and the per-section JSON in lukaskrepel.nl.
- `content/pages/<name>/` — a page bundle served at `/<name>/`: its Markdown
  files plus the `_page.html` shell that `mdpage.py` wraps them in.
- `licenses/` — plain third-party notice text, often copied from the app repo.
- `source/` — binary or generated build inputs (images, videos, MIDI, glyph
  tables). Not copy: a writer normally leaves these alone.

The layout (`template.html`), the media policy (`media.json`), and the scripts
stay at the repository root.

The grammar itself is one small format: `[LABEL: name]` blocks, `>` paragraphs,
`- ` lists, `**bold**`, `*italic*`, `__bold__`, `_italic_`, and `[links](url)`.
Bilingual sites split each block with `### nl` / `### en` headings and pass
their own block renderer.

## Language auto-detection

For a site with a Dutch root and an English `/en/` page, add this to the
template `<head>` (before the stylesheets) to send first-time English visitors
to `/en/` without cookies:

```html
<script>
  (function () {
    var root = document.documentElement;
    if (root.lang !== "nl") return;

    // Never redirect crawlers or link previews.
    if (/bot|crawl|spider|slurp|preview/i.test(navigator.userAgent)) return;
    // Allow a manual override from the URL.
    if (/[?&]lang=nl(?:&|$)/.test(location.search)) return;

    var preferred = null;
    try {
      preferred = localStorage.getItem("lang");
    } catch (error) {}

    if (!preferred) {
      var languages = navigator.languages || [navigator.language || ""];
      var primary = String(languages[0] || "").toLowerCase();
      preferred = primary.indexOf("en") === 0 ? "en" : "nl";
    }

    if (preferred === "en") location.replace("en/");
  })();
</script>
```

Remember an explicit choice when a visitor clicks a language link, so the
redirect respects it later:

```js
document.querySelectorAll(".lang-option").forEach((link) => {
  link.addEventListener("click", () => {
    const lang = link.getAttribute("hreflang");
    if (lang !== "nl" && lang !== "en") return;
    try {
      localStorage.setItem("lang", lang);
    } catch (error) {}
  });
});
```

The storage key is functional (a user-requested language preference), not
tracking, so no cookie consent banner is needed. Crawlers are never redirected;
`/?lang=nl` forces Dutch for local previews or direct links.

## Cache busting

`cache-bust.py` appends `?v=<content-hash>` to local CSS, JS, image, and font
URLs in a build directory. It handles `href`, `src`, `poster`, asset `data-*`
attributes, and `srcset` in HTML, `url(...)` references in CSS, and icon paths
in `.webmanifest` files. Run it after the build, before deploying:

```bash
python3 _shared/cache-bust.py dist
```

The default directory is `dist`. Unchanged files keep their URL and their cache;
changed files get a new URL. Serve HTML with `Cache-Control: no-cache` so
browsers pick up new asset URLs immediately.

## Lazy loading

`lazy-load.py` adds `loading="lazy"` to `<img>` tags in built pages. Tags that
contain a `--skip` token stay eager, which is how above-the-fold artwork and
images inside a player are kept out of the pass:

```bash
python3 _shared/lazy-load.py dist/index.html dist/en/index.html \
  --skip 'id="hero"' --skip 'class="tv-image"'
```

## Markdown pages

`mdpage.py` renders one HTML page per Markdown file, for simple pages such as
privacy policies or app terms. Every `<name>.md` becomes
`<out>/<name>/index.html`, so `content/pages/privacy/club-baboo-puzzles.md` is
served at `/privacy/club-baboo-puzzles/`:

```bash
python3 _shared/mdpage.py content/pages/privacy --out dist/privacy \
  --template content/pages/privacy/_page.html \
  --stylesheet ../../styles.css --clean
```

The page shell stays in the site as a template with `{title}`, `{body}`, and
`{stylesheet}` placeholders; without `--template` a minimal page is used. The
dialect is small on purpose: `#`/`##` headings (rendered one level deeper),
`**bold**`, `*italic*`, `[links](url)`, and `- ` lists. Blank lines separate
paragraphs, and single newlines inside a paragraph become `<br>`. `--clean`
deletes the output directory first, so removing a Markdown file removes its
page too.

## Media conversion

`media.py` converts a site's source media into published output according to a
`media.json` manifest at the repository root. The manifest is the policy — which
files, sizes, formats, renames, and video commands — so a site never keeps a
converter script of its own. Run it from the site root; the default manifest is
`media.json` there.

```bash
python3 _shared/media.py            # remake whatever is out of date
python3 _shared/media.py --force    # remake everything
python3 _shared/media.py --videos   # also run video jobs (skipped by default)
python3 _shared/media.py --dry-run  # print the plan without writing
```

Every job has a `src` and an `out`. With a directory `src`, relative paths are
mirrored into the output directory (`source/images/thumbnails/a.png` →
`static/images/thumbnails/a.png`). With a file `src`, `out` is the target file,
which is how renames are expressed. Outputs are written with 0644 permissions.

- `format` is `webp`, `jpeg`, `png`, or `copy` (byte-for-byte, e.g. GIFs).
- `max_width` downscales wider sources and never upscales; `widths` also writes
  `<name>-640.<ext>` variants for `srcset`; `size` resizes to exact dimensions;
  `expect_size` fails the job when a source is another size (useful when a
  screenshot harness must keep a fixed resolution); `crop: "center"` with
  `aspect` crops before resizing; `trim` removes fully
  transparent borders.
- `quality` (default 82), `method` (WebP effort, default 4), `progressive`
  (JPEG, default on), `flatten` (JPEG transparency on white), `mode` (`rgb`
  converts to RGB; the default `preserve` keeps alpha), and `exif_transpose`.
- `only_if_smaller` skips a derivative that is not smaller (`true`) or publishes
  the source bytes instead (`"copy"`).
- `include` limits a directory job to a list of paths or a named group from the
  manifest's `groups`. Entries can be selectors that read paths out of JSON, for
  example `{"json": "content/animations.json", "path": "logos[].src", "dir": "logos"}`.
- `refs` converts only files referenced in the given HTML/CSS; `ref_prefix` is
  the published folder used to match them. `prune_source` deletes the original
  that a site build copied into the output tree, and `cache` reuses encoded
  derivatives between builds (add that directory to the site's `.gitignore`).
- `{"favicon": {...}}` runs `favicons.py`: `background`, app-icon `padding`,
  `favicon_padding`, `no_app_icons` (tab icons only, for sites whose app icon
  comes from another artwork), and optional `trim`.
- `{"share": {...}}` runs `ogimage.py`: `background`, `padding`, `fit`
  (`contain` or `cover`), `size`, and `quality`.
- `{"video": {...}}` runs a command array with `{src}` and `{out}`
  placeholders, but only when `--videos` is passed.

### Pattern A: source/ to committed static/

One job per output format, because the treatments differ. Adjust the widths and
qualities to the site; lukaskrepel.nl and jillestheintern.com publish this way.

```json
{
  "jobs": [
    {
      "src": "source/images",
      "out": "static/images",
      "match": ["**/*.jpg", "**/*.jpeg"],
      "format": "jpeg",
      "max_width": 1600,
      "quality": 80,
      "progressive": false
    },
    {
      "src": "source/images",
      "out": "static/images",
      "match": ["**/*.png"],
      "format": "png",
      "max_width": 1600,
      "only_if_smaller": "copy"
    },
    {
      "src": "source/images",
      "out": "static/images",
      "match": ["**/*.gif"],
      "format": "copy"
    }
  ]
}
```

### Pattern B: rasters to generated dist/

Reference mode converts only files the pages use; the poster job writes srcset
variants and removes the JPGs the build copied into `dist/`. Run `media.py`
after the page build and before `cache-bust.py`, so the hashes cover the
generated files. This is the shape frameorder.nl uses:

```json
{
  "cache": ".cache/media",
  "jobs": [
    {
      "src": "static/images",
      "out": "dist/images",
      "format": "webp",
      "refs": ["template.html", "static/styles.css"],
      "exif_transpose": true
    },
    {
      "src": "static/videos",
      "out": "dist/videos",
      "match": ["*.jpg"],
      "format": "webp",
      "max_width": 1280,
      "widths": [480, 760],
      "quality": 80,
      "prune_source": true
    }
  ]
}
```

### Renames, favicons, and video

A file `src` with a file `out` renames; favicon and video jobs cover the rest:

```json
[
  {
    "src": "source/logo.png",
    "out": "static/images/logo.webp",
    "format": "webp",
    "trim": true,
    "max_width": 1000,
    "quality": 88,
    "method": 6
  },
  {
    "favicon": {
      "src": "source/icon.png",
      "out": "static/favicons",
      "background": "#ffffff",
      "trim": true
    }
  },
  {
    "share": {
      "src": "source/icon.png",
      "out": "static/share.jpg",
      "background": "#ffffff",
      "padding": 0.12
    }
  },
  {
    "video": {
      "src": "source/trailer.mov",
      "out": "static/videos/trailer.mp4",
      "command": [
        "ffmpeg",
        "-i",
        "{src}",
        "-c:v",
        "libx264",
        "-crf",
        "23",
        "-preset",
        "slow",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        "{out}"
      ]
    }
  }
]
```

`--videos` is required to run video jobs. On macOS, `avconvert` with
`Preset1280x720` is the equivalent used by jillestheintern.com.

Manifest paths resolve from the manifest's directory. Without `--force`, an
output newer than its source is skipped; `--force` remakes everything. A missing
source or an unresolved `refs` entry is an error, not a warning. Hand-authored
`.webp` files are copied through unchanged.

To force a re-encode on every build (for example while tuning quality), set
`skip_up_to_date: false` on the job; the cache keeps repeat builds fast.

In GitHub Actions, install Pillow in the build job (`actions/setup-python`
followed by `pip install -r _shared/requirements.txt`) before running the
build script.

## App screenshots

`appshots.py` composites raw screenshot captures into a phone border and
exports WebP files. Keep raw captures in `source/app-screenshots/<app>/` and
write the composited files into the published images folder, for example
`static/images/apps/<app>/`:

```bash
python3 -m pip install -r requirements.txt
python3 _shared/appshots.py \
  --out static/images/apps/my-app \
  source/app-screenshots/my-app/*.png
```

By default it uses the latest device frame,
`borders/iphone-18-pro-black-landscape.png`; do not keep a copy in a site's
`source/`. All frames live in `borders/` and are selected by name, with the
generic `phone-border` available as well:

```bash
python3 _shared/appshots.py --border iphone-16 \
  --out static/images/apps/my-app \
  source/app-screenshots/my-app/*.png
```

The screen window is detected from the frame's transparent cutout, so you don't
pass coordinates. `--window x1,y1,x2,y2` overrides the detection, and
`--list-borders` prints the available frames with their windows. Files are
named after the input stems, so use meaningful names such as `insects.png`,
`bones.png`, and `menu.png`.

`--expect-size 2622x1206` fails the run when a capture has another size, which
catches a screenshot harness that changed resolution before the page does:

```bash
python3 _shared/appshots.py --expect-size 2622x1206 \
  --out static/images/apps/my-app \
  source/app-screenshots/my-app/*.png
```

Use the same three-up fan everywhere:

```html
<div class="app-screenshots">
  <img
    src="images/apps/my-app/one.webp"
    alt=""
    class="app-shot"
    loading="lazy"
  />
  <img
    src="images/apps/my-app/two.webp"
    alt=""
    class="app-shot"
    loading="lazy"
  />
  <img
    src="images/apps/my-app/menu.webp"
    alt=""
    class="app-shot app-shot-wide"
    loading="lazy"
  />
</div>
```

```css
.app-screenshots {
  position: relative;
  max-width: 500px;
  margin: 0 auto;
}
.app-shot {
  width: auto;
  max-width: 65%;
  height: auto;
  border-radius: 15px;
  position: relative;
  display: block;
}
.app-shot:first-child {
  z-index: 1;
}
.app-shot:nth-child(2) {
  max-width: 60%;
  margin-left: auto;
  margin-top: -120px;
  z-index: 2;
}
.app-shot-wide {
  max-width: 75%;
  margin: -80px auto 0;
  z-index: 3;
}
```

Adjust the negative margins for the site's breakpoints.

## Screenshot utilities

Two image steps that used to live in one site's `scripts/` are shared:

- `trim-screenshot.py` crops the soft drop shadow from a macOS window capture,
  so the window sits flush in a card. It takes a path or an http(s) URL and
  writes a PNG:

  ```bash
  python3 _shared/trim-screenshot.py shot.png source/images/shot.png
  ```

- `update-website-thumbs.py` screenshots a list of public sites with headless
  Chrome and crops them to portrait WebP thumbnails. The list is data in the
  site (`content/web.json`), so the capture logic stays shared:

  ```bash
  python3 _shared/update-website-thumbs.py
  python3 _shared/update-website-thumbs.py --out static/images/websites
  python3 _shared/update-website-thumbs.py site-one site-two
  ```

  Pass `--sites FILE` for another list, `--size 480x720` for other dimensions,
  and `CHROME=/path/to/chrome` when Chrome is not in a standard location.

## CI usage

Add the credentials as repository secrets and call this repository directly.
Using `@main` means the deploy step always runs the latest `deploy.sh`:

```yaml
- uses: your-account/site-tooling@main
  with:
    source: dist
    protocol: ftp
    host: ${{ secrets.FTP_HOST }}
    user: ${{ secrets.FTP_USER }}
    password: ${{ secrets.FTP_PASS }}
    path: ${{ secrets.FTP_PATH }}
```

Pin a tag or commit SHA instead of `main` if you prefer updates to be explicit.
For SFTP, use the `SFTP_*` secrets and `protocol: sftp`. Optional inputs are
`port`, `lftp-options`, `exclude`, and `skip-if-unconfigured`.

## Deploy all sites

`deploy-all.sh` pulls `site-tooling` and every site checked out next to it (any
sibling git checkout with an executable `deploy.sh`), then runs each site's own
`./deploy.sh`, exactly as if you ran it by hand.

```bash
./deploy-all.sh                      # pull + deploy every site that changed
./deploy-all.sh example.com          # just this site
./deploy-all.sh --pull-only          # update everything, upload nothing
./deploy-all.sh --no-pull            # deploy what is checked out now
./deploy-all.sh --allow-dirty        # also deploy uncommitted changes
./deploy-all.sh --force              # redeploy sites that are up to date
```

- Pulls are fast-forward only. A diverged checkout is reported and skipped.
- Sites without a `.env`, or with uncommitted changes, are skipped.
- After a clean deploy the commit is saved in the site's
  `.git/deploy-all-last`; the next run skips the site until `HEAD` moves.
  Deploys made another way are not recorded, so use `--force` after those.
- One failing site does not stop the others; the exit code reports failures.

To run it from the folder that holds your checkouts, symlink it there:
`ln -s site-tooling/deploy-all.sh deploy-all.sh`. Set `DEPLOY_ROOT` to scan a
different folder. The vendored copy in a site's `_shared/` deploys only that
site.

## Run feed

`runs.sh` prints recent GitHub Actions runs across several repositories.

```bash
cp .runs.env.example .runs.env   # .runs.env is gitignored
# edit GH_OWNER and REPOS
./runs.sh
./runs.sh -n 10
./runs.sh example.com example.org
```

`.runs.env` is read from the current directory or from next to `runs.sh`. It
holds your account and repository list, so it never enters this public
repository:

```dotenv
GH_OWNER=your-account
REPOS="example.com example.org"
```

Entries in `REPOS` may be bare repository names or full `owner/repo` slugs.
Requires `gh` with `gh auth login`.

## Updating local copies

The CI deploy step runs this repository directly, but site builds call the
vendored Python tools (`_shared/cache-bust.py`, `_shared/content.py`,
`_shared/lazy-load.py`, `_shared/mdpage.py`, `_shared/media.py`,
`_shared/pagebuild.py`) both locally and in CI, and CI installs
`_shared/requirements.txt`. Keep every copy current. Refresh them with:

```bash
cp .sync.env.example .sync.env   # .sync.env is gitignored
# edit TOOLING_REPO and SITE_DIRS
./sync.sh
```

`sync.sh` runs `git subtree pull` in each configured checkout. It never pushes;
review and push the resulting commits when you are ready.

## Favicons

`favicons.py` turns one source image into the standard favicon and app-icon
set. The artwork keeps its aspect ratio and is centred on a square canvas, so
portrait or landscape sources work without distortion.

```bash
python3 favicons.py source/icon.png --out static/images
python3 favicons.py source/icon.png --out static/favicons --background '#f7f1e7'
```

It writes `favicon-16x16.png`, `favicon-32x32.png`, `favicon.ico` (16, 32, 48,
and 64 px), `apple-touch-icon.png`, `android-chrome-192x192.png`, and
`android-chrome-512x512.png`.

The tab icons keep a transparent background. The larger app icons use an opaque
background (white by default) because iOS renders transparency as black. Set
`--background transparent` to keep them transparent, adjust the app-icon margin
with `--padding` (default `0.08`), or write only the tab icons with
`--no-app-icons`.

## Share images

`ogimage.py` writes the JPEG that link previews show (`og:image`). Contain mode
centres a logo on a solid colour and never upscales it; cover mode fills the
frame with a still or poster and crops the overflow evenly:

```bash
python3 ogimage.py source/share.png --out static/share.jpg --background '#ffe200'
python3 ogimage.py source/poster.png --out static/share.jpg --fit cover
```

The default size is 1200×630; `--size 1200x675` keeps a 16:9 artwork intact.
`--padding` sets the contain-mode margin as a fraction of the height (default
`0.12`).

## Icons and sharing convention

Every site keeps the inputs in the repository and the policy in `media.json`,
so the icons and share image can be rebuilt with `python3 _shared/media.py`
(add `--force` after changing artwork, then commit the results). There is no
per-site icons script. [ASSETS.md](ASSETS.md) lists the sizes and formats the
sources need:

- `source/icon.png` (or `.jpg`) — the favicon artwork, tracked in git.
- `source/share.png` (or `.jpg`) — the share artwork, tracked in git. When the
  share image is a logo that is already published, the `share` job can read it
  from `static/images/`.
- A `favicon` job writes `static/favicons/` through `favicons.py`, with the
  site's background and padding.
- A `share` job writes `static/share.jpg` through `ogimage.py`, with the site's
  colour, padding, and fit.
- `static/.htaccess` redirects `/favicon.ico` to `/favicons/favicon.ico`,
  because browsers and crawlers request the root path regardless of the HTML.
- The page head links `favicons/favicon.ico` (`sizes="any"`), the 32 and 16 px
  PNGs, `apple-touch-icon.png` and `site.webmanifest`, and sets `og:image` with
  `og:image:width`, `og:image:height` and `og:image:alt`, plus
  `twitter:card` `summary_large_image` and a canonical URL.
- `static/site.webmanifest` lists `/favicons/android-chrome-192x192.png` and
  `-512x512.png` with the same `theme_color` as the page.

## Vendoring

`_shared/` is the copy used by `./deploy.sh` and by the build scripts, locally
and in CI. Keep it tracked with `git subtree` and do not edit it inside a site
repository. `sync.sh` only works on copies added with `git subtree add`.

First time:

```bash
git subtree add --prefix _shared <tooling-repo-url> main --squash
```

Update:

```bash
git subtree pull --prefix _shared <tooling-repo-url> main --squash
```

If `_shared/` already exists as plain files, remove it first:

```bash
rm -rf _shared
git commit -m "Remove vendored deploy files"
git subtree add --prefix _shared <tooling-repo-url> main --squash
```

## Requirements

`bash` and `lftp`. Install `lftp` with `brew install lftp` on macOS or
`apt-get install lftp` on Debian/Ubuntu. `appshots.py`, `favicons.py`,
`media.py`, `ogimage.py`, `trim-screenshot.py`, and
`update-website-thumbs.py` also need Pillow: `python3 -m pip install -r requirements.txt`.
`update-website-thumbs.py` needs Google Chrome or Chromium.
Video jobs need whatever encoder their `command` names: usually `ffmpeg`
(`brew install ffmpeg` or `apt-get install ffmpeg`), or the built-in
`avconvert` on macOS. `avconvert` cannot read DNxHR or other non-Apple
mezzanine formats, so masters like those need `ffmpeg`.

The password is passed to `lftp` through `LFTP_PASSWORD`, so it never appears in
the process list, on disk, or in a workflow log.
