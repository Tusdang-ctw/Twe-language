---
name: twe-3d
description: >
  Builds and debugs 3D scenes in Twe: entities drawn with look blocks, glTF models and their
  animation (mesh_anim), procedural surface materials from visual blocks, sun, point and spot
  lights, post-effects, GPU particles, the 3D camera and mouse aiming. Use for twec play3d, a
  .twe file with look: or vec3 or camera.eye, a black or empty 3D view, a model that doesn't
  show, or "make it look better". Not for 2D games, HUD logic and general Twe syntax (twe-core)
  or browser and desktop builds (twe-ship).
---

# Twe 3D

In Twe a 3D object is an `entity` with a `pos` (a `vec3`) and a `look:` block; the renderer
draws every live one each frame, with no per-object drawing code. Surfaces can be computed by
code (`visual` blocks compiled to WGSL), so a whole game can ship with no texture files. The
same script runs natively (`twec play3d`) and in the browser on WebGPU. Targets twec 0.1
(web3d line, 2026-11). The core language rules are in `twe-core`; read that first if you
haven't written Twe before.

## When to use

- A 3D scene, character, enemy, pickup, arena or camera in Twe; models (`.glb`), animation,
  materials, lights, shadows, bloom, particles, graphics quality settings.
- A 3D view that is black, empty or wrong.
- Not this skill: 2D drawing, menus and game logic (`twe-core`); `twec build --target web`,
  asset transcoding and publishing (`twe-ship`).

## Workflow

1. **Coordinates.** +Y is up; a model's front faces +Z; `facing` is yaw in radians and
   `math.atan2(dx, dz)` faces the direction `(dx, dz)`. Units are metres.
2. **Set the camera first** (`camera.eye`, `camera.target`), every tick if it follows
   something. Nothing further than `camera.far` (default 100 m) is drawn.
3. **Give each kind of thing an entity with a `look:`**, prove it shows with a plain
   `mesh: "cube"` and a bright `tint`, then switch to a `.glb` or a `material:`.
4. **Light it**: `sun.direction(...)` and `sun.shadow(true)`, plus `light.add(...)` for point
   lights. A `.hdr` environment (`light.environment(path, intensity)`) gives the best ambient.
5. **Verify**: `twec verify file.twe` (it checks look keys, vector/colour mix-ups, `visual`
   bodies as `visual-error`, and warns `particles-cpu` when a particle block can't run on the
   GPU).
6. **Capture a frame**: `TWE_CAPTURE=60:shot.png twec play3d file.twe` renders 60 ticks with no
   input, saves frame 60 and exits (it needs a GPU). Open the PNG and check it shows what was
   asked. Without a GPU, ask the user to run `twec play3d file.twe` and describe the view.

## Pattern: a lit arena with a player, pickups and a procedural floor

```twe
sun.direction(vec3(-0.4, 0.9, 0.3))
sun.shadow(true)
light.ambient((0.35, 0.38, 0.45))
postfx.bloom(0.4)

visual Tiles:
    surface(uv, time, pos) -> material:
        let edge = smoothstep(0.9, 0.97, math.max(math.abs(math.mod(pos.x, 2.0) - 1.0), math.abs(math.mod(pos.z, 2.0) - 1.0)))
        let base = mix((0.2, 0.22, 0.26), (0.32, 0.34, 0.4), noise((pos.x, pos.z) * 0.7))
        return material(albedo: mix(base, (0.08, 0.08, 0.1), edge), roughness: 0.8)

entity Floor:
    var pos = vec3(0, -0.5, 0)
    look:
        mesh: "cube"
        scale: vec3(24.0, 1.0, 24.0)
        material: Tiles

entity Player:
    var pos = vec3(0, 0, 0)
    var heading = 0.0
    look:
        mesh: "cube"
        scale: 0.8
        tint: color.cyan
        facing: heading

    function update(dt):
        var dx = 0.0
        var dz = 0.0
        if key.w:
            dz -= 1.0
        if key.s:
            dz += 1.0
        if key.a:
            dx -= 1.0
        if key.d:
            dx += 1.0
        if dx != 0.0 or dz != 0.0:
            heading = math.atan2(dx, dz)
            pos = pos + vec3(dx, 0, dz) * (5.0 * dt)

entity Gem:
    var pos = vec3(0, 0, 0)
    var t = 0.0
    look:
        mesh: "sphere"
        scale: 0.4
        tint: color.yellow
        glow: (1.6, 1.2, 0.2) * (1.0 + 0.5 * math.sin(t * 4.0))

    function update(dt):
        t += dt

spawn Floor
let hero = spawn Player at vec3(0, 0, 0)
for i in 0..<6:
    let a = i / 6.0 * 6.2832
    spawn Gem at vec3(math.cos(a) * 6.0, 0.5, math.sin(a) * 6.0)

on update(dt):
    camera.eye = hero.pos + vec3(0, 11, 9)
    camera.target = hero.pos
    for g in entities.of(Gem):
        let d = g.pos - hero.pos
        if d.x * d.x + d.z * d.z < 1.0:
            despawn g

on render():
    text("Gems left: {entities.count(Gem)}", at: (14, 28), size: 18, color: color.white)
```

## Look keys

| Key | Value |
|---|---|
| `mesh` | `"cube"`, `"sphere"`, or a `.glb` path (relative to the script) |
| `tint` | colour `(r, g, b)` / `(r, g, b, a)` or `color.*`; alpha below 1 draws translucent |
| `scale` | a number, or a `vec3` per axis |
| `facing` | yaw in radians |
| `rotation` | a `quat` (`quat.look_along(dir)`, `quat.from_euler(p, y, r)`), applied after `facing` |
| `glow` | emission: a number (white) or a colour; above 1 blooms |
| `material` | a `visual` block with `surface(...)` (below) |
| `attach` / `offset` | draw in another entity's frame (a gun in a hand): `attach: owner`, `offset: vec3(...)` |

