# Agent skills for Twe, and the bugs writing them found (2026-11-21)

## Why

The maintainer pointed at
[awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills): 79
Agent Skills (`SKILL.md` files a coding agent loads when a task matches) for 12 engines, three of
them for three.js. Twe's case against Three.js is that people and models write it better
(M12). A Three.js author with that pack gets curated, version-pinned guidance in their agent.
A Twe author had the primer, but only through Twe's own MCP server, Studio or the benchmark
prompt. So Twe now ships skills too, in the same format.

The format asks every skill for a **Gotchas** table (symptom, cause, fix) and a final check
the agent can run. Writing the table meant testing each trap against the current `twec`
instead of from memory, and that turned up bugs and diagnostics gaps. Fixing them was the
larger part of the session.

## What shipped

### `skills/`: three Agent Skills

- `twe-core`: language rules that differ from Python/Lua/GDScript, the `twec stdlib` →
  `twec verify` → `twec run --frames` → `TWE_CAPTURE` workflow, two verified example programs,
  a 19-row Gotchas table naming each diagnostic kind, and the primer as `references/primer.md`.
- `twe-3d`: look keys, procedural `surface` materials, lights, post-effects, quality tiers,
  `mesh_anim`, GPU particles, camera / aim helpers, a verified lit-arena example (captured
  with `play3d`), and 3D gotchas.
- `twe-ship`: `twec build` for web and desktop, `twe.toml`, what's bundled, `twec asset`,
  checking a web build in a browser, itch.io.

`tests/skills.rs` keeps them true: the format rules (name = folder, description ≤ 1024
characters with a "Not for" clause, under 500 lines, Gotchas and dated Version notes, links
resolve); every ` ```twe ` block verifies with no errors or warnings; every
`namespace.function(` a skill mentions is in `twec stdlib`; the primer copy equals
`docs/llm-primer.md`. The test was checked by planting a fake builtin name in a skill.
Locally, `.claude/skills/` links to them (git-ignored).

### `twec verify`: habits from other languages (`src/habit_check.rs`, `docs/06` §8.2a)

Probing the traps found five that `verify` passed and the runtime then failed on, or ran
wrongly:

| Probe | Before | Now |
|---|---|---|
| `random.int(0, 10)` | clean verify, runtime error | `call-error.arguments` |
| `if count:` / `if xs:` / `if target:` (always true) | clean, silently wrong | `condition-always-true` warning |
| `if not xs:` (never true) | clean, silently wrong | `condition-always-false` warning |
| `"hp: " + hp` | clean, runtime error | `type-error.string-join` |
| `wait` in `on update` / `every` / key handlers | clean, runtime error | `scope-error.wait` |

Like `kind_check`, the pass only reports what it can prove. Run over all 217 `.twe` files in
the repository (examples, test programs, bench solutions and mutants, docs), it flagged
exactly two, and both were real bugs (below).

### Better messages

- Unknown `len` / `range` / `True` / `False` / `None` / `null` / `this` / `str` / `int` / `float`
  / `abs` / `min` / `max` / `sqrt` / `floor` used to get "declare it with `let len = ...`". They
  now get the Twe spelling (`resolve::HABIT_NAMES`), with a `fix` patch where the swap is the
  whole fix. The runtime, `twec run`'s pre-check and `verify` say the same.
- A bare `%`: "Twe has no `%` operator — use `math.mod(a, b)`" (was "unexpected character").
- `f"..."`: "Twe strings have no `f` prefix" (was a Rust debug dump of the token).
- Top-level `on key_press.space:` explains that it belongs in a state (it used to say
  "unknown class event … v0.3 supports `death`").
- `wait` / `then` errors no longer mention "v0.1" and "later Phase 5 sessions".
- String-arithmetic runtime errors suggest interpolation; the runtime's list help lists `.set`.

### Runtime and tooling fixes

- **`examples/action3d` (the M11 reference game, the Twe half of the M12 case study) never
  drew its HUD or its rope bridge.** `text(content: "Slain: " + kills)` failed on every frame.
  In `play3d` a render error is logged and the rest of `on render()` is skipped, so the bridge
  planks after it never drew either. With that fixed, the bridge hit a second error:
- **`cube` / `sphere` / `mesh` / `light.*` refused `(r, g, b)` colours.** `stdlib::rgba_of`
  took only 4-tuples, while `rect`, `text` and look `tint:` take 3 or 4. It now takes both and
  refuses a `vec3`, like every other colour parameter (`docs/06` §4.9a). `look_tint`'s private
  3-tuple workaround is gone.
- **`twec stdlib` listed `mesh_anim.*` as `mesh.*`.** The seven animation builtins were
  registered under canonical names `mesh.play` … while being called as `mesh_anim.play` …, so
  the manifest (and the MCP `stdlib_lookup`) offered names that don't work and hid the ones
  that do. A new test (`every_builtin_is_named_as_it_is_called`) checks every namespace
  member; these seven were the only ones. The Phase 35 API baseline
  (`docs/api-snapshots/2026-05-10-baseline.json`) recorded the wrong names and is left as a
  historical record.
- **`twe.toml` keys `twec build` doesn't read are now warnings.** `action3d` and `lanternfall`
  both said `[build] target = "web"` (the key is `default_target`) and `[game] name = ...`
  (the table is `[project]`). Both were ignored, so a plain `twec build` made a Windows `.exe`
  named after the folder. Both manifests are fixed. `twec build examples/lanternfall` now
  builds for the web, as its manifest intended; the Lanternfall closeout's `.exe` needs
  `--target windows-x86_64`.
- `examples/experimental/openworld_demo.twe`: `text(value: ...)` → `text(content, at, size,
  color)`.

### Checked

- `action3d` captured natively (`TWE_CAPTURE=40 … play3d`) and in headless Chrome over WebGPU
  (`twec build --target web` + `bench/graphics/browser-capture.mjs`, with the web runtime
  rebuilt): the HUD draws and no render errors are logged.
- The skills' example programs: verified clean, run headless, and captured (`play` for the two
  2D ones, `play3d` for the arena).

## Not done

- **Trigger evals.** The pack scores skill descriptions with blind prompts
  (`evals/triggers.json` and a judge model). That needs a model run; parked with the M5 live
  runs.
- **Upstream submission.** Their bar is a pinned public release checked on the real toolchain.
  Twe has no tagged public release yet (Phase 7), so submitting waits for one.
- `habit_check` doesn't type fields read through `self.x` / `e.x`, call results other than
  `vec3`, or `pos` (written by `spawn ... at`). Those stay unknown, so it says nothing about
  them.
