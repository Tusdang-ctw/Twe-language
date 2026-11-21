---
name: twe-ship
description: >
  Builds and ships a Twe game: twec build for the browser (WebGPU, a static folder) or a
  self-contained desktop .exe, the twe.toml manifest, what goes into the bundle, glTF and texture
  checks with twec asset, and publishing the web build to itch.io. Use when asked to build,
  export, package, deploy or publish a .twe game, or when a build is blank in the browser, the
  wrong target is produced, or an asset is missing at run time. Not for writing game code
  (twe-core) or 3D rendering and materials (twe-3d).
---

# Shipping a Twe game

`twec build` turns a Twe project into something a player runs: a folder for the web (WebGPU +
WebAssembly, served as static files) or a single self-extracting desktop executable. Both carry
the same bundle: `main.twe`, every module it imports, and everything under `assets/`. Targets
twec 0.1 (web3d line, 2026-11).

## When to use

- Building for the browser or the desktop, choosing a target, setting up `twe.toml`.
- A build that is blank, says it needs WebGPU, can't find an asset, or came out as the wrong
  target.
- Checking or converting `.glb` / texture assets before shipping; uploading to itch.io.
- Not this skill: game code (`twe-core`), how a 3D scene looks (`twe-3d`).

## Workflow

1. **Verify first.** `twec verify main.twe` (and each imported module) must report no errors;
   a build doesn't run the game, so a broken script still builds.
2. **Lay out the project**: a folder with `main.twe` (always the entry file), modules next to
   it, and `assets/` for every file the script loads by a relative path such as
   `"assets/hero.glb"`. A single `.twe` file with no assets can be built directly.
3. **Build for the web**: `twec build --target web <project> [--out DIR] [--json]`. Without
   `--out` it writes `<project>/dist/web/`: `index.html`, a content-hashed `.js` and `.wasm`,
   and a `game.<hash>.twebundle`. `--json` prints one object, e.g. `{"artifact":
   "dist/web", "kind": "directory", "ok": true, "target": "web"}`.
4. **Build for the desktop**: `twec build <project>` on Windows writes
   `<project>/dist/<name>.exe`, which runs with no Twe install. `--dry-run` lists what would be
   bundled without writing anything.
5. **Check the web build in a browser.** Serve the folder over HTTP
   (`python -m http.server -d dist/web 8000`) and open `http://localhost:8000` in Chrome, Edge or
   Firefox. In the Twe repository, a headless check that captures a deterministic frame:
   `node bench/graphics/browser-capture.mjs dist/web --capture 60 --shot web.png --headless`
   (needs `npm i playwright-core` and Chrome; exit code 3 means the browser has no WebGPU). Open
   the PNG. Without browser automation, ask the user to open the page and report what they
   see and anything in the developer console.

A pass is `"ok": true` from the build, and a page or capture that shows the game's first
frame.

## twe.toml

```toml
[project]
name = "Lanternfall"        # names the build (the .exe file)
version = "0.1.0"

[build]
default_target = "web"      # used when --target isn't given
default_config = "release"  # dev | release | profile

[build.release]
compress = true             # also: hot_reload, bundle_assets, strip_debug, profile
```

Targets: `web`, `windows-x86_64`, `macos-aarch64`, `macos-x86_64`, `linux-x86_64`. Only the
host's own desktop target produces a runnable binary; the others write the app layout for a
per-OS build to fill. `[steam]` (`app_id`, `depot_id`) plus `--steam` adds a Steam depot layout.
`twec build` warns about any key it doesn't read.

## Assets

- `twec asset info model.glb [--json]` prints meshes, skins, animation count, materials and an
  estimate of texture memory against a 512 MiB budget, without a GPU. `twec build` runs the
  same audit and warns when the project is over budget or holds files the runtime can't load.
- Draco-compressed meshes and KTX2/Basis textures must be decoded first:
  `twec asset transcode -o out.glb in.glb`, from a twec built with `--features asset-tools`.
  BC1–BC7 `.ktx2` textures load directly on GPUs with BC support (desktop). meshopt-compressed files aren't supported; export
  without it.
- Paths in scripts are relative to `main.twe`. Anything outside `assets/` isn't bundled.

## Publishing to itch.io

- Zip the contents of `dist/web` so that `index.html` is at the top of the zip, upload it as an
  HTML game, and set the viewport size. Or push the folder with itch's command-line tool:
  `butler push dist/web <user>/<game>:html5`.
- State on the page that the game needs a WebGPU browser (current Chrome, Edge or Firefox).
- The pushing and account steps are the user's; prepare the build and the command, and ask
  them to run it.

## Gotchas

| Symptom | Cause | Fix |
|---|---|---|
| Blank page, fetch errors in the console | `index.html` opened as a file | serve the folder over HTTP |
| "needs WebGPU" message | browser without WebGPU (older Safari, some Linux setups) | Chrome / Edge / Firefox; Safari needs macOS with WebGPU |
| `twec build` made an `.exe`, wanted the web | no `--target` and no `default_target` | `--target web`, or `default_target = "web"` in `[build]` |
| `twe.toml: build.target is ignored` | the key is `default_target` | rename it |
| `the prebuilt web runtime was not found` | twec built from source without the wasm runtime | follow the printed `cargo build -p twe-web ...` and `wasm-bindgen` steps once, or set `TWE_WEB_RUNTIME` |
| Asset missing only in the build | the file is outside `assets/`, or loaded by an absolute path | move it under `assets/` and load it as `"assets/..."` |
| Mesh shows nothing, build warned about compression | Draco / KTX2 / meshopt | `twec asset transcode`, or re-export without compression |
| Headless browser capture shows 1 fps or freezes | the browser window is hidden or occluded | run with `--headless`, or keep the window visible |
| Game runs natively but errors in the browser | an old web runtime next to a newer twec | rebuild the web runtime from the same checkout |

## Related skills

- `twe-core`: the language, `twec verify` and headless runs.
- `twe-3d`: looks, materials, lights and the graphics quality settings players will hit.

## Version notes

Last verified 2026-11-21 against twec 0.1.0.

- Since web3d-M6 a single `twec build --target web` serves both 2D and 3D games; the old
  macroquad `wasm32` build is gone (`wasm32` is an alias of `web`).
- Before 2026-11-21, `twec build` ignored unknown `twe.toml` keys silently.
- Tested browsers (M8): Chrome, Edge, Firefox via WebGPU; WebKit falls back to a message.
