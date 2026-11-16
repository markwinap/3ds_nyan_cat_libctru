#!/usr/bin/env python3
"""Scrape nyan.cat into structured metadata + raw assets under files/.

Python 3 standard library only. Writes files/<cat>.json sidecars and a
files/index.json catalog. See tools/SCRAPE_PLAN.md for the site model and
why the metadata is JSON rather than the legacy files/<cat>.md notes.

    python3 tools/scrape_nyan.py                  # every cat on the site
    python3 tools/scrape_nyan.py --cats gb,zombie # a subset
    python3 tools/scrape_nyan.py --dry-run        # report only, write nothing
    python3 tools/scrape_nyan.py --force          # re-download existing assets
    python3 tools/scrape_nyan.py --no-audio       # skip mp3/ogg downloads
"""

import argparse
import hashlib
import json
import os
import re
import struct
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

BASE = "https://www.nyan.cat"
ENTRY_CAT = "original"          # any cat page carries the full sidenav catalog
BASE_CSS = BASE + "/style/base2.css"
USER_AGENT = "3ds_nyan_cat_libctru research scraper (repo: research/3ds_nyan_cat_libctru)"
SCHEMA = 1

# CSS named colours that appear in nyan.cat stylesheets, plus the CSS Level 1
# set. Anything unlisted is kept verbatim in "raw" and reported as unparsed.
NAMED_COLORS = {
    "black": "#000000", "silver": "#c0c0c0", "gray": "#808080", "grey": "#808080",
    "white": "#ffffff", "maroon": "#800000", "red": "#ff0000",
    "purple": "#800080", "fuchsia": "#ff00ff", "green": "#008000",
    "lime": "#00ff00", "olive": "#808000", "yellow": "#ffff00",
    "navy": "#000080", "blue": "#0000ff", "teal": "#008080", "aqua": "#00ffff",
    "orange": "#ffa500", "transparent": "#000000",
}


def log(msg):
    sys.stderr.write(msg + "\n")


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------

class FetchError(Exception):
    pass


def http_get(url, timeout=30.0, tries=3):
    """Return (status, content_type, body_bytes). Retries on network errors."""
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return (resp.status,
                        (resp.headers.get("content-type") or "").lower(),
                        resp.read())
        except (urllib.error.HTTPError,) as exc:
            # 404 is a real answer, not a transient failure.
            return (exc.code, (exc.headers.get("content-type") or "").lower(), b"")
        except Exception as exc:                      # timeout, DNS, reset, ...
            last = exc
            if attempt < tries - 1:
                time.sleep(1.5 * (attempt + 1))
    raise FetchError("%s: %s" % (url, last))


def looks_like_html(ctype, body):
    """nyan.cat answers missing /style/<cat>.css with HTTP 200 + the HTML page."""
    return "text/html" in ctype or bool(re.match(rb"\s*<(!DOCTYPE|html)", body or b"", re.I))


# --------------------------------------------------------------------------
# CSS
# --------------------------------------------------------------------------

def css_rules(text):
    """Yield (selector_list, declarations) for top-level rules only.

    A regex over `sel{decl}` mis-parses @media/@keyframes bodies, and an
    `@import` statement leaks into the next selector. So scan braces, skip
    at-rule blocks and at-statements, and never descend into nested rules:
    the app wants the base palette, not viewport-conditional ones.
    """
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    i, n = 0, len(text)
    while i < n:
        brace = text.find("{", i)
        if brace < 0:
            break
        depth, j = 1, brace + 1
        while j < n and depth:
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
            j += 1
        sel = text[i:brace]
        body = text[brace + 1:j - 1]
        if sel.lstrip().startswith("@"):            # @media / @keyframes / ...
            i = j
            continue
        sel = sel.split(";")[-1].strip()            # drop @import etc. statements
        if sel:
            yield sel, " ".join(body.split())
        i = j


