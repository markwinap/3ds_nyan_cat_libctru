# Plan: scrape nyan.cat into a structured store

Scope: replace the hand-written `files/<cat>.md` colour notes with a repeatable
scrape that produces machine-readable metadata for **every** cat on nyan.cat,
plus the raw GIF/MP3 assets the tilesheet pipeline in `plan.md` consumes.

## 1. How the site actually encodes a cat (verified 2026-11-15)

`GET https://www.nyan.cat/index.php?cat=<slug>` returns a full page. From it:

| Fact | Where |
| --- | --- |
| Cat slug | `var catName = '<slug>';` |
| Display title | `<h1 id='head'>…</h1>` |
| GIF | `<img src="/cats/<slug>.gif">` |
| Audio | `<source src="/music/<slug>.mp3">` + `.ogg` |
| Per-cat CSS | `<link href="/style/<slug>.css">` |
| Catalog + thumbs | `#mySidenav` anchors `index.php?cat=…` → `/images/thumbs/<X>.gif` |

Colours are **not** in one file. They are a CSS cascade:

- `/style/base2.css` — global defaults: `body { background: #0f4d8f }` and
  `.rainbow .wave-1 … .wave-6` (`#ff0000 #ff9900 #ffff00 #33ff00 #0099ff #6633ff`).
- `/style/<slug>.css` — per-cat **overrides only**. `gb.css` replaces all six
  waves; `zombie.css` only replaces `body`; `original.css` is a valid but empty
  0-byte file (so `original` is pure default).

Effective colour = override if the cat declares it, else the `base2.css` default.
Any scrape that reads only `base2.css`, or only the per-cat file, is wrong.

### Catalog

36 slugs are referenced by the page: 35 live in `#mySidenav`, plus `nyancoin`
which is commented out in the HTML. All 36 have real GIF + MP3 assets, so the
scraper takes the union of every `index.php?cat=` reference and records
`hidden: true` for the commented-out ones.

### Parser requirements found in the real CSS

These are the cases a naive `\.wave-N\s*\{[^}]*background:\s*(#\w+)` regex gets wrong:

1. **Grouped selectors** — `america`, `breakfast`, `jamaicnyan`, `mexinyan`,
   `pikanyan`, `retro` write e.g.
   `.rainbow .wave-1,.rainbow .wave-3,.rainbow .wave-5 { background:#ff0000; }`.
2. **A 7th wave exists** — `retro` styles `.wave-7` (the HTML always emits a
   `wave-7` div; `base2.css` gives it no background, so it is normally invisible).
3. **Shorthand hex** — `dub` uses `#000`.
4. **Named colours** — `newyear` uses `red` and `yellow`.
5. **`rgba()`** — `tacnayn`, `nyaninja`, `vday` set star dots to `rgba(0,0,0,0)`.
6. **Soft 404** — `grumpy.css`, `nyancoin.css`, `slomo.css` do not exist; the
   server answers **`HTTP 200` with `text/html`** (the 81126-byte page), not 404.
   Status code alone is not a validity check; the body must be checked.
7. **Star field** — the twinkling field is CSS-generated (`.star .dot` /
   `.star .wrapper`), not in the HTML. Three cats swap the dots for sprite
   images: `vday` (6 frame-specific `heart*.gif`), `nyaninja` (`ninjastar.gif`),
   `tacnayn` (`skullr.gif`).
8. No cat scopes wave colours to `.frame-N`, so each cat has one static palette.

## 2. Verdict on the existing `.md` files

**Replace them with JSON sidecars.** The current files are not markdown — they
are a flat `KEY=VALUE` dump wearing a `.md` extension — and they are already
lossy against the data above:

| Problem | Evidence |
| --- | --- |
| Fixed 6-wave schema loses data | `retro` has 7 styled waves |
| No provenance | cannot tell `gb`'s waves (from `gb.css`) from `original`'s (from `base2.css`) |
| Dead fields | `TYPE=STARS` and `DIRECTION=LEFT` are byte-identical in all four files, so they carry zero information |
| Those fields are also unscrapeable | `DIRECTION` is not in the CSS at all (it is GIF pixel motion); "stars" is really the `.star` sprite override, which only 3 cats have |
| No asset facts | no GIF canvas/frame size, frame count, frame delays, MP3 duration, byte counts, checksums — all of which `plan.md` needs before cutting a 34x21 tilesheet |
| Cannot record absence | nothing distinguishes "cat has no CSS override" from "we never looked" |
| Format friction | no trailing newline, no types, no nesting, no comments; every consumer needs a bespoke parser |

Why JSON over the alternatives:

- **JSON** — typed, arrays for waves, nested provenance, parsed by Python
  stdlib (`json`) and by the C++ side if ever needed. Zero dependencies.
- **TOML** — nicer to read, but `tomllib` is read-only and Python 3.11+; no
  benefit here since the writer is Python.
