# AGENTS.md

Context and operating instructions for AI coding agents working in this
repository. Read this before changing anything.

The user-facing description, toolchain install, build commands, run steps,
controls, and project layout live in **`README.md`**. This file only covers what
an agent additionally needs and is *not* in the README.

## Working in this repo

- Search first (`zvec_grep_search` / `zg query`, or `grep`). Never open a file
  just to look around. See "Code search index" below — the workspace index is
  already built and must be kept up to date.
- Use `read_file` with line ranges; don't read whole files over ~200 lines.
- Skip generated code: `node_modules`, `dist`, `build`, lockfiles, `*.min.*`
  (here: `build/`, `romfs/gfx/*.t3x`, and the `*.3dsx` / `.elf` / `.smdh`
  outputs).
- Make small edits. Don't rewrite whole files.
- Pipe long command output through `head -50`; use `git diff --stat`, quiet
  test flags.
- Keep answers short; plan briefly before acting.

## Code search index (zvec / `zg`)

The workspace **is indexed** (semantic + full-text) at `.zvec-grep/index.zvec`.
Use it before reaching for `read_file`.

```sh
zg status                     # coverage / staleness — expect "index is ready"
zg query "where parallax is clamped"      # semantic + FTS
zg query --fts "DrawImageSectionAt"       # exact symbol only
zg query --rg -F "CAT_TILES" source       # managed ripgrep
```

Keep it **updated**: after adding, renaming, or heavily editing files, run

```sh
zg index --rebuild
```

`--rebuild` reuses the stored embedding schema and the file-selection globs, so
no flags are needed. Small edits are picked up automatically on the next
`zg query`; a rebuild is only needed after structural changes or if `zg status`
reports pending/failed items or coverage below 100%.

First-time index (only if `.zvec-grep/` is missing — e.g. fresh clone), using
the locally cached model so no network is needed:

```sh
zg index --embedding local/potion-code-16m-v2 --device metal \
  -g '!build/**' -g '!romfs/**' -g '!*.3dsx' -g '!*.elf' -g '!*.smdh' -g '!*.png'
```

The globs keep generated/binary artifacts out of the index (see "Repo hygiene"
and "Asset pipeline"); the index currently covers 13 files — source, docs,
`tools/`, `Dockerfile` and the `.t3s` descriptors. `zg` honours `.gitignore`, so
the blanket `files/` rule keeps every `files/*.json` sidecar **out** of the
index: ask it about palettes or asset facts and it will not find them — read
`files/index.json` or `zg query --rg` instead. `.zvec-grep/` is local tool state
— do not commit it.

## Codebase shape

- Single-file C++ program: the whole app is `source/main.cpp`.
- Standard: C++ (`-std=gnu++11`), built with `-Wall -O2`.
- Derived from the citro2d "3d" example (the `C2D_CreateScreenTarget`
  left/right eye + `osGet3DSliderState()` parallax pattern).
- `tools/scrape_nyan.py` (Python 3 stdlib only) regenerates the nyan.cat
  metadata in `files/*.json` and `files/index.json`; `tools/SCRAPE_PLAN.md`
  explains the site model and why the old `files/<cat>.md` notes were replaced.
  The scraper is not part of the `.3dsx` build.