def normalize_color(value):
    """Return (hex6, alpha, raw). Handles #rgb, #rrggbb, rgb()/rgba(), names."""
    raw = value.strip().rstrip(";").strip()
    low = raw.lower()
    m = re.match(r"^#([0-9a-f]{3})$", low)
    if m:
        return "#" + "".join(c * 2 for c in m.group(1)), 1.0, raw
    m = re.match(r"^#([0-9a-f]{6})$", low)
    if m:
        return "#" + m.group(1), 1.0, raw
    m = re.match(r"^rgba?\(([^)]*)\)$", low)
    if m:
        parts = [p.strip() for p in m.group(1).split(",")]
        try:
            r, g, b = (max(0, min(255, int(float(p)))) for p in parts[:3])
            a = float(parts[3]) if len(parts) > 3 else 1.0
        except (ValueError, IndexError):
            return None, None, raw
        return "#%02x%02x%02x" % (r, g, b), a, raw
    if low in NAMED_COLORS:
        a = 0.0 if low == "transparent" else 1.0
        return NAMED_COLORS[low], a, raw
    return None, None, raw


def parse_palette(css_text):
    """Extract background + wave colours + star styling from one stylesheet.

    Selector lists are split on commas, so `.rainbow .wave-1,.rainbow .wave-3`
    assigns one colour to both waves.
    """
    bg = None
    waves = {}
    dots = []
    sprites = []
    for sel, decl in css_rules(css_text):
        props = dict(
            (k.strip().lower(), v.strip())
            for k, v in re.findall(r"([a-z-]+)\s*:\s*([^;]+)", decl, flags=re.I)
        )
        bgs = props.get("background") or props.get("background-color")
        for part in (s.strip() for s in sel.split(",")):
            if re.fullmatch(r"body", part, flags=re.I):
                if bgs:
                    hexv, alpha, raw = normalize_color(bgs)
                    if hexv:
                        bg = {"value": hexv, "alpha": alpha, "raw": raw}
                continue
            mw = re.search(r"wave-(\d+)", part)
            if mw and bgs:
                hexv, alpha, raw = normalize_color(bgs)
                if hexv:
                    waves[int(mw.group(1))] = {"value": hexv, "alpha": alpha, "raw": raw}
                continue
            if ".star" in part:
                mdot = re.search(r"\.dot(?:-\d+)?\b", part)
                mwrap = re.search(r"\.wrapper\b", part)
                if mdot and bgs:
                    hexv, alpha, raw = normalize_color(bgs)
                    if hexv:
                        dots.append({"selector": part, "value": hexv, "alpha": alpha})
                if mwrap and "background-image" in props:
                    for url in re.findall(r"url\((['\"]?)([^)'\"]+)\1\)",
                                          props["background-image"]):
                        sprites.append(url[1])
    return {"background": bg, "waves": waves, "dots": dots,
            "sprites": sorted(set(sprites))}


def merge_palette(defaults, override, override_name):
    """Cascade the cat's stylesheet over the base2.css defaults, keeping provenance."""
    bg = dict(defaults["background"], source="base2.css") \
        if defaults["background"] else None
    if override["background"]:
        bg = dict(override["background"], source=override_name)
    waves = {}
    for idx in sorted(defaults["waves"]):
        waves[idx] = dict(defaults["waves"][idx], source="base2.css")
    for idx in sorted(override["waves"]):
        waves[idx] = dict(override["waves"][idx], source=override_name)

    # Star fields can be multi-coloured per frame (newyear), so keep every rule
    # and only summarise the unqualified `.star .dot` for the simple case.
    stars = {"style": "dots", "dot_color": None, "dot_alpha": 1.0,
             "dot_colors": [], "sprites": []}
    dots = [dict(d, source="base2.css") for d in defaults["dots"]]
    dots += [dict(d, source=override_name) for d in override["dots"]]
    stars["dot_colors"] = dots
    base_dots = [d for d in dots if not re.search(r"frame-\d", d["selector"])]
    if base_dots:
        stars["dot_color"] = base_dots[-1]["value"]
        stars["dot_alpha"] = base_dots[-1]["alpha"]
        if stars["dot_alpha"] == 0.0:
            stars["style"] = "hidden"
    if override["sprites"]:
        stars["style"] = "image"
        stars["sprites"] = override["sprites"]
    return {"background": bg,
            "waves": [dict(waves[i], index=i) for i in sorted(waves)]}, stars


# --------------------------------------------------------------------------
# HTML
# --------------------------------------------------------------------------

