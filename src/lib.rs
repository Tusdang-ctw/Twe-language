// Phase 35 session 1: API stability snapshot tooling. Builds a
// canonical, hashable JSON document of every public-API surface
// (stdlib manifest + keywords + tool versions) and supports
// diffing two snapshots. Pure Rust, no platform deps.
pub mod api_snapshot;
// web3d-M9 session 1: `twec asset info <file>` — GPU-free glTF/image
// inspector with a VRAM estimate against the 512 MiB budget. Reads
// metadata only (no wgpu device), so it compiles everywhere.
pub mod asset_info;
// web3d-M10 session 1: breakpoint / step debugger for the tree-walker.
// A thread-local control block; `eval_stmt` calls `debug::on_statement`.
// Cheap (immediate return) when no debug session is installed.
pub mod debug;
// web3d-M9 sessions 5-7: build-time asset transcoding (Draco + meshopt
// geometry, KTX2/Basis textures) → plain glb. Compiles only under the
// `asset-tools` feature (the module is empty otherwise); its decoder
// crates never reach the default runtime or the wasm build.
pub mod asset_transcode;
pub mod ast;
pub mod ast_json;
pub mod eval;
// v1.0.1 session 1: procedural VFX library. Pure macroquad — no
// platform deps, no cfg gate. State is thread_local; visual fx
// decay on wall-clock dt, `fx.hit_stop` decays in physics ticks
// for replay determinism.
pub mod fx;
// v1.0.1 session 2: deterministic easing primitives. Pure functions
// of `t` — no thread_local, no `dt` accumulator. Replay-safe by
// construction. No platform deps, no cfg gate.
pub mod tween;
// v1.0.1 session 3: dynamic 2D lighting. Per-frame light list +
// ambient overlay; rendered as alpha-blended glow circles via
// macroquad primitives in `play.rs::run_loop*`. State is thread_local
// — visual only, no replay-observable surface.
pub mod light2d;
// v1.0.1 session 4: audio polish — pooling + ducking + music layers
// + crossfades. State book-keeping lives here; the macroquad
// `play_sound` / `set_sound_volume` plumbing reads it from
// `stdlib::play_sound_path` and from the play loop's per-frame
// `tick(dt)`. Native-only — wasm32's audio backend gates separately.
pub mod audio_polish;
// Phase 33 session 1: portable grammar export. Pure Rust, no
// platform deps — compiles on every target.
pub mod grammar;
pub mod heap;
pub mod infer;
pub mod json;
// 2026-11-04: vectors vs colours, statically, for `twec verify`.
pub mod habit_check;
pub mod kind_check;
pub mod lexer;
// Phase 33 session 4: end-to-end LLM authoring loop. Pure Rust, no
// network deps in the binary — providers shell out to user-configured
// commands or live in third-party crates that depend on `twec`.
pub mod llm_loop;
// Phase 33 session 5: stdio MCP server. Pure Rust, reuses existing
// json + parser + verify entry points. No new deps.
pub mod mcp;
// LLM grounding material (primer, full guide, curated examples). Surfaced via
// the MCP `instructions` field + `twe://` resources, `twec primer`, and reused
// by Twe Studio's in-app AI prompt so every model authoring Twe is grounded.
pub mod primer;
// Phase 33 session 6: examples-as-corpus header parser. Pure file IO.
pub mod audio_host;
pub mod clock;
pub mod corpus;
// Phase 33 session 7: replay-based LLM evaluation harness. Reuses
// `eval::run_with_frames` for deterministic execution; one suite =
// (prompt.md, expected.txt, config.toml) on disk.
pub mod llm_eval;
// web3d-M5: behavioural grading for the LLM benchmark (`twec bench`).
pub mod bench;
// web3d-M6: the 2D draw-command list every 2D draw builtin pushes to.
pub mod color;
pub mod draw2d;
pub mod frame2d;
// web3d-M5: running the benchmark against models (`twec bench run`).
pub mod bench_run;
// Phase 33 session 8: error → fix corpus generator. Auto-mutates
// `tests/programs/*.twe` and captures the resulting (broken,
// verify_json, fix) triples for fine-tune training data.
pub mod lsp;
pub mod module;
pub mod mutator;
pub mod parser;
pub mod particles_wgsl;
pub mod play;
pub mod printer;
pub mod profile;
// v1.0.1 session 11: CI perf-bench snapshot + regression alert.
// Pure stdlib + crate::json. No criterion runtime dep — we scrape
// criterion's `target/criterion/` output files instead.
pub mod perf_snapshot;
// v1.0.1 session 13: `twec doctor` diagnostic command. Pure stdlib
// + std::fs — no platform deps. The report mirrors what a maintainer
// would ask for in a first triage round (version, target triple,
// active features, crash bundles, cache size).
pub mod doctor;
// Lanternfall E1: the 3D camera math (view / projection,
// `camera.project` / `camera.ray`), shared by renderer and script.
pub mod camera3d;
pub mod render3d_types;
pub mod replay;
pub mod resolve;
pub mod save;
pub mod stdlib;
pub mod steam;
pub mod tagged_value;
pub mod types;
pub mod value;
pub mod verify;
pub mod visual_check;
pub mod visual_wgsl;
pub mod window_focus;