- `Dockerfile` + `.dockerignore` + the `docker` Makefile target build inside
  the `devkitpro/devkitarm` image on the *active docker context*; artifacts
  come back via `docker create` + `docker cp` (bind mounts would name paths
  on a remote daemon's filesystem, not this checkout).

## Building in the agent sandbox

`make` needs `DEVKITPRO` / `DEVKITARM` exported (the toolchain install and the
plain `make` / `make clean` commands are in `README.md`). **In the agent
sandbox, `$VAR` interpolation is blocked in shell commands**, so set them with
literal values and a literal `PATH`:

```sh
export DEVKITPRO=/opt/devkitpro
export DEVKITARM=/opt/devkitpro/devkitARM
export DEVKITPPC=/opt/devkitpro/devkitPPC
export PATH=/opt/devkitpro/tools/bin:/opt/devkitpro/devkitARM/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
make -j4
```

A successful build prints:

```
main.cpp
linking 3ds_nyan_cat_libctru.elf
built ... 3ds_nyan_cat_libctru.3dsx
```

## Validation

There is **no automated test suite**. Validate by:

1. `make` completing with **no warnings** (`-Wall` is on) — this is the primary
   automated check available.
2. Manual run on real hardware or an emulator with a 3D slider (emulator names
   are in `README.md`). The agent cannot run an emulator, so on-screen 3D
   fusion must be verified by the user.
3. When a screenshot is the feedback, check the emulator settings before the
   code: Azahar ships with its 3D slider — the **Depth** setting, `factor_3d` —
   at **0**, so `osGet3DSliderState()` reads 0 and no parallax is visible no
   matter what `main.cpp` does. `make shot` copies the newest emulator PNG from
   `~/Library/Application Support/Azahar/screenshots/` into `shots/`, which the
   agent can then read directly.

## Makefile quirks

- `TARGET := $(notdir $(CURDIR))` — the output binary name is the folder name;
  renaming the folder changes the `.3dsx` / `.elf` / `.smdh` names.
- `DATA := data` and `INCLUDES := include` point at directories that do not
  exist; harmless (the wildcards match nothing).
- `build/` and the generated `romfs/gfx/*.t3x` are build outputs — do not edit.

(For the directory tree, see `README.md` "Project layout".)

## Asset pipeline

Each `gfx/<name>.t3s` is a `tex3ds` descriptor. The Makefile rule
(`Makefile:186-189`) turns every `.t3s` into **two** outputs:

- `romfs/gfx/<name>.t3x` — loaded at runtime via `C2D_SpriteSheetLoad("romfs:/gfx/<name>.t3x")`.
- `build/<name>.h` — a generated header (on the include path via `-I$(CURDIR)/$(BUILD)`).

The app loads sprites from **romfs**, not from the generated headers, so the
headers are currently unused.

Real asset dimensions (verify before changing tile math):

- `gfx/original.png` = **102x42** = a 3x2 grid of **34x21** tiles (the 6 cat
  frames). `CAT_TILE_WIDTH/HEIGHT` and `CAT_TILES[]` match this exactly.
- `gfx/lenny.png` = **200x73**.
- `gfx/stars.png` = **15x10** — **unused** by the program.

## Controls

The full input map is in `README.md` "Controls". Agent-relevant note: the
"hold" variants (`KEY_DUP` / `KEY_X` / `KEY_DDOWN` / `KEY_B`) fire every frame,
which is why the offsets are clamped (see gotcha 3).

## Critical gotchas (do not regress these)

1. **Both eyes must render the same scene.** `RenderScene()` draws every element
   to one target; `main` calls it for the left and right targets with mirrored
   parallax (`+offset*slider` vs `-offset*slider`). If you draw an object to
   only one eye it will not fuse in 3D. With the slider at 0 the hardware shows
   the left target to both eyes, so single-eye content *looks* fine in an
   emulator with 3D off and breaks on hardware — always reason about the slider
   being raised.
2. **`cat_frame` wraps with modulo** (`(cat_frame + CAT_FRAMES - 1) % CAT_FRAMES`)
   so `CAT_TILES[cat_frame]` is always in `0..5`. Do not revert to a
   `cat_frame--` + `== -1` reset; that reads out of bounds when the frame timer
   elapses twice in one lagged frame.
3. **Parallax offsets are clamped** to `OFFSET_MIN/MAX` (±100). The hold-keys
   advance once per frame, so unbounded offsets let sprites fly off-screen.
4. **Sprite loads are NULL-checked** (`assetsOk`). Keep the loop guarded so a
   missing romfs asset shows an error instead of crashing in
   `C2D_SpriteSheetGetImage`.

## Conventions

- Keep changes surgical; this is a small single-file demo, not a framework.
- Match the existing tab indentation and `constexpr` constant style; layout
  constants live near the top of `main.cpp`.
- Prefer the existing libs (`citro2d`/`citro3d`/`libctru`); do not add new
  dependencies for this demo.
- The `DrawImageSectionAt` helper is the canonical way to draw a sub-rect of a
  sprite sheet; reuse it rather than re-deriving UVs.

## Repo hygiene

Do not commit build artifacts unless asked. `make clean` deletes `romfs/gfx/`,
so a `git status` after `make clean` shows those generated `.t3x` as deleted —
that is expected. `.gitignore` currently ignores the whole `files/` directory,
so the scraped GIFs and JSON sidecars are **not** tracked; only the four cats
committed before that rule are (as tracked-but-ignored files). Regenerate the
rest with `python3 tools/scrape_nyan.py`. Details and the size trade-off are in
`tools/SCRAPE_PLAN.md` §5.

## Suggested follow-ups (not yet done)

- Wire up or delete the unused `gfx/stars.*` asset.
- Decide the `files/` ignore scope deliberately. The blanket `files/` rule also
  hides the JSON sidecars and `files/index.json`, which are project data, not
  build output; narrowing it to `files/*.mp3`, `files/*.ogg` and
  `files/thumb_*.gif` tracks ~1.9 MB and ignores ~169 MB. (See
  `tools/SCRAPE_PLAN.md` §5.)
- Still not ignored: `romfs/gfx/*.t3x` (generated) and the tracked
  `*.3dsx/.elf/.smdh` outputs.
- The hold-keys advance offsets every frame; consider driving them from `dt` or
  responding only to taps for finer control.