CAT_LINK = re.compile(r"index\.php\?cat=([A-Za-z0-9_-]+)")
THUMB_LINK = re.compile(
    r"index\.php\?cat=([A-Za-z0-9_-]+)\">\s*<img src=\"([^\"]+)\"")


def discover_cats(html):
    """Union of every cat link; links only inside comments are marked hidden."""
    all_slugs = CAT_LINK.findall(html)
    visible = CAT_LINK.findall(re.sub(r"<!--.*?-->", "", html, flags=re.S))
    thumbs = {}
    for slug, src in THUMB_LINK.findall(html):
        thumbs.setdefault(slug, src)
    ordered = []
    for slug in all_slugs:
        if slug not in ordered:
            ordered.append(slug)
    hidden = [s for s in ordered if s not in visible]
    return ordered, hidden, thumbs


def page_facts(html, slug):
    def one(pattern, flags=0):
        m = re.search(pattern, html, flags)
        return m.group(1).strip() if m else None

    # The page loads bootstrap.css, then base2.css (shared defaults), then the
    # cat's own sheet. Picking the first link would return bootstrap.css for
    # every cat, so take the last sheet that is not one of the shared two.
    sheets = re.findall(r'<link[^>]+href="(/style/[^"]+\.css)"', html)
    private = [s for s in sheets
               if not s.endswith(("/style/base2.css", "/style/bootstrap.css"))]
    css = private[-1] if private else "/style/%s.css" % slug

    return {
        "cat_name": one(r"var catName = '([^']+)';"),
        "title": one(r"<h1 id='head'[^>]*>(.*?)</h1>", re.S),
        "gif": one(r'<img src="(/cats/[^"]+)"'),
        "mp3": one(r'<source src="(/music/[^"]+\.mp3)"'),
        "ogg": one(r'<source src="(/music/[^"]+\.ogg)"'),
        "css": css,
        "stylesheets": sheets,
        "og_image": one(r'<meta property="og:image" content="([^"]+)"'),
    }


# --------------------------------------------------------------------------
# Asset measurement (stdlib only)
# --------------------------------------------------------------------------

def measure_gif(data):
    """Parse the GIF stream: canvas, frames, delays, transparency, cycle."""
    if not data.startswith((b"GIF87a", b"GIF89a")):
        return None
    cw, ch, packed = struct.unpack_from("<HHB", data, 6)
    i = 13
    if packed & 0x80:
        i += 3 * (1 << ((packed & 7) + 1))
    frames, transparent, pending = [], False, None
    n = len(data)
    while i < n:
        marker = data[i]
        if marker == 0x3B:                                    # trailer
            break
        if marker == 0x21:                                    # extension
            label = data[i + 1] if i + 1 < n else 0
            i += 2
            if label == 0xF9 and i + 5 <= n:                   # graphic control
                size = data[i]
                if size >= 3:
                    gcp = data[i + 1]
                    pending = struct.unpack_from("<H", data, i + 2)[0]
                    if gcp & 0x01:
                        transparent = True
                i += 1 + size
            while i < n and data[i] != 0:                     # sub-blocks
                i += 1 + data[i]
            i += 1
            continue
        if marker == 0x2C:                                    # image descriptor
            if i + 10 > n:
                break
            _left, _top, fw, fh = struct.unpack_from("<HHHH", data, i + 1)
            ipacked = data[i + 9]
            i += 10
            if ipacked & 0x80:                                # local colour table
                i += 3 * (1 << ((ipacked & 7) + 1))
            if i < n:
                i += 1                                        # LZW min code size
                while i < n and data[i] != 0:
                    i += 1 + data[i]
                i += 1
            frames.append({"delay_100s": pending, "w": fw, "h": fh})
            pending = None
            continue
        break                                                 # desync, stop
    sig = [(f.get("w"), f.get("h"), f.get("delay_100s")) for f in frames]
    cycle = detect_cycle(sig)
    out = {
        "canvas": [cw, ch],
        "frames": len(frames),
        "frame_boxes": sorted({(f.get("w"), f.get("h")) for f in frames
                               if f.get("w")}),
        "delays_100s": sorted({f["delay_100s"] for f in frames
                               if f.get("delay_100s") is not None}),
        "cycle_frames": cycle,
        "has_transparency": transparent,
    }
    if cycle is None:
        out["cycle_note"] = ("all frames share geometry and delay, so the cycle "
                             "cannot be derived from geometry; verify pixels "
                             "with magick (see plan.md)")
    return out


