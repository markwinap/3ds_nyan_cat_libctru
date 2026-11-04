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
  emulator with a 3D slider (Citra / Lime3DS / melonDS).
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

## Run

- **Real hardware:** copy `3ds_nyan_cat_libctru.3dsx` (and the matching
  `.smdh` for the icon/title) into a folder under `/3ds/` on the SD card and
  launch it from the Homebrew Launcher. Raise the 3D slider to see depth.
- **Emulator:** load the `.3dsx`. The parallax only takes effect when the
  emulator's 3D slider is above zero.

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

## Project layout

```
source/main.cpp   # the whole program
Makefile          # devkitPro 3DS build (TARGET = folder name)
gfx/              # source art + .t3s descriptors (input to tex3ds)
romfs/gfx/        # generated .t3x, embedded into the .3dsx
build/            # objects + generated headers (lenny.h, ...)
```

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

## Repo hygiene (optional)

`build/`, the generated `romfs/gfx/*.t3x`, and the `*.3dsx` / `*.elf` / `*.smdh`
outputs are build artifacts and are currently committed. Consider adding them to
`.gitignore` so the repo tracks only sources and assets.