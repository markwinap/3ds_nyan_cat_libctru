# Plan: regenerate `original.png` from `files/original.gif`

## Goal

Generate a transparent-background sprite sheet from `files/original.gif` for use as the cat animation asset.

Target output:

```text
gfx/original.png
```

This is the `original.png` asset used by the app through `gfx/original.t3s` and `romfs:/gfx/original.png`.

If you literally want the generated file at the repository root, use `original.png` instead, but the program will not load it from there unless it is moved into `gfx/`.

## Required output format

- Sheet size: `102 x 42`
- Tile grid: `3 x 2`
- Tile size: `34 x 21`
- Color type: RGBA / transparent background
- Scaling: nearest-neighbor / no interpolation
- Frame count: 6 unique animation frames

## Frame layout

The README specifies this sheet layout:

```text
| 5 | 4 | 3 |
| 2 | 1 | 0 |
```

Meaning:

| Sheet position | GIF frame |
| --- | --- |
| Top-left | 5 |
| Top-middle | 4 |
| Top-right | 3 |
| Bottom-left | 2 |
| Bottom-middle | 1 |
| Bottom-right | 0 |

This layout matches the current code:

- `CAT_TILES[]` reads tiles row-major: top-left, top-middle, top-right, bottom-left, bottom-middle, bottom-right.
- `cat_frame` starts at 1 and decrements modulo 6.
- With this reversed sheet layout, the runtime animation plays forward through the GIF cycle.

## Known GIF facts

Measured from `files/original.gif`:

- 12 frames
- frame delay: 7 for every frame
- frame sizes vary: `264x160`, `272x160`, `272x168`, `264x168`
- frames already carry transparency (`opaque=False`)

The GIF has more frames than the app needs. Use one 6-frame animation cycle. The dimension pattern repeats every 6 frames, and frames 2-5 repeat byte-for-byte in the second half, but frames 0 and 1 do **not** match frames 6 and 7 byte-for-byte. So do not assume the two halves are identical; verify the cycle visually.

## Commands

### 1. Create a temporary frame directory

```sh
mkdir -p build/gif_frames
```

### 2. Coalesce, resize, and strip metadata

This extracts all GIF frames as full frames, forces transparent background, resizes each frame to exactly `34x21`, and uses nearest-neighbor scaling:

```sh
magick -background none files/original.gif -coalesce -alpha set -filter point -resize '34x21!' -strip build/gif_frames/frame_%03d.png
```

Expected files:

```text
build/gif_frames/frame_000.png
build/gif_frames/frame_001.png
...
build/gif_frames/frame_011.png
```

### 3. Verify the frame cycle

Inspect the extracted frames and choose the six frames that form one clean animation cycle.

Quick raw-pixel checksum check:

```sh
for f in build/gif_frames/frame_*.png; do printf '%s ' "$f"; magick "$f" -depth 8 rgba:- | md5; done
```

Notes:

- Do not use all 12 frames.
- If the first six frames are the correct cycle, use `frame_000.png` through `frame_005.png`.
- If a different six-frame cycle is correct, copy those frames so that:
  - `frame_000.png` is the first frame of the cycle
  - `frame_005.png` is the sixth frame of the cycle

### 4. Assemble the sheet in README order

Use `+append` and `-append` to avoid montage spacing or border issues:

```sh
magick build/gif_frames/frame_005.png build/gif_frames/frame_004.png build/gif_frames/frame_003.png +append build/gif_frames/row_top.png
```

```sh
magick build/gif_frames/frame_002.png build/gif_frames/frame_001.png build/gif_frames/frame_000.png +append build/gif_frames/row_bottom.png
```

```sh
magick build/gif_frames/row_top.png build/gif_frames/row_bottom.png -append -background none -alpha set -strip -define png:color-type=6 gfx/original.png
```

## Validation

### Check final sheet dimensions and alpha

```sh
magick identify -format "%wx %h %[channels] %[opaque]\n" gfx/original.png
```

Expected:

```text
102 42 srgba False
```

`False` means the image is not fully opaque, so transparency is present.

### Check tile order

Crop the top-left tile:

```sh
magick gfx/original.png -crop 34x21+0+0 +repage build/gif_frames/check_top_left.png
```

Compare it to GIF frame 5:

```sh
magick compare -metric RMSE build/gif_frames/check_top_left.png build/gif_frames/frame_005.png null:
```

Expected metric: `0` or very close to `0`.

Crop the bottom-right tile:

```sh
magick gfx/original.png -crop 34x21+68+21 +repage build/gif_frames/check_bottom_right.png
```

Compare it to GIF frame 0:

```sh
magick compare -metric RMSE build/gif_frames/check_bottom_right.png build/gif_frames/frame_000.png null:
```

Expected metric: `0` or very close to `0`.

### Rebuild the 3DS asset

After replacing `gfx/original.png`, rebuild the `.t3x` used by the app:

```sh
make
```

Expected successful build with no warnings.

## Acceptance criteria

- `gfx/original.png` exists.
- `gfx/original.png` is exactly `102x42`.
- The image has an alpha channel and transparent background.
- The sheet contains six `34x21` tiles.
- Tile order matches:

```text
5 4 3
2 1 0
```

- Scaling uses nearest-neighbor / no interpolation.
- The generated `romfs/gfx/original.t3x` is rebuilt by `make`.
- No generated files under `build/` or `romfs/gfx/` are edited by hand.

## Notes

- `gfx/original.t3s` already references `original.png`; it should not need changes.
- `romfs/gfx/original.t3x` is generated by the Makefile from `gfx/original.t3s` and `gfx/original.png`.
- Current `gfx/original.png` is tracked by git. If the result is wrong, restore it with:

```sh
git checkout -- gfx/original.png
```