// bundle.rs compiles on all targets; its zstd / std::fs paths are
// gated internally with #[cfg(not(target_arch = "wasm32"))].
pub mod bundle;

// Phase 31: lockstep multiplayer over UDP. Native-only — wasm32 has
// no UDP socket access, browser multiplayer would route via
// WebRTC/WebSocket in a separate follow-on.
#[cfg(not(target_arch = "wasm32"))]
pub mod net;

// Phase 36 session 2: Steam P2P transport for multiplayer. Sits
// alongside `net` (raw UDP); chosen at session-open. Real Steam SDK
// calls live behind `--features steam-net`; default builds compile
// the no-op stubs only.
#[cfg(not(target_arch = "wasm32"))]
pub mod net_steam;

// Phase 36 session 3: STUN binding-request client + TCP rendezvous
// client. Used by the non-Steam multiplayer path to discover each
// peer's public address and exchange them through a tiny third-party
// rendezvous server. Pure Rust, no extra deps — STUN is a 20-byte
// header + a small attribute parser.
#[cfg(not(target_arch = "wasm32"))]
pub mod net_stun;

// Phase 37: rollback netcode. Second netcode mode alongside Phase 31
// lockstep, opt-in via `net.set_mode("rollback")`. Owns the snapshot
// ring buffer, mode flag, input-prediction policy, smoothing flag,
// and is_replaying runtime flag. Wire format unchanged from lockstep.
#[cfg(not(target_arch = "wasm32"))]
pub mod rollback;

// Phase 32: open-world 3D foundation. Spatial partitioning + chunked
// streaming + (later sessions) LOD + occlusion culling. Native-only —
// the structures themselves would compile on WASM but they share fate
// with the 3D rendering path which is desktop-only.
#[cfg(not(target_arch = "wasm32"))]
pub mod cull;
#[cfg(not(target_arch = "wasm32"))]
pub mod instance;
#[cfg(not(target_arch = "wasm32"))]
pub mod lod;
#[cfg(not(target_arch = "wasm32"))]
pub mod spatial;
#[cfg(not(target_arch = "wasm32"))]
pub mod streaming;
#[cfg(not(target_arch = "wasm32"))]
pub mod terrain;

// Phase 30 session 1: modules that depend on native-only crates
// (wgpu, winit, rapier3d, gltf, gilrs, arboard, zstd, image) are
// excluded from wasm32 builds. The 2D macroquad backend (play.rs)
// and bundle.rs compile on all targets; the 3D/visual backends and
// the build/CLI tooling are desktop-only for Phase 30.
#[cfg(not(target_arch = "wasm32"))]
pub mod build;
#[cfg(not(target_arch = "wasm32"))]
pub mod cli;
// web3d-M11 follow-on: rapier3d is pure Rust and compiles to wasm32, so
// physics3d is no longer native-only — browser 3D games step the same
// world as native (`physics.*` installs on every target; the step runs
// in the shared `host3d::sim_tick`).
pub mod physics3d;
// web3d-M2: renderer kernel — builds for native and wasm32 (WebGPU).
pub mod kernel;
// web3d-M2: interpreter-side 3D hosting shared by the native and web shells.
pub mod host3d;
// web3d-M4: the scripted-player soak harness (native tests + wasm export).
#[cfg(not(target_arch = "wasm32"))]
pub mod play3d;
pub mod soak;
// web3d-M6: the native 2D shell (winit + the kernel canvas).
#[cfg(not(target_arch = "wasm32"))]
pub(crate) mod native_audio;
#[cfg(not(target_arch = "wasm32"))]
pub mod play2d;
#[cfg(not(target_arch = "wasm32"))]
pub mod play_visual;