def detect_cycle(sig):
    """Smallest period p (p < n, n % p == 0) that repeats the whole sequence.

    Returns None when every frame has identical geometry, because then the
    signature carries no information and the real cycle could be anything.
    """
    n = len(sig)
    if len(set(sig)) == 1:
        return None
    for p in range(1, n):
        if n % p == 0 and all(sig[i] == sig[i - p] for i in range(p, n)):
            return p
    return n


def measure_mp3(data):
    """Estimate duration/bitrate by walking MPEG frame headers."""
    if not data:
        return None
    start, end = 0, len(data)
    if data[:3] == b"ID3" and end >= 10:                       # ID3v2 (synchsafe)
        size = ((data[6] & 0x7F) << 21 | (data[7] & 0x7F) << 14 |
                (data[8] & 0x7F) << 7 | (data[9] & 0x7F))
        start = min(end, 10 + size)
    if end - start > 128 and data[end - 128:end - 125] == b"TAG":
        end -= 128                                            # ID3v1
    bitrate = {
        3: [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 0],
        2: [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 0],
        0: [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 0],
    }
    rate = {3: [44100, 48000, 32000], 2: [22050, 24000, 16000],
            0: [11025, 12000, 8000]}
    i, frames, total_s, first_br, first_sr = start, 0, 0.0, None, None
    while i + 4 <= end:
        if data[i] != 0xFF or (data[i + 1] & 0xE0) != 0xE0:
            i += 1
            continue
        ver = (data[i + 1] >> 3) & 3          # 3=MPEG1, 2=MPEG2, 0=MPEG2.5
        layer = (data[i + 1] >> 1) & 3        # 1 = Layer III
        bidx = (data[i + 2] >> 4) & 0x0F
        sidx = (data[i + 2] >> 2) & 0x03
        pad = (data[i + 2] >> 1) & 1
        if layer != 1 or ver == 1 or sidx == 3 or bidx in (0, 15):
            i += 1
            continue
        br = bitrate[ver][bidx]
        sr = rate[ver][sidx]
        if not br or not sr:
            i += 1
            continue
        flen = (144000 * br) // sr + pad
        if flen < 4:
            i += 1
            continue
        if first_br is None:
            first_br, first_sr = br, sr
            tag = re.search(rb"(Xing|Info)", data[i:min(end, i + 96)])
            if tag and tag.end() + 8 <= end and \
                    struct.unpack_from(">I", data, tag.end())[0] & 1:
                count = struct.unpack_from(">I", data, tag.end() + 4)[0]
                if 0 < count < 1000000:
                    spf = 1152 if ver == 3 else 576
                    return {"duration_s": round(count * spf / float(sr), 2),
                            "bitrate_kbps": br,
                            "vbr": tag.group(1) == b"Xing"}
        frames += 1
        total_s += (1152 if ver == 3 else 576) / float(sr)
        i += flen
    if not frames or first_br is None:
        return None
    return {"duration_s": round(total_s, 2), "bitrate_kbps": first_br, "vbr": False}


# --------------------------------------------------------------------------
# Files
# --------------------------------------------------------------------------

def write_atomic(path, data_bytes):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(data_bytes)
    os.replace(tmp, path)


def download(url, dest, magic, force, dry_run):
    """Fetch an asset. Returns (info, body_or_None); info.available says if usable."""
    info = {"url": url}
    status, ctype, body = http_get(url)
    if status != 200 or not body:
        info["available"] = False
        info["http_status"] = status
        return info, None
    if not any(body.startswith(m) for m in magic):
        info["available"] = False
        info["http_status"] = status
        info["error"] = "magic byte check failed (got %r)" % body[:8]
        return info, None
    info.update({"available": True, "bytes": len(body), "http_status": status,
                 "sha256": hashlib.sha256(body).hexdigest()})
    if dest and os.path.exists(dest) and not force:
        with open(dest, "rb") as fh:
            existing = fh.read()
        info["cached"] = existing == body
        if existing != body:
            info["note"] = "local file differs from upstream"
        return info, body
    if dest:
        if not dry_run:
            write_atomic(dest, body)
        info["cached"] = False
    return info, body


