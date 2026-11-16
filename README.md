# 3DS Nyan Cat (libctru / citro2d)

A Nintendo 3DS homebrew demo that renders a Nyan-Cat-style animation in
**stereoscopic 3D** using [libctru](https://github.com/fincs/libctru) and
[citro2d](https://github.com/devkitPro/citro2d). A sprite-sheet cat with a
procedural rainbow trail and a second "Lenny" sprite are placed at user-
controllable depths using the console's 3D slider for parallax.

Written by KonPet.

## Features

- Stereoscopic top-screen rendering (separate left/right eye targets).
- 6-frame cat animation driven from a sprite sheet (`gfx/original.png`, 102x42 = 3x2 tiles of 34x21).
- Procedurally drawn rainbow trail (6 colored sections, mirrored + "jogged").
- Live depth control of two elements via the D-pad / face buttons + the 3D slider.
- Bottom-screen telemetry: `3D slider | upper offset | lower offset`.

## Requirements

- A New 3DS/3DS with the Homebrew Launcher (for real hardware), **or** a 3DS
  emulator where you can raise the 3D slider — use **Azahar** (the maintained
  Citra successor; see "Testing on an emulator" below). Avoid the defunct Citra
  and melonDS (melonDS is a DS emulator and can't boot `.3dsx`).
- [devkitPro](https://devkitpro.org/) with the `3ds-dev` package (provides
  `devkitARM`, `libctru`, `citro3d`, `citro2d`, and `tex3ds`).

### Install the toolchain (macOS)

```sh
# 1. Install devkitPro's pacman (the .pkg from https://devkitpro.org/wiki/Getting_Started)
sudo installer -pkg devkitPro-pacman-*.pkg -target /

# 2. Install the 3DS development packages
sudo dkp-pacman -S 3ds-dev
```

> If you installed devkitPro some other way and `pacman` is already on your
> `PATH`, use `sudo pacman -S 3ds-dev` instead of `dkp-pacman`.

### Environment variables

Append these to your shell profile (`~/.zshrc` or `~/.bash_profile`), then
open a new shell (or `source` the file):

```sh
export DEVKITPRO=/opt/devkitpro
export DEVKITARM=${DEVKITPRO}/devkitARM
export DEVKITPPC=${DEVKITPRO}/devkitPPC
export PATH=${DEVKITPRO}/tools/bin:$PATH
```

## Build

```sh
make          # produces 3ds_nyan_cat_libctru.3dsx / .smdh / .elf
make clean    # remove build artifacts
```

The `Makefile` embeds `romfs/` into the `.3dsx` and regenerates `romfs/gfx/*.t3x`
from `gfx/*.t3s` via `tex3ds` (see `AGENTS.md` "Asset pipeline" for the
internals).

### Build with Docker (no local toolchain)

The whole build can run inside the official `devkitpro/devkitarm` image
(devkitARM + the `3ds-dev` group: libctru, citro3d, citro2d, tex3ds), on
whichever docker context is active — including a remote daemon:

```sh
docker context use remote-server   # optional: build on the remote machine
make docker                        # builds the image, copies .3dsx/.smdh/.elf back
```

`make docker` runs `docker build` against `Dockerfile` — the sources are
uploaded to the daemon as the build context (`.dockerignore` keeps it small)
and the artifacts are copied back out with `docker cp`. No bind mounts are
used: on a remote context they would name paths on the *daemon's* machine, not
your checkout. `make docker` works even without devkitPro installed locally.

## Run

- **Real hardware:** copy `3ds_nyan_cat_libctru.3dsx` (and the matching
  `.smdh` for the icon/title) into a folder under `/3ds/` on the SD card and
  launch it from the Homebrew Launcher. Raise the 3D slider to see depth.
- **Emulator:** load the `.3dsx` in Azahar. The parallax only takes effect when
  the emulator's 3D slider — Azahar's **Depth** setting, `Ctrl++` — is above
  zero and a stereoscopic mode is on (see "Testing on an emulator").

## Controls

| Input | Action |
| --- | --- |
| `START` | Quit |
| `D-Pad Right` (tap) / `D-Pad Up` (hold) | Increase **upper** depth (Lenny face) |
| `D-Pad Left` (tap) / `D-Pad Down` (hold) | Decrease **upper** depth (Lenny face) |
| `A` (tap) / `X` (hold) | Increase **lower** depth (cat + rainbow) |
| `Y` (tap) / `B` (hold) | Decrease **lower** depth (cat + rainbow) |
| 3D slider | Scales the parallax; at 0 there is no depth offset |

The bottom screen shows `slider | offsetUpper | offsetLower`.

## Testing on an emulator (screenshots as feedback)

Use **Azahar** — the actively maintained successor to Citra (Citra was shut down
in 2024; melonDS is a DS emulator and cannot boot `.3dsx`).

### Install (macOS)

There is no Homebrew cask. Download a build from the
[Releases](https://github.com/azahar-emu/azahar/releases) page:

- `macos-universal` (any Mac), or `macos-arm64` (Apple Silicon) / `macos-x86_64`
  (Intel). Requires macOS 13.4+.

Unzip and move `Azahar.app` to `/Applications`. The build is ad-hoc signed (not
notarised), so on first launch right-click → **Open**, or clear the quarantine
flag: `xattr -dr com.apple.quarantine /Applications/Azahar.app`.

### Turn the 3D slider up (Azahar calls it *Depth*)

Azahar has no slider widget — the value `osGet3DSliderState()` returns is the
**Depth** setting, and it ships at **0%**, so a fresh install shows this demo
with no parallax at all. Set both of these in
*Emulation → Configure… → Enhancements → Stereoscopy*:

| Control | Set to | Why |
| --- | --- | --- |
| Stereoscopic 3D Mode | **Side by Side** (or Anaglyph) | `Off` renders one eye only |
| Depth | **100%** | slider state = Depth / 100 |

Hotkeys: `Ctrl+3` toggles stereoscopic 3D, `Ctrl++` / `Ctrl+-` step Depth in 5%
increments. The same values live as `render_3d` and `factor_3d` in the
`[Layout]` section of `~/Library/Application Support/Azahar/config/qt-config.ini`
(both default to `0`).

### Capture a screenshot

1. *File → Load File* → `3ds_nyan_cat_libctru.3dsx`.
2. Raise Depth and pick a 3D mode as above — at Depth 0 there is no parallax
   (see `AGENTS.md` gotcha 1).
3. *Tools → Capture Screenshot* (default hotkey `Ctrl+P`). It unpauses for one
   frame and writes a PNG of the whole layout; in *Side by Side* that is the
   left and right eye next to each other, which is exactly what you want when
   reviewing depth in a flat image.
4. Screenshots are written to
   `~/Library/Application Support/Azahar/screenshots/` as
   `<title>_<dd.MM.yy_hh.mm.ss.z>.png`. Pick another folder under
   *Configure… → General → Screenshot Directory*.
5. Pull the newest one into the repo for review:

```sh
make shot                       # newest PNG -> ./shots/
make shot SHOTDIR=/some/other   # different emulator screenshot folder
```

The bottom screen already prints `slider | offsetUpper | offsetLower`, so a
screenshot also hands back the exact numeric state.

### Optional / advanced

- Scripted capture without touching the GUI: the running emulator answers a UDP
  RPC on port **45987** (`TakeScreenshot` / `ReadScreenshot`, including a raw
  per-eye RGB mode). The server is **off** by default and its checkbox is hidden
  in the GUI — set `enable_rpc_server=true` in the `[Debugging]` section of
  `qt-config.ini` and restart. Client helper:
  [`dist/scripting/AzaharRPC.py`](https://github.com/azahar-emu/azahar/blob/master/dist/scripting/AzaharRPC.py)
  (in the repo, not inside the macOS `.app`). Needs the GPU renderer — software
  rendering answers `Unsupported`.
- The headless framebuffer dump (`citra-cli run --raw-layers`) was **removed**
  in Azahar. The GUI binary still has `--dump-video <file>` (records playback).
- A single shot at Depth 0 shows layout/animation but not depth. To see the
  parallax in one image without 3D, add a debug mode that draws the left eye on
  the top screen and the right eye on the bottom.

## Project layout

```
source/main.cpp   # the whole program
Makefile          # devkitPro 3DS build (TARGET = folder name) + `make shot` + `make docker`
Dockerfile        # devkitpro/devkitarm build image used by `make docker`
.dockerignore     # keeps the (SSH-uploaded) build context small
gfx/              # source art + .t3s descriptors (input to tex3ds)
romfs/gfx/        # generated .t3x, embedded into the .3dsx
build/            # objects + generated headers (lenny.h, ...)
shots/            # emulator screenshots copied here by `make shot`
files/            # scraped nyan.cat assets + per-cat JSON sidecars (see below)
tools/            # scrape_nyan.py + SCRAPE_PLAN.md (not part of the .3dsx build)
font/             # Silkscreen TTFs + license (not yet wired into the build)
```

## Scrape nyan.cat metadata

`tools/scrape_nyan.py` (Python 3 standard library only, no pip installs) pulls
every cat on nyan.cat into `files/`: the GIF, MP3 and OGG, the sidebar thumb,
and a JSON sidecar with the cat's effective palette and measured asset facts.

```sh
python3 tools/scrape_nyan.py              # all 36 cats
python3 tools/scrape_nyan.py --cats gb,zombie
python3 tools/scrape_nyan.py --dry-run    # metadata to stdout, writes nothing
python3 tools/scrape_nyan.py --no-audio   # skip mp3/ogg downloads
python3 tools/scrape_nyan.py --force      # re-download existing assets
```

Colours are a CSS cascade, not one file: `/style/base2.css` holds the defaults
and `/style/<cat>.css` holds only the overrides, so each colour in
`files/<cat>.json` records which stylesheet it came from. `files/index.json` is
the catalog of all 36 cats plus the shared defaults. The sidecar also carries
GIF canvas size, frame count, frame delays, animation cycle, transparency, and
MP3 duration and bitrate — the inputs for the tilesheet numbers below.

`tools/SCRAPE_PLAN.md` documents the site model, the sidecar schema, and why
the older hand-written `files/<cat>.md` notes were replaced by JSON.

# Generate gfx images from files
102 × 42 pixels tile sheet
each tile is 34 x 21
when scaling the image down use interpolation: none
the order of the frames 

|  |  |  |
| --- | --- | --- |
| 5 | 4 | 3 |
| 2 | 1 | 0 |


note: the gif has more frames duplicating the animation cycle

## Repo hygiene

`.gitignore` currently excludes `build/`, `files/`, `__pycache__/`, `*.lst`,
`.opencode`, `.DS_Store` and `.zvec-grep`. The generated `romfs/gfx/*.t3x` and
the `*.3dsx` / `.elf` / `.smdh` outputs are still committed; `make clean`
deletes `romfs/gfx/`, so a `git status` right after it shows those `.t3x` as
deleted — that is expected.

Because the rule is the whole `files/` directory, the scraped assets and the
JSON sidecars are **not** tracked: a fresh clone gets only the four cats that
were committed before the rule (`gb`, `original`, `technyancolor`, `zombie`),
and no `files/*.json` at all. Re-create them with
`python3 tools/scrape_nyan.py`. To track the small, hand-reviewable part of the
scrape instead, narrow the rule to the regenerable bulk — see
`tools/SCRAPE_PLAN.md` §5 for the measured sizes (MP3 ~99 MB, OGG ~70 MB,
GIF 1.7 MB, JSON 164 KB).