- **YAML** — needs PyYAML, which this repo should not take on for a demo.
- **CSV** — one row per cat is genuinely useful, but only as a *derived* view;
  it cannot hold nested per-asset facts.
- **Keep `.md`** — only defensible if the file is documentation. It is being
  used as a database, so it should be one.

Layout keeps the existing flat asset naming so `Makefile`/`romfs` paths and the
`plan.md` pipeline stay unchanged:

```text
files/
  original.gif          # unchanged
  original.mp3          # unchanged
  original.json         # NEW sidecar (replaces original.md)
  index.json            # NEW catalog for all 36 cats
```

`.md` files are left in place by the scraper and diffed against the freshly
scraped JSON, so the migration is verifiable rather than assumed. Delete them
only after the diff is clean.

### Sidecar schema

```jsonc
{
  "schema": 1,
  "slug": "gb",
  "name": "NON-STOP NYAN CAT",
  "hidden": false,
  "source": {
    "page": "https://www.nyan.cat/index.php?cat=gb",
    "css_override_url": "https://www.nyan.cat/style/gb.css",
    "css_override_present": true,
    "css_content_type": "text/css",
    "stylesheet_chain": ["/style/bootstrap.css", "/style/base2.css"],
    "scraped_at": "2026-11-15T20:10:00Z"
  },
  "palette": {
    "background": { "value": "#0f4d8f", "alpha": 1.0, "raw": "#0f4d8f",
                    "source": "base2.css" },
    "waves": [
      { "value": "#193131", "alpha": 1.0, "raw": "#193131",
        "source": "style/gb.css", "index": 1 }
    ]
  },
  "stars": {
    "style": "dots", "dot_color": "#ffffff", "dot_alpha": 1.0,
    "dot_colors": [ { "selector": ".star .dot", "value": "#ffffff",
                      "alpha": 1.0, "source": "base2.css" } ],
    "sprites": []
  },
  "assets": {
    "gif":  { "url": "https://www.nyan.cat/cats/gb.gif", "available": true,
              "bytes": 27759, "http_status": 200, "sha256": "c15ef529…",
              "cached": true, "canvas": [258, 159], "frames": 12,
              "frame_boxes": [[258, 159]], "delays_100s": [7],
              "cycle_frames": null, "has_transparency": true,
              "cycle_note": "all frames share geometry and delay, so the cycle cannot be inferred" },
    "mp3":  { "url": "https://www.nyan.cat/music/gb.mp3", "available": true,
              "bytes": 1289891, "http_status": 200, "sha256": "14a00f89…",
              "cached": true, "duration_s": 80.61, "bitrate_kbps": 128,
              "vbr": false },
    "ogg":  { "url": "…", "available": false, "error": "…" },
    "thumb":{ "url": "https://www.nyan.cat/images/thumbs/GB.gif", "available": true,
              "bytes": 8245, "sha256": "39653eca…" }
  }
}
```

Files are `files/<slug>.gif|mp3|ogg|thumb_<slug>.gif`, so the sidecar needs no
`file` keys. `palette.waves` is a list, not fixed keys, so `retro`'s 7 waves
fit. `source` on each colour is the provenance the `.md` format could not
express, and `raw` keeps the original spelling (`#000`, `red`, `rgba(0,0,0,0)`)
next to the normalised `value`. `stars.dot_colors` keeps **every** `.star`
colour rule with its selector, because `newyear` colours individual
`.star.frame-N .dot-N` elements; `dot_color` is only the unqualified summary.
`cycle_frames` is `null` plus a `cycle_note` when frame geometry cannot
disambiguate the animation loop (see §6).

## 3. The script

`tools/scrape_nyan.py` — Python 3 stdlib only (`urllib`, `re`, `json`,
`hashlib`, `argparse`), no pip installs.

```sh
python3 tools/scrape_nyan.py                 # all 36 cats
python3 tools/scrape_nyan.py --cats gb,zombie
python3 tools/scrape_nyan.py --dry-run       # metadata to stdout, no writes
python3 tools/scrape_nyan.py --force         # re-download existing assets
python3 tools/scrape_nyan.py --no-audio      # skip mp3/ogg downloads
```

Pipeline:

1. Fetch `index.php?cat=original`; collect every `index.php?cat=` slug; the ones
   only inside `<!-- -->` are marked `hidden`.
2. Fetch `/style/base2.css` once → default background + default wave colours.
3. Per cat: fetch the page → extract title, GIF/audio/CSS URLs, thumb; fetch the
   per-cat CSS and **reject it if the body starts with `<` or the content type is
   HTML**; parse rules with comments stripped and selector lists split on commas;
   merge over the defaults and record which file each colour came from.
4. Download GIF/MP3/thumb (atomic write, skipped if already present unless
   `--force`). Verify magic bytes (`GIF8`, `ID3`/frame sync), record bytes +
   sha256.