Any key may be an expression over the entity's own fields (`tint: if hurt: color.white else:
color.red`).

## Materials, lights, effects

- **`visual` surface**: `surface(uv, time, pos, normal) -> material:` returning
  `material(albedo:, normal:, roughness:, metalness:, emission:)` (all optional, named), plus an
  optional `displace(uv, time, pos, normal) -> vec3`. The body is a GPU subset: `let`, `if`,
  `return`, numbers and 2–4 tuples, `smoothstep`, `mix`, `noise((x, y))` and `math.` abs sqrt
  floor ceil min max sin cos clamp mod atan2 dot cross length normalize. `pos` and `normal` are
  world space, so patterns in `pos` stay put when a mesh moves.
- **Lights**: `light.add(at, color, radius)` returns a handle (up to 1024 lights); `light.set`,
  `light.remove`, `light.cone(handle, direction, angle)` for a spot light, `light.shadow(handle,
  true)` (the 4 nearest shadowed lights cast). `light.fog(density, falloff, color)`,
  `light.volumetric(true)` for light shafts.
- **Post**: `postfx.bloom(0.4)`, `postfx.ao(1.0)`, `postfx.ssr(1.0)`, `postfx.exposure(stops)`,
  `postfx.tonemap("agx")`, `postfx.dof(focus, f_stop)`, `postfx.vignette(0.3)`.
- **Quality**: `graphics.quality("low" | "medium" | "high" | "ultra" | "auto")`; `"auto"` lets
  the runtime drop quality to hold the frame rate.
- **Models and animation**: `mesh_anim.play(path, "walk", true)`, `mesh_anim.blend_space(path,
  ["idle", "walk", "run"], [0.0, 3.0, 6.5], speed)`, then `mesh_anim.advance(dt)` once per tick.
  The first argument is the `.glb` path the look uses. `twec asset info model.glb` reports its
  meshes, skins, animation count, materials and texture memory without a GPU.
- **Particles**: a `particles Name:` block with `count`, `lifetime`, `on_spawn(p)` and
  `on_update(p, dt)` setting `p.pos`, `p.velocity`, `p.color`, `p.size`; `spawn Name at
  vec3(...)` starts an emitter. Keep the bodies to the GPU subset (no globals, no loops, write
  `2.0` not `2` in divisions) or they run on the CPU; `verify` warns `particles-cpu`.
- **Camera and aim**: `camera.fov` (degrees), `camera.project(world)` gives HUD `(x, y)` or
  `nil`, `camera.ground_point(mouse.pos, height)` gives the `vec3` the cursor points at on a
  horizontal plane, `camera.ray(mouse.pos)` gives `origin` / `dir` for `physics.raycast`.
  `cursor.lock()` plus `mouse.dx` / `mouse.dy` for mouse look.
- **HUD**: `text`, `rect` and the other 2D calls in `on render()` draw over the 3D view on a
  canvas 480 units tall and `screen.size.x` wide; position right-aligned items from
  `screen.size.x`, not 640.

## Gotchas

| Symptom | Cause | Fix |
|---|---|---|
| Entity never appears | `pos` is a plain tuple or 2D, or no `look:` | `var pos = vec3(...)` and a `look:` block |
| Everything black | camera inside or behind the geometry, or no light | move `camera.eye` back; `sun.direction(vec3(-0.4, 0.9, 0.3))`; test with a bright `tint` |
| Far objects vanish | beyond `camera.far` (100 m) | `camera.far = 400.0` |
| `render()` method on an entity does nothing | 3D draws looks, not methods | put it in `look:`; for one-off shapes use `cube(...)` / `sphere(...)` in the top-level `on render()` |
| `look tint expects a colour, got a vector` [`kind-error.argument`] | a `vec3` used as a colour | `color.red` or a plain `(r, g, b)` |
| Model faces backwards | its front isn't +Z | add `math.pi` to `facing`, or fix the export |
| Animation frozen | `mesh_anim.advance(dt)` not called | call it once per tick in `on update` |
| A particle block crawls with many particles [`particles-cpu`] | it reads a global or uses a loop | move the value into the block's own fields |
| A `visual-error` in verify | something outside the GPU subset | only the listed math, no assignment or loops |
| HUD squashed at 16:9 | positions assume 640 wide | use `screen.size.x` |
| Fine natively, slow on a laptop in Chrome | integrated GPU, effects on | `graphics.quality("auto")`, fewer shadowed lights, `postfx.ssr` off |

## Related skills

- `twe-core`: syntax, entities, states, input, the verify/run loop and the full primer.
- `twe-ship`: `twec build --target web`, desktop builds, `twec asset`, publishing.

## Version notes

Last verified 2026-11-21 against twec 0.1.0 (web3d M0–M12, Lanternfall).

- `mesh_anim.*` was listed as `mesh.*` by `twec stdlib` before 2026-11-21; the callable name has
  always been `mesh_anim.*`.
- `cube` / `sphere` / `mesh` / `light.*` colours accept `(r, g, b)` since 2026-11-21; before,
  they needed `(r, g, b, a)`.
- `look:` gained `rotation`, `glow`, per-axis `scale` (Lanternfall E3) and `attach` / `offset`
  (2026-11-04).
- WebGPU only in the browser: Chrome, Edge and Firefox; Safari needs macOS with WebGPU on.