def compare_legacy_md(md_path, palette):
    """Diff the hand-written files/<cat>.md note against scraped truth."""
    if not os.path.exists(md_path):
        return None
    with open(md_path, "r", encoding="utf-8") as fh:
        kv = {}
        for line in fh:
            if "=" in line:
                k, v = line.split("=", 1)
                kv[k.strip().upper()] = v.strip()
    diffs = []
    bg = palette["background"]
    md_bg = (kv.get("BG") or "").lower()
    scraped_bg = bg["value"].lower() if bg else None
    if md_bg != scraped_bg:
        diffs.append("BG md=%s scraped=%s" % (kv.get("BG"), scraped_bg))
    for w in palette["waves"]:
        key = "WAVE_%d" % w["index"]
        if kv.get(key, "").lower() != w["value"].lower():
            diffs.append("%s md=%s scraped=%s" % (key, kv.get(key), w["value"]))
    extra_waves = [k for k in kv if k.startswith("WAVE_")
                   and not any("WAVE_%d" % w["index"] == k for w in palette["waves"])]
    if extra_waves:
        diffs.append("md declares waves with no scraped value: %s" % extra_waves)
    return diffs


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="files", help="output dir (default: files)")
    ap.add_argument("--cats", help="comma-separated slugs, else every cat found")
    ap.add_argument("--force", action="store_true", help="re-download assets")
    ap.add_argument("--no-audio", action="store_true", help="skip mp3/ogg")
    ap.add_argument("--no-thumb", action="store_true", help="skip thumbnails")
    ap.add_argument("--dry-run", action="store_true", help="no writes at all")
    ap.add_argument("--sleep", type=float, default=0.25, help="seconds between requests")
    args = ap.parse_args()

    if not os.path.isdir(".") or not os.path.exists("Makefile"):
        log("warning: run this from the repository root")

    entry_url = "%s/index.php?cat=%s" % (BASE, ENTRY_CAT)
    log("catalog: %s" % entry_url)
    status, _ctype, body = http_get(entry_url)
    if status != 200:
        log("fatal: catalog page returned HTTP %d" % status)
        return 2
    html = body.decode("utf-8", "replace")
    slugs, hidden, thumbs = discover_cats(html)
    if args.cats:
        wanted = [c.strip() for c in args.cats.split(",") if c.strip()]
        unknown = [c for c in wanted if c not in slugs]
        if unknown:
            log("warning: not in catalog: %s" % ", ".join(unknown))
        slugs = wanted

    log("base css: %s" % BASE_CSS)
    status, ctype, body = http_get(BASE_CSS)
    if status != 200 or looks_like_html(ctype, body):
        log("fatal: could not read base2.css (HTTP %d, %s)" % (status, ctype))
        return 2
    defaults = parse_palette(body.decode("utf-8", "replace"))
    log("defaults: bg=%s waves=%d" % (
        defaults["background"] and defaults["background"]["value"],
        len(defaults["waves"])))

    if not args.dry_run:
        os.makedirs(args.out, exist_ok=True)

    scraped_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    records, problems, failures = [], [], []

    for slug in slugs:
        time.sleep(args.sleep)
        page_url = "%s/index.php?cat=%s" % (BASE, slug)
        status, _c, body = http_get(page_url)
        if status != 200:
            failures.append("%s: page HTTP %d" % (slug, status))
            continue
        cat_html = body.decode("utf-8", "replace")
        facts = page_facts(cat_html, slug)

        css_url = BASE + (facts["css"] or "/style/%s.css" % slug)
        status, ctype, css_body = http_get(css_url)
        css_ok = status == 200 and not looks_like_html(ctype, css_body)
        override = parse_palette(css_body.decode("utf-8", "replace")) if css_ok \
            else {"background": None, "waves": {}, "dots": [], "sprites": []}
        if not css_ok:
            problems.append("%s: no per-cat CSS (HTTP %d, %s) -> base2.css defaults"
                            % (slug, status, ctype or "?"))

        palette, stars = merge_palette(defaults, override,
                                       "style/%s.css" % slug)

        rec = {
            "schema": SCHEMA,
            "slug": slug,
            "name": facts["title"],
            "hidden": slug in hidden,
            "source": {
                "page": page_url,
                "css_override_url": css_url,
                "css_override_present": css_ok,
                "css_content_type": ctype,
                "stylesheet_chain": facts["stylesheets"],
                "scraped_at": scraped_at,
            },
            "palette": palette,
            "stars": stars,
            "assets": {},
        }

        gif_path = os.path.join(args.out, "%s.gif" % slug)
        gif_url = BASE + facts["gif"] if facts["gif"] else "%s/cats/%s.gif" % (BASE, slug)
        info, data = download(gif_url, gif_path, (b"GIF8",), args.force, args.dry_run)
        if data:
            info.update(measure_gif(data) or {})
        rec["assets"]["gif"] = info
        if not info.get("available"):
            failures.append("%s: gif unavailable (%s)" % (slug, info.get("error")
                                                          or info.get("http_status")))

        if not args.no_audio:
            for kind, path, magic in (
                    ("mp3", os.path.join(args.out, "%s.mp3" % slug),
                     (b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")),
                    ("ogg", os.path.join(args.out, "%s.ogg" % slug), (b"OggS",))):
                url = facts.get(kind)
                if not url:
                    rec["assets"][kind] = {"available": False,
                                           "reason": "no <source> in page"}
                    continue
                info, data = download(BASE + url, path, magic,
                                      args.force, args.dry_run)
                if data and kind == "mp3":
                    info.update(measure_mp3(data) or {})
                rec["assets"][kind] = info
                if not info.get("available") and info.get("http_status") != 404:
                    problems.append("%s: %s unavailable (%s)"
                                    % (slug, kind, info.get("error")
                                       or info.get("http_status")))

        thumb = thumbs.get(slug)
        if thumb and not args.no_thumb:
            info, _data = download(BASE + thumb,
                                   os.path.join(args.out, "thumb_%s.gif" % slug),
                                   (b"GIF8",), args.force, args.dry_run)
            rec["assets"]["thumb"] = info

        records.append(rec)

        md_diff = compare_legacy_md(os.path.join(args.out, "%s.md" % slug), palette)
        waves = " ".join(w["value"] for w in palette["waves"])
        log("%-14s bg=%-8s waves=%d %s%s" % (
            slug, palette["background"] and palette["background"]["value"],
            len(palette["waves"]), waves,
            "" if md_diff is None else "  [md diff: %d]" % len(md_diff)))
        for d in md_diff or []:
            log("    md: %s" % d)

        if not args.dry_run:
            write_atomic(os.path.join(args.out, "%s.json" % slug),
                         (json.dumps(rec, indent=2, ensure_ascii=False) + "\n").encode())

    index = {
        "schema": SCHEMA,
        "generated_at": scraped_at,
        "base_css": BASE_CSS,
        "defaults": {
            "background": defaults["background"] and defaults["background"]["value"],
            "waves": [defaults["waves"][i]["value"] for i in sorted(defaults["waves"])],
        },
        "cat_count": len(records),
        "hidden_cats": [r["slug"] for r in records if r["hidden"]],
        "cats": [{
            "slug": r["slug"],
            "name": r["name"],
            "hidden": r["hidden"],
            "background": r["palette"]["background"] and r["palette"]["background"]["value"],
            "waves": [w["value"] for w in r["palette"]["waves"]],
            "gif": r["assets"]["gif"].get("bytes"),
            "gif_sha256": r["assets"]["gif"].get("sha256"),
            "mp3": r["assets"].get("mp3", {}).get("bytes"),
            "duration_s": r["assets"].get("mp3", {}).get("duration_s"),
        } for r in records],
    }
    if not args.dry_run:
        write_atomic(os.path.join(args.out, "index.json"),
                     (json.dumps(index, indent=2, ensure_ascii=False) + "\n").encode())

    log("")
    log("cats: %d  (hidden: %s)" % (len(records),
                                    ", ".join(index["hidden_cats"]) or "none"))
    if problems:
        log("notes (%d):" % len(problems))
        for p in problems:
            log("  - %s" % p)
    if failures:
        log("FAILURES (%d):" % len(failures))
        for f in failures:
            log("  ! %s" % f)
        return 1
    log("ok: no hard failures")
    return 0


if __name__ == "__main__":
    sys.exit(main())