5. Measure assets with stdlib parsers: GIF canvas, per-frame boxes, frame count,
   delays, transparency, and the animation cycle length inferred from the
   repeating `(w, h, delay)` signature; MP3 duration from ID3v2-skipped frame
   headers, using the Xing/Info count when present.
6. Write `files/<cat>.json` and `files/index.json`.
7. Report: per-cat colour diff against the legacy `<cat>.md`, soft-404 cats,
   missing assets, and a final pass/fail line. Exit code is non-zero only on
   hard failures (a cat with no usable GIF), so it can gate a build.

Politeness: single-threaded, `User-Agent` identified as this repo, 0.25 s
between requests (tune with `--sleep`), 3 retries with backoff.

## 4. Acceptance criteria

- `files/index.json` lists 36 cats, `nyancoin` flagged `hidden`.
- `original.json` waves equal the `base2.css` defaults with
  `"source": "base2.css"`; `gb.json` waves equal `gb.css` with
  `"source": "style/gb.css"`; `retro.json` has 7 waves.
- `grumpy`, `nyancoin`, `slomo` record `css_override_present: false` and fall
  back to defaults — no HTML body is ever parsed as CSS.
- Every downloaded asset has a matching magic byte, byte count and sha256.
- Re-running the script downloads nothing and rewrites byte-identical JSON
  **except** the `scraped_at` / `generated_at` timestamps.
- `--dry-run` writes no files and leaves no `*.tmp` behind.
- No `build/` or `romfs/gfx/` output is touched; the scraper only writes under
  `files/`.

### Measured against the live site (first full run)

| Result | Value |
| --- | --- |
| Cats scraped / hard failures | 36 / 0 |
| GIF, MP3, thumb available | 36, 36, 36 |
| OGG available | **27** — missing for `breakfast`, `easter`, `elevator`, `grumpy`, `paddy`, `pirate`, `sad`, `star`, `tacnayn` (soft-404 HTML, or `elevator`'s empty 200 body) |
| Cats with no per-cat CSS | `grumpy`, `nyancoin`, `slomo` |
| Wave counts | 35 cats have 6, `retro` has 7 |
| Star style | `dots` for 33 cats, `image` sprites for `vday`, `nyaninja`, `tacnayn` |
| Cats with >1 `.star` colour rule | `newyear`, `nyaninja`, `paddy`, `tacnayn`, `vday`, `xmas` |
| `cycle_frames: null` | 13 cats (uniform frame geometry) |
| Legacy `.md` colour diffs | 0 mismatches across all four files |

Parser cross-checks: the GIF reader matches `magick identify` exactly on
`original` (12 frames, delay 7, boxes `264x160`/`264x168`/`272x160`/`272x168`,
transparent, cycle 6). The MP3 reader matches `afinfo` exactly on `original`
(27.06 s) and `gb` (80.61 s); CBR-only files such as `technyancolor` land within
0.03 s (148.51 vs 148.48).

## 5. Repo hygiene (measured after the first full run)

The full scrape makes `files/` **171 MB**: MP3s ~99 MB, OGGs ~70 MB, GIFs 1.7 MB,
JSON 164 KB. Audio is never shipped in the `.3dsx` and is fully regenerable with
this script.

The committed `.gitignore` rule is currently the blanket **`files/`**, which
ignores *everything* the scrape produces — including the 33 JSON sidecars,
`files/index.json` and the 32 new GIFs. Only the four cats that were tracked
before the rule (`gb`, `original`, `technyancolor`, `zombie`) remain in version
control, as tracked-but-ignored files. Consequences to be aware of:

- A fresh clone has **no** `files/*.json` and 4 of 36 GIFs; the metadata only
  exists after re-running the scraper.
- Sidecar changes are invisible to `git diff`, so palette regressions cannot be
  reviewed in a commit.

If the intent is to keep the small, hand-reviewable part of the scrape, narrow
the rule to the regenerable bulk instead:

```gitignore
files/*.mp3
files/*.ogg
files/thumb_*.gif
```

That tracks ~1.9 MB of GIF + JSON and ignores ~169 MB of audio. The four
pre-existing MP3s stay tracked either way (git keeps tracking files already in
the index); `git rm --cached` them if the goal is a small repo. Either choice is
defensible — do not leave the blanket rule while treating the sidecars as
project data.

## 6. Deliberate non-goals

- **`DIRECTION` is not scraped.** It is not in the CSS; it has to come from
  frame-to-frame motion of the GIF. If the app needs it, derive it once in the
  tilesheet step (compare the cat's opaque-pixel centroid across frames) and
  hand-check `tacnayn`, which is the likely right-facing cat.
- **Pixel-level frame dedupe stays in `plan.md`.** Decoding GIF LZW in stdlib to
  hash coalesced frames is out of scope; the scraper only infers the cycle from
  frame geometry + delays and `plan.md` verifies it with `magick`.
- **No tilesheet generation here.** This produces the input for `plan.md`.
